# LG TV LCD-STD-55-65-85 — 웹개발자 적용 안내 (v01)

이 묶음은 **개발 환경 검수용 전달본**입니다. 운영(housetwin 배포)·index.json 에는 반영하지 않았습니다.

| 항목 | 값 |
|---|---|
| 대상 SKU | 55NU850BES.AKRG, 65NU850BES.AKRG, 65QNED8MBES.AKRG, 65QNED65BBS.AKRG, 65NU850BEW.AKRG, 65QNED8MBEW.AKRG, 85QNED8MBES.AKRG, 85NU850BEW.AKRG, 85QNED8MBEW.AKRG (9개) |
| GLB | `web/LCD-STD-55-65-85-55-stand.glb`, `web/LCD-STD-55-65-85-65-stand.glb`, `web/LCD-STD-55-65-85-65-wall.glb`, `web/LCD-STD-55-65-85-85-stand.glb`, `web/LCD-STD-55-65-85-85-wall.glb` (텍스처 내장, 카메라·조명 없음) |
| 공통 형상 | 같은 크기의 SKU 는 몸체(화면·앞 테두리·턱·뒷면 덮개·골·가운데 판·아래 띠·단자부·조이스틱)가 같다. 스탠드형 GLB 에만 양끝 다리. 로고 데칼 재질만 SKU 별 variant. 크기마다 GLB 가 따로이며 골 수·판 크기·VESA 가 다르다 |
| 묶은 근거 | 같은 크기끼리 라인(NU850·QNED8M·QNED65)이 달라도 사양표 값 동일(55: 1228×715×70.8 / 65: 1447×838×70.8 / 85: 1890×1088×72.4), 65NU850·65QNED8M 큰 사진 m04~m07 같음, 65QNED65 옆 단면 같음, 스탠드 SB-85DO 계열(5550·65·85). 그룹 1 75형과 같은 구성(가로 골, 가운데 판, 아래 띠, 양끝 ㅅ자 다리) |
| 브라우저 검수 | GLB 검사로 대신함(통과) — 브라우저 로더 검사는 그룹 1 LCD-STD-75 에서 스탠드형·벽걸이형 모두 통과, 편집기 배치는 미실시 (`qa/web-check.json`) |

## 1. 복사할 파일
1. `web/LCD-STD-55-65-85-55-stand.glb`, `web/LCD-STD-55-65-85-65-stand.glb`, `web/LCD-STD-55-65-85-65-wall.glb`, `web/LCD-STD-55-65-85-85-stand.glb`, `web/LCD-STD-55-65-85-85-wall.glb` → `apps/web/models/products/`
2. `apps/web/models/products/index.json` 의 `models` 에 항목을 **더합니다**. 파일 전체를 바꾸지 마세요.

### 키 규칙 (결정 필요)
- 지금 index.json 키는 model_name(…NA/…EA)입니다. 그런데 이 그룹은 **같은 model_name 에 스탠드형·벽걸이형 GLB 가 둘** 있습니다
  (65NU850BENA: 65NU850BES·65NU850BEW, 65QNED8MBEA: 65QNED8MBES·65QNED8MBEW, 85QNED8MBEA: 85QNED8MBES·85QNED8MBEW).
- 제안: 키 = SKU 코드(전체 코드에서 `.AKRG` 뺀 것). 아래가 `housetwin-index-entry.json` 의 `models` 입니다.

```json
"55NU850BES": {"file": "LCD-STD-55-65-85-55-stand.glb", "variant": "55NU850BES.AKRG", "layout": "handoff", "bbox_mm": {"w": 1228, "h": 776, "d": 230}},
"65NU850BES": {"file": "LCD-STD-55-65-85-65-stand.glb", "variant": "65NU850BES.AKRG", "layout": "handoff", "bbox_mm": {"w": 1447, "h": 901, "d": 269}},
"65QNED8MBES": {"file": "LCD-STD-55-65-85-65-stand.glb", "variant": "65QNED8MBES.AKRG", "layout": "handoff", "bbox_mm": {"w": 1447, "h": 901, "d": 269}},
"65QNED65BBS": {"file": "LCD-STD-55-65-85-65-stand.glb", "variant": "65QNED65BBS.AKRG", "layout": "handoff", "bbox_mm": {"w": 1447, "h": 901, "d": 269}},
"65NU850BEW": {"file": "LCD-STD-55-65-85-65-wall.glb", "variant": "65NU850BEW.AKRG", "layout": "handoff", "bbox_mm": {"w": 1447, "h": 838, "d": 70.8}},
"65QNED8MBEW": {"file": "LCD-STD-55-65-85-65-wall.glb", "variant": "65QNED8MBEW.AKRG", "layout": "handoff", "bbox_mm": {"w": 1447, "h": 838, "d": 70.8}},
"85QNED8MBES": {"file": "LCD-STD-55-65-85-85-stand.glb", "variant": "85QNED8MBES.AKRG", "layout": "handoff", "bbox_mm": {"w": 1890, "h": 1148, "d": 362}},
"85NU850BEW": {"file": "LCD-STD-55-65-85-85-wall.glb", "variant": "85NU850BEW.AKRG", "layout": "handoff", "bbox_mm": {"w": 1890, "h": 1088, "d": 72.4}},
"85QNED8MBEW": {"file": "LCD-STD-55-65-85-85-wall.glb", "variant": "85QNED8MBEW.AKRG", "layout": "handoff", "bbox_mm": {"w": 1890, "h": 1088, "d": 72.4}}
```

