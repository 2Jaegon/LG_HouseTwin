"""사진 디자인을 선택 영역의 실제 마감 부재로 만든다. 설치 규격을 추정하지 않는다.

치수는 사진에서 읽은 값이 아니라 현재 상판/상부장/벽/개구부와 명시된 표시 기본값이다.
결과 좌표를 웹·GLB·Blender가 함께 사용한다. 기존 벽·바닥·가전 상태는 변경하지 않는다.
"""
from __future__ import annotations

import math
from recommender.ceiling_finish import _triangulate
from recommender.runs import frame, from_s, to_s
from .kitchen_area import polygon_inside


def _area(poly):
    return abs(sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(poly,poly[1:]+poly[:1])))/2


def _clip(poly, axis, edge, sign):
    out=[]
    for a,b in zip(poly,poly[1:]+poly[:1]):
        ia,ib=sign*(a[axis]-edge)>=-1e-10,sign*(b[axis]-edge)>=-1e-10
        if ia:out.append(a)
        if ia!=ib:
            t=(edge-a[axis])/(b[axis]-a[axis])
            out.append([a[0]+t*(b[0]-a[0]),a[1]+t*(b[1]-a[1])])
    return out


def _rect_clip(poly,rect):
    for axis,edge,sign in ((0,rect[0],1),(1,rect[1],1),(0,rect[2],-1),(1,rect[3],-1)):
        if not poly:return []
        poly=_clip(poly,axis,edge,sign)
    clean=[]
    for p in poly:
        if not clean or math.dist(p,clean[-1])>1e-9:clean.append(p)
    if len(clean)>1 and math.dist(clean[0],clean[-1])<1e-9:clean.pop()
    return clean if len(clean)>=3 and _area(clean)>1e-9 else []


def _subtract(rect,cut):
    x0,y0,x1,y1=rect
    a,b,c,d=max(x0,cut[0]),max(y0,cut[1]),min(x1,cut[2]),min(y1,cut[3])
    if a>=c or b>=d:return [rect]
    return [r for r in ([x0,y0,a,y1],[c,y0,x1,y1],[a,y0,c,b],[a,d,c,y1]) if r[2]-r[0]>1e-6 and r[3]-r[1]>1e-6]


def _box(name,kind,center,size,yaw,color,**extras):
    return {'name':name,'kind':kind,'center':center,'size':size,'yaw':yaw,'color':color,
            'material':{'roughness':.7,'metallic':0},'extras':{'reference_part':True,**extras}}


def _inside_box(part,polygon):
    x,_,z=part['center'];w,_,d=part['size'];yaw=part['yaw']
    c,s=math.cos(yaw),math.sin(yaw)
    pts=[[x+c*a-s*b,z+s*a+c*b] for a,b in ((-w/2,-d/2),(w/2,-d/2),(w/2,d/2),(-w/2,d/2))]
    return polygon_inside(pts,polygon,tol=1e-7,interior_tol=1e-7)


def _floor(polygon,kind,color):
    triangles=_triangulate(polygon)
    if not triangles:return []
    xs,zs=zip(*polygon);lo_x,lo_z,hi_x,hi_z=min(xs),min(zs),max(xs),max(zs)
    tw,td=(1.2,.18) if kind=='wood' else (.6,.6)
    # 표시용 판재 격자. 지나치게 큰 영역에서도 부재 수가 무한히 늘지 않는다.
    factor=max(1,math.sqrt((hi_x-lo_x)*(hi_z-lo_z)/(tw*td*1200)))
    tw,td=tw*factor,td*factor
    out=[]
    for row in range(math.floor(lo_z/td),math.ceil(hi_z/td)):
        offset=tw/2 if kind=='wood' and row%2 else 0
        for col in range(math.floor((lo_x-offset)/tw),math.ceil((hi_x-offset)/tw)):
            a,b=col*tw+offset,row*td
            rect=[a+.001,b+.001,a+tw-.001,b+td-.001]
            for tri in triangles:
                p=_rect_clip([polygon[i] for i in tri],rect)
                if not p:continue
                x,z=zip(*p)
                part=_box(f'reference:floor:{len(out)}','reference_floor',[(min(x)+max(x))/2,.004,(min(z)+max(z))/2],
                          [max(x)-min(x),.001,max(z)-min(z)],0,color)
                part['extras']['reference_surface']={'polygon_m':p,'triangles':_triangulate(p),'height_m':.004}
                part['extras']['pattern']=kind
                out.append(part)
    return out


