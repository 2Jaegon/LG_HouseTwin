"""Overlay the scoped cabinet guard delivery, retaining all previous model bytes."""
from pathlib import Path
import copy
import hashlib
import json
import re
import struct
import subprocess
import zipfile

R = Path(__file__).resolve().parents[2]
D = R / 'docs/modeling/cabinet-motion-20261209'
read = lambda p: json.loads(p.read_text('utf-8-sig'))


def sha(p):
    h = hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda: f.read(1048576), b''):
            h.update(b)
    return h.hexdigest()


def copy_compressed(src, dst, info):
    # Preserve existing ordinary ZIP local records without recompressing 1.28GB.
    # The archive is seekable and contains neither encryption nor descriptors.
    assert info.flag_bits & 9 == 0 and info.file_size < 0xffffffff
    src.fp.seek(info.header_offset)
    header = src.fp.read(30)
    fields = struct.unpack('<IHHHHHIIIHH', header)
    assert fields[0] == 0x04034b50
    size = 30 + fields[-2] + fields[-1] + info.compress_size
    dst.fp.seek(dst.start_dir)
    new_info = copy.copy(info)
    new_info.header_offset = dst.fp.tell()
    src.fp.seek(info.header_offset)
    while size:
        data = src.fp.read(min(size, 1048576))
        assert data
        dst.fp.write(data)
        size -= len(data)
    dst.filelist.append(new_info)
    dst.NameToInfo[new_info.filename] = new_info
    dst.start_dir = dst.fp.tell()
    dst._didModify = True


