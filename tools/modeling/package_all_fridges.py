"""Collect current reviewed model working deliverables once, with real binary payloads.

Build from current repo files, not older nested ZIPs. Exclude original baselines,
automatic backups, full archives, caches, user files and application code.
"""
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
import json,hashlib,struct,subprocess
r=Path(__file__).resolve().parents[2]
if (r/'docs/modeling/inspection-delivery-summary.json').exists():
 import sys
 subprocess.run([sys.executable,str(r/'tools/modeling/package_inspection_deliveries.py'),'--aggregate-only'],check=True)
 raise SystemExit(0)
r=Path(__file__).resolve().parents[2];progress=json.loads((r/'docs/modeling/progress.json').read_text('utf8'));dest=r.parent/'output/lg-fridge-refined-20261202/LG-fridges-all-handoff-20261202.zip'
tracked=set(subprocess.check_output(['git','ls-files','-z'],cwd=r).decode('utf8').split('\0'))
def sha(b):return hashlib.sha256(b).hexdigest()
allowed={'.md','.json','.f3d','.step','.blend','.glb','.pdf','.jpg','.png','.html','.svg','.mjs'}
models=[];files=[]
for sku,x in progress['models'].items():
 if not x.get('delivery_complete') and (x.get('closed_score') is None or x.get('open_score') is None):continue
 m=r/'models/lg/refrigerators'/sku
 for folder in ['source/v2','web','metadata','integration','references','qa']:
  files.extend(p for p in (m/folder).rglob('*') if p.is_file() and p.relative_to(r).as_posix() in tracked and p.suffix.lower() in allowed and not any(t in ['cache','__pycache__','baseline'] for t in p.relative_to(m).parts))
 for p in m.glob('*.md'):
  if p.relative_to(r).as_posix() in tracked:files.append(p)
 models.append(dict(sku=sku,status=x['status'],delivery_complete=x.get('delivery_complete',False),closed_score=x['closed_score'],open_score=x['open_score'],physical_accuracy_percent=None,remaining=x.get('remaining',[]),developer_path=f'models/lg/refrigerators/{sku}/integration/'))
assert len(models)>=5
viewers={'G646GBB341.AKOR':'index.html','M876GBB582.AKOR':'m876.html','P606GBB092.CKOR':'p606.html','A202S.AKOR':'a202.html','A202W.AKOR':'a202w.html','B053S14.AKOR':'b053.html','B053W14.AKOR':'b053w.html','B103S14.AKOR':'b103.html','T876MEE1H1.CKOR':'t876.html','D646GBB041.CKOR':'d646.html','G646GBB031.AKOR':'g031.html'}
selected=json.loads((r/'docs/modeling/priority-20261202.json').read_text('utf8'))['items'][3:]
for item in selected:viewers[item['sku']]='selected.html'
for x in models:
 path='tools/modeling/viewer/'+viewers[x['sku']];files.append(r/path)
 x['viewer']=path+('?sku='+x['sku'] if viewers[x['sku']]=='selected.html' else '')
files.extend(r/p for p in ['tools/modeling/serve_viewer.py','tools/modeling/viewer/door-motion.mjs','tools/modeling/viewer/selected-controller.mjs','tools/modeling/viewer/selected-installation.mjs','docs/modeling/progress.json','docs/modeling/NEXT.md','docs/modeling/priority-20261202.json','docs/modeling/selected-batch-viewer-review.json'])
three=r/'tools/modeling/viewer/node_modules/three';assert json.loads((three/'package.json').read_text())['version']=='0.160.0'
files.extend(three/p for p in ['package.json','LICENSE','build/three.module.js','examples/jsm/loaders/GLTFLoader.js','examples/jsm/controls/OrbitControls.js','examples/jsm/utils/BufferGeometryUtils.js','examples/jsm/environments/RoomEnvironment.js'])
files=sorted(set(files));rows=[]
for p in files:
 b=p.read_bytes();assert not b.startswith(b'version https://git-lfs.github.com/spec/v1'),p
 if p.suffix=='.glb':assert b[:4]==b'glTF' and struct.unpack_from('<I',b,8)[0]==len(b),p
 rows.append(dict(path=p.relative_to(r).as_posix(),bytes=len(b),sha256=sha(b)))
