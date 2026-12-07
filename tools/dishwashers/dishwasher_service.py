"""Narrow HouseTwin local adapter. All writes stay in core.service.Service methods."""
import copy,json,math,threading
from pathlib import Path
from local_service import LocalService,LocalCatalog,cabinet_alignment
from local_bootstrap import ROOT
from core.models import Product
from core.service import Invalid
from dishwasher_installation import evaluate,minimum

META_DIR=ROOT/'dist/catalog/lg/dishwashers'
CONTRACTS={m['sku']:m for m in [json.loads(p.read_text('utf8')) for p in META_DIR.glob('*.json')]}

class DishwasherCatalog(LocalCatalog):
    def __init__(self):
        super().__init__();retained={p.sku:p for p in self.products}
        for sku,m in sorted(CONTRACTS.items(),key=lambda x:x[1]['sequence']):
            retained[sku]=Product(sku=sku,name=m['name'],category='dishwasher',zone_fit=['kitchen'],install_type='built_in',product_dims_mm={'w':m['outer_dimensions_mm']['width'],'h':m['outer_dimensions_mm']['height'],'d':m['outer_dimensions_mm']['depth']},cmf_options=[{'color':m['finish']['name'],'material':m['finish'].get('material'),'hex_approx':m['finish']['hex_approx']}],source_url=m['sources']['product']['url'],source_checked_at=m['sources']['product']['checked_at'],model_3d=m['asset']['file'],spec_notes=['문·래크 동작은 시각화 추정. 공식 설치 판정은 분리된 결과 카드 참조.'])
        # Retain any pre-existing non-target keys, preserve requested SKU order.
        self.products=[retained[s] for s in sorted(CONTRACTS,key=lambda s:CONTRACTS[s]['sequence'])]+[p for s,p in retained.items() if s not in CONTRACTS]
        self._dishwasher_families=None
    def families(self):
        if self._dishwasher_families is None:
            families=[];groups={}
            for p in self.products:
                m=CONTRACTS.get(p.sku)
                if not m:continue
                # Keep SKU rows separate when features differ. True visual color variants share a family.
                gid=m['geometry_group'];f=groups.get(gid)
                if f is None:
                    f={'family_id':'dishwasher-'+gid,'name':p.name,'category':'dishwasher','demo_only':False,'product_dims_mm':p.product_dims_mm.model_dump(),'variants':[]};groups[gid]=f;families.append(f)
                f['variants'].append({'sku':p.sku,'color':m['finish']['name'],'material':m['finish'].get('material'),'hex':m['finish']['hex_approx']})
            for p in self.products:
                if p.sku not in CONTRACTS:families.append({'family_id':p.sku,'name':p.name,'category':p.category,'demo_only':False,'product_dims_mm':p.product_dims_mm.model_dump() if p.product_dims_mm else {},'variants':[{'sku':p.sku,'color':None,'material':None,'hex':None}]})
            self._dishwasher_families=families
        return self._dishwasher_families

