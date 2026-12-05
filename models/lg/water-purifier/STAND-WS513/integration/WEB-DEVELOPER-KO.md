# LG 정수기 STAND-WS513 — 웹개발자 적용 안내 (v01)

이 묶음은 **개발 환경 검수용 전달본**입니다. 운영(housetwin 배포)·index.json 에는 반영하지 않았습니다.

| 항목 | 값 |
|---|---|
| 대상 SKU | WS513SH.AKOR (1개) |
| GLB | `web/STAND-WS513-stand.glb` (텍스처 내장, 카메라·조명 없음, meshopt 압축 안 함) |
| 공통 형상 | SKU 1개(WS513SH). 바닥 스탠드: 탑 몸체, 머리(조작부), 옆이 열린 오목부(베이지 세로 골 뒤판, 은색 출수구 블록 2개, 출수구 2개), 물받이 선반, 위가 앞으로 나온 곡선 아래 앞판, 들어간 받침대 |
| 묶은 근거 | 중형 스탠드 360×1,257×462 (사양표·설치가이드 그림). STAND-SLIM-WS511 과 같은 계열·같은 부품 생성 방식, 크기·위치는 새로 측정 |
| 브라우저 검수 | GLB 검사로 대신함(통과) — 같은 설치 방식의 브라우저 로더 검사는 STAND-SLIM-WS511 에서 통과, 편집기 배치는 미실시 (`qa/web-check.json`) |

## 1. 복사할 파일
1. `web/STAND-WS513-stand.glb` → `apps/web/models/products/`
2. `apps/web/models/products/index.json` 의 `models` 에 아래 항목을 **더하거나 바꿉니다**. 파일 전체를 바꾸지 마세요. 키 = 카탈로그 sku.

```json
"WS513SH": {"file": "STAND-WS513-stand.glb", "variant": "WS513SH.AKOR", "layout": "handoff", "bbox_mm": {"w": 360, "h": 1257, "d": 462}}
```

- 이 그룹 SKU 는 index.json 에 기존 항목이 없습니다(새 키). 카탈로그(`data/catalog/products.json`)에는 같은 sku 가 있습니다.

## 2. 좌표·단위
- GLB: m, Y 위, 정면 +Z, 배율 1. **단위 변환이나 축 회전을 더 하지 마세요.**
- 원점 = bbox 바닥 가운데(받침대 밑면 y=0, x 가운데, 깊이 462 의 가운데 z=0). 뒷면 z = -231, 오목부 뒤판 z = +146.5, 머리 앞면 z = +211.5, 물받이 선반 앞 끝 z = +231 mm.
- 깊이 462 = 물받이 선반(아래 앞판 위 끝) 앞 ~ 뒷면. 머리 앞면은 19.5 mm 뒤(사선 사진 비례, 추정).
- 옆 사진이 없어 깊이 방향 위치는 사선 사진 m03·m04 로 맞췄습니다(estimated).

## 3. 색 연결
- `KHR_materials_variants` 이름 = 전체 SKU. 순서는 `metadata/family.json` 의 outputs[].variants.
- SKU 하나라 variant 하나(WS513SH.AKOR). 재질: wp_body_white, wp_back_beige, wp_faucet, wp_nozzle, wp_plinth, 데칼 wp_print_head·ribs·grille·faucet_win
- 재질 이름은 앱 `surface.js` 가 덮어쓰는 패턴(`glass`, `finish`, `__case_finish`, `__door_finish`, `__trim_finish`, `__panel_`)과 겹치지 않습니다.

## 4. 설치 규칙 연결
- `metadata/installation/<SKU>.json`: 사양표 치수·무게, LG 공식 정수기 설치가이드 숫자. 스탠드형(바닥): 벽과 100~150 mm, 가구장 안 설치 시 상부 350 mm 이상, 제품 하단이 바닥에 직접 닿아야 함(슬라이딩 선반 불가), 배수호스 길이 10 m·높이 3 m 이내. 무게 28.5 kg
- 공식 자료에 없는 값은 `value: null` + `reason`. 추정값으로 채우지 마세요.
- 판정 참고 구현: `integration/install_check.py` (`evaluate(rules, site)`). 결과는 **'적합 후보'가 최고**입니다. 시험 결과는 `qa/installation-tests.json`.

## 5. 결정할 것
- 옆 간격은 설치가이드에 스탠드형 값이 없어 규칙 파일에 null(이유 기록).
- 웹에 바닥 설치(스탠드) 배치 방식이 있는지 — 이 GLB 는 받침대 밑면 y=0.

## 6. 테스트 방법
1. 바닥에 WS513SH 를 놓고 크기 0.360×1.257×0.462 m, 받침대만 바닥에 닿는지, 출수구가 방 쪽(+Z)인지 봅니다.
2. 벽과 100~150 mm 띄우고, 상부장 아래라면 위 350 mm 가 남는지 봅니다.
3. 스탠드형 로더 브라우저 검사는 STAND-SLIM-WS511 에서 통과, 이 그룹은 GLB 검사로 대신(`qa/web-check.json`).

## 7. 되돌리기
- index.json(·companions.json)에 더한 키를 지우고 GLB 파일을 지우면 끝입니다. 바꾼 키는 위 1번의 기존 파일 이름으로 되돌립니다.

## 8. 확인하지 못한 것
- 앱 편집기 바닥 배치·새로고침 유지.
- 바퀴·뒤쪽 배관(만들지 않음).

