# LG 정수기 LIGHTON-CH — 웹개발자 적용 안내 (v01)

이 묶음은 **개발 환경 검수용 전달본**입니다. 운영(housetwin 배포)·index.json 에는 반영하지 않았습니다.

| 항목 | 값 |
|---|---|
| 대상 SKU | WD520MH.AKOR (1개) |
| GLB | `web/LIGHTON-CH-desk.glb` (텍스처 내장, 카메라·조명 없음, meshopt 압축 안 함) |
| 공통 형상 | SKU 1개(WD520MH). 흰 몸체·출수 큐브·크롬 노즐·밑 띠·발 4개, 윗면 LCD·버튼 인쇄, 앞면 LG |
| 묶은 근거 | 라이트온 냉온정 132×363×425 (LIGHTON-S 보다 깊고 높아 새로 측정). 같은 모양 색상 카드 WD520MC·WD520MN 은 이번 대상 밖 |
| 브라우저 검수 | GLB 검사로 대신함(통과) — 같은 설치 방식의 브라우저 로더 검사는 DESK-168 에서 통과, 편집기 배치는 미실시 (`qa/web-check.json`) |

## 1. 복사할 파일
1. `web/LIGHTON-CH-desk.glb` → `apps/web/models/products/`
2. `apps/web/models/products/index.json` 의 `models` 에 아래 항목을 **더하거나 바꿉니다**. 파일 전체를 바꾸지 마세요. 키 = 카탈로그 sku.

```json
"WD520MH": {"file": "LIGHTON-CH-desk.glb", "variant": "WD520MH.AKOR", "layout": "handoff", "bbox_mm": {"w": 132, "h": 363, "d": 425}}
```

- 이 그룹 SKU 는 index.json 에 기존 항목이 없습니다(새 키). 카탈로그(`data/catalog/products.json`)에는 같은 sku 가 있습니다.

## 2. 좌표·단위
- GLB: m, Y 위, 정면 +Z, 배율 1. **단위 변환이나 축 회전을 더 하지 마세요.**
- 원점 = bbox 바닥 가운데(발 밑면 y=0, x 가운데, 깊이 425 의 가운데 z=0). 본체 뒷면 z = -212.5, 본체 앞면 z = +150.5, 출수 큐브 앞면 z = +212.5 mm.
- 사양표 깊이 425 를 **출수 큐브 포함** 전체로 읽었습니다(사진 비례, 해석 추정). 그래서 GLB bbox = 사양표 132×363×425 그대로이고 본체 깊이는 약 363 입니다. LIGHTON-S(132×358×230)는 반대로 사양표가 본체 깊이였습니다.
- 조작부는 윗면(LCD 6.1 cm)입니다.

## 3. 색 연결
- `KHR_materials_variants` 이름 = 전체 SKU. 순서는 `metadata/family.json` 의 outputs[].variants.
- SKU 하나라 variant 도 하나(WD520MH.AKOR, 재질 바뀜 없음). 재질: wp_body_white, wp_outlet_white, wp_plinth, wp_feet, wp_nozzle, wp_print_top, wp_print_front_logo
- 재질 이름은 앱 `surface.js` 가 덮어쓰는 패턴(`glass`, `finish`, `__case_finish`, `__door_finish`, `__trim_finish`, `__panel_`)과 겹치지 않습니다.

## 4. 설치 규칙 연결
- `metadata/installation/<SKU>.json`: 사양표 치수·무게, LG 공식 정수기 설치가이드 숫자. 데스크형: 제품 위 150 mm, 벽면 측 10 mm, 옆면 측 100 mm (미확보 시 설치 불가). 받침면 깊이는 본체 363 기준(사진 추정, 뒤 간격 포함). 무게 9.01 kg
- 공식 자료에 없는 값은 `value: null` + `reason`. 추정값으로 채우지 마세요.
- 판정 참고 구현: `integration/install_check.py` (`evaluate(rules, site)`). 결과는 **'적합 후보'가 최고**입니다. 시험 결과는 `qa/installation-tests.json`.

## 5. 결정할 것
- 옆면 간격 100 mm 해석(한쪽/합) — DESK-168 과 같은 결정.
- 사양표 425 가 큐브 포함인지 LG 에 확인되면 본체 깊이(363 추정)를 바꿔야 할 수 있습니다.

## 6. 테스트 방법
1. 주방 카운터 위에 WD520MH 를 놓고 크기 0.132×0.363×0.425 m, 발 4개만 카운터에 닿는지, 큐브·노즐이 방 쪽(+Z)인지 봅니다.
2. 윗면 LCD 창과 버튼 글자가 보이는지 봅니다.
3. 데스크형 로더 브라우저 검사는 DESK-168 에서 통과, 이 그룹은 GLB 검사로 대신(`qa/web-check.json`).

## 7. 되돌리기
- index.json(·companions.json)에 더한 키를 지우고 GLB 파일을 지우면 끝입니다. 바꾼 키는 위 1번의 기존 파일 이름으로 되돌립니다.

## 8. 확인하지 못한 것
- 앱 편집기 배치·새로고침 유지.
- LED 조명 켜진 모습(만들지 않음).
- 사양표 깊이 425 의 큐브 포함 여부(사진 비례로만 판단).

