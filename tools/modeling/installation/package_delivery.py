"""Overlay installation-only updates onto the validated 47-model archive."""
from pathlib import Path
import hashlib,json,zipfile,subprocess,re
R=Path(__file__).resolve().parents[3];D=R/'docs/modeling/installation-20261204';OUT=R.parent/'output/lg-installation-47-20261204'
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
 registry=read(D/'registry.json');handoff=read(D/'handoff.json');live=read(D/'r160-live-review.json');assert not handoff['remaining_implementation_WIP'] and len(live['review'])==47
 overlay={}
 def add(p):real(p);overlay[p.relative_to(R).as_posix()]=p
 for folder in [D,R/'tools/modeling/installation']:
  for p in folder.rglob('*'):
   if p.is_file() and '__pycache__' not in p.parts and p.name!='aggregate-package.json':add(p)
 for name in ['docs/modeling/progress.json','docs/modeling/NEXT.md','tools/modeling/viewer/inspection.html','tools/modeling/kimchi/viewer/index.html']:add(R/name)
 for c in registry['models']:
  m=R/c['model_path']
  for name in ['metadata/installation-layout.json','metadata/site-requirements.json','metadata/delivery-manifest.json','qa/installation-layout.json','README.md']:add(m/name)
  for p in (m/'references/installation-20261204').rglob('*'):
   if p.is_file():add(p)
 OUT.mkdir(parents=True,exist_ok=True);target=OUT/'LG-fridges-and-kimchi-47-installation-v2-20261204.zip'
 assert target.resolve()!=old.resolve()
 counts=handoff['type_counts'];start='LG 냉장고27종 + 김치냉장고20종 = 47종. 2026-12-04 설치 판정 v2 전달본.\n\n모두 압축 해제하고 루트에서 python -m http.server 8781 --bind 127.0.0.1 실행 후 http://127.0.0.1:8781/tools/modeling/installation/index.html 을 여세요.\n현재 설치 기준/개발자 전달: docs/modeling/installation-20261204/DEVELOPER-HANDOFF.md 및 site-assessment-v2/DEVELOPER-HANDOFF.md, 모델별 metadata/installation-layout.json·site-requirements.json.\n'+f'일반{counts["freestanding"]}, 키친핏 계열{counts["kitchen_fit"]}, 타입 미확인{counts["unknown"]}. 가구도어 부착형 완전 빌트인으로 확인된 모델{counts["fully_integrated"]}.\n'+'공간 충족/추가 작업 필요/현재 조건 불가/확인 필요를 항목별로 반환합니다. 공사 허용만으로 통과하지 않습니다. 미확인 환기·급수·다리·실물 전체 경로·현장 설비는 확인 필요입니다.\n기존 F3D/STEP/BLEND와 GLB는 그대로 포함합니다. 운영 배포·현장 설치 승인·외관 정확도 재검증은 아닙니다.\n'
 with zipfile.ZipFile(old) as src,zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as dst:
  for n in src.namelist():
   if n in overlay or n=='START-HERE-47.txt':continue
   assert not any(x in n for x in ['Z403MEEF53','.git/','__pycache__','node_modules/.cache']) and not n.lower().endswith(('.zip','.blend1','.blend2','.pyc')),n
   dst.writestr(n,src.read(n))
  for n,p in sorted(overlay.items()):dst.write(p,n)
  dst.writestr('START-HERE-47.txt',start)
  # Self-contained payload index excludes the external archive hash to avoid recursion.
  dst.writestr('INSTALLATION-47.json',json.dumps({'model_count':47,'registry':'docs/modeling/installation-20261204/registry.json','viewer':'tools/modeling/installation/index.html','physical_installation':'needs_verification','type_counts':handoff['type_counts']},ensure_ascii=False,indent=2))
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
  assert z.read('tools/modeling/viewer/node_modules/three/build/three.module.js')
  entries=len(names)
 result={'date':'2026-12-04','model_count':47,'type_counts':handoff['type_counts'],'combined_47':{'path':str(target),'bytes':target.stat().st_size,'sha256':sha(target),'entries':entries,'crc_test':True},
  'baseline_package_preserved':baseline,'all_previous_source_and_GLB_payloads_preserved':True,'preserved_binary_entries':preserved,'overlay_files':len(overlay),
  'actual_r160_models_passed':47,'implementation_WIP':[],'physical_installation':'needs_verification','production_deployed':False,'zip_local_only':True,
  'implementation_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=R,text=True).strip(),
  'excluded':['unselected Z403 WIP','handoff input ZIPs','automatic backups','unrelated project changes','credentials','caches']}
 with (D/'aggregate-package.json').open('w',encoding='utf8',newline='\n') as f:f.write(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
 print('PACKAGE_PASS',entries,preserved,result['combined_47']['sha256'],flush=True)
if __name__=='__main__':package()
