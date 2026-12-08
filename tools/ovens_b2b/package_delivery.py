"""Full22 delivery: verified r2 archives + reviewed two-SKU additions.
Original r2 ZIPs are immutable inputs. No full merged external catalog or user DB.
"""
from common import *
import zipfile,subprocess,shutil
def main():
 audit=json.loads((D/'final-audit.json').read_text('utf8'));assert audit['passed']
 layout=json.loads((D/'report-layout-tests.json').read_text('utf8'));pdf=D/'B2B-추가검수보고서.pdf';assert layout['visual_review_passed'] and layout['checked_pdf_sha256']==sha(pdf)
 for row in audit['records']:
  sku=row['sku'];assert row['glb_sha256']==sha(M/sku/'web'/(sku+'.glb'));assert row['source_sha256']==sha(M/sku/'source'/(sku+'.blend'))
 checkpoint=subprocess.check_output(['git','rev-parse','HEAD'],cwd=R,text=True).strip()
 out=R.parent/'output/lg-ovens-b2b-20261204';out.mkdir(parents=True,exist_ok=True)
 readme=f'''# HouseTwin LG 광파오븐22종 · B2B 추가2종 전달본

2026-12-04 / 로컬 브랜치 oven/b2b-20261204 / 기준 커밋 {checkpoint}

MZ385EBTAD → MZ941CLCATD 순서로 워밍드로어 포함 조합2종을 추가했다. 기존20종 자산은 재제작하지 않았다. 공개 공식 B2B 피드의7 SKU 중 기존5종을 제외한2종이다. 같은 G마켓 판매처(taeyoungg)의 검색 색인 구매 표시10건/2건은 작업 우선순위 근거이며, 실시간 수치·집계 기간·LG 전체 판매량은 미확인이다. selection.json에 한계를 기록했다.

이 ZIP은 기존20종을 포함한 통합22종 전달본이다. 웹ZIP에 GLB22개, 편집원본ZIP에 F3D11/STEP11/BLEND22개가 들어 있다. 추가분만 새 F3D/STEP/BLEND/GLB 각각2개이며, 상부 오븐부는 기존2개 원본을 재사용했다. 제조사 부품 공용화나 OEM CAD 인증이 아니다. 원본ZIP과 웹ZIP을 같은 새 폴더에 풀면 전체 수정·재내보내기를 이어갈 수 있다.

새2종 외관 자체검수 닫힘91/열림90. 정확 SKU 공식 사진과 설명서 도해 기준의 에이전트 평가다. 실물 정밀도/제3자 인증이 아니다. 새로운 전체 열림 사진 확보를 주장하지 않는다. 문90도·서랍200 mm는 미리보기이며 공식 축/최대각/축이동/문돌출/서랍인출량은 모두 미확인으로 유지한다. 공식 개폐 수치 확인0, 실물 설치 확정0이다. 표 깊이575와 설명서508+21 기준면 차이도 확인 필요다.

최신 UI 검수는 추가2종과 기존 대표3종(MLJ39HW/MZ941CLCAT/MZ3217BGS), 문·서랍 독립/인스턴스/높이/위치/회전/저장복원, 추가2종 전체주방2건·벽2건·하우니와 모바일이다. 기존20종의 이전UI검수 기록은 docs/ovens, 이번5종 회귀와 새2종 기록은 docs/ovens-b2b에 구분했다. 백엔드22종 범위별44건은 별도 임시DB 시험이다. 하우니는 설치 규칙 기반 상담이다.

## 로컬 실행

기존 냉장고·식기세척기가 연결된 housetwin-redesign 개발 체크아웃과 .venv-local이 필요하다. 기존 프로젝트 전체를 포함한 독립 운영 서버 배포본은 아니다.

```powershell
$env:HOUSETWIN_BASE = 'C:\\작업경로\\housetwin-redesign'
$env:HOUSETWIN_OVEN_INTEGRATION = 'integration/ovens-b2b'
$env:HOUSETWIN_OVEN_PORT = '4196'
$env:HOUSETWIN_OVEN_PROJECT = 'local-oven-b2b-qa'
$env:HOUSETWIN_OVEN_STORAGE = Join-Path (Get-Location) 'tmp/ovens-b2b-editor-data'
python -X utf8 tools/ovens/setup_editor.py
& "$env:HOUSETWIN_BASE\\.venv-local\\Scripts\\python.exe" -u -B tools/ovens/serve.py
```

접속: http://127.0.0.1:4196/#/c/local-oven-b2b-qa

setup은 현재 기존 파일을 읽고 전달본 integration/ovens-b2b/overlay만 만든다. 대상22키 delta만 병합하며 다른 카탈로그 키를 보존한다. 원래 코드·카탈로그·DB에 덮어쓰지 않는다. 코드 앵커가 맞지 않으면 중단한다. 저장은 전달본tmp 폴더에만 한다. 되돌리기는 해당 콘솔에서 Ctrl+C로4196 서버를 중지하면 된다.

## 원본과 검수

새 조합: models/lg/ovens/MZ385EBTAD, MZ941CLCATD. 새Fusion: models/lg/ovens/groups/OV10, OV11/source. Fusion은 기준 외곽·분리 파트 단계이며 최종 외관은 각 SKU의BLEND에서 수정한다. 기존20개BLEND의단위m는유지하고 새Fusion OBJ의mm만0.001로한번변환했다. GLB는m/+Y위/+Z앞/바닥중앙이며웹재축척은없다.

새 BLEND는 오븐 문과 WarmerDrawer를 별도 편집 파트·애니메이션으로 유지하고 사진 텍스처를 내부 포장했다. 직접 수정한 후 glTF2 Binary / +Y Up / Animation Actions로 내보낸다. 전체 재생성은 tools/ovens_b2b/fusion_build.py → blender_build.py를 사용하지만, 수동 수정 원본을 덮어쓸 수 있으므로 필요한 경우에만 별도 폴더에서 실행한다. prepare.py는 최초 근거·recipe 생성용이며 최종 상태를 재개할 때 무조건 다시 실행하지 않는다.

```powershell
python -X utf8 tools/ovens_b2b/test_contracts.py
& "$env:HOUSETWIN_BASE\\.venv-local\\Scripts\\python.exe" -u -B tools/ovens_b2b/test_backend.py
node tools/ovens_b2b/verify_glb.mjs
node tools/ovens_b2b/browser_qa.cjs
node tools/ovens_b2b/browser_drawer.cjs
node tools/ovens_b2b/browser_planner.cjs
```

검수 도구는 설치된 Edge와 기존 Three0.160.0, Playwright 경로를 사용한다. 실제 검수 환경 경로가 코드에 있으므로 다른 PC에서는 그 경로를 조정한다. 기존20종의 재생성·검수 방법은 docs/ovens/README-KO.md에 이전 전달 기록으로 남아 있다. 현재 통합 적용은 이 문서를 우선한다.

공식 원본 HTML·PDF는 로컬 조사 폴더에 보존하며 ZIP에 전체 재배포하지 않는다. source-availability.json의 URL·버전·해시와 비교 이미지·도해 발췌를 제공한다. 재조사가 필요하면 tools/ovens_b2b/collect.py로 공개 자료를 별도 수집하고 원본 해시·버전 차이를 다시 확인한다.

각 ZIP의 SHA256-MANIFEST.json, 외부 SHA256SUMS.txt와 delivery-tests.json으로 무결성과 추출 적용을 확인한다. 원래20종 ZIP은 변경하지 않았다. 이번 작업은 푸시·병합·운영 배포하지 않았다.
'''
 (D/'README-KO.md').write_text(readme,'utf8');(out/'README-KO.md').write_text(readme,'utf8')
 bases=R.parent/'output/lg-ovens-20261203-r2';receipts=[]
 hashes={'web':'185ca61d587b0927bd00fcc8933468be268722c36d8bd7192ac14190d9b9b9e8','editable':'1817dddc0cdd9229edb96f4289f73adf77a454ff7c2e160427ebce6cfd9acf24'}
 for kind in ['web','editable']:
  base=bases/f'LG-ovens-20-{kind}-20261203-r2.zip';assert sha(base)==hashes[kind]
  with zipfile.ZipFile(base) as z:
   names={n:None for n in z.namelist() if n!='SHA256-MANIFEST.json'};changes={}
   for folder in [R/'tools/ovens',R/'tools/ovens_b2b']:
    for p in folder.glob('*'):
     if p.is_file() and p.suffix in ['.py','.js','.cjs','.mjs']:changes[p.relative_to(R).as_posix()]=p
   for sku in ORDER:
    for p in (M/sku).rglob('*'):
     if not p.is_file() or p.suffix in ['.blend1','.blend2'] or 'references' in p.relative_to(M/sku).parts:continue
     native='source' in p.relative_to(M/sku).parts
     if kind=='web' and native and p.suffix=='.blend':continue
     if kind=='editable' and p.suffix=='.glb':continue
     changes[p.relative_to(R).as_posix()]=p
   for gid in ['OV10','OV11']:
    for p in (M/'groups'/gid).rglob('*'):
     if p.is_file() and not (kind=='web' and 'source' in p.relative_to(M/'groups'/gid).parts):changes[p.relative_to(R).as_posix()]=p
   for p in D.rglob('*'):
    rel=p.relative_to(D)
    if not p.is_file() or 'references' in rel.parts or 'failure' in p.name or p.name in ['packages.json','delivery-tests.json','editor.log','blender-build.log']:continue
    changes[p.relative_to(R).as_posix()]=p
   for p in (R/'integration/ovens-b2b').rglob('*'):
    if p.is_file() and 'overlay' not in p.parts:changes[p.relative_to(R).as_posix()]=p
   names.update(changes);dest=out/f'LG-ovens-22-{kind}-20261204.zip';manifest={}
   with zipfile.ZipFile(dest,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as target:
    for name in sorted(names):
     data=changes[name].read_bytes() if name in changes else z.read(name);assert not data.startswith(b'version https://git-lfs.github.com/spec/')
     target.writestr(name,data);manifest[name]={'sha256':hashlib.sha256(data).hexdigest(),'bytes':len(data)}
    data=readme.encode('utf8');target.writestr('README-KO.md',data);manifest['README-KO.md']={'sha256':hashlib.sha256(data).hexdigest(),'bytes':len(data)}
    target.writestr('SHA256-MANIFEST.json',json.dumps(manifest,ensure_ascii=False,indent=2))
   receipts.append({'file':str(dest),'sha256':sha(dest),'bytes':dest.stat().st_size,'manifest_files':len(manifest),'verified_base_archive_sha256':hashes[kind]})
 dump(D/'packages.json',receipts);shutil.copy2(pdf,out/pdf.name);(out/'SHA256SUMS.txt').write_text('\n'.join(r['sha256']+'  '+Path(r['file']).name for r in receipts)+'\n'+sha(pdf)+'  '+pdf.name+'\n','utf8');print(json.dumps(receipts,ensure_ascii=False))
if __name__=='__main__':main()
