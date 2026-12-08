from pathlib import Path
import copy,json,unittest
from commerce import commerce_context
R=Path(__file__).resolve().parents[2]
class CommerceTests(unittest.TestCase):
 def setUp(self):
  # These historical date/price cases use the immutable original evidence.
  # Current refreshed records have their own freshness and exact-SKU tests.
  fixture=R/'docs/laundry/history/r6/commerce-before-current.json'
  self.catalog=json.loads((fixture if fixture.exists() else R/'models/lg/laundry/shared/commerce.json').read_text('utf8'))
 def context(self,skus,kit,mode='stacked',catalog=None,date='2026-12-03'):
  return commerce_context(skus,{'mode':mode,'kit':kit},self.catalog if catalog is None else catalog,{'compatibility':{'status':'confirmed'},'site':{'status':'unknown','label':'확인 필요'}},as_of=date)
 def test_validation_combo_compatibility_survives_alert_and_discontinued_kit(self):
  c=self.context(['FX25GAR','RD20ENER'],'WMKITG');self.assertEqual(c['set_sale']['state'],'sale_alert');self.assertIsNone(c['set_purchase_link']);self.assertEqual(c['kit_procurement']['standalone_sale']['state'],'discontinued');self.assertEqual(c['guidance'],'직렬 호환 확인 · 키트 조달 확인 필요');self.assertEqual(c['physical_compatibility'],'confirmed')
 def test_set_one_item_without_component_price_double_count(self):
  c=self.context(['FG24EN','RG20GN'],'WMKITE1');self.assertEqual(c['set_purchase_link'],'https://www.lge.co.kr/product/all-in-one-laundry/kg24e-20g');self.assertEqual(len(c['purchase_summary']['items']),1);self.assertEqual(c['purchase_summary']['total_krw'],3640000);self.assertEqual(c['unit_purchase_links'],[]);self.assertFalse(c['unit_sales'][1]['orderable']);self.assertEqual(c['kit_procurement']['supply_context'],'included_in_set');self.assertEqual(c['kit_procurement']['standalone_sale']['state'],'discontinued');self.assertEqual(c['installation_status'],'unknown')
 def test_info_only_sku_not_in_solo_purchase(self):
  c=self.context(['RG20GN'],None,'standalone');self.assertEqual(c['unit_purchase_links'],[]);self.assertEqual(c['purchase_summary']['items'],[])
 def test_wrong_kit_and_unstack_clear_set_purchase_without_physical_rejection(self):
  for mode,kit in [('stacked','WMKITG'),('parallel',None),('standalone',None)]:
   c=self.context(['FG24EN','RG20GN'],kit,mode);self.assertIsNone(c['set_purchase_link']);self.assertEqual(c['physical_compatibility'],'confirmed')
 def test_stale_evidence_hides_buy_links(self):
  c=self.context(['FG24EN','RG20GN'],'WMKITE1',date='2026-12-04');self.assertIsNone(c['set_purchase_link']);self.assertEqual(c['set_sale']['effective_state'],'needs_confirmation');self.assertEqual(c['unit_purchase_links'],[])
 def test_every_non_order_state_blocks_cta(self):
  for state in ['sale_alert','ready_for_sale','information_only','discontinued','sold_out','needs_confirmation']:
   t=copy.deepcopy(self.catalog);t['offers']['KG24E-20G']['set_sale'].update(state=state,orderable=False);self.assertIsNone(self.context(['FG24EN','RG20GN'],'WMKITE1',catalog=t)['set_purchase_link'])
 def test_no_external_or_unproven_buy_link(self):
  for field,value in [('official_url','https://example.com/kg24e-20g'),('checked_at',None),('source',None)]:
   t=copy.deepcopy(self.catalog);t['offers']['KG24E-20G']['set_sale'][field]=value;self.assertIsNone(self.context(['FG24EN','RG20GN'],'WMKITE1',catalog=t)['set_purchase_link'])
 def test_component_prices_never_add_to_set(self):
  t=copy.deepcopy(self.catalog);t['records']['FG24EN']['price_krw']=9999999;t['records']['RG20GN']['price_krw']=8888888;self.assertEqual(self.context(['FG24EN','RG20GN'],'WMKITE1',catalog=t)['purchase_summary']['total_krw'],3640000)
 def test_prepare_does_not_relabel_old_evidence_as_fresh(self):
  import prepare_commerce
  old=prepare_commerce.DATE
  try:
   prepare_commerce.DATE='2099-01-01';self.assertEqual(prepare_commerce.source_record('KG24E-20G')['checked_at'],self.catalog['records']['KG24E-20G']['source']['checked_at'])
  finally:prepare_commerce.DATE=old
if __name__=='__main__':unittest.main()
