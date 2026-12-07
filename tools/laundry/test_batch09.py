"""Exact evidence scopes and cautious independent site results for the five variants."""
import copy,json,unittest
from expansion_batch09 import MODELS,ROOT,SKUS,GROUP,digest
from field_installation import evaluate_site,load_rules
from test_batch08 import observation

class Batch09Tests(unittest.TestCase):
    def setUp(self):self.rules=load_rules();self.cs={s:json.loads((MODELS/s/'metadata/contract.json').read_text(encoding='utf-8')) for s in SKUS}
    def rows(self,sku,product):return {r['id']:r for r in evaluate_site([self.cs[sku]],{'mode':'one_body','kit':None},{'products':{sku:product}},self.rules)['checks']}
    def test_exact_main_sku_manual_mapping_and_photo_provenance(self):
        for sku,c in self.cs.items():
            with self.subTest(sku=sku):
                p=self.rules['models'][sku];src=p['sources']['location'];self.assertEqual(src['model'],sku);self.assertEqual(src['component_mapping'],c['components']['declared']);self.assertEqual(src['mapping_source'],c['sources']['product']);self.assertEqual(src['sha256'],'19a904c5699a8fb1d5987c1a1cf3f693276201814adee5b910768fe791a1caee');self.assertTrue(src['url'].startswith('https://gscs-b2c.lge.com/'));self.assertEqual(c['installation']['manual']['sha256'],src['sha256']);self.assertEqual(c['geometry_group'],GROUP);self.assertIsNone(c['motion']['official_max_angle_deg']);self.assertIsNone(c['installation']['electrical']['required_connection_count'])
    def test_boundary_conditions_use_the_current_exact_model(self):
        for sku in SKUS:
            for gap,status in [(199.9,'no_fit'),(200,'pass')]:
                r=self.rows(sku,{'tap_layout':observation(case='rear'),'wall_clearance':{'rear':observation(value_mm=gap)}})[sku+'.wall.rear'];self.assertEqual(r['status'],status);self.assertEqual(r['source']['model'],sku);self.assertEqual(r['source']['pdf_page'],50)
            r=self.rows(sku,{'tap_layout':observation(case='right_side_unverified'),'wall_clearance':{'rear':observation(value_mm=200)}});self.assertEqual(r[sku+'.wall.rear']['status'],'unknown');self.assertEqual(r[sku+'.space.minimum_height']['status'],'unknown')
    def test_unknown_drain_is_not_an_excluded_tank_and_no_hose_total_is_invented(self):
        for sku in SKUS:
            for mode,status in [('unknown','unknown'),('tank','no_fit'),('external_hose','pass')]:self.assertEqual(self.rows(sku,{'dryer_drain_mode':observation(mode=mode)})[sku+'.dryer_drain_mode']['status'],status)
            p=self.rules['models'][sku];self.assertIsNone(p['inlet']['manufacturer_total_hose_limit_mm']);self.assertIsNone(p['drain']['manufacturer_total_hose_limit_mm']);self.assertEqual(p['connection_channels'],['water','dryer_water','drain','dryer_drain'])
if __name__=='__main__':unittest.main()
