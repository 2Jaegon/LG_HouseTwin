import unittest,copy,json
from pathlib import Path
from installation_review import evaluate_installation
import test_rules

class ReviewTests(unittest.TestCase):
 def setUp(self):
  base=test_rules.RulesTests();base.setUp();self.m,self.s=base.m,base.s
  self.s.update(hose_passage='not_needed',body_extraction_clear=True,filter_replacement_clear=True)
  self.s['routes']['supply']=dict(points_mm=[[0,0,0],[100,0,0]],confirmed=True,pose_revision=0,continuous=True,crosses_walkway=False)
 def row(self,key):return next(r for r in evaluate_installation(self.m,self.s)['rows'] if r['id']==key)
 def test_scan_not_certification(self):
  self.s['evidence']={'supply:continuous':{'kind':'scan'}}
  self.assertEqual(self.row('supply:continuous')['status'],'unknown')
 def test_measured_continuity(self):
  self.s['evidence']={'supply:continuous':{'kind':'measured'}}
  self.assertEqual(self.row('supply:continuous')['status'],'space_fit')
 def test_island_disconnection(self):
  self.s['routes']['supply']['continuous']=False
  self.assertEqual(self.row('supply:continuous')['status'],'blocked')
 def test_permission_alone(self):
  self.s.update(hose_passage='new_required',work_scope='utilities')
  self.assertEqual(self.row('hose_passage')['status'],'blocked')
 def test_verified_work_plan(self):
  self.s.update(hose_passage='new_required',work_scope='furniture',work_plans={'hose_passage':dict(category='furniture',action='Create verified passage',feasibility='verified',completed=True)})
  self.assertEqual(self.row('hose_passage')['status'],'work_required')
  self.s['work_scope']='none';self.assertEqual(self.row('hose_passage')['status'],'blocked')
 def test_unverified_work_plan(self):
  self.s.update(hose_passage='new_required',work_scope='utilities',work_plans={'hose_passage':dict(category='plumbing',action='Review',feasibility='unknown')})
  self.assertEqual(self.row('hose_passage')['status'],'blocked')
 def test_unknown_crossing_not_blocked(self):
  self.s['routes']['supply'].update(crosses_walkway=None,protected_crossing=False)
  self.assertEqual(self.row('supply:protected_crossing')['status'],'unknown')
 def test_walkway_intersection(self):
  self.s['walkway_volumes_mm']=[dict(id='QA_ONLY',min=[40,-10,-10],max=[60,10,10],verified=True)]
  self.s['routes']['supply']['protected_crossing']=False
  self.assertEqual(self.row('supply:walkway:QA_ONLY')['status'],'blocked')
 def test_stale_continuity(self):
  self.s['pose_revision']=1
  self.assertEqual(self.row('supply:continuous')['status'],'unknown')
 def test_unpublished_mount(self):
  self.s['countertop_thickness_mm']=20
  self.assertEqual(self.row('countertop_thickness_mm')['status'],'unknown')
 def test_mount_boundary(self):
  self.m['mounting_requirements']={'countertop_thickness_mm':dict(status='verified',value=[10,30],source='SYNTHETIC_QA_ONLY')}
  self.s['evidence']={'countertop_thickness_mm':{'kind':'measured'}}
  for actual,status in [(9,'blocked'),(10,'space_fit'),(30,'space_fit'),(31,'blocked')]:
   self.s['countertop_thickness_mm']=actual
   self.assertEqual(self.row('countertop_thickness_mm')['status'],status)
 def test_row_contract(self):
  for row in evaluate_installation(self.m,self.s)['rows']:
   for key in ['status','input_evidence','comparison','reason','measurement_point','prerequisite_work','rule_basis']:self.assertIn(key,row)

if __name__=='__main__':unittest.main()
