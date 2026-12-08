"""Narrow adapter reusing HouseTwin core persistence; isolated storage in serve.py."""
from pathlib import Path
import copy,json,math,threading
from dishwasher_service import DishwasherService,DishwasherCatalog
from core.service import Service,Invalid
from core.models import Product
from recommender.pose import PoseResult,rect,inside_room,wall_rect,overlaps
from recommender.fit import Verdict
from installation import evaluate
from space import scene_space,bind_site,stale_site,host_aperture,host_context,host_obstacle_slabs,HOST_CATEGORIES
R=Path(__file__).resolve().parents[2];M=R/'models/lg/ovens'
CONTRACTS={p.parent.parent.name:json.loads(p.read_text('utf8')) for p in M.glob('*/metadata/contract.json')}
class OvenCatalog(DishwasherCatalog):
 def __init__(self):
  super().__init__();retained={p.sku:p for p in self.products}
  for sku,m in CONTRACTS.items():retained[sku]=Product(sku=sku,name=m['name'],category='oven',zone_fit=['kitchen'],install_type='built_in' if m['installation']['type']=='builtin' else 'freestanding',product_dims_mm={k:v['value'] for k,v in m['outer_mm'].items()},cmf_options=[{'color':m['finish']['name'],'hex_approx':m['finish']['hex_approx']}],source_url=m['source']['product']['url'],source_checked_at=m['source']['product'].get('checked_at','2026-12-03'),model_3d=m['asset']['file'],spec_notes=['문 미리보기와 설치 판정은 별도입니다.'])
  self.products=[retained[s] for s in sorted(CONTRACTS,key=lambda s:CONTRACTS[s]['sequence'])]+[p for s,p in retained.items() if s not in CONTRACTS];self._ovfamilies=None
 def families(self):
  if self._ovfamilies is not None:return self._ovfamilies
  existing=super().families();groups={}
  for p in self.products:
   if p.sku not in CONTRACTS:continue
   m=CONTRACTS[p.sku];g=groups.setdefault(m['geometry_group'],{'family_id':'oven-'+m['geometry_group'],'name':p.name,'category':'oven','demo_only':False,'product_dims_mm':p.product_dims_mm.model_dump(),'variants':[]})
   g['variants'].append({'sku':p.sku,'color':m['finish']['name'],'hex':m['finish']['hex_approx']})
  self._ovfamilies=list(groups.values())+[f for f in existing if not any(v['sku'] in CONTRACTS for v in f['variants'])];return self._ovfamilies