- model_name 키를 그대로 쓰려면 키당 하나만 둘 수 있으니 스탠드형을 기본으로 두고 벽걸이형은 따로 정해 주세요.
- 기존 `65QNED65BBA` 항목(`65QNED65BBA-reuse-r1-ba5c1c.glb`, 1447×901×269, 스탠드형)은 **바꾸지 않았습니다**. 이번 `65QNED65BBS` 는 새 65형 스탠드 GLB 의 variant 로 제안만 합니다(교체 여부는 웹개발자 결정).
- 앱은 카탈로그 이름에 "벽걸이"가 있으면 벽 부착(mount_kind wall)으로 놓습니다. 벽걸이형 SKU 를 카탈로그에 넣을 때 이름을 확인하세요.

## 2. 좌표·단위
- GLB: m, Y 위, 정면(화면) +Z, 배율 1. **단위 변환이나 축 회전을 더 하지 마세요.**
- 스탠드형: 원점 = 바닥(다리 밑면) 가운데. 다리만 y=0 에 닿습니다. 다리 발판 앞뒤 230·269·362 mm 의 가운데가 z=0 이라 몸체는 z 로 치우쳐 있습니다(사양표 깊이 230·269·362 = 다리 앞뒤 끝).
- 벽걸이형: 원점 = 본체 아래 끝 가운데, 뒤 가운데 판(벽에 닿는 면)이 z = -35.4 mm(65형) · -36.2 mm(85형). 앱 wallmount.js 가 물건 가운데를 벽 + d/2 에 두므로 뒷면이 벽에 붙습니다.
- 벽걸이 거치대(OLW480A, 벽밀착 여부 미확인; WB24GCA, 벽밀착) 형상과 벽~뒷면 거리는 공식 자료에 없어 넣지 않았습니다(`wall_projection_depth_mm: null`).

## 3. 색·로고 연결
- GLB 마다 `KHR_materials_variants` 이름 = 전체 SKU. 순서는 `metadata/family.json` 의 outputs[].variants.
- 바뀌는 것은 턱 위 로고 데칼(`Logo`) 재질 `<전체 SKU>__logo` 하나입니다(NU850 = LG 마크, QNED8M·QNED65 = LG QNED 글자). 몸체 재질(stand_dark, tv_back, tv_chin, tv_frame, tv_plate, tv_port, tv_screen)은 공통입니다.
- 재질 이름은 앱 `surface.js` 가 덮어쓰는 패턴(`glass`, `finish`, `__case_finish`, `__door_finish`, `__trim_finish`, `__panel_`)과 겹치지 않습니다.

## 4. 설치 규칙 연결
- `metadata/installation/<SKU>.json`: 사양표 치수·무게·VESA 300×200·400×400, 설명서(쪽 번호 포함) 문구. 스탠드형은 천장·옆벽 10 cm, 뒷벽 10 cm(“모델별로 상이할 수 있습니다”), 가구 가장자리에 걸치지 않기. 벽걸이형은 벽 재질 예시(콘크리트·자연석·조적 벽돌)와 설명서 문구 '벽밀착 벽걸이로 설치한 경우 벽에 밀착'(거치대가 벽밀착형인지는 확인 못 한 것 있음).
- 공식 자료에 없는 값은 `value: null` + `reason` (VESA 나사 규격, 벽 돌출 깊이, 벽걸이 주변 간격 숫자). 추정값으로 채우지 마세요. VESA 구멍 높이는 사진 추정으로 표시했습니다.
- 판정 참고 구현: `integration/install_check.py` (`evaluate(rules, site, config)`). 결과는 **'적합 후보'가 최고**입니다. 시험 결과는 `qa/installation-tests.json`.

## 5. 테스트 방법
1. 샘플 집 거실 가구 위에 스탠드형(예: 55NU850BES)을 놓고 크기 1.228×0.776×0.230 m, 다리만 가구 윗면에 닿는지, 화면이 방 쪽(+Z)인지 봅니다.
2. 벽에 벽걸이형(예: 65QNED8MBEW)을 붙이고 크기 1.447×0.838×0.071 m, 뒷면이 벽에 붙는지 봅니다.
3. SKU 를 바꿔 턱 오른쪽 로고(LG 마크 / LG QNED)가 바뀌는지, 새로고침 뒤 SKU 가 유지되는지 봅니다.
4. 이 그룹은 브라우저 검수 대신 GLB 검사로 대신했습니다(스탠드형·벽걸이형 로더 검사는 그룹 1 에서 통과, `qa/web-check.json`). 등록 뒤 위 1~3과 편집기 배치를 확인해 주세요.

## 6. 되돌리기
- index.json 에 더한 키를 지우고 GLB 파일을 지우면 끝입니다(기존 항목은 바꾸지 않았음).

## 7. 확인하지 못한 것
- 앱 편집기에서의 배치·새로고침 유지 (`qa/web-check.json` editor_placement).
- 화면 반사·뒷면 광택이 웹 조명에서 사진처럼 보이는지: Blender Cycles 렌더로만 비교했습니다.
- 벽걸이 거치대 치수·벽 돌출 깊이 (공식 자료 없음).
