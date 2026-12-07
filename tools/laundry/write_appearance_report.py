"""Publish the signed-off qualitative review; never substitute a report for an asset check."""
from pathlib import Path
import json
R=Path(__file__).resolve().parents[2];D=R/'docs/laundry'
reviews=json.loads((D/'visual-review.json').read_text('utf8'))
old={r['sku']:r for r in json.loads((D/'history/r1/visual-review.json').read_text('utf8'))}
editor=json.loads((D/'web-qa/appearance-r2-editor-results.json').read_text('utf8'))
assert editor['passed'] and editor['served_all_nine_glb_hashes_verified']
assert len(reviews)==3 and all(r['approved'] and r['appearance_revision']=='r2' for r in reviews)
lines=['# 세탁·건조 외관 R2 검수 보고서','',
'2026-12-03 / 작업 브랜치 `laundry/phase1-20261203`. 운영 배포·병합·푸시 없음.','',
'세 단품의 조작부·드럼·래치·재질을 보완한 뒤, 동일한 배점으로 닫힘·열림을 각각 재평가했다. 점수는 공식 사진과 납품 GLB 재가져오기 렌더를 대조한 **정성 검수**다. 실물 일치율이나 제조사 승인으로 해석하지 않는다.','',
'## 외관 검수','',
'| SKU | R1 닫힘 | R2 닫힘 | R1 열림 | R2 열림 | 비교 근거 |',
'| --- | ---: | ---: | ---: | ---: | --- |']
for r in reviews:
    sku=r['sku'];a=old[sku]
    assert r['asset_sha256']==editor['asset_sha256'][sku]
    lines.append(f"| {sku} | {a['closed']['total']:g} | {r['closed']['total']:g} | {a['open']['total']:g} | {r['open']['total']:g} | [전체](visual/{sku}-comparison.jpg) · [확대](visual/{sku}-details.jpg) |")
