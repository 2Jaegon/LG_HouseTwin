# LG 공기청정기 WALLFIT-S — 웹개발자 적용 안내 (v01)

이 묶음은 **개발 환경 검수용 전달본**입니다. 운영(housetwin 배포)·index.json 에는 반영하지 않았습니다.

| 항목 | 값 |
|---|---|
| 대상 SKU | AS186LSAA.AKOR, AS185LGAA.AKOR (2개) |
| GLB | `web/WALLFIT-S-perf-stand.glb`, `web/WALLFIT-S-slat-stand.glb` (텍스처 내장, 카메라·조명 없음, meshopt 압축 안 함) |
| 공통 형상 | 평면 트랙 모양(양끝 반원) 얇은 판형 몸체: 위 띠(LG 로고·상태표시부) + 앞 커버(앞면과 양끝을 감쌈) + 민무늬 뒤 몸체, 윗면 배출구(검은 그릴 + 닫힌 풍향 조절기), 은색 둥근 관 하단 스탠드 2개(뒤집은 U). 두 GLB 는 형상이 같고 앞 커버 무늬만 다름(AS186LSAA 네모 타공, AS185LGAA 세로 슬랫) |
| 묶은 근거 | 사양표 두 SKU 모두 560 x 540 x 180 mm(10.1 / 10.5 kg). 갤러리 정면 사진에서 앞 커버 무늬가 달라 GLB 2개 |
| 브라우저 검수 | 통과(로더 검사, 스탠드형 첫 그룹) — 편집기 배치는 미실시 (`qa/web-check.json`) |

## 1. 복사할 파일
1. `web/WALLFIT-S-perf-stand.glb`, `web/WALLFIT-S-slat-stand.glb` → `apps/web/models/products/`
2. `apps/web/models/products/index.json` 의 `models` 에 아래 항목을 **더하거나 바꿉니다**. 파일 전체를 바꾸지 마세요. 키 = 카탈로그 sku.

```json
"AS186LSAA": {"file": "WALLFIT-S-perf-stand.glb", "variant": "AS186LSAA.AKOR", "layout": "handoff", "bbox_mm": {"w": 560.0, "h": 624.0, "d": 180.0}},
"AS185LGAA": {"file": "WALLFIT-S-slat-stand.glb", "variant": "AS185LGAA.AKOR", "layout": "handoff", "bbox_mm": {"w": 560.0, "h": 624.0, "d": 180.0}}
```

- `AS186LSAA`: 지금 `WallFit-LS-b32-bdeb23.glb` (bbox 560x624x180 mm) → 이 묶음 파일로 **바꿉니다**. 기존 파일을 다른 키가 쓰지 않습니다.
- `AS185LGAA`: 지금 `WallFit-LG-b32-9cc0a1.glb` (bbox 560x624x180 mm) → 이 묶음 파일로 **바꿉니다**. 기존 파일을 다른 키가 쓰지 않습니다.

## 2. 좌표·단위
- GLB: m, Y 위, 정면 +Z, 배율 1. **단위 변환이나 축 회전을 더 하지 마세요.**
- 원점 = bbox 바닥 가운데 = 두 다리 바닥 사이 가운데(y=0).
- GLB 는 하단 스탠드를 끼운 설치 모습입니다(설명서 p8 '반드시 조립'). 몸체 밑면 y = 84 mm, 윗면 y = 624 mm.
- 사양표 높이 540 은 몸체만입니다. 84 는 갤러리 치수 그림의 스탠드 높이입니다.
- 윗면 풍향 조절기는 닫힌 모습(정면 사진과 같음)입니다. 열면 띠 위로 약 30 mm 올라옵니다(사선 사진).

## 3. 색 연결
- `KHR_materials_variants` 이름 = 전체 SKU. 순서는 `metadata/family.json` 의 outputs[].variants.
- variant 재질 `<SKU>.AKOR__body`(띠·뒤 몸체), `__cover`(앞 커버 무늬 텍스처), `__vane`(풍향 조절기), `__grille`(윗면 그릴). 공통: ap_leg(은색 다리)
- 재질 이름은 앱 `surface.js` 가 덮어쓰는 패턴(`glass`, `finish`, `__case_finish`, `__door_finish`, `__trim_finish`, `__panel_`)과 겹치지 않습니다.

## 4. 설치 규칙 연결
- `metadata/installation/<SKU>.json`: 사양표 치수·무게, 각 SKU 사용설명서(OWM) '설치 장소 정하기'·'제품 규격' 숫자. 스탠드형: 바닥 직접(단단하고 수평, 턱 없는 곳 — 아니면 부적합), 좌우 1 m 이상(설명서 p18, 미만이면 '확인 필요'), 벽에서 0.1 m 는 성능 시험 조건(참고값). 놓을 자리 560 × 180, 위 공간 624
- 공식 자료에 없는 값은 `value: null` + `reason`. 추정값으로 채우지 마세요.
- 판정 참고 구현: `integration/install_check.py` (`evaluate(rules, site)`). 결과는 **'적합 후보'가 최고**입니다. 시험 결과는 `qa/installation-tests.json`.

## 5. 결정할 것
- 기존 키 AS186LSAA(WallFit-LS-b32-bdeb23.glb)·AS185LGAA(WallFit-LG-b32-9cc0a1.glb) 를 이 GLB 2개로 바꿉니다. 크기 560 × 624 × 180 은 기존과 같습니다.
- 좌우 1 m 간격을 배치 경고로 쓸지(설명서 문구는 성능 권장), 벽 0.1 m 는 참고값으로만 둘지.
- 벽걸이형 옵션 SKU(AS186LSAAW·AS185LGAAW)는 이번 범위 밖입니다(다리 없는 540 높이, 벽 거치 치수 필요).

## 6. 테스트 방법
1. 샘플 집 바닥에 AS186LSAA·AS185LGAA 를 놓고 크기 0.560×0.624×0.180 m, 다리 4 끝만 바닥에 닿는지, LG 로고·상태표시부가 방 쪽(+Z)인지 봅니다.
2. 뒷면(-Z)을 벽에 붙이고 좌우 1 m 안쪽에 가구를 두어 경고(확인 필요)가 나오는지 봅니다(앱이 규칙을 쓰는 경우).

## 7. 되돌리기
- index.json(·companions.json)에 더한 키를 지우고 GLB 파일을 지우면 끝입니다. 바꾼 키는 위 1번의 기존 파일 이름으로 되돌립니다.

## 8. 확인하지 못한 것
- 앱 편집기 배치·새로고침 유지 (편집기 배치는 추가 설치가 필요해 하지 않음)
- 웹 조명에서의 베이지 밝기 (Blender 렌더로만 비교)
- 풍향 조절기 열린 모습, 뒷면 손잡이 홈·벽걸이 결합부 커버·전원선 수납함(평면으로 단순화)

