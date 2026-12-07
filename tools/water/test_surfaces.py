import json,uuid
from pathlib import Path
import serve
from water_service import WaterService
from core.service import Invalid
R=Path(__file__).resolve().parents[2];s=WaterService(R/'tmp'/('surface-qa-'+uuid.uuid4().hex));pid='surface'
s.import_local_room(pid,dict(units='m',source='synthetic_qa_only',walls=[dict(wall_id='w',start=[-5,0],end=[5,0],thickness_m=.08,scanned=dict(length_m=10,height_m=3))],objects=[],openings=[]),'Surface QA','synthetic_qa_only')
pl=s.place_at(pid,'WD522MC',[0,2],yaw_rad=1.57079632679,snap=False)['placement']['placement_id']
def support():return next(r for r in s.water_data(pid,pl)['result']['rows'] if r['id']=='support')
assert support()['status']=='unknown'
surface=dict(id='measured_counter_A',kind='countertop',top_y_mm=925,bounds_xz_mm=[-300,1700,300,2300],evidence='measured')
s.set_water(pid,pl,site=dict(selected_surface=surface));d=s.water_data(pid,pl);assert d['state']['elevation_mm']==925 and support()['status']=='space_fit';assert d['result']['verdict']!='fit'
assert WaterService(s.root).water_data(pid,pl)['state']['elevation_mm']==925
surface['bounds_xz_mm']=[-30,1700,30,2300];s.set_water(pid,pl,site=dict(selected_surface=surface));assert support()['status']=='blocked'
surface['evidence']='scan';s.set_water(pid,pl,site=dict(selected_surface=surface));assert support()['status']=='unknown'
surface['kind']='floor'
try:s.set_water(pid,pl,site=dict(selected_surface=surface));raise AssertionError('Wrong surface accepted')
except Invalid:pass
floor=s.place_at(pid,'WS511SH',[1,2],yaw_rad=1.57079632679,snap=False)['placement']['placement_id'];surface.update(id='floor_B',top_y_mm=35,bounds_xz_mm=[500,1500,1500,2500],evidence='site_verified');s.set_water(pid,floor,site=dict(selected_surface=surface));assert s.water_data(pid,floor)['state']['elevation_mm']==35
report=dict(passed=True,cases=8,checks=['no selected surface unknown','measured countertop elevation','support independent of missing supply','surface persistence','too small support blocked','scan does not certify','wrong surface rejected','actual floor elevation'],browser_verified=False)
(R/'docs/water/surface-tests-v7.json').write_text(json.dumps(report,indent=2),'utf8');print(json.dumps(report))
