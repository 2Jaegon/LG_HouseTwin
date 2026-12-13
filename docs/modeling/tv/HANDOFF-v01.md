# LG TV 3D 모델 v01 — 전달 안내

HouseTwin 웹에 넣을 LG 벽걸이형·스탠드형 TV **20개 SKU(형상 그룹 6개, GLB 13개)** 의 3D 모델 묶음입니다.
**개발 환경 검수용 전달본**이며, 운영 배포와 `index.json` 에는 반영하지 않았습니다.

## 1. 압축 안 구성

형상 그룹 하나에 ZIP 두 개가 있습니다.

| 파일 | 받는 사람 | 내용 |
|---|---|---|
| `HouseTwin-LG-TV-<그룹>-web-v01.zip` | 웹개발자 (**필수**) | GLB(스탠드형·벽걸이형), SKU별 설치 정보 JSON, index 항목 제안(`integration/housetwin-index-entry.json`), 적용 안내(`integration/WEB-DEVELOPER-KO.md`), 검수 결과(`qa/`) |
| `HouseTwin-LG-TV-<그룹>-source-v01.zip` | 모델 수정할 사람 (선택) | Fusion 원본(F3D·STEP), Blender 원본(BLEND), 로고 텍스처, 다시 만드는 스크립트 |

그룹별 자세한 적용 방법은 각 web ZIP 안 `integration/WEB-DEVELOPER-KO.md` 에 있습니다. 이 문서는 전체 요약입니다.

## 2. 그룹·GLB·SKU

| 그룹 | GLB 파일 | 크기 w×h×d (mm) | SKU |
|---|---|---|---|
| LCD-STD-75 | `LCD-STD-75-stand.glb` | 1669×1026×361 | 75NU850BES · 75QNED8MBES |
| | `LCD-STD-75-wall.glb` | 1669×963×72.1 | 75NU850BEW · 75QNED8MBEW · 75QNED65BBW |
| LCD-STD-55-65-85 | `LCD-STD-55-65-85-55-stand.glb` | 1228×776×230 | 55NU850BES |
| | `LCD-STD-55-65-85-65-stand.glb` | 1447×901×269 | 65NU850BES · 65QNED8MBES · 65QNED65BBS |
| | `LCD-STD-55-65-85-65-wall.glb` | 1447×838×70.8 | 65NU850BEW · 65QNED8MBEW |
| | `LCD-STD-55-65-85-85-stand.glb` | 1890×1148×362 | 85QNED8MBES |
| | `LCD-STD-55-65-85-85-wall.glb` | 1890×1088×72.4 | 85NU850BEW · 85QNED8MBEW |
| 32LB650 | `32LB650-stand.glb` | 719×456×180 | 32LB650BES |
| 86MRGB83 | `86MRGB83-stand.glb` | 1929×1174×359 | 86MRGB83BES |
| | `86MRGB83-wall.glb` | 1929×1108×51.9 | 86MRGB83BEW |
| OLED77C6-WALL | `OLED77C6-wall.glb` | 1711×982×47.1 | OLED77C6QW |
| 115QNED90 | `115QNED90-stand.glb` | 2565×1524×465 | 115QNED90BS |
| | `115QNED90-wall.glb` | 2565×1469×58.9 | 115QNED90BW |

- 크기는 LG 사양표 값입니다. 스탠드형은 '스탠드 포함', 벽걸이형은 '스탠드 제외' 크기입니다.
- 한 GLB를 같은 크기·같은 몸체의 여러 SKU가 함께 씁니다. SKU마다 바뀌는 것은 화면 아래 로고(LG 마크 / LG QNED 등)뿐이고, GLB 안 `KHR_materials_variants` 로 바뀝니다. variant 이름은 전체 SKU 코드(예: `75NU850BES.AKRG`, 115형은 `.AKRQ`)입니다.

## 3. 웹에 적용하는 법

1. 각 web ZIP의 `web/*.glb` 를 `apps/web/models/products/` 에 복사합니다.
2. `apps/web/models/products/index.json` 의 `models` 에 항목을 **더합니다**. 파일 전체를 바꾸지 마세요.

### 키 규칙 — 먼저 정해 주세요
- 지금 `index.json` 키는 model_name(…NA·…EA·…BK)입니다. 그런데 **스탠드형과 벽걸이형이 같은 model_name** 을 써서, model_name 키 하나에 GLB 두 개를 둘 수 없습니다.
  - 겹치는 model_name: 75NU850BENA, 75QNED8MBEA, 65NU850BENA, 65QNED8MBEA, 85QNED8MBEA, 86MRGB83BEA, 115QNED90BK
- **제안:** 키 = SKU 코드(전체 코드에서 `.AKRG`·`.AKRQ` 를 뺀 것). 아래 항목이 이 제안대로 만든 것이며, 각 web ZIP의 `integration/housetwin-index-entry.json` 과 같습니다.
- model_name 키를 그대로 쓰려면, 스탠드형을 기본으로 두고 벽걸이형은 따로 키를 정해 주세요.
- 앱은 카탈로그 이름에 "벽걸이"가 있으면 벽에 붙여 놓습니다(mount_kind wall). 벽걸이형 SKU를 카탈로그에 넣을 때 이름을 확인하세요.

