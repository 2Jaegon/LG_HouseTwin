"""Read-only actual 8010 file/project preservation check; publish only counts/hashes."""
from pathlib import Path
import argparse
import hashlib
import json
import sqlite3
import subprocess

ROOT = Path(__file__).resolve().parents[2]


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--target', required=True, type=Path)
    p.add_argument('--receipt', required=True, type=Path)
    p.add_argument('--baseline', required=True, type=Path)
    a = p.parse_args()
    host = a.target.resolve()
    manifest_path = ROOT / 'integration/laundry/host-r7/manifest.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf8'))
    receipt = json.loads(a.receipt.read_text(encoding='utf8'))
    baseline = json.loads(a.baseline.read_text(encoding='utf8'))
    assert receipt['complete'] is True and receipt['storage_touched'] is False
    expected = {n: row['after_sha256'] for n, row in manifest['files'].items()}
    assert len(expected) >= 47 and sum(n.endswith('.glb') for n in expected) == 36
    assert all(digest(host / n) == sha for n, sha in expected.items())
    assert digest(manifest_path) == receipt['final_manifest_sha256']
    assert not any(n.startswith('storage/') for n in expected)
    db = (host / 'storage/app.sqlite3').as_uri() + '?mode=ro&immutable=1'
    with sqlite3.connect(db, uri=True) as conn:
        for row in baseline['project_docs']:
            found = conn.execute('SELECT parent,body,updated_at FROM docs WHERE kind=? AND id=?',
                                 (row['kind'], row['id'])).fetchone()
            assert found is not None, 'An original document is missing'
            body = found[1] if isinstance(found[1], bytes) else found[1].encode('utf8')
            assert hashlib.sha256(body).hexdigest() == row['body_sha256'], 'Original document changed'
            assert found[0] == row['parent'] and found[2] == row['updated_at']
    for name, sha in baseline['project_files'].items():
        assert digest(host / 'storage/projects' / name) == sha, 'Original project file changed'
    # Another task installed cc272656/PR72 before this patch was applied. These
    # five older laundry URLs were already absent in its independent copy.
    # Do not restore them over that task's work or attribute that removal to R7.
    already_absent = {'F19-WDW-round-b63-4edeae.glb', 'FG24EN-interactive-e84374.glb',
                      'RD20-b26-fc524b.glb', 'RD20KNTR-reuse-r1-f1994f.glb',
                      'RD21ESER-reuse-r1-5abe7e.glb'}
    preserved_count = 0
    prior_baseline_changes = []
    for name, sha in baseline['all_existing_glb_files'].items():
        if not (host / name).exists() and Path(name).name in already_absent:
            assert not (ROOT / 'tmp/host-r7/current-app' / name).exists()
            assert name not in expected
            prior_baseline_changes.append(name)
            continue
        assert digest(host / name) == sha, 'Previously existing appliance GLB changed'
        preserved_count += 1
    assert len(prior_baseline_changes) == 5
    import sys
    check = subprocess.run([sys.executable,
        str(ROOT / 'integration/laundry/host-r7/verify_preservation.py'),
        '--target', str(host), '--baseline-receipt', str(a.receipt)],
        check=True, capture_output=True, encoding='utf8')
    asset = json.loads(check.stdout)
    report_dir = ROOT / 'docs/laundry/rear-r7/host'
    shared = {'passed': True, 'actual_editor_origin': 'http://localhost:8010',
              'host_baseline_commit': manifest['baseline'],
              'host_manifest_sha256': digest(manifest_path),
              'physical_installation_approved': False,
              'production_deployed': False, 'merge_performed_by_this_task': False,
              'purchase_performed': False, 'private_data_published': False}
    application = dict(shared, installed_files_verified=len(expected),
        installed_file_sha256=expected, storage_touched_by_applier=False,
        verification_scope='Installed bytes and stored-project preservation; runtime UI review is separate',
        original_project_ui_review='docs/laundry/rear-r7/host/original-ui-review.json')
    preserved = dict(shared, **{k: v for k, v in asset.items() if k != 'passed'},
        original_documents_unchanged=len(baseline['project_docs']),
        original_project_files_unchanged=len(baseline['project_files']),
        previously_existing_glbs_unchanged=preserved_count,
        laundry_urls_already_absent_in_external_cc272656_baseline=prior_baseline_changes,
        prior_baseline_changes_performed_by_this_task=False,
        original_document_identifiers_and_bodies_omitted=True)
    for name, report in [('actual-application-verification.json', application),
                         ('actual-preservation-verification.json', preserved)]:
        (report_dir / name).write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf8')
    print(json.dumps({'passed': True, 'installed_files': len(expected),
        'original_documents_unchanged': preserved['original_documents_unchanged'],
        'original_project_files_unchanged': preserved['original_project_files_unchanged'],
        'previously_existing_glbs_unchanged': preserved['previously_existing_glbs_unchanged'],
        'unrelated_model_records_preserved': asset['unrelated_model_records_preserved']}, ensure_ascii=False))


if __name__ == '__main__':
    main()
