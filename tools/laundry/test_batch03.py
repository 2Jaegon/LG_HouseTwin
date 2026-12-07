"""Exact new tuple, retained uncertainty, and already-present hidden-pipe coverage."""
import copy,json,unittest
from expansion_batch03 import MODELS,SKUS
from field_installation import evaluate_site,load_rules
from installation import compatibility,evaluate

class Batch03Tests(unittest.TestCase):
    def setUp(self):
        self.rules=load_rules();self.table=json.loads((MODELS/'shared/compatibility.json').read_text(encoding='utf-8'));self.contracts={s:json.loads((MODELS/s/'metadata/contract.json').read_text(encoding='utf-8')) for s in SKUS}
    def checks(self,sku,product):
        c=self.contracts.get(sku) or json.loads((MODELS/sku/'metadata/contract.json').read_text(encoding='utf-8'))
        return {x['id']:x for x in evaluate_site([c],{'mode':'standalone'},{'products':{sku:product}},self.rules)['checks']}
    def test_exact_green_pair_uses_documented_e_kit(self):
        c=compatibility('FX23GNGR','RD20ENER','WMKITE',self.table);self.assertEqual(c['status'],'confirmed');self.assertEqual(c['recommended_kit'],'WMKITE');self.assertIsNone(c['mounting']['installed_height_mm']);self.assertEqual(c['bluetooth'],'unverified')
        wrong=compatibility('FX23GNGR','RD20ENER','WMKITG',self.table);self.assertEqual(wrong['status'],'confirmed');self.assertEqual(wrong['kit_status'],'needs_confirmation')
    def test_white_and_other_dryer_pairs_are_not_inferred(self):
        for w,d in [('FX23WNAR','RD20ENER'),('FX23GNGR','RD25VSR')]:self.assertEqual(compatibility(w,d,'WMKITE',self.table)['status'],'needs_confirmation')
    def test_new_pressure_boundaries_and_scan(self):
        for s in SKUS:
            for value,expected in [(49.9,'no_fit'),(50,'pass'),(1000,'pass'),(1000.1,'no_fit')]:
                row={'source':'measured','verified':True,'evidence_ref':'synthetic meter','datum':'cold supply pressure gauge','point_ids':['cold1'],'value_kpa':value};c=self.checks(s,{'water_pressure':row});self.assertEqual(c[s+'.water_pressure']['status'],expected)
                row['source']='scan';self.assertEqual(self.checks(s,{'water_pressure':row})[s+'.water_pressure']['status'],'unknown')
    def test_hose_parts_and_mechanics_remain_unverified(self):
        for s,c in self.contracts.items():
            profile=self.rules['models'][s];self.assertIsNone(profile['inlet']['manufacturer_total_hose_limit_mm']);self.assertIsNone(profile['inlet']['replacement_hose_lengths_mm']);self.assertIsNone(c['motion']['official_pivot_mm']);self.assertFalse(c['motion']['preview']['physical_collision_eligible'])
            result=evaluate([c],{'mode':'standalone'},{},self.table);self.assertNotEqual(result['site']['status'],'fit')
    def test_dryer_external_routes_already_check_hidden_pipes(self):
        for s in ['RD20KNTR','RD25VSR']:
            row={'source':'scan','verified':True,'evidence_ref':'synthetic scan','datum':'hidden pipe guess','point_ids':['wall1'],'clear':True}
            c=self.checks(s,{'dryer_drain_mode':{'mode':'external_hose'},'hidden_pipes':row});self.assertEqual(c[s+'.hidden_pipes']['status'],'unknown')
            c=self.checks(s,{'dryer_drain_mode':{'mode':'tank'}});self.assertNotIn(s+'.hidden_pipes',c)
        c=self.checks('RD25VSR',{'dryer_drain_mode':{'mode':'tank'},'steam_water_mode':{'mode':'external_hose'}});self.assertIn('RD25VSR.hidden_pipes',c)
    def test_access_output_keeps_component_and_installation_pages(self):
        for s in SKUS:
            c=self.checks(s,{})[s+'.access.drawer'];pages={r['pdf_page'] for r in c['official_sources']};self.assertEqual(pages,{13,46});self.assertEqual(c['status'],'unknown')
    def test_unknown_stacked_clearance_is_reported_without_exception(self):
        dryer=json.loads((MODELS/'RD20ENER/metadata/contract.json').read_text(encoding='utf-8'))
        result=evaluate([self.contracts['FX23GNGR'],dryer],{'mode':'stacked','kit':'WMKITE'},{},self.table)
        self.assertEqual(result['compatibility']['status'],'confirmed');self.assertEqual(result['site']['status'],'unknown')
        check=next(x for x in result['site']['checks'] if x['id']=='FX23GNGR.wall_clearance_requirements');self.assertEqual(check['status'],'unknown')

if __name__=='__main__':unittest.main()
