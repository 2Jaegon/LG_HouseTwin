# LG 공기청정기 3D 모델 v01 — 전달 안내

HouseTwin 웹에 넣을 LG 공기청정기 **20개 SKU(형상 그룹 13개, GLB 14개)** 의 3D 모델 묶음입니다.
**개발 환경 검수용 전달본**이며, 운영 배포와 `index.json` 에는 반영하지 않았습니다.

## 1. 압축 안 구성

형상 그룹 하나에 ZIP 두 개가 있습니다(모두 26개).

| 파일 | 받는 사람 | 내용 |
|---|---|---|
| `HouseTwin-LG-AirPurifier-<그룹>-web-v01.zip` | 웹개발자 (**필수**) | GLB, SKU별 색·설치 정보 JSON, index 항목 제안(`integration/housetwin-index-entry.json`), 적용 안내(`integration/WEB-DEVELOPER-KO.md`), 검수 결과(`qa/`) |
| `HouseTwin-LG-AirPurifier-<그룹>-source-v01.zip` | 모델 수정할 사람 (선택) | Fusion 원본(F3D·STEP), Blender 원본(BLEND), 텍스처, 다시 만드는 스크립트 |

그룹별 자세한 적용 방법은 각 web ZIP 안 `integration/WEB-DEVELOPER-KO.md` 에 있습니다. 이 문서는 전체 요약입니다.

## 2. 그룹·GLB·SKU

| 그룹 | 설치 | GLB 파일 | 크기 w×h×d (mm) | SKU |
|---|---|---|---|---|
| PLUS-2T (360˚ 플러스 2단) | 바닥 | `PLUS-2T-floor.glb` | 376×1073×376 | AS305DWWL · AS305DWWA · AS235DWSA |
| PLUS-1T (360˚ 플러스 1단) | 바닥 | `PLUS-1T-floor.glb` | 343×587×343 | AS195DWWA |
| OBJET-M-2T (오브제 M7·M5 2단) | 바닥 | `OBJET-M-2T-floor.glb` | 377×1100×377 | AS356NSMA · AS356NSLL |
| OBJET-M5-1T (오브제 M5 1단) | 바닥 | `OBJET-M5-1T-floor.glb` | 347×612×347 | AS206NSHA |
| HIT-360 | 바닥 | `HIT-360-floor.glb` | 315×511×315 | AS156HWWC · AS186HWWL · AS186HWWA · AS156HWWL |
| AERO-HIT (에어로 히트) | 바닥 | `AERO-HIT-floor.glb` | 240×500×240 | AS105GWJC |
| AERO-BOOSTER (에어로 부스터) | 바닥 | `AERO-BOOSTER-floor.glb` | 266×997×266 | AS155GWDL |
| AERO-MINI (에어로 미니) | 바닥 | `AERO-MINI-floor.glb` | 250×360×250 | AS076MWHC |
| AERO-TOWER (에어로타워) | 바닥 | `AERO-TOWER-floor.glb` | 354×1140×354 | FS065PSKA |
| WALLFIT-S (월핏 소형) | 스탠드 | `WALLFIT-S-perf-stand.glb` (네모 타공 커버) | 560×624×180 | AS186LSAA |
| | | `WALLFIT-S-slat-stand.glb` (세로 슬랫 커버) | 560×624×180 | AS185LGAA |
| WALLFIT-L (월핏 대형) | 스탠드 | `WALLFIT-L-stand.glb` | 1011×624×180 | AS356LSAA |
| AERO-FURNITURE (에어로퍼니처) | 바닥 | `AERO-FURNITURE-floor.glb` | 410×561×410 | AS065PWHA |
| AERO-CATTOWER (에어로캣타워) | 바닥 | `AERO-CATTOWER-floor.glb` | 422×800×710 | AS065CWHA |

- 한 GLB를 같은 모양의 여러 SKU가 같이 씁니다. SKU마다 바뀌는 색·인쇄는 GLB 안 `KHR_materials_variants` 로 바뀌며, variant 이름은 전체 SKU 코드(예: `AS305DWWL.AKOR`)입니다.
- WALLFIT-S 는 사양표 크기가 같지만 정면 사진에서 앞 커버 무늬가 달라 GLB를 둘로 나눴습니다.

