"""Overlay installation and runtime contact-guard updates; preserve previous ZIPs."""
from pathlib import Path
import hashlib,json,zipfile,subprocess,re
R=Path(__file__).resolve().parents[3];D=R/'docs/modeling/installation-20261204';M=R/'docs/modeling/motion-self-collision-20261208';V=M/'geometry-v4';C=R/'docs/modeling/clearance-audit-20261208';OUT=R.parent/'output/lg-fridge-motion-guard-20261208'
read=lambda p:json.loads(p.read_text('utf-8-sig'))
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
def real(p):
 assert p.is_file() and p.stat().st_size>0,p
 with p.open('rb') as f:assert not f.read(100).startswith(b'version https://git-lfs.github.com/spec/'),p
def package():
 baseline=read(D/'baseline.json')['previous_package']['combined_47'];old=Path(baseline['path']);assert sha(old)==baseline['sha256']
 registry=read(D/'registry.json');handoff=read(D/'handoff.json');motion=read(M/'handoff.json');live=read(D/'r160-live-review.json');assert not handoff['remaining_implementation_WIP'] and len(live['review'])==47
 assert motion['actual_r160_models_passed']==47 and all(x.get('drawer_contact_guard')=='drawer-contact-20261208-v1' for x in live['review'])
 verification=read(V/'handoff.json');assert verification['verification_run_complete'] and verification['verification_complete'] is False
 overlay={}
 def add(p):real(p);overlay[p.relative_to(R).as_posix()]=p
 for folder in [D,M,C,R/'tools/modeling/installation']:
  for p in folder.rglob('*'):
   if p.is_file() and '__pycache__' not in p.parts and p.name!='aggregate-package.json':add(p)
 for name in ['docs/modeling/progress.json','docs/modeling/NEXT.md','tools/modeling/viewer/inspection.html','tools/modeling/kimchi/viewer/index.html']:add(R/name)
 for c in registry['models']:
  m=R/c['model_path']
  for name in ['metadata/installation-layout.json','metadata/site-requirements.json','metadata/motion-safety.json','metadata/motion-verification.json','metadata/clearance-coverage.json','metadata/delivery-manifest.json','qa/installation-layout.json','qa/motion-self-collision.json','README.md']:add(m/name)
  for name in ['README-KO.md','integration/INSPECTION-KO.md']:
   if (m/name).is_file():add(m/name)
  for p in (m/'integration').glob('*.mjs'):add(p)
  for item in read(m/'metadata/delivery-manifest.json').get('final_files',[])+c['preserved_assets']:
   if '/v4' in item['path'] or ('-v4' in item['path'] and item['path'].endswith('.glb')):add(m/item['path'])
  for name in ['metadata/motion-v4.json','metadata/parts-motion.json','metadata/inspection-contract.json','metadata/inspection-shapes.json','metadata/inspection-values.json','metadata/installation-policy.json']:
   if (m/name).is_file():add(m/name)
  for p in (m/'references/installation-20261204').rglob('*'):
   if p.is_file():add(p)
 OUT.mkdir(parents=True,exist_ok=True);target=OUT/'LG-fridges-and-kimchi-47-preview-motion-v4-20261208.zip'
 assert not target.exists(),'Preserve an existing delivery ZIP; choose a new revision filename.'
 assert target.resolve()!=old.resolve()
 counts=handoff['type_counts'];start='LG 냉장고27종 + 김치냉장고20종 = 47종. 2026-12-08 문·서랍 접촉 제한 및 설치 판정 v2 전달본.\n\n모두 압축 해제하고 루트에서 python -m http.server 8781 --bind 127.0.0.1 실행 후 http://127.0.0.1:8781/tools/modeling/installation/index.html 을 여세요.\n현재 설치 기준/개발자 전달: docs/modeling/installation-20261204/DEVELOPER-HANDOFF.md 및 site-assessment-v2/DEVELOPER-HANDOFF.md, 모델별 metadata/installation-layout.json·site-requirements.json.\n'+f'일반{counts["freestanding"]}, 키친핏 계열{counts["kitchen_fit"]}, 타입 미확인{counts["unknown"]}. 가구도어 부착형 완전 빌트인으로 확인된 모델{counts["fully_integrated"]}.\n'+'문·서랍 제어는 tools/modeling/installation/rig-adapter.mjs를 반드시 경유합니다. 원본 GLB 클립이나 native 제어의 동시 최대 재생은 접촉 제한을 우회합니다. docs/modeling/motion-self-collision-20261208/DEVELOPER-HANDOFF.md와 metadata/motion-safety.json을 확인하세요.\n접촉 제한은 현재 모형의 표면 교차를 막는 소프트웨어 보완입니다. 사진 기반으로 원본 문 애니메이션을 보완한 시각화이며 실제 제품 최대 인출량·힌지 정확도는 미확인입니다. 47종 모두 현재 설정된 표시 인출량에 도달하나 공식 전 인출량·실물 형상·힌지 검증은 남아 있습니다.\n공간 충족/추가 작업 필요/현재 조건 불가/확인 필요를 항목별로 반환합니다. 공사 허용만으로 통과하지 않습니다. 미확인 환기·급수·다리·실물 전체 경로·현장 설비는 확인 필요입니다.\n기존 F3D/STEP/BLEND와 GLB는 보존하며, 이번14종을 포함한 누적20종의 새 source/v4* BLEND·*-v4*.glb·motion-v4-controller를 함께 포함합니다. 외형 규격은 보존했고 문 위치·회전 클립을 보완했습니다. P606 최신은 v4r2이며 네 측벽 라이너만 표시용1mm 분리했습니다. 기존 v4/v4r1도 보존하고 활성 파일은 registry를 따릅니다. 경로는 사진을 따른 시각화 추정이며 실물 경첩 법칙이 아닙니다. 운영 배포·현장 설치 승인·외관 정확도 재검증은 아닙니다.\n'
 with zipfile.ZipFile(old) as src,zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as dst:
  start='[47종 설정 표시 인출 도달 / 실물 기구학·설치 미확인]\n이 ZIP은 공식·임시값을 구분하고 이전 원본과 검수 결과를 보존한 검토용 전달본입니다. 47종 전체가 실물처럼 최대 인출된다는 의미가 아닙니다. docs/modeling/motion-self-collision-20261208/geometry-v4/DEVELOPER-HANDOFF.md와 모델별 metadata/motion-verification.json을 먼저 읽으세요.\n설치 이격 감사: docs/modeling/clearance-audit-20261208/README-KO.md 및 model-clearances.csv. 후면·좌·우 47종, 상부37종의 기본 프로필 수치 등록. 상부10종과 실제 개폐·환기·조합·현장 조건은 확인 필요입니다.\n검수 서버는 python tools/modeling/installation/serve_review.py --port 8787 로 실행하면 이전 규칙 캐시를 사용하지 않습니다.\n\n'+start
  for n in src.namelist():
   if n in overlay or n=='START-HERE-47.txt':continue
   assert not any(x in n for x in ['Z403MEEF53','.git/','__pycache__','node_modules/.cache']) and not n.lower().endswith(('.zip','.blend1','.blend2','.pyc')),n
   dst.writestr(n,src.read(n))
  for n,p in sorted(overlay.items()):dst.write(p,n)
  dst.writestr('START-HERE-47.txt',start)
  # Self-contained payload index excludes the external archive hash to avoid recursion.
  dst.writestr('INSTALLATION-47.json',json.dumps({'model_count':47,'registry':'docs/modeling/installation-20261204/registry.json','viewer':'tools/modeling/installation/index.html','motion_safety':'docs/modeling/motion-self-collision-20261208/handoff.json','physical_installation':'needs_verification','type_counts':handoff['type_counts']},ensure_ascii=False,indent=2))
 print('ZIP_WRITTEN',target.stat().st_size,flush=True)
 preserved=0
 with zipfile.ZipFile(old) as src,zipfile.ZipFile(target) as z:
  assert z.testzip() is None
  names=set(z.namelist());assert len(names)==len(z.namelist()),'Duplicate entries'
  skus={n.split('/')[3] for n in names if n.startswith(('models/lg/refrigerators/','models/lg/kimchi-refrigerators/'))};assert skus=={c['sku'] for c in registry['models']}
  for n in src.namelist():
   if re.search(r'/source/.*\.(f3d|step|blend)$|/web/.*\.glb$',n):
    assert hashlib.sha256(src.read(n)).digest()==hashlib.sha256(z.read(n)).digest(),n;preserved+=1
  for c in registry['models']:
   pre=c['model_path']+'/';assert z.read(pre+c['asset'])[:4]==b'glTF'
   assert hashlib.sha256(z.read(pre+c['asset'])).hexdigest()==c['asset_sha256']
   assert hashlib.sha256(z.read(c['contract'])).hexdigest()==c['contract_sha256']
   manifest=json.loads(z.read(pre+'metadata/delivery-manifest.json'));assert manifest['installation_layout']['contract']['sha256']==c['contract_sha256']
   assert hashlib.sha256(z.read(pre+'metadata/motion-safety.json')).hexdigest()==manifest['motion_safety']['sha256']
   assert hashlib.sha256(z.read(pre+'metadata/motion-verification.json')).hexdigest()==manifest['motion_verification']['sha256']
   assert hashlib.sha256(z.read(pre+'metadata/clearance-coverage.json')).hexdigest()==manifest['clearance_coverage']['sha256']
   assert json.loads(z.read(pre+'metadata/motion-verification.json'))['verification_complete'] is False
   assert json.loads(z.read(pre+'qa/motion-self-collision.json'))['guarded_crossings']==[]
   assert hashlib.sha256(z.read(pre+'metadata/site-requirements.json')).hexdigest()==manifest['installation_layout']['site_requirements']['sha256']
   for item in c['preserved_assets']:assert hashlib.sha256(z.read(pre+item['path'])).hexdigest()==item['sha256']
   assert c['controller'] in names
  for c in registry['models']:
   contract=json.loads(z.read(c['contract']))
   for profile in contract['profiles']:
    for s in profile['sources']:
     for key in ['file','render']:
      if s.get(key):assert s[key] in names,(c['sku'],key,s[key])
   def verify_sources(value):
    if isinstance(value,dict):
     for key,item in value.items():
      if key in ['file','render'] and isinstance(item,str) and item.startswith(('models/','docs/')):assert item in names,(c['sku'],key,item)
      verify_sources(item)
    elif isinstance(value,list):
     for item in value:verify_sources(item)
   verify_sources(contract.get('site_requirements',{}))
  for f,h in handoff['runtime_sha256'].items():assert hashlib.sha256(z.read('tools/modeling/installation/'+f)).hexdigest()==h
  for f,h in motion['module_sha256'].items():assert hashlib.sha256(z.read('tools/modeling/installation/'+f)).hexdigest()==h
  assert z.read('tools/modeling/viewer/node_modules/three/build/three.module.js')
  entries=len(names)
 result={'date':'2026-12-08','model_count':47,'type_counts':handoff['type_counts'],'combined_47':{'path':str(target),'bytes':target.stat().st_size,'sha256':sha(target),'entries':entries,'crc_test':True},
  'baseline_package_preserved':baseline,'all_previous_source_and_GLB_payloads_preserved':True,'preserved_binary_entries':preserved,'overlay_files':len(overlay),
  'actual_r160_runtime_controls_checked':47,'modeling_verification_complete':False,'configured_full_extension_blocked_models':verification['configured_full_extension_blocked_models'],'physical_kinematics_verified_models':0,'newly_revised_models':verification['newly_revised_models'],'additional_body_contact_review':verification['additional_body_contact_review'],'source_motion_modified_models':verification['source_motion_modified_models'],'geometry_WIP':verification['next_required_evidence'],'motion_guard':'drawer-contact-20261208-v1','real_full_drawer_extraction_and_hinge_kinematics':'needs_verification','physical_installation':'needs_verification','production_deployed':False,'zip_local_only':True,
  'implementation_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=R,text=True).strip(),
  'clearance_audit':{'manifest':'docs/modeling/clearance-audit-20261208/handoff.json','registered_default_gap_counts':read(C/'handoff.json')['registered_default_gap_counts'],'all_installation_clearances_verified':False},
  'excluded':['unselected Z403 WIP','handoff input ZIPs','automatic backups','unrelated project changes','credentials','caches']}
 with (D/'aggregate-package.json').open('w',encoding='utf8',newline='\n') as f:f.write(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
 with (M/'aggregate-package.json').open('w',encoding='utf8',newline='\n') as f:f.write(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
 with (V/'aggregate-package.json').open('w',encoding='utf8',newline='\n') as f:f.write(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
 print('PACKAGE_PASS',entries,preserved,result['combined_47']['sha256'],flush=True)
if __name__=='__main__':package()
