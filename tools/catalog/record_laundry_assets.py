"""R6로 대체되어 참조가 없는 이전 모델만 보관하고 실제 웹 자산 예산을 기록한다."""
from pathlib import Path
import argparse
import hashlib
import json
import re
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[2]
MODELS = ROOT / 'apps/web/models/products'
ARCHIVE = ROOT / 'archive/laundry-r5-replaced-2026-12-08'


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', default='3f394da0')
    args = parser.parse_args()
    if not re.fullmatch(r'[a-f0-9]{7,40}', args.baseline):
        raise ValueError('baseline은 로컬 commit hash여야 합니다')
    def previous(name):
        return json.loads(subprocess.check_output(['git', 'show', f'{args.baseline}:apps/web/models/products/{name}'], cwd=ROOT, text=True, encoding='utf-8'))['models']
    old, old_comp = previous('index.json'), previous('companions.json')
    current, comp = read(MODELS / 'index.json')['models'], read(MODELS / 'companions.json')['models']
    skus = set(read(ROOT / 'data/catalog/laundry_r6.json')['models'])
    used = {x['file'] for x in current.values()} | {x['file'] for x in comp.values()}
    before = {x['file'] for x in old.values()} | {x['file'] for x in old_comp.values()}
    replaced = before - used
    assert replaced <= {x['file'] for sku, x in old.items() if sku in skus}
    assert ARCHIVE.resolve().is_relative_to(ROOT.resolve())
    ARCHIVE.mkdir(parents=True, exist_ok=True)
    archived = []
    for name in sorted(replaced):
        source, target = (MODELS / name).resolve(), (ARCHIVE / name).resolve()
        assert source.parent == MODELS.resolve() and target.parent == ARCHIVE.resolve() and name.endswith('.glb')
        if source.exists():
            assert not target.exists(), '보관본을 덮어쓸 수 없습니다'
            shutil.move(str(source), str(target))
        assert target.is_file()
        archived.append({'file': name, 'bytes': target.stat().st_size, 'sha256': hashlib.sha256(target.read_bytes()).hexdigest()})
    def record(name):
        path = MODELS / name
        return {'file': name, 'bytes': path.stat().st_size, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}
    added = [record(name) for name in sorted(used - before)]
    baseline_bytes = sum((MODELS / n if (MODELS / n).exists() else ARCHIVE / n).stat().st_size for n in before)
    total = sum((MODELS / n).stat().st_size for n in used)
    assert total == baseline_bytes - sum(x['bytes'] for x in archived) + sum(x['bytes'] for x in added)
    assert {p.name for p in MODELS.glob('*.glb')} == used
    report = {'baseline': args.baseline, 'owned_only_models': ['RG20GN'], 'added_files': added, 'archived_files': archived,
              'archive': str(ARCHIVE.relative_to(ROOT)).replace('\\', '/'),
              'budget': {'baseline_active_bytes': baseline_bytes, 'new_laundry_bytes': sum(x['bytes'] for x in added),
                         'archived_bytes': sum(x['bytes'] for x in archived), 'active_bytes': total, 'maximum_new_laundry_bytes': 55_000_000}}
    # 후속 모델 교체가 이전 이관의 비대상 보존 해시를 지우지 않도록 정확한 이전 행을 남긴다.
    def baseline_json(path):
        return json.loads(subprocess.check_output(['git','show',f'{args.baseline}:{path}'],cwd=ROOT,text=True,encoding='utf-8'))
    previous_rows = {'index':old, 'lineup':baseline_json('data/catalog/lineup.json')['models'],
                     'catalog':{p['sku']:p for p in baseline_json('data/catalog/products.json')['products']}}
    report['previous_metadata'] = {kind:{sku:rows.get(sku) for sku in sorted(skus)} for kind,rows in previous_rows.items()}
    output = ROOT / 'data/models/laundry-r6-2026-12-08.json'
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (ARCHIVE / 'README.md').write_text('R6에서 같은 SKU의 새 모델로 바뀌어 활성 index·동반 자산에 참조가 없는 이전 GLB만 보관한다. 원래 파일명과 SHA는 data/models/laundry-r6-2026-12-08.json에 있다. 이전 버전 복원 시 모델과 해당 버전 index/handoff를 함께 복원한다.\n', encoding='utf-8')
    print(json.dumps(report['budget']))


if __name__ == '__main__':
    main()
