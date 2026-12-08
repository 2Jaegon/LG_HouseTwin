import json,uuid
from pathlib import Path
import serve
from water_service import WaterService,CONTRACTS,turn_limit,wash_turn_limit,travel
from core.service import Invalid
R=Path(__file__).resolve().parents[2];s=WaterService(R/'tmp'/('all-water-'+uuid.uuid4().hex));pid='all-water-qa'
s.import_local_room(pid,dict(units='m',source='synthetic_qa_only',walls=[dict(wall_id='w',start=[-20,0],end=[20,0],thickness_m=.08,scanned=dict(length_m=40,height_m=3))],objects=[],openings=[]),'30 SKU QA','synthetic_qa_only')
results=[]
for i,sku in enumerate(sorted(CONTRACTS)):
 pid='all-water-qa-'+sku
 s.import_local_room(pid,dict(units='m',source='synthetic_qa_only',walls=[dict(wall_id='w',start=[-20,0],end=[20,0],thickness_m=.08,scanned=dict(length_m=40,height_m=3))],objects=[],openings=[]),'30 SKU QA','synthetic_qa_only')
 x=s.place_at(pid,sku,[(i%6)*2-5,(i//6)*2+2],yaw_rad=1.57079632679,snap=False)['placement']['placement_id'];assert s.water_data(pid,x)['result']['verdict']!='fit'
 value=dict(head_deg=turn_limit(sku),wash_head_deg=wash_turn_limit(sku),outlet_drop_mm=travel(sku),equipment_visible=True)
 s.set_water(pid,x,state=value);before=s.water_data(pid,x)['result'];s.set_water(pid,x,state=dict(equipment_visible=False));assert s.water_data(pid,x)['result']==before
 assert WaterService(s.root).water_data(pid,x)['state']==s.water_data(pid,x)['state']
 for key,maxvalue in [('head_deg',turn_limit(sku)),('wash_head_deg',wash_turn_limit(sku)),('outlet_drop_mm',travel(sku))]:
  try:s.set_water(pid,x,state={key:maxvalue+1});raise AssertionError((sku,key,'unsupported motion accepted'))
  except Invalid:pass
 results.append(dict(sku=sku,missing_utilities_not_fit=True,hide_preserves_result=True,persistence_pass=True,independent_limits_pass=True))
assert len(results)==30
(R/'docs/water/completion-30/service-tests.json').write_text(json.dumps(dict(count=30,results=results,browser_verified=False,physical_verified=False),indent=2),'utf8')
print('30 SKU service cases passed')
