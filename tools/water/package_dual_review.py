from pathlib import Path
import json,hashlib,zipfile,subprocess
R=Path(__file__).resolve().parents[2];D=R/'docs/water/WU923ACB-review';M=R/'models/lg/water-purifiers/WU923ACB';I=R/'integration/water';OUT=R.parent
def read(p):return json.loads(p.read_text('utf8'))
def write(p,o):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(o,ensure_ascii=False,indent=2),'utf8')
contract=read(M/'metadata/contract.json')
# Update only this SKU's rule data wherever an existing contract copy lives.
for p in I.rglob('*.json'):
 try:v=read(p)
 except (ValueError,UnicodeError):continue
 changed=False
 if isinstance(v,dict):
  candidates=([v] if v.get('sku')=='WU923ACB' else [])+([x for x in v.get('products',[]) if isinstance(x,dict) and x.get('sku')=='WU923ACB'] if isinstance(v.get('products'),list) else [])
  for x in candidates:
   if x.get('sink_bowl_mounting')!=contract['sink_bowl_mounting']:x['sink_bowl_mounting']=contract['sink_bowl_mounting'];changed=True
 if changed:write(p,v)
delta=D/'web-delta';delta.mkdir(exist_ok=True)
index=read(I/'index-delta.json');write(delta/'index-delta.json',dict(merge_key='models',models={'WU923ACB':index['models']['WU923ACB']}));write(delta/'catalog-delta.json',dict(products=[contract]))
before=read(D/'before/measurements.json');after=read(D/'after/measurements.json')
for key in ['FixedBase','FixedColumn','HeadArm','HeadNozzle','WashArm','WashNozzle','WashCollar','LowerBody']:
 assert all(abs(a-b)<.001 for a,b in zip(before[key]['size_xyz_mm'],after[key]['size_xyz_mm']))