def main():
    previous = read(R / 'docs/modeling/integrated-panel-20261209/aggregate-package.json')['combined_51']
    old = Path(previous['path'])
    assert sha(old) == previous['sha256']
    registry = read(R / 'docs/modeling/integrated-panel-20261209/registry-51.json')
    assert len(registry['models']) == 51
    paths = [
        'tools/modeling/installation/cabinet-motion-guard.mjs',
        'tools/modeling/installation/cabinet-preview-plan.mjs',
        'tools/modeling/installation/cabinet-geometry.mjs',
        'tools/modeling/installation/cabinet-placement.mjs',
        'tools/modeling/installation/rig-adapter.mjs',
        'tools/modeling/installation/layout-engine.mjs',
        'tools/modeling/installation/viewer.mjs',
        'tools/modeling/installation/verify_cabinet_guard.mjs',
        'tools/modeling/cabinet_guard_package.py',
        'docs/modeling/progress.json',
        'docs/modeling/integrated-panel-20261209/DEVELOPER-HANDOFF.md',
        'docs/modeling/NEXT.md',
    ]
    paths += [p.relative_to(R).as_posix() for p in D.rglob('*')
              if p.is_file() and p.name != 'aggregate-package.json']
    overlay = {n: R / n for n in paths}
    for n, p in overlay.items():
        assert p.is_file() and not any(x in p.parts for x in ['tmp', '__pycache__', '.git'])
        assert p.suffix not in ['.zip', '.pyc', '.blend1', '.blend2']
        with p.open('rb') as f:
            assert not f.read(100).startswith(b'version https://git-lfs.github.com/spec/'), n
    output = R.parent / 'output/lg-fridge-cabinet-guard-20261210'
    output.mkdir(parents=True, exist_ok=True)
    target = output / 'LG-51-cabinet-contact-guard-20261210-r2.zip'
    assert not target.exists(), 'Preserve previous deliveries; choose a new revision filename'
    start = '''[51종 통합 · 가구장 접촉 전 개폐 제한 보완 · 2026-12-10]
냉장고29 + 김치냉장고22. 이전51종 원본/GLB 바이너리461개를 그대로 보존했다.
최신 안내: docs/modeling/cabinet-motion-20261209/DEVELOPER-HANDOFF.md 및 browser-review.json.
기존 controller/GLB 단독 사용으로는 가구장 보호가 적용되지 않는다. rig-adapter와 현재 가구장 환경 연결이 필요하다.
새 장은 공식 정적 이격에 추정 개폐 여유를 자동 반영한다. 기존 장 치수 부족과 기본 전면 돌출은 자동 배치를 중단한다.
문/서랍 중간 이동 구간을 보수적으로 검사해 가구장 접촉 전에 제한하고, 최대 열림에 못 도달함을 표시한다.
실제 Edge/r16051종·개별 제어370개 완료. 장 검사47종, 배치 보류4종. 실물 경첩/현장 적합은 확인 필요다.
새 장 추가 공간안과 전면 이동안은 추정 애니메이션 외피 기준이며 공식 제작 치수가 아니다. 기존 장 내측 치수는 유지한다.
1mm 소프트웨어 여유는 LG 공식 설치이격이 아니다. 실제 경첩/전체 경로/현장 적합은 확인 필요다.
새 가구도어 부착형4종의 근거 없는 자동 후면 배치는 계속 보류한다.
python tools/modeling/installation/serve_review.py --port 8797 실행 후
http://127.0.0.1:8797/tools/modeling/installation/index.html?catalog=integrated51&sku=G646GBB031.AKOR
운영 배포하지 않았다. 과거 검수 기록은 보존했으며 이번 보호 기능의 검수는 cabinet-motion 폴더를 우선한다.
'''
    summary = dict(model_count=51, refrigerators=29, kimchi_refrigerators=22,
                   registry='docs/modeling/integrated-panel-20261209/registry-51.json',
                   latest_handoff='docs/modeling/cabinet-motion-20261209/DEVELOPER-HANDOFF.md',
                   software_guard_tests='51_models_3760_passed',
                   browser_review=read(D / 'browser-review.json'),
                   physical_installation='needs_verification', production_deployed=False)
    replace = set(overlay) | {'START-HERE.txt', 'START-HERE-47.txt', 'START-HERE-51.txt', 'INSTALLATION-51.json'}
    with zipfile.ZipFile(old) as src, zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as dst:
        for info in src.infolist():
            n = info.filename
            if n in replace:
                continue
            assert not n.startswith('/') and '..' not in Path(n).parts
            assert not n.lower().endswith(('.zip', '.blend1', '.blend2', '.pyc'))
            copy_compressed(src, dst, info)
        for n, p in sorted(overlay.items()):
            dst.write(p, n)
        dst.writestr('START-HERE.txt', start)
        dst.writestr('START-HERE-51.txt', start)
        dst.writestr('START-HERE-47.txt', '기존47종 호환 자료를 보존했다. 최신51종 보호 제어는 START-HERE.txt를 따른다.')
        dst.writestr('INSTALLATION-51.json', json.dumps(summary, ensure_ascii=False, indent=2))
        # The archive cannot contain its own final SHA256. Keep a usable inner
        # manifest and record the final archive hash in the external manifest.
        inner_manifest = dict(summary, unchanged_model_binary_files=461,
                              archive_sha256='See external aggregate-package.json',
                              zip_local_only=True)
        dst.writestr('docs/modeling/cabinet-motion-20261209/aggregate-package.json',
                     json.dumps(inner_manifest, ensure_ascii=False, indent=2))
    print('ZIP_WRITTEN', target.stat().st_size, flush=True)
    preserved = 0
    with zipfile.ZipFile(old) as src, zipfile.ZipFile(target) as dst:
        assert dst.testzip() is None
        names = set(dst.namelist())
        assert len(names) == len(dst.namelist())
        for n in src.namelist():
            if re.search(r'/source/.*\.(blend|f3d|step)$|/web/.*\.glb$', n):
                assert hashlib.sha256(src.read(n)).digest() == hashlib.sha256(dst.read(n)).digest(), n
                preserved += 1
        assert preserved == 461
        for row in registry['models']:
            prefix = row['model_path'] + '/'
            assert hashlib.sha256(dst.read(prefix + row['asset'])).hexdigest() == row['asset_sha256']
            assert hashlib.sha256(dst.read(row['contract'])).hexdigest() == row['contract_sha256']
            for f in row['preserved_assets']:
                assert hashlib.sha256(dst.read(prefix + f['path'])).hexdigest() == f['sha256']
        for n, p in overlay.items():
            assert hashlib.sha256(dst.read(n)).hexdigest() == sha(p), n
        assert len(dst.read('tools/modeling/viewer/node_modules/three/build/three.module.js')) > 100000
        entries = len(names)
    result = dict(date='2026-12-10', model_count=51, refrigerators=29, kimchi_refrigerators=22,
                  combined_51=dict(path=str(target), bytes=target.stat().st_size, sha256=sha(target), entries=entries, crc_test=True),
                  previous_combined_51_preserved=previous, unchanged_model_binary_files=preserved,
                  registry_asset_contract_and_preserved_asset_hashes_verified=True,
                  scoped_overlay_hashes_verified=True, browser_review=summary['browser_review'],
                  physical_installation='needs_verification', production_deployed=False, zip_local_only=True,
                  source_commit=subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=R, text=True).strip())
    (D / 'aggregate-package.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf8', newline='\n')
    print('ZIP_CRC_HASH_PASS', entries, preserved, result['combined_51']['sha256'], flush=True)


if __name__ == '__main__':
    main()
