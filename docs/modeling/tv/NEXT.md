# TV 다음 작업

- **상태 (2026-12-04):** 그룹 1 `LCD-STD-75`, 2 `LCD-STD-55-65-85`, 3 `32LB650`, 4 `86MRGB83`, 5 `OLED77C6-WALL`, 6 `115QNED90` v01 완료 — 이번 대상 20개 SKU 모두. TV 파이프라인 `tools/modeling/tv/` 는 여러 크기·스탠드형만·벽걸이형만·골 없는 몸체·VESA 여러 규격·ㄱ자 단자를 지원한다. 설명서·사진은 `_local/lge/tv/` 에 저장해 두었다.
- **다음 그룹:** 없음(6개 그룹 완료). 남은 일은 아래 '공식 자료에 없거나 확인이 남은 값'·편집기 배치 검수·웹 키 규칙 결정(웹개발자). push·병합·웹 배포는 하지 않았다.

## 그룹 1 결과 (LCD-STD-75 v01, 2026-12-03)
- GLB: `LCD-STD-75-stand.glb` 1669×1026×361 mm (87 KB, variant 75NU850BES·75QNED8MBES), `LCD-STD-75-wall.glb` 1669×963×72.15 mm (74 KB, variant 75NU850BEW·75QNED8MBEW·75QNED65BBW). 벽걸이 깊이 +0.05 는 로고 데칼, 몸체 편차 0.
- QA: 치수 최대 편차 0.05 mm, 설치 경계 시험 통과(스탠드 15·벽걸이 11 사례/SKU), 외관 91점(5개 모두), 웹 검수는 로더 검사만 통과 — 편집기 배치는 로컬에 usd-core·python-multipart 가 없어 못 함(설치는 다운로드라 사용자 승인 필요, `qa/web-check.json`).
- 전달: `_local/dist/HouseTwin-LG-TV-LCD-STD-75-{web,source}-v01.zip` (풀어 검사 통과). index.json 은 바꾸지 않았고 **키 규칙(SKU 코드 키 제안)은 웹개발자 결정** (`integration/housetwin-index-entry.json`).
- 남은 확인: 벽걸이 거치대 WB24GCA 치수·벽 돌출 깊이(공식 자료 없음, null), VESA 나사 규격(null), 편집기 배치 검수.

## 그룹 2 결과 (LCD-STD-55-65-85 v01, 2026-12-04)
- GLB 5개: `-55-stand` 1228×776×230 (79 KB), `-65-stand` 1447×901×269 (86 KB), `-65-wall` 1447×838×70.85 (72 KB), `-85-stand` 1890×1148×362 (85 KB), `-85-wall` 1890×1088×72.45 (76 KB). 벽걸이 깊이 +0.05 는 로고 데칼.
- QA: 치수 최대 편차 0.05 mm(몸체 0), 설치 경계 시험 통과(크기별 가구·거치대 기준값), 외관 91점(85QNED8MBES 만 90: 85형 스탠드 사진이 없어 다리 단면은 75형 단면을 높이 60/63·깊이 362/361 로 맞춤), 웹 검수는 GLB 검사로 대신(`qa/web-check.json`).
- 사진: 65QNED65BBA 갤러리는 다른 모델 사진 → 몸체 65NU850BENA, 로고만 65QNED65BBA. 85QNED8MBEA 갤러리는 75형 렌더 재사용 → 몸체 85NU850BENA(벽걸이), 로고는 65QNED8MBEA. 85형 아래 띠의 단자 옆 홈은 `bottom_band.notches`.
- 전달: `_local/dist/HouseTwin-LG-TV-LCD-STD-55-65-85-{web,source}-v01.zip`. 기존 index 항목 65QNED65BBA 는 바꾸지 않음.
- 남은 확인: OLW480A·WB24GCA 치수·벽 돌출 깊이(null), 55형 벽걸이 부품(사양표 없음, null), VESA 나사 규격(null), 편집기 배치 검수.
- 공용 스크립트에 추가된 선택 키(없으면 그룹 1 동작): `photos.by_size.<크기>.{frame,oblique_cam}`, SKU `logo_photo_model`·`logo_photo_size`, `bottom_band.notches`, `installation.{stand,wall}_test_base_by_size`, `appearance.by_output`, `texts.web_test_note`·`sources_photo_note`, `index_entry.existing_note_md`. 사진 구도 맞춤은 `_local/work/LCD-STD-55-65-85/meas/fit_oblique.py` 를 참고.

