"""D20 exact plumbing exclusions, independent drains and source-specific boundaries."""
import copy,json,unittest
from expansion_batch10 import MODELS,SKUS,NO_DRYER_WATER,PAGES
from field_installation import evaluate_site,load_rules,pose_signatures
from test_batch08 import observation
from installation import evaluate

class Batch10Tests(unittest.TestCase):
    def setUp(self):self.rules=load_rules();self.cs={s:json.loads((MODELS/s/'metadata/contract.json').read_text(encoding='utf-8')) for s in SKUS}
    def rows(self,sku,p=None,g=None,site=None):
        site=copy.deepcopy(site or {});site.setdefault('products',{})[sku]=p or {};return {x['id']:x for x in evaluate_site([self.cs[sku]],g or {'mode':'one_body'},site,self.rules)['checks']}
    def test_model_specific_external_water_is_never_inferred_from_same_shell(self):
        for s in SKUS:
            p=self.rules['models'][s];r=self.rows(s);old=s in NO_DRYER_WATER
            self.assertEqual(s+'.dryer_water.route' in r,not old);self.assertEqual(s+'.water.branch_assembly' in r,not old);self.assertEqual(s+'.water.connection_assembly' in r,old);self.assertIn(s+'.drain.bundle',r);self.assertEqual(p['cold_branch_assembly_required'],not old);self.assertEqual(p['water_connection_assembly_required'],old)
            if old:self.assertNotIn('dryer_water',p['inlet']['nominal_replacement_parts_mm'])
            self.assertIsNone(p['inlet']['manufacturer_total_hose_limit_mm']);self.assertIsNone(p['drain']['manufacturer_total_hose_limit_mm'])
    def test_washer_connections_and_bundled_drains_are_independent(self):
        for s in NO_DRYER_WATER:
            for value,status in [(None,'unknown'),(False,'no_fit'),(True,'pass')]:
                r=self.rows(s,{'water_connection_assembly':observation(verified_connection=value)});self.assertEqual(r[s+'.water.connection_assembly']['status'],status);self.assertEqual(r[s+'.drain.bundle']['status'],'unknown')
            r=self.rows(s,{'drain_bundle':observation(secured=True)});self.assertEqual(r[s+'.drain.bundle']['status'],'pass');self.assertEqual(r[s+'.water.connection_assembly']['status'],'unknown')
    def test_connection_and_bundle_observations_expire_after_move_and_raise(self):
        for s in NO_DRYER_WATER:
            g={'mode':'one_body','poses':[{'origin_mm':[0,0,0],'yaw_rad':0}]};sig=pose_signatures([self.cs[s]],g,{})[s];p={'observation_pose_signature':sig,'water_connection_assembly':observation(verified_connection=True),'drain_bundle':observation(secured=True)}
            for suffix in ['.water.connection_assembly','.drain.bundle']:self.assertEqual(self.rows(s,p,g)[s+suffix]['status'],'pass')
            moved=copy.deepcopy(g);moved['poses'][0]['origin_mm'][0]=50
            raised=copy.deepcopy(p);raised['floor']={'base_raise':observation(value_mm=10)}
            for suffix in ['.water.connection_assembly','.drain.bundle']:
                self.assertEqual(self.rows(s,p,moved)[s+suffix]['status'],'unknown');self.assertEqual(self.rows(s,raised,g)[s+suffix]['status'],'unknown')
    def test_exact_source_pages_and_tap_hprime_pressure_boundaries(self):
        for s in SKUS:
            for value,status in [(199.9,'no_fit'),(200,'pass')]:
                r=self.rows(s,{'tap_layout':observation(case='rear'),'wall_clearance':{'rear':observation(value_mm=value)}})[s+'.wall.rear'];self.assertEqual(r['status'],status);self.assertEqual(r['source']['pdf_page'],PAGES[s]['location']);self.assertEqual(r['source']['model'],s)
            for value,status in [(1999.9,'no_fit'),(2000,'pass')]:self.assertEqual(self.rows(s,{'tap_layout':observation(case='rear')},site={'space':{'height':observation(value_mm=value)}})[s+'.space.minimum_height']['status'],status)
            for value,status in [(49.9,'no_fit'),(50,'pass'),(1000,'pass'),(1000.1,'no_fit')]:self.assertEqual(self.rows(s,{'water_pressure':observation(value_kpa=value)})[s+'.water_pressure']['status'],status)
    def test_exact_pdp_open_depth_discrepancy_does_not_define_physical_motion(self):
        table=json.loads((MODELS/'shared/compatibility.json').read_text(encoding='utf-8'))
        for s,c in self.cs.items():
            expected=1406 if s in ['W2320WANR','W2420EGZR'] else 1410;self.assertEqual(c['motion']['official_open_depth']['value'],expected);self.assertIsNone(c['motion']['official_max_angle_deg']);r=evaluate([c],{'mode':'one_body'},{},table);self.assertEqual(len(r['motion']['official_open_depths']),1);self.assertEqual(r['motion']['official_open_depths'][0]['value'],expected);self.assertNotEqual(r['site']['status'],'fit');self.assertEqual(r['motion']['status'],'unknown')
    def test_dual_manual_power_variation_and_missing_electrical_cannot_pass(self):
        c=self.cs['W2520WZNM'];self.assertIn('68-page',c['installation']['manual_document_variation_note'])
        for s in SKUS:
            self.assertIsNone(self.rules['models'][s]['electrical']['required_connection_count']);r=self.rows(s,{'power':observation(voltage_v=220,grounded=True),'power_dryer':observation(voltage_v=220,grounded=True)});self.assertEqual(r[s+'.power.model_configuration']['status'],'unknown')
    def test_fresh_one_body_offer_is_one_product_and_never_component_prices(self):
        from commerce import commerce_context
        s=SKUS[0];c=self.cs[s];day='2026-12-08';record={'sku':s,'full_sales_code':c['full_sales_code'],'state':'orderable','orderable':True,'official_url':c['sources']['product']['url'],'checked_at':day,'source':{'fixture':'SYNTHETIC commerce boundary only'},'price_krw':1234567};catalog={'records':{s:record},'offers':{}};result={'site':{'status':'unknown'}}
        r=commerce_context([s],{'mode':'one_body'},catalog,result,day);self.assertEqual(r['purchase_summary']['purchase_item_count'],1);self.assertEqual(r['purchase_summary']['total_krw'],1234567);self.assertFalse(r['purchase_summary']['component_prices_added']);self.assertEqual(len(r['unit_sales']),1);self.assertEqual(r['installation_status'],'unknown');self.assertIsNone(r['set_purchase_link']);self.assertEqual(commerce_context([s],{'mode':'one_body'},catalog,result,'2026-12-09')['purchase_summary']['purchase_item_count'],0)
if __name__=='__main__':unittest.main()
