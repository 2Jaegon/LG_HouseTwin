# LG 정수기 WD525-MOVING — 웹개발자 적용 안내 (v01)

이 묶음은 **개발 환경 검수용 전달본**입니다. 운영(housetwin 배포)·index.json 에는 반영하지 않았습니다.

| 항목 | 값 |
|---|---|
| 대상 SKU | WD525ACB.AKOR (1개) |
| GLB | `web/WD525-MOVING-desk.glb` (텍스처 내장, 카메라·조명 없음, meshopt 압축 안 함) |
| 공통 형상 | SKU 1개(WD525ACB 카밍 베이지). 양끝 반원 트랙 모양 몸체, 검은 광택 윗판·크롬 띠, 앞으로 나온 무빙 출수탭(베이지 기둥 + 검은 기울어진 조작부 + 노즐), 무빙 띠, 앞으로 길게 나온 받침(로테이션 트레이)·몸체 밑판, 발 4개. 조작부 인쇄·윗판 LG·받침 홈은 데칼 |
| 묶은 근거 | 상하좌우 170×419×550 (targets 의 같은 모양 SKU WD325AHB·WD325AS·WD525AGB·WD525AHB·WD525AS 는 이번 대상 밖). 사용 설명서 제품 규격이 WD525A**·WD325A** 를 같은 크기 170×550×419 로 적음 |
| 브라우저 검수 | GLB 검사로 대신함(통과) — 같은 설치 방식의 브라우저 로더 검사는 DESK-168 에서 통과, 편집기 배치는 미실시 (`qa/web-check.json`) |

## 1. 복사할 파일
1. `web/WD525-MOVING-desk.glb` → `apps/web/models/products/`
2. `apps/web/models/products/index.json` 의 `models` 에 아래 항목을 **더하거나 바꿉니다**. 파일 전체를 바꾸지 마세요. 키 = 카탈로그 sku.

```json
"WD525ACB": {"file": "WD525-MOVING-desk.glb", "variant": "WD525ACB.AKOR", "layout": "handoff", "bbox_mm": {"w": 170, "h": 460, "d": 550}}
```

- 이 그룹 SKU 는 index.json 에 기존 항목이 없습니다(새 키). 카탈로그(`data/catalog/products.json`)에는 같은 sku 가 있습니다.

## 2. 좌표·단위
- GLB: m, Y 위, 정면 +Z, 배율 1. **단위 변환이나 축 회전을 더 하지 마세요.**
- 원점 = bbox 바닥 가운데(발 밑면 y=0, x 가운데, 깊이 550 의 가운데 z=0). 뒷면(검은 윗판) z = -275, 몸체 앞면 z = +135, 출수탭 앞면 z = +212, 받침 앞 끝 z = +275 mm.
- 전체 높이 460 은 설치가이드 사이즈 그림(기준 모델 WD505ACB, 같은 외형)의 '높이 460 mm' = 조작부 꼭대기. 사양표 높이 419 는 몸체(검은 윗판 윗면) 높이입니다.
- 깊이 550 = 받침 앞 끝 ~ 뒷면, 몸체 두께 410 (그림 '두께 410 mm').
- 무빙 출수탭은 공식 사진 기본 위치 하나로 고정(설치가이드: 이동 범위 최대 100 mm). 로테이션 트레이도 앞으로 편 기본 위치.

## 3. 색 연결
- `KHR_materials_variants` 이름 = 전체 SKU. 순서는 `metadata/family.json` 의 outputs[].variants.
- SKU 하나라 variant 하나(WD525ACB.AKOR, 재질 바뀜 없음). 재질: wp_body_beige, wp_tray_beige, wp_cap_black(검은 광택 윗판·조작부), wp_chrome(띠), wp_nozzle, wp_feet, 데칼 wp_print_display·captop·tray
- 재질 이름은 앱 `surface.js` 가 덮어쓰는 패턴(`glass`, `finish`, `__case_finish`, `__door_finish`, `__trim_finish`, `__panel_`)과 겹치지 않습니다.

## 4. 설치 규칙 연결
- `metadata/installation/<SKU>.json`: 사양표 치수·무게, LG 공식 정수기 설치가이드 숫자. 데스크형: 제품 위 150 mm, 벽면 측 10 mm, 옆면 측 100 mm (미확보 시 설치 불가). 받침면 깊이 550(받침 포함), 몸체 두께 410. 무게 11.6 kg
- 공식 자료에 없는 값은 `value: null` + `reason`. 추정값으로 채우지 마세요.
- 판정 참고 구현: `integration/install_check.py` (`evaluate(rules, site)`). 결과는 **'적합 후보'가 최고**입니다. 시험 결과는 `qa/installation-tests.json`.

## 5. 결정할 것
- 옆면 간격 100 mm 해석(한쪽/합) — DESK-168 과 같은 결정.
- 위 공간 150 mm 를 몸체 윗면(419) 기준으로 볼지 조작부 꼭대기(460) 기준으로 볼지. 설치가이드 문구 '제품 상부 최소 15 cm(총 62 cm 높이)' 는 데스크형 공통이라 이 모델 기준이 적혀 있지 않습니다. 규칙 파일은 GLB 전체 높이 460 기준.
- 무빙 출수탭(상하좌우 최대 100 mm)은 웹에서 움직이지 않습니다. 움직이려면 `Column`·`HeadPanel`·`Nozzle`·`DisplayPrint` 노드를 함께 옮겨야 합니다.

## 6. 테스트 방법
1. 주방 카운터 위에 WD525ACB 를 놓고 크기 0.170×0.460×0.550 m, 발 4개만 카운터에 닿는지, 출수탭·받침이 방 쪽(+Z)인지 봅니다.
2. 기울어진 검은 조작부의 글자(온수·정수·냉수, 파란 출수 버튼)와 윗판 LG 가 보이는지 봅니다.
3. 데스크형 로더 브라우저 검사는 DESK-168 에서 통과, 이 그룹은 GLB 검사로 대신(`qa/web-check.json`).

## 7. 되돌리기
- index.json(·companions.json)에 더한 키를 지우고 GLB 파일을 지우면 끝입니다. 바꾼 키는 위 1번의 기존 파일 이름으로 되돌립니다.

## 8. 확인하지 못한 것
- 앱 편집기 배치·새로고침 유지.
- 출수탭을 옮긴 위치, 트레이를 돌린 위치(만들지 않음).
- 검은 광택 윗판의 웹 조명 반사(Blender 흰 스튜디오에서는 진회색).
- 뒤쪽 아래 통풍구(옆 사진 뒤 끝에 보임)는 곡면이라 만들지 않음.

