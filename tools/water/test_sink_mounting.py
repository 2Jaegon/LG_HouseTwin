import unittest,json,copy
from pathlib import Path
from installation_review import evaluate_installation
R=Path(__file__).resolve().parents[2]
class SinkMountingTests(unittest.TestCase):
 def setUp(self):
  self.model=json.loads((R/'models/lg/water-purifiers/WU923ACB/metadata/contract.json').read_text('utf8'))
  self.site={'mounting_surface':'sink_bowl','evidence':{k:{'kind':'measured','measurement_point':'synthetic sink-bowl fixture'} for k in ['sink_hole','ring_seating','underside_fixing']}}
 def row(self,key):return next(r for r in evaluate_installation(self.model,self.site)['rows'] if r['id']==key)
 def test_fixing_boundaries(self):
  for w,d,status in [(101,70,'blocked'),(102,69,'blocked'),(102,70,'space_fit')]:
   with self.subTest(w=w,d=d):
    self.site['underside_fixing']={'width_mm':w,'depth_mm':d};self.assertEqual(self.row('underside_fixing')['status'],status);self.assertNotEqual(evaluate_installation(self.model,self.site)['status'],'space_fit')
 def test_ring_independent_from_hole(self):
  self.site.update(sink_hole={'diameter_mm':28},ring_seating={'clear_diameter_mm':51,'continuous_flat_support':True})
  self.assertEqual(self.row('sink_hole')['status'],'space_fit');self.assertEqual(self.row('ring_seating')['status'],'blocked')
 def test_ring_requires_continuous_surface(self):
  self.site['ring_seating']={'clear_diameter_mm':52};self.assertEqual(self.row('ring_seating')['status'],'unknown')
  self.site['ring_seating']['continuous_flat_support']=True;self.assertEqual(self.row('ring_seating')['status'],'space_fit')
 def test_hole_no_invented_tolerance(self):
  for value in [27.9,28.1]:
   self.site['sink_hole']={'diameter_mm':value};self.assertEqual(self.row('sink_hole')['status'],'blocked')
 def test_scan_not_measurement(self):
  self.site['sink_hole']={'diameter_mm':28};self.site['evidence']['sink_hole']['kind']='scan';self.assertEqual(self.row('sink_hole')['status'],'unknown')
 def test_scope_not_inherited(self):
  self.site.update(mounting_surface='ceramic_countertop',sink_hole={'diameter_mm':28});self.assertEqual(self.row('sink_hole')['status'],'unknown')
 def test_unknown_invalid_input(self):
  for value in [None,True,float('nan'),float('inf'),-28]:
   self.site['sink_hole']={'diameter_mm':value};self.assertEqual(self.row('sink_hole')['status'],'unknown')
 def test_other_sku_does_not_borrow(self):
  self.model['sku']='WU523ACB';self.site['sink_hole']={'diameter_mm':28};self.assertEqual(self.row('sink_hole')['status'],'unknown')
 def test_work_permission_does_not_approve(self):
  self.site.update(work_scope='utilities',underside_fixing={'width_mm':101,'depth_mm':70});self.assertEqual(self.row('underside_fixing')['status'],'blocked')
if __name__=='__main__':unittest.main()
