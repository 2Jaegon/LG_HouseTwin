"""Portable per-model ZIPs of tracked current deliverables, real LFS payloads."""
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
import sys,json,subprocess,struct
sys.path.insert(0,str(Path(__file__).parent))
from selected_batch import R,QUEUE,read,write,sha
import hashlib
digest=lambda b:hashlib.sha256(b).hexdigest()
tracked=set(subprocess.check_output(['git','ls-files','-z'],cwd=R).decode('utf8').split('\0'))
allowed={'.md','.json','.f3d','.step','.blend','.glb','.pdf','.jpg','.png','.html','.svg','.mjs'}
three=R/'tools/modeling/viewer/node_modules/three';assert read(three/'package.json')['version']=='0.160.0'
common=[R/p for p in ['tools/modeling/serve_viewer.py','tools/modeling/viewer/selected.html','tools/modeling/viewer/selected-controller.mjs','tools/modeling/viewer/selected-installation.mjs']]
common += [three/p for p in ['package.json','LICENSE','build/three.module.js','examples/jsm/loaders/GLTFLoader.js','examples/jsm/controls/OrbitControls.js','examples/jsm/utils/BufferGeometryUtils.js','examples/jsm/environments/RoomEnvironment.js']]
priority=read(R/'docs/modeling/priority-20261202.json');summaries=[]
for item in QUEUE:
 sku=item['sku'];m=R/'models/lg/refrigerators'/sku;model=sku.split('.')[0]
 files=[p for folder in ['source/v2','web','metadata','integration','references','qa'] for p in (m/folder).rglob('*') if p.is_file() and p.relative_to(R).as_posix() in tracked and p.suffix.lower() in allowed and p.name!='package-manifest.json' and not any(t in ['baseline','cache','__pycache__'] for t in p.relative_to(m).parts)]
 files += common+[m/'README-KO.md'];files=sorted(set(files));rows=[]
 for p in files:
  b=p.read_bytes();assert not b.startswith(b'version https://git-lfs.github.com/spec/v1'),p
  if p.suffix=='.glb':assert b[:4]==b'glTF' and struct.unpack_from('<I',b,8)[0]==len(b),p
  rows.append(dict(path=p.relative_to(R).as_posix(),bytes=len(b),sha256=digest(b)))
 # The viewer intentionally reads items.slice(3). Supply only this available SKU.
 filtered=dict(priority,items=priority['items'][:3]+[item],packaged_selection=[sku],individual_package=True)
 queue_bytes=(json.dumps(filtered,ensure_ascii=False,indent=2)+'\n').encode('utf8');rows.append(dict(path='docs/modeling/priority-20261202.json',bytes=len(queue_bytes),sha256=digest(queue_bytes)))
 start=f'''{sku} 웹 개발자 전달본
먼저 models/lg/refrigerators/{sku}/README-KO.md와 integration/README-KO.md를 읽으세요.
편집 원본 F3D/STEP/BLEND, 실제 GLB, 공식 근거와 검수 기록을 포함합니다.
압축을 푼 루트에서: python tools/modeling/serve_viewer.py --port 8769
주소: http://127.0.0.1:8769/tools/modeling/viewer/selected.html?sku={sku}
Three.js0.160.0과 LICENSE를 포함하며 이 ZIP에는 해당 모델만 선택됩니다.
미확인 문별 각도/축/경로와 서랍 이동량은 시각화용 임시값입니다.
실제 옆장 개폐 간섭은 확인 필요이며 임시 애니메이션으로 설치 적합/불가를 판정하지 않습니다.
원본 baseline·중복 ZIP·자동 백업·캐시·개인 파일은 제외했습니다. 운영 배포 없음.
'''
 dest=R.parent/'output/lg-fridge-refined-20261202'/f'{model}-web-handoff.zip';dest.parent.mkdir(parents=True,exist_ok=True)
 with ZipFile(dest,'w',ZIP_DEFLATED,compresslevel=6) as z:
  for p in files:z.write(p,p.relative_to(R).as_posix())
  z.writestr('docs/modeling/priority-20261202.json',queue_bytes);z.writestr('START-HERE-KO.txt',start);z.writestr('PACKAGE-FILES.json',json.dumps(rows,indent=2)+'\n')
 with ZipFile(dest) as z:
  assert z.testzip() is None
  for row in rows:assert digest(z.read(row['path']))==row['sha256']
  assert len(json.loads(z.read('docs/modeling/priority-20261202.json'))['items'][3:])==1
 q=dict(sku=sku,package=dest.relative_to(R.parent).as_posix(),bytes=dest.stat().st_size,sha256=sha(dest),entries=len(rows)+2,all_entries_verified=True,three_revision=160,ZIP_committed_to_Git=False,files=rows)
 write(m/'qa/package-manifest.json',q);summaries.append({k:v for k,v in q.items() if k!='files'});print('ZIP_VERIFIED',sku,round(q['bytes']/1048576,2),flush=True)
write(R/'docs/modeling/selected-packages.json',dict(date='2026-12-02',individual_packages=summaries,package_count=len(summaries)))