write(D/'geometry-preservation.json',dict(all_eight_part_bounds_unchanged=True,tolerance_mm=.001,lower_width_height_depth_mm=[170,420,410],cad_unchanged=read(D/'material-change.json')['cad_hashes_unchanged']))
readme='''# WU923ACB 첫 독립 검수 — 2026-12-08

기준: jiyeonson 26172738 이후 정수기 변경만. 외관 통과본이 아닌 수정 및 검수 중간 전달본.

## 결과
- 외관: 확인 점수 47.5/100, 미검수 15점, 불합격. 분모 100 유지. 항목별 감점은 appearance-score.json.
- 설치: 싱크볼 Ø28 타공, Ø52 마감링 안착, 하부 102×70 mm 각각 연결. 아래 여유 101×70 및 102×69 불가, 102×70은 해당 항목만 통과. 전체 설치는 확인 필요.
- 공식 설명서 p.29 다운로드 실패로 교차확인 미완료. 필터 여유 숫자, 숨은 연결부, 호스 경로, 회전축/영점/끝각, 세라믹 조건 미확인.
- 실제 편집기: 미통과. 4194 HouseTwin/식기세척기 GLB 화면은 열림. 정상 세탁기 사본의 신원 미확정. 4195 정수기는 connect 시간 초과. 셸 connect 10013을 브라우저 전체 실패로 해석하지 않음.
- 자동: unittest 41개, 신규 타공 검사 9개 포함; Three.js 동작 assertion 6개 통과. 자동 검사는 실제 브라우저 통과가 아님.

## 수정한 파일
Blender에서 세척수 버튼 및 ThinQ 인쇄 복원, 사진 배경 사각 패치 제거, 텍스처 베이크/내장 후 GLB 출력 및 재가져오기.
F3D/STEP은 v9 원본을 보존. 이번에는 인쇄 수정만 했으므로 Fusion 형상 수정 또는 STEP 재생성을 주장하지 않음.
8개 부품 바운딩 박스 유지 확인. 본체 170×420×410 mm 유지. 전체 조립 외곽은 본체 치수가 아님.
회전 렌더의 quaternion 문제 수정은 검수용 렌더 스크립트 변경이며 물리 회전축 검증이 아님.

## 적용 / 검수 / 되돌리기
기존 v9 정수기 통합이 있는 개발 사본에만 적용. 현재 파일을 백업하고 material-change.json의 old_glb_sha256을 확인.
web/WU923ACB.glb를 현재 index-delta의 해당 SKU file 경로에 복사. metadata/contract.json과 catalog-delta의 WU923ACB만 병합.
tools/water/installation_review.py 변경은 동봉 patch와 기준본을 비교하여 적용하고 sink_mounting.py 추가. 다른 최신 변경을 덮어쓰지 말 것.
viewer.js/remodel.js/전체 인덱스는 포함하지 않으며 덮어쓰지 않음. 상태·노드·제어 범위 유지.
python -m unittest discover -s tools/water -p "test*.py" 실행 후 실제 개발 편집기에서 SKU 검색/배치/선택한 헤드만 조작/하부 이동·숨김/저장 복원 검수.
새 sink 입력 키와 실측 근거는 mounting-boundaries.json 샘플 참고. 미입력은 확인 필요.
되돌릴 때 백업 GLB·contract 및 코드 변경만 복원. 4194 기존 서비스나 다른 가전 파일을 변경하지 말 것.

## 재출력 / 다음 작업
원본 ZIP의 source/WU923ACB.blend를 Blender 5.3으로 열어 glTF Y-up, meter, extras 포함으로 내보내기.
현재 형상 차이는 다음 Fusion 수정 대상으로 기록: 암 끝단·모서리, 노즐 림/단차. 사진 추정 치수는 설치 충돌 승인에 사용 금지.
WU923ACB의 미통과 항목을 남긴 채 다음 대표 WD522MC, WS511SH 순으로 같은 고정 채점 방식을 적용. 이번 전달에서 다른 SKU 검수를 완료한 것으로 세지 않음.
30종 기준 외관 통과 0/30, 공식 설치 근거 전체 검증 0/30, 실제 편집기 통과 0/30. 부분 진행: 외관 1종 17/20항목, 설치 1종 신규 3규칙, 브라우저 접속 단계 대조 1종.
'''
(D/'README.md').write_text(readme,'utf8')
base=OUT/'HouseTwin-kimchi-20261203'
old=subprocess.check_output(['git','show','26172738:tools/water/installation_review.py'],cwd=base).decode('utf8')
import difflib
patch=''.join(difflib.unified_diff(old.splitlines(True),(R/'tools/water/installation_review.py').read_text('utf8').splitlines(True),fromfile='a/tools/water/installation_review.py',tofile='b/tools/water/installation_review.py'))
(D/'installation-review.patch').write_text(patch,'utf8')
write(D/'patch-base.json',dict(commit='26172738',file='tools/water/installation_review.py',sha256=hashlib.sha256(old.encode()).hexdigest()))
files={p.relative_to(D).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in D.rglob('*') if p.is_file() and p.name!='evidence-hashes.json'};write(D/'evidence-hashes.json',files)
def pack(kind,entries):
 path=OUT/f'HouseTwin-WU923ACB-{kind}-review-20261208.zip';assert not path.exists(),path
 records=[]
 with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
  for p,arc in entries:
   data=p.read_bytes();z.writestr(arc,data);records.append(dict(path=arc,bytes=len(data),sha256=hashlib.sha256(data).hexdigest()))
  z.writestr('manifest.json',json.dumps(records,indent=2))
 with zipfile.ZipFile(path) as z:
  assert z.testzip() is None
  for v in records:assert hashlib.sha256(z.read(v['path'])).hexdigest()==v['sha256']
 return dict(path=str(path),sha256=hashlib.sha256(path.read_bytes()).hexdigest(),files=len(records))
qa=[(p,'qa/'+p.relative_to(D).as_posix()) for p in D.rglob('*') if p.is_file()]
web=qa+[(p,'metadata/'+p.name) for p in (M/'metadata').glob('*.json')]+[(M/'web/WU923ACB.glb','web/WU923ACB.glb')]+[(R/'tools/water'/n,'tools/water/'+n) for n in ['installation_review.py','sink_mounting.py','test_sink_mounting.py']]
source=qa+[(M/'source'/('WU923ACB.'+ext),'source/WU923ACB.'+ext) for ext in ['f3d','step','blend']]+[(R/'tools/water'/n,'tools/water/'+n) for n in ['finish_dual_labels.py','render_dual_review.py']]
write(D/'delivery.json',[pack('web-delta',web),pack('source',source)])
print((D/'delivery.json').read_text('utf8'))