class DishwasherService(LocalService):
    def __init__(self,storage=None):
        super().__init__(storage=storage);self.catalog=DishwasherCatalog();self._dishwasher_write_lock=threading.RLock()
    def place_at(self,*args,**kwargs):
        with self._dishwasher_write_lock:return super().place_at(*args,**kwargs)
    def move_placement(self,*args,**kwargs):
        with self._dishwasher_write_lock:return super().move_placement(*args,**kwargs)
    def delete_placement(self,*args,**kwargs):
        with self._dishwasher_write_lock:return super().delete_placement(*args,**kwargs)
    def set_cabinet_opening(self,*args,**kwargs):
        with self._dishwasher_write_lock:return super().set_cabinet_opening(*args,**kwargs)
    def alignment(self,pid,plid):
        p=self.get_project(pid);x=self._find_placement(p,plid);r=cabinet_alignment(p.get('cabinet_opening'),x)
        if x['sku'] not in CONTRACTS:return r
        result=self.dishwasher_result(pid,plid)
        if r.get('available'):
            cards={c['id']:c for c in result['domains']['installation']['checks']}
            r['opening_checks']=[{'axis':axis,'value_mm':p['cabinet_opening'].get(axis+'_mm'),'status':cards['opening.'+axis]['status'],'source':CONTRACTS[x['sku']]['sources']['manual']} for axis in ['width','height','depth']]
            r['installation_verdict']=result['verdict'];r['authoritative_result']=result
        return r
    def dishwasher_result(self,pid,plid):
        project=self.get_project(pid);x=self._find_placement(project,plid);m=CONTRACTS.get(x['sku'])
        if not m:raise Invalid('이번 식기세척기 전달 대상이 아닙니다.')
        inputs=copy.deepcopy(x.get('dishwasher_site',{}));inputs['placement']={'checked':True,'collision':any(r.get('code') in ['outside_room','hits_wall','overlaps_object','overlaps_placement'] for r in x.get('reasons',[])),'source':'스캔/합성 도면의 닫힌 본체 배치 계산','pose':{'center_xz':x['center_xz'],'yaw_rad':x['yaw_rad']}}
        # Include actual scene objects in the preview sweep, transformed after every move/rotation.
        room=self.get_room(pid);hidden=set(project['scene_state'].get('hidden_objects') or []);obstacles=list(inputs.get('obstacles',[]));a=x['yaw_rad'];right=(math.sin(a),-math.cos(a));front=(math.cos(a),math.sin(a));cx,cz=x['center_xz']
        for ob in room.objects:
            if ob.object_id in hidden:continue
            hw,hd=ob.bbox_m.w/2,ob.bbox_m.d/2;co,si=math.cos(ob.yaw_rad),math.sin(ob.yaw_rad);points=[]
            for u in [-hw,hw]:
                for v in [-hd,hd]:
                    xx=ob.position[0]+u*co+v*si-cx;zz=ob.position[2]-u*si+v*co-cz;points.append((xx*right[0]+zz*right[1],xx*front[0]+zz*front[1]))
            obstacles.append({'id':ob.object_id,'min_m':[min(p[0] for p in points),ob.position[1]-ob.bbox_m.h/2,min(p[1] for p in points)],'max_m':[max(p[0] for p in points),ob.position[1]+ob.bbox_m.h/2,max(p[1] for p in points)],'source':'scan_or_synthetic_fixture','representation':'conservative local AABB of rotated scene object'})
        for other in project['scene_state']['placements']:
            if other['placement_id']==plid:continue
            # Use conservative measured closed placement envelope; live doors remain preview-only.
            ox,oz=other['center_xz'][0]-cx,other['center_xz'][1]-cz;rx=ox*right[0]+oz*right[1];rz=ox*front[0]+oz*front[1];radius=math.hypot(other['size_m'][0],other['size_m'][2])/2
            obstacles.append({'id':other['placement_id'],'min_m':[rx-radius,0,rz-radius],'max_m':[rx+radius,other['size_m'][1],rz+radius],'source':'design','representation':'conservative placement enclosure'})
        inputs['obstacles']=obstacles
        return evaluate(m,inputs,x,project.get('cabinet_opening'))
    def dishwasher_data(self,pid,plid):
        x=self._find_placement(self.get_project(pid),plid)
        return {'contract':CONTRACTS[x['sku']],'state':x.get('dishwasher_state',{'door_deg':0,'racks':{},'mode':'manual'}),'site':x.get('dishwasher_site',{}),'result':self.dishwasher_result(pid,plid)}
    def set_dishwasher(self,pid,plid,state=None,site=None):
        with self._dishwasher_write_lock:return self._set_dishwasher(pid,plid,state,site)
    def _set_dishwasher(self,pid,plid,state=None,site=None):
        project=self.get_project(pid);x=self._find_placement(project,plid);m=CONTRACTS.get(x['sku'])
        if not m:raise Invalid('이번 식기세척기 대상이 아닙니다.')
        if state is not None:
            if set(state)-{'door_deg','racks','mode'}:raise Invalid('알 수 없는 동작 필드')
            angle=state.get('door_deg',0);mode=state.get('mode','manual');racks=state.get('racks',{})
            if not isinstance(angle,(int,float)) or not math.isfinite(angle) or not 0<=angle<=90:raise Invalid('문 각도 범위는 미리보기 0~90도입니다.')
            if mode not in ['manual','auto']:raise Invalid('잘못된 동작 모드')
            if mode=='auto':
                if m['motion']['auto_open']['value'] is not True:raise Invalid('이 SKU에는 자동 문열림 건조가 없습니다.')
                angle=m['motion']['preview']['auto_deg'];racks={}
            known=m['motion']['preview']['rack_travel_m']
            if not isinstance(racks,dict) or set(racks)-set(known) or any(not isinstance(v,(int,float)) or not math.isfinite(v) or not 0<=v<=1 for v in racks.values()):raise Invalid('래크 범위/구성이 맞지 않습니다.')
            x['dishwasher_state']={'door_deg':angle,'racks':{k:(v if angle>=85 else 0) for k,v in racks.items()},'mode':mode}
        if site is not None:
            if len(json.dumps(site,allow_nan=False))>150000:raise Invalid('현장 입력이 너무 큽니다.')
            site=copy.deepcopy(site)
            opening=project.get('cabinet_opening')
            if opening:
                for axis in ['width','height','depth']:
                    value=minimum(site.get('opening',{}),axis)[0]
                    if value is not None:opening[axis+'_mm']=value
            toe=site.get('toe')
            if isinstance(toe,dict):
                # Captured by the service, never a client-supplied certification.
                toe['measurement_pose']={'sku':x['sku'],'center_xz':x['center_xz'].copy(),'yaw_rad':x['yaw_rad']} if toe.get('measurements_confirmed') is True else None
                toe['cabinet_datum']=copy.deepcopy(opening) if toe.get('measurements_confirmed') is True else None
            # Same-unit path/contact observations expire after movement or height changes.
            def capture(ob):
                if isinstance(ob,dict):
                    ob['measurement_pose']={'sku':x['sku'],'center_xz':x['center_xz'].copy(),'yaw_rad':x['yaw_rad']} if ob.get('confirmed') is True else None
                    ob['leg_raise_mm']=toe.get('leg_raise_mm') if isinstance(toe,dict) else None
            if isinstance(toe,dict):capture(toe.get('observation'))
            for w in site.get('wall_mouldings',[]) or []:
                if isinstance(w,dict):capture(w.get('observation'))
            for path in (site.get('rack_paths') or {}).values():capture(path)
            maintenance=site.get('maintenance')
            capture(maintenance)
            if isinstance(maintenance,dict):capture(maintenance.get('observation'))
            x['dishwasher_site']=site
        self._save_project(project)
        return self.dishwasher_data(pid,plid)
    def recommend(self,pid,zone_id,category=None,include_no_fit=True):
        return {'items':[],'note':'제품 목록에서 SKU를 선택해 배치한 뒤 통합 설치 결과 카드를 확인하세요.'}
    def results(self,pid):
        result=super().results(pid)
        result['dishwasher_results']={p['placement_id']:self.dishwasher_result(pid,p['placement_id']) for p in self.get_project(pid)['scene_state']['placements'] if p['sku'] in CONTRACTS}
        return result

def hownee_installation_context(service,pid,plid):
    """Assistant reads exactly the same code result; it must not derive a new verdict."""
    return service.dishwasher_result(pid,plid)
