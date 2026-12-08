"""Seal R7 web/source/QA archives only after explicit, executed 8010 acceptance.

This does not apply a host patch, modify projects, order products or upload files.
Run --plan-only first. The acceptance contract is documented in PACKAGING-NOTES.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import zipfile
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[2]
MODELS = ROOT / 'models/lg/laundry'
QA = ROOT / 'docs/laundry/rear-r7'
HOST = ROOT / 'integration/laundry/host-r7'
R6 = ROOT / 'docs/laundry/expansion-60/final'
REPORTS = ('model', 'rear_render', 'actual_editor', 'host_application',
           'preservation', 'host_assets', 'code')
SOURCE_SUFFIXES = {'.f3d', '.step', '.blend', '.obj', '.mtl', '.glb', '.png'}
TEXT_SUFFIXES = {'.json', '.md', '.txt', '.py', '.js', '.mjs', '.cjs', '.patch'}
CAPABILITY_URL = re.compile(r'https?://(?:localhost|127\.0\.0\.1):\d+[^\s\"<>]*[?&](?:t|token|share_token)=[A-Za-z0-9_-]{8,}', re.I)
EXCLUDED_REPORT_NAMES = {'packages.json', 'payload-manifest.json', 'remote-verification.json',
                         'CORE-INVENTORY.json', 'progress.json', 'acceptance.json'}


def load(path):
    return json.loads(Path(path).read_text(encoding='utf8'))


def hashed(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode('utf8')


def relative_file(name, prefixes=None):
    path = (ROOT / name).resolve()
    rel = path.relative_to(ROOT.resolve()).as_posix()
    if prefixes and not rel.startswith(prefixes):
        raise ValueError('Unexpected evidence/source scope: ' + rel)
    if not path.is_file():
        raise ValueError('Missing source file: ' + rel)
    return path


def check_public_text(name, raw):
    if Path(name).suffix.lower() not in TEXT_SUFFIXES:
        return
    text = raw.decode('utf8', errors='strict')
    if CAPABILITY_URL.search(text):
        raise ValueError('Unredacted local project capability URL: ' + name)
    if Path(name).suffix == '.json' and '"before_base64"' in text:
        raise ValueError('Use a sanitized apply/rollback summary, not the private recovery receipt: ' + name)


def validate_acceptance(path):
    a = load(path)
    for key in ('existing_projects_preserved', 'other_appliances_preserved', 'qa_private_data_reviewed'):
        if a.get(key) is not True:
            raise ValueError('Executed acceptance required: ' + key)
    for key in ('field_installation_approved', 'production_deployed',
                'merge_performed_by_this_task', 'purchase_performed'):
        if a.get(key) is not False:
            raise ValueError('Explicit false scope marker required: ' + key)
    if a.get('verified_model_skus') != 56:
        raise ValueError('Actual editor acceptance must cover all 56 SKU')
    origin = urlparse(a.get('actual_editor_origin', ''))
    if origin.scheme != 'http' or origin.hostname not in {'localhost', '127.0.0.1'} or origin.port != 8010:
        raise ValueError('Actual localhost:8010 editor acceptance required')
    manifest = load(HOST / 'manifest.json')
    baseline = str(manifest.get('baseline', ''))
    expected = str(a.get('host_baseline_commit', ''))
    if not baseline or not expected or not (expected.startswith(baseline) or baseline.startswith(expected)):
        raise ValueError('Acceptance and host patch use different baselines')
    reports = {}
    executed = {}
    for key in REPORTS:
        p = relative_file(a.get('reports', {}).get(key, ''),
                          ('docs/laundry/rear-r7/', 'integration/laundry/host-r7/'))
        d = load(p)
        if d.get('passed') is not True:
            raise ValueError('Executed report is not passed: ' + key)
        executed[key] = d
        reports[key] = {'file': p.relative_to(ROOT).as_posix(), 'sha256': hashed(p)}
    manifest_sha = hashed(HOST / 'manifest.json')
    for key in ('actual_editor', 'host_application', 'preservation', 'code'):
        bound = executed[key].get('host_manifest_sha256', executed[key].get('manifest_sha256'))
        if bound != manifest_sha:
            raise ValueError('Executed report belongs to a different host patch: ' + key)
    model = load(ROOT / reports['model']['file'])
    if (model.get('modified_unit_skus'), model.get('unit_glbs'), model.get('unchanged_tower_glbs')) != (36, 108, 60):
        raise ValueError('Unexpected canonical model scope')
    for key in ('all_nonrear_mesh_buffers_byte_identical', 'all_animations_byte_identical',
                'all_original_texture_buffers_byte_identical'):
        if model.get(key) is not True:
            raise ValueError('Model preservation proof missing: ' + key)
    if model.get('physical_installation_approved') is not False:
        raise ValueError('Code/appearance acceptance is not field approval')
    if len(model.get('exports', [])) != 108:
        raise ValueError('All 108 revised canonical GLB receipts are required')
    for row in model['exports']:
        p = relative_file(row['file'], ('models/lg/laundry/',))
        if hashed(p) != row['sha256']:
            raise ValueError('Canonical model changed after verification: ' + row['file'])
    towers = [r for r in load(QA / 'baseline-files.json') if r['category'] == 'wash_tower']
    if len(towers) != 60 or any(hashed(relative_file(r['file'])) != r['sha256'] for r in towers):
        raise ValueError('An unchanged one-body canonical GLB changed')
    editor = load(ROOT / reports['actual_editor']['file'])
    if editor.get('verified_model_skus') != 56 or editor.get('actual_editor_origin') != a['actual_editor_origin']:
        raise ValueError('Editor report must itself identify the actual 8010 origin and all 56 SKU')
    if editor.get('errors') != [] or editor.get('physical_installation_approved', editor.get('field_installation_approved')) is not False:
        raise ValueError('Final actual-editor errors must be empty and field approval explicitly false')
    images = load(ROOT / reports['rear_render']['file'])
    if ((images.get('unit_skus'), images.get('final_images')) != (36, 96)
            or images.get('all_glb_and_image_hashes_match') is not True
            or images.get('all_product_and_door_silhouettes_clear_image_edges') is not True):
        raise ValueError('Final 36-model / 96-image framing and hash proof required')
    image_count = 0
    for p in (QA / 'models').glob('*/blender-qa.json'):
        d = load(p)
        model_path = MODELS / d['sku'] / 'web' / (d['sku'] + '-interactive.glb')
        if d.get('reimported_final_glb') is not True or d.get('glb_sha256') != hashed(model_path):
            raise ValueError('Stale Blender review: ' + str(p))
        for row in d['renders']:
            f = relative_file(row['file'], ('docs/laundry/rear-r7/models/',))
            if hashed(f) != row['sha256']:
                raise ValueError('Review image changed: ' + row['file'])
            image_count += 1
    if image_count != 96:
        raise ValueError('Expected exactly 96 current final model views')
    host_assets = load(ROOT / reports['host_assets']['file'])
    if (host_assets.get('host_derivative_models'), host_assets.get('preserved_one_body_models'),
            host_assets.get('canonical_files_written')) != (36, 20, 0):
        raise ValueError('Host conversion must revise only 36 units and preserve 20 one-body assets')
    if host_assets.get('no_texture_recompression') is not True or len(host_assets.get('records', [])) != 36:
        raise ValueError('Current no-recompression host derivative receipts required for all 36 units')
    host_hashes = {r['after_sha256'] for n, r in manifest['files'].items() if n.endswith('.glb')}
    for row in host_assets.get('records', []):
        if row.get('preserved_existing_one_body'):
            continue
        f = MODELS / row['sku'] / 'web' / (row['sku'] + '-interactive.glb')
        if row.get('canonical_sha256') != hashed(f) or row.get('host_sha256') not in host_hashes:
            raise ValueError('Host derivative is not from the current canonical model: ' + row['sku'])
        for key in ('all_embedded_images_byte_identical', 'node_names_and_local_transforms_identical',
                    'material_parameters_preserved', 'canonical_animations_untouched'):
            if row.get(key) is not True:
                raise ValueError('Host conversion preservation check missing: ' + row['sku'] + ' / ' + key)
        if not 0 <= row.get('maximum_decoded_position_delta_mm', 1) <= .1:
            raise ValueError('Host conversion exceeds internal export threshold: ' + row['sku'])
    public = {k: a[k] for k in ('actual_editor_origin', 'verified_model_skus',
              'host_baseline_commit', 'existing_projects_preserved', 'other_appliances_preserved',
              'qa_private_data_reviewed', 'field_installation_approved', 'production_deployed',
              'merge_performed_by_this_task', 'purchase_performed')}
    public.update(revision='r7', reports=reports,
                  scope='Executed local editor, files and code only; rear dimensions/materials and field conditions remain pending')
    return public, manifest


def catalog_and_contracts():
    historical = {r['sku']: r for r in load(R6 / 'MODEL-CATALOG.json')['models']}
    order = list(historical)
    if len(order) != 56 or len(set(order)) != 56:
        raise ValueError('Expected the accepted 56-SKU roster')
    contracts, rows, counts = [], [], {}
    for sku in order:
        p = MODELS / sku / 'metadata/contract.json'
        c = load(p)
        if c['sku'] != sku or c['qa'].get('editor_verified') is not True:
            raise ValueError('Current editor review missing: ' + sku)
        if any(c['qa'].get(k, 0) < 90 for k in ['appearance_closed_score', 'appearance_open_score']):
            raise ValueError('Historical closed/open front score is below 90: ' + sku)
        if c['qa'].get('physical_installation_approved') is not False:
            raise ValueError('Unexpected field approval: ' + sku)
        category = c['category']
        counts[category] = counts.get(category, 0) + 1
        rear = c.get('rear_appearance')
        if category != 'wash_tower':
            if not rear or rear.get('revision') != 'r7' or rear.get('mechanical_dimensions_verified') is not False:
                raise ValueError('Rear scope is not explicitly pending: ' + sku)
            if rear.get('verified_projection_mm') is not None or rear.get('full_rear_accuracy_verified') is not False:
                raise ValueError('Non-dimensioned rear drawing was promoted to measured accuracy: ' + sku)
        assets = {}
        for kind in ['closed', 'interactive', 'open']:
            f = MODELS / sku / 'web' / (sku + '-' + kind + '.glb')
            with f.open('rb') as stream:
                if stream.read(4) != b'glTF':
                    raise ValueError('Expected hydrated GLB: ' + sku)
            assets[kind] = {'file': f.relative_to(ROOT).as_posix(), 'sha256': hashed(f), 'bytes': f.stat().st_size}
        group = c['geometry_group']
        source = MODELS / 'groups' / group / 'source'
        current_source = source / 'r7' if category != 'wash_tower' else source
        native_group = c.get('geometry_reuse', {}).get('native_source_group', group)
        native_source = (MODELS / 'groups' / native_group / 'source'
                         if category == 'wash_tower' else current_source)
        rows.append({'sku': sku, 'full_sales_code': c['full_sales_code'], 'category': category,
                     'geometry_group': group, 'outer_dimensions_mm': c['outer_dimensions_mm'],
                     'finish': c.get('finish'), 'release_month': c.get('release_month'),
                     'official_rank': c.get('official_rank'), 'rank_is_sales_volume': False,
                     'metadata': p.relative_to(ROOT).as_posix(), 'assets': assets,
                     'editable_source_directory': current_source.relative_to(ROOT).as_posix(),
                     'native_cad_directory': native_source.relative_to(ROOT).as_posix(),
                     'front_scores': {k: c['qa'][k] for k in ['appearance_closed_score', 'appearance_open_score']},
                     'front_score_scope': 'Historical closed/open front review; unchanged front mesh/texture/door data. No numeric rear score.',
                     'historical_front_review': historical[sku]['appearance']['review'],
                     'rear_appearance': rear, 'commerce': c.get('commerce'),
                     'field_installation_approved': False})
        contracts.append(p)
    if counts != {'washer': 16, 'dryer': 20, 'wash_tower': 20}:
        raise ValueError('Category scope changed: ' + str(counts))
    if len({r['geometry_group'] for r in rows}) != 17:
        raise ValueError('The 17 reviewed display geometry groups changed')
    return contracts, {'revision': 'r7', 'counts': counts, 'active_geometry_groups': 17, 'models': rows,
                       'rear_numeric_score_assigned': False, 'field_installation_approved': False}


def collect(acceptance, manifest):
    contracts, catalog = catalog_and_contracts()
    all_web = contracts + [ROOT / r['assets'][kind]['file'] for r in catalog['models']
                           for kind in ['closed', 'interactive', 'open']]
    shared = [MODELS / 'shared' / n for n in ['asset-registry-r6.json', 'compatibility.json',
                                              'commerce.json', 'site-installation-rules.json']]
    web = all_web + shared
    # Only reviewed manifest payload entries are shipped; obsolete draft payloads are excluded.
    for name, row in manifest['files'].items():
        f = relative_file('integration/laundry/host-r7/payload/' + name,
                          ('integration/laundry/host-r7/payload/',))
        if hashed(f) != row['after_sha256']:
            raise ValueError('Host payload changed since manifest: ' + name)
        web.append(f)
    for n in ['apply_host.py', 'manifest.json', 'pack_assets.mjs', 'serve_review.py',
              'seed_review_project.py', 'README-KO.md', 'laundry-only.patch',
              'asset-conversion.json', 'scope-preservation.json']:
        p = HOST / n
        if p.is_file():
            web.append(p)
    web += [p for p in (HOST / 'tests').rglob('*') if p.is_file() and p.suffix in {'.py', '.mjs', '.cjs'}]
    web += [ROOT / 'integration/laundry/index-delta.json']
    old_native = load(R6 / 'PRESERVED-NATIVE-FILES.json')['files']
    native = []
    for name, expected in old_native.items():
        p = relative_file(name, ('models/lg/laundry/groups/',))
        if hashed(p) != expected['sha256']:
            raise ValueError('Preserved original native source changed: ' + name)
        native.append(p)
    revised = [p for p in (MODELS / 'groups').glob('*/source/r7/*')
               if p.is_file() and p.suffix.lower() in SOURCE_SUFFIXES]
    unit_groups = {r['geometry_group'] for r in catalog['models'] if r['category'] != 'wash_tower'}
    if len(unit_groups) != 12:
        raise ValueError('The 12 unit rear/native families changed')
    for group in unit_groups:
        folder = MODELS / 'groups' / group / 'source/r7'
        for name in [group+'-rear-r7.f3d', group+'-rear-r7.step',
                     group+'-complete-r7.blend', group+'-rear-r7-parts.blend']:
            if folder / name not in revised:
                raise ValueError('Current family source missing: ' + group + ' / ' + name)
    for suffix, expected in [('.f3d', 12), ('.step', 12), ('.blend', 24)]:
        if sum(p.suffix.lower() == suffix for p in revised) != expected:
            raise ValueError('Missing current R7 editable sources: ' + suffix)
    native += revised + contracts + shared
    native += [p for p in QA.iterdir() if p.is_file() and p.suffix == '.json'
               and (p.name in {'native-input.json', 'evidence-agent.json', 'fusion-results.json',
                               'baseline-model-audit.json', 'model-verification.json'}
                    or p.name.endswith('-fusion.json') or p.name.endswith('-blender-parts.json'))]
    native += [p for p in (ROOT / 'tools/laundry').iterdir()
               if p.is_file() and p.suffix in {'.py', '.js', '.mjs', '.cjs'}]
    qa = []
    for p in QA.rglob('*'):
        if not p.is_file() or '__pycache__' in p.parts or p.name in EXCLUDED_REPORT_NAMES:
            continue
        if (p.suffix in TEXT_SUFFIXES or p.name.startswith('official-') and p.suffix == '.png'
                or 'models' in p.relative_to(QA).parts and p.suffix == '.png'
                or p.name == 'R7-rear-profiles.png'):
            qa.append(p)
    for name in acceptance.get('editor_artifacts', []):
        qa.append(relative_file(name, ('docs/laundry/rear-r7/editor/',)))
    # The caller explicitly names any synthetic-editor pictures in the acceptance.
    # No original customer-house screenshots, storage files or private backup are discovered.
    reports = [ROOT / r['file'] for r in acceptance['reports'].values()]
    qa += reports
    qa += [relative_file(name, ('docs/laundry/',)) for name in
           sorted({r['historical_front_review'] for r in catalog['models']})]
    handoff = [QA / 'README-KO.md', QA / 'PACKAGING-NOTES.md']
    common = {'README-KO.md': (QA / 'README-KO.md').read_bytes(),
              'MODEL-CATALOG.json': json_bytes(catalog),
              'DELIVERY-ACCEPTANCE.json': json_bytes(acceptance)}
    for n in ['MODEL-SKUS-KO.txt', 'MODEL-PATHS-KO.txt', 'WASHERS-SKUS.txt', 'DRYERS-SKUS.txt', 'WASH-TOWERS-SKUS.txt']:
        p = R6 / n
        if p.is_file() and n != 'MODEL-PATHS-KO.txt':
            common[n] = p.read_bytes()
    lines = []
    for r in catalog['models']:
        lines += [r['full_sales_code'], '  GLB: ' + r['assets']['interactive']['file'],
                  '  BLEND: ' + r['editable_source_directory'], '  Fusion/STEP: ' + r['native_cad_directory']]
    common['MODEL-PATHS-KO.txt'] = ('\n'.join(lines) + '\n').encode('utf8')
    return {'Web': (web + handoff, common), 'Sources': (native + handoff, common),
            'QA': (qa + handoff, common)}, catalog


def entries(files, virtual):
    found = {}
    for p in files:
        name = p.relative_to(ROOT).as_posix()
        if name in found:
            if found[name] != p:
                raise ValueError('Duplicate archive entry: ' + name)
            continue
        with p.open('rb') as stream:
            if stream.read(64).startswith(b'version https://git-lfs.github.com/spec/v1'):
                raise ValueError('Unhydrated LFS pointer: ' + name)
        if p.suffix.lower() in TEXT_SUFFIXES:
            check_public_text(name, p.read_bytes())
        found[name] = p
    for name, raw in virtual.items():
        if name in found or name == 'MANIFEST.json':
            raise ValueError('Virtual archive entry collides: ' + name)
        check_public_text(name, raw)
        found[name] = raw
    return found


def archive(path, kind, items):
    inventory = {name: {'sha256': hashlib.sha256(v).hexdigest() if isinstance(v, bytes) else hashed(v),
                        'bytes': len(v) if isinstance(v, bytes) else v.stat().st_size}
                 for name, v in sorted(items.items())}
    manifest = {'revision': 'r7', 'package_kind': kind, 'files': inventory,
                'field_installation_approved': False, 'upload_verification': 'Separate subsequent receipt'}
    if path.exists():
        raise ValueError('Sealed ZIP already exists; select a new output directory: ' + str(path))
    staged = path.with_suffix('.zip.partial')
    if staged.exists():
        raise ValueError('Inspect existing incomplete package first: ' + str(staged))
    with zipfile.ZipFile(staged, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for name, value in sorted(items.items()):
            if isinstance(value, bytes):
                z.writestr(name, value)
            else:
                z.write(value, name)
        z.writestr('MANIFEST.json', json_bytes(manifest))
    with zipfile.ZipFile(staged) as z:
        if len(z.namelist()) != len(set(z.namelist())) or z.testzip() is not None:
            raise ValueError('ZIP integrity/unique entry check failed: ' + str(staged))
        for name, expected in inventory.items():
            with z.open(name) as stream:
                h = hashlib.sha256()
                for block in iter(lambda: stream.read(1024 * 1024), b''):
                    h.update(block)
            if h.hexdigest() != expected['sha256']:
                raise ValueError('Archived bytes differ: ' + name)
    staged.rename(path)
    return {'file': str(path.resolve()), 'sha256': hashed(path), 'bytes': path.stat().st_size,
            'files': len(inventory), 'zip_entries': len(inventory)+1,
            'manifest_entry': 'MANIFEST.json', 'integrity_verified': True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--acceptance', type=Path, required=True)
    parser.add_argument('--output', type=Path, default=ROOT.parent / 'output/LG-Laundry-R7-56-FINAL')
    parser.add_argument('--plan-only', action='store_true')
    args = parser.parse_args()
    acceptance, manifest = validate_acceptance(args.acceptance)
    # Synthetic editor screenshots are an explicit, reviewed allowlist.
    original = load(args.acceptance)
    acceptance['editor_artifacts'] = original.get('editor_artifacts', [])
    plans, catalog = collect(acceptance, manifest)
    prepared = {kind: entries(*parts) for kind, parts in plans.items()}
    if args.plan_only:
        print(json.dumps({'passed': True, 'archives_created': False,
                          'entry_counts': {k: len(v) for k, v in prepared.items()}}, ensure_ascii=False))
        return
    out = args.output.resolve()
    out.relative_to((ROOT.parent / 'output').resolve())
    if 'R6' in out.name.upper():
        raise ValueError('R6 sealed delivery must not be overwritten')
    out.mkdir(parents=True, exist_ok=True)
    packages = [archive(out / ('LG-Laundry-R7-56-' + kind + '.zip'), kind, values)
                for kind, values in prepared.items()]
    record = {'revision': 'r7', 'model_skus': 56, 'unit_skus': 36, 'one_body_towers': 20,
              'active_geometry_groups': 17, 'rear_revised_native_families': 12,
              'host_baseline_commit': acceptance['host_baseline_commit'],
              'actual_editor_acceptance': acceptance['reports']['actual_editor'],
              'existing_host_required': True, 'prior_laundry_zip_chain_required_for_host_apply': False,
              'field_installation_approved': False, 'packages': packages}
    (out / 'PACKAGES.json').write_bytes(json_bytes(record))
    (QA / 'packages.json').write_bytes(json_bytes(record))
    for name, raw in plans['Web'][1].items():
        (out / name).write_bytes(raw)
    print(json.dumps({'passed': True, 'sealed_archives': packages}, ensure_ascii=False))


if __name__ == '__main__':
    main()
