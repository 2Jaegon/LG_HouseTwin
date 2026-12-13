# LG 정수기 3D 모델 v01 — 전달 안내

HouseTwin 웹에 넣을 LG 정수기 **20개 SKU(형상 그룹 10개, GLB 14개)** 의 3D 모델 묶음입니다.
**개발 환경 검수용 전달본**이며, 운영 배포와 `index.json`·`companions.json` 에는 반영하지 않았습니다.

## 1. 압축 안 구성

형상 그룹 하나에 ZIP 두 개가 있습니다.

| 파일 | 받는 사람 | 내용 |
|---|---|---|
| `HouseTwin-LG-WaterPurifier-<그룹>-web-v01.zip` | 웹개발자 (**필수**) | GLB, SKU별 색·설치 정보 JSON, index 항목 제안(`integration/housetwin-index-entry.json`), 적용 안내(`integration/WEB-DEVELOPER-KO.md`), 검수 결과(`qa/`) |
| `HouseTwin-LG-WaterPurifier-<그룹>-source-v01.zip` | 모델 수정할 사람 (선택) | Fusion 원본(F3D·STEP), Blender 원본(BLEND), 텍스처, 다시 만드는 스크립트 |

그룹별 자세한 적용 방법은 각 web ZIP 안 `integration/WEB-DEVELOPER-KO.md` 에 있습니다. 이 문서는 전체 요약입니다.

## 2. 그룹·GLB·SKU

| 그룹 | 설치 | GLB 파일 | 크기 w×h×d (mm) | SKU |
|---|---|---|---|---|
| DESK-168 | 데스크 | `DESK-168-desk.glb` | 168×418×485 | WD520VHT · WD523VCT · WD520AWB · WD524VHMT · WD323ACB |
| LIGHTON-S | 데스크 | `LIGHTON-S-desk.glb` | 132×358×292 | WD121MCB · WD221MCB |
| LIGHTON-CH | 데스크 | `LIGHTON-CH-desk.glb` | 132×363×425 | WD520MH |
| SLIM-WD522 | 데스크 | `SLIM-WD522-desk.glb` | 132×363×451 | WD522MH |
| WD525-MOVING | 데스크 | `WD525-MOVING-desk.glb` | 170×460×550 | WD525ACB |
| ICE-WD72X | 데스크 | `ICE-WD72X-nocover.glb` | 240×465×497 | WD723RH |
| | | `ICE-WD72X-cover.glb` | 240×465×497 | WD724RE · WD721RE |
| STAND-SLIM-WS511 | 스탠드 | `STAND-SLIM-WS511-stand.glb` | 260×1158×467 | WS511SH |
| STAND-WS513 | 스탠드 | `STAND-WS513-stand.glb` | 360×1257×462 | WS513SH |
| BUILTIN-WU523 | 빌트인 | `BUILTIN-WU523-body.glb` (싱크대 아래 본체) | 170×420×410 | WU523AWB · WU523ACB |
| | | `BUILTIN-WU523-faucet.glb` (상판 파우셋) | 48×264×188 | 〃 |
| BUILTIN-DUAL-WU9X3 | 빌트인 | `BUILTIN-DUAL-WU9X3-body.glb` | 170×420×410 | WU923AS · WU923ACB · WU823AS |
| | | `BUILTIN-DUAL-WU9X3-faucet.glb` (듀얼 스윙) | 48×264×188 | 〃 |

- 한 GLB를 같은 모양의 여러 SKU가 같이 씁니다. SKU마다 바뀌는 색·조작부 인쇄는 GLB 안 `KHR_materials_variants` 로 바뀌며, variant 이름은 전체 SKU 코드(예: `WD520VHT.AKOR`)입니다.
- **GLB 크기가 카탈로그 값보다 큰 그룹이 있습니다**(DESK-168·LIGHTON-S·WD525-MOVING 등). 사양표 '제품 크기'는 출수부·받침을 뺀 본체 값이고, GLB는 LG 공식 설치 가이드 그림의 출수부 포함 외곽으로 만들었기 때문입니다. 예: DESK-168 카탈로그 168×398×400 → GLB 168×418×485. 배치 상자를 카탈로그 값으로 그리면 머리가 위·앞으로 튀어나오니, `bbox_mm` 은 위 GLB 값을 써 주세요.
- ICE-WD72X 는 정면 사진에서 WD723RH만 얼음 출수 가이드 판이 없어 GLB를 둘로 나눴습니다.

