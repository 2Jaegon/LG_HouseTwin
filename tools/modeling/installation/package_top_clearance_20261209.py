"""Refresh all47 models while retaining the explicit pending r160 UI status."""
from pathlib import Path
import json,zipfile,hashlib,re,subprocess
R=Path(__file__).resolve().parents[3];D=R/'docs/modeling/top-clearance-20261209';OLD=R/'docs/modeling/installation-20261204';M=R/'docs/modeling/motion-self-collision-20261208';C=R/'docs/modeling/clearance-audit-20261208'
read=lambda p:json.loads(p.read_text('utf-8-sig'))
def sha(p):
 h=hashlib.sha256()
 with p.open('rb')as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
def main():
 before_path=D/'before-aggregate-package.json'
 if not before_path.exists():before_path.write_bytes((OLD/'aggregate-package.json').read_bytes())
 previous=read(before_path)['combined_47'];old=Path(previous['path']);assert sha(old)==previous['sha256'];reg=read(OLD/'registry.json');handoff=read(D/'handoff.json');assert handoff['top_known_models']==40 and handoff['top_unknown_models']==7 and not handoff['actual_r160_current_three_asset_review_complete'];overlay={}
 def add(p):
  assert p.is_file()
  with p.open('rb')as f:assert not f.read(100).startswith(b'version https://git-lfs.github.com/spec/'),str(p)
  overlay[p.relative_to(R).as_posix()]=p
 for folder in [D,OLD,C,R/'tools/modeling/installation']:
  for p in folder.rglob('*'):
   if p.is_file()and '__pycache__'not in p.parts and p.name!='aggregate-package.json':add(p)
 for name in ['.gitattributes','docs/modeling/progress.json','docs/modeling/NEXT.md','docs/modeling/motion-self-collision-20261208/junction-v5-20261209/handoff.json']:add(R/name)
 for c in reg['models']:
  m=R/c['model_path']
  for name in ['metadata/installation-layout.json','metadata/clearance-coverage.json','metadata/delivery-manifest.json','metadata/motion-verification.json','qa/installation-layout.json']:add(m/name)
  if(m/'metadata/top-clearance-review.json').exists():add(m/'metadata/top-clearance-review.json')
 out=R.parent/'output/lg-fridge-top-clearance-20261209';out.mkdir(parents=True,exist_ok=True);target=out/'LG-47-top-clearance-40-r160-pending-20261209.zip';assert not target.exists()
 start='''[47종 통합 전달본 / 상단40종 등록·7종 확인 필요 / r160 화면 검수 WIP]
냉장고27종 + 김치냉장고20종을 모두 포함하며 이전 모델 원본·GLB를 보존했다.
B053S14/B053W14/B103S14는 정확 지원 연결 MFL69140220 설명서17쪽의 상단100mm 일반 냉각 권고를 추가했다.
A202S/A202W/K135LW123/K220S111/K225MB131/Z135MEE123/Z225MEE151은 검토한 공식 자료에서 상단 방열 숫자를 찾지 못해 null/확인 필요를 유지했다.
상단40종 등록은 모든 설치 조건 승인이라는 뜻이 아니다. 개폐 전 경로·흡배기·현장 적합은 확인 필요다.
G646GBB341/M876GBB582/P606GBB092의 v5 원본·GLB는 지난 전달본과 같으며, 실제 r160 화면 검수는 WebGL 초기화 실패로 미완료다. 새 상단100mm 규칙3종의 화면 확인도 대기다.
최신 인계: docs/modeling/top-clearance-20261209/DEVELOPER-HANDOFF.md 및 handoff.json.
활성 경로/해시/제어기는 docs/modeling/installation-20261204/registry.json을 따른다. 과거 UI 기록을 새 자산·새 규칙의 통과로 쓰지 않는다.
전체 압축을 해제한 루트에서 python tools/modeling/installation/serve_review.py --port 8797 실행 후 http://127.0.0.1:8797/tools/modeling/installation/index.html 을 연다.
운영 배포/실제 현장 승인/새 외관 정확도 채점은 하지 않았다. 공식 미확인 동작·치수는 임시 표시를 유지한다.
'''
 with zipfile.ZipFile(old)as src,zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=6)as z:
  for n in src.namelist():
   if n in overlay or n in ['START-HERE-47.txt','INSTALLATION-47.json']:continue
   assert not n.startswith('/')and '..'not in Path(n).parts and not n.lower().endswith(('.zip','.blend1','.blend2','.pyc'))
   z.writestr(n,src.read(n))
  for n,p in sorted(overlay.items()):z.write(p,n)
  z.writestr('START-HERE-47.txt',start);z.writestr('INSTALLATION-47.json',json.dumps(dict(model_count=47,top_registered=40,top_unknown=7,status='WIP_r160_current_three_assets_and_three_layout_UI_pending',handoff='docs/modeling/top-clearance-20261209/handoff.json',registry='docs/modeling/installation-20261204/registry.json',physical_installation='needs_verification',production_deployed=False),ensure_ascii=False,indent=2))
 print('TOP_ZIP_WRITTEN',target.stat().st_size,flush=True);preserved=0
 with zipfile.ZipFile(old)as src,zipfile.ZipFile(target)as z:
  assert z.testzip()is None;names=set(z.namelist());assert len(names)==len(z.namelist());skus={n.split('/')[3]for n in names if n.startswith(('models/lg/refrigerators/','models/lg/kimchi-refrigerators/'))};assert skus=={c['sku']for c in reg['models']}
  for n in src.namelist():
   if re.search(r'/source/.*\.(blend|f3d|step)$|/web/.*\.glb$',n):assert hashlib.sha256(src.read(n)).digest()==hashlib.sha256(z.read(n)).digest(),n;preserved+=1
  for c in reg['models']:
   prefix=c['model_path']+'/';assert hashlib.sha256(z.read(prefix+c['asset'])).hexdigest()==c['asset_sha256'];assert hashlib.sha256(z.read(c['contract'])).hexdigest()==c['contract_sha256'];mf=json.loads(z.read(prefix+'metadata/delivery-manifest.json'));assert mf['installation_layout']['contract']['sha256']==c['contract_sha256'];assert hashlib.sha256(z.read(prefix+'metadata/motion-verification.json')).hexdigest()==mf['motion_verification']['sha256']
   for f in c['preserved_assets']:assert hashlib.sha256(z.read(prefix+f['path'])).hexdigest()==f['sha256']
   top=mf.get('top_clearance_review')
   if top:assert hashlib.sha256(z.read(prefix+top['path'])).hexdigest()==top['sha256']
  assert z.read('tools/modeling/viewer/node_modules/three/build/three.module.js');entries=len(names)
 result=dict(date='2026-12-09',model_count=47,status='WIP_r160_browser_QA_pending',top_registered_models=40,top_unknown_models=7,top_unknown_skus=handoff['top_unknown_skus'],combined_47=dict(path=str(target),bytes=target.stat().st_size,sha256=sha(target),entries=entries,crc_test=True),previous_combined_47_preserved=previous,all_previous_model_binary_payloads_preserved=True,preserved_binary_entries=preserved,all_47_active_GLBs_unchanged=True,actual_r160_current_asset_review_complete=False,r160_pending_skus=handoff['r160_geometry_pending_skus'],r160_layout_UI_pending_skus=handoff['r160_new_layout_UI_pending_skus'],physical_installation='needs_verification',production_deployed=False,zip_local_only=True,implementation_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=R,text=True).strip())
 for p in [D/'aggregate-package.json',OLD/'aggregate-package.json',M/'aggregate-package.json']:p.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
 print('TOP_PACKAGE_PASS',entries,preserved,result['combined_47']['sha256'],flush=True)
if __name__=='__main__':main()
