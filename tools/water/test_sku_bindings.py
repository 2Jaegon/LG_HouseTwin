import unittest,copy
import serve
from water_service import CONTRACTS,purchase_eligible,catalog_dimensions,turn_limit,wash_turn_limit
class BindingTests(unittest.TestCase):
 def test_unavailable_excluded(self):
  m=copy.deepcopy(CONTRACTS['WU923ACB'])
  for channel,status in [('subscription','purchase_ui_and_delivery_dates_observed'),('consumer_purchase','sold_out'),('B2B','purchase_ui_and_delivery_dates_observed'),('consumer_purchase','notification_only')]:
   m['sales'].update(channel=channel,status=status);self.assertFalse(purchase_eligible(m))
 def test_independent_head_ranges(self):
  for sku in ['WU523AWB','WU823AS','WU923ABB','WU923ANB','WU923AS','WU923AWB']:
   self.assertEqual(turn_limit(sku),180);self.assertEqual(wash_turn_limit(sku),0)
 def test_sku_specific_catalog_datum(self):
  m=copy.deepcopy(CONTRACTS['WU923ACB']);m['faucet']['value']=[49,265,189]
  self.assertEqual(catalog_dimensions(m),[49,265,189])
 def test_six_preview_ranges_remain_noncertifying(self):
  for sku in ['WU523AWB','WU823AS','WU923ABB','WU923ANB','WU923AS','WU923AWB']:
   self.assertTrue(CONTRACTS[sku]['motion']['preview_only']);self.assertIsNone(CONTRACTS[sku]['motion']['official_pivot_mm'])