```json
"75NU850BES":  {"file": "LCD-STD-75-stand.glb", "variant": "75NU850BES.AKRG",  "layout": "handoff", "bbox_mm": {"w": 1669, "h": 1026, "d": 361}},
"75QNED8MBES": {"file": "LCD-STD-75-stand.glb", "variant": "75QNED8MBES.AKRG", "layout": "handoff", "bbox_mm": {"w": 1669, "h": 1026, "d": 361}},
"75NU850BEW":  {"file": "LCD-STD-75-wall.glb",  "variant": "75NU850BEW.AKRG",  "layout": "handoff", "bbox_mm": {"w": 1669, "h": 963, "d": 72.1}},
"75QNED8MBEW": {"file": "LCD-STD-75-wall.glb",  "variant": "75QNED8MBEW.AKRG", "layout": "handoff", "bbox_mm": {"w": 1669, "h": 963, "d": 72.1}},
"75QNED65BBW": {"file": "LCD-STD-75-wall.glb",  "variant": "75QNED65BBW.AKRG", "layout": "handoff", "bbox_mm": {"w": 1669, "h": 963, "d": 72.1}},
"55NU850BES":  {"file": "LCD-STD-55-65-85-55-stand.glb", "variant": "55NU850BES.AKRG",  "layout": "handoff", "bbox_mm": {"w": 1228, "h": 776, "d": 230}},
"65NU850BES":  {"file": "LCD-STD-55-65-85-65-stand.glb", "variant": "65NU850BES.AKRG",  "layout": "handoff", "bbox_mm": {"w": 1447, "h": 901, "d": 269}},
"65QNED8MBES": {"file": "LCD-STD-55-65-85-65-stand.glb", "variant": "65QNED8MBES.AKRG", "layout": "handoff", "bbox_mm": {"w": 1447, "h": 901, "d": 269}},
"65QNED65BBS": {"file": "LCD-STD-55-65-85-65-stand.glb", "variant": "65QNED65BBS.AKRG", "layout": "handoff", "bbox_mm": {"w": 1447, "h": 901, "d": 269}},
"65NU850BEW":  {"file": "LCD-STD-55-65-85-65-wall.glb",  "variant": "65NU850BEW.AKRG",  "layout": "handoff", "bbox_mm": {"w": 1447, "h": 838, "d": 70.8}},
"65QNED8MBEW": {"file": "LCD-STD-55-65-85-65-wall.glb",  "variant": "65QNED8MBEW.AKRG", "layout": "handoff", "bbox_mm": {"w": 1447, "h": 838, "d": 70.8}},
"85QNED8MBES": {"file": "LCD-STD-55-65-85-85-stand.glb", "variant": "85QNED8MBES.AKRG", "layout": "handoff", "bbox_mm": {"w": 1890, "h": 1148, "d": 362}},
"85NU850BEW":  {"file": "LCD-STD-55-65-85-85-wall.glb",  "variant": "85NU850BEW.AKRG",  "layout": "handoff", "bbox_mm": {"w": 1890, "h": 1088, "d": 72.4}},
"85QNED8MBEW": {"file": "LCD-STD-55-65-85-85-wall.glb",  "variant": "85QNED8MBEW.AKRG", "layout": "handoff", "bbox_mm": {"w": 1890, "h": 1088, "d": 72.4}},
"32LB650BES":  {"file": "32LB650-stand.glb", "variant": "32LB650BES.AKRG",  "layout": "handoff", "bbox_mm": {"w": 719, "h": 456, "d": 180}},
"86MRGB83BES": {"file": "86MRGB83-stand.glb", "variant": "86MRGB83BES.AKRG", "layout": "handoff", "bbox_mm": {"w": 1929, "h": 1174, "d": 359}},
"86MRGB83BEW": {"file": "86MRGB83-wall.glb",  "variant": "86MRGB83BEW.AKRG", "layout": "handoff", "bbox_mm": {"w": 1929, "h": 1108, "d": 51.9}},
"OLED77C6QW":  {"file": "OLED77C6-wall.glb",  "variant": "OLED77C6QW.AKRG",  "layout": "handoff", "bbox_mm": {"w": 1711, "h": 982, "d": 47.1}},
"115QNED90BS": {"file": "115QNED90-stand.glb", "variant": "115QNED90BS.AKRQ", "layout": "handoff", "bbox_mm": {"w": 2565, "h": 1524, "d": 465}},
"115QNED90BW": {"file": "115QNED90-wall.glb",  "variant": "115QNED90BW.AKRQ", "layout": "handoff", "bbox_mm": {"w": 2565, "h": 1469, "d": 58.9}}
```

