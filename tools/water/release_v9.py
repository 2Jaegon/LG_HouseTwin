"""Publish a traceable partial checkpoint without overwriting previous deliveries."""
from pathlib import Path
import json,hashlib,zipfile,shutil,struct
R=Path(__file__).resolve().parents[2];M=R/'models/lg/water-purifiers';D=R/'docs/water';I=R/'integration/water';F=M/'WU923ACB'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2),'utf8')
native=json.loads((F/'qa/native-reopen-v9.json').read_text('utf8'));assert [x['format'] for x in native]==['f3d','step'];assert all(x['bodies']==8 for x in native)
qa=json.loads((F/'qa/roundtrip-v9.json').read_text('utf8'));assert qa['glb_sha256']==sha(F/'web/WU923ACB.glb')
c=json.loads((F/'metadata/contract.json').read_text('utf8'));c['appearance'].update(status='partially_reviewed',score=None,reason='세척수 출수부 비례·금속 노즐·상부 조작 인쇄 수정. 하부 외관, 후면 및 전체 방향별 채점 미완료.')
c['asset']['source_pipeline']='Existing Fusion F3D amended -> STEP reopened -> named OBJ mm parts -> existing Blender m -> GLB Y-up'
c['finish']['hex_approx']='#e6e3df';c['finish']['colorimetry_verified']=False;c['sales'].update(checked_at='2026-12-08',status='purchase_ui_and_delivery_dates_observed')
c['visual_revision_v9']={'changed_parts':['WashArm','WashCollar','WashNozzle','HeadNozzle'],'geometry_detail_status':'photo_estimated','installation_dimensions_changed':False,'control_texture':'embedded','score':None}
dump(F/'metadata/contract.json',c);dump(I/'catalog/water-purifiers/WU923ACB.json',c)
delta=json.loads((I/'index-delta.json').read_text('utf8'));b=(F/'web/WU923ACB.glb').read_bytes();g=json.loads(b[20:20+struct.unpack_from('<I',b,12)[0]])
delta['models']['WU923ACB'].update(parts=[n.get('name') for n in g['nodes']],source=c['asset']['source_pipeline'],finish=c['finish'],appearance_verified=False);dump(I/'index-delta.json',delta)
contracts=[json.loads(p.read_text('utf8')) for p in sorted(M.glob('*/metadata/contract.json'))];assert len(contracts)==30
dump(I/'catalog-delta.json',dict(products=contracts,merge_policy='merge only listed purifier keys'))
for base in [I/'overlay/dist',R/'tmp/water-editor-v8/dist']:
 shutil.copy2(F/'web/WU923ACB.glb',base/'models/products/water-purifiers/WU923ACB.glb')
 p=base/'models/products/index.json';idx=json.loads(p.read_text('utf8'));idx['models']['WU923ACB']=delta['models']['WU923ACB'];dump(p,idx)
diagnostics=dict(date='2026-12-08',build_reference='editor-build-v8.json',command='powershell -File tools/water/start_editor_v8.ps1',pid_observed=30512,bound_address='127.0.0.1',bound_port=4195,url='http://127.0.0.1:4195/#/c/local-water-qa',same_pc_connect_ex=10013,os_listen_independently_confirmed=False,browser_error='net::ERR_CONNECTION_TIMED_OUT',first_failed_stage='server connection',catalog_stage='not reached',control_stage='not reached',passed_skus=[],security_bypass=False)
dump(D/'editor-diagnostics-v9.json',diagnostics)
dump(D/'regression-v9.json',dict(date='2026-12-08',unittest_cases=32,unittest_passed=True,expansion_contracts=30,expansion_checks=10,service_cases=17,surface_cases=8,threejs_motion_assertions=6,all_passed=True,browser_verified=False,physical_verified=False))
review=dict(sku='WU923ACB',score=None,over_90=False,threshold='strictly >90 after all required views',resolved=['세척수 암 폭 30→44mm, 두께 18→24mm: 사진 비례 추정','두 금속 노즐 노출 길이 6→10mm: 사진 비례 추정','상부 조작부 인쇄와 밝은 솔리드 베이지 재질'],unresolved=['세척수 버튼 인쇄·ThinQ 로고','하부 본체 세부 형상','회전 피벗·연결부·필수 외장품의 공식 치수','공식 정면·측면·사선과 동일 자세 전체 채점'],sources=[dict(url='https://static.lge.co.kr/kr/images/water-purifiers/md10017839/gallery/medium'+n+'.jpg',scope=scope,checked_at='2026-12-08') for n,scope in [('01','threequarter'),('02','side'),('05','controls'),('06','front')]],installation_claim=False)
dump(D/'appearance-review-v9.json',review)
rows=json.loads((D/'inventory-v8.json').read_text('utf8'))['rows']
for row in rows:
 if row['sku']=='WU923ACB':row.update(action='Fusion 듀얼 출수부 수정·STEP 재열기·Blender 재질 및 인쇄·GLB 재출력',geometry_modified=True,material_modified=True,next_action='세척수 조작부·하부 외관·같은 자세 사진 채점')
