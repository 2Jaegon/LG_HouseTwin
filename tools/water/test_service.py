from pathlib import Path
import sys,json,uuid,copy
sys.path.insert(0,str(Path(__file__).resolve().parent))
import serve
from water_service import WaterService
from core.service import Invalid
R=Path(__file__).resolve().parents[2];s=WaterService(R/'tmp'/('water-test-'+uuid.uuid4().hex));pid='water-test'
s.import_local_room(pid,dict(units='m',source='synthetic_qa_only',walls=[dict(wall_id='w'+str(i),start=a,end=b,thickness_m=.08,scanned=dict(length_m=6,height_m=2.6)) for i,(a,b) in enumerate([([-3,-3],[3,-3]),([3,-3],[3,3]),([3,3],[-3,3]),([-3,3],[-3,-3])])],objects=[],openings=[]),'가상 검수','synthetic_qa_only')
ids=[]
for i,sku in enumerate(['WD522MC','WU523ACB','WU523ACB']):ids.append(s.place_at(pid,sku,[i-1,0],yaw_rad=1.57079632679,snap=False)['placement']['placement_id'])
assert s.water_data(pid,ids[0])['result']['verdict']=='unknown'
s.set_water(pid,ids[1],state=dict(head_deg=90,equipment_visible=True));assert s.water_data(pid,ids[2])['state']['head_deg']==0
before=s.water_data(pid,ids[1])['result'];s.set_water(pid,ids[1],state=dict(equipment_visible=False));assert s.water_data(pid,ids[1])['result']==before
s.set_water(pid,ids[1],state=dict(lower_offset_mm=[500,-690,-100]));assert s.water_data(pid,ids[1])['state']['head_deg']==90
site=dict(cabinet_measured=True,internal_whd_mm=[160,500,500],opening_whd_mm=[200,500,500])
s.set_water(pid,ids[1],site=site);assert s.water_data(pid,ids[1])['result']['verdict']=='no_fit'
site=dict(lower_pose_measured=True,obstacles_mm=[dict(id='SYNTHETIC_TRAP',min=[450,200,-150],max=[550,300,-50],verified=True)])
s.set_water(pid,ids[1],site=site);assert s.water_data(pid,ids[1])['result']['verdict']=='no_fit'
# Moving the candidate, rather than the saved pose, must clear the old trap.
from types import SimpleNamespace
p=s.get_project(pid);prod=s.catalog.get('WU523ACB')
check=s._judge(s.get_room(pid),p,prod,SimpleNamespace(center_xz=[2,2],yaw_rad=1.57079632679),exclude=ids[1])
assert check.verdict.value!='no_fit'
again=WaterService(s.root);assert again.water_data(pid,ids[1])['state']==s.water_data(pid,ids[1])['state'];assert again.water_data(pid,ids[1])['site']==s.water_data(pid,ids[1])['site']
desktop_site=dict(body_pose_measured=True,obstacles_mm=[dict(id='SYNTHETIC_DESKTOP_OBSTACLE',min=[-1010,900,-10],max=[-990,950,10],verified=True)])
s.set_water(pid,ids[0],site=desktop_site);assert s.water_data(pid,ids[0])['result']['verdict']=='no_fit'
s.set_water(pid,ids[0],state=dict(outlet_drop_mm=60));assert WaterService(s.root).water_data(pid,ids[0])['state']['outlet_drop_mm']==60
for target,value in [(ids[0],61),(ids[1],1)]:
 try:s.set_water(pid,target,state=dict(outlet_drop_mm=value));raise AssertionError('invalid vertical travel accepted')
 except Invalid:pass
geometry_site=dict(service_volumes_mm=[dict(id='SYNTHETIC_SERVICE',min=[2000,0,2000],max=[2100,100,2100],verified=True)],obstacles_mm=[dict(id='SYNTHETIC_SHELF',min=[2050,50,2050],max=[2200,60,2200],verified=True)],installed_components_mm=[])
s.set_water(pid,ids[2],site=geometry_site);result=s.water_data(pid,ids[2])['result'];assert result['verdict']=='no_fit'
s.set_water(pid,ids[2],state=dict(equipment_visible=False));assert s.water_data(pid,ids[2])['result']==result
assert WaterService(s.root).water_data(pid,ids[2])['site']['service_volumes_mm']==geometry_site['service_volumes_mm']
for state in [dict(head_deg=float('nan')),dict(lower_offset_mm=[1,2]),dict(equipment_visible='yes')]:
 try:s.set_water(pid,ids[1],state=state);raise AssertionError('invalid state accepted')
 except Invalid:pass
# Direct route function call. ASGI and browser require sockets unavailable in this session.
assert serve.get_water(pid,ids[1],s)['state']['head_deg']==90
for sku in ['WD522MC','WU523ACB','WU923ACB']:assert (serve.OVER/'models/products/water-purifiers'/(sku+'.glb')).is_file()
report=dict(service_tests='passed',cases=['missing_supply_unknown','instance_isolation','hidden_equipment_same_result','independent_lower_move','measured_internal_width_blocks','measured_trap_blocks','persist_reopen','invalid_state_rejected','direct_route_function','static_asset_presence','candidate_pose_rejudged'],browser_ui_verified=False,http_verified=False,physical_verified=False)
report['cases']+=['desktop_obstacle_blocks','service_space_blocks','hidden_service_verdict_preserved','measured_geometry_persisted']
report['cases']+=['desktop_travel_60_persisted','desktop_travel_limit_and_sku_validated']
p=R/'docs/water/qa.json';p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(report,indent=2),'utf8');print(json.dumps(report))
