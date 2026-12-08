"""Release guarantees for a rear-only change; front/drum/door bytes must survive."""
from pathlib import Path
import hashlib
import json
import struct
import unittest

ROOT = Path(__file__).resolve().parents[2]
MODELS = ROOT / 'models/lg/laundry'
QA = ROOT / 'docs/laundry/rear-r7'


def glb(path):
    raw = path.read_bytes()
    assert raw[:4] == b'glTF'
    n = struct.unpack_from('<I', raw, 12)[0]
    return json.loads(raw[20:20+n]), raw


class RearReleaseTests(unittest.TestCase):
    def test_all36_rear_nodes_are_model_scoped_and_not_the_shared_r6_disk(self):
        baseline = json.loads((QA / 'baseline-model-audit.json').read_text(encoding='utf8'))
        self.assertEqual(sum(r['rear_disk'] for r in baseline), 36)
        for row in baseline:
            if not row['rear_disk']:
                continue
            with self.subTest(sku=row['sku']):
                sku = row['sku']
                c = json.loads((MODELS / sku / 'metadata/contract.json').read_text(encoding='utf8'))
                review = c.get('rear_appearance', {})
                self.assertEqual(review.get('revision'), 'r7')
                self.assertFalse(review.get('mechanical_dimensions_verified', True))
                self.assertTrue(review.get('source', {}).get('url'))
                self.assertIsNone(review.get('verified_projection_mm'))
                j, _ = glb(MODELS / sku / 'web' / f'{sku}-interactive.glb')
                self.assertFalse(any(n.get('name') == 'RearMotorCover' and 'mesh' in n for n in j['nodes']))
                self.assertTrue(any(n.get('name', '').startswith('R7Rear') and 'mesh' in n for n in j['nodes']))
                self.assertFalse(c['motion']['physical_collision_eligible'])
                self.assertFalse(c['qa']['physical_installation_approved'])

    def test_lossless_nonrear_and_all_unchanged_towers_have_receipts(self):
        p = QA / 'model-verification.json'
        self.assertTrue(p.is_file(), 'Actual patch/verification receipt required')
        r = json.loads(p.read_text(encoding='utf8'))
        self.assertTrue(r['passed'])
        self.assertEqual(r['modified_unit_skus'], 36)
        self.assertEqual(r['unit_glbs'], 108)
        self.assertEqual(r['unchanged_tower_glbs'], 60)
        self.assertTrue(r['all_nonrear_mesh_buffers_byte_identical'])
        self.assertTrue(r['all_animations_byte_identical'])
        self.assertFalse(r['physical_installation_approved'])


if __name__ == '__main__':
    unittest.main()