## 3. 웹에 적용하는 법

1. 각 web ZIP의 `web/*.glb` 를 `apps/web/models/products/` 에 복사합니다.
2. `apps/web/models/products/index.json` 의 `models` 에 아래 키를 더하거나 바꿉니다. 파일 전체를 바꾸지 마세요.
3. 빌트인 파우셋은 `apps/web/models/products/companions.json` 의 `models` 에 더합니다(아래 4번).

- 키는 SKU 코드(전체 코드에서 `.AKOR` 를 뺀 것)이고, `data/catalog/products.json` 의 `sku` 와 같습니다. 정수기는 TV처럼 이름이 겹치는 문제가 없습니다.

```json
"WD520VHT":  {"file": "DESK-168-desk.glb", "variant": "WD520VHT.AKOR",  "layout": "handoff", "bbox_mm": {"w": 168, "h": 418, "d": 485}},
"WD523VCT":  {"file": "DESK-168-desk.glb", "variant": "WD523VCT.AKOR",  "layout": "handoff", "bbox_mm": {"w": 168, "h": 418, "d": 485}},
"WD520AWB":  {"file": "DESK-168-desk.glb", "variant": "WD520AWB.AKOR",  "layout": "handoff", "bbox_mm": {"w": 168, "h": 418, "d": 485}},
"WD524VHMT": {"file": "DESK-168-desk.glb", "variant": "WD524VHMT.AKOR", "layout": "handoff", "bbox_mm": {"w": 168, "h": 418, "d": 485}},
"WD323ACB":  {"file": "DESK-168-desk.glb", "variant": "WD323ACB.AKOR",  "layout": "handoff", "bbox_mm": {"w": 168, "h": 418, "d": 485}},
"WD121MCB":  {"file": "LIGHTON-S-desk.glb", "variant": "WD121MCB.AKOR", "layout": "handoff", "bbox_mm": {"w": 132, "h": 358, "d": 292}},
"WD221MCB":  {"file": "LIGHTON-S-desk.glb", "variant": "WD221MCB.AKOR", "layout": "handoff", "bbox_mm": {"w": 132, "h": 358, "d": 292}},
"WD520MH":   {"file": "LIGHTON-CH-desk.glb", "variant": "WD520MH.AKOR", "layout": "handoff", "bbox_mm": {"w": 132, "h": 363, "d": 425}},
"WD522MH":   {"file": "SLIM-WD522-desk.glb", "variant": "WD522MH.AKOR", "layout": "handoff", "bbox_mm": {"w": 132, "h": 363, "d": 451}},
"WD525ACB":  {"file": "WD525-MOVING-desk.glb", "variant": "WD525ACB.AKOR", "layout": "handoff", "bbox_mm": {"w": 170, "h": 460, "d": 550}},
"WD723RH":   {"file": "ICE-WD72X-nocover.glb", "variant": "WD723RH.AKOR", "layout": "handoff", "bbox_mm": {"w": 240, "h": 465, "d": 497}},
"WD724RE":   {"file": "ICE-WD72X-cover.glb",   "variant": "WD724RE.AKOR", "layout": "handoff", "bbox_mm": {"w": 240, "h": 465, "d": 497}},
"WD721RE":   {"file": "ICE-WD72X-cover.glb",   "variant": "WD721RE.AKOR", "layout": "handoff", "bbox_mm": {"w": 240, "h": 465, "d": 497}},
"WS511SH":   {"file": "STAND-SLIM-WS511-stand.glb", "variant": "WS511SH.AKOR", "layout": "handoff", "bbox_mm": {"w": 260, "h": 1158, "d": 467}},
"WS513SH":   {"file": "STAND-WS513-stand.glb",      "variant": "WS513SH.AKOR", "layout": "handoff", "bbox_mm": {"w": 360, "h": 1257, "d": 462}},
"WU523AWB":  {"file": "BUILTIN-WU523-body.glb", "variant": "WU523AWB.AKOR", "layout": "handoff", "bbox_mm": {"w": 170, "h": 420, "d": 410}},
"WU523ACB":  {"file": "BUILTIN-WU523-body.glb", "variant": "WU523ACB.AKOR", "layout": "handoff", "bbox_mm": {"w": 170, "h": 420, "d": 410}},
"WU923AS":   {"file": "BUILTIN-DUAL-WU9X3-body.glb", "variant": "WU923AS.AKOR",  "layout": "handoff", "bbox_mm": {"w": 170, "h": 420, "d": 410}},
"WU923ACB":  {"file": "BUILTIN-DUAL-WU9X3-body.glb", "variant": "WU923ACB.AKOR", "layout": "handoff", "bbox_mm": {"w": 170, "h": 420, "d": 410}},
"WU823AS":   {"file": "BUILTIN-DUAL-WU9X3-body.glb", "variant": "WU823AS.AKOR",  "layout": "handoff", "bbox_mm": {"w": 170, "h": 420, "d": 410}}
```

