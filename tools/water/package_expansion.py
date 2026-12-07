import json,zipfile,struct,hashlib
from pathlib import Path
R=Path(__file__).resolve().parents[2];M=R/'models/lg/water-purifiers'
manifest=json.loads((M/'shared/expansion-manifest.json').read_text('utf8'));products=manifest['products'];records=[]
for p in products:
 sku=p['sku'];folder=M/sku
 for rel in [f'source/{sku}.blend',f'web/{sku}.glb','metadata/contract.json','qa/front.png','qa/side.png','qa/threequarter.png']:
  f=folder/rel;assert f.is_file(),f
 glb=(folder/'web'/(sku+'.glb')).read_bytes();magic,version,length=struct.unpack_from('<III',glb);assert magic==0x46546c67 and version==2 and length==len(glb)
 chunk=struct.unpack_from('<I',glb,12)[0];g=json.loads(glb[20:20+chunk]);names={n.get('name') for n in g['nodes']};assert 'WaterHeadPivot' in names
 if p['placement']=='under_sink':assert 'LowerAssembly' in names
 records.append(dict(sku=sku,glb_sha256=hashlib.sha256(glb).hexdigest(),node_count=len(g['nodes']),native_cad_present=all((folder/'source'/(sku+ext)).exists() for ext in ['.f3d','.step']),appearance_verified=False))
(R/'docs/water/expansion-assets.json').write_text(json.dumps(records,indent=2),'utf8')
lines=['# 정수기 확장 전달본 — 2026-12-07','', '요청: 데스크형 20 / 빌트인형 20 / 바닥 스탠드형 20.', '확보: 데스크형 20 / 빌트인형 8 / 바닥 스탠드형 2. LG 한국 공식몰 구매 UI와 배송일을 확인한 SKU만 포함.', '부족: 빌트인 12 / 바닥 스탠드 18. 구독 전용·B2B·미판매 제품이나 가상 SKU로 채우지 않음.', '', '**전체 완료본 아님.** 30개 SKU의 BLEND·GLB·개별 계약·3방향 렌더를 제공하는 확장 미리보기 전달본.', '30종 모두 Fusion/STEP/BLEND/GLB 원본 생성. 추가 27종은 실제 Fusion → Blender → GLB 경로로 재출력. 세부 형상은 미검증 미리보기이며 제조사 CAD 아님.', '외관 90점 초과 검수, 정확한 연결부·회전축·필수 외장품 대조, 실제 개발 편집기 6항목 UI 검수와 실물 설치 검증은 미완료.', '', '## 유형별 SKU', '']
for kind,label in [('countertop','데스크형'),('under_sink','빌트인형'),('floor_standing','바닥 스탠드형')]:
 lines += ['### '+label,'','```']+[p['sku'] for p in products if p['placement']==kind]+['```','']
lines+=['## 개발 적용','','`tools/water/setup_editor.py`는 기존 housetwin-redesign을 읽어 integration/water/overlay에 개발용 변경본을 생성한다. 원본과 다른 가전은 수정하지 않는다. `HOUSETWIN_BASE`로 경로를 지정할 수 있다.','`index-delta.json`, `catalog-delta.json`의 정수기 키만 병합한다. 다른 가전 전체 index를 덮어쓰지 않는다.','`water-catalog.js`를 컨트롤러와 함께 복사한다. GLB는 m, Y-up, 정면 +Z. 바닥형 기본 높이 0mm, 데스크·빌트인 출수부 850mm.','기존 FixedAssembly / WaterHeadPivot / LowerAssembly / DesktopOutletPivot 명칭 유지. LowerAssembly는 빌트인 본체만 숨기며 판정 데이터는 유지한다.','회전축·각도 범위를 공식 확인하지 못한 신규 SKU의 회전은 활성화하지 않는다. WD525AHB는 공식 최대 100mm 상대 이동 미리보기만 지원하며 이동부 형상은 미검증이다.','급수는 모두 mains. 내부 저장 탱크는 사용자 급수통과 구분한다. 배수는 SKU별 근거가 없으면 unknown. 미확인 핀·호스는 적합으로 승격하지 않는다.','실제 연결 경로, 입력 근거, 타공·통로·공사 허용 범위 등은 기존 설치 판정 인터페이스 사용. 신규 설치 기준을 근거 없이 상속하지 않는다.','','## 검증과 남은 작업','','`expansion-tests.json`: 유형별 수량, 바닥 높이, 미확인 설비, 고정 출수구 제어 거절, 100mm 경계 및 저장 복원, 내부 탱크 분리 검사.','`expansion-assets.json`: 30개 GLB 구조·파일 존재·해시 검사. 파일 검사는 외관 검수가 아니다.','기존 테스트 55개와 확장 회귀 검사 실행. browser_ui_verified / appearance_verified / physical_verified는 false 유지.','공식 소스 URL·HTML 섹션·기준점·단위는 각 metadata/contract.json과 shared/expansion-manifest.json 참조. HTML은 페이지 번호 null.','새 SKU 설명서 전체 대조·부품별 공식 외형·필터 교체 공간·호스 연결 위치 확보 후 설치 기준과 CAD를 보완해야 한다. 운영 배포하지 않음.']
(R/'docs/water/EXPANSION-30-README.md').write_text('\n'.join(lines),'utf8')
(R/'docs/water/expansion-research-20261207.txt').write_text('2026-12-07 LG 한국 공식몰 확인 요약\n구매 UI + 배송일 지정: 30 SKU. 유형별 20/8/2. 상세 사실은 각 contract.json.\n카테고리 관찰: 단일 빌트인 2종, 듀얼 3상품군(색상 SKU 합계 6종), 바닥 스탠드 2종.\n공식 스펙 W×H×D와 도면상 돌출부 포함 치수는 별도 저장. 판매상태와 설치 적합성은 별개.\n모든 색상 수치는 미측색 근사값. 외관 점수 미부여. 미공개 치수·설비는 확인 필요.\n','utf8')
out=R.parent/'HouseTwin-water-30-preview.zip'
with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
 for base in ['models/lg/water-purifiers','tools/water','docs/water','integration/water']:
  for f in (R/base).rglob('*'):
   if not f.is_file() or '__pycache__' in f.parts or f.suffix in ['.pyc','.log','.blend1'] or f.name=='index.json' or any(part.startswith('cad-') for part in f.parts[:-1]):continue
   z.write(f,f.relative_to(R))
with zipfile.ZipFile(out) as z:assert z.testzip() is None
print(json.dumps(dict(zip=str(out),bytes=out.stat().st_size,sku_count=len(records),native_cad_count=sum(r['native_cad_present'] for r in records))))
