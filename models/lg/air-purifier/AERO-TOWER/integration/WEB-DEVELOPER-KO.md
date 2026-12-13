# LG 공기청정기 AERO-TOWER — 웹개발자 적용 안내 (v01)

이 묶음은 **개발 환경 검수용 전달본**입니다. 운영(housetwin 배포)·index.json 에는 반영하지 않았습니다.

| 항목 | 값 |
|---|---|
| 대상 SKU | FS065PSKA.AKOR (1개) |
| GLB | `web/AERO-TOWER-floor.glb` (텍스처 내장, 카메라·조명 없음, meshopt 압축 안 함) |
| 공통 형상 | 세이프 플레이트(베이지 낮은 원뿔 + 밝은 고리) 위 본체: 진회색 아래 고리, 세로 살 원뿔(아래), 베이지 원뿔(위)이 앞뒤로 뚫린 홈으로 두 날개로 갈라짐, 홈 아래 진한 베이지 조작부(파란 표시 링). 살·조작부 인쇄는 텍스처 |
| 묶은 근거 | SKU 1개 그룹. 사양표 265 x 1,120 x 265·11.1 kg |
| 브라우저 검수 | GLB 검사로 대신함(통과) — 같은 설치 방식의 브라우저 로더 검사는 PLUS-2T 에서 통과, 편집기 배치는 미실시 (`qa/web-check.json`) |

## 1. 복사할 파일
1. `web/AERO-TOWER-floor.glb` → `apps/web/models/products/`
2. `apps/web/models/products/index.json` 의 `models` 에 아래 항목을 **더하거나 바꿉니다**. 파일 전체를 바꾸지 마세요. 키 = 카탈로그 sku.

```json
"FS065PSKA": {"file": "AERO-TOWER-floor.glb", "variant": "FS065PSKA.AKOR", "layout": "handoff", "bbox_mm": {"w": 354.0, "h": 1140.0, "d": 354.0}}
```

- 이 그룹 SKU 는 index.json 에 기존 항목이 없습니다(새 키). 카탈로그(`data/catalog/products.json`)에는 같은 sku 가 있습니다.

## 2. 좌표·단위
- GLB: m, Y 위, 정면 +Z, 배율 1. **단위 변환이나 축 회전을 더 하지 마세요.**
- 원점 = bbox 바닥 가운데 = 세이프 플레이트 밑면 가운데(y=0).
- GLB 는 세이프 플레이트(반드시 장착하는 부속품)를 끼운 모습입니다. 본체 밑면은 y = 20 mm(추정), 본체 꼭대기 y = 1140 mm.
- 폭·깊이 354 은 플레이트(추정)입니다. 사양표 265 는 본체 지름입니다.

## 3. 색 연결
- `KHR_materials_variants` 이름 = 전체 SKU. 순서는 `metadata/family.json` 의 outputs[].variants.
- variant 재질 `FS065PSKA.AKOR__upper`(위 몸체+조작부 텍스처), `__body_slat`(세로 살). 공통: ap_plate(세이프 플레이트), ap_plate_ring(플레이트 안쪽 고리), ap_base_dark(본체 아래 고리), ap_trim(날개 끝 테)
- 재질 이름은 앱 `surface.js` 가 덮어쓰는 패턴(`glass`, `finish`, `__case_finish`, `__door_finish`, `__trim_finish`, `__panel_`)과 겹치지 않습니다.

## 4. 설치 규칙 연결
- `metadata/installation/<SKU>.json`: 사양표 치수·무게, 각 SKU 사용설명서(OWM) '설치 장소 정하기'·'제품 규격' 숫자. 바닥형: 벽면에서 1 m 이상(설명서 p16·p17 그림, 미만이면 '확인 필요'), 온풍 겸용이라 가연성 소재는 배출구에서 1 m 이상(p6). 놓을 자리 354 × 354(플레이트, 추정), 위 공간 1140(추정 포함, 미만 부적합)
- 공식 자료에 없는 값은 `value: null` + `reason`. 추정값으로 채우지 마세요.
- 판정 참고 구현: `integration/install_check.py` (`evaluate(rules, site)`). 결과는 **'적합 후보'가 최고**입니다. 시험 결과는 `qa/installation-tests.json`.

## 5. 결정할 것
- 지금 웹에 이 SKU 키가 없습니다(새 키).
- 세이프 플레이트 지름 354·올라간 높이 20 는 사진 추정입니다(공식 자료 없음). 놓을 자리·위 공간 계산에 이 값을 쓸지, 본체(265 × 1120)만 쓸지 정해 주세요.
- 벽 1 m 간격을 배치 경고로 쓸지(설명서 문구는 성능 권장).

## 6. 테스트 방법
1. 샘플 집 바닥에 FS065PSKA 를 놓고 크기 0.354×1.140×0.354 m, 플레이트만 바닥에 닿는지, 조작부(파란 링)가 방 쪽(+Z)인지 봅니다.
2. 벽에서 1 m 안쪽으로 옮겨 경고(확인 필요)가 나오는지 봅니다(앱이 규칙을 쓰는 경우).

## 7. 되돌리기
- index.json(·companions.json)에 더한 키를 지우고 GLB 파일을 지우면 끝입니다. 바꾼 키는 위 1번의 기존 파일 이름으로 되돌립니다.

## 8. 확인하지 못한 것
- 앱 편집기 배치·새로고침 유지 (편집기 배치는 추가 설치가 필요해 하지 않음)
- 웹 조명에서의 베이지 밝기 (Blender 렌더로만 비교)
- 세이프 가드(뒷면 안전 그릴, 선택 장착), 홈 안쪽 면 색, 뒷면 배출구