lines += ['',
'R1의 항목·가중치·90점 목표를 유지했다. 각 항목은 1 충족 / 0.5 부분 / 0 미충족·미검토로 기록한다. 항목별 관찰·부분점수 이유·원본 이미지 및 GLB SHA-256은 `appearance-r2-assessments.json`, `visual-review.json`에 연결했다. 평가 시트를 만들기 전에 실제 렌더를 확인했으며, 미흡한 항목을 배점에서 제외하지 않았다.','',
'## 파일 생성과 변경','',
'- 단품 SKU 3개, 고유 형상 2개. 기존 형상 2개를 수정했고 처음부터 만든 고유 형상은 0개다. FX25GAR/FX25EAR는 LW-FX25를 공유하며 SKU별 색·재질·판매 상태·키트 규칙을 유지한다.',
'- 편집 원본은 그룹별 Fusion F3D·STEP·mm OBJ·BLEND, 웹 자산은 3 SKU × 닫힘/인터랙티브/열림 GLB 9개다. 직렬 조합 GLB를 추가 복제하지 않았다.',
'- Fusion에서 전면 개구·오목한 손잡이·문/잠금 부품과 조작부 기준 형상을 보완하고, Blender에서 해당 파트에 대응하는 곡면·벡터 표시·도어 안쪽 구조를 추가했다.',
'- 세탁기는 3개 타공 구획과 프레스 후면, 건조기는 동심원 후면·4개 타공 구획·곡선 필터를 사용한다. 타공 알베도·노멀맵과 폰트를 내장하고, 투과 유리·도장·금속·고무를 구분했다.',
'- 저장된 이전 팔레트가 세탁·건조 GLB의 재질 색을 덮어쓰지 않도록 해당 자산의 뷰어 적용을 보완했다. 원래 냉장고·식기세척기 파일은 수정하지 않았다.','',
'## 실제 편집기 검수','',
'검수 장소는 원래 HouseTwin 개발 편집기의 격리 사본 `tmp/housetwin-dev`와 합성 프로젝트 `local-laundry-qa`다. 실제 사용자 세탁실을 검증한 결과는 아니다.','',
'- 세 SKU 각각 닫힘·열림을 조작하고 6개 화면을 저장했다. SKU의 PBR 색, 노멀맵, 좌힌지 회전과 문 부속품 동반 이동을 확인했다. 서버가 제공한 GLB 9개의 해시도 납품 파일과 일치한다.',
'- FX25GAR + RD20ENER의 단독→병렬→직렬에서 같은 SKU·GLB, 두 문 독립 조작, 중간 각도, 그룹 이동, 저장·새로고침 복원, 직렬 해제 시 키트 해제를 재검사했다.',
'- 아래 세탁기 FX25GAR→FX25EAR 교체 시 WMKITG→WMKITE 추천 변경, 반대 키트 확인 필요, 2300ms 슬라이더 포커스 유지, 저장 복원을 확인했다.',
'- 폭 699.9/700/700.1mm 경계, 현장 높이 부족, 공식 제외·호환 미확인·블루투스만 미지원의 서로 다른 표시를 확인했다. 마지막 세 가지는 실제 결과 컴포넌트에 규칙 fixture를 넣은 검사이며, 해당 예시 제품을 3D 제작한 것은 아니다.',
'- 설치 규칙 단위 검사 11개, Service 저장 검사, 이동한 사본의 적용·복원 검사를 통과했다. 기존 카탈로그의 무관한 키 22개를 유지했다. Fusion/STEP 4개 재열기, BLEND 2개·GLB 9개 재열기 및 내장 리소스를 확인했다.',
'- 기존 시드 프로젝트 2개 열기와 원본 자산·코드·카탈로그 해시 보존을 확인했다. 사용자 전체 프로젝트의 전수 재열기와 실제 하우니 대화 UI 검수는 하지 않았다.','',
'## 설치 검증 보류','',
'공식 초기 호환 조합은 5개이며, 설치 가이드의 FX25ESC + RD22ESE 예제 1개는 별도로 관리한다. 이번 외관 수정에서 새로운 조합이나 신규 구매 SKU를 추가하지 않았다. 판매·랭킹은 R1 공식 근거를 보존했으며 이번 수정에서 새로 조회하지 않았다.','',
'공식 치수·설치 규칙·호환표·정식 판정 함수가 유지됐음을 `appearance-r2-installation-freeze.json`으로 확인했다. 실제 피벗·최대 개방각·손잡이 돌출·공식 전체 회전 범위는 여전히 null이다. 사진으로 조정한 문 중심·림·곡면과 115°/120° 자세는 시각화 전용이다.','',
'WMKITG/WMKITE의 정확 장착 변환·완료 높이·전면 정렬, 현장 반입·전원·급수·배수·호스/플러그 여유·수평·단차·벽 고정·서비스 접근은 계속 보류한다. 배수·전원 미입력이나 추정 개폐값으로 실제 설치 적합을 만들지 않는다. 공식 단품 열린 깊이 1410/1380mm를 직렬 설치의 필요 깊이로 대입하지 않았다.','',
'## 남은 외관 차이','']
for r in reviews:
    lines.append(f"- {r['sku']}: "+' / '.join(r['remaining_differences']))
lines += ['',
'## 납품과 재개','',
'R1 기록·비교 이미지·QA는 `history/r1/`에 보존한다. R2는 웹 패키지와 편집 원본 패키지를 `output/lg-laundry-20261203-r2/`에 분리하고, ZIP CRC와 내부 SHA-256 목록을 검사한다. 완료 집계·단계·미검수 조건은 `progress.json`, 패키지 경로·크기·해시는 `packages.json`, 적용·복원 방법은 `README-KO.md`, 다음 작업은 `NEXT.md`를 읽는다.','']
(D/'appearance-r2-report.md').write_text('\n'.join(lines),'utf8')
print('APPEARANCE_R2_REPORT_WRITTEN')