### 기존 항목은 그대로 둡니다
| 기존 키 | 파일 | 이유 |
|---|---|---|
| `65QNED65BBA` | `65QNED65BBA-reuse-r1-ba5c1c.glb` | 이번 대상 65QNED65BBS와 같은 제품의 기존 스탠드형 항목. 바꿀지는 키 규칙을 정한 뒤 판단 |
| `75QNED65BBA` | `QNED75-65B-b29-8fcc61.glb` | 기존 스탠드형 항목. `75QNED65BNA` 와 파일을 같이 써서 **지우면 안 됨**. 이번 대상은 벽걸이형 75QNED65BBW뿐 |

나머지 18개 SKU는 웹에 기존 키가 없어 새로 더하는 것입니다.

## 4. 좌표·배치 (모든 GLB 공통)
- 단위 m, Y가 위, 화면이 +Z, 배율 1. **단위 변환이나 축 회전을 더 하지 마세요.**
- **스탠드형:** 원점은 바닥(다리 밑면) 가운데입니다. 다리만 y=0에 닿습니다. 깊이 가운데가 다리 발판 앞뒤의 가운데라서 몸체는 뒤쪽으로 치우쳐 보입니다(사양표 깊이 = 다리 앞뒤 끝).
- **벽걸이형:** 원점은 본체 아래 끝 가운데이고, 뒷면(벽에 닿는 면)이 z = −d/2 입니다. 앱 `wallmount.js` 가 물건 가운데를 벽 + d/2에 두므로 뒷면이 벽에 붙습니다.
- 벽걸이 거치대 형상과 벽~뒷면 거리는 공식 자료에 없어 넣지 않았습니다.

## 5. 설치 정보
- 각 web ZIP의 `metadata/installation/<SKU>.json` 에 사양표 치수·무게·VESA 규격과 설명서 문구(쪽 번호 포함)가 있습니다. 스탠드형은 주변 간격·가구 가장자리 주의, 벽걸이형은 벽 재질과 거치대 모델명이 들어 있습니다.
- 공식 자료에 없는 값은 `null` 과 이유로 남겼습니다(VESA 나사 규격, 벽 돌출 깊이, 벽걸이 주변 간격 숫자 등). 추정값으로 채우지 마세요.
- 판정 참고 구현: `integration/install_check.py`. 결과는 '적합 후보'가 최고입니다. 앱에서 설치 승인처럼 보여 주지 마세요.

## 6. 검수 결과

| 그룹 | 치수 편차 (공식 규격 대비 최대) | 설치 시험 | 외관 점수 |
|---|---|---|---|
| LCD-STD-75 | 0.05 mm | 통과 | 91 |
| LCD-STD-55-65-85 | 0.05 mm | 통과 | 91 (85QNED8MBES만 90) |
| 32LB650 | 0 mm | 통과 | 90 |
| 86MRGB83 | 0.05 mm | 통과 | 91 |
| OLED77C6-WALL | 0.05 mm | 통과 | 90 |
| 115QNED90 | 0.05 mm | 통과 | 90 |

- 0.05 mm 차이는 화면 아래 로고 스티커 두께입니다. 몸체는 사양표와 같습니다.
- 외관 점수는 AI가 공식 사진(정면·옆·뒤·사선·로고)과 나란히 놓고 매긴 점수입니다. 비교 이미지는 각 web ZIP `qa/compare/` 에 있습니다.

## 7. 등록 뒤 확인 부탁드리는 것
- **편집기 배치는 시험하지 못했습니다.** LCD-STD-75 그룹으로 웹 로더가 스탠드형·벽걸이형 GLB를 정상으로 불러오는 것만 확인했습니다. 나머지 그룹은 같은 규칙이라 GLB 검사로 대신했습니다. 등록 뒤 아래를 봐 주세요.
  1. 스탠드형을 거실 가구 위에 놓았을 때 크기와 방향이 맞고, 다리만 가구 윗면에 닿는지
  2. 벽걸이형을 벽에 붙였을 때 뒷면이 벽에 붙는지
  3. SKU를 바꾸면 화면 아래 로고가 바뀌는지, 새로고침 뒤 SKU가 유지되는지
  4. 화면 반사와 뒷면 광택이 웹 조명에서 너무 밝거나 어둡지 않은지
- **사진 추정값:** 다리 위치·단면, VESA 구멍 높이, 뒷면 단차는 설명서에 치수 도면이 없어 공식 사진으로 정했습니다.
- **85형 스탠드(85QNED8MBES):** 공식 스탠드 사진이 없어 75형 다리 모양을 85형 사양 크기에 맞췄습니다.
- **115QNED90BS 높이:** 사양표 '스탠드 포함 높이'에 1524 mm와 1554 mm 두 값이 있어, 사진과 맞는 1524 mm로 만들었습니다. 1554 mm(몸체를 30 mm 올린 높이)는 모양을 확인할 사진이 없어 만들지 않았습니다.

## 8. 되돌리기
`index.json` 에 더한 키를 지우고 새로 넣은 GLB를 지우면 됩니다. 기존 항목은 바꾸지 않았습니다.