### GLB 크기가 사양표와 다른 그룹

배치 상자(`bbox_mm`)는 아래 3번 표의 GLB 값을 써 주세요. 사양표 값으로 그리면 부속이 상자 밖으로 나옵니다.

| 그룹 | 사양표 | GLB | 이유 |
|---|---|---|---|
| AERO-BOOSTER | 240×997×240 | 266×997×266 | 폭·깊이 266 은 흰 받침판(사진 추정). 몸체 지름은 240 그대로 |
| AERO-TOWER | 265×1120×265 | 354×1140×354 | 반드시 끼우는 세이프 플레이트 포함. 플레이트 지름 354·두께 20 은 사진 추정 |
| WALLFIT-S · WALLFIT-L | 높이 540 | 높이 624 | 반드시 조립하는 하단 스탠드 84 mm 포함(설명서 p8). 몸체 밑면 y = 84 |
| AERO-CATTOWER | W 710 × D 422 | w 422 × d 710 | 앞(+Z)이 LG 로고·스툴 쪽이라(설명서 p18) 사양표 W 가 GLB 깊이가 됨. 90° 돌리면 사양표 방향 |

- WALLFIT-L 폭은 사양표·갤러리 1,011 mm 로 만들었습니다(설명서 규격 표는 1,010 mm).
- AERO-FURNITURE 410 은 상판 지름이고, 바닥에 닿는 받침은 지름 265 입니다.

## 3. 웹에 적용하는 법

1. 각 web ZIP의 `web/*.glb` 를 `apps/web/models/products/` 에 복사합니다.
2. `apps/web/models/products/index.json` 의 `models` 에 아래 키를 더하거나 바꿉니다. 파일 전체를 바꾸지 마세요.

- 키는 SKU 코드(전체 코드에서 `.AKOR` 를 뺀 것)이고, `data/catalog/products.json` 의 `sku` 와 같습니다. 공기청정기는 TV처럼 이름이 겹치는 문제가 없습니다.

