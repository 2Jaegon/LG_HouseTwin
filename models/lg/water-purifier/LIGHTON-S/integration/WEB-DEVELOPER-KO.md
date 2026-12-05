# LG 정수기 LIGHTON-S — 웹개발자 적용 안내 (v01)

이 묶음은 **개발 환경 검수용 전달본**입니다. 운영(housetwin 배포)·index.json 에는 반영하지 않았습니다.

| 항목 | 값 |
|---|---|
| 대상 SKU | WD121MCB.AKOR, WD221MCB.AKOR (2개) |
| GLB | `web/LIGHTON-S-desk.glb` (텍스처 내장, 카메라·조명 없음, meshopt 압축 안 함) |
| 공통 형상 | 2개 SKU 같은 몸체(흰 몸체·베이지 앞판·출수 큐브·크롬 노즐·밑판)와 같은 색(카밍 베이지). 윗면 조작부 인쇄만 SKU variant |
| 묶은 근거 | 사양표 132×358×230 두 SKU 같음, 갤러리 사진 형상 같음. 정수전용(WD121MCB, 4.6 kg)과 온정(WD221MCB, 5.3 kg)은 윗면 버튼 줄 수만 다름 |
| 브라우저 검수 | GLB 검사로 대신함(통과) — 같은 설치 방식의 브라우저 로더 검사는 DESK-168 에서 통과, 편집기 배치는 미실시 (`qa/web-check.json`) |

## 1. 복사할 파일
1. `web/LIGHTON-S-desk.glb` → `apps/web/models/products/`
2. `apps/web/models/products/index.json` 의 `models` 에 아래 항목을 **더하거나 바꿉니다**. 파일 전체를 바꾸지 마세요. 키 = 카탈로그 sku.

```json
"WD121MCB": {"file": "LIGHTON-S-desk.glb", "variant": "WD121MCB.AKOR", "layout": "handoff", "bbox_mm": {"w": 132, "h": 358, "d": 292}},
"WD221MCB": {"file": "LIGHTON-S-desk.glb", "variant": "WD221MCB.AKOR", "layout": "handoff", "bbox_mm": {"w": 132, "h": 358, "d": 292}}
```

- 이 그룹 SKU 는 index.json 에 기존 항목이 없습니다(새 키). 카탈로그(`data/catalog/products.json`)에는 같은 sku 가 있습니다.

## 2. 좌표·단위
- GLB: m, Y 위, 정면 +Z, 배율 1. **단위 변환이나 축 회전을 더 하지 마세요.**
- 원점 = bbox 바닥 가운데(밑판 y=0, x 가운데, 큐브 포함 깊이 292 의 가운데 z=0). 본체 뒷면 z = -146, 본체 앞면 z = +84, 출수 큐브 앞면 z = +146 mm.
- 카탈로그 `product_dims_mm` 132×358×230 은 본체 값이고, GLB 깊이 292 는 출수 큐브 돌출 62 mm(**사진 추정**, 공식 자료 없음)를 더한 값입니다.
- 조작부는 **윗면**에 있습니다(라이트온). 위에 상부장이 붙으면 조작이 어렵다는 점은 앱에서 따로 안내할지 정해 주세요(공식 숫자는 위 150 mm 만 있음).

## 3. 색 연결
- `KHR_materials_variants` 이름 = 전체 SKU. 순서는 `metadata/family.json` 의 outputs[].variants.
- 두 SKU 색이 같아(카밍 베이지) 바뀌는 재질은 윗면 인쇄 `wp_print_top_121` ↔ `wp_print_top_221` 하나입니다. 공통: wp_body_white(몸체), wp_front_beige(앞판), wp_outlet_beige(큐브), wp_nozzle, wp_feet(밑판), wp_print_front_logo
- 재질 이름은 앱 `surface.js` 가 덮어쓰는 패턴(`glass`, `finish`, `__case_finish`, `__door_finish`, `__trim_finish`, `__panel_`)과 겹치지 않습니다.

## 4. 설치 규칙 연결
- `metadata/installation/<SKU>.json`: 사양표 치수·무게, LG 공식 정수기 설치가이드 숫자. 데스크형: 제품 위 150 mm, 벽면 측 10 mm, 옆면 측 100 mm (미확보 시 설치 불가). 받침면 깊이는 본체 230 기준(뒤 간격 포함). 라이트온은 설치가이드 '배수호스 연결 위해 타공 필수' 목록 문구가 있으나 대상 모델명 목록에 WD121/221 이 없어 참고로만
- 공식 자료에 없는 값은 `value: null` + `reason`. 추정값으로 채우지 마세요.
- 판정 참고 구현: `integration/install_check.py` (`evaluate(rules, site)`). 결과는 **'적합 후보'가 최고**입니다. 시험 결과는 `qa/installation-tests.json`.

## 5. 결정할 것
- 옆면 간격 100 mm 해석(한쪽/합)과 배치 상자(본체 132×358×230 / GLB 132×358×292) — DESK-168 과 같은 결정.
- 출수 큐브 돌출 62 mm 는 사진 추정입니다. 공식 값이 나오면 바꿔야 합니다.

## 6. 테스트 방법
1. 주방 카운터 위에 WD121MCB 를 놓고 크기 0.132×0.358×0.292 m, 밑판만 카운터에 닿는지, 큐브·노즐이 방 쪽(+Z)인지 봅니다.
2. WD221MCB 로 바꿔 윗면 버튼 줄(정수·맞춤·온수)이 생기는지, 새로고침 뒤 유지되는지 봅니다.
3. 데스크형 로더 브라우저 검사는 DESK-168 에서 통과, 이 그룹은 GLB 검사로 대신(`qa/web-check.json`).

## 7. 되돌리기
- index.json(·companions.json)에 더한 키를 지우고 GLB 파일을 지우면 끝입니다. 바꾼 키는 위 1번의 기존 파일 이름으로 되돌립니다.

## 8. 확인하지 못한 것
- 앱 편집기 배치·새로고침 유지.
- 큐브 아래 조명(라이트온 LED) 켜진 모습은 만들지 않음(꺼진 상태).
- 출수 큐브 돌출 깊이 공식 값.

