# LG 정수기 SLIM-WD522 — 웹개발자 적용 안내 (v01)

이 묶음은 **개발 환경 검수용 전달본**입니다. 운영(housetwin 배포)·index.json 에는 반영하지 않았습니다.

| 항목 | 값 |
|---|---|
| 대상 SKU | WD522MH.AKOR (1개) |
| GLB | `web/SLIM-WD522-desk.glb` (텍스처 내장, 카메라·조명 없음, meshopt 압축 안 함) |
| 공통 형상 | SKU 1개(WD522MH). L자 몸체(머리가 아래 몸체보다 91 mm 앞으로), 검은 유리 조작판·흰 띠, 출수판·노즐, 물받이, 발 4개, 옆 통풍구·앞면 세로 골은 데칼 |
| 묶은 근거 | 슬림맞춤 132×363×451 (LIGHTON-CH 와 폭·높이 같지만 모양이 달라 새로 측정). 같은 모양 색상 카드 WD522MC·WD522MN 은 이번 대상 밖 |
| 브라우저 검수 | GLB 검사로 대신함(통과) — 같은 설치 방식의 브라우저 로더 검사는 DESK-168 에서 통과, 편집기 배치는 미실시 (`qa/web-check.json`) |

## 1. 복사할 파일
1. `web/SLIM-WD522-desk.glb` → `apps/web/models/products/`
2. `apps/web/models/products/index.json` 의 `models` 에 아래 항목을 **더하거나 바꿉니다**. 파일 전체를 바꾸지 마세요. 키 = 카탈로그 sku.

```json
"WD522MH": {"file": "SLIM-WD522-desk.glb", "variant": "WD522MH.AKOR", "layout": "handoff", "bbox_mm": {"w": 132, "h": 363, "d": 451}}
```

- 이 그룹 SKU 는 index.json 에 기존 항목이 없습니다(새 키). 카탈로그(`data/catalog/products.json`)에는 같은 sku 가 있습니다.

## 2. 좌표·단위
- GLB: m, Y 위, 정면 +Z, 배율 1. **단위 변환이나 축 회전을 더 하지 마세요.**
- 원점 = bbox 바닥 가운데(발 밑면 y=0, x 가운데, 깊이 451 의 가운데 z=0). 몸체 뒷면 z = -225.5, 아래 몸체 앞면 z = +134.5, 조작판 앞면 z = +225.5 mm.
- 사양표 깊이 451 = 머리 포함 전체(m11 옆 사진 비례 451.5 로 확인). 갤러리 m02 '359mm' 는 아래 몸체 깊이입니다.
- 상하 무빙 출수구는 기본(올린) 위치 하나만 만들었습니다(내린 모습은 m03·m08).
- 물받이는 머리 아래(z 134.5~214)에 있어 bbox 를 늘리지 않습니다.

## 3. 색 연결
- `KHR_materials_variants` 이름 = 전체 SKU. 순서는 `metadata/family.json` 의 outputs[].variants.
- SKU 하나라 variant 하나(WD522MH.AKOR, 재질 바뀜 없음). 재질: wp_body_white, wp_panel_black(검은 유리), wp_chrome(출수판), wp_nozzle, wp_tray, wp_feet, 데칼 wp_print_panel·strip_icon·ribs·vents·tray_hole
- 재질 이름은 앱 `surface.js` 가 덮어쓰는 패턴(`glass`, `finish`, `__case_finish`, `__door_finish`, `__trim_finish`, `__panel_`)과 겹치지 않습니다.

## 4. 설치 규칙 연결
- `metadata/installation/<SKU>.json`: 사양표 치수·무게, LG 공식 정수기 설치가이드 숫자. 데스크형: 제품 위 150 mm, 벽면 측 10 mm, 옆면 측 100 mm (미확보 시 설치 불가). 받침면 깊이는 아래 몸체 360 기준(m02 359). 무게 9.6 kg
- 공식 자료에 없는 값은 `value: null` + `reason`. 추정값으로 채우지 마세요.
- 판정 참고 구현: `integration/install_check.py` (`evaluate(rules, site)`). 결과는 **'적합 후보'가 최고**입니다. 시험 결과는 `qa/installation-tests.json`.

## 5. 결정할 것
- 옆면 간격 100 mm 해석(한쪽/합) — DESK-168 과 같은 결정.
- 물받이(떼는 부품)를 GLB 에 넣었습니다. 빼고 싶으면 `Tray`·`TrayHole` 노드를 숨기면 됩니다.

## 6. 테스트 방법
1. 주방 카운터 위에 WD522MH 를 놓고 크기 0.132×0.363×0.451 m, 발 4개만 카운터에 닿는지, 조작판이 방 쪽(+Z)인지 봅니다.
2. 검은 조작판 글자(정수 250 mL)가 보이는지, 웹 조명에서 유리판이 너무 밝지 않은지 봅니다.
3. 데스크형 로더 브라우저 검사는 DESK-168 에서 통과, 이 그룹은 GLB 검사로 대신(`qa/web-check.json`).

## 7. 되돌리기
- index.json(·companions.json)에 더한 키를 지우고 GLB 파일을 지우면 끝입니다. 바꾼 키는 위 1번의 기존 파일 이름으로 되돌립니다.

## 8. 확인하지 못한 것
- 앱 편집기 배치·새로고침 유지.
- 출수구 내린 위치, LED 조명 켜진 모습(만들지 않음).
- 검은 유리판의 웹 조명 반사(Blender 흰 스튜디오에서는 진회색).