```json
"AS305DWWL": {"file": "PLUS-2T-floor.glb", "variant": "AS305DWWL.AKOR", "layout": "handoff", "bbox_mm": {"w": 376, "h": 1073, "d": 376}},
"AS305DWWA": {"file": "PLUS-2T-floor.glb", "variant": "AS305DWWA.AKOR", "layout": "handoff", "bbox_mm": {"w": 376, "h": 1073, "d": 376}},
"AS235DWSA": {"file": "PLUS-2T-floor.glb", "variant": "AS235DWSA.AKOR", "layout": "handoff", "bbox_mm": {"w": 376, "h": 1073, "d": 376}},
"AS195DWWA": {"file": "PLUS-1T-floor.glb", "variant": "AS195DWWA.AKOR", "layout": "handoff", "bbox_mm": {"w": 343, "h": 587, "d": 343}},
"AS356NSMA": {"file": "OBJET-M-2T-floor.glb", "variant": "AS356NSMA.AKOR", "layout": "handoff", "bbox_mm": {"w": 377, "h": 1100, "d": 377}},
"AS356NSLL": {"file": "OBJET-M-2T-floor.glb", "variant": "AS356NSLL.AKOR", "layout": "handoff", "bbox_mm": {"w": 377, "h": 1100, "d": 377}},
"AS206NSHA": {"file": "OBJET-M5-1T-floor.glb", "variant": "AS206NSHA.AKOR", "layout": "handoff", "bbox_mm": {"w": 347, "h": 612, "d": 347}},
"AS156HWWC": {"file": "HIT-360-floor.glb", "variant": "AS156HWWC.AKOR", "layout": "handoff", "bbox_mm": {"w": 315, "h": 511, "d": 315}},
"AS186HWWL": {"file": "HIT-360-floor.glb", "variant": "AS186HWWL.AKOR", "layout": "handoff", "bbox_mm": {"w": 315, "h": 511, "d": 315}},
"AS186HWWA": {"file": "HIT-360-floor.glb", "variant": "AS186HWWA.AKOR", "layout": "handoff", "bbox_mm": {"w": 315, "h": 511, "d": 315}},
"AS156HWWL": {"file": "HIT-360-floor.glb", "variant": "AS156HWWL.AKOR", "layout": "handoff", "bbox_mm": {"w": 315, "h": 511, "d": 315}},
"AS105GWJC": {"file": "AERO-HIT-floor.glb", "variant": "AS105GWJC.AKOR", "layout": "handoff", "bbox_mm": {"w": 240, "h": 500, "d": 240}},
"AS155GWDL": {"file": "AERO-BOOSTER-floor.glb", "variant": "AS155GWDL.AKOR", "layout": "handoff", "bbox_mm": {"w": 266, "h": 997, "d": 266}},
"AS076MWHC": {"file": "AERO-MINI-floor.glb", "variant": "AS076MWHC.AKOR", "layout": "handoff", "bbox_mm": {"w": 250, "h": 360, "d": 250}},
"FS065PSKA": {"file": "AERO-TOWER-floor.glb", "variant": "FS065PSKA.AKOR", "layout": "handoff", "bbox_mm": {"w": 354, "h": 1140, "d": 354}},
"AS186LSAA": {"file": "WALLFIT-S-perf-stand.glb", "variant": "AS186LSAA.AKOR", "layout": "handoff", "bbox_mm": {"w": 560, "h": 624, "d": 180}},
"AS185LGAA": {"file": "WALLFIT-S-slat-stand.glb", "variant": "AS185LGAA.AKOR", "layout": "handoff", "bbox_mm": {"w": 560, "h": 624, "d": 180}},
"AS356LSAA": {"file": "WALLFIT-L-stand.glb", "variant": "AS356LSAA.AKOR", "layout": "handoff", "bbox_mm": {"w": 1011, "h": 624, "d": 180}},
"AS065PWHA": {"file": "AERO-FURNITURE-floor.glb", "variant": "AS065PWHA.AKOR", "layout": "handoff", "bbox_mm": {"w": 410, "h": 561, "d": 410}},
"AS065CWHA": {"file": "AERO-CATTOWER-floor.glb", "variant": "AS065CWHA.AKOR", "layout": "handoff", "bbox_mm": {"w": 422, "h": 800, "d": 710}}
```

- 16개 SKU는 웹에 기존 키가 있어 `file` 을 바꿉니다(아래 표).
- 4개 SKU(FS065PSKA · AS356LSAA · AS065PWHA · AS065CWHA)는 기존 키가 없어 새로 더합니다.
- AS155GWDL 만 기존 bbox(240×997×240)와 크기가 다릅니다. 나머지 15개 기존 키는 bbox가 기존과 같습니다.

### 바뀌는 기존 항목

| SKU | 기존 GLB | 기존 파일 지워도 되나 |
|---|---|---|
| AS305DWWL | `AS305DWWL-reuse-r1-314f02.glb` | 다른 키가 안 씀 |
| AS305DWWA | `AS305-A-b24-125b34.glb` | 다른 키가 안 씀 |
| AS235DWSA | `AS235-285-b31-399545.glb` | **지우지 마세요** — 이번 대상이 아닌 `AS285DWWA` · `AS285DWWC` · `AS285DWWD` 가 계속 씁니다 |
| AS195DWWA | `AS185-195-b30-3c55af.glb` | **지우지 마세요** — 이번 대상이 아닌 `AS185DWWD` 가 계속 씁니다 |
| AS356NSMA | `AS356NSMA-reuse-r1-ef1795.glb` | **지우지 마세요** — 이번 대상이 아닌 `AS356NGMA` 가 계속 씁니다 |
| AS356NSLL | `AS356-LL-b32-575ef6.glb` | 다른 키가 안 씀 |
| AS206NSHA | `AS206-b32-eec922.glb` | 다른 키가 안 씀 |
| AS156HWWC · AS156HWWL | `AS156-b25-50102c.glb` | 두 키 모두 바뀌면 다른 키가 안 씀 |
| AS186HWWL | `AS186HWWL-reuse-r1-94408d.glb` | 다른 키가 안 씀 |
| AS186HWWA | `AS186-A-b24-c2ac48.glb` | 다른 키가 안 씀 |
| AS105GWJC | `AS105-b54-818b4a.glb` | 다른 키가 안 씀 |
| AS155GWDL | `AS155-b54-c494a2.glb` | 다른 키가 안 씀 |
| AS076MWHC | `AS076-b55-9b9f9d.glb` | 다른 키가 안 씀 |
| AS186LSAA | `WallFit-LS-b32-bdeb23.glb` | 다른 키가 안 씀 |
| AS185LGAA | `WallFit-LG-b32-9cc0a1.glb` | 다른 키가 안 씀 |