dump(D/'inventory-v9.json',dict(skus=30,geometry_modified=3,materials_modified=4,appearance_passed=0,installation_evidence_complete=0,editor_passed=0,rows=rows))
progress=['# 정수기 v9 진행표','', '기준: v8 로컬 체크포인트 810453e0. 전체 완료 아님.','', '| SKU | 이번 상태 | 외관 >90 | 실제 편집기 |','|---|---|---|---|']+[f"| {r['sku']} | {r['action']} | 미확인 | 미검수 |" for r in rows]
progress+=['','v7 이후 형상 수정 3/30, Blender 수정 4/30. 외관 >90 0/30, 설치 근거 전체 검증 0/30, 실제 편집기 통과 0/30.','WU923ACB: F3D·STEP 각 8개 솔리드 재열기, STEP 부품 4개를 기존 BLEND에 적용, GLB 재가져오기 및 5뷰 렌더 완료.','Fusion 도구 응답은 export 이후 연결이 끊겼으나 로컬 native-reopen-v9.json과 revision-v9.json 생성, 4개 STEP 유래 OBJ 및 후속 Fusion SelectCommand 응답을 확인함.','다음 시작 SKU: WD325AS. AS/AHB 높이 차이를 통합하지 말 것. 나머지 SKU는 공식 형상 동등성 확인 전 수정 전파 금지.','편집기: WinError 10013 / 브라우저 ERR_CONNECTION_TIMED_OUT. 카탈로그 및 제어 단계 미도달.','진행 커밋은 progress-commits-v9.json 참조.']
(D/'PROGRESS-v9.md').write_text('\n'.join(progress),'utf8')
(D/'README-v9.md').write_text('''# HouseTwin 정수기 v9 — 부분 검수 진행본

30종 원본을 유지하고 WU923ACB만 추가 수정했습니다. 30종 완료본 또는 외관 90점 초과 승인본이 아닙니다.
v8 변경에 더해 세척수 암·칼라·금속 노즐 4부품을 Fusion에서 바꾸고 STEP 재가져오기 후 기존 Blender 가동부에 연결했습니다. 사진 추정 치수는 설치 규칙으로 승격하지 않았습니다.

## 적용 및 검수
현재 개발 편집기의 파일 해시를 integration/water/base-files.json과 대조하고 patches의 정수기 변경과 index-delta/catalog-delta 키만 병합합니다. 전체 viewer.js/remodel.js/index를 덮지 마세요.
GLB는 m, Y-up, +Z 정면. WaterHeadPivot·WashHeadPivot·LowerAssembly·FixedAssembly를 유지합니다. 피벗은 미리보기이며 실물 간섭 적합 근거가 아닙니다.
격리 편집기는 기존 v8 빌드 사본이며 변경 GLB와 카탈로그만 갱신했습니다. 2026-12-08 재시도도 접속 단계에서 실패했습니다. 자동 테스트 통과는 실제 브라우저 검수가 아닙니다.

## 원본 재출력
Fusion에서 기존 F3D를 열어 수정하고 STEP을 내보냅니다. fusion_dual_v9.py는 한 번 수행한 수정 이력이므로 중복 실행하지 마세요. before-v9에는 복구 원본이 있습니다(이전 v8 ZIP에도 보존).
Blender 부품 교체는 재가져온 STEP에서 생성한 v9-*.obj를 사용했습니다. blender_dual_v9.py와 native-reopen-v9.json을 참고하세요. 반복 수정 시 최신 BLEND를 기준으로 작업하고 조작 노드 및 packed texture를 보존합니다.

## 되돌리기
WU923ACB의 v8 파일과 메타데이터로만 되돌리거나 정수기 전용 커밋을 되돌립니다. 다른 가전 변경은 포함하지 않습니다. 원격 푸시·병합·운영 배포는 하지 않았습니다.
외관 점수, 미공개 설치 치수, 실제 UI 검수는 PROGRESS-v9.md와 appearance-review-v9.json에 분리했습니다.
''','utf8')
html=['<!doctype html><meta charset="utf-8"><title>WU923ACB v9</title><style>body{font:16px sans-serif;background:#eee}img{width:45%;background:white}section{padding:20px;background:white;margin:15px}</style><h1>WU923ACB 공식 사진 / 최종 GLB</h1><p>부품 수정 비교. 사진과 기본 회전 자세가 다르므로 전체 외관 채점은 보류. 실물 설치 승인 아님.</p>']
for ref,render in [('front','front'),('side','side'),('threequarter','dual-rotated'),('controls','controls')]:html.append(f'<section><h2>{ref}</h2><img src="references-v9/WU923ACB-{ref}.jpg"><img src="../../models/lg/water-purifiers/WU923ACB/qa/v9-final-glb/{render}.png"></section>')
(D/'comparison-v9.html').write_text(''.join(html),'utf8')
def pack(kind):
 files={};out=R.parent/f'HouseTwin-water-{kind}-v9-20261208.zip';assert not out.exists()
 for p in (R/'tools/water').iterdir():
  if p.suffix in ['.py','.js','.mjs','.ps1'] and (kind=='source' or not any(t in p.name for t in ['fusion','blender','release','checkpoint','verify_finish','qa_final'])):files[p.relative_to(R).as_posix()]=p
 for p in D.rglob('*'):
  if p.is_file() and p.suffix in ['.md','.json','.html','.jpg','.png'] and not p.name.startswith('delivery'):files[p.relative_to(R).as_posix()]=p
 files['README.md']=D/'README-v9.md'
 for c in contracts:
  sku=c['sku'];folder=M/sku;files[f'catalog/water-purifiers/{sku}.json']=folder/'metadata/contract.json'
  if kind=='source':
   for p in (folder/'source').iterdir():
    if p.is_file() and p.suffix in ['.f3d','.step','.blend','.json','.obj','.mtl']:files[p.relative_to(R).as_posix()]=p
  else:files[f'web/models/products/water-purifiers/{sku}.glb']=folder/'web'/(sku+'.glb')
  for p in (folder/'qa').rglob('*'):
   if p.is_file() and p.suffix in ['.png','.json']:files[p.relative_to(R).as_posix()]=p
 if kind=='web':
  for p in (R/'tools/water').glob('water-*.js'):files['web/js/'+p.name]=p
  for p in [I/'index-delta.json',I/'catalog-delta.json',I/'base-files.json',*(I/'patches').glob('*.patch')]:files[p.relative_to(R).as_posix()]=p
 manifest=[dict(path=k,bytes=p.stat().st_size,sha256=sha(p)) for k,p in sorted(files.items())]
 with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
  for k,p in sorted(files.items()):z.write(p,k)
  z.writestr('MANIFEST-SHA256.json',json.dumps(manifest,ensure_ascii=False,indent=2))
 with zipfile.ZipFile(out) as z:
  assert z.testzip() is None
  for r in manifest:assert hashlib.sha256(z.read(r['path'])).hexdigest()==r['sha256']
 return dict(path=str(out),sha256=sha(out),bytes=out.stat().st_size,files=len(files))
result=dict(web=pack('web'),source=pack('source'),geometry_modified=3,appearance_over_90=0,installation_evidence_complete=0,actual_editor_passed=0,denominator=30);dump(D/'delivery-v9.json',result);print(json.dumps(result))