def _tiles(rect,pattern):
    if pattern=='solid':return [rect]
    # 디자인 표시 기본값이며 타일 제품/시공 규격이 아니다.
    tw,th=(.06,.24) if pattern=='vertical' else (.24,.12)
    x0,y0,x1,y1=rect;out=[]
    for row in range(math.floor(y0/th),math.ceil(y1/th)):
        shift=tw/2 if pattern=='brick' and row%2 else 0
        for col in range(math.floor((x0-shift)/tw),math.ceil((x1-shift)/tw)):
            a,b=col*tw+shift,row*th
            r=[max(x0,a+.001),max(y0,b+.001),min(x1,a+tw-.001),min(y1,b+th-.001)]
            if r[2]-r[0]>1e-6 and r[3]-r[1]>1e-6:out.append(r)
    return out


def cabinetry_report(placements,runs,*,prefer_block=False):
    """선호 문구 대신 실제 생성 부재와 같은 줄의 인접 장을 설명한다."""
    from recommender.cabinet import KINDS
    by_id={p['placement_id']:p['cab'] for p in placements if p.get('cab')}
    report={'applied':[],'unknown':[],'changed':[]}
    caps=[]
    for cab in by_id.values():
        cap=cab.get('ceiling_finish') or {}
        if cap.get('state')=='on' and (cap.get('parts') or cap.get('height_mm')==0):
            caps.append(cap)
        report['unknown'].extend(c['label'] for c in cap.get('checks') or [] if c.get('label'))
    if caps:report['applied'].append(f'천장까지 이어지는 상부·키큰장 마감 시안 {len(caps)}개 (설치 확인 상태 유지)')
    block=False
    for run in runs:
        tall=sorted((c for c in run.get('cabinets') or [] if c.get('placement_id') in by_id
                     and KINDS.get(by_id[c['placement_id']].get('kind'),{}).get('band')=='tall'),key=lambda c:c['s0'])
        if any(abs(b['s0']-a['s0']-a['w'])<=20 for a,b in zip(tall,tall[1:])):
            report['applied'].append('키큰장 블록: 같은 벽에 인접한 실제 키큰장·가전장 구성')
            block=True
            break
    if prefer_block and not block:
        report['changed'].append('키큰장 블록: 생성된 장의 수·간격 때문에 연속 블록 대신 개별 장으로 조정했어요')
    return report


