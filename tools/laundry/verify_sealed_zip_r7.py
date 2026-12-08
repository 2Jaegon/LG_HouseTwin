"""Execute the applier from a sealed Web ZIP against an isolated exact-baseline fixture."""
from pathlib import Path
import argparse
import base64
import hashlib
import json
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[2]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--web-zip', required=True, type=Path)
    p.add_argument('--baseline-receipt', required=True, type=Path)
    p.add_argument('--service-fixture', type=Path)
    p.add_argument('--scratch', required=True, type=Path)
    a = p.parse_args()
    scratch = a.scratch.resolve()
    scratch.relative_to((ROOT / 'tmp').resolve())
    assert scratch.name.startswith('r7-zip-apply-') and not scratch.exists()
    scratch.mkdir(parents=True)
    delivery = scratch / 'delivery'
    with zipfile.ZipFile(a.web_zip) as archive:
        inventory = json.loads(archive.read('MANIFEST.json'))
        assert len(archive.namelist()) == len(set(archive.namelist()))
        for name, row in inventory['files'].items():
            raw = archive.read(name)
            assert sha(raw) == row['sha256'] and len(raw) == row['bytes']
            if name.startswith('integration/laundry/host-r7/'):
                dest = (delivery / name).resolve()
                dest.relative_to(delivery.resolve())
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(raw)
    folder = delivery / 'integration/laundry/host-r7'
    manifest = json.loads((folder / 'manifest.json').read_text(encoding='utf8'))
    private = json.loads(a.baseline_receipt.read_text(encoding='utf8'))
    target = scratch / 'isolated-baseline'
    target.mkdir()
    before = private['before_base64']
    assert set(before) == set(manifest['files'])
    for name, encoded in before.items():
        raw = base64.b64decode(encoded) if encoded is not None else None
        assert (sha(raw) if raw is not None else None) == manifest['files'][name]['before_sha256']
        if raw is not None:
            dest = target / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(raw)
    service = target / 'services/core/core/service.py'
    if not service.exists():
        assert a.service_fixture is not None, 'Baseline service.py is required'
        service.parent.mkdir(parents=True, exist_ok=True)
        service.write_bytes(a.service_fixture.read_bytes())
    # Synthetic project and unrelated-asset sentinels, never copied customer data.
    protected = {'storage/projects/synthetic-project/scene/scene.glb': b'synthetic project preservation fixture',
                 'apps/web/models/products/unrelated-preservation-fixture.glb': b'unrelated asset preservation fixture'}
    for name, raw in protected.items():
        dest = target / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(raw)
    recovery = scratch / 'private-recovery.json'
    executed = []
    for mode in ['--check', '--apply', '--verify-installed', '--rollback']:
        command = [sys.executable, str(folder / 'apply_host.py'), '--target', str(target), mode]
        if mode in ['--apply', '--rollback']:
            command += ['--receipt', str(recovery)]
        result = subprocess.run(command, check=True, capture_output=True, encoding='utf8')
        record = json.loads(result.stdout)
        assert record['passed'] is True
        executed.append({'mode': mode, 'passed': True})
        assert all((target / n).read_bytes() == raw for n, raw in protected.items())
    for name, encoded in before.items():
        dest = target / name
        if encoded is None:
            assert not dest.exists()
        else:
            assert dest.read_bytes() == base64.b64decode(encoded)
    report = {'passed': True, 'revision': 'r7', 'sealed_web_zip_sha256': sha(a.web_zip.read_bytes()),
              'host_manifest_sha256': sha((folder / 'manifest.json').read_bytes()),
              'archive_entries_verified': len(inventory['files']),
              'patch_files_applied_and_restored': len(before),
              'executed_applier_from_sealed_zip': True, 'executed': executed,
              'baseline': manifest['baseline'], 'synthetic_protected_sentinels_unchanged': len(protected),
              'real_host_mutated_by_this_test': False, 'original_project_data_copied': False,
              'physical_installation_approved': False,
              'scope': 'Sealed ZIP byte integrity and exact-baseline file apply/rollback; actual editor acceptance is separate'}
    output = ROOT / 'docs/laundry/rear-r7/host/sealed-zip-apply-rollback.json'
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf8')
    print(json.dumps(report, ensure_ascii=False))


if __name__ == '__main__':
    main()
