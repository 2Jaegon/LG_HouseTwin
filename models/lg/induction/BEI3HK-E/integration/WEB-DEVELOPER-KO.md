# LG 인덕션 BEI3HK-E — 웹개발자 적용 안내 (v01)

이 묶음은 **개발 환경 검수용 전달본**입니다. 운영(housetwin 배포)에는 반영하지 않았습니다.

| 항목 | 값 |
|---|---|
| 대상 SKU | BEI3HKHLE.AKOR · BEI3HKBLE.AKOR · BEI3HKSLE.AKOR (3개) |
| 고유 형상 | 1개 (`BEI3HK-E`) |
| 브라우저 검수 | **생략.** 설치 방식·원점·축·variant 구조가 웹 등록이 확인된 BEI3AN-E 와 같아 GLB 검사로 대신했습니다 (`qa/web-check.json`) |
| GLB | `web/BEI3HK-E.glb` (텍스처 내장, 카메라·조명·검사용 형상 없음) |

## 1. 복사할 파일
1. `web/BEI3HK-E.glb` → `apps/web/models/products/BEI3HK-E.glb`
2. `apps/web/models/products/index.json` 의 `models` 에서 **아래 세 키만** 바꿉니다. 파일 전체를 바꾸지 마세요.
   내용은 `integration/housetwin-index-entry.json` 의 `models` 와 같습니다.

```json
"BEI3HKHLE": {"file": "BEI3HK-E.glb", "variant": "BEI3HKHLE.AKOR", "layout": "handoff", "bbox_mm": {"w": 580, "h": 59, "d": 520}},
"BEI3HKBLE": {"file": "BEI3HK-E.glb", "variant": "BEI3HKBLE.AKOR", "layout": "handoff", "bbox_mm": {"w": 580, "h": 59, "d": 520}},
"BEI3HKSLE": {"file": "BEI3HK-E.glb", "variant": "BEI3HKSLE.AKOR", "layout": "handoff", "bbox_mm": {"w": 580, "h": 59, "d": 520}}
```

- 키(`BEI3HKHLE` 등)·`variant`·`layout`·`bbox_mm` 는 기존 값 그대로이고 `file` 만 `BEI3HK-batch07-5989a1.glb` → `BEI3HK-E.glb` 로 바뀝니다.
- 서비스 워커 캐시가 있으면 새로고침 뒤 예전 GLB가 보일 수 있습니다. 캐시 버전을 올리거나 강력 새로고침하세요.

## 2. 대표 SKU 적용 예시 (BEI3HKHLE)
- 카탈로그에서 BEI3HKHLE 를 고르면 `viewer.js` 의 `loadVariant("BEI3HK-E.glb", "BEI3HKHLE.AKOR")` 가 GLB를 한 번 받고 복제본에 그 SKU 색을 입힙니다.
- 앱 배치 규칙 그대로: 원점이 조리대 윗면(`base_m`)에 오고, `rotation.y = -(yaw - 90°)`. yaw 90° 면 조작부가 +Z(방 안쪽)를 봅니다.
- GLB 검사 값으로 계산하면: 조리대 0.9 m 위에 놓았을 때 유리 윗면 0.904 m, 본체 바닥 0.845 m (BEI3AN-E 개발 환경 실측과 같은 값).

## 3. 좌표·단위
- GLB: m, Y 위, 정면(조작부) +Z, 배율 1. **단위 변환이나 축 회전을 더 하지 마세요.**
- 원점: 조리대와 닿는 면(유리 아랫면)의 가운데. 유리는 위로 4 mm(+인쇄 면 0.05 mm), 본체는 아래로 55 mm.
- 프리스탠딩 케이스 위에 놓을 때는 케이스 윗면이 접촉면입니다. 케이스 형상은 들어 있지 않습니다.

## 4. 색상 연결
- GLB 안 `KHR_materials_variants` 이름 = 전체 SKU, 순서 HLE 0 · BLE 1 · SLE 2 (`metadata/family.json`).
- 바뀌는 부위는 `ControlGlass` 하나입니다. 재질 이름 `<SKU>__control_finish`. 조리부 유리(`glass_white`)·인쇄(`printed_grey`)·본체(`case_metal`)는 공통입니다.
- 재질 이름은 앱 `surface.js` 가 덮어쓰는 패턴(`__case_finish`, `__door_finish`, `__trim_finish`, `__panel_`)과 겹치지 않습니다.
- `metadata/<SKU>.json` 의 `color_label` 은 공식 색상명, `render_color_srgb` 는 사진에서 뽑은 렌더용 값입니다. 둘을 섞지 마세요.

## 5. 설치 규칙 연결
- `metadata/installation/<SKU>.json` 에 제품 외형·상판 타공·하부 공간·이격·통풍·전원·케이스 구성을 나눠 두었습니다. 수치마다 출처(`source`)와 위치(`locator`)가 있습니다.
- 공식 자료에 없는 값은 `value: null` 과 `reason` 으로 남겼습니다 (타공 허용 범위, 코너 반경 등). 추정값으로 채우지 마세요.
- 판정 참고 구현: `integration/install_check.py`. 결과는 **'적합 후보'가 최고**이고, 공식값이 없으면 '확인 필요'입니다. 앱 결과를 설치 승인이나 제작 치수로 표시하지 마세요.
- 렌더용 GLB 를 타공·설치 판정 기준으로 쓰지 마세요. 검사용 형상(타공 560×480×65 등)은 편집 원본 F3D 에만 있습니다.

## 6. 테스트 방법
1. 샘플 집에서 주방 수납장 위에 BEI3HKHLE 를 놓고, 크기 0.58×0.059×0.52 m, 조작부가 앞쪽인지 봅니다.
2. 같은 줄에 BEI3HKSLE 를 놓고 두 조작부 색이 각각(흰색 / 옅은 하늘색) 유지되는지 봅니다.
3. 새로고침 뒤 두 배치의 SKU·색이 그대로인지 봅니다.
4. 이번 묶음은 브라우저 검수를 하지 않았습니다. 위 1~3을 등록 뒤 한 번 확인해 주세요. GLB 검사 결과는 `qa/web-check.json`·`qa/glb-inspection.json` 에 있습니다.

## 7. 되돌리기
- `index.json` 의 세 항목 `file` 을 `BEI3HK-batch07-5989a1.glb` 로 되돌리고 `BEI3HK-E.glb` 를 지우면 끝입니다.

## 8. 확인하지 못한 것
- 웹 화면 로딩·색 전환·새로고침 유지: 브라우저 검수를 생략했습니다 (GLB 검사로 대신).
- 저장본(saves) 저장·복원: 로그인이 필요해 시험하지 않았습니다.
- 앱 안에서 이 설치 규칙 JSON 을 조회하는 기능: 앱에 연결 코드가 없습니다 (남은 연결 작업).
- 빌트인 케이스(HZ6020AD·HZ6060AD) 조건: 문서 간 단위·적용 범위가 달라 '확인 필요'입니다.
- 외관 점수는 AI가 공식 사진과 나란히 보고 매긴 점수입니다 (`qa/appearance-score.json`). 사람이 한 번 더 봐 주세요 (`qa/compare/`).
