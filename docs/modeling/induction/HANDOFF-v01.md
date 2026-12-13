# LG 순수 인덕션 3D 모델 v01 — 전달 안내

HouseTwin 웹에 넣을 LG 순수 인덕션 **20개 SKU(모델 10개)** 의 3D 모델 묶음입니다.
**개발 환경 검수용 전달본**이며, 운영 배포에는 반영하지 않았습니다.

## 1. 압축 안 구성

모델 하나에 ZIP 두 개가 있습니다.

| 파일 | 받는 사람 | 내용 |
|---|---|---|
| `HouseTwin-LG-Induction-<모델>-web-v01.zip` | 웹개발자 (**필수**) | GLB 1개, SKU별 색·설치 정보 JSON, 적용 안내(`integration/WEB-DEVELOPER-KO.md`), 검수 결과(`qa/`) |
| `HouseTwin-LG-Induction-<모델>-source-v01.zip` | 모델 수정할 사람 (선택) | Fusion 원본(F3D·STEP), Blender 원본(BLEND), 인쇄 텍스처, 다시 만드는 스크립트 |

- BEI3AN-E만 파일 이름에 모델명이 없습니다(`HouseTwin-LG-Induction-web-v01.zip`, `...-source-v01.zip`).
- 모델별 자세한 적용 방법·주의 사항은 각 web ZIP 안 `integration/WEB-DEVELOPER-KO.md` 에 있습니다. 이 문서는 전체 요약입니다.

## 2. 모델과 SKU

| 모델 (GLB 파일) | SKU | 크기 w×d (mm) | 특징 |
|---|---|---|---|
| `BEI3AN-E.glb` | BEI3ANHLE · BEI3ANBLE · BEI3ANPLE | 580×520 | 기본형. **이미 웹 등록·표시 확인됨** |
| `BEI3HK-E.glb` | BEI3HKHLE · BEI3HKBLE · BEI3HKSLE | 580×520 | 2026 출시 |
| `BEI3QK-OE.glb` | BEI3QKBLOE · BEI3QKHLOE | 580×520 | |
| `BEF3ANHL-E.glb` | BEF3ANHLE · BEF3ANHLOE | 580×520 | 와이드존 |
| `BEI3QH-E.glb` | BEI3QEBLOE · BEI3QMBLOE · BEI3HRBLE · BEI3HSBLE | 575×515 | 검은 유리 |
| `BEI3AMBL-OE.glb` | BEI3AMBLOE | 575×515 | 미라듀어 유리 |
| `BEI3ASML-OE.glb` | BEI3ASMLOE | 575×515 | 매트라인 유리 |
| `BEF3ASML-E.glb` | BEF3ASMLE · BEF3ASMLOE | 575×515 | 매트라인 + 와이드존 |
| `BEI3AMB4-E.glb` | BEI3AMB4E | 575×515 | 둘레 금속 프레임 |
| `BEF3AMB4-E.glb` | BEF3AMB4E | 575×515 | 금속 프레임 + 와이드존 |

- 높이는 모두 59 mm(유리 위 4 mm + 본체 아래 55 mm)입니다.
- 한 GLB를 여러 SKU가 같이 씁니다. SKU별 색은 GLB 안 `KHR_materials_variants` 로 바뀌며, variant 이름은 전체 SKU 코드(예: `BEI3QEBLOE.AKOR`)입니다.

## 3. 웹에 적용하는 법

1. 각 web ZIP의 `web/<모델>.glb` 를 `apps/web/models/products/` 에 복사합니다.
2. `apps/web/models/products/index.json` 의 `models` 에서 **아래 SKU 키만** 바꿉니다. 파일 전체를 바꾸지 마세요.
   (각 web ZIP의 `integration/housetwin-index-entry.json` 과 같은 값입니다.)

