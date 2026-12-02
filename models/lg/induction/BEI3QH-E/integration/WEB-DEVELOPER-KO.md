# LG 인덕션 BEI3QH-E — 웹개발자 적용 안내 (v01)

이 묶음은 **개발 환경 검수용 전달본**입니다. 운영(housetwin 배포)에는 반영하지 않았습니다.

| 항목 | 값 |
|---|---|
| 대상 SKU | BEI3QEBLOE.AKOR · BEI3QMBLOE.AKOR · BEI3HRBLE.AKOR · BEI3HSBLE.AKOR (4개) |
| 고유 형상 | 1개 (`BEI3QH-E`). 검은 유리 한 장 575×515 mm(조작부 이음선·색 띠 없음, 프레임리스). 본체·설치 치수는 BEI3AN-E 와 같습니다 |
| 색 | 유리 전체가 variant 입니다. QE·HR·HS 세라믹 블랙(같은 값), QM 미라듀어 블랙(보랏빛) |
| 인쇄 | 네 SKU 공통. 실제 유리의 제작사 마크(QE eurokera, QM·HS SCHOTT CERAN, HR 없음)는 SKU마다 달라 넣지 않았습니다 |
| 브라우저 검수 | **생략.** 설치 방식·원점·축·variant 이름 규칙이 웹 등록이 확인된 BEI3AN-E 와 같아 GLB 검사로 대신했습니다 (`qa/web-check.json`) |
| GLB | `web/BEI3QH-E.glb` (텍스처 내장, 카메라·조명·검사용 형상 없음) |

## 1. 복사할 파일
1. `web/BEI3QH-E.glb` → `apps/web/models/products/BEI3QH-E.glb`
2. `apps/web/models/products/index.json` 의 `models` 에서 **아래 네 키만** 바꿉니다. 파일 전체를 바꾸지 마세요.
   내용은 `integration/housetwin-index-entry.json` 의 `models` 와 같습니다.

```json
"BEI3QEBLOE": {"file": "BEI3QH-E.glb", "variant": "BEI3QEBLOE.AKOR", "layout": "handoff", "bbox_mm": {"w": 575, "h": 59, "d": 515}},
"BEI3QMBLOE": {"file": "BEI3QH-E.glb", "variant": "BEI3QMBLOE.AKOR", "layout": "handoff", "bbox_mm": {"w": 575, "h": 59, "d": 515}},
"BEI3HRBLE": {"file": "BEI3QH-E.glb", "variant": "BEI3HRBLE.AKOR", "layout": "handoff", "bbox_mm": {"w": 575, "h": 59, "d": 515}},
"BEI3HSBLE": {"file": "BEI3QH-E.glb", "variant": "BEI3HSBLE.AKOR", "layout": "handoff", "bbox_mm": {"w": 575, "h": 59, "d": 515}}
```

- 기존 항목(jiye `789b91e` 기준, 읽기만 함)과 다른 점:
  - `BEI3QEBLOE`·`BEI3QMBLOE`: `file` 만 `BEI3QE-QM-b25-5d7e14.glb` → `BEI3QH-E.glb`. 키·`variant`·`layout`·`bbox_mm` 는 그대로입니다. 기존 파일은 이 두 키만 씁니다.
  - `BEI3HRBLE`: `file` 이 `BEI3HR-batch08-7a2c05.glb` → `BEI3QH-E.glb` 로 바뀌고 `"variant": "BEI3HRBLE.AKOR"` 가 새로 들어갑니다(기존 항목에는 variant 가 없음).
  - `BEI3HSBLE`: `file` 이 `BEI3HS-batch08-703eb6.glb` → `BEI3QH-E.glb` 로 바뀌고 `"variant": "BEI3HSBLE.AKOR"` 가 새로 들어갑니다.
  - 세 기존 파일은 다른 키가 쓰지 않습니다.
- 서비스 워커 캐시가 있으면 새로고침 뒤 예전 GLB가 보일 수 있습니다. 캐시 버전을 올리거나 강력 새로고침하세요.

## 2. 대표 SKU 적용 예시 (BEI3QEBLOE)
- 카탈로그에서 BEI3QEBLOE 를 고르면 `viewer.js` 의 `loadVariant("BEI3QH-E.glb", "BEI3QEBLOE.AKOR")` 가 GLB를 한 번 받고 복제본에 그 SKU 재질을 입힙니다. `loadVariant` 는 모든 메시의 variant 매핑을 보므로 바뀌는 부위가 유리 전체(`CeramicGlass`)여도 같은 코드로 됩니다(jiye `789b91e` viewer.js 읽기 확인).
- 앱 배치 규칙 그대로: 원점이 조리대 윗면(`base_m`)에 오고, `rotation.y = -(yaw - 90°)`. yaw 90° 면 조작부가 +Z(방 안쪽)를 봅니다.
- GLB 검사 값으로 계산하면: 조리대 0.9 m 위에 놓았을 때 유리 윗면 0.904 m, 본체 바닥 0.845 m (BEI3AN-E 와 같은 높이).

