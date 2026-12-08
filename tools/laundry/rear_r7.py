"""Lossless rear-only GLB assembly. Existing doors/materials/buffers are retained."""
from pathlib import Path
import copy
import hashlib
import json
import os
import struct
import tempfile

ROOT = Path(__file__).resolve().parents[2]
MODELS = ROOT / 'models/lg/laundry'
QA = ROOT / 'docs/laundry/rear-r7'
BACKUP = ROOT / 'tmp/rear-r7/baseline'


def digest(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def dump(p, value):
    p.parent.mkdir(parents=True, exist_ok=True)
    atomic_write(p,(json.dumps(value, ensure_ascii=False, indent=2)+'\n').encode('utf8'))


def atomic_write(p, raw):
    p=Path(p)
    with tempfile.NamedTemporaryFile(dir=p.parent,prefix='.r7-write-',delete=False) as stream:
        staged=Path(stream.name)
        try:
            stream.write(raw)
            stream.flush()
        except Exception:
            stream.close()
            staged.unlink(missing_ok=True)
            raise
    os.replace(staged,p)


def read_glb(p):
    raw = Path(p).read_bytes()
    magic, version, length = struct.unpack_from('<4sII', raw)
    assert magic == b'glTF' and version == 2 and length == len(raw)
    chunks = []
    i = 12
    while i < len(raw):
        n, kind = struct.unpack_from('<II', raw, i)
        chunks.append((kind, raw[i+8:i+8+n]))
        i += 8+n
    assert chunks[0][0] == 0x4e4f534a
    return json.loads(chunks[0][1]), next((b for k, b in chunks if k == 0x004e4942), b'')


def write_glb(p, doc, binary):
    binary += b'\0'*(-len(binary) % 4)
    doc['buffers'] = [{'byteLength': len(binary)}]
    data = json.dumps(doc, ensure_ascii=False, separators=(',', ':')).encode('utf8')
    data += b' '*(-len(data) % 4)
    raw = (struct.pack('<4sII', b'glTF', 2, 28+len(data)+len(binary))
           + struct.pack('<II', len(data), 0x4e4f534a)+data
           + struct.pack('<II', len(binary), 0x004e4942)+binary)
    atomic_write(p,raw)


def merge_rear(original, part_file, destination, evidence):
    doc, binary = read_glb(original)
    part, added = read_glb(part_file)
    before = copy.deepcopy(doc)
    assert not part.get('animations') and not part.get('skins')
    assert not part.get('textures'), 'CAD rear parts must not replace original photo textures'
    bv0 = len(doc.get('bufferViews', []))
    ac0 = len(doc.get('accessors', []))
    me0 = len(doc.get('meshes', []))
    no0 = len(doc.get('nodes', []))
    material_map = {}
    names = {m.get('name'): i for i, m in enumerate(doc.get('materials', []))}
    for i, material in enumerate(part.get('materials', [])):
        if material.get('name') == 'R7Cabinet' and 'charcoal' in names:
            material_map[i] = names['charcoal']
        else:
            material_map[i] = len(doc.setdefault('materials', []))
            doc['materials'].append(copy.deepcopy(material))
    for view in part.get('bufferViews', []):
        v = copy.deepcopy(view)
        assert v.get('buffer', 0) == 0
        v['buffer'] = 0
        v['byteOffset'] = v.get('byteOffset', 0)+len(binary)
        doc.setdefault('bufferViews', []).append(v)
    for accessor in part.get('accessors', []):
        a = copy.deepcopy(accessor)
        assert 'sparse' not in a
        if 'bufferView' in a:
            a['bufferView'] += bv0
        doc.setdefault('accessors', []).append(a)
    for mesh in part.get('meshes', []):
        m = copy.deepcopy(mesh)
        for primitive in m['primitives']:
            assert 'targets' not in primitive
            primitive['attributes'] = {k: v+ac0 for k, v in primitive['attributes'].items()}
            if 'indices' in primitive:
                primitive['indices'] += ac0
            if 'material' in primitive:
                primitive['material'] = material_map[primitive['material']]
        doc.setdefault('meshes', []).append(m)
    added_ids = []
    for node in part.get('nodes', []):
        n = copy.deepcopy(node)
        if 'mesh' not in n:
            continue
        assert n['name'].startswith('R7Rear')
        assert not n.get('children') and not n.get('skin')
        n['mesh'] += me0
        n.setdefault('extras', {}).update(
            rear_revision='r7', mechanical_dimensions_verified=False,
            source_url=evidence['source']['url'], source_page=evidence['source'].get('pdf_page'),
            display_detail_coordinates_are_estimates=True)
        added_ids.append(len(doc['nodes']))
        doc['nodes'].append(n)
    assert added_ids
    removed = []
    for node in doc['nodes'][:no0]:
        if node.get('name') in ['RearMotorCover', 'CabinetBack']:
            removed.append(node['name'])
            node.pop('mesh')
            node['name'] = 'SupersededR6'+node['name']
            node.setdefault('extras', {})['superseded_reason'] = 'Generic rear geometry replaced from model-scoped official diagram'
    assert sorted(removed) == ['CabinetBack', 'RearMotorCover']
    body = next(n for n in doc['nodes'] if n.get('name') == 'Body')
    body.setdefault('children', []).extend(added_ids)
    doc.setdefault('extras', {})['rear_appearance'] = evidence
    for i,node in enumerate(before['nodes']):
        if node.get('name') not in ['RearMotorCover','CabinetBack','Body']:
            assert doc['nodes'][i] == node, 'A non-rear node or its transform changed'
    assert doc.get('animations') == before.get('animations')
    assert doc.get('accessors', [])[:ac0] == before.get('accessors', [])
    assert doc.get('bufferViews', [])[:bv0] == before.get('bufferViews', [])
    assert doc.get('meshes', [])[:me0] == before.get('meshes', [])
    assert doc.get('materials', [])[:len(before.get('materials', []))] == before.get('materials', [])
    write_glb(destination, doc, binary+added)
    after, data = read_glb(destination)
    assert data[:len(binary)] == binary
    return {'file': Path(destination).relative_to(ROOT).as_posix(), 'sha256': digest(destination),
            'original_sha256': digest(original), 'retained_original_binary_bytes': len(binary),
            'original_meshes_byte_identical': True, 'original_animation_tables_byte_identical': True,
            'superseded_rear_nodes': removed, 'new_rear_parts': len(added_ids)}


def prepare():
    baseline = []
    configs = {}
    for p in sorted(MODELS.glob('*/metadata/contract.json')):
        c = json.loads(p.read_text(encoding='utf8'))
        sku, group = c['sku'], c['geometry_group']
        for kind in ['closed', 'interactive', 'open']:
            path = MODELS / sku / 'web' / f'{sku}-{kind}.glb'
            rel = path.relative_to(ROOT)
            dest = BACKUP / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            if not dest.exists():
                dest.write_bytes(path.read_bytes())
            assert digest(dest) == digest(path), 'Do not overwrite pre-change baseline'
            baseline.append({'sku': sku, 'category': c['category'], 'file': rel.as_posix(), 'sha256': digest(path)})
        if c['category'] != 'wash_tower':
            configs.setdefault(group, {'group': group, 'sku': sku, 'skus': [], 'category': c['category'],
                                     'outer_dimensions_mm': c['outer_dimensions_mm'],
                                     'baseline_fusion': (MODELS/'groups'/group/'source'/(group+'.f3d')).relative_to(ROOT).as_posix()})['skus'].append(sku)
    dump(QA/'baseline-files.json', baseline)
    dump(QA/'native-input.json', list(configs.values()))
    print('R7_BASELINE_SAVED', len(baseline), len(configs))


if __name__ == '__main__':
    prepare()
