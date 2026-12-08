"""New exact-SKU installation and binary model invariants; synthetic evidence only."""
import copy,json,struct,unittest
from pathlib import Path
from expansion_r6 import ROOT,MODELS,SKUS
from field_installation import evaluate_site,load_rules
from installation import compatibility

class ExpansionR6Tests(unittest.TestCase):
    def setUp(self):
        self.rules=load_rules()
        self.contracts={s:json.loads((MODELS/s/'metadata/contract.json').read_text(encoding='utf-8')) for s in SKUS}
    def checks(self,sku,product=None):
        c=self.contracts[sku];site={'products':{sku:product or {}}}
        return {r['id']:r for r in evaluate_site([c],{'mode':'standalone'},site,self.rules)['checks']}
    def test_nonsteam_does_not_require_water_connection(self):
        for sku in ['RD20KNTR','RD20VNR']:
            checks=self.checks(sku)
            self.assertNotIn(sku+'.water.route',checks)
            self.assertNotIn(sku+'.steam_water_mode',checks)
            self.assertEqual(checks[sku+'.power.connection']['status'],'unknown')
    def test_steam_selection_does_not_certify_connection(self):
        for sku in ['RD21ESER','RD20WSQR']:
            self.assertEqual(self.checks(sku)[sku+'.steam_water_mode']['status'],'unknown')
            c=self.checks(sku,{'steam_water_mode':{'mode':'external_hose'}})
            self.assertEqual(c[sku+'.steam_water_mode']['status'],'pass')
            for channel in ['water','drain']:
                self.assertEqual(c[sku+'.'+channel+'.route']['status'],'unknown')
    def test_steam_tank_conversion_is_never_assumed(self):
        for sku in ['RD21ESER','RD20WSQR']:
            c=self.checks(sku,{'steam_water_mode':{'mode':'tank','source':'scan','verified':True}})
            self.assertEqual(c[sku+'.steam_tank_conversion']['status'],'unknown')
            self.assertEqual(c[sku+'.access.steam_fill_tank']['status'],'unknown')
    def test_matching_dimensions_never_establish_stacking(self):
        table=json.loads((MODELS/'shared/compatibility.json').read_text(encoding='utf-8'))
        for sku in SKUS:self.assertEqual(compatibility('FX25GAR',sku,'WMKITG',table)['status'],'needs_confirmation')
    def test_all_model_files_have_embedded_textures_and_separate_door(self):
        for sku in SKUS:
            for kind in ['closed','interactive','open']:
                p=MODELS/sku/'web'/(sku+'-'+kind+'.glb');data=p.read_bytes();self.assertEqual(data[:4],b'glTF')
                n=struct.unpack_from('<I',data,12)[0];gltf=json.loads(data[20:20+n]);names={n.get('name') for n in gltf['nodes']}
                self.assertIn('DoorHinge',names)
                self.assertTrue(gltf.get('images'));self.assertTrue(all('bufferView' in i for i in gltf['images']))
                self.assertEqual(bool(gltf.get('animations')),kind=='interactive')
                if sku in ['RD21ESER','RD20WSQR']:
                    self.assertIn('R6Steam_InletCollar',names);self.assertIn('R6Steam_TopFillCover',names)
                else:self.assertNotIn('R6Steam_InletCollar',names)
                node=next(n for n in gltf['nodes'] if n.get('name')=='DoorHinge')
                if kind=='open':self.assertGreater(abs(node['rotation'][1]),.1)
    def test_official_closed_dimension_boundaries_do_not_certify_installation(self):
        from installation import evaluate
        table=json.loads((MODELS/'shared/compatibility.json').read_text(encoding='utf-8'))
        for sku,c in self.contracts.items():
            for axis,limit in c['outer_dimensions_mm'].items():
                for delta,expected in [(-.1,'no_fit'),(0,'pass'),(.1,'pass')]:
                    obs={'source':'measured','verified':True,'evidence_ref':'SYNTHETIC boundary','datum':'synthetic minimum clear span','point_ids':['A','B'],'value_mm':limit+delta}
                    result=evaluate([c],{'mode':'standalone'},{'space':{axis:obs}},table)
                    check=next(r for r in result['site']['checks'] if r['id']=='closed_'+axis)
                    self.assertEqual(check['status'],expected)
                    self.assertNotEqual(result['site']['status'],'fit')
    def test_estimated_motion_never_enters_physical_pass(self):
        for c in self.contracts.values():
            self.assertIsNone(c['motion']['official_pivot_mm']);self.assertIsNone(c['motion']['official_max_angle_deg'])
            self.assertFalse(c['motion']['preview']['physical_collision_eligible'])

if __name__=='__main__':unittest.main()
