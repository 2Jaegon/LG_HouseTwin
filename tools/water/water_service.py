from pathlib import Path
import json,copy,math
from dishwasher_service import DishwasherService,DishwasherCatalog
from core.models import Product
from core.service import Invalid
from recommender.pose import PoseResult,rect
from recommender.fit import Verdict
from rules import evaluate,overlap,sweep,finite
from geometry import measured_checks,valid_box
from surfaces import valid_surface,support_result
from installation_review import evaluate_installation as evaluate
R=Path(__file__).resolve().parents[2]
CONTRACTS={p.parent.parent.name:json.loads(p.read_text('utf8')) for p in (R/'models/lg/water-purifiers').glob('*/metadata/contract.json')}
if not CONTRACTS:
 CONTRACTS={p.stem:json.loads(p.read_text('utf8')) for p in (R/'catalog/water-purifiers').glob('*.json')}
DEFAULT=dict(head_deg=0,wash_head_deg=0,outlet_drop_mm=0,equipment_visible=False,elevation_mm=850,lower_offset_mm=[0,-690,-100],pose_revision=0)
def defaults(sku):
 return {**copy.deepcopy(DEFAULT),'elevation_mm':CONTRACTS[sku].get('default_elevation_mm',850)}
def travel(sku):
 v=CONTRACTS[sku].get('motion',{}).get('vertical_movement',{});return v.get('travel_mm',0) if v.get('enabled') else 0
def turn_limit(sku):
 r=CONTRACTS[sku].get('motion',{}).get('preview_range_deg');return r[1] if r else 0
def wash_turn_limit(sku):
 r=CONTRACTS[sku].get('motion',{}).get('secondary_preview_range_deg');return r[1] if r else 0
def purchase_eligible(m):
 sales=m.get('sales',{})
 return sales.get('channel')=='consumer_purchase' and sales.get('status')=='purchase_ui_and_delivery_dates_observed'
def catalog_dimensions(m):
 return m['faucet']['value'] if m['placement']=='under_sink' else m['dimensions']['value']
class WaterCatalog(DishwasherCatalog):
 def __init__(self):
  super().__init__();self.products=[p for p in self.products if p.sku not in CONTRACTS]
  for sku,m in CONTRACTS.items():
   if not purchase_eligible(m):continue
   dims=catalog_dimensions(m)
   self.products.append(Product(sku=sku,name=m['name'],category='water_purifier',zone_fit=['kitchen'],install_type='freestanding' if m['placement']!='under_sink' else 'built_in',product_dims_mm=dict(zip(['w','h','d'],dims)),cmf_options=[{'color':m['finish']['name'],'hex_approx':m['finish']['hex_approx']}],source_url=m['sales']['source_url'],source_checked_at=m['sales']['checked_at'],sale_status='ACTIVE',sale_checked_at=m['sales']['checked_at'],model_3d=m['asset']['file'],spec_notes=['설치 확인 필요 · 외관 미검증 모델']))
 def families(self):
  old=super().families();return old+[dict(family_id='water-'+sku,name=m['name'],category='water_purifier',demo_only=False,product_dims_mm=dict(zip(['w','h','d'],catalog_dimensions(m))),variants=[dict(sku=sku,color=m['finish']['name'],hex=m['finish']['hex_approx'])]) for sku,m in CONTRACTS.items() if purchase_eligible(m) and not any(v['sku']==sku for f in old for v in f['variants'])]
