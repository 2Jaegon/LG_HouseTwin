# LG 공기청정기 AERO-BOOSTER — 웹개발자 적용 안내 (v01)

이 묶음은 **개발 환경 검수용 전달본**입니다. 운영(housetwin 배포)·index.json 에는 반영하지 않았습니다.

| 항목 | 값 |
|---|---|
| 대상 SKU | AS155GWDL.AKOR (1개) |
| GLB | `web/AERO-BOOSTER-floor.glb` (텍스처 내장, 카메라·조명 없음, meshopt 압축 안 함) |
| 공통 형상 | 흰 받침판·목·세로 살 원통 몸체·흰 목테(LG 로고)·목테 안 검은 그릴 링·위에 기울어진 반구 머리(클린 부스터, 흰 얼굴 원판·파란 빛 띠). 세로 살은 회색조 텍스처 × 흰색 |
| 묶은 근거 | SKU 1개 그룹. 사양표 240 x 997 x 240·9.3 kg |
| 브라우저 검수 | GLB 검사로 대신함(통과) — 같은 설치 방식의 브라우저 로더 검사는 PLUS-2T 에서 통과, 편집기 배치는 미실시 (`qa/web-check.json`) |

## 1. 복사할 파일
1. `web/AERO-BOOSTER-floor.glb` → `apps/web/models/products/`
2. `apps/web/models/products/index.json` 의 `models` 에 아래 항목을 **더하거나 바꿉니다**. 파일 전체를 바꾸지 마세요. 키 = 카탈로그 sku.

```json
"AS155GWDL": {"file": "AERO-BOOSTER-floor.glb", "variant": "AS155GWDL.AKOR", "layout": "handoff", "bbox_mm": {"w": 266.0, "h": 997.0, "d": 266.0}}
```

- `AS155GWDL`: 지금 `AS155-b54-c494a2.glb` (bbox 240x997x240 mm) → 이 묶음 파일로 **바꿉니다**. 기존 파일을 다른 키가 쓰지 않습니다.

## 2. 좌표·단위
- GLB: m, Y 위, 정면 +Z, 배율 1. **단위 변환이나 축 회전을 더 하지 마세요.**
- 원점 = bbox 바닥 가운데 = 원통 축 바닥(흰 받침판 밑면 y=0).
- 클린 부스터는 좌우로만 돌고 높이는 997 그대로입니다(설명서 p20·p23). GLB 는 가운데(얼굴이 +Z) 자세입니다.
- GLB 폭·깊이 266 은 받침판(사진 추정)입니다. 사양표 240 은 몸체 지름입니다.

## 3. 색 연결
- `KHR_materials_variants` 이름 = 전체 SKU. 순서는 `metadata/family.json` 의 outputs[].variants.
- variant 재질 `AS155GWDL.AKOR__body`, `__body_slat`(에센스 화이트). 공통: ap_grille_top(목테 안 그릴), ap_led(파란 빛 띠), ap_face(얼굴 원판)
- 재질 이름은 앱 `surface.js` 가 덮어쓰는 패턴(`glass`, `finish`, `__case_finish`, `__door_finish`, `__trim_finish`, `__panel_`)과 겹치지 않습니다.

## 4. 설치 규칙 연결
- `metadata/installation/<SKU>.json`: 사양표 치수·무게, 각 SKU 사용설명서(OWM) '설치 장소 정하기'·'제품 규격' 숫자. 바닥형: 벽면에서 1 m 이상(설명서 p18, 미만이면 '확인 필요' — 청정 능력 저하 가능 문구), 놓을 자리 266 × 266(받침판, 추정), 위 공간 997(미만 부적합)
- 공식 자료에 없는 값은 `value: null` + `reason`. 추정값으로 채우지 마세요.
- 판정 참고 구현: `integration/install_check.py` (`evaluate(rules, site)`). 결과는 **'적합 후보'가 최고**입니다. 시험 결과는 `qa/installation-tests.json`.

## 5. 결정할 것
- 지금 웹 bbox 는 240 x 997 x 240 입니다. 새 GLB 는 받침판 때문에 266 x 997 x 266 입니다(몸체는 240). 놓을 자리 계산에 받침판 폭을 쓸지 정해 주세요.
- 벽 1 m 간격을 배치 경고로 쓸지(설명서 문구는 성능 권장).

## 6. 테스트 방법
1. 샘플 집 바닥에 AS155GWDL 을 놓고 크기 0.266×0.997×0.266 m, 흰 받침판만 바닥에 닿는지, 얼굴·LG 로고가 방 쪽(+Z)인지 봅니다.
2. 벽에서 1 m 안쪽으로 옮겨 경고(확인 필요)가 나오는지 봅니다(앱이 규칙을 쓰는 경우).

## 7. 되돌리기
- index.json(·companions.json)에 더한 키를 지우고 GLB 파일을 지우면 끝입니다. 바꾼 키는 위 1번의 기존 파일 이름으로 되돌립니다.

## 8. 확인하지 못한 것
- 앱 편집기 배치·새로고침 유지 (편집기 배치는 추가 설치가 필요해 하지 않음)
- 웹 조명에서의 흰색 밝기 (Blender 렌더로만 비교)
- 클린 부스터 회전 자세(가운데 자세만 만듦), 얼굴 아래 받침 고리, 뒷면 손잡이·어댑터 단자

