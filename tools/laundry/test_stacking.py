from pathlib import Path
import json,unittest
from stacking import stacking_pair,for_selection,stacking_profile,stacking_choices
R=Path(__file__).resolve().parents[2];M=R/'models/lg/laundry';T=json.loads((M/'shared/compatibility.json').read_text('utf8'));C={s:json.loads((M/s/'metadata/contract.json').read_text('utf8')) for s in ['FX25GAR','FX25EAR','RD20ENER','FG24EN','RG20GN']}
def contract(s,category):return {'sku':s,'category':category}
class StackingTests(unittest.TestCase):
 def test_pair_changes_required_kit_for_same_dryer(self):
  a=for_selection(C['RD20ENER'],C['FX25GAR'],T);b=for_selection(C['RD20ENER'],C['FX25EAR'],T);self.assertEqual((a['required_kit'],b['required_kit']),('WMKITG','WMKITE'));self.assertTrue(a['preview_available']);self.assertTrue(b['assembly_preview_only']);self.assertFalse(a['field_installation_approval']);self.assertFalse(a['kit_procurement_confirmed_by_compatibility'])
 def test_unknown_pair_is_not_reported_incompatible_or_placeable(self):
  r=for_selection(C['FX25GAR'],C['RG20GN'],T);self.assertEqual(r['status'],'needs_confirmation');self.assertIsNone(r['physical_compatibility']);self.assertFalse(r['preview_available']);self.assertIsNone(r['required_kit'])
 def test_official_exclusion_is_incompatible(self):
  r=stacking_pair(contract('F22TEST','washer'),C['RD20ENER'],T);self.assertEqual(r['status'],'incompatible');self.assertIs(r['physical_compatibility'],False);self.assertIsNotNone(r['source'])
 def test_unsupported_bluetooth_does_not_remove_physical_compatibility(self):
  r=stacking_pair(contract('FX25ESC','washer'),contract('RD22ESE','dryer'),T);self.assertEqual(r['status'],'confirmed');self.assertTrue(r['physical_compatibility']);self.assertEqual(r['bluetooth'],'unsupported');self.assertFalse(r['preview_available'])
 def test_roles_and_one_body_never_become_reversed_stacks(self):
  self.assertEqual(stacking_pair(C['RD20ENER'],C['FX25GAR'],T)['status'],'incompatible');tower=contract('UNREGISTERED-TOWER','wash_tower');self.assertEqual(stacking_profile(tower,C,T)['role'],'one_body');self.assertFalse(stacking_choices(tower,[],None,C,T,{})['options'])
 def test_choice_filters_same_kind_and_retains_pair_specific_facts(self):
  placements=[{'sku':'FX25GAR','placement_id':'w'},{'sku':'FX25EAR','placement_id':'w2'},{'sku':'RD20ENER','placement_id':'d'},{'sku':'RG20GN','placement_id':'d2'}];r=stacking_choices(C['FX25GAR'],placements,'w',C,T,{'members':['w','d'],'kit':'WMKITE'});self.assertEqual(len(r['options']),2);self.assertEqual(r['options'][0]['kit_status'],'needs_confirmation');self.assertEqual(r['options'][0]['status'],'confirmed');self.assertEqual(r['options'][1]['status'],'needs_confirmation');self.assertEqual(r['role'],'lower');self.assertIn('짝 제품별',r['label'])
if __name__=='__main__':unittest.main()