## 그룹 3 결과 (32LB650 v01, 2026-12-04)
- GLB: `32LB650-stand.glb` 719×456×180 mm (76 KB, variant 32LB650BES). 치수 편차 0, 설치 시험 통과, 외관 90, 웹 검수는 GLB 검사로 대신.
- 형상: 그룹 1 과 같은 구성(가로 골 위 2 + 판 좌우 3, 둥근 가운데 판 208 폭, 아래 띠, 다리 덮개, ㅅ자 다리)이지만 위 기울기 90 mm·좌우 60 mm, 조이스틱·로고가 턱 가운데. 옆 사진 몸체 깊이 72.8 → 사양 71 로 깊이만 비율 보정(다리 앞뒤 180.1 은 사양과 같음).
- 감점: 위 기울기 곡선을 평면 근사(≤3.5 mm), 판 계단 경사 생략 → 옆 실루엣 차이 3.3%.
- 공식 자료 없음: 스탠드 부품명(null), VESA 나사(null). 이번 대상에 벽걸이 SKU 없음.
- 공용 스크립트 추가(선택 키): `housing.side_taper_w`, `ribs.upper_z`(기울기 위 골의 [밑, 꼭대기] z_s), `texts.logo_note`·`logo_test_note`. `package_family.py` 는 벽걸이형 출력·model_name 겹침이 없으면 그 줄을 뺀다(그룹 1·2 글은 같음, ZIP 은 바뀐 install_check.py 를 담아 다시 만듦).

## 그룹 4 결과 (86MRGB83 v01, 2026-12-04)
- GLB: `86MRGB83-stand.glb` 1929×1174×359 mm (86 KB, variant 86MRGB83BES), `86MRGB83-wall.glb` 1929×1108×51.95 mm (45 KB, variant 86MRGB83BEW). 벽걸이 깊이 +0.05 는 로고 데칼, 몸체 편차 0. 설치 시험 통과, 외관 91(둘 다), 웹 검수는 GLB 검사로 대신(노드는 그룹 1 의 부분집합 — 골·아래 띠 없음).
- 형상: 위 얇은 평판(20.05, 위에서 502.5 mm 까지) + 아래 몸체(51.6, 폭 1888 — 뒷면 사진의 밝기 경계 |x| 944, 그 바깥 944~960 은 기울어진 옆면). 다리는 몸체 뒤로 h 221 까지 올라가는 기둥 포함, 앞뒤 357.5 → 사양 359 로 비율 보정. 조이스틱 왼쪽 아래(x -637), 로고 턱 가운데.
- 사진: 86MRGB83BEA 스탠드형 페이지 사진뿐 → 벽걸이 SKU 는 몸체만 비교(옆 구도 차이 20.9% 는 다리).
- 공식 자료 없음: WB24GDC 치수·벽밀착 여부·벽 돌출 깊이(null), VESA 나사(null).
- 공용 스크립트 추가(선택 키, 없으면 그룹 1 동작): `ribs` 빈 목록이면 Ribs 없음, `bottom_band`·`leg_covers` null 이면 없음, `rear_plate.z0`(판 앞면 깊이, 기본 30). `package_family.py`: 거치대 '벽밀착' 표시는 spec `wall_part` 가 `(벽밀착 벽걸이` 로 확인된 것만(그룹 2 65형 OLW480A 글이 '벽밀착' 이라 잘못 적혀 있던 것을 '벽밀착 여부 미확인' 으로 고침).
- 그룹 1 다시 돌림(fusion→inspect): 두 GLB 크기·노드 bbox 동일, 벽걸이 GLB 바이너리(정점) 동일. 다만 커밋돼 있던 그룹 1 벽걸이 GLB 는 재질값을 바꾸기 전 빌드라 턱·화면 색이 build-config 와 달랐음(턱 rgb 46·metal 0.4 → 40·0.15, 화면 rgb 18 → 10). 새 빌드로 바꾸고 벽걸이 렌더·QA·ZIP 을 다시 만듦(외관 91 그대로, XOR 같음). README·family.json 의 스탠드 GLB 바이트·sha 도 커밋 파일과 맞게 고침(87,192 → 87,196).

