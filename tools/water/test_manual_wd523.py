import unittest,json
from pathlib import Path
from rules import evaluate
class ManualWD523(unittest.TestCase):
 def setUp(self):self.m=json.loads((Path(__file__).resolve().parents[2]/'models/lg/water-purifiers/WD523VCT/metadata/contract.json').read_text('utf8'))
 def row(self,s,key):return next(r for r in evaluate(self.m,s)['rows'] if r['id']==key)
 def test_wall_boundary(self):
  for n,status in [(99,'no_fit'),(100,'fit'),(101,'fit')]:self.assertEqual(self.row({'wall_gap_mm':n},'wall_gap_mm')['verdict'],status)
 def test_pressure_boundary(self):
  for n,status in [(146,'no_fit'),(147,'fit'),(780,'fit'),(781,'no_fit')]:self.assertEqual(self.row({'water_pressure_kpa':n},'water_pressure_kpa')['verdict'],status)
 def test_maintenance_not_invented(self):
  self.assertIsNone(self.m['maintenance']['clearance_mm']);self.assertEqual(self.row({'service_access_confirmed':True},'filter_access')['verdict'],'unknown');self.assertEqual(self.row({'service_access_confirmed':False,'service_access_source':'measured'},'filter_access')['verdict'],'no_fit')
 def test_no_shared_outlet_or_hot_water(self):
  for key in ['exclusive_outlet','cold_potable_supply']:
   self.assertEqual(self.row({key:False},key)['verdict'],'no_fit');self.assertEqual(self.row({},key)['verdict'],'unknown')
 def test_tray_not_drain(self):self.assertEqual(self.m['drainage'],'sink_connection');self.assertEqual(self.row({},'drain_pin')['verdict'],'unknown')
 def test_field_evidence_and_scan_are_distinct(self):
  from installation_review import evaluate_installation
  for kind,expected in [('site_verified','space_fit'),('measured','space_fit'),('scan','unknown')]:
   r=evaluate_installation(self.m,{'exclusive_outlet':True,'evidence':{'exclusive_outlet':{'kind':kind}}})
   row=next(x for x in r['rows'] if x['id']=='exclusive_outlet');self.assertEqual(row['status'],expected);self.assertTrue(row['measurement_point'])
   self.assertNotEqual(r['status'],'space_fit')
