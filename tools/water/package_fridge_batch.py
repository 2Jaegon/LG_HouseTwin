from pathlib import Path
import json,hashlib,zipfile
R=Path(__file__).resolve().parents[2];D=R/'docs/water/fridge-baseline';M=R/'models/lg/water-purifiers'
skus=['WU923ACB','WS513SH','WD522MH','WD522MN']
def write(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2),'utf8')
write(D/'validation.json',dict(date='2026-12-08',unittest_passed=41,threejs_checks_passed=6,native_sets_present=30,changed_skus=skus,appearance_pass=0,installation_full_verified=0,editor_pass=0,denominator=30))
(D/'PROGRESS.md').write_text('''# 냉장고 기준 후속 체크포인트
이전 커밋 fc61b3e4. 기준은 G646GBB341 전달 규격이며 세탁기 비교는 중단.
WS513SH: Fusion 레버 2개/트레이 슬롯 32개 수정, STEP 재열기, Blender/GLB 재출력 완료. 소부품 치수는 사진 추정. 인쇄/후면 검수 대기.
WD522MH·WD522MN: WD522MC 수정 원본을 WD522M 공식 외형군 근거로 재사용, F3D/STEP 재열기 및 개별 색상 Blender/GLB 출력 완료. 원본과 최종 파일 재열기 확인. 색도와 후면 연결부 미검증.
WU923ACB: Blender 인쇄 수정. 외관 47.5/100 확보, 15점 미검수로 불합격. 설치 타공/링/하부 고정 여유 3개 규칙 검사 추가.
30종 모두 기존 원본 유지 및 실제 GLB 노드 메타데이터 생성. 파일 존재를 외관 통과로 계산하지 않음.
자동 검사 41개와 Three.js 제어 검사 6개 통과. 실제 편집기 통과와 구분.
외관 통과 0/30, 설치 근거 전체 검증 0/30, 실제 편집기 통과 0/30.
제공된 웹 주소에서 HouseTwin 화면과 냉장고 카탈로그는 열림. 검수한 정수기 GLB가 적용된 격리 편집기는 connect 단계 실패로 미검수.
다음 시작: WD523VCT/VHT 형상군. 기존 형상과 공식 갤러리 대조 후 실제 차이만 수정. WD525 계열 이후 진행.
원격 푸시/병합/운영 배포 없음.
''','utf8')
readme='''# HouseTwin 정수기 냉장고 기준 수정 묶음
이 전달본은 검수 완료품 선언이 아닌 실제 수정 파일과 검수 기록입니다.
원본 ZIP은 4종 F3D/STEP/BLEND, 웹 ZIP은 4종 GLB와 해당 SKU 변경분만 포함합니다. 기존 30종 전달본 위에 적용하세요.
index-delta.json과 catalog-delta.json의 해당 SKU만 키 기준으로 병합하세요. GLB는 index file 경로에 복사하고 기존 파일/메타데이터 해시를 백업하세요. 전체 viewer.js/remodel.js/index 덮어쓰기 금지.
기존 v9 정수기 제어기와 서비스가 전제입니다. WU923ACB 설치 규칙 수정은 포함된 installation-review.patch를 기준 파일 해시와 비교해 적용하고 sink_mounting.py를 추가하세요. 다른 개발 변경과 충돌하면 수동 병합하세요.
검증: python -m unittest discover -s tools/water -p "test_*.py" 및 node tools/water/test_motion.mjs. 개발 편집기에서 배치/두 인스턴스 제어/하부 이동·숨김/판정/저장복원을 별도로 검사하세요.
되돌리기: 이번 4종 GLB와 해당 SKU JSON 항목, 적용한 규칙 패치만 백업으로 복원하세요.
재출력: 기존 F3D를 Fusion에서 열어 STEP으로 내보내고 재열기 검사 후 Blender에 부품을 전달합니다. 포함 스크립트는 작업 폴더 구조에 종속되므로 경로를 확인하세요. Blender 5.3에서 원본을 열고 meter/Y-up/extras 설정으로 GLB를 출력하세요. 인쇄만 바꾸면 Fusion 재생성 불필요.
미검증 작은 부품·회전축·후면 치수는 실제 설치 간섭 통과 근거로 사용하지 마세요.
'''
(D/'APPLY.md').write_text(readme,'utf8')
index=json.loads((R/'integration/water/index-delta.json').read_text('utf8'))
write(D/'index-delta.json',dict(models={s:index['models'][s] for s in skus}))
write(D/'catalog-delta.json',dict(products=[json.loads((M/s/'metadata/contract.json').read_text('utf8')) for s in skus]))
def pack(kind):
 out=R.parent/f'HouseTwin-water-fridge-baseline-{kind}-20261208.zip'
 assert not out.exists(),out
 files=[]
 for p in D.rglob('*'):
  if p.is_file() and p.name!='delivery.json':files.append((p,'review/'+p.relative_to(D).as_posix()))
 for s in skus:
  f=M/s
  for sub in ['metadata','qa']:
   for p in (f/sub).rglob('*'):
    if p.is_file() and p.suffix not in ['.log']:files.append((p,f'{s}/'+p.relative_to(f).as_posix()))
  for ext in (['f3d','step','blend'] if kind=='source' else ['glb']):
   p=f/('web' if ext=='glb' else 'source')/(s+'.'+ext);files.append((p,f'{s}/'+p.relative_to(f).as_posix()))
 if kind=='web-delta':
  for name in ['installation-review.patch','patch-base.json','mounting-boundaries.json','appearance-score.json','comparison.html','editor-result.json']:
   files.append((R/'docs/water/WU923ACB-review'/name,'WU923ACB-review/'+name))
  for name in ['sink_mounting.py','test_sink_mounting.py']:files.append((R/'tools/water'/name,'tools/water/'+name))
 else:
  for name in ['fusion_ws513_refine.py','blender_ws513_refine.py','fusion_slim_variants.py','blender_slim_variants.py','finish_dual_labels.py']:
   files.append((R/'tools/water'/name,'tools/water/'+name))
 records=[]
 with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
  z.writestr('README.md',readme)
  for p,n in files:
   b=p.read_bytes();z.writestr(n,b);records.append(dict(path=n,bytes=len(b),sha256=hashlib.sha256(b).hexdigest()))
  z.writestr('manifest.json',json.dumps(records,indent=2))
 with zipfile.ZipFile(out) as z:
  assert z.testzip() is None
  for r in records:assert hashlib.sha256(z.read(r['path'])).hexdigest()==r['sha256']
 return dict(path=str(out),sha256=hashlib.sha256(out.read_bytes()).hexdigest(),files=len(records))
write(D/'delivery.json',[pack('source'),pack('web-delta')])
print((D/'delivery.json').read_text('utf8'))
