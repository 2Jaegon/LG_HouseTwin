# LG 공기청정기 OBJET-M-2T — 웹개발자 적용 안내 (v01)

이 묶음은 **개발 환경 검수용 전달본**입니다. 운영(housetwin 배포)·index.json 에는 반영하지 않았습니다.

| 항목 | 값 |
|---|---|
| 대상 SKU | AS356NSMA.AKOR, AS356NSLL.AKOR (2개) |
| GLB | `web/OBJET-M-2T-floor.glb` (텍스처 내장, 카메라·조명 없음, meshopt 압축 안 함) |
| 공통 형상 | 두 SKU 같은 원통 2단 몸체(받침·아래 단·검은 링·위 단·이음·크림색 클린부스터 닫힌 자세·윗면 토출 그릴·검은 유리 표시부). 세로 살 무늬는 회색조 텍스처 × 살 색 |
| 묶은 근거 | 사양표 377 x 1,100 x 377·무게 20.6 kg 두 SKU 같음, 색상 둘 다 '카밍 베이지'. 갤러리 정면(MA m02·LL m03)·위(m06)·사선 사진 외형이 같음(M7/M5 차이는 필터·UV 살균 등 안쪽) |
| 브라우저 검수 | GLB 검사로 대신함(통과) — 같은 설치 방식의 브라우저 로더 검사는 PLUS-2T 에서 통과, 편집기 배치는 미실시 (`qa/web-check.json`) |

## 1. 복사할 파일
1. `web/OBJET-M-2T-floor.glb` → `apps/web/models/products/`
2. `apps/web/models/products/index.json` 의 `models` 에 아래 항목을 **더하거나 바꿉니다**. 파일 전체를 바꾸지 마세요. 키 = 카탈로그 sku.

```json
"AS356NSMA": {"file": "OBJET-M-2T-floor.glb", "variant": "AS356NSMA.AKOR", "layout": "handoff", "bbox_mm": {"w": 377.0, "h": 1100.0, "d": 377.0}},
"AS356NSLL": {"file": "OBJET-M-2T-floor.glb", "variant": "AS356NSLL.AKOR", "layout": "handoff", "bbox_mm": {"w": 377.0, "h": 1100.0, "d": 377.0}}
```

- `AS356NSMA`: 지금 `AS356NSMA-reuse-r1-ef1795.glb` (bbox 377x1100x377 mm) → 이 묶음 파일로 **바꿉니다**. 기존 파일을 같이 쓰는 다른 키: AS356NGMA → 기존 파일은 지우지 마세요.
- `AS356NSLL`: 지금 `AS356-LL-b32-575ef6.glb` (bbox 377x1100x377 mm) → 이 묶음 파일로 **바꿉니다**. 기존 파일을 다른 키가 쓰지 않습니다.
- `AS356NGMA`: 이번 범위 밖 SKU 가 기존 AS356NSMA-reuse-r1-ef1795.glb 를 같이 씀 → 그 파일과 키는 지우지 말 것(이 GLB 의 variant 에 없음)

## 2. 좌표·단위
- GLB: m, Y 위, 정면 +Z, 배율 1. **단위 변환이나 축 회전을 더 하지 마세요.**
- 원점 = bbox 바닥 가운데 = 원통 축 바닥(받침 밑면 y=0).
- 클린부스터는 **닫힌(정지) 자세**입니다. 작동 시 부스터가 올라와 높이 1,391 mm(설명서)가 됩니다. 설치 규칙 `clearances.top_operating` 에 넣었습니다.

## 3. 색 연결
- `KHR_materials_variants` 이름 = 전체 SKU. 순서는 `metadata/family.json` 의 outputs[].variants.
- 두 SKU 모두 '카밍 베이지'라 variant 재질 색이 같습니다(`<전체 SKU>__booster`, `__body_slat`). 공통: ap_black(링·이음), ap_base(받침), ap_grille_top(부스터 윗면 그릴), ap_display_dark(검은 유리 표시부)
- 재질 이름은 앱 `surface.js` 가 덮어쓰는 패턴(`glass`, `finish`, `__case_finish`, `__door_finish`, `__trim_finish`, `__panel_`)과 겹치지 않습니다.

## 4. 설치 규칙 연결
- `metadata/installation/<SKU>.json`: 사양표 치수·무게, 각 SKU 사용설명서(OWM) '설치 장소 정하기'·'제품 규격' 숫자. 바닥형: 벽면에서 1 m 이상(설명서, 미만이면 '확인 필요' — 청정 능력 저하 가능 문구), 놓을 자리 377 × 377, 위 공간 1100(미만 부적합)·부스터 작동 1391(미만 확인 필요)
- 공식 자료에 없는 값은 `value: null` + `reason`. 추정값으로 채우지 마세요.
- 판정 참고 구현: `integration/install_check.py` (`evaluate(rules, site)`). 결과는 **'적합 후보'가 최고**입니다. 시험 결과는 `qa/installation-tests.json`.

## 5. 결정할 것
- 클린부스터 작동 높이 1,391 mm 를 배치 높이로 쓸지(GLB 는 정지 1,100).
- AS356NGMA(범위 밖, 기존 AS356NSMA 파일을 같이 씀)를 이 GLB 로 바꿀지 — 지금은 기존 파일 유지.
- 벽 1 m 간격을 배치 경고로 쓸지(설명서 문구는 성능 권장).

## 6. 테스트 방법
1. 샘플 집 바닥에 AS356NSMA 를 놓고 크기 0.377×1.100×0.377 m, 받침만 바닥에 닿는지 봅니다.
2. SKU 를 AS356NSLL 로 바꿔 variant 가 바뀌는지(같은 색) 확인합니다.
3. 벽에서 1 m 안쪽으로 옮겨 경고(확인 필요)가 나오는지 봅니다(앱이 규칙을 쓰는 경우).

## 7. 되돌리기
- index.json(·companions.json)에 더한 키를 지우고 GLB 파일을 지우면 끝입니다. 바꾼 키는 위 1번의 기존 파일 이름으로 되돌립니다.

## 8. 확인하지 못한 것
- 앱 편집기 배치·새로고침 유지 (편집기 배치는 추가 설치가 필요해 하지 않음)
- 웹 조명에서의 살 무늬·크림색 밝기 (Blender 렌더로만 비교)
- 클린부스터 작동 자세·부스터 회전(만들지 않음)
- 세로 살의 실제 깊이(텍스처로만), 뒷면 라벨·전원선

