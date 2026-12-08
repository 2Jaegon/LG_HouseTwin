"""Record current editor acceptance only after an executed, manifest-bound actual 8010 report."""
from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parents[2]


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def main():
    report_path = ROOT / 'docs/laundry/rear-r7/editor/results.json'
    report = json.loads(report_path.read_text(encoding='utf8'))
    manifest = ROOT / 'integration/laundry/host-r7/manifest.json'
    assert report['passed'] is True and report['errors'] == []
    assert report['actual_editor_origin'] == 'http://localhost:8010'
    assert report['verified_model_skus'] == 56
    assert report['host_manifest_sha256'] == digest(manifest)
    assert report.get('physical_installation_approved', report.get('field_installation_approved')) is False
    index = json.loads((manifest.parent / 'payload/apps/web/models/products/index.json').read_text(encoding='utf8'))['models']
    contracts = sorted((ROOT / 'models/lg/laundry').glob('*/metadata/contract.json'))
    assert len(contracts) == 56
    prepared = []
    counts = {}
    for path in contracts:
        c = json.loads(path.read_text(encoding='utf8'))
        category = c['category']
        counts[category] = counts.get(category, 0)+1
        qa = c['qa']
        assert qa['appearance_closed_score'] >= 90 and qa['appearance_open_score'] >= 90
        assert qa['physical_installation_approved'] is False
        assets = {kind: path.parents[1] / 'web' / (c['sku']+'-'+kind+'.glb')
                  for kind in ['closed', 'interactive', 'open']}
        for f in assets.values():
            with f.open('rb') as stream:
                assert stream.read(4) == b'glTF'
        qa.update(editor_verified=True,
            current_editor_review=report_path.relative_to(ROOT).as_posix(),
            current_verified_asset_sha256={kind: digest(f) for kind, f in assets.items()},
            current_editor_verified_host_manifest_sha256=digest(manifest),
            current_editor_verified_host_asset_sha256=index[c['sku']]['asset_sha256'],
            current_editor_origin='http://localhost:8010',
            editor_verification_scope='Executed current manifest-bound local editor acceptance; earlier motion/installation/stack evidence is reused only with explicitly attributed source revisions and verified unchanged assets and relevant functions',
            front_appearance_scores_reused_from_unchanged_front_meshes=True)
        if category != 'wash_tower':
            assert c['rear_appearance']['full_rear_accuracy_verified'] is False
            assert c['rear_appearance']['verified_projection_mm'] is None
            qa.update(release_gate='r7_rear_schematic_and_editor_reviewed_installation_pending',
                      rear_appearance_score=None)
        else:
            qa['release_gate'] = 'r7_editor_reviewed_unchanged_one_body_installation_pending'
        prepared.append((path, c))
    assert counts == {'washer': 16, 'dryer': 20, 'wash_tower': 20}
    for path, c in prepared:
        path.write_text(json.dumps(c, ensure_ascii=False, indent=2)+'\n', encoding='utf8')
    progress_path = ROOT / 'docs/laundry/progress.json'
    progress = json.loads(progress_path.read_text(encoding='utf8'))
    progress['status'] = 'r7_models_and_actual_editor_verified_zip_and_remote_pending'
    progress['current_batch'].update(actual_editor_final_verified=True,
        actual_editor_verified_model_skus=56, actual_editor_report=report_path.relative_to(ROOT).as_posix(),
        actual_8010_manifest_sha256=digest(manifest))
    progress_path.write_text(json.dumps(progress, ensure_ascii=False, indent=2)+'\n', encoding='utf8')
    print(json.dumps({'passed': True, 'metadata_editor_reviews_updated': len(prepared),
        'counts': counts, 'rear_numeric_scores_added': 0,
        'physical_installation_approved': False}, ensure_ascii=False))


if __name__ == '__main__':
    main()