## 그룹 5 결과 (OLED77C6-WALL v01, 2026-12-04)
- GLB: `OLED77C6-wall.glb` 1711×982×47.15 mm (42 KB, variant OLED77C6QW). 깊이 +0.05 는 로고 데칼(투명), 몸체 편차 0. 설치 시험 통과, 외관 90, 웹 검수는 GLB 검사로 대신.
- 형상: 얇은 판 7.26(위에서 352 mm 까지) + 수직 계단 + 뒤 상자(1143 폭, 46.8) + 아래 가운데 조각(85.6×6, 조이스틱 자리). 옆 사진 상자 깊이 48.0 → 사양 47.1 로 깊이만 비율 보정. 골·띠·다리 없음.
- 로고: 사진(m04·m07) 앞면에 로고가 없어 글자 없는 투명 데칼(`logos.none`)로 variant 구조만 유지.
- 사진 구도: 옆 사진 가운데가 몸체 앞뒤 가운데가 아님(앞끝 977 px) → frame `wall_center.z` 6.6. 처음 -0.3 으로 두어 옆 XOR 30% 였던 것을 고쳐 4.3%(판 두께가 비교 해상도에서 1~2 px).
- 감점: 얇은 판 뒷면 돌 무늬(평균 밝기만), 상자 아래 들어간 판·통풍 구멍·라벨 없음, 렌더에서 상자 옆 그림자 줄(조명, 형상 아님).
- 공식 자료 없음: OLW480A 치수·벽밀착 여부·벽 돌출 깊이(null), VESA 나사(null). 사진은 다른 SKU 폴더(md10770860) 것이라 Q·S 색 차이는 확인 못 함.
- 공용 스크립트: `package_family.py` 가 스탠드형 출력이 없으면 스탠드 좌표·설치 문장·다리 재질을 뺀다(그룹 1~4 글은 같음, 소스 ZIP 크기만 바뀜). spec `stand: null` 이 가능.

## 그룹 6 결과 (115QNED90 v01, 2026-12-04)
- GLB: `115QNED90-stand.glb` 2565×1524×465 mm (82 KB, variant 115QNED90BS), `115QNED90-wall.glb` 2565×1469×58.95 mm (60 KB, variant 115QNED90BW). 몸체 편차 0, 설치 시험 통과, 외관 90(둘 다), 웹 검수는 GLB 검사로 대신.
- 스탠드 높이: 사양표·m02 치수 그림 '1,524mm~1,554mm'(두 단계). 공식 사진 위치가 낮은 단계(m04 바닥~위 997 px / 0.6542 = 1524.0)라 GLB 는 1524. 높은 단계 1554 는 사진이 없어 만들지 않음(`official.with_stand_note`, 설치 규칙 `product_mm.with_stand_note`).
- VESA: 설명서 4쪽 1000×700·1000×500, M8 4개(공식). 뒷면 구멍 6개(아래 줄 공유, 사진 m06 높이 524.5·1024.5·1224.5). 설치 규칙 `vesa.options`, 나사 `screw: M8`.
- 형상: 평평한 몸체 58.9(옆 59.9 → 깊이 비율 보정), 옆면 회색 금속(앞 테두리 고리를 z_s 48 까지, 재질 tv_frame 150), 뒷판 z_s 40~58.6, ㄱ자 단자 홈(사각 2개), 판형 다리(발판 465×14.5, 뒤 팔, 몸체 뒤 받침 기둥 h 246). 로고 턱 오른쪽 끝 'LG QNED'.
- 감점: 통풍 구멍 줄 2개·바깥 구멍 2개·작은 사각·라벨 없음, 위 끝 3.5 mm 얇은 턱 생략, 옆면 회색이 뒤 10 mm 는 어두움, 1554 단계 없음.
- 공식 자료 없음: 스탠드 부품명(null), WB26GEA 치수·벽밀착 여부·벽 돌출 깊이(null). 2.5 m 급이라 웹 방 배치에서 크기 확인 필요(targets check_first).
- 공용 스크립트 추가(선택 키, 없으면 그룹 1~5 동작): `official.vesa_options_mm`+`vesa_holes.patterns`(규격 여럿, 겹치는 구멍 한 번), `vesa_holes.screw`·`screw_count`(설명서에 있을 때), `port_recess.more`(단자 홈 사각 추가), `official.with_stand_note`. `blender_render_qa.py`: 반사판 폭은 몸체가 2 m 넘을 때만 몸체 폭 + 0.2 m(115형 화면 양끝이 검게 비치던 것). `package_family.py`: 나사 규격이 있으면 '공식 자료 없는 값' 목록에서 뺌.
- 그룹 1 다시 돌림(fusion→inspect): 두 GLB sha256 이 커밋된 파일과 같음. 그룹 1~5 qa 결과(치수·설치 시험·외관) 그대로, 패키지 매니페스트는 바뀐 install_check.py 만 다름.

