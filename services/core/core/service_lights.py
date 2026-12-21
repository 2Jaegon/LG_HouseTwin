"""조명 15종 계획 배치. preview/apply는 같은 최신 기하와 확인 정책을 거친다."""
from __future__ import annotations

import copy
import math
import secrets
from functools import lru_cache

from recommender import light_policy as policy
from recommender import pendant as P
from recommender.pose import _thick, _inward
from recommender.fit import DOOR_CATEGORIES, FitConfig, front_space
from recommender.door_clearance import door_front_requirement
from recommender.planfit import LOW_WALL_GAP_M
from . import config
from .kitchen_area import polygon_inside, room_outlines
from .decor import DECOR

_ABSENT=object()
FIELDS={'model','center_xz','table_id','support_id','wall_id','row_rad','spacing_mm','gap_mm','bottom_mm','height_mm',
        'length_mm','follow','on','snap_table','dry_run','site_checks','ceiling_void_mm'}


def _invalid(message):
    from .service import Invalid
    return Invalid(message)


@lru_cache(maxsize=1)
def light_catalog():
    return policy.load_catalog(config.ROOT/'data/lights')


class LightMixin:
    def light_models(self):
        return copy.deepcopy(light_catalog())

    def _light_model(self,key):
        model=next((x for x in light_catalog()['models'] if x['key']==key),None)
        if model is None:raise _invalid('모르는 조명 모델이에요')
        return model

    def _ceiling_data(self,p,room=None):
        data=copy.deepcopy(p['scene_state'].get('ceiling') or {})
        legacy=(p['scene_state'].get('kitchen') or {}).get('ceiling_mm')
        if 'base' not in data and legacy and not (p['scene_state'].get('kitchen_assembly') or {}).get('zone_id'):
            # 예전 맞춤장 편집기에서 넣은 천장 높이: 집 천장 높이로 보여 준다 (설계안 주방 영역이 있으면 그 영역 높이라 집 전체로 넓히지 않는다)
            data['base']={'mm':legacy,'ok':True,'confirmed':True,'src':'reported'}
        if 'base' not in data:
            walls=list(room.walls) if room else []
            measured=[w.measured.height_m for w in walls if w.measured and w.measured.height_m]
            scan=[(w.measured.height_m if w.measured and w.measured.height_m else w.scanned.height_m) for w in walls if (w.measured and w.measured.height_m) or w.scanned.height_m]
            confirmed=bool(walls and len(measured)==len(walls));values=measured if confirmed else scan
            if values:values=[v for v in values if v>=max(values)-LOW_WALL_GAP_M-1e-6]  # 난간·허리벽은 천장이 아니다 (3D 천장 walk.js ceilingHeight와 같은 규칙)
            mm=round(min(values)*1000) if values else None
            data['base']={'mm':mm,'ok':bool(mm),'confirmed':confirmed,'src':'measured' if confirmed else 'mixed' if measured else 'scan' if mm else 'unknown'}
        data.setdefault('zones',[])
        from recommender.ceiling_finish import surface_for_state
        surface=surface_for_state(p['scene_state'])
        if surface:
            derived={'id':'kitchen:'+surface['zone_id'],'kind':'ceiling','polygon_m':surface['polygon_m'],'height_mm':surface['height_m']*1000,
                     'source':surface['origin'],'confirmed':surface['confirmed'],'derived':True}
            data['zones']=[derived]+[z for z in data['zones'] if z.get('id')!=derived['id']]
        return data

    def ceiling_info(self,pid):
        p=self.get_project(pid);room=self._load_room(pid)
        env=self._light_env(p,room)
        return {**self._ceiling_data(p,room),'note':'천장 출처와 확인 상태를 보존해요. 경사 천장은 지원하지 않아요.',
                'range_mm':[1,10000],'mounts':{'walls':env['mount_walls'],'supports':env['supports']},'scene_state':copy.deepcopy(p['scene_state'])}

    def set_ceiling(self,pid,body):
        if set(body)-{'base_mm','base_source','base_confirmed','zones'}:raise _invalid('모르는 천장 입력 항목이에요')
        p=self.get_project(pid);room=self._load_room(pid);data=self._ceiling_data(p,room)
        if 'base_mm' in body:
            mm=body['base_mm']
            if mm is not None and (not policy._number(mm) or not 0<mm<=10000):raise _invalid('천장 높이를 양의 mm 값으로 입력해 주세요')
            source=body.get('base_source') or ('reported' if mm else 'unknown')
            confirmed=bool(body.get('base_confirmed',source not in ('scan','unknown'))) and mm is not None
            data['base']={'mm':mm,'ok':mm is not None,'src':str(source)[:40],'confirmed':confirmed}
        if 'zones' in body:
            zones=body['zones']
            if not isinstance(zones,list) or len(zones)>100:raise _invalid('천장 구역은 100개 이하 목록으로 입력해 주세요')
            clean=[]
            for index,z in enumerate(zones):
                poly=z.get('polygon_m');height=z.get('height_mm');kind=z.get('kind')
                if kind not in ('ceiling','beam','opening') or not isinstance(poly,list) or len(poly)<3 or len(poly)>100:
                    raise _invalid('천장 구역 종류와 다각형을 확인해 주세요')
                if any(not isinstance(q,(list,tuple)) or len(q)!=2 or not all(policy._number(v) for v in q) for q in poly):raise _invalid('천장 구역 좌표를 확인해 주세요')
                if kind!='opening' and (not policy._number(height) or not 0<height<=10000):raise _invalid('천장 구역 높이를 확인해 주세요')
                if not any(polygon_inside(poly,r,1e-6) for r in room_outlines(room)):raise _invalid('천장 구역이 방 밖으로 나가요')
                clean.append({'id':str(z.get('id') or f'cz{index+1}')[:80],'kind':kind,'polygon_m':copy.deepcopy(poly),
                              'height_mm':None if kind=='opening' else height,'label':str(z.get('label') or kind)[:80],
                              'source':str(z.get('source') or 'reported')[:40],'confirmed':z.get('confirmed') is True})
            if len({x['id'] for x in clean})!=len(clean):raise _invalid('천장 구역 id가 겹쳐요')
            data['zones']=clean
        p['scene_state']['ceiling']={**data,'zones':[z for z in data['zones'] if not z.get('derived')]}
        if 'base_mm' in body:self._kitchen_ceiling(room,p,data['base'])
        self._sync_lights(p)
        saved=self._save_project(p)
        return {**data,'project':saved,'scene_state':saved['scene_state']}

    def _kitchen_ceiling(self,room,p,base):
        """천장 높이는 한 곳(벽 고치기)에서만 고친다. 맞춤장 마감판·후드가 읽는 kitchen.ceiling_mm도 같은 값으로 맞추고 장을 다시 늘어놓는다."""
        kitchen=p['scene_state'].setdefault('kitchen',{})
        if base.get('confirmed') and base.get('mm'):kitchen['ceiling_mm']=round(base['mm'])
        else:kitchen.pop('ceiling_mm',None)
        if p['scene_state'].get('cab_runs'):
            if self._asm(p):self._asm_fit_ceiling(room,p)
            else:self._runs_sync(room,p)
            self._asm_refresh(room,p)

    def _light_env(self,p,room,skip=None):
        scene=p['scene_state'];boxes=[];supports=[];walls=[];mount_walls=[];doors=[];checks=[]
        hidden_walls=set(scene.get('hidden_walls') or [])
        for wall in room.walls:
            if wall.wall_id in hidden_walls:continue
            walls.append((tuple(wall.start),tuple(wall.end),_thick(wall)))
            frame=_inward(room,wall);normal=list(frame.v_axis)
            mount_walls.append({'id':wall.wall_id,'a':list(wall.start),'b':list(wall.end),'thickness_m':_thick(wall),'inward':normal,
                                'height_mm':((wall.measured.height_m if wall.measured and wall.measured.height_m else wall.scanned.height_m) or 0)*1000,'openings':[
                                    {'s0_mm':o.offset_m*1000,'s1_mm':(o.offset_m+o.width_m)*1000,'y0_mm':o.sill_m*1000,'y1_mm':(o.sill_m+o.height_m)*1000} for o in room.openings if o.wall_id==wall.wall_id]})
        candidates=[]
        for x in scene.get('placements') or []:
            if x.get('size_m') and x.get('center_xz') and x.get('sku') not in ('decor:rug','decor:window'):
                candidates.append(x)
        hidden=set(scene.get('hidden_objects') or [])
        poses=scene.get('object_poses') or {}
        for o in room.objects:
            if o.object_id in hidden:continue
            o=o.posed(poses.get(o.object_id))  # 옮긴 자리·바꾼 크기
            candidates.append({'placement_id':'obj:'+o.object_id,'sku':'scan:'+o.category,'center_xz':[o.position[0],o.position[2]],
                               'yaw_rad':o.yaw_rad+math.pi/2,'size_m':[o.bbox_m.w,o.bbox_m.h,o.bbox_m.d],
                               'base_m':o.position[1]-o.bbox_m.h/2})
        for x in candidates:
            w,h,d=x['size_m'];row=(x.get('yaw_rad') or 0)-math.pi/2;base=(x.get('base_m') or 0)*1000
            sku=x.get('sku') or '';cab=x.get('cab') or {};category=sku[5:] if sku.startswith('scan:') else 'island' if (cab.get('parts') or {}).get('island') else None
            decor=DECOR.get(sku[6:],{}) if sku.startswith('decor:') else {}
            if sku.startswith('decor:'):label=decor.get('label') or '맞춤가구'
            elif sku.startswith('scan:'):
                from .service_groups import OBJECT_KO
                label=OBJECT_KO.get(category,'기존 가구')
            else:
                try:product=self.catalog.get(sku);label=getattr(product,'name','가전');category=product.category
                except KeyError:label='가전'
            box={'id':x['placement_id'],'label':label,'sku':sku,'category':category,'c':list(x['center_xz']),'yaw':row,'w':w,'d':d,'z0_mm':base,'z1_mm':base+h*1000}
            boxes.append(box)
            if sku in ('decor:table','decor:islandtable','decor:island','decor:storage','decor:tvstand','decor:console','scan:table','scan:storage') or cab or decor.get('v2_category') in ('dining_table','island'):
                supports.append({**box,'kind':'surface','height_mm':base+h*1000})
            if base>0 and (cab or sku in ('decor:shelf','decor:wallcab')):
                supports.append({**box,'kind':'underside','height_mm':base})
            # 천장 수납·후면·상판 확장도 실제 부재 상자로 검사한다.
            for part in (cab.get('ceiling_finish') or {}).get('parts',[])+(cab.get('rear_finish') or {}).get('parts',[])+cab.get('worktop_extension_parts',[]):
                b=part['box'];cx,cz=P._to_world(tuple(x['center_xz']),row,(b[0]+b[3])/2,(b[2]+b[5])/2)
                boxes.append({'id':x['placement_id']+':'+part.get('name','part'),'label':'가구 마감 부재','c':[cx,cz],'yaw':row,'w':(b[3]-b[0])/1000,'d':(b[5]-b[2])/1000,'z0_mm':base+b[1],'z1_mm':base+b[4]})
            # 모델별 요구 front가 있으면 문·사용 공간도 장애물로 보존한다.
            front=x.get('required_front_m') or (x.get('env_m') or {}).get('front') or 0
            if not sku.startswith(('decor:','scan:')):
                try:product=self.catalog.get(sku)
                except KeyError:product=None
                if product and product.category in DOOR_CATEGORIES:
                    cfg=getattr(self,'fit_cfg',None) or FitConfig()
                    mm,assumed=front_space(product,cfg)
                    if product.category=='dishwasher':
                        requirement=door_front_requirement(product,(getattr(self,'cab_rules',{}) or {}).get(sku))
                        if requirement['confirmed']:mm,assumed=requirement['mm'],False
                    if mm is None:mm,assumed=product.door_swing_mm or cfg.front_default_mm,product.door_swing_mm is None
                    front=max(front,mm/1000)
                    if assumed:checks.append({'code':'appliance_door_unknown','level':'check','label':'가전 문 열림 공간은 프로젝트 가정으로 예약했어요. 실제 모델 규격 확인이 필요해요'})
            if front:
                f=[math.cos(x.get('yaw_rad') or 0),math.sin(x.get('yaw_rad') or 0)]
                doors.append({**box,'label':'가전 문·사용 공간','c':[box['c'][i]+f[i]*(d+front)/2 for i in (0,1)],'d':front})
        for opening in room.openings:
            if opening.type not in ('door','opening') or not opening.wall_id or opening.wall_id in hidden_walls:continue
            wall=room.wall(opening.wall_id);length=math.dist(wall.start,wall.end)
            if not length:continue
            u=[(wall.end[i]-wall.start[i])/length for i in (0,1)];n=[-u[1],u[0]]
            depth=opening.width_m/2 if opening.hinge=='both' else opening.width_m
            for sign in ([1] if opening.swing=='left' else [-1] if opening.swing=='right' else [-1,1]):
                c=[wall.start[i]+u[i]*(opening.offset_m+opening.width_m/2)+sign*n[i]*depth/2 for i in (0,1)]
                doors.append({'id':opening.opening_id,'label':'문 열림·출입 공간','c':c,'yaw':math.atan2(u[1],u[0]),'w':opening.width_m,'d':depth,'z0_mm':opening.sill_m*1000,'z1_mm':(opening.sill_m+opening.height_m)*1000})
        for beam in room.beams or []:
            length=math.dist(beam.start,beam.end);boxes.append({'id':beam.beam_id if hasattr(beam,'beam_id') else 'beam','label':'보','c':[(beam.start[i]+beam.end[i])/2 for i in (0,1)],'yaw':math.atan2(beam.end[1]-beam.start[1],beam.end[0]-beam.start[0]),'w':length,'d':beam.thickness_m,'z0_mm':beam.bottom_m*1000,'z1_mm':beam.top_m*1000})
        for light in scene.get('ceiling_lights') or []:
            if light.get('light_id')==skip:continue
            m=self._light_model(light['model'])
            for lp in light.get('lamps') or []:
                if lp.get('bottom_mm') is not None:
                    boxes.append({'id':light['light_id'],'label':'다른 조명','c':lp['anchor_xz'],'yaw':light.get('row_rad') or 0,'w':m['shade']['w_mm']/1000,'d':m['shade']['d_mm']/1000,'z0_mm':lp['bottom_mm'],'z1_mm':lp['ceiling_mm']})
            bounds=light.get('bounds_mm')
            if bounds:boxes.append({'id':light['light_id'],'label':'다른 조명','c':light['center_xz'],'yaw':light.get('row_rad') or 0,'w':(bounds['max'][0]-bounds['min'][0])/1000,'d':(bounds['max'][2]-bounds['min'][2])/1000,'z0_mm':bounds['min'][1],'z1_mm':bounds['max'][1]})
        return {'polygons':room_outlines(room),'walls':walls,'boxes':boxes,'supports':supports,'mount_walls':mount_walls,'door_sweeps':doors,
                'walkways':copy.deepcopy(scene.get('walkway_polygons_m') or []),'checks':checks}

    def _solve_light(self,p,room,L):
        model=self._light_model(L['model']);env=self._light_env(p,room,L.get('light_id'));ceiling=self._ceiling_data(p,room)
        setup=copy.deepcopy(L)
        if model['place']=='pendant':
            if L.get('table_id'):
                host=next((s for s in env['supports'] if s['id']==L['table_id'] and s['kind']=='surface'),None)
                if host:
                    fr={'c':host['c'],'long_rad':host['yaw'],'top_mm':host['height_mm']}
                    key=[*host['c'],host['yaw'],host['height_mm']]
                    if L.get('follow') and L.get('rel') and L.get('table_key')!=key:
                        center,row=P.follow_pose(fr,L['rel']);L['center_xz']=list(center);L['row_rad']=row;setup.update(center_xz=list(center),row_rad=row)
                    if L.get('follow'):
                        L['rel']=P.rel_to_table(fr,tuple(L['center_xz']),L.get('row_rad') or 0);L['table_key']=key
                    setup.update(mode='table',top_mm=host['height_mm'],gap_mm=L.get('gap_mm') or 800)
                    env['table']={'c':host['c'],'yaw':host['yaw'],'w':host['w'],'d':host['d'],'top_mm':host['height_mm']}
                else:return {'state':'blocked','geometry_state':'blocked','can_place':False,'installation_verified':False,'issues':[{'code':'support_required','level':'no','label':'연결한 식탁·아일랜드가 없어요'}],'lamps':[]}
            elif setup.get('bottom_mm') is None:
                first=policy.evaluate(model,{**setup,'mode':'free','bottom_mm':None},ceiling,env)
                heights=[x['anchor_y_mm'] for x in first.get('lamps') or [] if x.get('anchor_y_mm') is not None]
                if len(heights)!=model['lamps']:return first
                setup['bottom_mm']=min(heights)-model['fixed_mm']-300
            L['bottom_mm']=setup.get('bottom_mm');L['mode']=setup.get('mode') or 'free'
        return policy.evaluate(model,setup,ceiling,env)

    @staticmethod
    def _apply_light(L,res):
        for key in ('lamps','position_y_mm','bounds_mm','length_mm','spacing_mm','bottom_target_mm','state','geometry_state','installation_state','installation_verified','issues','ceiling'):
            if key in res:L[key]=copy.deepcopy(res[key])

    def _sync_lights(self,p):
        if not (p.get('scene_state') or {}).get('ceiling_lights') or not p.get('scan'):return
        room=self._load_room(p['project_id'])
        for L in p['scene_state']['ceiling_lights']:
            trial=copy.deepcopy(L);res=self._solve_light(p,room,trial)
            if res['can_place']:self._apply_light(trial,res);L.clear();L.update(trial)
            else:
                L['state']=res['state'];L['geometry_state']=res['geometry_state'];L['issues']=copy.deepcopy(res['issues']);L['installation_verified']=False
                if res['geometry_state']=='need_ceiling':L['lamps']=[];L['position_y_mm']=None

    def _light_input(self,body,creating=False):
        if not isinstance(body,dict) or set(body)-FIELDS:raise _invalid('모르는 조명 입력 항목이에요')
        if creating and not isinstance(body.get('model'),str):raise _invalid('조명 모델을 선택해 주세요')
        if not creating and 'model' in body:raise _invalid('조명 모델은 새 배치에서 선택해 주세요')
        for key in ('row_rad','spacing_mm','gap_mm','bottom_mm','height_mm','length_mm','ceiling_void_mm'):
            if body.get(key) is not None and not policy._number(body[key]):raise _invalid('조명 치수는 유한한 숫자여야 해요')
        if body.get('center_xz') is not None and (not isinstance(body['center_xz'],(list,tuple)) or len(body['center_xz'])!=2 or not all(policy._number(v) for v in body['center_xz'])):raise _invalid('조명 평면 위치를 확인해 주세요')
        return copy.deepcopy(body)

    def _light_result(self,p,L,res,dry_run):
        if not res['can_place']:return {'applied':False,'check':res,'light':L,'scene_state':copy.deepcopy(p['scene_state'])}
        self._apply_light(L,res)
        ls=p['scene_state'].setdefault('ceiling_lights',[])
        old=next((x for x in ls if x['light_id']==L['light_id']),None)
        if old is None:ls.append(L)
        else:old.clear();old.update(L)
        if dry_run:return {'applied':False,'check':res,'light':L,'scene_state':copy.deepcopy(p['scene_state'])}
        saved=self._save_project(p)
        return {'applied':True,'check':res,'light':L,'scene_state':copy.deepcopy(saved['scene_state']),'project':saved}

    def place_light(self,pid,body):
        args=self._light_input(body,True);p=self.get_project(pid);room=self._load_room(pid);model=self._light_model(args['model'])
        if len(p['scene_state'].get('ceiling_lights') or [])>=40:raise _invalid('조명은 40개까지 배치할 수 있어요')
        env=self._light_env(p,room);host_id=args.get('table_id') or args.get('support_id')
        host=next((x for x in env['supports'] if x['id']==host_id),None)
        center=args.get('center_xz') or (host['c'] if host else None)
        if center is None:raise _invalid('조명을 놓을 위치를 선택해 주세요')
        row=args.get('row_rad')
        if row is None and args.get('wall_id'):
            wall=next((x for x in env['mount_walls'] if x['id']==args['wall_id']),None)
            if wall:row=math.atan2(-wall['inward'][0],wall['inward'][1])
        L={**args,'light_id':'lt_'+secrets.token_hex(5),'place':model['place'],'center_xz':list(center),'row_rad':row if row is not None else (host['yaw'] if host else 0),
           'on':args.get('on',True),'installation_verified':False}
        L.pop('dry_run',None)
        res=self._solve_light(p,room,L)
        return self._light_result(p,L,res,args.get('dry_run',True) is not False)

    def update_light(self,pid,lid,body):
        args=self._light_input(body);p=self.get_project(pid);room=self._load_room(pid)
        old=next((x for x in p['scene_state'].get('ceiling_lights') or [] if x['light_id']==lid),None)
        if old is None:raise _invalid('조명을 찾을 수 없어요')
        L=copy.deepcopy(old);L.update({k:v for k,v in args.items() if k!='dry_run'})
        if any(k in args for k in ('center_xz','row_rad','follow','table_id')):L.pop('rel',None);L.pop('table_key',None)
        res=self._solve_light(p,room,L)
        return self._light_result(p,L,res,args.get('dry_run',True) is not False)

    def delete_light(self,pid,lid):
        p=self.get_project(pid)
        if not any(x['light_id']==lid for x in p['scene_state'].get('ceiling_lights') or []):raise _invalid('조명을 찾을 수 없어요')
        p['scene_state']['ceiling_lights']=[x for x in p['scene_state']['ceiling_lights'] if x['light_id']!=lid]
        saved=self._save_project(p)
        return {'applied':True,'scene_state':copy.deepcopy(saved['scene_state']),'project':saved}
