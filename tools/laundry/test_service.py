"""Round-trip Service persistence and shared result adapter regressions."""
from pathlib import Path
import sys,tempfile,math,json,unittest,copy
R=Path(__file__).resolve().parents[2];sys.path.insert(0,str(R/'tmp/housetwin-dev/tools'))
from laundry_service import LaundryService
from core.service import Invalid
class ServiceTests(unittest.TestCase):
 def test_group_roundtrip_and_sku_kit(self):
    with tempfile.TemporaryDirectory(dir=R/'tmp') as folder:
        s=LaundryService(storage=Path(folder));s.seed_projects();room=s.get_room('local-ugscan').model_dump(mode='json');room['objects']=[];room['openings']=[]
        s.import_local_room('qa',room,'합성 검수','synthetic_fixture');s.place_at('qa','FX25GAR',[-.8,0],math.pi/2,False);s.place_at('qa','RD20ENER',[.8,0],math.pi/2,False);p=s.get_project('qa');w,d=[x['placement_id'] for x in p['scene_state']['placements']]
        result=s.set_laundry('qa',w,{'mode':'stacked','partner_id':d,'kit':'WMKITG'});self.assertEqual(result['result']['compatibility']['recommended_kit'],'WMKITG')
        s.move_placement('qa',w,sku='FX25EAR');result=s.laundry_data('qa',w);self.assertEqual(result['result']['compatibility']['recommended_kit'],'WMKITE');self.assertEqual(result['result']['compatibility']['kit_status'],'needs_confirmation')
        s.set_laundry('qa',w,{'kit':'WMKITE','state':{'door_deg':45},'site':{'space':{'height':{'value_mm':1950,'source':'measured'}}}});s.set_laundry('qa',d,{'state':{'door_deg':120}});s.move_placement('qa',d,center_xz=[.1,.1],yaw_rad=.8,snap=False)
        restored=LaundryService(storage=Path(folder));r=restored.laundry_data('qa',w);self.assertEqual(r['state']['door_deg'],45);self.assertEqual(r['group']['kit'],'WMKITE');self.assertEqual(r['result']['site']['status'],'no_fit');self.assertEqual(r['result'],restored.laundry_hownee_context('qa',w));self.assertEqual(r['result'],restored.laundry_purchase_context('qa',w));self.assertEqual(r['result'],restored.results('qa')['laundry_results'][r['group']['id']])
        self.assertEqual(r['members'][0]['center_xz'],r['members'][1]['center_xz']);self.assertEqual(r['members'][1]['elevation_m'],1.005)
        restored.set_laundry('qa',w,{'mode':'parallel'});r=restored.laundry_data('qa',w);self.assertIsNone(r['group']['kit']);self.assertTrue(all(x['elevation_m']==0 for x in r['members']))
        restored.set_laundry('qa',w,{'mode':'standalone'});self.assertEqual(restored.laundry_data('qa',d)['group']['mode'],'standalone')
        with self.assertRaises(Invalid):restored.set_laundry('qa',w,{'state':None})
        with self.assertRaises(Invalid):restored.set_laundry('qa',w,{'site':{'space':{'width':{'value_mm':-1}}}})
        before=copy.deepcopy(restored.get_project('local-ugscan'));restored.place_at('local-kitchen-check','DUE4BGL1E',[0,0],math.pi/2,False);self.assertTrue(restored.dishwasher_data('local-kitchen-check',restored.get_project('local-kitchen-check')['scene_state']['placements'][0]['placement_id']));self.assertEqual(restored.get_project('local-ugscan'),before)
if __name__=='__main__':unittest.main()