```json
"BEI3HKHLE":  {"file": "BEI3HK-E.glb",    "variant": "BEI3HKHLE.AKOR",  "layout": "handoff", "bbox_mm": {"w": 580, "h": 59, "d": 520}},
"BEI3HKBLE":  {"file": "BEI3HK-E.glb",    "variant": "BEI3HKBLE.AKOR",  "layout": "handoff", "bbox_mm": {"w": 580, "h": 59, "d": 520}},
"BEI3HKSLE":  {"file": "BEI3HK-E.glb",    "variant": "BEI3HKSLE.AKOR",  "layout": "handoff", "bbox_mm": {"w": 580, "h": 59, "d": 520}},
"BEI3QKBLOE": {"file": "BEI3QK-OE.glb",   "variant": "BEI3QKBLOE.AKOR", "layout": "handoff", "bbox_mm": {"w": 580, "h": 59, "d": 520}},
"BEI3QKHLOE": {"file": "BEI3QK-OE.glb",   "variant": "BEI3QKHLOE.AKOR", "layout": "handoff", "bbox_mm": {"w": 580, "h": 59, "d": 520}},
"BEF3ANHLE":  {"file": "BEF3ANHL-E.glb",  "variant": "BEF3ANHLE.AKOR",  "layout": "handoff", "bbox_mm": {"w": 580, "h": 59, "d": 520}},
"BEF3ANHLOE": {"file": "BEF3ANHL-E.glb",  "variant": "BEF3ANHLOE.AKOR", "layout": "handoff", "bbox_mm": {"w": 580, "h": 59, "d": 520}},
"BEI3QEBLOE": {"file": "BEI3QH-E.glb",    "variant": "BEI3QEBLOE.AKOR", "layout": "handoff", "bbox_mm": {"w": 575, "h": 59, "d": 515}},
"BEI3QMBLOE": {"file": "BEI3QH-E.glb",    "variant": "BEI3QMBLOE.AKOR", "layout": "handoff", "bbox_mm": {"w": 575, "h": 59, "d": 515}},
"BEI3HRBLE":  {"file": "BEI3QH-E.glb",    "variant": "BEI3HRBLE.AKOR",  "layout": "handoff", "bbox_mm": {"w": 575, "h": 59, "d": 515}},
"BEI3HSBLE":  {"file": "BEI3QH-E.glb",    "variant": "BEI3HSBLE.AKOR",  "layout": "handoff", "bbox_mm": {"w": 575, "h": 59, "d": 515}},
"BEI3AMBLOE": {"file": "BEI3AMBL-OE.glb", "variant": "BEI3AMBLOE.AKOR", "layout": "handoff", "bbox_mm": {"w": 575, "h": 59, "d": 515}},
"BEI3ASMLOE": {"file": "BEI3ASML-OE.glb", "variant": "BEI3ASMLOE.AKOR", "layout": "handoff", "bbox_mm": {"w": 575, "h": 59, "d": 515}},
"BEF3ASMLE":  {"file": "BEF3ASML-E.glb",  "variant": "BEF3ASMLE.AKOR",  "layout": "handoff", "bbox_mm": {"w": 575, "h": 59, "d": 515}},
"BEF3ASMLOE": {"file": "BEF3ASML-E.glb",  "variant": "BEF3ASMLOE.AKOR", "layout": "handoff", "bbox_mm": {"w": 575, "h": 59, "d": 515}},
"BEI3AMB4E":  {"file": "BEI3AMB4-E.glb",  "variant": "BEI3AMB4E.AKOR",  "layout": "handoff", "bbox_mm": {"w": 575, "h": 59, "d": 515}},
"BEF3AMB4E":  {"file": "BEF3AMB4-E.glb",  "variant": "BEF3AMB4E.AKOR",  "layout": "handoff", "bbox_mm": {"w": 575, "h": 59, "d": 515}}
```

- BEI3AN-E 세 SKU는 이미 적용되어 있어 위에서 뺐습니다.
- 서비스 워커 캐시가 있으면 예전 GLB가 보일 수 있습니다. 캐시 버전을 올리거나 강력 새로고침하세요.

## 4. 기존 임시 GLB 정리