- '다른 키가 안 씀'은 전달 시점 웹 `index.json` 기준입니다. 지우기 전에 한 번 더 확인해 주세요.

## 4. 좌표·배치 (모든 GLB 공통)
- 단위 m, Y가 위, 정면(LG 로고·상태표시부)이 +Z, 배율 1. **단위 변환이나 축 회전을 더 하지 마세요.**
- 원점은 각 GLB bbox 바닥 가운데입니다.
  - 원통형: 원통 축 바닥(받침 밑면 y=0). AERO-TOWER 는 세이프 플레이트 밑면이 y=0입니다.
  - 월핏: 두 다리 바닥 사이 가운데(y=0).
  - AERO-CATTOWER: 캣 돔 뒤 끝 ~ 스툴 앞 끝의 가운데. 몸체 축은 z −152 mm, 스툴 축은 z +217 mm 에 있습니다.
- 클린부스터가 있는 PLUS·OBJET 4개 그룹은 **부스터가 닫힌(정지) 자세**입니다. 작동 시 높이는 설치 정보 `clearances.top_operating` 에 넣었습니다.

| 그룹 | GLB 높이 (정지) | 작동 높이 (설명서) |
|---|---|---|
| PLUS-2T | 1,073 | 1,310 |
| PLUS-1T | 587 | 824 |
| OBJET-M-2T | 1,100 | 1,391 |
| OBJET-M5-1T | 612 | 803 |

- AERO-BOOSTER 머리는 좌우로만 돌고 높이는 997 그대로입니다. GLB는 정면을 본 자세입니다.
- 월핏 윗면 풍향 조절기는 닫힌 모습입니다(열면 약 30 mm 올라옴).
- 조립 액세서리는 넣지 않았습니다: AERO-MINI 테이블·스트랩·멀티 홀더(공식 치수 없음), 월핏 벽걸이형 옵션 SKU(AS186LSAAW 등, 범위 밖).

## 5. 설치 정보
- 각 web ZIP의 `metadata/installation/<SKU>.json` 에 사양표 치수·무게와 각 SKU 사용설명서의 '설치 장소 정하기' 값이 출처와 함께 들어 있습니다.
  - 바닥형: 벽에서 1 m 이상(설명서 문구는 성능 권장, 미만이면 '확인 필요').
  - 월핏(스탠드형): 단단하고 수평인 바닥, 좌우 1 m 이상. 벽 0.1 m 는 성능 시험 조건이라 참고값으로만 넣었습니다.
- 공식 자료에 없는 값은 `null` 과 이유로 남겼습니다. 추정값으로 채우지 마세요.
- 판정 참고 구현: `integration/install_check.py`. 결과는 '적합 후보'가 최고입니다. 앱에서 설치 승인처럼 보여 주지 마세요.

## 6. 검수 결과