class OvenService(DishwasherService):
 def __init__(self,storage):super().__init__(storage=storage);self.catalog=OvenCatalog();self._oven_lock=threading.RLock()
 def _judge(self,room,p,prod,pose,exclude=None):
  if prod.sku not in CONTRACTS:return super()._judge(room,p,prod,pose,exclude)
  dims=prod.product_dims_mm;size=[dims.w/1000,dims.h/1000,dims.d/1000];shape=rect(pose.center_xz,pose.yaw_rad-math.pi/2,size[0],size[2]);reasons=[]
  current=next((x for x in p['scene_state']['placements'] if x['placement_id']==exclude),{});base=current.get('oven_state',{}).get('elevation_mm',0)/1000
  candidate=copy.deepcopy(current);candidate.update(placement_id=exclude or 'unplaced-oven-candidate',sku=prod.sku,center_xz=list(pose.center_xz),yaw_rad=pose.yaw_rad,size_m=size)
  host=host_aperture(CONTRACTS[prod.sku],candidate.get('oven_site',{}),candidate,room)
  def hit(code,label):reasons.append({'code':code,'label':label,'ref':None,'verdict':'no_fit'})
  if not all(inside_room(room,q) for q in shape):hit('outside_room','공간 경계 밖')
  for wall in room.walls:
   if overlaps(shape,wall_rect(wall)):hit('hits_wall','벽과 닫힌 외형 간섭')
  for ob in room.objects:
   if ob.object_id in self._hidden(p):continue
   if host['selected'] and ob.object_id==host['object_id']:
    if host['status']=='no_fit':hit('overlaps_cabinet_opening','실제 장 개구와 삽입 본체/전면 테두리 간섭')
    elif host['status']=='unknown':reasons.append({'code':'cabinet_opening_geometry_unknown','label':host['reason'],'ref':None,'verdict':'unknown'})
    continue
   if ob.position[1]+ob.bbox_m.h/2<=base or ob.position[1]-ob.bbox_m.h/2>=base+size[1]:continue
   if overlaps(shape,rect((ob.position[0],ob.position[2]),ob.yaw_rad,ob.bbox_m.w,ob.bbox_m.d)):hit('overlaps_object','도면 가구와 닫힌 외형 간섭; 높이 기준 추가 확인')
  for x in p['scene_state']['placements']:
   other_base=x.get('oven_state',{}).get('elevation_mm',0)/1000
   if x['placement_id']!=exclude and other_base+x['size_m'][1]>base and other_base<base+size[1] and overlaps(shape,rect(x['center_xz'],x['yaw_rad']-math.pi/2,x['size_m'][0],x['size_m'][2])):hit('overlaps_placement','다른 제품과 닫힌 외형 간섭')
  space=scene_space(CONTRACTS[prod.sku],candidate.get('oven_site',{}),candidate,room,p,self._hidden(p),CONTRACTS)
  if space['status']=='no_fit':hit('oven_installation_clearance','설치가이드 여유 공간 침범: '+', '.join(v['label'] for v in space['conflicts']))
  required=shape
  if space.get('box_mm'):
   lo,hi=space['box_mm'];required=rect(pose.center_xz,pose.yaw_rad-math.pi/2,size[0],size[2],left=max(0,-lo[0]/1000-size[0]/2),right=max(0,hi[0]/1000-size[0]/2),back=max(0,-lo[2]/1000-size[2]/2),front=max(0,hi[2]/1000-size[2]/2))
  reasons.append({'code':'oven_installation_unknown','label':'설치·개폐는 광파오븐 공통 판정 카드 참조','ref':None,'verdict':'unknown'})
  return PoseResult(Verdict.NO_FIT if any(r['verdict']=='no_fit' for r in reasons) else Verdict.UNKNOWN,pose,reasons,shape,required,tuple(size))
 def oven_data(self,pid,plid):
  p=self.get_project(pid);return self._oven_data(p,self.get_room(pid),self._find_placement(p,plid))
 def _oven_data(self,p,room,x):
  plid=x['placement_id'];m=CONTRACTS[x['sku']];state=x.get('oven_state',{'door_deg':0,'mode':'manual','tray_preview':False,'elevation_mm':0});site=copy.deepcopy(x.get('oven_site',{}));effective=copy.deepcopy(site);obs=effective.setdefault('obstacles_mm',[]);a=x['yaw_rad'];cx,cz=x['center_xz'];right=(math.sin(a),-math.cos(a));front=(math.cos(a),math.sin(a));elev=state.get('elevation_mm',0)
  from recommender.pose import Pose
  judged=self._judge(room,p,self.catalog.get(x['sku']),Pose(tuple(x['center_xz']),x['yaw_rad'],x.get('wall_id')),plid)
  body_codes={'outside_room','hits_wall','overlaps_object','overlaps_placement','overlaps_cabinet_opening'}
  effective['scene.closed_geometry']={'collision':any(v['verdict']=='no_fit' and v['code'] in body_codes for v in judged.reasons),'reasons':[v for v in judged.reasons if v['code'] in body_codes],'source':'current design geometry; scanned/synthetic room is preserved','center_xz':x['center_xz'],'yaw_rad':x['yaw_rad'],'elevation_mm':elev}
  effective['scene.installation_space']=scene_space(m,site,x,room,p,self._hidden(p),CONTRACTS);effective['_pose_context_stale']=stale_site(site,x);effective['scene.host_aperture']=host_aperture(m,site,x,room)
  def add_obstacle(id,center,size,yaw,source):
   points=[]
   for u in [-size[0]/2,size[0]/2]:
    for v in [-size[2]/2,size[2]/2]:
     xx=center[0]+u*math.cos(yaw)+v*math.sin(yaw)-cx;zz=center[2]-u*math.sin(yaw)+v*math.cos(yaw)-cz;points.append(((xx*right[0]+zz*right[1])*1000,(xx*front[0]+zz*front[1])*1000))
   obs.append({'id':id,'min':[min(v[0] for v in points),(center[1]-size[1]/2)*1000-elev,min(v[1] for v in points)],'max':[max(v[0] for v in points),(center[1]+size[1]/2)*1000-elev,max(v[1] for v in points)],'source':source,'representation':'conservative product-local AABB of current scene object'})
  for ob in room.objects:
   if ob.object_id in self._hidden(p):continue
   host=effective['scene.host_aperture'];slabs=host_obstacle_slabs(host) if host.get('selected') and ob.object_id==host['object_id'] else None
   if slabs is not None:obs.extend(slabs)
   else:add_obstacle(ob.object_id,ob.position,[ob.bbox_m.w,ob.bbox_m.h,ob.bbox_m.d],ob.yaw_rad,'scan_or_synthetic_fixture')
  for other in p['scene_state']['placements']:
   if other['placement_id']!=plid:add_obstacle(other['placement_id'],[other['center_xz'][0],other['size_m'][1]/2+other.get('oven_state',{}).get('elevation_mm',0)/1000,other['center_xz'][1]],other['size_m'],math.pi/2-other['yaw_rad'],'design')
  result=evaluate(m,effective,state);return {'contract':m,'state':state,'site':site,'result':result,'installation_hosts':[{'object_id':o.object_id,'category':o.category,'dimensions_mm':[o.bbox_m.w*1000,o.bbox_m.h*1000,o.bbox_m.d*1000]}for o in room.objects if o.category in HOST_CATEGORIES and o.object_id not in self._hidden(p)]}
 def set_oven(self,pid,plid,state=None,site=None):
  with self._dishwasher_write_lock:
   p=self.get_project(pid);x=self._find_placement(p,plid)
   if x['sku'] not in CONTRACTS:raise Invalid('광파오븐 대상 SKU 아님')
   if state is not None:
    if set(state)-{'door_deg','mode','tray_preview','elevation_mm','warmer_preview'}:raise Invalid('알 수 없는 문 상태')
    deg=state.get('door_deg',0);mode=state.get('mode','manual')
    if isinstance(deg,bool) or not isinstance(deg,(int,float)) or not math.isfinite(deg) or not 0<=deg<=90:raise Invalid('미리보기 문 각도 0~90')
    if mode not in ['manual','auto_initial','fully_open','closed'] or mode=='auto_initial' and x['sku']!='MZ3217BGS':raise Invalid('지원되지 않는 동작 상태')
    elevation=state.get('elevation_mm',0)
    if isinstance(elevation,bool) or not isinstance(elevation,(int,float)) or not math.isfinite(elevation) or not 0<=elevation<=2500:raise Invalid('미리보기 지지면 높이는 0~2500mm')
    effective_deg=10 if mode=='auto_initial' else deg
    x['oven_state']={'door_deg':effective_deg,'mode':mode,'tray_preview':bool(state.get('tray_preview',False)) and effective_deg>=85,'elevation_mm':elevation}
    if 'warmer_preview' in state:
     if not isinstance(state['warmer_preview'],bool) or not CONTRACTS[x['sku']]['motion'].get('warmer_preview'):raise Invalid('워밍드로어 미리보기 대상 아님')
     x['oven_state']['warmer_preview']=state['warmer_preview']
   if site is not None:
    if not isinstance(site,dict) or len(json.dumps(site,allow_nan=False))>150000:raise Invalid('현장값 형식 확인 필요')
    x['oven_site']=bind_site(site,x)
    host=next((o for o in self.get_room(pid).objects if o.object_id==site.get('cabinet.host_object_id') and o.category in HOST_CATEGORIES),None)
    if host:x['oven_site']['_host_context']=host_context(host)
   self._rejudge_all(self.get_room(pid),p);self._save_project(p);return self.oven_data(pid,plid)
 def alignment(self,pid,plid):
  x=self._find_placement(self.get_project(pid),plid)
  if x['sku'] not in CONTRACTS:return super().alignment(pid,plid)
  result=self.oven_data(pid,plid)['result'];return {'available':False,'installation_verdict':result['verdict'],'authoritative_result':result,'reason':'오븐 기준면을 입력해 개구 판정 카드 확인'}
 def results(self,pid):
  out=super().results(pid);out['oven_results']={x['placement_id']:self.oven_data(pid,x['placement_id'])['result'] for x in self.get_project(pid)['scene_state']['placements'] if x['sku'] in CONTRACTS};return out
 def recommend(self,pid,zone_id,category=None,include_no_fit=True):
  # Preserve every exact SKU; recommendation does not certify unseen installation conditions.
  if category not in [None,'oven']:return super().recommend(pid,zone_id,category,include_no_fit)
  return {'items':[{'sku':s,'verdict':'unknown','installation':evaluate(m,{}),'zone_id':zone_id} for s,m in CONTRACTS.items()],'note':'SKU별 현장 조건 확인 필요'}
 def check_fit(self,pid,zone_id,sku):
  if sku not in CONTRACTS:return super().check_fit(pid,zone_id,sku)
  result=evaluate(CONTRACTS[sku],{})
  return {'sku':sku,'zone_id':zone_id,'verdict':result['verdict'],'installation':result,'placement':None,'note':'후보 위치만으로 현장 설치를 확정하지 않습니다.'}
def hownee_installation_context(service,pid,plid):return service.oven_data(pid,plid)['result']
