"""Meaningful expansion regressions, synthetic sites never product specifications."""
import json,uuid
from collections import Counter
from pathlib import Path
import serve
from water_service import WaterService,CONTRACTS,defaults
from core.service import Invalid
R=Path(__file__).resolve().parents[2]
assert Counter(m['placement'] for m in CONTRACTS.values())==dict(countertop=20,under_sink=8,floor_standing=2)
s=WaterService(R/'tmp'/('water-expansion-'+uuid.uuid4().hex));pid='expansion'
s.import_local_room(pid,dict(units='m',source='synthetic_qa_only',walls=[dict(wall_id='wall',start=[-5,0],end=[5,0],thickness_m=.08,scanned=dict(length_m=10,height_m=3))],objects=[],openings=[]),'Expansion QA','synthetic_qa_only')
for sku,m in CONTRACTS.items():
 p=s.catalog.get(sku);assert p.product_dims_mm.h==(264 if m['placement']=='under_sink' else m['dimensions']['value'][1])
 assert m['sales']['channel']=='consumer_purchase' and m['dimensions']['sku']==sku
 assert m['supply']=='mains'
 if m['appearance']['score'] is not None:
  evidence=R/m['appearance']['evidence'];review=json.loads(evidence.read_text('utf8'))
  assert review['score']==m['appearance']['score'] and review['denominator']==100
  assert review['glb_sha256']==m['asset']['glb_sha256']
  assert not review['passed'] or (review['score']>90 and not review.get('unreviewed_points'))
for sku in ['WS511SH','WS513SH','WD520MH','WD525AHB']:
 pid='expansion-'+sku
 s.import_local_room(pid,dict(units='m',source='synthetic_qa_only',walls=[dict(wall_id='wall',start=[-5,0],end=[5,0],thickness_m=.08,scanned=dict(length_m=10,height_m=3))],objects=[],openings=[]),'Expansion QA','synthetic_qa_only')
 pl=s.place_at(pid,sku,[0,2],yaw_rad=1.57079632679,snap=False)['placement']['placement_id']
 d=s.water_data(pid,pl);assert d['state']['elevation_mm']==(0 if sku.startswith('WS') else 850)
 assert d['result']['verdict']!='fit'
 if sku.startswith('WS'):
  before=d['result'];s.set_water(pid,pl,state=dict(equipment_visible=True));assert s.water_data(pid,pl)['result']==before
 if sku=='WD520MH':
  try:s.set_water(pid,pl,state=dict(outlet_drop_mm=1));raise AssertionError('fixed nozzle accepted movement')
  except Invalid:pass
 if sku=='WD525AHB':
  s.set_water(pid,pl,state=dict(outlet_drop_mm=100))
  assert WaterService(s.root).water_data(pid,pl)['state']['outlet_drop_mm']==100
  try:s.set_water(pid,pl,state=dict(outlet_drop_mm=101));raise AssertionError('official travel exceeded')
  except Invalid:pass
assert CONTRACTS['WS511SH']['storage_volumes']['value']=={'hot':2.7}
assert CONTRACTS['WS513SH']['storage_volumes']['value']=={'cold':7.5,'hot':3.7}
assert CONTRACTS['WD325AS']['power']['value'] is None
assert CONTRACTS['WD520MH']['drainage']=='unknown'
report=dict(passed=True,contracts=30,counts=dict(Counter(m['placement'] for m in CONTRACTS.values())),checks=['real SKU category counts','floor and upper body catalog bounds','missing utilities never pass','floor default zero','hidden state preserves verdict','fixed outlet rejects movement','100 mm boundary and persistence','internal storage is not manual supply','cold-only wattage not inherited','drainage not inherited'],browser_ui_verified=False,appearance_verified=False,physical_verified=False)
(R/'docs/water/expansion-tests.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8');print(json.dumps(report))
