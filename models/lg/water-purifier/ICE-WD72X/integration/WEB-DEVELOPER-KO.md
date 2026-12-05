# LG 정수기 ICE-WD72X — 웹개발자 적용 안내 (v01)

이 묶음은 **개발 환경 검수용 전달본**입니다. 운영(housetwin 배포)·index.json 에는 반영하지 않았습니다.

| 항목 | 값 |
|---|---|
| 대상 SKU | WD723RH.AKOR, WD724RE.AKOR, WD721RE.AKOR (3개) |
| GLB | `web/ICE-WD72X-nocover.glb`, `web/ICE-WD72X-cover.glb` (텍스처 내장, 카메라·조명 없음, meshopt 압축 안 함) |
| 공통 형상 | SKU 3개, GLB 2개. 같은 L자 몸체(머리가 아래 몸체보다 93.5 mm 앞으로), 오목부 뒤판, 출수 링·출수구, 받침, 발 4개, 옆 통풍구(데칼). ICE-WD72X-cover 에만 얼음 출수 가이드 판 |
| 묶은 근거 | 세 SKU 사양표 크기 같음 240 x 465 x 497, 설치가이드 냉동얼음정수기 그림(WD721RH)과 같음. 정면 사진에서 WD723RH 만 출수 가이드 판이 없어 GLB 를 나눔. 화면 크기·뒤판 골·색은 variant(재질·데칼) |
| 브라우저 검수 | GLB 검사로 대신함(통과) — 같은 설치 방식의 브라우저 로더 검사는 DESK-168 에서 통과, 편집기 배치는 미실시 (`qa/web-check.json`) |

## 1. 복사할 파일
1. `web/ICE-WD72X-nocover.glb`, `web/ICE-WD72X-cover.glb` → `apps/web/models/products/`
2. `apps/web/models/products/index.json` 의 `models` 에 아래 항목을 **더하거나 바꿉니다**. 파일 전체를 바꾸지 마세요. 키 = 카탈로그 sku.

```json
"WD723RH": {"file": "ICE-WD72X-nocover.glb", "variant": "WD723RH.AKOR", "layout": "handoff", "bbox_mm": {"w": 240, "h": 465, "d": 497}},
"WD724RE": {"file": "ICE-WD72X-cover.glb", "variant": "WD724RE.AKOR", "layout": "handoff", "bbox_mm": {"w": 240, "h": 465, "d": 497}},
"WD721RE": {"file": "ICE-WD72X-cover.glb", "variant": "WD721RE.AKOR", "layout": "handoff", "bbox_mm": {"w": 240, "h": 465, "d": 497}}
```

- 이 그룹 SKU 는 index.json 에 기존 항목이 없습니다(새 키). 카탈로그(`data/catalog/products.json`)에는 같은 sku 가 있습니다.

## 2. 좌표·단위
- GLB: m, Y 위, 정면 +Z, 배율 1. **단위 변환이나 축 회전을 더 하지 마세요.**
- 원점 = bbox 바닥 가운데(발 밑면 y=0, x 가운데, 깊이 497 의 가운데 z=0). 뒷면 z = -248.5, 오목부 뒤판 z = +155, 머리 앞면·받침 앞 끝 z = +248.5 mm.
- 깊이 497 = 받침 앞 끝 ~ 뒷면(설치가이드 옆 그림에서 머리 앞면과 받침 앞 끝이 같은 선).
- 갤러리 m02 '234mm' 는 바닥~출수구 끝으로 읽었습니다(그림 비례로 위 몸체 아랫면은 252). 해석은 추정.

## 3. 색 연결
- `KHR_materials_variants` 이름 = 전체 SKU. 순서는 `metadata/family.json` 의 outputs[].variants.
- ICE-WD72X-nocover: variant WD723RH.AKOR. ICE-WD72X-cover: WD724RE.AKOR, WD721RE.AKOR (몸체·뒤판 재질 <SKU>__body·__recess, 정면 데칼 front_wide/front_small, 뒤판 데칼 ribs_grey/blank 가 바뀜). 공통 wp_ring·wp_nozzle·wp_cover·wp_feet
- 재질 이름은 앱 `surface.js` 가 덮어쓰는 패턴(`glass`, `finish`, `__case_finish`, `__door_finish`, `__trim_finish`, `__panel_`)과 겹치지 않습니다.

## 4. 설치 규칙 연결
- `metadata/installation/<SKU>.json`: 사양표 치수·무게, LG 공식 정수기 설치가이드 숫자. 데스크형: 제품 위 150 mm, 벽면 측 10 mm, 옆면 측 100 mm (미확보 시 설치 불가). 받침면 깊이 497(받침 포함). 무게 18.2~18.4 kg. 얼음·라이트온·음성인식 모델은 배수호스 타공 필수(설치가이드)
- 공식 자료에 없는 값은 `value: null` + `reason`. 추정값으로 채우지 마세요.
- 판정 참고 구현: `integration/install_check.py` (`evaluate(rules, site)`). 결과는 **'적합 후보'가 최고**입니다. 시험 결과는 `qa/installation-tests.json`.

## 5. 결정할 것
- 옆면 간격 100 mm 해석(한쪽/합) — DESK-168 과 같은 결정.
- WD723RH 는 다른 GLB(ICE-WD72X-nocover). 카탈로그 키를 SKU 별로 다른 GLB 에 연결해야 합니다.
- 배수호스 타공(싱크대 구멍 15 mm 등)은 설치 규칙에 참고로만 넣었습니다.

## 6. 테스트 방법
1. 주방 카운터 위에 세 SKU 를 각각 놓고 크기 0.240×0.465×0.497 m, 발 4개만 닿는지, 머리·받침이 방 쪽(+Z)인지 봅니다.
2. WD724RE 넓은 화면, WD723RH·WD721RE 작은 화면, 뒤판 골(WD723RH 로즈·WD724RE 회베이지)·WD721RE 은색이 variant 로 바뀌는지 봅니다.
3. 데스크형 로더 브라우저 검사는 DESK-168 에서 통과, 이 그룹은 GLB 검사로 대신(`qa/web-check.json`).

## 7. 되돌리기
- index.json(·companions.json)에 더한 키를 지우고 GLB 파일을 지우면 끝입니다. 바꾼 키는 위 1번의 기존 파일 이름으로 되돌립니다.

## 8. 확인하지 못한 것
- 앱 편집기 배치·새로고침 유지.
- 얼음이 나오는 모습, 화면 켜짐 애니메이션(만들지 않음).

