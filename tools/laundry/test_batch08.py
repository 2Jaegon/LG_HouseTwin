"""One-body source boundaries, separate routes, stale observations, and preview limits."""
import copy,json,unittest
from expansion_batch08 import MODELS
from field_installation import evaluate_site,load_rules,pose_signatures
from installation import evaluate
def observation(**values):return {'source':'field_confirmed','verified':True,'evidence_ref':'SYNTHETIC boundary fixture','datum':'marked synthetic outlet / product plane','point_ids':['P1','P2'],**values}
S='W2421EEAMR'
class Batch08Tests(unittest.TestCase):
 def setUp(self):
  self.c=json.loads((MODELS/S/'metadata/contract.json').read_text(encoding='utf-8'));self.rules=load_rules();self.table=json.loads((MODELS/'shared/compatibility.json').read_text(encoding='utf-8'));self.group={'mode':'one_body','kit':None}
 def test_saved_unknown_drain_choice_is_pending_not_an_official_exclusion(self):
  for value in [None,'','unknown','needs_confirmation']:
   r=self.rows({'dryer_drain_mode':observation(mode=value)})[S+'.dryer_drain_mode'];self.assertEqual(r['status'],'unknown');self.assertIsNone(r['comparison']['actual'])
  self.assertEqual(self.rows({'dryer_drain_mode':observation(mode='tank')})[S+'.dryer_drain_mode']['status'],'no_fit')
  self.assertEqual(self.rows({'dryer_drain_mode':observation(mode='external_hose')})[S+'.dryer_drain_mode']['status'],'pass')
 def rows(self,p=None,site=None,group=None):
  site=copy.deepcopy(site or {});site.setdefault('products',{})[S]=p or {};return {r['id']:r for r in evaluate_site([self.c],group or self.group,site,self.rules)['checks']}
 def test_one_body_nominal_boundaries_are_not_a_completed_stack_height(self):
  for axis,limit in [('width',700),('height',1890),('depth',830)]:
   for delta,status in [(-.1,'no_fit'),(0,'pass'),(.1,'pass')]:
    r=evaluate([self.c],self.group,{'space':{axis:observation(value_mm=limit+delta)}},self.table);self.assertEqual(next(x for x in r['site']['checks'] if x['id']=='closed_'+axis)['status'],status);self.assertNotEqual(r['site']['status'],'fit')
 def test_tap_location_controls_exact_model_wall_boundaries(self):
  for case,limits in [('rear',{'rear':200,'left':300,'right':50}),('left_side_as_illustrated',{'rear':100,'left':150,'right':50})]:
   for side,limit in limits.items():
    for delta,status in [(-.1,'no_fit'),(0,'pass')]:
     r=self.rows({'tap_layout':observation(case=case),'wall_clearance':{side:observation(value_mm=limit+delta)}})[S+'.wall.'+side];self.assertEqual(r['status'],status);self.assertEqual(r['comparison']['required'],limit);self.assertEqual(r['source']['pdf_page'],50)
  for case in ['unknown','right_side_unverified']:
   r=self.rows({'tap_layout':observation(case=case),'wall_clearance':{'left':observation(value_mm=150)}});self.assertEqual(r[S+'.tap_layout']['status'],'unknown');self.assertEqual(r[S+'.wall.left']['status'],'unknown');self.assertIsNone(r[S+'.wall.left']['comparison']['required'])
 def test_hprime_2000_and_post_adjustment_are_separate(self):
  p={'tap_layout':observation(case='rear')}
  for value,status in [(1999.9,'no_fit'),(2000,'pass'),(2000.1,'pass')]:
   r=self.rows(p,{'space':{'height':observation(value_mm=value)}})[S+'.space.minimum_height'];self.assertEqual(r['status'],status);self.assertEqual(r['comparison']['required'],2000)
  self.assertIsNone(self.rules['models'][S]['conditional_tap_clearance_mm']['rear']['top'])
  p['floor']={'base_raise':observation(value_mm=150)};r=self.rows(p,{'space':{'height':observation(value_mm=2000)}});self.assertEqual(r['height.after_adjustment']['status'],'no_fit');self.assertEqual(r['height.after_adjustment']['comparison']['required'],2040)
 def test_four_connections_cannot_substitute_for_each_other(self):
  sig=pose_signatures([self.c],self.group,{})[S];points=[[0,0,0],[500,0,0],[500,500,0]];con={'facility_id':'C','product_point':observation(position_mm=points[0],coordinate_frame='world_mm'),'path':observation(points_mm=points,coordinate_frame='world_mm',pose_signature=sig),'hose':observation(usable_length_mm=1500,genuine=True,model_match=True,configuration_id='synthetic')};p={'connections':{'water':con}};r=self.rows(p,{'connection_points':{'C':observation(kind='water',position_mm=points[-1],coordinate_frame='world_mm')}});self.assertEqual(r[S+'.water.route']['status'],'pass');self.assertEqual(r[S+'.water.reach']['status'],'pass');self.assertEqual(r[S+'.water.hose_spec']['status'],'unknown')
  for channel in ['dryer_water','drain','dryer_drain']:self.assertEqual(r[S+'.'+channel+'.route']['status'],'unknown')
 def test_nominal_parts_are_not_manufacturer_total_limits(self):
  p=self.rules['models'][S];self.assertEqual(p['inlet']['nominal_replacement_parts_mm']['dryer_water'],380);self.assertEqual(p['drain']['nominal_replacement_parts_mm']['dryer_drain'],2100);self.assertIsNone(p['inlet']['manufacturer_total_hose_limit_mm']);self.assertIsNone(p['drain']['manufacturer_total_hose_limit_mm'])
 def test_both_drain_heights_and_floor_contact_are_independent(self):
  sig=pose_signatures([self.c],self.group,{})[S]
  for channel in ['drain','dryer_drain']:
   for height,status in [(499.9,'pass'),(500,'pass'),(500.1,'no_fit')]:
    p={'connections':{channel:{'facility_id':'D','path':observation(pose_signature=sig),'condition':observation(end_on_floor=False)}}};r=self.rows(p,{'connection_points':{'D':observation(height_mm=height,height_datum='finished_floor')}});self.assertEqual(r[S+'.'+channel+'.height']['status'],status);self.assertEqual(r[S+'.'+channel+'.end_on_floor']['status'],'no_fit')
   for contact,status in [(None,'unknown'),(True,'pass'),(False,'no_fit')]:self.assertEqual(self.rows({'connections':{channel:{'condition':observation(end_on_floor=contact)}}})[S+'.'+channel+'.end_on_floor']['status'],status)
 def test_physical_observations_do_not_follow_a_moved_or_raised_product(self):
  g={**self.group,'poses':[{'origin_mm':[0,0,0],'yaw_rad':0}]};sig=pose_signatures([self.c],g,{})[S];p={'observation_pose_signature':sig,'tap_layout':observation(case='rear'),'wall_clearance':{'rear':observation(value_mm=200)},'water_pressure':observation(value_kpa=100),'power':observation(voltage_v=220,grounded=True,dedicated_outlet=True,connection_verified=True,hidden_wiring_confirmed=True,outlet_id='O',circuit_id='C'),'connections':{'drain':{'condition':observation(not_kinked=True,not_crushed=True,not_submerged=True,end_on_floor=True)}},'cold_branch_assembly':observation(verified_connection=True)};ids=[S+x for x in ['.tap_layout','.wall.rear','.water_pressure','.power.connection','.drain.condition','.drain.end_on_floor','.water.branch_assembly']];r=self.rows(p,group=g)
  for id in ids:self.assertEqual(r[id]['status'],'pass',id)
  moved=copy.deepcopy(g);moved['poses'][0]['origin_mm'][0]=50
  for id in ids:self.assertEqual(self.rows(p,group=moved)[id]['status'],'unknown',id)
  raised=copy.deepcopy(p);raised['floor']={'base_raise':observation(value_mm=10)}
  for id in ids:self.assertEqual(self.rows(raised,group=g)[id]['status'],'unknown',id)
 def test_power_configuration_and_3500w_option_are_not_automatic_approval(self):
  p=self.rules['models'][S];self.assertEqual(p['electrical']['grounded_single_product_multi_outlet_option']['minimum_power_rating_w'],3500);self.assertIsNone(p['electrical']['required_connection_count']);power=observation(voltage_v=220,grounded=True,dedicated_outlet=False,connection_verified=True,hidden_wiring_confirmed=True,outlet_id='O',circuit_id='C');r=self.rows({'power':power,'power_dryer':power});self.assertEqual(r[S+'.power.connection']['status'],'unknown');self.assertEqual(r[S+'.power.model_configuration']['status'],'unknown');self.assertEqual(r['electrical.circuit_sharing']['status'],'unknown');power['voltage_v']=230;self.assertEqual(self.rows({'power':power})[S+'.power.connection']['status'],'no_fit')
 def test_two_door_mid_angle_hits_remain_preview_only(self):
  site={'obstacles':[{'id':'middle_only','min_mm':[0,400,790],'max_mm':[100,600,850]}]};r=evaluate([self.c],self.group,site,self.table);self.assertEqual(len(r['skus']),1);self.assertEqual(len(r['motion']['swept_envelopes']),2);self.assertEqual({x['door_channel'] for x in r['motion']['swept_envelopes']},{'washer','dryer'});self.assertEqual(len(r['motion']['official_open_depths']),1);self.assertEqual(r['motion']['official_open_depths'][0]['value'],1410);hits=r['motion']['hits'];self.assertTrue(hits);self.assertTrue(all(0<h['angle_deg']<115 and h['door_channel']=='washer' and h['physical_verdict'] is False for h in hits));self.assertEqual(r['motion']['status'],'unknown');self.assertNotEqual(r['site']['status'],'fit')
 def test_unknown_model_does_not_pass_generic_300mm_escape_example(self):
  c=copy.deepcopy(self.c);c['sku']='TOWER-UNVERIFIED';site={'products':{c['sku']:{'tap_layout':observation(case='rear')}},'assembly_workspace':observation(tap_location='rear',technician_escape=observation(value_mm=300,clear=True))};r={x['id']:x for x in evaluate_site([c],self.group,site,self.rules)['checks']};self.assertEqual(r['assembly.technician_escape']['status'],'unknown');self.assertIsNone(r['assembly.technician_escape']['comparison']['required'])
 def test_exact_rear_case_escape_boundary_and_clear_path_are_separate(self):
  for width,clear,status in [(299.9,True,'no_fit'),(300,True,'pass'),(300,None,'unknown'),(300,False,'no_fit')]:
   r=self.rows({'tap_layout':observation(case='rear')},{'assembly_workspace':observation(technician_escape=observation(value_mm=width,clear=clear))})['assembly.technician_escape'];self.assertEqual(r['status'],status);self.assertEqual(r['source']['pdf_page'],50)
 def test_tower_tank_is_not_approved_by_an_invented_tank_connection(self):
  r=self.rows({'dryer_drain_mode':observation(mode='tank'),'tank_connection':observation(connected=True)});self.assertEqual(r[S+'.dryer_drain_mode']['status'],'no_fit');self.assertNotIn(S+'.tank_connection',r);self.assertIn(S+'.dryer_drain.route',r)
 def test_existing_washer_floor_contact_is_not_approved_by_height_alone(self):
  c=json.loads((MODELS/'FX25GAR/metadata/contract.json').read_text(encoding='utf-8'));r={x['id']:x for x in evaluate_site([c],{'mode':'standalone'},{'products':{'FX25GAR':{'connections':{'drain':{'condition':observation(end_on_floor=False)}}}}},self.rules)['checks']};self.assertEqual(r['FX25GAR.drain.end_on_floor']['status'],'no_fit')
if __name__=='__main__':unittest.main()
