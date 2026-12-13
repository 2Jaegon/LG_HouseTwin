# LG TV 86MRGB83 — 웹개발자 적용 안내 (v01)

이 묶음은 **개발 환경 검수용 전달본**입니다. 운영(housetwin 배포)·index.json 에는 반영하지 않았습니다.

| 항목 | 값 |
|---|---|
| 대상 SKU | 86MRGB83BES.AKRG, 86MRGB83BEW.AKRG (2개) |
| GLB | `web/86MRGB83-stand.glb`, `web/86MRGB83-wall.glb` (텍스처 내장, 카메라·조명 없음) |
| 공통 형상 | 스탠드형·벽걸이형 SKU 몸체(화면·앞 테두리·턱·위 평판·아래 몸체·단자부·조이스틱)가 같다. 스탠드형 GLB 에만 양끝 다리(몸체 뒤로 올라가는 기둥 포함). 로고 데칼 재질 variant 는 SKU 마다 하나 |
| 묶은 근거 | 86MRGB83BES·BEW 사양표 값 동일(제외 1929×1108×51.9, 포함 1929×1174×359, 스탠드 1700×359, VESA 600×400, 45.5 kg), 같은 model_name 86MRGB83BEA |
| 브라우저 검수 | GLB 검사로 대신함(통과) — 브라우저 로더 검사는 그룹 1 LCD-STD-75 에서 스탠드형·벽걸이형 모두 통과, 편집기 배치는 미실시 (`qa/web-check.json`) |

## 1. 복사할 파일
1. `web/86MRGB83-stand.glb`, `web/86MRGB83-wall.glb` → `apps/web/models/products/`
2. `apps/web/models/products/index.json` 의 `models` 에 항목을 **더합니다**. 파일 전체를 바꾸지 마세요.

### 키 규칙 (결정 필요)
- 지금 index.json 키는 model_name(…NA/…EA)입니다. 그런데 이 그룹은 **같은 model_name 에 스탠드형·벽걸이형 GLB 가 둘** 있습니다
  (86MRGB83BEA: 86MRGB83BES·86MRGB83BEW).
- 제안: 키 = SKU 코드(전체 코드에서 `.AKRG` 뺀 것). 아래가 `housetwin-index-entry.json` 의 `models` 입니다.

```json
"86MRGB83BES": {"file": "86MRGB83-stand.glb", "variant": "86MRGB83BES.AKRG", "layout": "handoff", "bbox_mm": {"w": 1929, "h": 1174, "d": 359}},
"86MRGB83BEW": {"file": "86MRGB83-wall.glb", "variant": "86MRGB83BEW.AKRG", "layout": "handoff", "bbox_mm": {"w": 1929, "h": 1108, "d": 51.9}}
```

- model_name 키를 그대로 쓰려면 키당 하나만 둘 수 있으니 스탠드형을 기본으로 두고 벽걸이형은 따로 정해 주세요.
- 86MRGB83 은 웹 카탈로그에 기존 항목이 없습니다(새 키 제안).
- 앱은 카탈로그 이름에 "벽걸이"가 있으면 벽 부착(mount_kind wall)으로 놓습니다. 벽걸이형 SKU 를 카탈로그에 넣을 때 이름을 확인하세요.

## 2. 좌표·단위
- GLB: m, Y 위, 정면(화면) +Z, 배율 1. **단위 변환이나 축 회전을 더 하지 마세요.**
- 스탠드형: 원점 = 바닥(다리 밑면) 가운데. 다리만 y=0 에 닿습니다. 다리 발판 앞뒤 359 mm 의 가운데가 z=0 이라 몸체는 z 로 치우쳐 있습니다(사양표 깊이 359 = 다리 앞뒤 끝).
- 벽걸이형: 원점 = 본체 아래 끝 가운데, 뒤 가운데 판(벽에 닿는 면)이 z = -25.95 mm. 앱 wallmount.js 가 물건 가운데를 벽 + d/2 에 두므로 뒷면이 벽에 붙습니다.
- 벽걸이 거치대(WB24GDC, 벽밀착 여부 미확인) 형상과 벽~뒷면 거리는 공식 자료에 없어 넣지 않았습니다(`wall_projection_depth_mm: null`).

## 3. 색·로고 연결
- GLB 마다 `KHR_materials_variants` 이름 = 전체 SKU. 순서는 `metadata/family.json` 의 outputs[].variants.
- 바뀌는 것은 턱 위 로고 데칼(`Logo`) 재질 `<전체 SKU>__logo` 하나입니다(두 SKU 모두 턱 가운데 LG 마크. SKU 마다 variant 하나). 몸체 재질(stand_dark, tv_back, tv_chin, tv_frame, tv_plate, tv_port, tv_screen)은 공통입니다.
- 재질 이름은 앱 `surface.js` 가 덮어쓰는 패턴(`glass`, `finish`, `__case_finish`, `__door_finish`, `__trim_finish`, `__panel_`)과 겹치지 않습니다.

## 4. 설치 규칙 연결
- `metadata/installation/<SKU>.json`: 사양표 치수·무게·VESA 600×400, 설명서(쪽 번호 포함) 문구. 스탠드형은 천장·옆벽 10 cm, 뒷벽 10 cm(“모델별로 상이할 수 있습니다”), 가구 가장자리에 걸치지 않기. 벽걸이형은 벽 재질 예시(콘크리트·자연석·조적 벽돌)와 설명서 문구 '벽밀착 벽걸이로 설치한 경우 벽에 밀착'(거치대가 벽밀착형인지는 확인 못 한 것 있음).
- 공식 자료에 없는 값은 `value: null` + `reason` (VESA 나사 규격, 벽 돌출 깊이, 벽걸이 주변 간격 숫자). 추정값으로 채우지 마세요. VESA 구멍 높이는 사진 추정으로 표시했습니다.
- 판정 참고 구현: `integration/install_check.py` (`evaluate(rules, site, config)`). 결과는 **'적합 후보'가 최고**입니다. 시험 결과는 `qa/installation-tests.json`.

## 5. 테스트 방법
1. 샘플 집 거실 가구 위에 스탠드형(예: 86MRGB83BES)을 놓고 크기 1.929×1.174×0.359 m, 다리만 가구 윗면에 닿는지, 화면이 방 쪽(+Z)인지 봅니다.
2. 벽에 벽걸이형(예: 86MRGB83BEW)을 붙이고 크기 1.929×1.108×0.052 m, 뒷면이 벽에 붙는지 봅니다.
3. 스탠드형·벽걸이형 모두 턱 가운데 LG 마크가 보이고 새로고침 뒤 SKU 가 유지되는지 봅니다.
4. 이 그룹은 브라우저 검수 대신 GLB 검사로 대신했습니다(스탠드형·벽걸이형 로더 검사는 그룹 1 에서 통과, `qa/web-check.json`). 등록 뒤 위 1~3과 편집기 배치를 확인해 주세요.

## 6. 되돌리기
- index.json 에 더한 키를 지우고 GLB 파일을 지우면 끝입니다(기존 항목은 바꾸지 않았음).

## 7. 확인하지 못한 것
- 앱 편집기에서의 배치·새로고침 유지 (`qa/web-check.json` editor_placement).
- 화면 반사·뒷면 광택이 웹 조명에서 사진처럼 보이는지: Blender Cycles 렌더로만 비교했습니다.
- 벽걸이 거치대 치수·벽 돌출 깊이 (공식 자료 없음).