| 그룹 | 치수 편차 (GLB) | 설치 시험 | 외관 점수 | 브라우저 검수 |
|---|---|---|---|---|
| PLUS-2T | 0 mm | 통과 | 90 · 90 · 90 | 로더 검사 통과 (바닥형 첫 그룹) |
| PLUS-1T | 0.04 mm | 통과 | 90 | GLB 검사로 대신 |
| OBJET-M-2T | 0 mm | 통과 | 91 · 91 | GLB 검사로 대신 |
| OBJET-M5-1T | 0.02 mm | 통과 | 91 | GLB 검사로 대신 |
| HIT-360 | 0.05 mm | 통과 | 90 × 4 | GLB 검사로 대신 |
| AERO-HIT | 0.05 mm | 통과 | 91 | GLB 검사로 대신 |
| AERO-BOOSTER | 0.02 mm (몸체) | 통과 | 90 | GLB 검사로 대신 |
| AERO-MINI | 0 mm | 통과 | 90 | GLB 검사로 대신 |
| AERO-TOWER | 0.02 mm (본체) | 통과 | 90 | GLB 검사로 대신 |
| WALLFIT-S | 0 mm | 통과 | 90 · 90 | 로더 검사 통과 (스탠드형 첫 그룹, GLB 2개) |
| WALLFIT-L | 0 mm | 통과 | 90 | GLB 검사로 대신 |
| AERO-FURNITURE | 0.02 mm | 통과 | 90 | GLB 검사로 대신 |
| AERO-CATTOWER | 0.01 mm | 통과 | 90 | GLB 검사로 대신 |

- 치수 편차는 공식 치수와 GLB 실측의 가장 큰 차이입니다. HIT-360 · AERO-HIT 는 Fusion 원본 기준으로는 0.1 mm 입니다(Fusion 원본에는 0.05 mm 두께의 인쇄 데칼 판이 없음).
- 외관 점수는 AI가 공식 사진과 같은 구도로 놓고 매긴 점수입니다. 비교 이미지는 각 web ZIP `qa/compare/` 에 있습니다.
- 'GLB 검사로 대신'은 같은 설치 방식 첫 그룹에서 브라우저 로더 검사를 통과했기 때문에, 이후 그룹은 GLB 구조·variant 검사로 대신했다는 뜻입니다.

## 7. 등록 뒤 확인 부탁드리는 것
- **편집기 배치는 시험하지 못했습니다.** 바닥형·스탠드형 각 첫 그룹에서 웹 로더가 GLB를 정상으로 불러오는 것만 확인했습니다. 등록 뒤 아래를 봐 주세요.
  1. 바닥에 놓았을 때 크기와 방향(LG 로고·상태표시부가 방 쪽 +Z)이 맞는지. 특히 AERO-CATTOWER 는 폭 422·깊이 710 으로 놓입니다.
  2. 월핏은 다리 끝만 바닥에 닿고, 뒷면(−Z)을 벽에 붙일 수 있는지
  3. SKU를 바꾸면 색과 인쇄가 바뀌는지, 새로고침 뒤 유지되는지
- **정해 주셔야 할 것**
  - 클린부스터 작동 높이(4번 표)를 배치 높이로 쓸지, 정지 높이(GLB)만 쓸지
  - 놓을 자리를 받침·부속 포함 GLB 크기로 볼지, 본체·바닥 닿는 부분으로 볼지: AERO-BOOSTER(266 vs 240), AERO-TOWER(354 vs 265), AERO-FURNITURE(상판 410 vs 받침 265), AERO-CATTOWER(422×710 vs 바닥 베이스 326×659, 추정)
  - 벽 1 m · 좌우 1 m 간격을 배치 경고로 쓸지(설명서 문구는 성능 권장)
  - 기존 파일을 같이 쓰는 범위 밖 SKU(AS285DWWA · AS285DWWC · AS285DWWD · AS185DWWD · AS356NGMA)를 나중에 새 GLB로 옮길지 — 지금은 기존 파일을 그대로 씁니다
- **사진 추정값:** 설명서·사양표에 없는 세부 모양(받침판·세이프 플레이트 크기, 배출구·살 간격, 캣타워 베이스 등)은 공식 사진으로 정했습니다. 뒷면과 사진으로 안 보이는 곳은 단순화했습니다.

## 8. 되돌리기
- 새로 더한 4개 키는 지우고, 바꾼 16개 키는 `file` 을 3번 표의 기존 파일로(AS155GWDL 은 `bbox_mm` 도 240×997×240 으로) 되돌린 뒤 새 GLB를 지우면 됩니다.
