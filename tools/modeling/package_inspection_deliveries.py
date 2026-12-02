"""Current27 handoffs, portable r160 inspector, no baselines/caches/legacy source duplicates."""
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
import json,hashlib,subprocess,struct,sys,shutil
from inspection_intake import R,read,write,sha
items=read(R/'docs/modeling/inspection-models.json')['models'];tracked=set(subprocess.check_output(['git','ls-files','-z'],cwd=R).decode('utf8').split('\0'));DEST=R.parent/'output/lg-fridge-refined-20261202/inspection-v1';DEST.mkdir(exist_ok=True,parents=True)
digest=lambda b:hashlib.sha256(b).hexdigest();aggregate_only='--aggregate-only' in sys.argv
allowed={'.md','.json','.f3d','.step','.blend','.glb','.pdf','.jpg','.png','.html','.svg','.mjs'}
common=[R/p for p in ['tools/modeling/serve_viewer.py','tools/modeling/viewer/inspection.html','tools/modeling/viewer/inspection-adapter.mjs','tools/modeling/viewer/inspection-engine.mjs','docs/modeling/space-input.schema.json','docs/modeling/space-input-example.json','docs/modeling/space-input-topics.json','docs/modeling/inspection-twelve-cases.json']]
three=R/'tools/modeling/viewer/node_modules/three';assert read(three/'package.json')['version']=='0.160.0';common += [three/p for p in ['package.json','LICENSE','build/three.module.js','examples/jsm/loaders/GLTFLoader.js','examples/jsm/controls/OrbitControls.js','examples/jsm/utils/BufferGeometryUtils.js','examples/jsm/environments/RoomEnvironment.js']]
common += [p for p in (R/'docs/modeling/inspection-references').iterdir() if p.is_file() and p.relative_to(R).as_posix() in tracked]
def model_files(item):
 m=R/'models/lg/refrigerators'/item['sku'];manifest=read(m/'metadata/delivery-manifest.json');files=[m/x['path'] for x in manifest['final_files']];files += [m/'source/v3/README-KO.md',m/'README-KO.md',m/'integration/INSPECTION-KO.md'];files += list((m/'integration').glob('*.mjs'))
 for folder in ['metadata','references','qa']:
  files += [p for p in (m/folder).rglob('*') if p.is_file() and p.suffix.lower() in allowed and p.relative_to(R).as_posix() in tracked and p.name!='package-manifest.json' and not any(x in ['cache','__pycache__','baseline'] for x in p.relative_to(m).parts)]
 return sorted(set(files))
def make(dest,files,extras):
 rows=[];payload=[]
 for p in sorted(set(files)):
  b=p.read_bytes();assert not b.startswith(b'version https://git-lfs.github.com/spec/v1'),p
  if p.suffix=='.glb':assert b[:4]==b'glTF' and struct.unpack_from('<I',b,8)[0]==len(b),p
  rel=p.relative_to(R).as_posix();rows.append(dict(path=rel,bytes=len(b),sha256=digest(b)));payload.append((rel,p))
 for name,b in extras.items():
  if isinstance(b,str):b=b.encode('utf8')
  rows.append(dict(path=name,bytes=len(b),sha256=digest(b)));extras[name]=b
 with ZipFile(dest,'w',ZIP_DEFLATED,compresslevel=6) as z:
  for name,p in payload:z.write(p,name)
  for name,b in extras.items():z.writestr(name,b)
  z.writestr('PACKAGE-FILES.json',json.dumps(rows,ensure_ascii=False,indent=2)+'\n')
 with ZipFile(dest) as z:
  assert z.testzip() is None
  for row in rows:assert digest(z.read(row['path']))==row['sha256']
 return dict(package=dest.relative_to(R.parent).as_posix(),bytes=dest.stat().st_size,sha256=sha(dest),entries=len(rows)+1,all_entries_verified=True,baseline_and_v2_sources_and_old_interactive_not_duplicated=True,three_revision=160,ZIP_committed_to_Git=False,files=rows)