## 파이프라인 쓰는 법 (그룹 2부터)
1. `models/lg/tv/<FAM>/metadata/geometry-spec.json` 의 `sizes["55"|"65"|"85"]` 에 크기별 값을 넣는다. 형식은 LCD-STD-75 의 `sizes["75"]` 를 그대로 따른다(공식값 + 사진 추정 `estimated: true` + `basis`, 모르면 null + reason). 골 위치·다리 profile·로고 위치 등은 **크기마다 사진에서 다시 잰다**(확대/축소 금지).
2. `metadata/build-config.json`: `outputs`(크기×설치 = GLB 하나, 예 `{"id": "LCD-STD-55-65-85-65-stand", "size": "65", "install": "stand", "skus": [...]}`), `skus`, `photos`(크기별 사진 구도 frame·oblique_cam 은 **다시 측정**), `installation`(설명서 쪽), `package` 를 LCD-STD-75 를 복사해 고친다. 재질·로고·rubric 은 그대로 쓸 수 있다.
3. 전체 실행: `python tools/modeling/tv/run_family.py <FAM>` (단계 logo, fusion, reopen, blender, inspect, render, compare, qa, package). 일부: `run_family.py <FAM> blender,inspect --only <출력 id>`. 로그·비교 이미지는 `_local/work/<FAM>/`, contact sheet 는 `_local/work/<FAM>/qa_compare/contact-sheet.jpg` 한 장만 본다.
4. 설치 규칙 JSON 은 `python tools/modeling/tv/install_rules.py <FAM>` (targets.json + spec 에서 생성). 설명서 쪽 번호는 build-config `installation.manual_pages`.
5. Fusion MCP Server(포트 27182)와 Blender 5.3(`BLENDER` 환경 변수)이 필요하다. 웹 검수는 스탠드·벽걸이 모두 그룹 1에서 로더 검사를 했으니 GLB 검사로 대신해도 된다(편집기 배치는 usd-core 설치 승인 뒤).

## 선정 규칙 (2026-12-03 조회)
lge.co.kr TV 목록의 설치타입 필터(벽걸이형 150개·스탠드형 151개) × 정렬(최신순·판매량순 = 구매 많은순) 4개 목록에서 각각 상위 5개 SKU. 겹침 0건이라 20개. 경계(제외한 것)와 상위 10 목록은 `targets.json` `selection_rule`.

## 이번 대상 20개
| 목록 | SKU (순위 순) |
|---|---|
| 스탠드형 최신순 | 85QNED8MBES, 65QNED8MBES, 75QNED8MBES, 115QNED90BS, 86MRGB83BES |
| 벽걸이형 최신순 | 85QNED8MBEW, 75QNED8MBEW, 65QNED8MBEW, 115QNED90BW, 86MRGB83BEW |
| 스탠드형 판매량순 | 32LB650BES, 75NU850BES, 65NU850BES, 65QNED65BBS, 55NU850BES |
| 벽걸이형 판매량순 | 75NU850BEW, 85NU850BEW, 75QNED65BBW, OLED77C6QW, 65NU850BEW |

## 그룹 표 (한 줄에 한 그룹)
| 순서 | family_id | SKU(수) | GLB 예상 | 상태 | 한 줄 요약 |
|---|---|---|---|---|---|
| 1 | LCD-STD-75 | 75NU850BES·BEW, 75QNED8MBES·BEW, 75QNED65BBW (5) | 2 (75 S/W) | 완료 (v01, 외관 91) | 표준 LCD 몸체 1669×963×72.1, 파이프라인 처음 만듦 |
| 2 | LCD-STD-55-65-85 | 55NU850BES, 65NU850BES·BEW, 65QNED8MBES·BEW, 65QNED65BBS, 85NU850BEW, 85QNED8MBES·BEW (9) | 5 | 완료 (v01, 외관 90~91) | 1번 몸체의 다른 크기(파라미터만 교체) |
| 3 | 32LB650 | 32LB650BES (1) | 1 | 완료 (v01, 외관 90) | 719×430×71 소형, VESA 100×100 |
| 4 | 86MRGB83 | 86MRGB83BES·BEW (2) | 2 | 완료 (v01, 외관 91) | 매끈한 2단 뒷면, 51.9 mm, VESA 600×400 |
| 5 | OLED77C6-WALL | OLED77C6QW (1) | 1 | 완료 (v01, 외관 90) | 얇은 올레드 + 아래 상자, 벽걸이만 |
| 6 | 115QNED90 | 115QNED90BS·BW (2) | 2 | 완료 (v01, 외관 90) | 초대형 회색 테두리, 판형 다리, 높이·VESA 값 2개씩 |

