"""Independently fetch a published R7 commit into fresh Git/LFS storage and hash its payload."""
from pathlib import Path
import argparse
import hashlib
import json
import re
import subprocess

ROOT = Path(__file__).resolve().parents[2]
QA = ROOT / 'docs/laundry/rear-r7'
SCOPE = ('models/lg/laundry/', 'tools/laundry/', 'docs/laundry/', 'integration/laundry/')
AUTH = ['-c', 'credential.helper=', '-c',
        'credential.helper=!C:/Users/aicam/.local/bin/gh.exe auth git-credential']


def hashed(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--download-root', type=Path, required=True)
    p.add_argument('--payload-commit', required=True)
    a = p.parse_args()
    target = a.download_root.resolve()
    target.relative_to((ROOT.parent / 'tmp').resolve())
    assert not target.exists() and re.fullmatch('[0-9a-f]{40}', a.payload_commit)
    target.mkdir(parents=True)
    log = target / 'download.log'

    def git(args, capture=True):
        if capture:
            return subprocess.run(['git', *AUTH, *args], cwd=target,
                                  check=True, capture_output=True).stdout
        with log.open('ab') as stream:
            subprocess.run(['git', *AUTH, *args], cwd=target, check=True,
                           stdout=stream, stderr=subprocess.STDOUT)

    git(['init'])
    git(['remote', 'add', 'origin', 'https://github.com/2Jaegon/LG_HouseTwin.git'])
    git(['config', 'lfs.storage', str(target / '.git/lfs-independent')])
    storage = target / '.git/lfs-independent'
    assert not storage.exists()
    git(['fetch', '--depth=1', '--no-tags', 'origin', a.payload_commit], False)
    git(['update-ref', 'HEAD', a.payload_commit])
    assert git(['rev-parse', 'HEAD']).decode().strip() == a.payload_commit
    assert not (target / '.git/objects/info/alternates').exists()
    path = 'docs/laundry/rear-r7/payload-manifest.json'
    raw_inventory = git(['show', a.payload_commit+':'+path])
    local_inventory = QA / 'payload-manifest.json'
    assert hashlib.sha256(raw_inventory).hexdigest() == hashed(local_inventory)
    inventory = json.loads(raw_inventory)
    rows = dict(inventory['files'])
    rows[path] = {'sha256': hashed(local_inventory), 'bytes': local_inventory.stat().st_size}
    names = sorted(rows)
    assert all(n.startswith(SCOPE) and not n.startswith('docs/laundry/applications/') for n in names)
    batch = subprocess.run(['git', 'cat-file', '--batch'], cwd=target,
        input=''.join(a.payload_commit+':'+n+'\n' for n in names).encode(),
        check=True, capture_output=True).stdout
    offset = 0
    lfs = {}
    regular = {}
    for name in names:
        end = batch.index(b'\n', offset)
        header = batch[offset:end].split()
        assert len(header) == 3 and header[1] == b'blob', name
        size = int(header[2])
        blob = batch[end+1:end+1+size]
        offset = end+size+2
        if blob.startswith(b'version https://git-lfs.github.com/spec/v1\n'):
            oid = re.search(rb'oid sha256:([0-9a-f]{64})', blob).group(1).decode()
            expected_size = int(re.search(rb'size (\d+)', blob).group(1))
            assert oid == rows[name]['sha256'] and expected_size == rows[name]['bytes'], name
            lfs[name] = oid
        else:
            assert hashlib.sha256(blob).hexdigest() == rows[name]['sha256'], name
            assert len(blob) == rows[name]['bytes']
            regular[name] = blob
    paths = list(lfs)
    for i in range(0, len(paths), 70):
        git(['lfs', 'fetch', 'origin', a.payload_commit,
             '--include='+','.join(paths[i:i+70]), '--exclude='], False)
        print('R7_REMOTE_LFS_FETCHED_PATHS', min(i+70, len(paths)), '/', len(paths), flush=True)
    objects = {p.name: p for p in (storage / 'objects').rglob('*') if p.is_file()}
    assert set(lfs.values()).issubset(objects)
    for oid, file in objects.items():
        assert hashed(file) == oid
    def remote_bytes(name):
        return objects[lfs[name]].read_bytes() if name in lfs else regular[name]
    counts = {}
    groups = set()
    for contract_path in sorted(n for n in rows if re.fullmatch(r'models/lg/laundry/[^/]+/metadata/contract\.json', n)):
        c = json.loads(remote_bytes(contract_path))
        assert c['qa']['editor_verified'] is True and c['qa']['physical_installation_approved'] is False
        assert c['qa']['appearance_closed_score'] >= 90 and c['qa']['appearance_open_score'] >= 90
        counts[c['category']] = counts.get(c['category'], 0)+1
        groups.add(c['geometry_group'])
        if c['category'] != 'wash_tower':
            assert c['rear_appearance']['revision'] == 'r7'
            assert c['rear_appearance']['full_rear_accuracy_verified'] is False
        for kind in ['closed', 'interactive', 'open']:
            name = 'models/lg/laundry/'+c['sku']+'/web/'+c['sku']+'-'+kind+'.glb'
            assert remote_bytes(name)[:4] == b'glTF'
    assert counts == {'washer': 16, 'dryer': 20, 'wash_tower': 20} and len(groups) == 17
    editor = json.loads(remote_bytes('docs/laundry/rear-r7/editor/results.json'))
    assert editor['passed'] and editor['verified_model_skus'] == 56
    assert editor['actual_editor_origin'] == 'http://localhost:8010'
    assert json.loads(remote_bytes('docs/laundry/rear-r7/host/sealed-zip-apply-rollback.json'))['passed']
    table = json.loads(remote_bytes('models/lg/laundry/shared/compatibility.json'))
    assert len(table['pairs']) == 7
    sealed_archives = [n for n in rows if n.startswith('docs/laundry/rear-r7/delivery/') and n.endswith('.zip')]
    assert len(sealed_archives) == 3 and all(n in lfs for n in sealed_archives)
    report = {'passed': True, 'revision': 'r7', 'repository': 'https://github.com/2Jaegon/LG_HouseTwin',
              'branch': 'jiyeonson', 'verified_payload_commit': a.payload_commit,
              'independent_network_git_fetch': True, 'fresh_empty_lfs_storage_used': True,
              'git_object_alternates_used': False, 'working_tree_checkout_required': False,
              'union_files_byte_identical': len(rows), 'regular_git_files_verified': len(regular),
              'lfs_pointer_paths_verified': len(lfs), 'unique_lfs_objects_downloaded_and_hashed': len(objects),
              'lfs_bytes_downloaded': sum(p.stat().st_size for p in objects.values()),
              'model_sku_counts': counts, 'all168_canonical_glbs_verified': True,
              'active_geometry_groups': 17, 'official_compatibility_rows': 7,
              'actual_editor_model_skus': 56, 'sealed_zip_apply_rollback_verified': True,
              'sealed_archives_downloaded_and_hashed': len(sealed_archives),
              'production_deployed': False, 'merge_performed_by_this_task': False,
              'purchase_performed': False, 'physical_installation_approved': False}
    (QA / 'remote-verification.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf8')
    print(json.dumps(report, ensure_ascii=False))


if __name__ == '__main__':
    main()
