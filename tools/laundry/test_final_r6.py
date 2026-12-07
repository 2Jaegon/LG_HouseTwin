"""Fresh commerce and all-model release gates, independent of historical fixtures."""
import json,copy,unittest
from datetime import date,timedelta
from pathlib import Path
from commerce import commerce_context,korea_date,current_record
from installation import evaluate,hownee_context,purchase_context
ROOT=Path(__file__).resolve().parents[2];M=ROOT/'models/lg/laundry'
class FinalReleaseTests(unittest.TestCase):
 def setUp(self):self.catalog=json.loads((M/'shared/commerce.json').read_text(encoding='utf-8'));self.asof=self.catalog['checked_at'];self.install={'compatibility':{'status':'confirmed'},'site':{'status':'unknown','label':'확인 필요'}}
 def ctx(self,skus,kit,mode='stacked',catalog=None,asof=None):return commerce_context(skus,{'mode':mode,'kit':kit},catalog or self.catalog,self.install,as_of=asof or self.asof)
 def test_all56_ready_without_rg_standalone_sale(self):
  reg=json.loads((M/'shared/asset-registry-r6.json').read_text(encoding='utf-8'));ss=reg['legacy_skus']+reg['release_approved'];self.assertEqual(len(set(ss)),56);self.assertEqual(len(reg['release_approved']),51);counts={}
  for s in ss:
   c=json.loads((M/s/'metadata/contract.json').read_text(encoding='utf-8'));counts[c['category']]=counts.get(c['category'],0)+1;self.assertGreaterEqual(c['qa']['appearance_closed_score'],90);self.assertGreaterEqual(c['qa']['appearance_open_score'],90);self.assertEqual(c['commerce']['purchase_catalog_visible'],s!='RG20GN');self.assertEqual(self.catalog['records'][s]['full_sales_code'],c['full_sales_code']);self.assertIsNone(c['motion']['official_max_angle_deg']);self.assertFalse(c['motion']['preview']['physical_collision_eligible'])
  self.assertEqual(counts,{'washer':16,'dryer':20,'wash_tower':20})
 def test_current_exact_pdp_identity_and_sources(self):
  for s,r in self.catalog['records'].items():
   raw=json.loads((ROOT/Path(r['source']['file']).with_suffix('.json')).read_text(encoding='utf-8'));self.assertTrue(raw['identity_verified']);self.assertEqual(raw['model_info']['salesModelCode'],s);self.assertEqual(s+'.'+raw['model_info']['salesSuffixCode'],r['full_sales_code']);self.assertEqual(r['checked_at'],self.asof)
   if r['orderable']:self.assertEqual(raw['model_info']['pageType'],'PURCHASE');self.assertIn('B2C',raw['model_info']['partnerGrps']);self.assertEqual(raw['buttonStatus']['directPurchaseYn'],'Y')
 def test_validation_pair_fit_does_not_require_kit_stock(self):
  c=self.ctx(['FX25GAR','RD20ENER'],'WMKITG');self.assertEqual(c['physical_compatibility'],'confirmed');self.assertIsNone(c['set_purchase_link']);self.assertFalse(c['kit_procurement']['standalone_sale']['purchase_allowed']);self.assertEqual(c['installation_status'],'unknown');self.assertIn(c['set_sale']['state'],['ready_for_sale','sale_alert','needs_confirmation','orderable'])
 def test_exact_set_one_item_price_and_no_component_ctas(self):
  c=self.ctx(['FG24EN','RG20GN'],'WMKITE1');sale=self.catalog['offers']['KG24E-20G']['set_sale'];self.assertEqual(len(c['purchase_summary']['items']),1 if sale['orderable'] else 0);self.assertEqual(c['unit_purchase_links'],[]);self.assertFalse(c['purchase_summary']['component_prices_added']);self.assertFalse(c['unit_sales'][1]['purchase_allowed']);self.assertEqual(c['installation_label'],'설치 확인 필요')
  if sale['orderable']:self.assertEqual(c['purchase_summary']['total_krw'],sale['price_krw']);self.assertTrue(c['delivery_snapshot']['not_guaranteed']);self.assertFalse(c['kit_procurement']['standalone_sale']['purchase_allowed'])
 def test_future_day_hides_price_cta_and_delivery(self):
  tomorrow=(date.fromisoformat(self.asof)+timedelta(days=1)).isoformat();c=self.ctx(['FG24EN','RG20GN'],'WMKITE1',asof=tomorrow);self.assertIsNone(c['set_purchase_link']);self.assertIsNone(c['delivery_snapshot']);self.assertEqual(c['purchase_summary']['items'],[])
 def test_official_delivery_survives_pretty_printed_snapshot_json(self):
  import lg_parser as parser
  offer=self.catalog['offers']['KG24E-20G'];source=ROOT/Path(offer['set_sale']['source']['file']).with_suffix('.json');raw=json.loads(source.read_text(encoding='utf-8'));schedule=parser.first(json.dumps(raw['deliverySlot'],ensure_ascii=False,indent=2),'schedule',dict);self.assertIsNotNone(schedule);self.assertEqual(schedule,offer['delivery_snapshot']['schedule'])
 def test_ready_for_sale_never_orderable_and_single_body_is_one_item(self):
  row=copy.deepcopy(self.catalog['records']['W2421EEAMR']);row.update(state='ready_for_sale',orderable=True);self.assertFalse(current_record(row,self.asof)['purchase_allowed']);c=self.ctx(['W2421EEAMR'],None,'one_body');self.assertEqual(c['purchase_summary']['purchase_item_count'],1);self.assertEqual(c['purchase_summary']['items'][0]['component_prices_added'] if 'component_prices_added' in c['purchase_summary']['items'][0] else False,False)
 def test_canonical_adapters_preserve_unknowns_and_all_four_groups(self):
  c=json.loads((M/'FX25GAR/metadata/contract.json').read_text(encoding='utf-8'));table=json.loads((M/'shared/compatibility.json').read_text(encoding='utf-8'));r=evaluate([c],{'mode':'standalone'},{'space':{'width':{'value_mm':650,'source':'estimated'}},'connections':{'power':{'position':[0,0,0]}}},table);self.assertEqual(hownee_context(r),r);self.assertEqual(purchase_context(r),r);self.assertNotEqual(r['site']['status'],'fit');self.assertEqual(set(r['site']['groups']),{'공간 충족','추가 작업 필요','현재 조건 불가','확인 필요'});self.assertTrue(all(all(k in x for k in ['comparison','measurement','prerequisites','input_evidence','work']) for x in r['site']['checks']))
if __name__=='__main__':unittest.main()
