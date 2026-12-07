"""Compact dryer boundary/source/unknown checks, with no invented cross-stack pair."""
import json,unittest
from expansion_batch07 import MODELS,SKUS
from installation import evaluate
from field_installation import evaluate_site,load_rules
from stacking import compatibility
from test_batch04 import observation
class Batch07Tests(unittest.TestCase):
 def setUp(self):
  self.cs={s:json.loads((MODELS/s/'metadata/contract.json').read_text(encoding='utf-8')) for s in SKUS};self.rules=load_rules();self.table=json.loads((MODELS/'shared/compatibility.json').read_text(encoding='utf-8'))
 def rows(self,s,p,mode='standalone'):return {r['id']:r for r in evaluate_site([self.cs[s]],{'mode':mode},{'products':{s:p}},self.rules)['checks']}
 def test_compact_dimensions_boundaries_do_not_approve_installation(self):
  for s,c in self.cs.items():
   for axis,limit in [('width',600),('height',850),('depth',660)]:
    for delta,status in [(-.1,'no_fit'),(0,'pass'),(.1,'pass')]:
     r=evaluate([c],{'mode':'standalone'},{'space':{axis:observation(value_mm=limit+delta)}},self.table);self.assertEqual(next(x for x in r['site']['checks'] if x['id']=='closed_'+axis)['status'],status);self.assertNotEqual(r['site']['status'],'fit')
 def test_rear100_side50_top_not_invented(self):
  for s in SKUS:
   for side,limit in [('rear',100),('left',50),('right',50)]:
    for delta,status in [(-.1,'no_fit'),(0,'pass')]:
     r=self.rows(s,{'wall_clearance':{side:observation(value_mm=limit+delta)}})[s+'.wall.'+side];self.assertEqual(r['status'],status);self.assertEqual(r['source']['pdf_page'],33)
   self.assertIsNone(self.rules['models'][s]['wall_clearance_mm']['standalone']['top'])
 def test_manual_generic_kit_depth_table_does_not_confirm_any_exact_pair(self):
  for s in SKUS:
   self.assertEqual(compatibility('FX25GAR',s,'WMKITG',self.table)['status'],'needs_confirmation');self.assertFalse(self.rules['models'][s]['conditional_stacking_procedure']['automatic_pair_acceptance'])
 def test_tank_connection_is_required_and_stack_tank_is_excluded(self):
  for s in SKUS:
   p={'dryer_drain_mode':observation(mode='tank')};r=self.rows(s,p);self.assertEqual(r[s+'.tank_connection']['status'],'unknown');self.assertNotIn(s+'.water.route',r);self.assertNotIn(s+'.drain.route',r)
   p['tank_connection']=observation(connected=True);self.assertEqual(self.rows(s,p)[s+'.tank_connection']['status'],'pass');self.assertEqual(self.rows(s,p,'stacked')[s+'.dryer_drain_mode']['status'],'no_fit')
 def test_leveling_leg10_boundary_requires_correction_and_does_not_pass_on_permission(self):
  for s in SKUS:
   for value,status in [(9.9,'pass'),(10,'no_fit'),(10.1,'no_fit')]:
    r=self.rows(s,{'floor':{'leveling_leg':observation(value_mm=value)}})[s+'.floor.leveling_leg'];self.assertEqual(r['status'],status);self.assertEqual(r['source']['pdf_page'],36)
 def test_electric_alternatives_and_hidden_conditions_stay_pending(self):
  for s in SKUS:
   p=observation(voltage_v=220,grounded=True,dedicated_outlet=False,connection_verified=True,hidden_wiring_confirmed=True,outlet_id='O',circuit_id='C');r=self.rows(s,{'power':p})[s+'.power.connection'];self.assertEqual(r['status'],'unknown');self.assertIn(4,{x['pdf_page'] for x in r['official_sources']})
   p.update(grounded=False,dedicated_outlet=True);r=self.rows(s,{'power':p})[s+'.power.connection'];self.assertEqual(r['status'],'unknown');self.assertIn(34,{x['pdf_page'] for x in r['official_sources']});p['voltage_v']=230;self.assertEqual(self.rows(s,{'power':p})[s+'.power.connection']['status'],'no_fit');p['source']='scan';self.assertEqual(self.rows(s,{'power':p})[s+'.power.connection']['status'],'unknown')
if __name__=='__main__':unittest.main()