- 데스크·스탠드 15개 SKU는 웹에 기존 키가 없어 새로 더합니다.
- 빌트인 5개 SKU는 기존 키가 있어 `file` 을 바꿉니다(아래 표).

## 4. 빌트인 파우셋 (`companions.json`)

```json
"WU523AWB": {"file": "BUILTIN-WU523-faucet.glb",      "variant": "WU523AWB.AKOR", "offset_m": [0, 0.85, -0.03]},
"WU523ACB": {"file": "BUILTIN-WU523-faucet.glb",      "variant": "WU523ACB.AKOR", "offset_m": [0, 0.85, -0.03]},
"WU923AS":  {"file": "BUILTIN-DUAL-WU9X3-faucet.glb", "variant": "WU923AS.AKOR",  "offset_m": [0, 0.85, -0.03]},
"WU923ACB": {"file": "BUILTIN-DUAL-WU9X3-faucet.glb", "variant": "WU923ACB.AKOR", "offset_m": [0, 0.85, -0.03]},
"WU823AS":  {"file": "BUILTIN-DUAL-WU9X3-faucet.glb", "variant": "WU823AS.AKOR",  "offset_m": [0, 0.85, -0.03]}
```

- `offset_m` 은 본체 바닥 가운데 기준 [x, 위, 앞] 입니다.
- **파우셋 원점이 기존과 다릅니다.** 새 파우셋 GLB의 원점은 바닥 가운데라서, 싱크대 구멍에 꽂히는 기둥이 원점에서 70 mm 뒤(z = −0.07 m)에 있습니다. 기존 웹 파우셋은 기둥이 원점이었습니다. 그래서 offset을 [0, 0.85, −0.03] 으로 바꿔 기존과 같은 자리에 오게 했습니다.
- 조리대 높이 850 mm, 본체 가운데에서 100 mm 뒤라는 값은 기존 웹 가정을 그대로 따른 것이고 공식값이 아닙니다.

### 바뀌는 기존 항목

| SKU | 기존 본체 GLB | 기존 파우셋 GLB | 기존 파일 지워도 되나 |
|---|---|---|---|
| WU523AWB · WU523ACB | `WU523-reuse-r1-3c87ee.glb` | `WU523-faucet-component-reuse-r1-part.glb` | 다른 키가 쓰는지 확인 뒤 |
| WU923AS · WU923ACB · WU823AS | `WU-dual-body-b66-facec5.glb` | `WU-dual-faucet-b66-part.glb` | **지우지 마세요** — 이번 대상이 아닌 `WU923AWB` 가 계속 씁니다 |