def text(item=None):
 sku=item['sku'] if item else '27개 모델';query='?sku='+item['sku'] if item else ''
 return f'''# {sku} 최신 추가 공간·개폐 전달본 — inspection-v1

source/v3의 실제 F3D/STEP/BLEND와 web/<모델>-inspection.glb가 최신입니다.
정적 닫힘/열림 GLB, 공식 참고자료, 현재 연결 계약·검사 형상·샘플 장면과 QA도 포함합니다.
예전 v2/인수 원본·이전 가동 GLB·중복 ZIP·캐시·자동 백업은 이 ZIP에 중복하지 않았습니다. 원본과 이전 결과는 Git 저장소에 보존했습니다.
MODEL-STATUS.json과 각 모델의 metadata/delivery-manifest.json, integration/INSPECTION-KO.md를 먼저 읽으세요.
legacy QA의 이전 원본 경로·해시는 역사 기록이며 최신 원본은v3입니다. PACKAGE-FILES.json이 압축 안 실제 파일 목록/해시입니다.

실행: 압축을 푼 루트에서 python tools/modeling/serve_viewer.py --port 8769
주소: http://127.0.0.1:8769/tools/modeling/viewer/inspection.html{query}
Three.js0.160.0과 LICENSE를 포함합니다. 서버는127.0.0.1에만 열립니다. file:// 대신 로컬 서버로 실행하세요.

공식 제품 유형과 장에 넣는 상황을 구분합니다. 장·벽·손잡이·플러그·돌출 및 각 문의 개별/동시 경로를 별도로 확인합니다.
파란 검사 상자는 실제 부품에서 생성한 보수적 상자라 속 빈 공간을 과포함할 수 있습니다.
2mm 세분화 목표는 수치 검사 값이며 실제 제품/집의 공차가 아닙니다.
근사 중첩·미검출은 실물 설치 적합/불가가 아닙니다. 공식 미확인 최대각·축·경로·서랍 거리·기준면 매핑은 확인 필요입니다.
임시값은 UI에서도 표시합니다. 실측/기사 확인/실물 검증이나 운영 연결·배포를 했다고 표시하지 않습니다.

T876MEE1H1의 선반은 공식1단에 맞춰 앞 선반만 인입하도록 수정했고 뒤 선반 회전 액션을 제거했습니다.
다른 완료 형상과 재질은 보존했습니다. 닫힘/열림 점수는 고정 평가표의 공식 자료 재현 점수이며 실물 정확도 백분율이 아닙니다.
공개 설치 조건 비교와 공간 입력 계약은 docs/modeling/space-input.schema.json, 모델별 installation-policy/inspection-values를 읽으세요.
운영 추천/구매/카탈로그/서버 판정 코드를 포함하거나 수정하지 않았습니다.
'''
def status(it):
 m=R/'models/lg/refrigerators'/it['sku'];manifest=read(m/'metadata/delivery-manifest.json');return dict(sku=it['sku'],revision='inspection-v1',viewer='tools/modeling/viewer/inspection.html?sku='+it['sku'],manifest='models/lg/refrigerators/'+it['sku']+'/metadata/delivery-manifest.json',scores=manifest['scores'],physical_accuracy_percent=None,physical_installation='needs_verification',production_connected=False)
only_sku=sys.argv[sys.argv.index('--sku')+1] if '--sku' in sys.argv else None
packages=read(R/'docs/modeling/inspection-packages.json')['individual_packages'] if only_sku else []
if not aggregate_only:
 for item in items:
  if only_sku and item['sku']!=only_sku:continue
  registry=dict(read(R/'docs/modeling/inspection-models.json'),models=[item],canonical_count=1,packaged_selection_only=True);extra={'docs/modeling/inspection-models.json':json.dumps(registry,ensure_ascii=False,indent=2)+'\n','START-HERE-KO.md':text(item),'MODEL-STATUS.json':json.dumps([status(item)],ensure_ascii=False,indent=2)+'\n'}
  q=make(DEST/(item['model']+'-web-handoff.zip'),model_files(item)+common,extra);q['sku']=item['sku'];write(R/'models/lg/refrigerators'/item['sku']/'qa/inspection-v1/package-manifest.json',q);packages=[x for x in packages if x['sku']!=item['sku']];packages.append({k:v for k,v in q.items() if k!='files'});print('INSPECTION_ZIP',item['sku'],round(q['bytes']/1048576,2),flush=True)
 packages.sort(key=lambda x:next(i for i,v in enumerate(items) if v['sku']==x['sku']))
 write(R/'docs/modeling/inspection-packages.json',dict(date='2026-12-02',revision='inspection-v1',individual_packages=packages,package_count=len(packages)))
else:packages=read(R/'docs/modeling/inspection-packages.json')['individual_packages']
files=common+[p for item in items for p in model_files(item)];files += [R/p for p in ['docs/modeling/README.md','docs/modeling/progress.json','docs/modeling/NEXT.md','docs/modeling/priority-20261202.json','docs/modeling/inspection-models.json','docs/modeling/inspection-delivery-summary.json','docs/modeling/inspection-viewer-review.json','docs/modeling/inspection-regressions.json']]
extra={'START-HERE-KO.md':text(),'MODEL-STATUS.json':json.dumps([status(it) for it in items],ensure_ascii=False,indent=2)+'\n','INDIVIDUAL-PACKAGES.json':json.dumps(packages,ensure_ascii=False,indent=2)+'\n'}
q=make(DEST/'LG-fridges-all-handoff-20261202.zip',files,extra);q.update(model_count=len(items),models=[status(it) for it in items],revision='inspection-v1',current_repo_files_not_nested_old_ZIPs=True)
old=R/'docs/modeling/aggregate-package.json';backup=R/'docs/modeling/inspection-previous-aggregate.json'
if old.exists() and not backup.exists():shutil.copyfile(old,backup)
write(old,{k:v for k,v in q.items() if k!='files'});print('INSPECTION_AGGREGATE',len(items),q['bytes'],q['sha256'])
