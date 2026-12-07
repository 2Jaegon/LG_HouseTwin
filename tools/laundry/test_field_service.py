from pathlib import Path
import sys,tempfile,math,unittest,copy
R=Path(__file__).resolve().parents[2];sys.path.insert(0,str(R/'tmp/housetwin-dev/tools'))
from laundry_service import LaundryService
def obs(**values):return {'source':'field_confirmed','verified':True,'datum':'SYNTHETIC marked floor points','point_ids':['P1','P2'],'evidence_ref':'SYNTHETIC survey only',**values}
class ServiceFieldTests(unittest.TestCase):
 def test_older_saved_results_are_recomputed_without_a_write(self):
  with tempfile.TemporaryDirectory(dir=R/'tmp') as path:
   s=LaundryService(storage=Path(path));s.seed_projects();room=s.get_room('local-ugscan').model_dump(mode='json');room['objects']=[];room['openings']=[];s.import_local_room('older-r3',room,'SYNTHETIC older result','synthetic_fixture');out=s.place_at('older-r3','FX25GAR',[0,0],math.pi/2,False);id=out['placement']['placement_id'];p=s.get_project('older-r3');g=p['laundry_groups'][p['scene_state']['placements'][0]['laundry_group_id']];g['result']={'schema_version':1,'skus':['FX25GAR'],'site':{'status':'fit','checks':[]}}
   super(LaundryService,s)._save_project(p)
   before={x.name:x.read_bytes() for x in Path(path).rglob('*') if x.is_file() and not x.name.endswith(('-wal','-shm'))};r=s.laundry_data('older-r3',id);self.assertEqual(r['result']['assessment_revision'],'installation-r4');self.assertNotEqual(r['result']['site']['status'],'fit');self.assertIn('FX25GAR',r['result']['field_context']['pose_signatures']);after={x.name:x.read_bytes() for x in Path(path).rglob('*') if x.is_file() and not x.name.endswith(('-wal','-shm'))};self.assertEqual(before,after)
 def test_site_evidence_and_work_permission_survive_reload_and_move_rechecks(self):
  with tempfile.TemporaryDirectory(dir=R/'tmp') as path:
   s=LaundryService(storage=Path(path));s.seed_projects();room=s.get_room('local-ugscan').model_dump(mode='json');room['objects']=[];room['openings']=[];s.import_local_room('field-r4',room,'합성 현장 조건 검수','synthetic_fixture');out=s.place_at('field-r4','FX25GAR',[0,0],math.pi/2,False);id=out['placement']['placement_id'];data=s.laundry_data('field-r4',id);sig=data['result']['field_context']['pose_signatures']['FX25GAR'];group_sig=data['result']['field_context']['group_pose_signature']
   site={'products':{'FX25GAR':{'observation_pose_signature':sig,'floor':{'support':obs(sufficient=False,all_feet_supported=False,subfloor_confirmed=True)}}},'work_permissions':{'floor_leveling':True},'work_plans':{'FX25GAR.floor.support':obs(action='floor_leveling',state_of_work='planned',model_scope='FX25GAR',feasible=True)},'space':{'width':obs(value_mm=699.9,pose_signature=group_sig)}}
   r=s.set_laundry('field-r4',id,{'site':site});checks={c['id']:c for c in r['result']['site']['checks']};self.assertEqual(checks['closed_width']['status'],'no_fit');self.assertEqual(checks['FX25GAR.floor.support']['status'],'conditional');self.assertEqual(checks['FX25GAR.floor.support']['current_status'],'no_fit')
   restored=LaundryService(storage=Path(path));r=restored.laundry_data('field-r4',id);self.assertEqual(r['group']['site'],site);self.assertEqual(r['result'],restored.laundry_purchase_context('field-r4',id));self.assertEqual(r['result'],restored.laundry_hownee_context('field-r4',id))
   restored.move_placement('field-r4',id,center_xz=[.1,.2],snap=False);r=restored.laundry_data('field-r4',id);checks={c['id']:c for c in r['result']['site']['checks']};self.assertEqual(checks['closed_width']['status'],'unknown');self.assertEqual(checks['FX25GAR.floor.support']['status'],'unknown');self.assertEqual(r['group']['site']['work_permissions']['floor_leveling'],True);self.assertFalse(r['result']['field_installation_approval'])
if __name__=='__main__':unittest.main()