## 5. 좌표·배치 (모든 GLB 공통)
- 단위 m, Y가 위, 정면(출수부·조작부)이 +Z, 배율 1. **단위 변환이나 축 회전을 더 하지 마세요.**
- 원점은 각 GLB bbox 바닥 가운데입니다. 데스크·스탠드는 발·받침 밑면이 y=0이고, 빌트인 본체는 받침 밑면, 파우셋은 기둥 밑면(조리대 윗면)이 y=0입니다.

## 6. 설치 정보
- 각 web ZIP의 `metadata/installation/<SKU>.json` 에 사양표 치수와 LG 공식 설치 가이드 기준값(주변 간격, 빌트인은 싱크대 타공·하부 공간 등)이 출처와 함께 들어 있습니다.
- 공식 자료에 없는 값은 `null` 과 이유로 남겼습니다. 추정값으로 채우지 마세요.
- 판정 참고 구현: `integration/install_check.py`. 결과는 '적합 후보'가 최고입니다. 앱에서 설치 승인처럼 보여 주지 마세요.

## 7. 검수 결과

| 그룹 | 치수 편차 | 설치 시험 | 외관 점수 | 브라우저 검수 |
|---|---|---|---|---|
| DESK-168 | 0 mm | 통과 | 91 | 로더 검사 통과 (데스크형 첫 그룹) |
| LIGHTON-S | 0 mm | 통과 | 92 | GLB 검사로 대신 |
| LIGHTON-CH | 0 mm | 통과 | 92 | GLB 검사로 대신 |
| SLIM-WD522 | 0 mm | 통과 | 90 | GLB 검사로 대신 |
| WD525-MOVING | 0 mm | 통과 | 90 | GLB 검사로 대신 |
| ICE-WD72X | 0 mm | 통과 | 90 | GLB 검사로 대신 |
| STAND-SLIM-WS511 | 0 mm | 통과 | 90 | 로더 검사 통과 (스탠드형 첫 그룹) |
| STAND-WS513 | 0 mm | 통과 | 90 | GLB 검사로 대신 |
| BUILTIN-WU523 | 0 mm | 통과 | 90 | 로더 검사 통과 (빌트인 첫 그룹: 본체 + 파우셋) |
| BUILTIN-DUAL-WU9X3 | 0 mm | 통과 | 90 | GLB 검사로 대신 |

- 외관 점수는 AI가 공식 사진과 같은 구도로 놓고 매긴 점수입니다. 비교 이미지는 각 web ZIP `qa/compare/` 에 있습니다.

## 8. 등록 뒤 확인 부탁드리는 것
- **편집기 배치는 시험하지 못했습니다.** 데스크·스탠드·빌트인 각 첫 그룹에서 웹 로더가 GLB를 정상으로 불러오는 것만 확인했습니다. 등록 뒤 아래를 봐 주세요.
  1. 데스크형을 주방 조리대 위에, 스탠드형을 바닥에 놓았을 때 크기와 방향(출수부가 앞)이 맞는지
  2. 빌트인은 본체가 싱크대 아래에, 파우셋이 조리대 위 기존 자리에 오는지
  3. SKU를 바꾸면 색과 조작부 인쇄가 바뀌는지, 새로고침 뒤 유지되는지
- **정해 주셔야 할 것 (빌트인)**
  - 파우셋 원점(바닥 가운데, 기둥 70 mm 뒤)과 offset [0, 0.85, −0.03] 을 그대로 쓸지, 원점을 기둥으로 옮길지
  - 조리대 높이 850 mm·뒤 100 mm 가정을 앱에서 사용자가 정하게 할지
  - 빌트인 본체 색: 공식 그림이 은색이라 SKU 모두 은색으로 만들었습니다. 기존 웹 GLB는 SKU 색을 본체에 입혔습니다.
- **사진 추정값:** 설명서·설치 가이드에 없는 세부 모양(출수부 곡면, 조작부 위치, 통풍구 등)은 공식 사진으로 정했습니다.

## 9. 되돌리기
- 새로 더한 키는 지우고, 빌트인 5개 키는 `file` 을 4번 표의 기존 파일로, `companions.json` 도 기존 파우셋 파일과 기존 offset으로 되돌린 뒤 새 GLB를 지우면 됩니다.
