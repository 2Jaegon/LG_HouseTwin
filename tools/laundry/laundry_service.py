"""Additive local Service extension; all project writes stay in Service methods."""
import copy,json,math,threading
from pathlib import Path
from local_bootstrap import ROOT
from dishwasher_service import DishwasherService,DishwasherCatalog
from core.models import Product
from core.service import Invalid
from recommender.pose import PoseResult,rect,overlaps,wall_rect,inside_room
from recommender.fit import Verdict
from laundry_installation import evaluate,compatibility,finite
from laundry_commerce import commerce_context,current_record,korea_date
from laundry_field_installation import decorate_checks
from laundry_stacking import stacking_profile,stacking_choices,for_selection,stacking_pair
DIR=ROOT/'dist/catalog/lg/laundry'
CONTRACTS={p.stem:json.loads(p.read_text('utf8')) for p in DIR.glob('*.json') if p.stem not in ['compatibility','commerce','site-installation-rules']}
TABLE=json.loads((DIR/'compatibility.json').read_text('utf8'))
COMMERCE=json.loads((DIR/'commerce.json').read_text('utf8')) if (DIR/'commerce.json').exists() else {'records':{},'offers':{}}
def default_motion_state(sku):
    c=CONTRACTS[sku]
    return {'door_angles':{d['key']:0 for d in c['motion']['preview'].get('doors',[])}} if c['category']=='wash_tower' else {'door_deg':0}

class LaundryCatalog(DishwasherCatalog):
    def __init__(self):
        super().__init__()
        existing={p.sku:p for p in self.products}
        for sku,m in CONTRACTS.items():
            existing[sku]=Product(sku=sku,name=m['name'],category=m['category'],zone_fit=['laundry'],install_type='freestanding',product_dims_mm=dict(zip(['w','h','d'],[m['outer_dimensions_mm'][a] for a in ['width','height','depth']])),cmf_options=[{'color':m['finish']['name'],'material':'도장 / 글라스','hex_approx':m['finish']['hex_approx']}],source_url=m['sources']['product']['url'],source_checked_at=m['sources']['product']['checked_at'],model_3d=m['asset']['file'],spec_notes=['개폐·직렬 조립은 미리보기. 설치 조건 별도 확인.'])
        self.products=list(existing.values());self._laundry_families=None
    def families(self):
        if self._laundry_families is None:
            fs=[f for f in super().families() if not any(v['sku'] in CONTRACTS for v in f['variants'])]
            for gid in sorted(set(m['geometry_group'] for m in CONTRACTS.values())):
                ms=[m for m in CONTRACTS.values() if m['geometry_group']==gid and m['commerce'].get('purchase_catalog_visible',True)]
                if not ms:continue
                first=ms[0]
                fs.append({'family_id':'laundry-'+gid,'name':first['name'],'category':first['category'],'demo_only':False,'product_dims_mm':dict(zip(['w','h','d'],[first['outer_dimensions_mm'][a] for a in ['width','height','depth']])),'variants':[{'sku':m['sku'],'color':m['finish']['name'],'material':'도장 / 글라스','hex':m['finish']['hex_approx'],'stacking':stacking_profile(m,CONTRACTS,TABLE)} for m in ms]})
            self._laundry_families=fs
        return self._laundry_families
