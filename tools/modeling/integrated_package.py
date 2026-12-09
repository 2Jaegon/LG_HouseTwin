"""Add four fully integrated models without replacing any previous47 binary."""
from pathlib import Path
import json,zipfile,hashlib,re,subprocess
R=Path(__file__).resolve().parents[2];D=R/'docs/modeling/integrated-panel-20261209'
read=lambda p:json.loads(p.read_text('utf-8-sig'))
def sha(p):
 h=hashlib.sha256()
 with p.open('rb')as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
def main():
 prior51=read(D/'aggregate-package.json') if (D/'aggregate-package.json').exists()else None
 previous=read(R/'docs/modeling/top-clearance-20261209/aggregate-package.json')['combined_47'];old=Path(previous['path']);assert sha(old)==previous['sha256'];reg=read(D/'registry-51.json');assert len(reg['models'])==51;overlay={}
 def add(p):
  assert p.is_file() and '__pycache__'not in p.parts and p.suffix not in ['.zip','.pyc','.blend1','.blend2'];assert not p.read_bytes()[:100].startswith(b'version https://git-lfs.github.com/spec/'),str(p);overlay[p.relative_to(R).as_posix()]=p
 paths=(R/'tmp/integrated-stage-paths.txt').read_text('utf8').splitlines()
 for p in paths:add(R/p)
 for p in D.rglob('*'):
  if p.is_file() and p.name!='aggregate-package.json':add(p)
 for p in [R/'tools/modeling/integrated_package.py',R/'tools/modeling/integrated_verify_remote.py',R/'tools/modeling/installation/verify_integrated_site.mjs',R/'tools/modeling/integrated_finalize_browser.py']:add(p)
 out=R.parent/'output/lg-fridge-integrated-panel-20261209';out.mkdir(parents=True,exist_ok=True);target=out/'LG-51-integrated-panel-r160-ui-review-20261209-r2.zip';assert not target.exists(),'Keep previous ZIPs; choose another revision filename'
 start='''[51종 통합: 기존 냉장고27+김치냉장고20 + 가구도어 부착형 냉장고2+김치냉장고2]
기존47종의 모든 원본/GLB 바이너리를 보존했다. 추가는 M272PR34BL/BR 및 RSK221JVPL/PR이다.
실제 F3D·STEP·BLEND 및 닫힘/열림/가동 GLB, 별도 가구패널 예시 GLB가 들어 있다. 최신51종 레지스트리는 신규 설치 유형 누락을 수정한 버전이다.
실제 Edge/r160에서51/51 개별 제어·복귀·회전·복제를 검사했고, 시각화 인출 제한0종이다. actual-browser와 live-browser-summary.json 참조. 전 모델 외관90점/실물 전체 경로/현장 적합 인증은 아니다.
정확한 사용 경로: docs/modeling/integrated-panel-20261209/DEVELOPER-HANDOFF.md 및 registry-51.json.
기본47 레지스트리는 그대로 유지했다. 전체51은 아래 catalog 쿼리를 사용한다.
전체 압축 해제 루트에서 python tools/modeling/installation/serve_review.py --port 8797 실행 후
http://127.0.0.1:8797/tools/modeling/installation/index.html?catalog=integrated51&sku=M272PR34BL 을 연다.
새4종은 개별 방열 값/후면 배치 기준 미확인으로 자동 배치 보류다. 공식 전용 개구부와 환기 샤프트를 방열 이격으로 치환하지 않는다.
115도는 공식 도해 자세이며 최대각/중간 경로 인증이 아니다. 고객 가구패널 예시는 본체 규격/바닥 기준에 합산하지 않는다.
현재 문-가구장 겹침 경고는 현재 렌더 자세만 검사하며 실제 설치 적합/불가 판정 근거가 아니다.
기존3종 현 v5도 실제 브라우저 자동 동작 검사에 포함됐다. 수동 외관 사례는M876/M272좌/RSK우이며 나머지는Cycles 대조와 자동 렌더 동작 검사 범위다. 운영 배포하지 않았다.
'''
 with zipfile.ZipFile(old)as src,zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=6)as z:
  for n in src.namelist():
   if n in overlay or n in ['START-HERE.txt','START-HERE-47.txt','START-HERE-51.txt']:continue
   assert not n.startswith('/') and '..'not in Path(n).parts and not n.lower().endswith(('.zip','.blend1','.blend2','.pyc'));z.writestr(n,src.read(n))
  for n,p in sorted(overlay.items()):z.write(p,n)
  z.writestr('START-HERE.txt',start);z.writestr('START-HERE-47.txt','이 파일은 기존47종 호환 범위를 가리킵니다. 최신 통합51종은 START-HERE.txt 또는 START-HERE-51.txt 및 integrated-panel-20261209/registry-51.json을 따르세요.');z.writestr('START-HERE-51.txt',start);z.writestr('INSTALLATION-51.json',json.dumps(dict(model_count=51,refrigerators=29,kimchi_refrigerators=22,registry='docs/modeling/integrated-panel-20261209/registry-51.json',status='actual_r160_runtime_passed_physical_installation_unverified',physical_installation='needs_verification',production_deployed=False),ensure_ascii=False,indent=2))
 print('ZIP51_WRITTEN',target.stat().st_size,flush=True);preserved=0
 with zipfile.ZipFile(old)as src,zipfile.ZipFile(target)as z:
  assert z.testzip()is None;names=set(z.namelist());assert len(names)==len(z.namelist());skus={n.split('/')[3]for n in names if n.startswith(('models/lg/refrigerators/','models/lg/kimchi-refrigerators/'))};assert skus=={c['sku']for c in reg['models']}
  for n in src.namelist():
   if re.search(r'/source/.*\.(blend|f3d|step)$|/web/.*\.glb$',n):assert hashlib.sha256(src.read(n)).digest()==hashlib.sha256(z.read(n)).digest(),n;preserved+=1
  for c in reg['models']:
   prefix=c['model_path']+'/';assert hashlib.sha256(z.read(prefix+c['asset'])).hexdigest()==c['asset_sha256'];assert hashlib.sha256(z.read(c['contract'])).hexdigest()==c['contract_sha256']
   for f in c['preserved_assets']:assert hashlib.sha256(z.read(prefix+f['path'])).hexdigest()==f['sha256']
  assert len(z.read('tools/modeling/viewer/node_modules/three/build/three.module.js'))>100000;entries=len(names)
 result=dict(date='2026-12-09',model_count=51,refrigerators=29,kimchi_refrigerators=22,status='actual_r160_runtime_passed_physical_installation_unverified',combined_51=dict(path=str(target),bytes=target.stat().st_size,sha256=sha(target),entries=entries,crc_test=True),previous_combined_47_preserved=previous,previous_model_binary_files_preserved=preserved,new_model_binary_files=32,all_51_registry_asset_contract_and_preserved_asset_hashes_verified=True,actual_browser_QA='runtime_passed_51_manual_visual_subset',physical_installation='needs_verification',production_deployed=False,zip_local_only=True,superseded_first_51=prior51.get('combined_51')if prior51 else None,implementation_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=R,text=True).strip())
 (D/'aggregate-package.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n');print('ZIP51_CRC_HASH_PASS',entries,preserved,result['combined_51']['sha256'],flush=True)
if __name__=='__main__':main()