def build_interior(room,state,spec,reference,wall_info):
    ref=reference.model_dump() if hasattr(reference,'model_dump') else reference
    m,details=ref.get('materialPreferences') or {},ref.get('detailPreferences') or {}
    report={'applied':[],'changed':[],'excluded':[],'unknown':[]}
    out={'reference_id':ref['referenceId'],'zone_id':spec.get('zone_id'),'parts':[],'report':report,'checks':[]}
    areas=spec.get('area') or []
    has_region=bool(spec.get('zone_id') and len(areas)==1 and len(areas[0])>=3)
    if not has_region and spec.get('scope')!='wall':
        report['excluded'].append('선택한 한 주방 영역이 없어 벽·바닥 마감을 만들지 않았어요')
        return out
    polygon=areas[0] if has_region else None;parts=out['parts'];out['polygon_m']=polygon
    floor_kind=details.get('floor_kind')
    if polygon and floor_kind in ('wood','tile') and m.get('floor'):
        parts.extend(_floor(polygon,floor_kind,m['floor']))
        report['applied'].append('선택 주방 영역의 '+('목재 패턴 바닥' if floor_kind=='wood' else '타일 패턴 바닥'))
    by_id={p.get('placement_id'):p for p in state.get('placements') or []}
    selected={w['wall_id'] for w in spec.get('walls') or []}
    for run in (state.get('kitchen_assembly') or {}).get('runs') or []:
        wid=run['wall_id']
        if wid not in selected or wid not in wall_info:continue
        info=wall_info[wid];fr=frame(info);wall=next((w for w in room.walls if w.wall_id==wid),None)
        if wall is None:continue
        height=(info.get('ceiling') or {}).get('mm')
        height=height/1000 if height else (wall.measured.height_m if wall.measured and wall.measured.height_m else wall.scanned.height_m)
        run_cabinets={c['placement_id']:c for c in run.get('cabinets') or []}
        upper=[by_id[c['placement_id']] for c in run_cabinets.values() if c.get('tier')=='wall' and c.get('placement_id') in by_id]
        if m.get('backsplash') and details.get('backsplash_pattern') in ('brick','vertical','solid'):
            for ct in (run.get('finishes') or {}).get('countertops') or []:
                box=ct.get('box')
                if not box:continue
                y0=(box.get('base_m') or 0)+box['size_m'][1]
                y1=min(y0+.55,height or y0)
                overlaps=[p.get('base_m') or 0 for p in upper if to_s(fr,p['center_xz'])[0]+p['size_m'][0]*500>ct['s0'] and to_s(fr,p['center_xz'])[0]-p['size_m'][0]*500<ct['s1']]
                if overlaps:y1=min(y1,*overlaps)
                if y1<=y0:continue
                rects=[[ct['s0']/1000,y0,ct['s1']/1000,y1]]
                members=set(info.get('wall_ids') or [wid])
                actual_walls={w.wall_id:w for w in room.walls}
                for opening in (o for o in room.openings if o.wall_id in members):
                    actual=actual_walls[opening.wall_id]
                    L=math.dist(actual.start,actual.end) or 1
                    u=[(actual.end[i]-actual.start[i])/L for i in (0,1)]
                    ends=[to_s(fr,[actual.start[i]+u[i]*at for i in (0,1)])[0]/1000 for at in (opening.offset_m,opening.offset_m+opening.width_m)]
                    cut=[min(ends),opening.sill_m,max(ends),opening.sill_m+opening.height_m]
                    rects=[r for rect in rects for r in _subtract(rect,cut)]
                for rect in rects:
                    for a,b,c,d in _tiles(rect,details['backsplash_pattern']):
                        center=from_s(fr,(a+c)*500,4)
                        p=_box(f'reference:backsplash:{len(parts)}','reference_backsplash',[center[0],(b+d)/2,center[1]],
                               [c-a,d-b,.006],fr['yaw']-math.pi/2,m['backsplash'],wall_id=wid,wall_range_mm=[a*1000,c*1000],pattern=details['backsplash_pattern'])
                        if polygon is None or _inside_box(p,polygon):parts.append(p)
        if (ref.get('finishPreferences') or {}).get('indirect_light'):
            for p in upper:
                if (p.get('cab') or {}).get('kind') not in ('wall','glass_wall'):continue
                w,_,d=p['size_m'];yaw=p['yaw_rad'];base=p.get('base_m') or 0
                if w<=.1 or base<=.92:continue
                x,z=p['center_xz'];off=d/2-.02
                light=_box(f'reference:light:{p["placement_id"]}','reference_light',
                           [x+math.cos(yaw)*off,base-.005,z+math.sin(yaw)*off],[w-.06,.008,.012],yaw-math.pi/2,
                           '#fff0ce',proposal=True,wall_id=wid)
                light['material']={'roughness':.4,'metallic':0,'emissive':'#ffe8bb'}
                module=run_cabinets[p['placement_id']]
                light['extras']['wall_range_mm']=[module['s0']+30,module['s0']+module['w']-30]
                if polygon is None or _inside_box(light,polygon):parts.append(light)
    if any(p['kind']=='reference_backsplash' for p in parts):
        report['applied'].append('실제 벽의 상판 위 백스플래시 (문·창 제외)')
    elif m.get('backsplash'):
        report['excluded'].append('선택 영역 안 실제 벽·상판·개구부 여유가 부족해 백스플래시를 생략했어요')
    if any(p['kind']=='reference_light' for p in parts):
        report['changed'].append('사진의 간접조명은 상부장 하부 조명 디자인 시안으로 표시했어요')
        label='간접조명 전원·배선·방열·고정 방식은 현장 확인이 필요해요 (표시용 시안)'
        report['unknown'].append(label)
        out['checks'].append({'code':'reference_lighting','label':label,'status':'check'})
    return out
