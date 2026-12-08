"""Synthetic inputs test code behavior; they are not a real site approval."""
from pathlib import Path
import copy,hashlib,json,unittest
from field_installation import evaluate_site,pose_signatures,load_rules
R=Path(__file__).resolve().parents[2];M=R/'models/lg/laundry'
C={s:json.loads((M/s/'metadata/contract.json').read_text('utf8')) for s in ['FX25GAR','RD20ENER','RG20GN']}
def obs(**kw):return {'source':'field_confirmed','verified':True,'evidence_ref':'SYNTHETIC inspection report','datum':'finished floor / marked survey points','point_ids':['P1','P2'],'coordinate_frame':'project_world_mm',**kw}
class FieldTests(unittest.TestCase):
 def setUp(self):
  self.cs=[copy.deepcopy(C['FX25GAR'])];self.g={'mode':'standalone','poses':[{'origin_mm':[0,0,0],'yaw_rad':0}]};self.rules=load_rules();self.site={'products':{'FX25GAR':{}},'connection_points':{}};self.site['products']['FX25GAR']['observation_pose_signature']=pose_signatures(self.cs,self.g,self.site)['FX25GAR']
 def checks(self):return {c['id']:c for c in evaluate_site(self.cs,self.g,self.site,self.rules)['checks']}
 def mark_height(self):
  signatures=pose_signatures(self.cs,self.g,self.site)
  for sku,sig in signatures.items():self.site['products'].setdefault(sku,{})['observation_pose_signature']=sig
  self.site['space']['height']['pose_signature']=hashlib.sha256(json.dumps(signatures,sort_keys=True,separators=(',',':')).encode()).hexdigest()
 def connection(self,kind='water',height=0):
  sig=pose_signatures(self.cs,self.g,self.site)['FX25GAR'];self.site['connection_points'][kind+'-point']=obs(kind=kind,position_mm=[1000,height,800],height_mm=height,height_datum='finished_floor')
  self.site['products']['FX25GAR'].setdefault('connections',{})[kind]={'facility_id':kind+'-point','product_point':obs(position_mm=[0,0,0]),'path':obs(points_mm=[[0,0,0],[0,height,800],[1000,height,800]],pose_signature=sig),'hose':obs(usable_length_mm=2000,genuine=True,model_match=True,configuration_id='original_supplied'),'condition':obs(not_kinked=True,not_crushed=True,not_submerged=True)}
  return self.site['products']['FX25GAR']['connections'][kind]
 def test_pin_alone_does_not_pass_and_water_drain_are_separate(self):
  self.site['connections']={'water':{'source':'position_only'},'drain':{'source':'position_only'}};c=self.checks();self.assertEqual(c['FX25GAR.water.route']['status'],'unknown');self.assertEqual(c['FX25GAR.drain.route']['status'],'unknown')
 def test_polyline_not_endpoint_distance(self):
  r=self.connection();r['hose']['usable_length_mm']=1500;c=self.checks()['FX25GAR.water.reach'];self.assertEqual(c['status'],'no_fit');self.assertAlmostEqual(c['comparison']['actual'],1800);self.assertEqual(c['comparison']['required'],1500)
 def test_connection_type_cannot_be_reused_for_another_service(self):
  self.connection();self.site['connection_points']['water-point']['kind']='drain';self.assertEqual(self.checks()['FX25GAR.water.route']['status'],'no_fit')
 def test_drain_height_boundary(self):
  for h,status in [(499.9,'pass'),(500,'pass'),(500.1,'no_fit')]:
   self.connection('drain',h);self.assertEqual(self.checks()['FX25GAR.drain.height']['status'],status)
 def test_drain_height_wrong_reference_is_unknown(self):
  self.connection('drain',500);self.site['connection_points']['drain-point']['height_datum']='product_top';self.assertEqual(self.checks()['FX25GAR.drain.height']['status'],'unknown')
 def test_connection_coordinates_require_a_common_frame(self):
  r=self.connection();r['product_point'].pop('coordinate_frame');self.assertEqual(self.checks()['FX25GAR.water.route']['status'],'unknown')
 def test_unknown_manufacturer_hose_total_stays_unknown(self):
  self.connection();c=self.checks();self.assertEqual(c['FX25GAR.water.reach']['status'],'pass');self.assertEqual(c['FX25GAR.water.hose_spec']['status'],'unknown')
 def test_movement_invalidates_verified_route(self):
  self.connection();self.g['poses'][0]['origin_mm'][0]=500;c=self.checks()['FX25GAR.water.route'];self.assertEqual(c['status'],'unknown');self.assertTrue(c['revalidation_required'])
 def test_scan_cannot_verify_hidden_pipes(self):
  self.connection();self.site['products']['FX25GAR']['hidden_pipes']=obs(source='scan',clear=True);self.assertEqual(self.checks()['FX25GAR.hidden_pipes']['status'],'unknown')
 def test_scan_cannot_verify_floor_support(self):
  self.site['products']['FX25GAR']['floor']={'support':obs(source='scan',sufficient=True,all_feet_supported=True)};self.assertEqual(self.checks()['FX25GAR.floor.support']['status'],'unknown')
 def test_permission_alone_does_not_resolve_floor_failure(self):
  self.site['products']['FX25GAR']['floor']={'support':obs(sufficient=False,all_feet_supported=False)};self.site['work_permissions']={'floor_leveling':True};self.assertEqual(self.checks()['FX25GAR.floor.support']['status'],'no_fit')
 def test_feasible_authorized_work_is_conditional_not_pass(self):
  self.site['products']['FX25GAR']['floor']={'support':obs(sufficient=False,all_feet_supported=False)};self.site['work_permissions']={'floor_leveling':True};self.site['work_plans']={'FX25GAR.floor.support':obs(action='floor_leveling',state='planned',model_scope='FX25GAR',feasible=True)};c=self.checks()['FX25GAR.floor.support'];self.assertEqual(c['status'],'conditional');self.assertEqual(c['current_status'],'no_fit');self.assertFalse(c['work']['completed'])
 def test_work_plan_action_must_match_failed_item(self):
  self.site['products']['FX25GAR']['floor']={'support':obs(sufficient=False)};self.site['work_permissions']={'floor_leveling':True};self.site['work_plans']={'FX25GAR.floor.support':obs(action='new_outlet_or_circuit',state='planned',model_scope='FX25GAR',feasible=True)};self.assertEqual(self.checks()['FX25GAR.floor.support']['status'],'no_fit')
 def test_group_work_plan_requires_all_affected_models(self):
  self.cs.append(copy.deepcopy(C['RD20ENER']));self.g.update(mode='parallel',poses=self.g['poses']+[{'origin_mm':[800,0,0],'yaw_rad':0}]);self.site['delivery_route']=obs(complete=True,transport_state='bare',segments=[obs(id='door',width_mm=699.9,height_mm=1200,orientation='front_first',turns=False)]);self.site['work_permissions']={'door_or_frame_work':True};plan=obs(action='door_or_frame_work',state='planned',feasible=True);self.site['work_plans']={'delivery.path':plan};self.assertEqual(self.checks()['delivery.path']['status'],'no_fit');plan['model_scope']=['FX25GAR','RD20ENER'];self.assertEqual(self.checks()['delivery.path']['status'],'conditional')
 def test_electrical_scan_cannot_become_verified(self):
  self.site['products']['FX25GAR']['power']=obs(source='scan',voltage_v=220,grounded=True,dedicated_outlet=True,connection_verified=True,circuit_id='C1',outlet_id='O1',hidden_wiring_confirmed=True);self.assertEqual(self.checks()['FX25GAR.power.connection']['status'],'unknown')
 def test_outlet_violation_and_shared_circuit_are_distinct(self):
  self.cs.append(copy.deepcopy(C['RD20ENER']));self.g.update(mode='parallel',poses=self.g['poses']+[{'origin_mm':[800,0,0],'yaw_rad':0}]);self.site['products']['RD20ENER']={}
  for i,s in enumerate(['FX25GAR','RD20ENER']):self.site['products'][s].update(observation_pose_signature=pose_signatures(self.cs,self.g,self.site)[s],power=obs(voltage_v=220,grounded=True,dedicated_outlet=True,connection_verified=True,circuit_id='SHARED',outlet_id='O'+str(i),hidden_wiring_confirmed=True))
  self.assertEqual(self.checks()['electrical.circuit_sharing']['status'],'unknown');self.site['products']['FX25GAR']['power']['dedicated_outlet']=False;self.assertEqual(self.checks()['FX25GAR.power.connection']['status'],'no_fit')
 def test_top_clearance_after_base_adjustment(self):
  self.site['products']['FX25GAR']['floor']={'base_raise':obs(value_mm=20)}
  for height,status in [(1014.9,'no_fit'),(1015,'pass')]:
   self.site['space']={'height':obs(value_mm=height)};self.mark_height();self.assertEqual(self.checks()['height.after_adjustment']['status'],status)
 def test_unknown_stack_height_is_not_decided_from_body_sum(self):
  self.cs.append(copy.deepcopy(C['RD20ENER']));self.g.update(mode='stacked',kit='WMKITG',poses=self.g['poses']+[{'origin_mm':[0,1005,0],'yaw_rad':0}]);self.site['products']['FX25GAR']['floor']={'base_raise':obs(value_mm=30)}
  for height,status in [(1019.9,'no_fit'),(1020,'unknown'),(1950,'unknown'),(2000,'unknown')]:
   self.site['space']={'height':obs(value_mm=height)};self.mark_height();c=self.checks()['height.after_adjustment'];self.assertEqual(c['status'],status);self.assertTrue(c['comparison']['lower_bound_only'])
 def test_height_and_circuit_observations_expire_after_move(self):
  self.site['products']['FX25GAR'].update(floor={'base_raise':obs(value_mm=0)},power=obs(circuit_id='C1',outlet_id='O1',hidden_wiring_confirmed=True));self.site['space']={'height':obs(value_mm=1100)};self.mark_height();self.assertEqual(self.checks()['height.after_adjustment']['status'],'pass');self.assertEqual(self.checks()['electrical.circuit_sharing']['status'],'pass');self.g['poses'][0]['origin_mm'][0]=10;c=self.checks();self.assertEqual(c['height.after_adjustment']['status'],'unknown');self.assertEqual(c['electrical.circuit_sharing']['status'],'unknown')
 def test_parallel_height_uses_each_unit_adjustment_and_upper_clearance(self):
  self.cs.append(copy.deepcopy(C['RD20ENER']));self.g.update(mode='parallel',poses=self.g['poses']+[{'origin_mm':[800,0,0],'yaw_rad':0}]);self.site['products']={s:{'floor':{'base_raise':obs(value_mm=0)}} for s in ['FX25GAR','RD20ENER']}
  for h,status in [(1189.9,'no_fit'),(1190,'pass')]:
   self.site['space']={'height':obs(value_mm=h)};self.mark_height();row=self.checks()['height.after_adjustment'];self.assertEqual(row['comparison']['required'],1190);self.assertEqual(row['status'],status)
 def test_hose_plug_clearance_needs_a_real_observation(self):
  p=self.site['products']['FX25GAR'];p['hose_plug_clearance']=obs(source='scan',hoses_clear=True,plug_and_cord_clear=True,tap_clear=True);self.assertEqual(self.checks()['FX25GAR.hose_plug_clearance']['status'],'unknown');p['hose_plug_clearance']['source']='field_confirmed';self.assertEqual(self.checks()['FX25GAR.hose_plug_clearance']['status'],'pass');p['hose_plug_clearance']['plug_and_cord_clear']=False;self.assertEqual(self.checks()['FX25GAR.hose_plug_clearance']['status'],'no_fit')
 def test_preview_door_motion_is_never_functional_inspection(self):
  sig=pose_signatures(self.cs,self.g,self.site)['FX25GAR'];self.site['products']['FX25GAR']['access']={'door_full_sweep':obs(clear=True,method='preview',pose_signature=sig,closed_checked=True,middle_checked=True,mechanical_stop_checked=True)};self.assertEqual(self.checks()['FX25GAR.access.door_full_sweep']['status'],'unknown')
 def test_actual_clear_and_obstructed_functional_sweep(self):
  sig=pose_signatures(self.cs,self.g,self.site)['FX25GAR'];row=obs(clear=True,method='physical_function_test',pose_signature=sig,closed_checked=True,middle_checked=True,mechanical_stop_checked=True);self.site['products']['FX25GAR']['access']={'door_full_sweep':row};self.assertEqual(self.checks()['FX25GAR.access.door_full_sweep']['status'],'pass');row['clear']=False;self.assertEqual(self.checks()['FX25GAR.access.door_full_sweep']['status'],'no_fit')
 def test_floor_survey_cannot_follow_product_after_move(self):
  self.site['products']['FX25GAR'].update(observation_pose_signature=pose_signatures(self.cs,self.g,self.site)['FX25GAR'],floor={'support':obs(sufficient=True,all_feet_supported=True,subfloor_confirmed=True)})
  self.assertEqual(self.checks()['FX25GAR.floor.support']['status'],'pass');self.g['poses'][0]['origin_mm'][0]=900;self.assertEqual(self.checks()['FX25GAR.floor.support']['status'],'unknown')
 def test_delivery_and_assembly_are_separate(self):
  self.cs.append(copy.deepcopy(C['RD20ENER']));self.g.update(mode='stacked',kit='WMKITG',poses=self.g['poses']+[{'origin_mm':[0,1005,0],'yaw_rad':0}])
  self.site['delivery_route']=obs(complete=True,transport_state='bare',segments=[obs(id='door',width_mm=699.9,height_mm=1200,orientation='front_first',turns=False)]);c=self.checks();self.assertEqual(c['delivery.path']['status'],'no_fit');self.assertEqual(c['assembly.workspace']['status'],'unknown')
 def test_dryer_models_do_not_share_unconfirmed_stacked_modes(self):
  self.cs=[copy.deepcopy(C['RG20GN'])];self.g['mode']='stacked';self.site={'products':{'RG20GN':{'dryer_drain_mode':obs(mode='tank')}}};self.assertEqual(self.checks()['RG20GN.dryer_drain_mode']['status'],'unknown')
 def test_wash_tower_is_one_body_without_inferred_unit_kit(self):
  c=copy.deepcopy(C['FX25GAR']);c.update(sku='UNREGISTERED-TOWER',category='wash_tower');self.cs=[c];self.g['mode']='one_body';checks=self.checks();self.assertEqual(checks['layout.product_kind']['status'],'pass');self.assertEqual(checks['UNREGISTERED-TOWER.model_rules']['status'],'unknown')
 def test_all_rows_expose_reasons_points_evidence_and_prerequisites(self):
  for c in self.checks().values():
   for key in ['result_type','comparison','measurement','prerequisites','input_evidence','official_sources']:self.assertIn(key,c)
if __name__=='__main__':unittest.main()
