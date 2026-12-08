from pathlib import Path
import tempfile,sys,math,unittest
R=Path(__file__).resolve().parents[2];sys.path.insert(0,str(R/'tmp/housetwin-dev/tools'))
from laundry_service import LaundryService
from core.service import Invalid
class StackingServiceTests(unittest.TestCase):
 def setup_scene(self,path,upper='RD20ENER'):
  s=LaundryService(storage=Path(path));s.seed_projects();room=s.get_room('local-ugscan').model_dump(mode='json');room.update(objects=[],openings=[]);s.import_local_room('stack-r5',room,'SYNTHETIC stack chooser','synthetic_fixture');w=s.place_at('stack-r5','FX25GAR',[-.8,0],math.pi/2,False)['placement']['placement_id'];d=s.place_at('stack-r5',upper,[.8,0],math.pi/2,False)['placement']['placement_id'];return s,w,d
 def test_dryer_selection_orders_roles_and_persists_without_changing_skus(self):
  with tempfile.TemporaryDirectory(dir=R/'tmp') as path:
   s,w,d=self.setup_scene(path);preview=s.laundry_data('stack-r5',d);self.assertEqual(preview['stacking']['role'],'upper');self.assertEqual(preview['stacking']['options'][0]['lower_sku'],'FX25GAR');r=s.set_laundry('stack-r5',d,{'mode':'stacked','partner_id':w,'kit':'WMKITG'});self.assertEqual(r['members'][0]['sku'],'FX25GAR');self.assertEqual(r['members'][1]['sku'],'RD20ENER');self.assertGreater(r['members'][1]['elevation_m'],0);self.assertIsNone(r['result']['installed_height_mm']);self.assertNotEqual(r['result']['site']['status'],'fit');s.move_placement('stack-r5',w,sku='FX25EAR');r=s.laundry_data('stack-r5',d);self.assertEqual(r['result']['stacking']['required_kit'],'WMKITE');self.assertEqual(r['result']['stacking']['status'],'confirmed');self.assertEqual(r['result']['stacking']['kit_status'],'needs_confirmation');restored=LaundryService(storage=Path(path));self.assertEqual(restored.laundry_hownee_context('stack-r5',d),restored.laundry_purchase_context('stack-r5',d));restored.set_laundry('stack-r5',w,{'mode':'parallel'});self.assertIsNone(restored.laundry_data('stack-r5',w)['group']['kit'])
 def test_unconfirmed_new_stack_is_blocked_but_parallel_is_available(self):
  with tempfile.TemporaryDirectory(dir=R/'tmp') as path:
   s,w,d=self.setup_scene(path,'RG20GN');r=s.laundry_data('stack-r5',w);self.assertEqual(r['stacking']['options'][0]['status'],'needs_confirmation')
   with self.assertRaisesRegex(Invalid,'호환 확인 필요'):s.set_laundry('stack-r5',w,{'mode':'stacked','partner_id':d,'kit':'WMKITG'})
   self.assertEqual(s.laundry_data('stack-r5',w)['group']['mode'],'standalone');r=s.set_laundry('stack-r5',w,{'mode':'parallel','partner_id':d});self.assertEqual(r['group']['mode'],'parallel');families=s.catalog.families();self.assertFalse(any(v['sku']=='RG20GN' for f in families for v in f['variants']));self.assertTrue(any(v.get('stacking') for f in families for v in f['variants'] if v['sku']=='RD20ENER'))
if __name__=='__main__':unittest.main()
