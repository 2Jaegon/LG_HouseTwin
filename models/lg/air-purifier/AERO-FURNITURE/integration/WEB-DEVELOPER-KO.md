# LG 공기청정기 AERO-FURNITURE — 웹개발자 적용 안내 (v01)

이 묶음은 **개발 환경 검수용 전달본**입니다. 운영(housetwin 배포)·index.json 에는 반영하지 않았습니다.

| 항목 | 값 |
|---|---|
| 대상 SKU | AS065PWHA.AKOR (1개) |
| GLB | `web/AERO-FURNITURE-floor.glb` (텍스처 내장, 카메라·조명 없음, meshopt 압축 안 함) |
| 공통 형상 | 바닥 받침(265) 위 세로 살 원뿔대 몸체, 흰 위 몸체(LG 로고), 방사형 살 배출구 원뿔, 그 위 지름 410 상판(아랫면 원뿔, 윗면 평평, 무선 충전부 원). 살 무늬는 텍스처 |
| 묶은 근거 | SKU 1개 그룹. 사양표 410 x 561 x 410·7.5 kg |
| 브라우저 검수 | GLB 검사로 대신함(통과) — 같은 설치 방식의 브라우저 로더 검사는 PLUS-2T 에서 통과, 편집기 배치는 미실시 (`qa/web-check.json`) |

## 1. 복사할 파일
1. `web/AERO-FURNITURE-floor.glb` → `apps/web/models/products/`
2. `apps/web/models/products/index.json` 의 `models` 에 아래 항목을 **더하거나 바꿉니다**. 파일 전체를 바꾸지 마세요. 키 = 카탈로그 sku.

```json
"AS065PWHA": {"file": "AERO-FURNITURE-floor.glb", "variant": "AS065PWHA.AKOR", "layout": "handoff", "bbox_mm": {"w": 410.0, "h": 561.0, "d": 410.0}}
```

- 이 그룹 SKU 는 index.json 에 기존 항목이 없습니다(새 키). 카탈로그(`data/catalog/products.json`)에는 같은 sku 가 있습니다.

## 2. 좌표·단위
- GLB: m, Y 위, 정면 +Z, 배율 1. **단위 변환이나 축 회전을 더 하지 마세요.**
- 원점 = bbox 바닥 가운데 = 원통 축 바닥(받침 밑면 y=0).
- GLB 는 테이블(상판)을 조립한 모습입니다(기본 구성). 폭·깊이 410 은 상판, 바닥에 닿는 받침은 지름 265 입니다.
- 무선 충전부는 상판 오른쪽(+X), 상태표시부는 왼쪽(-X)입니다(설명서 p16).

## 3. 색 연결
- `KHR_materials_variants` 이름 = 전체 SKU. 순서는 `metadata/family.json` 의 outputs[].variants.
- variant 재질 `AS065PWHA.AKOR__body`(받침·흰 위 몸체), `__body_slat`(세로 살), `__grille`(배출구), `__table`(상판)
- 재질 이름은 앱 `surface.js` 가 덮어쓰는 패턴(`glass`, `finish`, `__case_finish`, `__door_finish`, `__trim_finish`, `__panel_`)과 겹치지 않습니다.

## 4. 설치 규칙 연결
- `metadata/installation/<SKU>.json`: 사양표 치수·무게, 각 SKU 사용설명서(OWM) '설치 장소 정하기'·'제품 규격' 숫자. 바닥형: 벽면에서 1 m 이상(설명서 p18, 미만이면 '확인 필요'). 놓을 자리 410 × 410(상판 기준, 바닥 접지는 받침 265), 위 공간 561(미만 부적합). 상판 권장 하중 2 kg 이하(p9)
- 공식 자료에 없는 값은 `value: null` + `reason`. 추정값으로 채우지 마세요.
- 판정 참고 구현: `integration/install_check.py` (`evaluate(rules, site)`). 결과는 **'적합 후보'가 최고**입니다. 시험 결과는 `qa/installation-tests.json`.

## 5. 결정할 것
- 지금 웹에 이 SKU 키가 없습니다(새 키).
- 놓을 자리를 상판 410 으로 볼지, 바닥 받침 265 로 볼지(상판 아래 공간에 다른 물건이 들어갈 수 있음).
- 벽 1 m 간격을 배치 경고로 쓸지(설명서 문구는 성능 권장).

## 6. 테스트 방법
1. 샘플 집 바닥에 AS065PWHA 를 놓고 크기 0.410×0.561×0.410 m, 받침만 바닥에 닿는지, LG 로고가 방 쪽(+Z)·무선 충전부가 오른쪽(+X)인지 봅니다.
2. 벽에서 1 m 안쪽으로 옮겨 경고(확인 필요)가 나오는지 봅니다(앱이 규칙을 쓰는 경우).

## 7. 되돌리기
- index.json(·companions.json)에 더한 키를 지우고 GLB 파일을 지우면 끝입니다. 바꾼 키는 위 1번의 기존 파일 이름으로 되돌립니다.

## 8. 확인하지 못한 것
- 앱 편집기 배치·새로고침 유지 (편집기 배치는 추가 설치가 필요해 하지 않음)
- 웹 조명에서의 흰색 밝기 (Blender 렌더로만 비교)
- 상판 아랫면 무드조명 링·조작부 버튼·ThinQ 인쇄, 상판 테라조 반점, 뒷면

