"""Regression gates for replacing historical demo assets without changing purchase or fit."""
import copy,json,struct,unittest
from expansion_batch12 import ROOT,MODELS,QA,SKUS,GROUPS,digest
from commerce import commerce_context
from stacking import for_selection
class LegacyAppearanceTests(unittest.TestCase):
 def contracts(self):return {s:json.loads((MODELS/s/'metadata/contract.json').read_text(encoding='utf-8')) for s in SKUS}
 def test_exact_nominal_depths_and_unknown_mechanics(self):
  cs=self.contracts()
  for s,depth,opened in [('FG24EN',830,1410),('RG20GN',820,1380)]:
   c=cs[s];self.assertEqual(c['outer_dimensions_mm'],{'width':700,'height':990,'depth':depth});self.assertEqual(c['motion']['official_open_depth']['value'],opened);self.assertIsNone(c['motion']['official_pivot_mm']);self.assertIsNone(c['motion']['official_max_angle_deg']);self.assertFalse(c['motion']['preview']['physical_collision_eligible'])
 def test_exact_led_photo_crop_hash_and_aspect(self):
  for c in self.contracts().values():
   r=c['appearance_interface']['control_texture'];self.assertEqual(digest(ROOT/r['source_file']),r['source_sha256']);p=ROOT/r['texture_file'];self.assertEqual(digest(p),r['texture_sha256']);raw=p.read_bytes();w,h=struct.unpack('>II',raw[16:24]);box=r['crop_px'];self.assertEqual((w,h),(box[2]-box[0],box[3]-box[1]));self.assertTrue(r['static_reference_display']);self.assertFalse(r['engineering_dimensions_verified'])
 def test_original_native_sources_preserved(self):
  before=json.loads((QA/'baseline-model-binaries.json').read_text(encoding='utf-8'))
  for gid in GROUPS.values():
   for ext in ['.f3d','.step','.blend']:
    p=MODELS/'groups'/gid/'source'/(gid+ext);self.assertEqual(digest(p),before[p.relative_to(ROOT).as_posix()])
 def test_rg_info_only_even_appearance_ready(self):
  c=self.contracts()['RG20GN'];self.assertFalse(c['commerce']['new_purchase_eligible']);self.assertFalse(c['commerce']['purchase_catalog_visible']);catalog=json.loads((MODELS/'shared/commerce.json').read_text(encoding='utf-8'));r=commerce_context(['RG20GN'],{'mode':'standalone','kit':None},catalog,{'site':{'status':'unknown'}},as_of=catalog['records']['RG20GN']['checked_at']);self.assertEqual(r['unit_purchase_links'],[]);self.assertEqual(r['purchase_summary']['items'],[])
 def test_compatibility_unchanged_and_unknown_cross_not_approved(self):
  cs=self.contracts();table=json.loads((MODELS/'shared/compatibility.json').read_text(encoding='utf-8'));r=for_selection(cs['FG24EN'],cs['RG20GN'],table);self.assertEqual(r['status'],'confirmed');self.assertEqual(r['required_kit'],'WMKITE1');other=json.loads((MODELS/'RD20ENER/metadata/contract.json').read_text(encoding='utf-8'));self.assertEqual(for_selection(cs['FG24EN'],other,table)['status'],'needs_confirmation')
 def test_final_glb_real_parts_and_embedded_images(self):
  for s in SKUS:
   raw=(MODELS/s/'web'/(s+'-interactive.glb')).read_bytes();self.assertEqual(raw[:4],b'glTF');n=struct.unpack_from('<I',raw,12)[0];g=json.loads(raw[20:20+n]);names={o['name'] for o in g['nodes']};self.assertTrue({'DoorHinge','FG_RG_ExactLEDPanel','PlainDialFlatBrushedFace'}.issubset(names));self.assertFalse(any(x.startswith('FG_RG_Legend') for x in names));self.assertEqual({a['name'] for a in g['animations']},{'DoorOpen'});self.assertTrue(all('bufferView' in im for im in g['images']))
if __name__=='__main__':unittest.main()