자기 그룹의 근거·SKU별 규격·설명서 주소만 읽는다(괄호 안 숫자는 순서-1):

```
python -X utf8 -c "import json;t=json.load(open('docs/modeling/tv/targets.json',encoding='utf-8'));print(json.dumps(t['groups'][0],ensure_ascii=False,indent=1))"
```

## 한 그룹에 여러 크기를 넣는가
- 같은 몸체(NU850·QNED65·QNED8M)는 라인이 달라도 같은 크기면 사양표 값이 같고 사진 외형도 같아 GLB를 공유한다.
- 크기가 다르면 치수·VESA·다리 간격이 달라 크기마다 GLB가 필요하다. 확대/축소하지 않고 크기별 spec 값으로 만든다. 코드가 같으므로 한 가족 코드에 크기 파라미터를 두고, 첫 세션 부담 때문에 75형(1번)과 55·65·85형(2번)을 나눴다.

## TV 파이프라인에 필요한 부위 (그룹 1 에서 `tools/modeling/tv/` 로 만듦. 7번 거치대는 공식 치수가 없어 넣지 않음)
1. 화면 패널(꺼진 검정 유리, 단일 재질)
2. 앞 베젤·옆 테두리(얇은 프레임, 아래 턱), 하단 중앙 로고·센서부(사진 확인)
3. 뒷면 덮개: 위 얇은 부분 + 아래 두꺼운 부분, 가로 골, 가운데 판
4. VESA 구멍 4개(사양표 간격, 높이 위치는 사진 추정)
5. 단자 영역 홈(뒷면 아래 한쪽), 전원선 인입부
6. 스탠드: 양끝 다리 2개(SB-85DO 계열), 사양표 스탠드 W×D·포함 높이를 만족
7. 벽걸이 거치대(WB24GCA·OLW480A 등): 공식 치수를 구한 경우에만 별도 노드, 없으면 넣지 않는다

## 인덕션 파이프라인과 다른 점
- 한 몸체에서 **스탠드형·벽걸이형 2개 출력**. bbox 기준: 스탠드형 = '스탠드 포함크기', 벽걸이형 = '스탠드 제외크기'.
- 설치 QA: 빌트인 타공 대신 **가구 위 다리 접지(바닥 평면·다리 폭·깊이)** 와 **벽면 VESA 부착(뒷면 평면·구멍 간격)**.
- 색 variant·유리 인쇄 배치가 거의 없다. 대신 **옆·뒤 단면 형상**이 외관 점수를 좌우하므로 비교 구도에 옆·뒤를 꼭 넣는다.
- 가족 하나가 크기 여러 개를 갖는다(`run_family.py` 의 가족=GLB 1개 가정과 다름). 크기 파라미터를 처음부터 넣는다.
- 원점·축·`layout: "handoff"` 규약은 인덕션 `build-config.json` 과 jiye index 를 확인해 맞춘다.

## 웹 카탈로그 현황 (origin/jiye a438eeb, 읽기만)
- 20개 중 기존 키는 2개뿐: `65QNED65BBA` → `65QNED65BBA-reuse-r1-ba5c1c.glb` (1447×901×269), `75QNED65BBA` → `QNED75-65B-b29-8fcc61.glb` (1669×1026×361, variant `75QNED65BBS.AKRG`, `75QNED65BNA` 와 파일 공유라 지우지 않는다).
- 나머지 18개 SKU(11개 model_name)는 키가 없다.
- **정할 것:** 키가 model_name(…NA)인데 스탠드형·벽걸이형 model_name 이 같다. 등록 방식을 웹개발자와 정해야 한다. 75QNED65BB 는 대상이 벽걸이형(BBW)인데 기존 항목은 스탠드형이다.

