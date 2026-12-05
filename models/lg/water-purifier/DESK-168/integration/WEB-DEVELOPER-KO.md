# LG 정수기 DESK-168 — 웹개발자 적용 안내 (v01)

이 묶음은 **개발 환경 검수용 전달본**입니다. 운영(housetwin 배포)·index.json 에는 반영하지 않았습니다.

| 항목 | 값 |
|---|---|
| 대상 SKU | WD520VHT.AKOR, WD523VCT.AKOR, WD520AWB.AKOR, WD524VHMT.AKOR, WD323ACB.AKOR (5개) |
| GLB | `web/DESK-168-desk.glb` (텍스처 내장, 카메라·조명 없음, meshopt 압축 안 함) |
| 공통 형상 | 5개 SKU 같은 몸체(본체·옆판·아래 앞판·머리(출수부)·광택 조작판·크롬 출수 블록·노즐·밑판·발). 색 역할(body·side·fascia·panel)과 조작부 인쇄 데칼만 SKU variant |
| 묶은 근거 | 사양표 168×398×400 다섯 SKU 같음. 설치가이드 그림 출수부 포함 높이 41.8·두께 48.5 cm. WD523VCT·WD524VHMT·WD323ACB 의 상하 무빙 출수구는 기본 위치 모습이 같아 GLB 하나 |
| 브라우저 검수 | 통과(로더 검사, 데스크형 첫 그룹) — 편집기 배치는 미실시 (`qa/web-check.json`) |

## 1. 복사할 파일
1. `web/DESK-168-desk.glb` → `apps/web/models/products/`
2. `apps/web/models/products/index.json` 의 `models` 에 아래 항목을 **더하거나 바꿉니다**. 파일 전체를 바꾸지 마세요. 키 = 카탈로그 sku.

```json
"WD520VHT": {"file": "DESK-168-desk.glb", "variant": "WD520VHT.AKOR", "layout": "handoff", "bbox_mm": {"w": 168, "h": 418, "d": 485}},
"WD523VCT": {"file": "DESK-168-desk.glb", "variant": "WD523VCT.AKOR", "layout": "handoff", "bbox_mm": {"w": 168, "h": 418, "d": 485}},
"WD520AWB": {"file": "DESK-168-desk.glb", "variant": "WD520AWB.AKOR", "layout": "handoff", "bbox_mm": {"w": 168, "h": 418, "d": 485}},
"WD524VHMT": {"file": "DESK-168-desk.glb", "variant": "WD524VHMT.AKOR", "layout": "handoff", "bbox_mm": {"w": 168, "h": 418, "d": 485}},
"WD323ACB": {"file": "DESK-168-desk.glb", "variant": "WD323ACB.AKOR", "layout": "handoff", "bbox_mm": {"w": 168, "h": 418, "d": 485}}
```

- 이 그룹 SKU 는 index.json 에 기존 항목이 없습니다(새 키). 카탈로그(`data/catalog/products.json`)에는 같은 sku 가 있습니다.

## 2. 좌표·단위
- GLB: m, Y 위, 정면 +Z, 배율 1. **단위 변환이나 축 회전을 더 하지 마세요.**
- 원점 = bbox 바닥 가운데(발 밑면 y=0, x 가운데, 출수부 포함 깊이 485 의 가운데 z=0). 본체 뒷면 z = -242.5, 출수부 앞면 z = +242.5 mm.
- 카탈로그 `product_dims_mm` 168×398×400 은 **본체(출수부 제외)** 값이고, GLB bbox 168×418×485 는 출수부 포함(설치가이드 그림) 값입니다. 배치 상자를 카탈로그 값으로 그리면 머리가 상자 위·앞으로 20·85 mm 나옵니다.
- 가로 설치(출수부를 옆으로 돌림, 그림의 두께 16.8 / 25.3 cm)는 만들지 않았습니다. 기본 방향 하나입니다.

## 3. 색 연결
- `KHR_materials_variants` 이름 = 전체 SKU. 순서는 `metadata/family.json` 의 outputs[].variants.
- 바뀌는 재질: `<전체 SKU>__body`(본체·밑판·머리), `__side`(옆판), `__fascia`(아래 앞판), `__panel`(광택 조작판), 조작부 인쇄 `wp_print_panel_<종류>`(SKU 마다 버튼 배치가 달라 5종). 공통: wp_chrome(출수 블록), wp_nozzle, wp_feet. WD524VHMT 는 아래 앞판 크림하늘색, WD323ACB 는 옆판이 더 밝은 베이지
- 재질 이름은 앱 `surface.js` 가 덮어쓰는 패턴(`glass`, `finish`, `__case_finish`, `__door_finish`, `__trim_finish`, `__panel_`)과 겹치지 않습니다.

## 4. 설치 규칙 연결
- `metadata/installation/<SKU>.json`: 사양표 치수·무게, LG 공식 정수기 설치가이드 숫자. 데스크형: 제품 위 150 mm, 벽면 측 10 mm, 옆면 측 100 mm (미확보 시 설치 불가). 받침면 폭·깊이 ≥ 제품 바닥(168 × 400, 뒤 간격 포함), 받침 허용 하중 ≥ 무게(숫자 기준은 공식 자료 없음). 싱크대 타공 9~10 / 15 mm 는 참고
- 공식 자료에 없는 값은 `value: null` + `reason`. 추정값으로 채우지 마세요.
- 판정 참고 구현: `integration/install_check.py` (`evaluate(rules, site)`). 결과는 **'적합 후보'가 최고**입니다. 시험 결과는 `qa/installation-tests.json`.

## 5. 결정할 것
- 옆면 간격 100 mm: 설치가이드 문구는 '옆면 측으로 100mm 이상'이라 좌우 합인지 한쪽인지 없습니다. 이 묶음 판정은 가까운 옆면 하나 기준(보수적), jiye 카탈로그는 `clearance_mm.side_total: 100`. 어느 쪽으로 할지 정해 주세요.
- 배치 상자: 카탈로그 본체 값(168×398×400)과 GLB 값(출수부 포함 168×418×485) 중 무엇을 쓸지.
- 앱이 meshopt 압축을 쓰면 등록 때 압축할지(이 GLB 는 압축 안 함, 533 KB 안팎).

## 6. 테스트 방법
1. 샘플 집 주방 카운터 위에 WD520VHT 를 놓고 크기 0.168×0.418×0.485 m, 발만 카운터에 닿는지, 조작판·노즐이 방 쪽(+Z)인지 봅니다.
2. SKU 를 WD523VCT·WD520AWB·WD524VHMT·WD323ACB 로 바꿔 색(베이지·크림화이트·아래 하늘색·옆판 밝은 베이지)과 조작부 글자 배치가 바뀌는지, 새로고침 뒤 유지되는지 봅니다.
3. 로더 검사는 통과(`qa/web-check.json`). 편집기 배치는 등록 뒤 확인해 주세요.

## 7. 되돌리기
- index.json(·companions.json)에 더한 키를 지우고 GLB 파일을 지우면 끝입니다. 바꾼 키는 위 1번의 기존 파일 이름으로 되돌립니다.

## 8. 확인하지 못한 것
- 앱 편집기 배치·새로고침 유지 (`qa/web-check.json` editor_placement).
- 광택 조작판·크롬이 웹 조명에서 사진처럼 보이는지: Blender Cycles 렌더로만 비교했습니다.
- 뒷면 호스 연결부·통풍구, 가로 설치 방향 (만들지 않음).

