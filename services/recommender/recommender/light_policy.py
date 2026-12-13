"""조명 형상과 설치 확인을 분리한 순수 정책. 사진의 모델 치수는 시공 기준이 아니다."""
from __future__ import annotations

import copy
import json
import math
from pathlib import Path

from core.kitchen_area import near_or_in, polygon_inside
from . import pendant as P

MIN_HEADROOM_MM = 2000  # 프로젝트 통행 검토 기준. 제조사/법정 설치 기준이 아니다.


def load_catalog(directory: Path) -> dict:
    pendants=json.loads((directory/'pendants.json').read_text(encoding='utf-8'))
    fixtures=json.loads((directory/'fixtures.json').read_text(encoding='utf-8'))
    models=[{**m,'place':'pendant','installation_verified':False} for m in pendants['models']]
    models += [{**m,'installation_verified':False} for m in fixtures['models']]
    return {**pendants,'models':models,'note':pendants['note']+' 모든 조명은 설치 확인 전 계획 모델입니다.'}


def _number(value):
    return isinstance(value,(int,float)) and not isinstance(value,bool) and math.isfinite(value)


def _circle(c,r):
    radius=r/math.cos(math.pi/48)
    return [[c[0]+radius*math.cos(2*math.pi*i/48),c[1]+radius*math.sin(2*math.pi*i/48)] for i in range(48)]


def _covers(poly, regions):
    return any(polygon_inside(poly,list(region),1e-6) for region in regions)


def _over(poly,region):
    return (any(near_or_in(p,region,1e-8) for p in poly) or any(near_or_in(p,poly,1e-8) for p in region)
            or any(P._seg_cross(a,b,c,d) for a,b in zip(poly,poly[1:]+poly[:1]) for c,d in zip(region,region[1:]+region[:1])))


def _shape(model, anchor, row):
    return P._corners(*P.shade_rect(model,anchor,row)) if P.is_rect(model) else _circle(anchor,P.shade_r(model))


def _box_poly(box):
    return P._corners(tuple(box['c']),box.get('yaw',0),box['w'],box['d'])


