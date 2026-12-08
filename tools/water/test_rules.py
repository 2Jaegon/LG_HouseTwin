import unittest,copy,math
from rules import evaluate,route_length,sweep
class RulesTests(unittest.TestCase):
 def setUp(self):
  self.m={'sku':'SYNTHETIC_QA_ONLY','placement':'under_sink','supply':'mains','drainage':'not_required','manual_verified':True,'external_components':{'inventory_complete':True,'items':[]},'connections':[{'id':'head_bracket','max_mm':130,'verified':True},{'id':'bracket_body','max_mm':600,'verified':True}],'motion':{'preview_only':False},'unknowns':[]}
  self.s={'support':True,'mount':True,'cabinet':True,'service':True,'clearances':True,'power':True,'external':True,'water_pin':{'status':'confirmed'},'power_pin':{'status':'confirmed'},'routes':{k:{'confirmed':True,'points_mm':[[0,0,0],[n,0,0]],'pose_revision':0} for k,n in [('head_bracket',130),('bracket_body',600)]},'pose_revision':0,'obstacles_mm':[],'geometry_verified':True,'rotation_checked':True}
  self.s['connection_points_mm']={}
  for c in self.m['connections']:
   c['from_id']=c['id']+':from';c['to_id']=c['id']+':to'
   self.s['connection_points_mm'][c['from_id']]={'status':'confirmed','position':[0,0,0]}
   self.s['connection_points_mm'][c['to_id']]={'status':'confirmed','position':[c['max_mm'],0,0]}
 def test_endpoint_moved_invalidates_route(self):
  self.s['connection_points_mm']['head_bracket:to']['position']=[0,130,0]
  self.assertEqual(evaluate(self.m,self.s)['verdict'],'unknown')
 def test_missing_endpoint_never_passes(self):
  self.s['connection_points_mm']={}
  self.assertEqual(evaluate(self.m,self.s)['verdict'],'unknown')
 def test_missing_supply_never_passes(self):
  self.s.pop('water_pin');self.assertEqual(evaluate(self.m,self.s)['verdict'],'unknown')
 def test_segment_not_sum(self):
  self.s['routes']['head_bracket']['points_mm'][1][0]=131;self.s['routes']['bracket_body']['points_mm'][1][0]=599
  self.s['connection_points_mm']['head_bracket:to']['position']=[131,0,0]
  self.s['connection_points_mm']['bracket_body:to']['position']=[599,0,0]
  self.assertEqual(evaluate(self.m,self.s)['verdict'],'no_fit')
 def test_overlength_unanchored_unknown(self):
  self.s['routes']['head_bracket']['points_mm'][1][0]=131
  self.assertEqual(evaluate(self.m,self.s)['verdict'],'unknown')
 def test_countertop_does_not_require_mount_hole(self):
  self.m['placement']='countertop';self.s.pop('mount')
  self.assertNotIn('mount',[r['id'] for r in evaluate(self.m,self.s)['rows']])
 def test_floor_does_not_inherit_sink_mount(self):
  self.m['placement']='floor_standing';self.s.pop('mount')
  self.assertNotIn('mount',[r['id'] for r in evaluate(self.m,self.s)['rows']])
 def test_segment_boundary(self):self.assertEqual(evaluate(self.m,self.s)['verdict'],'fit')
 def test_stale_route(self):
  self.s['pose_revision']=1;self.assertEqual(evaluate(self.m,self.s)['verdict'],'unknown')
 def test_hidden_trap_blocks(self):
  self.s['collisions']=[{'id':'trap','verified':True}];self.s['equipment_visible']=False
  self.assertEqual(evaluate(self.m,self.s)['verdict'],'no_fit')
 def test_unknown_external(self):
  self.m['external_components']['inventory_complete']=False;self.assertEqual(evaluate(self.m,self.s)['verdict'],'unknown')
 def test_construction_intent_not_fit(self):
  self.s['mount']=None;self.s['allow_drilling']=True;self.assertEqual(evaluate(self.m,self.s)['verdict'],'unknown')
 def test_negative_nonfinite(self):
  for n in [float('nan'),float('inf')]:self.assertIsNone(route_length([[0,0,0],[n,0,0]]))
 def test_intermediate_rotation(self):
  # Capsule sweeps across x=100,z=100 at 45 degrees; both endpoints are clear.
  obstacle={'min':[95,90,95],'max':[105,110,105]}
  self.assertFalse(sweep(0,0,[0,100,0],150,5,[obstacle])['hit'])
  self.assertFalse(sweep(90,90,[0,100,0],150,5,[obstacle])['hit'])
  self.assertTrue(sweep(0,90,[0,100,0],150,5,[obstacle])['hit'])
 def test_preview_collision_not_certified(self):
  self.s['collisions']=[{'id':'estimated_head','verified':False}];self.assertEqual(evaluate(self.m,self.s)['verdict'],'unknown')
 def test_manual_numeric_boundaries(self):
  self.m['installation_facts']={'water_pressure_kpa':{'value':[147,780],'status':'verified'}}
  for value,want in [(146,'no_fit'),(147,'fit'),(780,'fit'),(781,'no_fit'),(None,'unknown')]:
   self.s['water_pressure_kpa']=value;self.assertEqual(evaluate(self.m,self.s)['verdict'],want)
 def test_conflicting_datum_never_passes(self):
  self.m['installation_facts']={'wall_gap_mm':{'value':10,'status':'conflicting_datum'}};self.s['wall_gap_mm']=100
  self.assertEqual(evaluate(self.m,self.s)['verdict'],'unknown')
if __name__=='__main__':unittest.main()