class WaterService(DishwasherService):
 def __init__(self,storage):super().__init__(storage=storage);self.catalog=WaterCatalog()
 def _judge(self,room,p,prod,pose,exclude=None):
  if prod.sku not in CONTRACTS:return super()._judge(room,p,prod,pose,exclude)
  dims=prod.product_dims_mm;size=(dims.w/1000,dims.h/1000,dims.d/1000);shape=rect(pose.center_xz,pose.yaw_rad-math.pi/2,size[0],size[2])
  current=next((x for x in p['scene_state']['placements'] if x['placement_id']==exclude),None)
  if current:
   current=copy.deepcopy(current);current['center_xz']=list(pose.center_xz);current['yaw_rad']=pose.yaw_rad
  result=self._data(p,room,current)['result'] if current else evaluate(CONTRACTS[prod.sku],{})
  return PoseResult(Verdict.NO_FIT if result['verdict']=='no_fit' else Verdict.UNKNOWN,pose,[dict(code='water_installation',label='정수기 설치 판정: '+result['verdict'],ref=None,verdict=result['verdict'])],shape,shape,size)
 def _data(self,p,room,x):
  m=CONTRACTS[x['sku']];state={**defaults(x['sku']),**x.get('water_state',{})};site=copy.deepcopy(x.get('water_site',{}));effective=copy.deepcopy(site)
  context=[x['center_xz'],x['yaw_rad'],state['elevation_mm'],state['lower_offset_mm']]
  if site.get('_pose_context')!=context:effective['routes']={}
  if m['placement']!='under_sink':
   effective['support']=support_result(m,x,state,site)
   if effective['support'] is not None:
    surface=site['selected_surface'];effective.setdefault('evidence',{})['support']=dict(kind=surface['evidence'],measurement_point=surface['id']+' top plane and support boundary')
  effective['pose_revision']=state['pose_revision'];effective['collisions']=[]
  # Utility pins share the editor's measured coordinate convention. A missing
  # position can describe existence, but cannot certify a routed connection.
  for key,shared in [('water_pin','inlet_valve'),('drain_pin','drain_branch'),('power_pin','outlet')]:
   if key not in effective and shared in effective.get('utilities',{}):
    u=effective['utilities'][shared];present=u.get('present');pos=u.get('location_m')
    effective[key]=dict(status='confirmed' if present is True else 'absent' if present is False else 'unknown',location_mm=[v*1000 for v in pos] if pos else None)
  # Hidden rendering does not remove obstacles. Never treat a whole host cabinet as solid interior.
  obstacles=[]
  for o in room.objects:
   if o.object_id==site.get('host_object_id'):continue
   c=list(o.position);sz=[o.bbox_m.w,o.bbox_m.h,o.bbox_m.d]
   # Conservative world AABB accounting for yaw.
   ex=abs(math.cos(o.yaw_rad))*sz[0]+abs(math.sin(o.yaw_rad))*sz[2];ez=abs(math.sin(o.yaw_rad))*sz[0]+abs(math.cos(o.yaw_rad))*sz[2]
   obstacles.append(dict(id=o.object_id,min=[(c[0]-ex/2)*1000,(c[1]-sz[1]/2)*1000,(c[2]-ez/2)*1000],max=[(c[0]+ex/2)*1000,(c[1]+sz[1]/2)*1000,(c[2]+ez/2)*1000],verified=False))
  obstacles+=site.get('obstacles_mm',[])
  # Other purifier instances remain collision candidates even when hidden.
  for other in p['scene_state']['placements']:
   if other['placement_id']==x['placement_id'] or other['sku'] not in CONTRACTS:continue
   om=CONTRACTS[other['sku']];ost={**defaults(other['sku']),**other.get('water_state',{})};oa=math.pi/2-other['yaw_rad'];off=ost['lower_offset_mm'] if om['placement']=='under_sink' else [0,0,0]
   ox=other['center_xz'][0]*1000+off[0]*math.cos(oa)+off[2]*math.sin(oa);oz=other['center_xz'][1]*1000-off[0]*math.sin(oa)+off[2]*math.cos(oa);oy=ost['elevation_mm']+off[1];ow,oh,od=om['dimensions']['value'];ex=abs(math.cos(oa))*ow+abs(math.sin(oa))*od;ez=abs(math.sin(oa))*ow+abs(math.cos(oa))*od
   obstacles.append(dict(id='placement:'+other['placement_id'],min=[ox-ex/2,oy,oz-ez/2],max=[ox+ex/2,oy+oh,oz+ez/2],verified=False))
  if m['placement']=='under_sink':
   offset=state['lower_offset_mm'];a=math.pi/2-x['yaw_rad'];cx=x['center_xz'][0]*1000+offset[0]*math.cos(a)+offset[2]*math.sin(a);cz=x['center_xz'][1]*1000-offset[0]*math.sin(a)+offset[2]*math.cos(a);bottom=state['elevation_mm']+offset[1];w,h,d=m['dimensions']['value'];ex=abs(math.cos(a))*w+abs(math.sin(a))*d;ez=abs(math.sin(a))*w+abs(math.cos(a))*d
   box=dict(min=[cx-ex/2,bottom,cz-ez/2],max=[cx+ex/2,bottom+h,cz+ez/2])
   effective['collisions']+=measured_checks(box,site,obstacles)
   internal=site.get('internal_whd_mm');opening=site.get('opening_whd_mm')
   for key,values in [('cabinet',internal),('opening',opening)]:
    if values and site.get('cabinet_measured') is True and any(a<b for a,b in zip(values,[w,h,d])):effective['cabinet']=False
  else:
   a=math.pi/2-x['yaw_rad'];w,h,d=m.get('geometry_envelope_whd_mm',m['dimensions']['value']);cx=x['center_xz'][0]*1000;cz=x['center_xz'][1]*1000;bottom=state['elevation_mm']
   ex=abs(math.cos(a))*w+abs(math.sin(a))*d;ez=abs(math.sin(a))*w+abs(math.cos(a))*d
   box=dict(min=[cx-ex/2,bottom,cz-ez/2],max=[cx+ex/2,bottom+h,cz+ez/2])
   effective['collisions']+=measured_checks(box,site,obstacles)
   nx=cx+190*math.sin(a);nz=cz+190*math.cos(a)
   vertical_box=dict(min=[nx-7,bottom+230-state['outlet_drop_mm'],nz-7],max=[nx+7,bottom+296,nz+7])
   for ob in obstacles:
    if overlap(vertical_box,ob):effective['collisions'].append(dict(id='vertical_outlet_preview:'+ob['id'],verified=False))
  if x['sku'] in ['WU523ACB','WU923ACB']:
   base_angle=90-math.degrees(x['yaw_rad'])
   effective['sweep']=sweep(base_angle,base_angle+state['head_deg'],[x['center_xz'][0]*1000,state['elevation_mm']+252,x['center_xz'][1]*1000],164,24,obstacles)
   if effective['sweep']['hit']:effective['collisions'].append(dict(id='head_sweep_preview',verified=False))
   if x['sku']=='WU923ACB':
    wash_sweep=sweep(base_angle,base_angle+state['wash_head_deg'],[x['center_xz'][0]*1000,state['elevation_mm']+190,x['center_xz'][1]*1000],145,15,obstacles)
    effective['wash_sweep']=wash_sweep
    if wash_sweep['hit']:effective['collisions'].append(dict(id='wash_head_sweep_preview',verified=False))
  # Expose cleared routes after a pose change so unrelated form saves cannot
  # resurrect stale confirmations by attaching the new pose context.
  display_site=copy.deepcopy(site)
  if site.get('_pose_context')!=context:display_site['routes']={}
  display_site['_pose_context']=context
  return dict(contract=m,state=state,site=display_site,result=evaluate(m,effective))
 def water_data(self,pid,plid):
  p=self.get_project(pid);x=self._find_placement(p,plid)
  if x['sku'] not in CONTRACTS:raise Invalid('정수기 대상 아님')
  return self._data(p,self.get_room(pid),x)
 def set_water(self,pid,plid,state=None,site=None):
  with self._dishwasher_write_lock:
   p=self.get_project(pid);x=self._find_placement(p,plid)
   if x['sku'] not in CONTRACTS:raise Invalid('정수기 대상 아님')
   if state is not None:
    if set(state)-set(DEFAULT):raise Invalid('지원하지 않는 상태 필드')
    merged={**defaults(x['sku']),**x.get('water_state',{}),**state}
    if not finite(merged['outlet_drop_mm']) or not 0<=merged['outlet_drop_mm']<=travel(x['sku']):raise Invalid('Invalid outlet travel')
    for key,maximum in [('head_deg',turn_limit(x['sku'])),('wash_head_deg',wash_turn_limit(x['sku'])),('elevation_mm',3000)]:
     if not finite(merged[key]) or not 0<=merged[key]<=maximum:raise Invalid('동작/높이 범위 오류')
    offset=merged['lower_offset_mm']
    if not isinstance(offset,list) or len(offset)!=3 or any(not finite(v) or abs(v)>10000 for v in offset):raise Invalid('하부 위치 오류')
    if not isinstance(merged['equipment_visible'],bool):raise Invalid('설비 보기 형식 오류')
    old=x.get('water_state',defaults(x['sku']));merged['pose_revision']=old.get('pose_revision',0)+(old['lower_offset_mm']!=offset or old['elevation_mm']!=merged['elevation_mm']);x['water_state']=merged
   if site is not None:
    if not isinstance(site,dict) or len(json.dumps(site,allow_nan=False))>100000:raise Invalid('현장값 형식 오류')
    if 'selected_surface' in site:
     surface=site['selected_surface']
     if not valid_surface(surface):raise Invalid('Invalid selected installation surface')
     expected='floor' if CONTRACTS[x['sku']]['placement']=='floor_standing' else 'countertop'
     if surface['kind']!=expected:raise Invalid('Installation surface type does not match SKU')
     st={**defaults(x['sku']),**x.get('water_state',{})};st['pose_revision']+=int(st['elevation_mm']!=surface['top_y_mm']);st['elevation_mm']=surface['top_y_mm'];x['water_state']=st
    if site.get('work_scope','unknown') not in ['none','furniture','utilities','unknown']:raise Invalid('Invalid work scope')
    for key in ['evidence','work_plans']:
     if key in site and (not isinstance(site[key],dict) or any(not isinstance(v,dict) for v in site[key].values())):raise Invalid('Invalid '+key)
    for key in ['installed_components_mm','service_volumes_mm','walkway_volumes_mm']:
     if key in site and (not isinstance(site[key],list) or any(not valid_box(b) or not isinstance(b.get('id'),str) or not isinstance(b.get('verified'),bool) for b in site[key])):raise Invalid('Invalid measured geometry: '+key)
    if 'cabinet_interior_box_mm' in site and not valid_box(site['cabinet_interior_box_mm']):raise Invalid('Invalid cabinet interior bounds')
    for key in ['internal_whd_mm','opening_whd_mm']:
     if key in site and (not isinstance(site[key],list) or len(site[key])!=3 or any(not finite(v) or v<=0 for v in site[key])):raise Invalid('장 치수 오류')
    for key in ['water_pressure_kpa','ambient_c','wall_gap_mm']:
     if site.get(key) is not None and not finite(site[key]):raise Invalid('실측값은 유한한 숫자여야 합니다')
    for key in ['water_pin','drain_pin','power_pin']:
     if key in site:
      pin=site[key]
      if not isinstance(pin,dict) or pin.get('status') not in ['unknown','confirmed','absent']:raise Invalid('설비 핀 상태 오류')
      pos=pin.get('location_mm')
      if pos is not None and (not isinstance(pos,list) or len(pos)!=3 or not all(finite(v) for v in pos)):raise Invalid('설비 핀 좌표 오류')
    for ob in site.get('obstacles_mm',[]):
     if not isinstance(ob,dict) or not isinstance(ob.get('id'),str) or any(not isinstance(ob.get(k),list) or len(ob[k])!=3 or not all(finite(v) for v in ob[k]) for k in ['min','max']) or any(a>=b for a,b in zip(ob['min'],ob['max'])):raise Invalid('장애물 치수 오류')
    st=x.get('water_state',defaults(x['sku']));site=copy.deepcopy(site);site['_pose_context']=[x['center_xz'],x['yaw_rad'],st['elevation_mm'],st['lower_offset_mm']];x['water_site']=site
   self._rejudge_all(self.get_room(pid),p);self._save_project(p);return self.water_data(pid,plid)
 def results(self,pid):
  out=super().results(pid);out['water_results']={x['placement_id']:self.water_data(pid,x['placement_id'])['result'] for x in self.get_project(pid)['scene_state']['placements'] if x['sku'] in CONTRACTS};return out