def evaluate(model: dict, setup: dict, ceiling: dict, env: dict) -> dict:
    """단위 m/mm. 반환 can_place는 계획 저장 가능 여부이며 설치 승인이 아니다.

    env: polygons, walls[(a,b,thickness)], boxes/door_sweeps[{c,yaw,w,d,z0_mm,z1_mm}],
    supports[{id,kind:surface|underside,c,yaw,w,d,height_mm}], mount_walls, walkways.
    row_rad는 GLB +X 방향이다. 제품/갓 크기는 변형하지 않는다.
    """
    issues=copy.deepcopy(env.get('checks') or [])
    result={'state':'check','geometry_state':'ok','installation_state':'check','can_place':True,
            'installation_verified':False,'issues':issues,'lamps':[],'ceiling':copy.deepcopy(ceiling)}
    def add(code,label,level='no'):
        if not any(x['code']==code and x['label']==label for x in issues):
            issues.append({'code':code,'label':label,'level':level})
    center=setup.get('center_xz')
    numeric=('row_rad','bottom_mm','height_mm','gap_mm','top_mm','spacing_mm','length_mm','ceiling_void_mm')
    if (not isinstance(center,(list,tuple)) or len(center)!=2 or not all(_number(v) for v in center)
            or any(setup.get(k) is not None and not _number(setup[k]) for k in numeric)):
        add('invalid_geometry','조명 위치와 길이는 유한한 숫자로 입력해 주세요')
        return {**result,'state':'blocked','geometry_state':'blocked','can_place':False}
    row=setup.get('row_rad') or 0
    polygons=env.get('polygons') or []
    boxes=list(env.get('boxes') or [])+list(env.get('door_sweeps') or [])
    base=ceiling.get('base') or {}
    height=base.get('mm') if base.get('ok') and _number(base.get('mm')) else None
    for zone in ceiling.get('zones') or []:
        h=zone.get('height_mm')
        if zone.get('kind') in ('beam','ceiling') and height and h and h<height:
            poly=zone['polygon_m'];xs=[p[0] for p in poly];ys=[p[1] for p in poly]
            boxes.append({'id':zone['id'],'label':'보·천장 단차','c':[(min(xs)+max(xs))/2,(min(ys)+max(ys))/2],
                          'yaw':0,'w':max(xs)-min(xs),'d':max(ys)-min(ys),'z0_mm':h,'z1_mm':height})
    place=model['place']
    if place=='pendant':
        local_env={**env,'boxes':boxes,'inside':lambda p:any(near_or_in(p,r,1e-6) for r in polygons)}
        res=P.solve(model,{**setup,'mode':setup.get('mode') or ('table' if setup.get('top_mm') is not None else 'free')},ceiling,local_env)
        result.update(res);issues.extend(result.pop('issues',[]));result['issues']=issues
        result['geometry_state']=res['state']
        result['can_place']=res['state']=='ok'
        for lamp in res['lamps']:
            anchor=tuple(lamp['anchor_xz']);shape=_shape(model,anchor,row)
            if not _covers(shape,polygons) or any(not _covers(_circle(p,model['canopy_d_mm']/2000),polygons) for p in P.canopy_points(model,anchor,row)):
                add('outside_room','조명 갓 또는 천장판 전체가 방 안에 들어와야 해요')
            for point in P.canopy_points(model,anchor,row):
                canopy=_circle(point,model['canopy_d_mm']/2000)
                for zone in ceiling.get('zones') or []:
                    if not _over(canopy,zone['polygon_m']):continue
                    if zone.get('kind')=='opening':add('canopy_on_opening','천장판이 천장 개구부를 침범해요')
                    elif zone.get('kind') in ('beam','ceiling') and not polygon_inside(canopy,zone['polygon_m'],1e-6) and zone.get('height_mm')!=height:
                        add('canopy_on_edge','천장판이 보 또는 천장 단차 경계를 가로질러요')
                    if not zone.get('confirmed'):add('ceiling_unconfirmed','선택 위치의 천장 구역 높이와 출처 확인이 필요해요','check')
            bottom=lamp.get('bottom_mm')
            if bottom is not None and bottom<0:
                add('below_floor','조명이 바닥 아래로 내려와요')
            if bottom is not None and bottom<MIN_HEADROOM_MM and any(_over(shape,w) for w in env.get('walkways') or []):
                add('walkway_headroom','확인된 통로에 낮게 내려온 조명이 있어요. 통행 공간을 확보해 주세요')
        result['position_y_mm']=None
    else:
        raw=model['bbox_glb_mm'];lo=list(raw['min']);hi=list(raw['max'])
        support=None;anchor_y=0
        if place in ('surface','under_cabinet'):
            kind='surface' if place=='surface' else 'underside'
            support=next((s for s in env.get('supports') or [] if s['id']==setup.get('support_id') and s['kind']==kind),None)
            if support is None:
                add('support_required','실제 가구의 윗면 또는 아랫면을 선택해 주세요')
            else:
                anchor_y=support['height_mm']
            if place=='under_cabinet':
                length=setup.get('length_mm') or raw['size'][0]
                if length<=6 or length>10000:add('length_range','LED 바 길이가 유효한 모델 조절 범위를 벗어났어요')
                lo[0],hi[0]=-length/2,length/2;result['length_mm']=length
                add('length_product_unknown','길이는 시연 형상 조절값이며 실제 LED 제품 길이와 타공·방열을 확인해 주세요','check')
        elif place=='ceiling_recessed':
            surface=P.ceiling_under(ceiling,tuple(center),max(raw['size'][0],raw['size'][2])/2000)
            anchor_y=surface.get('mm')
            if surface['state']!='ok':
                add(surface.get('code') or 'ceiling_unknown',surface.get('label') or P.NEED_LABEL,'check' if surface['state']=='need_ceiling' else 'no')
                result['geometry_state']=surface['state'];result['can_place']=False
            cavity=setup.get('ceiling_void_mm')
            if cavity is None:add('cavity_unknown','천장 속 매입 공간·구조·방열 여유를 확인해 주세요','check')
            elif cavity<hi[1]:add('cavity_short','모델 매입 몸체가 천장 속 공간을 벗어나요')
            add('cutout_unknown','제조사 타공 지름과 매입·고정 규격을 확인해 주세요','check')
        elif place=='wall':
            anchor_y=setup.get('height_mm')
            wall=next((w for w in env.get('mount_walls') or [] if w['id']==setup.get('wall_id')),None)
            if wall is None or anchor_y is None:add('wall_required','실제 벽과 설치 높이를 선택해 주세요')
            else:
                a,b=wall['a'],wall['b'];length=math.dist(a,b);u=[(b[i]-a[i])/length for i in (0,1)]
                normal=wall['inward'];s=sum((center[i]-a[i])*u[i] for i in (0,1))
                face=[a[i]+u[i]*s+normal[i]*wall.get('thickness_m',0)/2 for i in (0,1)]
                if math.dist(center,face)>.005 or sum(f*n for f,n in zip([-math.sin(row),math.cos(row)],normal))<.99:
                    add('wall_alignment','벽등의 뒷면을 실제 벽면에 맞추고 빛이 방 안쪽을 향하게 해 주세요')
                if s+lo[0]/1000<0 or s+hi[0]/1000>length:add('wall_extent','벽등이 선택한 벽 구간을 벗어나요')
                if wall.get('height_mm') and anchor_y+hi[1]>wall['height_mm']+.5:add('wall_height','벽등이 실제 장착 벽의 상단을 벗어나요')
                for opening in wall.get('openings') or []:
                    if s*1000+hi[0]>opening['s0_mm'] and s*1000+lo[0]<opening['s1_mm'] and anchor_y+hi[1]>opening['y0_mm'] and anchor_y+lo[1]<opening['y1_mm']:
                        add('wall_opening','벽등이 문 또는 창의 개구부를 침범해요')
        if anchor_y is not None:
            bounds={'min':[lo[0],lo[1]+anchor_y,lo[2]],'max':[hi[0],hi[1]+anchor_y,hi[2]]}
            shape=[P._to_world(tuple(center),row,x,z) for x,z in ((lo[0],lo[2]),(hi[0],lo[2]),(hi[0],hi[2]),(lo[0],hi[2]))]
            result.update(position_y_mm=anchor_y,bounds_mm=bounds)
            if not _covers(shape,polygons):add('outside_room','조명 본체 전체가 방 안에 들어와야 해요')
            if support and not polygon_inside(shape,_box_poly(support),1e-6):add('outside_support','조명 본체가 선택한 가구 면을 벗어나요')
            if bounds['min'][1]<0:add('below_floor','조명 본체가 바닥 아래로 내려와요')
            if height is not None and place!='ceiling_recessed' and bounds['max'][1]>height+.5:add('above_ceiling','조명 본체가 천장을 뚫고 올라가요')
            if height is None and place!='ceiling_recessed':add('ceiling_unknown','조명 상부의 천장 높이 확인이 필요해요','check')
            for box in boxes:
                if support and box['id']==support['id']:continue
                if bounds['min'][1]<box['z1_mm']-.5 and bounds['max'][1]>box['z0_mm']+.5 and _over(shape,_box_poly(box)):
                    add('hits_box',f"조명이 {box.get('label') or '가구·문 열림 공간'}에 닿아요")
            # 벽등의 자기 벽만 제외한다. 다른 벽이나 파티션 관통은 막는다.
            for a,b,thickness in env.get('walls') or []:
                if place=='wall' and wall and tuple(a)==tuple(wall['a']) and tuple(b)==tuple(wall['b']):continue
                box_center=P._to_world(tuple(center),row,(lo[0]+hi[0])/2,(lo[2]+hi[2])/2)
                if P._seg_rect_dist(tuple(a),tuple(b),box_center,row,(hi[0]-lo[0])/1000,(hi[2]-lo[2])/1000)<(thickness or 0)/2+1e-6:
                    add('hits_wall','조명 본체가 벽을 관통하거나 닿아요')
        else:result['position_y_mm']=None
    if not base.get('confirmed') and height is not None:add('ceiling_unconfirmed','천장 높이는 확인 전 값이에요. 출처와 실측값을 확인해 주세요','check')
    site=setup.get('site_checks') or {}
    for key,label in (('power','전원·배선'),('support','구조 지지·고정'),('manufacturer_installation','실제 제품의 제조사 설치 자료')):
        if site.get(key) is False:add(key+'_unavailable',label+' 조건을 충족하지 못해요')
        elif key=='manufacturer_installation' or site.get(key) is not True:add(key+'_unknown',label+' 확인이 필요해요','check')
    if any(x['level']=='no' for x in issues):result.update(state='blocked',geometry_state='blocked',can_place=False)
    else:result['state']='check'  # 15종 모두 사진 기반 시연 모델. 확인 버튼으로 제조사 검증을 만들어 내지 않는다.
    return result
