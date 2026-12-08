"""Boundary and uncertainty regression tests, before implementing the evaluator."""
import unittest,json
from pathlib import Path
from installation import evaluate,compatibility
R=Path(__file__).resolve().parents[2];M=R/'models/lg/laundry';T=json.loads((M/'shared/compatibility.json').read_text('utf8'))
C={s:json.loads((M/s/'metadata/contract.json').read_text('utf8')) for s in ['FX25GAR','FX25EAR','RD20ENER']}
class Tests(unittest.TestCase):
    def test_pair_not_single_kit(self):
        self.assertEqual(compatibility('FX25GAR','RD20ENER','WMKITG',T)['recommended_kit'],'WMKITG');self.assertEqual(compatibility('FX25EAR','RD20ENER',None,T)['recommended_kit'],'WMKITE')
    def test_wrong_kit_is_unknown_not_impossible(self):self.assertEqual(compatibility('FX25GAR','RD20ENER','WMKITE',T)['kit_status'],'needs_confirmation')
    def test_unconfirmed_excluded_bluetooth(self):
        self.assertEqual(compatibility('FX25GAR','RD20KNT',None,T)['status'],'needs_confirmation');self.assertEqual(compatibility('F22TEST','RD20ENER',None,T)['status'],'incompatible');self.assertEqual(compatibility('FX25ESC','RD22ESE',None,T)['bluetooth'],'unsupported')
    def test_width_boundary(self):
        for mm,status in [(699.9,'no_fit'),(700,'pass'),(700.1,'pass')]:
            r=evaluate([C['FX25GAR']],{'mode':'standalone'},{'space':{'width':{'value_mm':mm,'source':'measured'}}},T);self.assertEqual(next(c for c in r['site']['checks'] if c['id']=='closed_width')['status'],status);self.assertNotEqual(r['site']['status'],'fit')
    def test_no_mount_no_install_height(self):
        for height in [1950,1980,2500]:
            r=evaluate([C['FX25GAR'],C['RD20ENER']],{'mode':'stacked','kit':'WMKITG'},{'space':{'height':{'value_mm':height,'source':'measured'}}},T);self.assertEqual(r['site']['status'],'unknown');self.assertIn('assembly_transform',str(r));self.assertIsNone(r['installed_height_mm'])
        r=evaluate([C['FX25GAR'],C['RD20ENER']],{'mode':'stacked','kit':'WMKITG'},{'space':{'height':{'value_mm':900,'source':'measured'}}},T);self.assertEqual(r['site']['status'],'no_fit')
    def test_estimated_services_never_pass(self):
        r=evaluate([C['FX25GAR']],{'mode':'standalone'},{'connections':{'power':{'verified':True,'source':'estimated'}}},T);self.assertEqual(next(c for c in r['site']['checks'] if c['id']=='FX25GAR.power.connection')['status'],'unknown')
    def test_mid_sweep_unknown(self):
        r=evaluate([C['FX25GAR']],{'mode':'standalone'},{'obstacles':[{'id':'middle-only','min_mm':[-20,400,600],'max_mm':[20,650,700]}]},T);self.assertEqual(r['motion']['status'],'unknown');self.assertTrue(r['motion']['preview_only']);self.assertGreaterEqual(r['motion']['sampled_angles'],24)
        angles={x['angle_deg'] for x in r['motion']['hits']};self.assertTrue(angles);self.assertNotIn(0,angles);self.assertNotIn(115,angles)
    def test_pins_not_connection(self):
        r=evaluate([C['FX25GAR']],{'mode':'standalone'},{'connections':{'power':{'position':[0,0,0]}}},T);self.assertNotEqual(r['site']['status'],'fit')
    def test_estimated_undersize_is_not_official_violation(self):
        r=evaluate([C['FX25GAR']],{'mode':'standalone'},{'space':{'width':{'value_mm':600,'source':'estimated'}}},T);self.assertEqual(next(c for c in r['site']['checks'] if c['id']=='closed_width')['status'],'unknown')
    def test_model_manual_clearance_boundary(self):
        for value,status in [(19.9,'no_fit'),(20,'pass')]:
            row={'value_mm':value,'source':'measured','verified':True,'evidence_ref':'SYNTHETIC wall survey','datum':'left wall to product side','point_ids':['wall','side']};r=evaluate([C['FX25GAR']],{'mode':'standalone'},{'products':{'FX25GAR':{'wall_clearance':{'left':row}}}},T);self.assertEqual(next(c for c in r['site']['checks'] if c['id']=='FX25GAR.wall.left')['status'],status)
    def test_dryer_drain_modes(self):
        site={'connections':{'dryer_drain_mode':{'mode':'tank','source':'measured'}}}
        r=evaluate([C['RD20ENER']],{'mode':'standalone'},site,T);self.assertEqual(next(c for c in r['site']['checks'] if c['id']=='RD20ENER.dryer_drain_mode')['status'],'pass')
        r=evaluate([C['FX25GAR'],C['RD20ENER']],{'mode':'stacked','kit':'WMKITG'},site,T);self.assertEqual(next(c for c in r['site']['checks'] if c['id']=='RD20ENER.dryer_drain_mode')['status'],'no_fit')
if __name__=='__main__':unittest.main()
