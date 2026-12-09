"""Package verified source corrections while explicitly preserving pending browser QA."""
from pathlib import Path
import json,hashlib,zipfile,subprocess,re
R=Path(__file__).resolve().parents[3];M=R/'docs/modeling/motion-self-collision-20261208';D=M/'junction-v5-20261209';OLD=R/'docs/modeling/installation-20261204'
read=lambda p:json.loads(p.read_text('utf-8-sig'))
def sha(p):
 h=hashlib.sha256()
 with p.open('rb')as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
def write(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
def main():
 before=read(D/'before-aggregate-package.json');previous=before['combined_47'];old=Path(previous['path']);assert sha(old)==previous['sha256'];handoff=read(D/'handoff.json');assert handoff['actual_r160_current_asset_review_complete']is False;reg=read(OLD/'registry.json');selected=set(handoff['newly_revised_models']);overlay={}
 def add(p):
  assert p.is_file()
  with p.open('rb')as f:assert not f.read(100).startswith(b'version https://git-lfs.github.com/spec/'),str(p)
  overlay[p.relative_to(R).as_posix()]=p
 for folder in [OLD,M,R/'tools/modeling/installation',R/'docs/modeling/clearance-audit-20261208']:
  for p in folder.rglob('*'):
   if p.is_file()and '__pycache__'not in p.parts and p.name not in ['aggregate-package.json','sampled-door-body-progress.json']:add(p)
 for name in ['docs/modeling/progress.json','docs/modeling/NEXT.md']:add(R/name)
 for c in reg['models']:
  m=R/c['model_path']
  for name in ['metadata/delivery-manifest.json','metadata/motion-verification.json','qa/installation-layout.json']:add(m/name)
  if c['sku']not in selected:continue
  for name in ['parts-motion','motion-v5','motion-safety','installation-layout','site-requirements','clearance-coverage','inspection-contract','inspection-shapes','inspection-values','installation-policy']:add(m/'metadata'/(name+'.json'))
  for name in ['README.md','README-KO.md','integration/INSPECTION-KO.md']:
   if (m/name).exists():add(m/name)
  for p in (m/'integration').glob('*.mjs'):add(p)
  for f in read(m/'metadata/delivery-manifest.json')['final_files']:add(m/f['path'])
 out=R.parent/'output/lg-fridge-junctions-20261209';out.mkdir(parents=True,exist_ok=True);target=out/'LG-47-junction-v5-r160-pending-20261209.zip';assert not target.exists()
 start='''[WIP / r160 화면 재검수 대기 / 실제 설치 확인 필요]
냉장고27종 + 김치냉장고20종 =47종. G646GBB341/M876GBB582/P606GBB092의 v5 접합부 원본·GLB를 추가했다.
새 v5는 실제 BLEND/GLB 재열기, r160 Node 파일·제어·표면 검사까지 통과했으나 실제 브라우저 화면 검수는 미완료다.
내장 브라우저 WebGL 초기화 실패 후 Windows 브라우저 조작도 현재 URL 확인 불가로 자동 중단됐다. 이전 r160-live-review.json은 새3종 자산의 검수 통과로 사용하지 않는다.
최신 상태/근거: docs/modeling/motion-self-collision-20261208/junction-v5-20261209/DEVELOPER-HANDOFF.md 및 handoff.json.
이전 모든 모델 원본·GLB는 보존했다. 활성 파일은 docs/modeling/installation-20261204/registry.json의 asset/controller와 모델별 parts-motion.json을 함께 사용한다.
모두 압축 해제한 루트에서 python tools/modeling/installation/serve_review.py --port 8793 실행 후 http://127.0.0.1:8793/tools/modeling/installation/index.html 을 연다.
공식값 미확인 내부 치수·힌지/최대각·인출량은 추정/임시다. 실제 설치·옆장 간섭·전체 실물 경로는 확인 필요. 운영 배포/현장 승인/새 외관 정확도 채점은 하지 않았다.
'''
 with zipfile.ZipFile(old)as src,zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=6)as z:
  for n in src.namelist():
   if n in overlay or n in ['START-HERE-47.txt','INSTALLATION-47.json']:continue
   assert not n.startswith('/')and '..'not in Path(n).parts and not n.lower().endswith(('.zip','.blend1','.blend2','.pyc'))
   z.writestr(n,src.read(n))
  for n,p in sorted(overlay.items()):z.write(p,n)
  z.writestr('START-HERE-47.txt',start);z.writestr('INSTALLATION-47.json',json.dumps(dict(model_count=47,status='WIP_r160_current_three_assets_pending',pending_skus=sorted(selected),registry='docs/modeling/installation-20261204/registry.json',handoff='docs/modeling/motion-self-collision-20261208/junction-v5-20261209/handoff.json',physical_installation='needs_verification',production_deployed=False),ensure_ascii=False,indent=2))
 print('WIP_ZIP_WRITTEN',target.stat().st_size,flush=True);preserved=0
 with zipfile.ZipFile(old)as src,zipfile.ZipFile(target)as z:
  assert z.testzip()is None;names=set(z.namelist());assert len(names)==len(z.namelist());skus={n.split('/')[3]for n in names if n.startswith(('models/lg/refrigerators/','models/lg/kimchi-refrigerators/'))};assert skus=={c['sku']for c in reg['models']}
  for n in src.namelist():
   if re.search(r'/source/.*\.(blend|f3d|step)$|/web/.*\.glb$',n):assert hashlib.sha256(src.read(n)).digest()==hashlib.sha256(z.read(n)).digest(),n;preserved+=1
  for c in reg['models']:
   prefix=c['model_path']+'/';assert hashlib.sha256(z.read(prefix+c['asset'])).hexdigest()==c['asset_sha256'];assert hashlib.sha256(z.read(c['contract'])).hexdigest()==c['contract_sha256'];mf=json.loads(z.read(prefix+'metadata/delivery-manifest.json'));assert hashlib.sha256(z.read(prefix+'metadata/motion-verification.json')).hexdigest()==mf['motion_verification']['sha256'];assert c['controller']in names
   for f in c['preserved_assets']:assert hashlib.sha256(z.read(prefix+f['path'])).hexdigest()==f['sha256']
   if c['sku']in selected:assert mf['current_UI_QA']['status']=='pending'
  assert z.read('tools/modeling/viewer/node_modules/three/build/three.module.js');entries=len(names)
 result=dict(date='2026-12-09',model_count=47,status='WIP_r160_browser_QA_pending',combined_47=dict(path=str(target),bytes=target.stat().st_size,sha256=sha(target),entries=entries,crc_test=True),previous_verified_combined_47_preserved=previous,all_previous_model_binary_payloads_preserved=True,preserved_binary_entries=preserved,source_and_numeric_QA_complete_models=3,actual_r160_current_asset_review_complete=False,r160_pending_skus=sorted(selected),physical_installation='needs_verification',production_deployed=False,zip_local_only=True,implementation_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=R,text=True).strip())
 for p in [D/'aggregate-package.json',OLD/'aggregate-package.json',M/'aggregate-package.json']:write(p,result)
 print('WIP_PACKAGE_PASS',entries,preserved,result['combined_47']['sha256'],flush=True)
if __name__=='__main__':main()