## 3. 좌표·단위
- GLB: m, Y 위, 정면(조작부) +Z, 배율 1. **단위 변환이나 축 회전을 더 하지 마세요.**
- 원점: 조리대와 닿는 면(유리 아랫면)의 가운데. 유리는 위로 4 mm(+인쇄 면 0.05 mm), 본체는 아래로 55 mm. 유리 575×515 mm, 본체 550×470 mm.
- 프리스탠딩 케이스(HZ6085AA·HZ6150AA, 설명서 'BEI3QEBL**, BEI3QMBL**, BEI3QRBL**, BEI3HSBLE, BEI3HRBLE 모델에 한함') 위에 놓을 때는 케이스 윗면이 접촉면입니다. 케이스 형상은 들어 있지 않습니다. 580×520 모델용 HZ6085AD·HZ6150AD 와 다릅니다.

## 4. 색상 연결
- GLB 안 `KHR_materials_variants` 이름 = 전체 SKU, 순서 QE 0 · QM 1 · HR 2 · HS 3 (`metadata/family.json`).
- 바뀌는 부위는 유리 `CeramicGlass` 하나입니다. 재질 이름 `<SKU>__glass_finish`. QE·HR·HS 는 같은 값이라 화면에서 같게 보이고, QM 만 보랏빛이 납니다. 인쇄(`printed_grey`)·본체(`case_metal`)는 공통입니다.
- 재질 이름은 앱 `surface.js` 가 덮어쓰는 패턴(`__case_finish`, `__door_finish`, `__trim_finish`, `__panel_`)과 겹치지 않습니다.
- `metadata/<SKU>.json` 의 `color_label` 은 공식 색상명, `render_color_srgb` 는 렌더용 바탕색입니다(검은 유리는 사진 밝기 대부분이 반사라 바탕색이 사진보다 어둡습니다). 둘을 섞지 마세요.

## 5. 설치 규칙 연결
- `metadata/installation/<SKU>.json` 에 제품 외형·상판 타공·하부 공간·이격·통풍·전원·케이스 구성을 나눠 두었습니다. 수치마다 출처(`source`)와 위치(`locator`)가 있습니다. 설명서 MFL71922911 의 BEI3QEBL**·QMBL** 칸과 BEI3H****(BEI3HK*** 제외) 칸 값입니다.
- 공식 자료에 없는 값은 `value: null` 과 `reason` 으로 남겼습니다 (타공 허용 범위, 코너 반경 등). 추정값으로 채우지 마세요.
- 판정 참고 구현: `integration/install_check.py`. 결과는 **'적합 후보'가 최고**이고, 공식값이 없으면 '확인 필요'입니다. 앱 결과를 설치 승인이나 제작 치수로 표시하지 마세요.
- 렌더용 GLB 를 타공·설치 판정 기준으로 쓰지 마세요. 검사용 형상(타공 560×480×65 등)은 편집 원본 F3D 에만 있습니다.

## 6. 테스트 방법
1. 샘플 집에서 주방 수납장 위에 BEI3QEBLOE 를 놓고, 크기 0.575×0.059×0.515 m, 조작부가 앞쪽인지, 검은 유리 한 장(조작부 띠 없음)인지 봅니다.
2. 같은 줄에 BEI3QMBLOE 를 놓고 유리가 보랏빛으로 바뀌는지, BEI3HRBLE·BEI3HSBLE 가 QE 와 같은 검은 유리로 나오는지 봅니다.
3. 새로고침 뒤 네 배치의 SKU 가 그대로인지 봅니다.
4. 이번 묶음은 브라우저 검수를 하지 않았습니다. 위 1~3을 등록 뒤 한 번 확인해 주세요. 특히 검은 유리가 웹 조명에서 너무 밝거나 어둡지 않은지 봐 주세요. GLB 검사 결과는 `qa/web-check.json`·`qa/glb-inspection.json` 에 있습니다.

## 7. 되돌리기
- `index.json` 의 네 항목을 기존 값으로 되돌리고(`BEI3QEBLOE`·`BEI3QMBLOE` → `BEI3QE-QM-b25-5d7e14.glb`, 각 variant 그대로 / `BEI3HRBLE` → `BEI3HR-batch08-7a2c05.glb`, variant 없음 / `BEI3HSBLE` → `BEI3HS-batch08-703eb6.glb`, variant 없음) `BEI3QH-E.glb` 를 지우면 끝입니다.

## 8. 확인하지 못한 것
- 웹 화면 로딩·variant 전환·새로고침 유지: 브라우저 검수를 생략했습니다 (GLB 검사로 대신).
- 검은 유리 반사가 웹 조명에서 사진처럼 보이는지: Blender Cycles 렌더로만 비교했습니다.
- 저장본(saves) 저장·복원: 로그인이 필요해 시험하지 않았습니다.
- 앱 안에서 이 설치 규칙 JSON 을 조회하는 기능: 앱에 연결 코드가 없습니다 (남은 연결 작업).
- 빌트인 케이스(HZ6020AA·HZ6060AA) 조건: 설명서 치수에 단위가 없어 '확인 필요'입니다.
- 유리 모서리 둥글기(사진 약 6.5 mm)와 유리 제작사 마크는 모델에 넣지 않았습니다.
- 외관 점수는 AI가 공식 사진과 나란히 보고 매긴 점수입니다 (`qa/appearance-score.json`). 사람이 한 번 더 봐 주세요 (`qa/compare/`).