| 기존 파일 | 바뀌는 SKU | 지워도 되나 |
|---|---|---|
| `BEI3HK-batch07-5989a1.glb` | BEI3HKHLE·HKBLE·HKSLE | 다른 키가 쓰는지 확인 뒤 |
| `BEI3QK-team-r1-335922.glb` | BEI3QKBLOE·QKHLOE | 다른 키가 쓰는지 확인 뒤 |
| `BEF3AN-b23-c113df.glb` | BEF3ANHLE | **지우지 마세요** (BEF3ANBLE·ANPLE·ANSLE가 씀) |
| `BEF3AN-O-b24-f144bd.glb` | BEF3ANHLOE | 지워도 됨 |
| `BEI3QE-QM-b25-5d7e14.glb` | BEI3QEBLOE·QMBLOE | 지워도 됨 |
| `BEI3HR-batch08-7a2c05.glb` | BEI3HRBLE | 지워도 됨 |
| `BEI3HS-batch08-703eb6.glb` | BEI3HSBLE | 지워도 됨 |
| `BEI3AMBLO-b20-9fb68f.glb` | BEI3AMBLOE | 지워도 됨 |
| `BEI3ASML-O-b22-039a3c.glb` | BEI3ASMLOE | 지워도 됨 |
| `BEF3ASML-O-b24-67edf4.glb` | BEF3ASMLOE | 지워도 됨 |
| `BEF3A-team-r1-5f524b.glb` | BEF3ASMLE·BEF3AMB4E | 두 SKU를 **모두** 바꾼 뒤에만 |
| `BEI3A-framed-b19-5720fd.glb` | BEI3AMB4E | **지우지 마세요** (BEI3ASB4E가 씀) |

"지워도 됨"은 jiye 브랜치 `789b91e`·`e0b686b` 의 `index.json` 기준입니다. 그 뒤에 키가 늘었으면 다시 확인해 주세요.

## 5. 좌표·배치 (모든 모델 공통)

- 단위 m, Y가 위, 조작부가 +Z, 배율 1. **단위 변환이나 축 회전을 더 하지 마세요.**
- 원점은 조리대와 닿는 면(유리 아랫면)의 가운데입니다. 조리대 위에 원점을 두면 됩니다.
- 앱 배치 규칙 그대로: `rotation.y = -(yaw - 90°)`. BEI3AN-E와 같습니다.
- 바뀌는 색 부위는 유리(`CeramicGlass`) 하나입니다. 금속 프레임·인쇄·본체는 공통 재질입니다.

## 6. 설치 정보

- 각 web ZIP의 `metadata/installation/<SKU>.json` 에 외형·상판 타공·하부 공간·이격·통풍·전원 값이 있고, 수치마다 LG 공식 설명서 출처가 붙어 있습니다.
- 공식 자료에 없는 값은 `null` 과 이유로 남겼습니다. 추정값으로 채우지 마세요.
- 판정 결과는 최고가 '적합 후보'입니다. 앱에서 설치 승인이나 제작 치수로 보여 주지 마세요.

## 7. 검수 결과

| 항목 | 결과 |
|---|---|
| 치수 | 10개 모델 모두 LG 공식 규격 대비 최대 편차 0.05 mm |
| 설치 시험 | 모두 통과 |
| GLB 검사 | 모두 통과 (크기·축·원점·variant·텍스처 내장) |
| 외관 | 모두 90점 (공식 사진과 나란히 비교, `qa/appearance-score.json`, 비교 이미지 `qa/compare/`) |

## 8. 등록 뒤 확인 부탁드리는 것

- **웹 화면 확인을 하지 않았습니다.** BEI3AN-E만 웹에서 확인했고, 나머지 9개는 설치 방식·원점·축이 같아 GLB 검사로 대신했습니다. 등록 뒤 아래를 한 번 봐 주세요.
  1. 주방 수납장 위에 놓았을 때 크기와 방향(조작부가 앞)이 맞는지
  2. SKU를 바꾸면 유리 색이 바뀌는지
  3. 새로고침 뒤 SKU가 그대로인지
  4. 검은 유리·매트라인·금속 프레임이 웹 조명에서 너무 밝거나 어둡지 않은지
- 금속 프레임 폭·모서리, 매트라인 유리 모서리, 와이드존 표시 위치는 공식 사진에서 추정한 값입니다(설명서에 치수 없음).
- 외관 점수는 AI가 매긴 점수입니다. 사람이 한 번 더 봐 주세요.

## 9. 되돌리기

`index.json` 에서 바꾼 키의 `file` 을 위 4번 표의 기존 파일로 되돌리고, 새로 넣은 GLB를 지우면 됩니다.
BEF3ANHLOE·BEI3HRBLE·BEI3HSBLE·BEI3AMBLOE·BEI3ASMLOE·BEF3ASMLOE 는 기존 항목에 `variant` 가 없었으므로 되돌릴 때 `variant` 도 빼 주세요.
