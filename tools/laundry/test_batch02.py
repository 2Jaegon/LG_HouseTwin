"""Model-specific source and uncertainty regressions for the next eleven dryers."""
import json,unittest
from expansion_batch02 import MODELS,SKUS
from test_expansion_r6 import ExpansionR6Tests
from field_installation import evaluate_site,load_rules

class Batch02Tests(ExpansionR6Tests):
    def setUp(self):
        self.rules=load_rules()
        self.contracts={s:json.loads((MODELS/s/'metadata/contract.json').read_text(encoding='utf-8')) for s in SKUS}
    # These three inherited checks explicitly name batch01; the remaining inherited checks are generic.
    def test_nonsteam_does_not_require_water_connection(self):
        for s in ['RD20WNR','RD20GNGR','RD20KNR']:
            c=self.checks(s);self.assertNotIn(s+'.water.route',c);self.assertNotIn(s+'.steam_water_mode',c)
    def test_steam_selection_does_not_certify_connection(self):
        for s in SKUS:
            steam=self.rules['models'][s].get('steam_supply')
            if not steam:continue
            c=self.checks(s,{'steam_water_mode':{'mode':'external_hose'}})
            self.assertEqual(c[s+'.water.route']['status'],'unknown');self.assertEqual(c[s+'.drain.route']['status'],'unknown')
            for suffix in ['route','reach','height','condition','hose_spec']:
                self.assertEqual(c[s+'.water.'+suffix]['source']['pdf_page'],self.rules['models'][s]['sources']['water']['pdf_page'])
                self.assertEqual(c[s+'.drain.'+suffix]['source']['pdf_page'],self.rules['models'][s]['sources']['hose']['pdf_page'])
    def test_steam_tank_conversion_is_never_assumed(self):
        for s in SKUS:
            if not self.rules['models'][s].get('steam_supply'):continue
            c=self.checks(s,{'steam_water_mode':{'mode':'tank','source':'scan','verified':True}})
            self.assertEqual(c[s+'.steam_tank_conversion']['status'],'unknown');self.assertEqual(c[s+'.access.steam_fill_tank']['status'],'unknown')
    def test_all_model_files_have_embedded_textures_and_separate_door(self):
        import struct
        for s in SKUS:
            for kind in ['closed','interactive','open']:
                data=(MODELS/s/'web'/(s+'-'+kind+'.glb')).read_bytes();self.assertEqual(data[:4],b'glTF');n=struct.unpack_from('<I',data,12)[0];g=json.loads(data[20:20+n]);names={x.get('name') for x in g['nodes']}
                self.assertIn('DoorHinge',names);self.assertTrue(g['images']);self.assertTrue(all('bufferView' in i for i in g['images']));self.assertEqual(bool(g.get('animations')),kind=='interactive')
                self.assertEqual('R6Steam_TopFillCover' in names,bool(self.rules['models'][s].get('steam_supply')))
                self.assertEqual('R6RD25_HatchPanel' in names,s.startswith('RD25'))
    def test_service_cover_is_separate_and_unknown(self):
        for s in SKUS:
            c=self.checks(s)
            self.assertEqual(s+'.access.service_cover' in c,s.startswith('RD25'))
            if s.startswith('RD25'):self.assertEqual(c[s+'.access.service_cover']['status'],'unknown')
    def test_leveling_boundary_requires_correction_and_remeasurement(self):
        for s in SKUS:
            for value,expected in [(9.9,'pass'),(10,'no_fit'),(10.1,'no_fit')]:
                row={'source':'measured','verified':True,'evidence_ref':'synthetic boundary','datum':'actual leg extension','point_ids':['leg1'],'value_mm':value}
                c=self.checks(s,{'floor':{'leveling_leg':row}});self.assertEqual(c[s+'.floor.leveling_leg']['status'],expected)

if __name__=='__main__':unittest.main()
