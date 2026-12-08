import unittest,copy,json
from pathlib import Path
from field_route import field_route_rows
class FieldRouteTests(unittest.TestCase):
 def setUp(self):
  self.m=json.loads((Path(__file__).resolve().parents[2]/'models/lg/water-purifiers/WD523VCT/metadata/contract.json').read_text('utf8'))
  points=[[0,0,0],[100,0,0]]
  self.s=dict(pose_revision=2,connection_points_mm={'appliance_supply':dict(status='confirmed',position=points[0]),'supply_site':dict(status='confirmed',position=points[1])},routes={'supply':dict(confirmed=True,pose_revision=2,points_mm=points,installer_assessment=dict(kind='site_verified',record_id='SYNTHETIC_QA_ONLY',checked_at='2026-12-08',points_mm=copy.deepcopy(points),pose_revision=2,water_pressure_checked=True,drain_layout_checked=True,acceptable=True))})
 def verdict(self):return field_route_rows(self.m,self.s)[0]['verdict']
 def test_documented_current_route(self):self.assertEqual(self.verdict(),'fit')
 def test_missing_record(self):
  self.s['routes']['supply']['installer_assessment'].pop('record_id');self.assertEqual(self.verdict(),'unknown')
 def test_stale_pose(self):
  self.s['pose_revision']=3;self.assertEqual(self.verdict(),'unknown')
 def test_changed_path_same_length(self):
  self.s['routes']['supply']['points_mm']=[[0,0,0],[0,100,0]];self.assertEqual(self.verdict(),'unknown')
 def test_missing_anchor(self):
  self.s['connection_points_mm']={};self.assertEqual(self.verdict(),'unknown')
 def test_negative_assessment(self):
  self.s['routes']['supply']['installer_assessment']['acceptable']=False;self.assertEqual(self.verdict(),'no_fit')
 def test_no_cross_sku_inheritance(self):
  self.m['sku']='WD523VHT';self.assertEqual(field_route_rows(self.m,self.s),[])
 def test_permission_is_not_assessment(self):
  self.s['work_scope']='utilities';self.s['routes']['supply'].pop('installer_assessment');self.assertEqual(self.verdict(),'unknown')
 def test_unknown_pressure(self):
  self.s['routes']['supply']['installer_assessment']['water_pressure_checked']=None;self.assertEqual(self.verdict(),'unknown')
