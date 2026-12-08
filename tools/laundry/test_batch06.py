"""Exact F17 boundaries and evidence: no source-part lengths or alternatives auto-approve a site."""
import json,unittest
from expansion_batch06 import MODELS
from installation import evaluate
from field_installation import evaluate_site,load_rules,pose_signatures
from test_batch04 import observation
class Batch06Tests(unittest.TestCase):
 def setUp(self):
  self.c=json.loads((MODELS/'F17NTPR/metadata/contract.json').read_text(encoding='utf-8'));self.rules=load_rules();self.table=json.loads((MODELS/'shared/compatibility.json').read_text(encoding='utf-8'))
 def rows(self,product):return {r['id']:r for r in evaluate_site([self.c],{'mode':'standalone'},{'products':{'F17NTPR':product}},self.rules)['checks']}
 def test_three_distinct_nominal_size_boundaries(self):
  for axis,limit in [('width',650),('height',950),('depth',780)]:
   for delta,expected in [(-.1,'no_fit'),(0,'pass'),(.1,'pass')]:
    r=evaluate([self.c],{'mode':'standalone'},{'space':{axis:observation(value_mm=limit+delta)}},self.table);self.assertEqual(next(x for x in r['site']['checks'] if x['id']=='closed_'+axis)['status'],expected);self.assertNotEqual(r['site']['status'],'fit')
 def test_rear_20mm_does_not_change_f24_100mm(self):
  for gap,status in [(19.9,'no_fit'),(20,'pass'),(20.1,'pass')]:
   r=self.rows({'wall_clearance':{'rear':observation(value_mm=gap)}})['F17NTPR.wall.rear'];self.assertEqual(r['status'],status);self.assertEqual(r['source']['pdf_page'],32)
  self.assertEqual(self.rules['models']['F24WDLPR']['wall_clearance_mm']['standalone']['rear'],100)
 def test_professional_grounding_alternative_is_pending_not_an_automatic_pass(self):
  power=observation(voltage_v=220,grounded=False,dedicated_outlet=True,connection_verified=True,hidden_wiring_confirmed=True,outlet_id='O1',circuit_id='C1');r=self.rows({'power':power})['F17NTPR.power.connection'];self.assertEqual(r['status'],'unknown');self.assertIn(33,{x['pdf_page'] for x in r['official_sources']})
  power['voltage_v']=230;self.assertEqual(self.rows({'power':power})['F17NTPR.power.connection']['status'],'no_fit');power['source']='scan';self.assertEqual(self.rows({'power':power})['F17NTPR.power.connection']['status'],'unknown')
 def test_official_pressure_boundaries_and_scan_uncertainty(self):
  for value,status in [(49.9,'no_fit'),(50,'pass'),(1000,'pass'),(1000.1,'no_fit')]:
   r=self.rows({'water_pressure':observation(value_kpa=value)})['F17NTPR.water_pressure'];self.assertEqual(r['status'],status);self.assertEqual(r['source']['pdf_page'],36)
  self.assertEqual(self.rows({'water_pressure':observation(source='scan',value_kpa=150)})['F17NTPR.water_pressure']['status'],'unknown')
 def test_nominal_accessory_length_is_not_the_assembled_hose_limit(self):
  p=self.rules['models']['F17NTPR'];self.assertEqual(p['inlet']['replacement_hose_lengths_mm'],[1250]);self.assertEqual(p['drain']['extension_piece_lengths_mm'],[500,1000,1600]);self.assertIsNone(p['inlet']['manufacturer_total_hose_limit_mm']);self.assertIsNone(p['drain']['manufacturer_total_hose_limit_mm'])
  group={'mode':'standalone'};sig=pose_signatures([self.c],group,{})['F17NTPR'];points=[[0,0,400],[500,0,400],[500,500,400]];site={'products':{'F17NTPR':{'connections':{'water':{'facility_id':'C','product_point':observation(position_mm=points[0],coordinate_frame='world_mm'),'path':observation(points_mm=points,pose_signature=sig,coordinate_frame='world_mm'),'hose':observation(usable_length_mm=1250,genuine=True,model_match=True,configuration_id='synthetic')}}}},'connection_points':{'C':observation(kind='water',position_mm=points[-1],coordinate_frame='world_mm')}}
  rows={r['id']:r for r in evaluate_site([self.c],group,site,self.rules)['checks']};self.assertEqual(rows['F17NTPR.water.reach']['status'],'pass');self.assertEqual(rows['F17NTPR.water.hose_spec']['status'],'unknown')
if __name__=='__main__':unittest.main()