class LaundryService(DishwasherService):
    def __init__(self,storage=None):
        super().__init__(storage=storage);self.catalog=LaundryCatalog();self._laundry_lock=threading.RLock()
    def _judge(self,room,p,prod,pose,exclude=None):
        if prod.sku not in CONTRACTS:return super()._judge(room,p,prod,pose,exclude)
        dims=CONTRACTS[prod.sku]['outer_dimensions_mm'];size=[dims[a]/1000 for a in ['width','height','depth']];shape=rect(pose.center_xz,pose.yaw_rad-math.pi/2,size[0],size[2]);reasons=[]
        def hit(code,ref):reasons.append({'code':code,'ref':ref,'label':'닫힌 본체와 현재 도면 외곽이 겹칩니다.','verdict':'no_fit'})
        if not all(inside_room(room,q) for q in shape):hit('outside_room',None)
        for w in room.walls:
            if overlaps(shape,wall_rect(w)):hit('hits_wall',w.wall_id)
        current=next((x for x in p['scene_state']['placements'] if x['placement_id']==exclude),{});elev=current.get('elevation_m',0)
        hidden=set(self._hidden(p))
        for o in room.objects:
            if o.object_id not in hidden and o.position[1]+o.bbox_m.h/2>elev and o.position[1]-o.bbox_m.h/2<elev+size[1] and overlaps(shape,rect((o.position[0],o.position[2]),o.yaw_rad,o.bbox_m.w,o.bbox_m.d)):hit('overlaps_object',o.object_id)
        for x in p['scene_state']['placements']:
            if x['placement_id']==exclude:continue
            if current.get('laundry_group_id') and x.get('laundry_group_id')==current['laundry_group_id'] and current.get('laundry_mode')=='stacked':continue
            if x.get('elevation_m',0)>=elev+size[1] or x.get('elevation_m',0)+x['size_m'][1]<=elev:continue
            if overlaps(shape,rect(x['center_xz'],x['yaw_rad']-math.pi/2,x['size_m'][0],x['size_m'][2])):hit('overlaps_placement',x['placement_id'])
        reasons.append({'code':'laundry_installation','label':'통합 설치 결과에서 조합 호환·현장·개폐 근거를 확인하세요.','verdict':'unknown'})
        return PoseResult(Verdict.NO_FIT if any(r['verdict']=='no_fit' for r in reasons) else Verdict.UNKNOWN,pose,reasons,shape,shape,tuple(size))
    def _refresh_laundry_groups(self,p):
        if hasattr(self,'catalog') and hasattr(self,'_laundry_lock'):
            for g in p.get('laundry_groups',{}).values():
                members=[self._find_placement(p,i) for i in g['members']];cs=[CONTRACTS[x['sku']] for x in members];poses=[]
                for x in members:
                    # World pose: yaw=0 faces +X; GLB faces +Z.
                    poses.append({'origin_mm':[x['center_xz'][0]*1000,x.get('elevation_m',0)*1000,x['center_xz'][1]*1000],'yaw_rad':math.pi/2-x['yaw_rad']})
                result=evaluate(cs,{**g,'poses':poses},g.get('site',{}),TABLE)
                result['stacking']=for_selection(cs[0],cs[1],TABLE,g.get('kit'),g.get('configuration')) if len(cs)==2 else stacking_profile(cs[0],CONTRACTS,TABLE)
                geometry_violations=[r for x in members for r in x.get('reasons',[]) if r.get('code') in ['outside_room','hits_wall','overlaps_object','overlaps_placement']]
                if geometry_violations:result['site']['status']='no_fit';result['site']['label']='현재 조건에서 불가';result['site']['checks'].append({'id':'scene_closed_interference','status':'no_fit','reason':'현재 도면에서 닫힌 본체 간섭','source':'current scene geometry','details':geometry_violations})
                result['site']['checks']=decorate_checks(result['site']['checks']);result['site']['groups']={label:[r['id'] for r in result['site']['checks'] if r['status']==status] for status,label in [('pass','공간 충족'),('conditional','추가 작업 필요'),('no_fit','현재 조건 불가'),('unknown','확인 필요')]}
                result['commerce']=commerce_context([x['sku'] for x in members],g,COMMERCE,result)
                result['purchase_eligible']=[r['purchase_allowed'] for r in result['commerce']['unit_sales']]
                g['commerce']=copy.deepcopy(result['commerce']);g['purchase_offer_sku']=result['commerce']['offer_sku'] if g['mode']=='stacked' and (result['commerce'].get('components') or {}).get('kit')==g.get('kit') else None
                g['result']=result
                for x in members:x['laundry_result']=result;x['verdict']=result['site']['status']
    def get_project(self,pid):
        # Recompute returned data, without rewriting old user projects on read.
        p=super().get_project(pid);self._refresh_laundry_groups(p);return p
    def _save_project(self,p):
        self._refresh_laundry_groups(p);return super()._save_project(p)
    def _new_single(self,p,x):
        mode='one_body' if CONTRACTS[x['sku']]['category']=='wash_tower' else 'standalone';gid='laundry-'+x['placement_id'];p.setdefault('laundry_groups',{})[gid]={'id':gid,'members':[x['placement_id']],'mode':mode,'kit':None,'site':{}};x.update(laundry_group_id=gid,laundry_mode=mode,laundry_state=default_motion_state(x['sku']),elevation_m=0)
    def place_at(self,pid,sku,*args,**kwargs):
        with self._laundry_lock:
            out=super().place_at(pid,sku,*args,**kwargs)
            if sku in CONTRACTS:
                p=self.get_project(pid);x=self._find_placement(p,out['placement']['placement_id']);self._new_single(p,x);self._save_project(p);out=self.get_project(pid);out['placement']=self._find_placement(out,x['placement_id']);return out
            return out
    def laundry_data(self,pid,plid):
        p=self.get_project(pid);x=self._find_placement(p,plid)
        if x['sku'] not in CONTRACTS:raise Invalid('이번 세탁·건조 전달 대상이 아닙니다.')
        g=p.get('laundry_groups',{}).get(x.get('laundry_group_id'))
        result=copy.deepcopy(g.get('result')) if g else None
        if result:
            result['commerce']=commerce_context(result['skus'],g,COMMERCE,result)
            result['purchase_eligible']=[r['purchase_allowed'] for r in result['commerce']['unit_sales']]
        offers=[{'sku':o['sku'],'components':o['components'],'purpose':o['purpose'],'set_sale':current_record(o['set_sale'],korea_date())} for o in COMMERCE.get('offers',{}).values()]
        return {'contract':CONTRACTS[x['sku']],'state':x.get('laundry_state',default_motion_state(x['sku'])),'group':g,'result':result,'offers':offers,'stacking':stacking_choices(CONTRACTS[x['sku']],p['scene_state']['placements'],plid,CONTRACTS,TABLE,g or {}),'members':[{**{k:y.get(k) for k in ['placement_id','sku','center_xz','yaw_rad','elevation_m','laundry_state']},'preview_angle_deg':CONTRACTS[y['sku']]['motion']['preview']['angle_deg'],'preview_doors':copy.deepcopy(CONTRACTS[y['sku']]['motion']['preview'].get('doors',[]))} for y in p['scene_state']['placements'] if g and y['placement_id'] in g['members']]}
    def set_laundry(self,pid,plid,body):
        with self._laundry_lock:
            p=self.get_project(pid);x=self._find_placement(p,plid)
            if x['sku'] not in CONTRACTS:raise Invalid('해당 배치는 세탁·건조 모델이 아닙니다.')
            if set(body)-{'state','mode','partner_id','kit','site','offer_sku'}:raise Invalid('알 수 없는 입력 필드')
            if CONTRACTS[x['sku']]['category']=='wash_tower' and (body.get('offer_sku') or body.get('partner_id') or body.get('kit')):raise Invalid('워시타워는 원바디 한 제품이며 단품 세트·짝 제품·별도 직렬 키트로 바꾸지 않습니다.')
            if 'offer_sku' in body:
                offer=COMMERCE.get('offers',{}).get(body['offer_sku'])
                if not offer:raise Invalid('공식 구성 근거가 없는 세트입니다.')
                old=p['laundry_groups'][x['laundry_group_id']];other_id=body.get('partner_id') or next((i for i in old['members'] if i!=plid),None)
                if not other_id or other_id==plid:raise Invalid('교체할 짝 제품을 선택해 주세요.')
                partner=self._find_placement(p,other_id)
                if partner['sku'] not in CONTRACTS or {CONTRACTS[partner['sku']]['category'],CONTRACTS[x['sku']]['category']}!={'washer','dryer'}:raise Invalid('세탁기와 건조기 한 대씩 필요합니다.')
                for member in [x,partner]:
                    category=CONTRACTS[member['sku']]['category'];sku=offer['components']['lower' if category=='washer' else 'upper'];m=CONTRACTS[sku]
                    member.update(sku=sku,size_m=[m['outer_dimensions_mm'][a]/1000 for a in ['width','height','depth']],color=m['finish']['name'],hex=m['finish']['hex_approx'],laundry_state=default_motion_state(sku))
                body={**body,'mode':'stacked','partner_id':other_id,'kit':offer['components']['kit'],'site':{}};body.pop('offer_sku')
            if 'state' in body:
                st=body['state']
                if not isinstance(st,dict):raise Invalid('문 개폐 상태는 객체여야 합니다.')
                contract=CONTRACTS[x['sku']]
                if contract['category']=='wash_tower':
                    channels={d['key']:d['angle_deg'] for d in contract['motion']['preview'].get('doors',[])};angles=st.get('door_angles')
                    if set(st)!={'door_angles'} or set(channels)!={'washer','dryer'} or not isinstance(angles,dict) or set(angles)!=set(channels) or any(not finite(a) or not 0<=a<=channels[k] for k,a in angles.items()):raise Invalid('원바디 두 문의 시각화 각도를 각각 확인하세요.')
                    x['laundry_state']={'door_angles':copy.deepcopy(angles)}
                else:
                    a=st.get('door_deg');limit=contract['motion']['preview']['angle_deg']
                    if set(st)!={'door_deg'} or not finite(a) or not 0<=a<=limit:raise Invalid('시각화 문 각도가 범위를 벗어났습니다.')
                    x['laundry_state']={'door_deg':a}
            g=p['laundry_groups'][x['laundry_group_id']]
            if 'mode' in body:
                mode=body['mode']
                if mode not in ['standalone','parallel','stacked','one_body']:raise Invalid('배치 방식이 올바르지 않습니다.')
                if (CONTRACTS[x['sku']]['category']=='wash_tower')!=(mode=='one_body'):raise Invalid('워시타워는 별도 원바디 방식으로만 판정합니다.')
                partner_id=body.get('partner_id') or next((i for i in g['members'] if i!=plid),None)
                members=[x]
                if mode not in ['standalone','one_body']:
                    if not partner_id or partner_id==plid:raise Invalid('짝 제품을 선택해 주세요.')
                    partner=self._find_placement(p,partner_id)
                    if partner['sku'] not in CONTRACTS or {CONTRACTS[partner['sku']]['category'],CONTRACTS[x['sku']]['category']}!={'washer','dryer'}:raise Invalid('세탁기와 건조기 한 대씩 선택해 주세요.')
                    members.append(partner);members.sort(key=lambda a:CONTRACTS[a['sku']]['category']!='washer')
                    if mode=='stacked':
                        check=stacking_pair(CONTRACTS[members[0]['sku']],CONTRACTS[members[1]['sku']],TABLE,body.get('kit'),g.get('configuration'))
                        if check['status']!='confirmed':raise Invalid(check['label']+' · '+check['reason']+' 단독 또는 나란히 배치를 사용하세요.')
                        if not check['required_kit']:raise Invalid('정확한 조합의 설치 키트 확인이 필요합니다.')
                oldids={m.get('laundry_group_id') for m in members}
                for oldid in oldids:
                    old=p['laundry_groups'].pop(oldid,None)
                    if old:
                        for mid in old['members']:
                            if mid not in [m['placement_id'] for m in members]:
                                other=self._find_placement(p,mid);other.pop('laundry_kit_visual',None);self._new_single(p,other)
                gid='laundry-'+members[0]['placement_id'];g={'id':gid,'members':[m['placement_id'] for m in members],'mode':mode,'kit':None,'site':copy.deepcopy(g.get('site',{}))};p['laundry_groups'][gid]=g
                anchor=members[0];front=(math.cos(anchor['yaw_rad']),math.sin(anchor['yaw_rad']));right=(math.sin(anchor['yaw_rad']),-math.cos(anchor['yaw_rad']))
                for i,m in enumerate(members):
                    m.update(laundry_group_id=gid,laundry_mode=mode,elevation_m=1.005 if mode=='stacked' and i else 0);m.pop('laundry_kit_visual',None)
                    if i:m['center_xz']=[anchor['center_xz'][j]+(.8*right[j] if mode=='parallel' else 0) for j in [0,1]];m['yaw_rad']=anchor['yaw_rad']
                if mode=='stacked':anchor['laundry_kit_visual']={'thickness_m':.015,'width_m':.7,'depth_m':.7,'preview_only':True};g['assembly_preview']=True
            if 'kit' in body:
                if g['mode']!='stacked' and body['kit'] is not None:raise Invalid('직렬 배치에서만 키트를 선택할 수 있습니다.')
                if body['kit'] not in [None,'WMKITG','WMKITE','WMKITK','WMKITE1']:raise Invalid('확인되지 않은 키트 코드')
                g['kit']=body['kit']
            if 'site' in body:
                if not isinstance(body['site'],dict) or len(json.dumps(body['site'],allow_nan=False))>100000:raise Invalid('현장 입력 형식 또는 크기가 올바르지 않습니다.')
                for axis,row in body['site'].get('space',{}).items():
                    if axis not in ['width','height','depth'] or not isinstance(row,dict) or (row.get('value_mm') is not None and (not finite(row['value_mm']) or row['value_mm']<=0)):raise Invalid('유효 공간 치수 입력이 올바르지 않습니다.')
                for ob in body['site'].get('obstacles',[]):
                    if not isinstance(ob,dict) or any(not isinstance(ob.get(k),list) or len(ob[k])!=3 or not all(finite(v) for v in ob[k]) for k in ['min_mm','max_mm']) or any(ob['min_mm'][i]>=ob['max_mm'][i] for i in range(3)):raise Invalid('장애물 외곽 입력이 올바르지 않습니다.')
                # Persist provenance and unknowns without filling defaults.
                g['site']=copy.deepcopy(body['site'])
            self._rejudge_all(self.get_room(pid),p);self._save_project(p);return self.laundry_data(pid,plid)
    def move_placement(self,pid,placement_id,center_xz=None,yaw_rad=None,snap=True,color=None,sku=None):
        with self._laundry_lock:
            p=self.get_project(pid);x=self._find_placement(p,placement_id)
            if x['sku'] not in CONTRACTS:return super().move_placement(pid,placement_id,center_xz,yaw_rad,snap,color,sku)
            if sku and (sku not in CONTRACTS or CONTRACTS[sku]['geometry_group']!=CONTRACTS[x['sku']]['geometry_group']):raise Invalid('같은 형상 그룹의 확인된 SKU만 변경할 수 있습니다.')
            if sku:x['sku']=sku;x['hex']=CONTRACTS[sku]['finish']['hex_approx'];x['color']=CONTRACTS[sku]['finish']['name']
            g=p['laundry_groups'][x['laundry_group_id']];cx,cz=x['center_xz'];oldyaw=x['yaw_rad'];newyaw=oldyaw if yaw_rad is None else yaw_rad;newc=x['center_xz'] if center_xz is None else center_xz
            if len(newc)!=2 or not all(finite(v) for v in [*newc,newyaw]):raise Invalid('위치·회전은 유한한 값이어야 합니다.')
            angle=newyaw-oldyaw
            for mid in g['members']:
                m=self._find_placement(p,mid);dx,dz=m['center_xz'][0]-cx,m['center_xz'][1]-cz;m['center_xz']=[newc[0]+dx*math.cos(angle)-dz*math.sin(angle),newc[1]+dx*math.sin(angle)+dz*math.cos(angle)];m['yaw_rad']+=angle
            self._rejudge_all(self.get_room(pid),p);self._save_project(p);out=self.get_project(pid);out['placement']=self._find_placement(out,placement_id);return out
    def delete_placement(self,pid,placement_id):
        with self._laundry_lock:
            p=self.get_project(pid);x=self._find_placement(p,placement_id);gid=x.get('laundry_group_id')
            if gid:
                g=p['laundry_groups'].pop(gid)
                for mid in g['members']:
                    if mid!=placement_id:
                        m=self._find_placement(p,mid);m.pop('laundry_kit_visual',None);self._new_single(p,m)
                self._save_project(p)
            return super().delete_placement(pid,placement_id)
    def results(self,pid):
        r=super().results(pid);r['laundry_results']={gid:self.laundry_data(pid,g['members'][0])['result'] for gid,g in self.get_project(pid).get('laundry_groups',{}).items()};return r
    def laundry_purchase_context(self,pid,plid):return self.laundry_data(pid,plid)['result']
    def laundry_hownee_context(self,pid,plid):return self.laundry_data(pid,plid)['result']