## 저장해 둔 파일 (2026-12-03 사용자 승인, 다시 받지 않는다)
| 묶음 | 위치 | 개수·크기 |
|---|---|---|
| 사용설명서 PDF | `_local/lge/tv/manuals/<model_name>/` | 13개, 26.2 MB (내용은 7종) |
| 갤러리 큰 사진 m01·02·04·05·06·07 | `_local/lge/tv/gallery/<model_name>_large-mNN.jpg` | 78장, 4.5 MB (원본 바이트는 WebP) |

- 파일별 출처·sha256 은 `_local/lge/tv/downloads.json`, SKU별 경로는 `targets.json` `local_files`.
- 스탠드형이 대상인 model_name 은 스탠드형 페이지 사진, 85NU850·75QNED65BB·OLED77C6 은 벽걸이형 페이지 사진이다.
- **설명서에는 치수 도면이 사실상 없다**(짧은 공통 설명서, 115QNED90 4쪽의 VESA 표 정도). 다리 위치·VESA 구멍 위치·단면은 사진 m02·05·06 추정이 기본이다.
- **설치 퀵 가이드는 받지 않았다**(사용자 선택). 그룹 세션에서 조립 도면이 꼭 필요하면 그때 사용자에게 다시 묻는다. 주소는 `targets.json` `manual.install_quick_guide_pdf` (86MRGB83·QNED8M 은 목록에 없음).

## 공식 자료에 없거나 확인이 남은 값
- 벽걸이 장착 상태의 벽면 돌출 깊이: 사양표에 없음(`wall_projection_depth_mm: null`).
- 115QNED90: 스탠드 포함 높이 1524~1554(m02 치수 그림, 두 단계). GLB 는 사진 위치 1524, 1554 단계 형상은 사진 없음. VESA 는 1000×700·1000×500 두 규격(M8 4개, 설명서 4쪽) → 구멍 6개로 둘 다 표현.
- 32LB650BES·115QNED90BS: 상세 페이지에서 스탠드 부품명을 찾지 못함.
- VESA 구멍의 높이 위치, 다리 위치·두께, 뒷면 단차 치수: 사양표와 저장한 설명서에 없음 → 사진 추정으로 표시.
- 외형 같음 판정은 갤러리 저해상도 눈 비교다. 그룹 1에서 큰 사진으로 다시 대조한다.

## 토큰 절약 방식 (인덕션과 같음, TV용)
1. **그룹 하나 = 새 세션 하나.** 이 파일, `progress.json`, `targets.json` 의 자기 그룹만 읽고 시작한다.
2. **Fusion 이 한 대라 그룹 세션은 동시에 하나만.**
3. **스크립트는 그룹 1에서 한 번 만들고 재사용.** 이후 그룹은 geometry-spec·build-config(와 설치 규칙)만 새로 쓴다. 인덕션 `tools/modeling/induction/` 의 단계 구조(run_family: 단계별 실행, 결과는 파일, 한 줄 요약, 로그는 `_local/work/<FAM>/`)를 복사해 시작한다. 인덕션 파일은 고치지 않는다.
4. **설명서는 필요한 쪽만.** 벽걸이·스탠드·규격 쪽만 읽는다.
5. **이미지는 contact sheet 한 장만 본다.** 문제가 있는 구도만 따로 연다.
6. **웹 검수는 설치 방식이 새로울 때만 브라우저로** (스탠드형 첫 번, 벽걸이형 첫 번). 나머지는 GLB 크기·구조 검사.
7. 단순 반복 수집은 저렴한 모델 서브에이전트에 맡길 수 있다(결과는 JSON).

## 정해진 방식
- 브랜치 `taeboshim`. 로컬 커밋은 단계마다, push는 매번 확인 후. 다른 브랜치는 읽기만, 냉장고·다른 팀원 파일은 고치지 않는다.
- 완료 기준: 치수 QA, 설치 QA, 외관 90점 이상.
- LG PDF·사진은 `_local/` 에만. 레포에는 링크와 값만. 파일 다운로드는 사용자 승인 후.
- 모델 위치: `models/lg/tv/<family_id>/{source,web,metadata,references,qa,integration}`. 문서: `docs/modeling/tv/`.
