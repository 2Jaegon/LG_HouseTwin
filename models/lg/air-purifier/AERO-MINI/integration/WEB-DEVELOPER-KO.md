# LG 공기청정기 AERO-MINI — 웹개발자 적용 안내 (v01)

이 묶음은 **개발 환경 검수용 전달본**입니다. 운영(housetwin 배포)·index.json 에는 반영하지 않았습니다.

| 항목 | 값 |
|---|---|
| 대상 SKU | AS076MWHC.AKOR (1개) |
| GLB | `web/AERO-MINI-floor.glb` (텍스처 내장, 카메라·조명 없음, meshopt 압축 안 함) |
| 공통 형상 | 위가 좁은 원뿔대 몸체(아래 250 → 위 215, 아래 끝 둥글게 들어감), 아래 절반 흡입 구멍, 윗면 흰 살 그릴(앞쪽 현으로 자름)과 앞 띠 버튼 인쇄. 구멍·살 무늬는 회색조 텍스처 × 흰색 |
| 묶은 근거 | SKU 1개 그룹. 사양표 250 x 360 x 250·2.8 kg |
| 브라우저 검수 | GLB 검사로 대신함(통과) — 같은 설치 방식의 브라우저 로더 검사는 PLUS-2T 에서 통과, 편집기 배치는 미실시 (`qa/web-check.json`) |

## 1. 복사할 파일
1. `web/AERO-MINI-floor.glb` → `apps/web/models/products/`
2. `apps/web/models/products/index.json` 의 `models` 에 아래 항목을 **더하거나 바꿉니다**. 파일 전체를 바꾸지 마세요. 키 = 카탈로그 sku.

```json
"AS076MWHC": {"file": "AERO-MINI-floor.glb", "variant": "AS076MWHC.AKOR", "layout": "handoff", "bbox_mm": {"w": 250.0, "h": 360.0, "d": 250.0}}
```

- `AS076MWHC`: 지금 `AS076-b55-9b9f9d.glb` (bbox 250x360x250 mm) → 이 묶음 파일로 **바꿉니다**. 기존 파일을 다른 키가 쓰지 않습니다.

## 2. 좌표·단위
- GLB: m, Y 위, 정면 +Z, 배율 1. **단위 변환이나 축 회전을 더 하지 마세요.**
- 원점 = bbox 바닥 가운데 = 원통 축 바닥(바닥 받침 밑면 y=0).
- 움직이는 부스터가 없어 높이는 360 mm 하나입니다.
- 테이블·스트랩·멀티 홀더(조립 액세서리)는 GLB 에 없습니다.

## 3. 색 연결
- `KHR_materials_variants` 이름 = 전체 SKU. 순서는 `metadata/family.json` 의 outputs[].variants.
- variant 재질 `AS076MWHC.AKOR__body`, `__body_grille`, `__top_slats`(화이트)
- 재질 이름은 앱 `surface.js` 가 덮어쓰는 패턴(`glass`, `finish`, `__case_finish`, `__door_finish`, `__trim_finish`, `__panel_`)과 겹치지 않습니다.

## 4. 설치 규칙 연결
- `metadata/installation/<SKU>.json`: 사양표 치수·무게, 각 SKU 사용설명서(OWM) '설치 장소 정하기'·'제품 규격' 숫자. 바닥형: 벽면에서 1 m 이상(설명서 p16, 미만이면 '확인 필요'), 놓을 자리 250 × 250, 위 공간 360(미만 부적합)
- 공식 자료에 없는 값은 `value: null` + `reason`. 추정값으로 채우지 마세요.
- 판정 참고 구현: `integration/install_check.py` (`evaluate(rules, site)`). 결과는 **'적합 후보'가 최고**입니다. 시험 결과는 `qa/installation-tests.json`.

## 5. 결정할 것
- 테이블 액세서리를 끼운 모습이 필요하면 따로 만들어야 합니다(지금은 본체만, 테이블 치수는 공식 자료에 없음).
- 벽 1 m 간격을 배치 경고로 쓸지(설명서 문구는 성능 권장).

## 6. 테스트 방법
1. 샘플 집 바닥에 AS076MWHC 를 놓고 크기 0.250×0.360×0.250 m, 바닥 받침만 바닥에 닿는지, LG 로고·버튼 띠가 방 쪽(+Z)인지 봅니다.
2. 벽에서 1 m 안쪽으로 옮겨 경고(확인 필요)가 나오는지 봅니다(앱이 규칙을 쓰는 경우).

## 7. 되돌리기
- index.json(·companions.json)에 더한 키를 지우고 GLB 파일을 지우면 끝입니다. 바꾼 키는 위 1번의 기존 파일 이름으로 되돌립니다.

## 8. 확인하지 못한 것
- 앱 편집기 배치·새로고침 유지 (편집기 배치는 추가 설치가 필요해 하지 않음)
- 웹 조명에서의 흰색 밝기 (Blender 렌더로만 비교)
- 테이블·스트랩 액세서리, 뒷면 전원 단자

