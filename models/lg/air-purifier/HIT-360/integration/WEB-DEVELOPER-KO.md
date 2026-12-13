# LG 공기청정기 HIT-360 — 웹개발자 적용 안내 (v01)

이 묶음은 **개발 환경 검수용 전달본**입니다. 운영(housetwin 배포)·index.json 에는 반영하지 않았습니다.

| 항목 | 값 |
|---|---|
| 대상 SKU | AS156HWWC.AKOR, AS186HWWL.AKOR, AS186HWWA.AKOR, AS156HWWL.AKOR (4개) |
| GLB | `web/HIT-360-floor.glb` (텍스처 내장, 카메라·조명 없음, meshopt 압축 안 함) |
| 공통 형상 | 네 SKU 같은 곧은 원통 몸체(흰 받침판·진회색 목·흰 몸체·윗면 검은 토출 그릴·가운데 흰 표시 원판). 흡입 구멍 무늬는 회색조 텍스처 × 몸체 색 |
| 묶은 근거 | 사양표 315 x 511 x 315·무게 6.7 kg·색상 '화이트 (그릴 : 다크 그레이)' 네 SKU 같음. 갤러리 정면(m01)·위(m07)·사선 사진 외형이 같음(청정면적 50/62 ㎡, 접미 C/L/A 차이는 안쪽·서비스) |
| 브라우저 검수 | GLB 검사로 대신함(통과) — 같은 설치 방식의 브라우저 로더 검사는 PLUS-2T 에서 통과, 편집기 배치는 미실시 (`qa/web-check.json`) |

## 1. 복사할 파일
1. `web/HIT-360-floor.glb` → `apps/web/models/products/`
2. `apps/web/models/products/index.json` 의 `models` 에 아래 항목을 **더하거나 바꿉니다**. 파일 전체를 바꾸지 마세요. 키 = 카탈로그 sku.

```json
"AS156HWWC": {"file": "HIT-360-floor.glb", "variant": "AS156HWWC.AKOR", "layout": "handoff", "bbox_mm": {"w": 315.0, "h": 511.0, "d": 315.0}},
"AS186HWWL": {"file": "HIT-360-floor.glb", "variant": "AS186HWWL.AKOR", "layout": "handoff", "bbox_mm": {"w": 315.0, "h": 511.0, "d": 315.0}},
"AS186HWWA": {"file": "HIT-360-floor.glb", "variant": "AS186HWWA.AKOR", "layout": "handoff", "bbox_mm": {"w": 315.0, "h": 511.0, "d": 315.0}},
"AS156HWWL": {"file": "HIT-360-floor.glb", "variant": "AS156HWWL.AKOR", "layout": "handoff", "bbox_mm": {"w": 315.0, "h": 511.0, "d": 315.0}}
```

- `AS156HWWC`: 지금 `AS156-b25-50102c.glb` (bbox 315x511x315 mm) → 이 묶음 파일로 **바꿉니다**. 기존 파일을 다른 키가 쓰지 않습니다.
- `AS186HWWL`: 지금 `AS186HWWL-reuse-r1-94408d.glb` (bbox 315x511x315 mm) → 이 묶음 파일로 **바꿉니다**. 기존 파일을 다른 키가 쓰지 않습니다.
- `AS186HWWA`: 지금 `AS186-A-b24-c2ac48.glb` (bbox 315x511x315 mm) → 이 묶음 파일로 **바꿉니다**. 기존 파일을 다른 키가 쓰지 않습니다.
- `AS156HWWL`: 지금 `AS156-b25-50102c.glb` (bbox 315x511x315 mm) → 이 묶음 파일로 **바꿉니다**. 기존 파일을 다른 키가 쓰지 않습니다.

## 2. 좌표·단위
- GLB: m, Y 위, 정면 +Z, 배율 1. **단위 변환이나 축 회전을 더 하지 마세요.**
- 원점 = bbox 바닥 가운데 = 원통 축 바닥(흰 받침판 밑면 y=0).
- 움직이는 부스터가 없어 높이는 511 mm 하나입니다.

## 3. 색 연결
- `KHR_materials_variants` 이름 = 전체 SKU. 순서는 `metadata/family.json` 의 outputs[].variants.
- 네 SKU 모두 같은 색이라 variant 재질 색이 같습니다(`<전체 SKU>__body`, `__body_grille`). 공통: ap_neck_gray(목), ap_grille_top(윗면 그릴)
- 재질 이름은 앱 `surface.js` 가 덮어쓰는 패턴(`glass`, `finish`, `__case_finish`, `__door_finish`, `__trim_finish`, `__panel_`)과 겹치지 않습니다.

## 4. 설치 규칙 연결
- `metadata/installation/<SKU>.json`: 사양표 치수·무게, 각 SKU 사용설명서(OWM) '설치 장소 정하기'·'제품 규격' 숫자. 바닥형: 벽면에서 1 m 이상(설명서, 미만이면 '확인 필요' — 청정 능력 저하 가능 문구), 놓을 자리 315 × 315, 위 공간 511(미만 부적합)
- 공식 자료에 없는 값은 `value: null` + `reason`. 추정값으로 채우지 마세요.
- 판정 참고 구현: `integration/install_check.py` (`evaluate(rules, site)`). 결과는 **'적합 후보'가 최고**입니다. 시험 결과는 `qa/installation-tests.json`.

## 5. 결정할 것
- 벽 1 m 간격을 배치 경고로 쓸지(설명서 문구는 성능 권장).

## 6. 테스트 방법
1. 샘플 집 바닥에 AS186HWWA 를 놓고 크기 0.315×0.511×0.315 m, 흰 받침판만 바닥에 닿는지, LG 로고가 방 쪽(+Z)인지 봅니다.
2. SKU 를 AS156HWWC·AS186HWWL·AS156HWWL 로 바꿔 variant 가 바뀌는지(같은 색) 확인합니다.
3. 벽에서 1 m 안쪽으로 옮겨 경고(확인 필요)가 나오는지 봅니다(앱이 규칙을 쓰는 경우).

## 7. 되돌리기
- index.json(·companions.json)에 더한 키를 지우고 GLB 파일을 지우면 끝입니다. 바꾼 키는 위 1번의 기존 파일 이름으로 되돌립니다.

## 8. 확인하지 못한 것
- 앱 편집기 배치·새로고침 유지 (편집기 배치는 추가 설치가 필요해 하지 않음)
- 웹 조명에서의 흰색 밝기 (Blender 렌더로만 비교)
- 뒷면 인쇄 라벨·전원(어댑터) 단자

