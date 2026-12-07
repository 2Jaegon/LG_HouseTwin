from pathlib import Path
import tempfile,sys,math,unittest
R=Path(__file__).resolve().parents[2];sys.path.insert(0,str(R/'tmp/housetwin-dev/tools'))
from laundry_service import LaundryService,COMMERCE
from laundry_commerce import korea_date
class CommerceServiceTests(unittest.TestCase):
 def test_offer_swap_persistence_and_component_catalog_scope(self):
  with tempfile.TemporaryDirectory(dir=R/'tmp') as folder:
   s=LaundryService(storage=Path(folder));s.seed_projects();room=s.get_room('local-ugscan').model_dump(mode='json');room['objects']=[];room['openings']=[];s.import_local_room('commerce',room,'합성 구매 검수','synthetic_fixture')
   s.place_at('commerce','FX25GAR',[-.8,0],math.pi/2,False);s.place_at('commerce','RD20ENER',[.8,0],math.pi/2,False);w,d=[x['placement_id'] for x in s.get_project('commerce')['scene_state']['placements']]
   a=s.set_laundry('commerce',w,{'offer_sku':'KX25GA20ENR','partner_id':d});self.assertEqual(a['result']['compatibility']['status'],'confirmed');self.assertIsNone(a['result']['commerce']['set_purchase_link']);self.assertEqual(a['group']['kit'],'WMKITG')
   fresh=COMMERCE['offers']['KG24E-20G']['set_sale']['checked_at']==korea_date()
   b=s.set_laundry('commerce',w,{'offer_sku':'KG24E-20G','partner_id':d});self.assertEqual([x['sku'] for x in b['members']],['FG24EN','RG20GN']);self.assertEqual(b['group']['purchase_offer_sku'],'KG24E-20G');self.assertEqual(b['group']['kit'],'WMKITE1');self.assertEqual(b['group']['site'],{});self.assertEqual(b['result']['compatibility']['status'],'confirmed');self.assertNotEqual(b['result']['site']['status'],'fit');self.assertEqual(b['result']['commerce']['purchase_summary']['purchase_item_count'],1 if fresh else 0)
   family_skus={v['sku'] for f in s.catalog.families() for v in f['variants']};self.assertNotIn('RG20GN',family_skus);self.assertIn('FG24EN',family_skus)
   s.set_laundry('commerce',d,{'state':{'door_deg':145}});restored=LaundryService(storage=Path(folder));r=restored.laundry_data('commerce',d);self.assertEqual(r['state']['door_deg'],145);self.assertEqual(r['group']['purchase_offer_sku'],'KG24E-20G');self.assertEqual(r['result']['commerce']['purchase_summary']['total_krw'],3640000 if fresh else None);self.assertEqual(r['result'],restored.laundry_purchase_context('commerce',d));self.assertEqual(r['result'],restored.laundry_hownee_context('commerce',d))
   if not fresh:self.assertIsNone(r['result']['commerce']['set_purchase_link']);self.assertEqual(r['result']['commerce']['set_sale']['effective_state'],'needs_confirmation')
   r=restored.set_laundry('commerce',w,{'mode':'parallel'});self.assertIsNone(r['group']['kit']);self.assertIsNone(r['group']['purchase_offer_sku']);self.assertIsNone(r['result']['commerce']['set_purchase_link']);self.assertEqual(r['result']['commerce']['purchase_summary']['items'],[])
if __name__=='__main__':unittest.main()