table='\n'.join(f'| {x["sku"]} | {x["closed_score"] if x["closed_score"] is not None else "미평가"}/{x["open_score"] if x["open_score"] is not None else "미평가"} | {"전달 검수 완료(미확인값 별도)" if x["delivery_complete"] else "실제 브라우저 조작 검수 미완료"} |' for x in models)
readme=f'''# LG 냉장고 작업본 통합 전달 묶음

2026-12-02 현재 {len(models)}개 모델의 최신 편집 원본(F3D/STEP/BLEND), 실제 GLB,
개별 제어 모듈, 공식 참고자료, 검수 기록을 저장소 폴더 구조로 모았다.
모델별 과거 ZIP을 중첩한 것이 아니다. source/baseline,자동 백업,중간 캐시,
인수인계 전체 ZIP,개인 파일은 제외했다. PACKAGE-FILES.json이 실제 파일 해시 목록이다.

| 모델 | 닫힘/열림 자료 재현 점수 | 전달 상태 |
|---|---|---|
{table}

점수는 고정 검수표의 공식 자료 재현 평가이며 실물 정확도 백분율이 아니다.
각 모델의 임시 최대각·서랍 이동량과 미확인 기구를 그대로 유지했다.
qa에는 중간 검수 기록도 보존되어 있으므로 최종 delivery-audit와 전달 상태를 기준으로 읽는다.
브라우저 검수 미완료 모델을 완료로 묶어 집계하지 않는다.
MODEL-STATUS.json과 모델별 최종 qa 검수 기록 및 integration 문서를 읽는다.
점수가 미평가인 모델은 임의로90점 이상으로 집계하지 않았다. 다른 모델을 이번에 재검수했다는 의미가 아니다.
Git에 추적한 파일만 묶어 관계없는 미추적 파일은 포함하지 않았다.

로컬 실행: 이 압축을 푼 루트에서 python tools/modeling/serve_viewer.py --port 8767
브라우저 주소: http://127.0.0.1:8767/ 뒤에 MODEL-STATUS.json의 viewer 경로를 붙인다.
Three.js0.160.0과 LICENSE를 포함한다. 각 GLB는 실제 바이너리이며 LFS 포인터가 아니다.
정확 모델별 SDK/단위/기준점/노드 계층을 유지한다. 웹 배포·설치 시공 승인은 포함하지 않는다.
'''
dest.parent.mkdir(parents=True,exist_ok=True)
with ZipFile(dest,'w',ZIP_DEFLATED,compresslevel=6) as z:
 for p in files:z.write(p,p.relative_to(r).as_posix())
 z.writestr('START-HERE-KO.md',readme);z.writestr('MODEL-STATUS.json',json.dumps(models,ensure_ascii=False,indent=2)+'\n');z.writestr('PACKAGE-FILES.json',json.dumps(rows,indent=2)+'\n')
with ZipFile(dest) as z:
 assert z.testzip() is None
 for row in rows:assert sha(z.read(row['path']))==row['sha256']
q=dict(package=dest.relative_to(r.parent).as_posix(),bytes=dest.stat().st_size,sha256=sha(dest.read_bytes()),model_count=len(models),models=models,entries=len(rows)+3,all_entries_verified=True,current_repo_files_not_nested_old_ZIPs=True,baseline_cache_auto_backup_excluded=True,ZIP_committed_to_Git=False,git_HEAD_at_packaging=subprocess.check_output(['git','rev-parse','HEAD'],cwd=r,text=True).strip())
(r/'docs/modeling/aggregate-package.json').write_text(json.dumps(q,ensure_ascii=False,indent=2)+'\n','utf8');print(json.dumps({k:v for k,v in q.items() if k!='models'}))
