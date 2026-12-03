# LG TV 32LB650 — 웹개발자 적용 안내 (v01)

이 묶음은 **개발 환경 검수용 전달본**입니다. 운영(housetwin 배포)·index.json 에는 반영하지 않았습니다.

| 항목 | 값 |
|---|---|
| 대상 SKU | 32LB650BES.AKRG (1개) |
| GLB | `web/32LB650-stand.glb` (텍스처 내장, 카메라·조명 없음) |
| 공통 형상 | SKU 하나(32LB650BES). 몸체(화면·앞 테두리·턱·뒷면 덮개·골·가운데 판·아래 띠·단자부·조이스틱) + 양끝 다리. 로고 데칼 재질 variant 하나 |
| 묶은 근거 | 32형 스탠드형 1개 SKU. 사양표 719×430×71 / 포함 719×456×180, 스탠드 589×180, VESA 100×100 |
| 브라우저 검수 | GLB 검사로 대신함(통과) — 브라우저 로더 검사는 그룹 1 LCD-STD-75 에서 스탠드형·벽걸이형 모두 통과, 편집기 배치는 미실시 (`qa/web-check.json`) |

## 1. 복사할 파일
1. `web/32LB650-stand.glb` → `apps/web/models/products/`
2. `apps/web/models/products/index.json` 의 `models` 에 항목을 **더합니다**. 파일 전체를 바꾸지 마세요.

### 키 규칙 (결정 필요)
- 지금 index.json 키는 model_name(…NA/…EA)입니다. 이 그룹은 model_name 하나에 GLB 하나라 겹치지 않지만, 다른 TV 그룹과 같게 SKU 코드 키를 제안합니다.
- 제안: 키 = SKU 코드(전체 코드에서 `.AKRG` 뺀 것). 아래가 `housetwin-index-entry.json` 의 `models` 입니다.

```json
"32LB650BES": {"file": "32LB650-stand.glb", "variant": "32LB650BES.AKRG", "layout": "handoff", "bbox_mm": {"w": 719, "h": 456, "d": 180}}
```

- 32LB650 은 웹 카탈로그에 기존 항목이 없습니다(새 키 제안).

## 2. 좌표·단위
- GLB: m, Y 위, 정면(화면) +Z, 배율 1. **단위 변환이나 축 회전을 더 하지 마세요.**
- 스탠드형: 원점 = 바닥(다리 밑면) 가운데. 다리만 y=0 에 닿습니다. 다리 발판 앞뒤 180 mm 의 가운데가 z=0 이라 몸체는 z 로 치우쳐 있습니다(사양표 깊이 180 = 다리 앞뒤 끝).

## 3. 색·로고 연결
- GLB 마다 `KHR_materials_variants` 이름 = 전체 SKU. 순서는 `metadata/family.json` 의 outputs[].variants.
- 바뀌는 것은 턱 위 로고 데칼(`Logo`) 재질 `<전체 SKU>__logo` 하나입니다(32LB650BES = 턱 가운데 LG 마크. SKU 가 하나라 variant 도 하나). 몸체 재질(stand_dark, tv_back, tv_chin, tv_frame, tv_plate, tv_port, tv_screen)은 공통입니다.
- 재질 이름은 앱 `surface.js` 가 덮어쓰는 패턴(`glass`, `finish`, `__case_finish`, `__door_finish`, `__trim_finish`, `__panel_`)과 겹치지 않습니다.

## 4. 설치 규칙 연결
- `metadata/installation/<SKU>.json`: 사양표 치수·무게·VESA 100×100, 설명서(쪽 번호 포함) 문구. 스탠드형은 천장·옆벽 10 cm, 뒷벽 10 cm(“모델별로 상이할 수 있습니다”), 가구 가장자리에 걸치지 않기.
- 공식 자료에 없는 값은 `value: null` + `reason` (VESA 나사 규격, 벽 돌출 깊이, 벽걸이 주변 간격 숫자). 추정값으로 채우지 마세요. VESA 구멍 높이는 사진 추정으로 표시했습니다.
- 판정 참고 구현: `integration/install_check.py` (`evaluate(rules, site, config)`). 결과는 **'적합 후보'가 최고**입니다. 시험 결과는 `qa/installation-tests.json`.

## 5. 테스트 방법
1. 샘플 집 거실 가구 위에 스탠드형(예: 32LB650BES)을 놓고 크기 0.719×0.456×0.180 m, 다리만 가구 윗면에 닿는지, 화면이 방 쪽(+Z)인지 봅니다.
2. variant 가 하나(32LB650BES.AKRG)라 고를 것은 없습니다. 턱 가운데 LG 마크가 보이고 새로고침 뒤 SKU 가 유지되는지 봅니다.
3. 이 그룹은 브라우저 검수 대신 GLB 검사로 대신했습니다(스탠드형 로더 검사는 그룹 1 에서 통과, `qa/web-check.json`). 등록 뒤 위 1~2와 편집기 배치를 확인해 주세요.

## 6. 되돌리기
- index.json 에 더한 키를 지우고 GLB 파일을 지우면 끝입니다(기존 항목은 바꾸지 않았음).

## 7. 확인하지 못한 것
- 앱 편집기에서의 배치·새로고침 유지 (`qa/web-check.json` editor_placement).
- 화면 반사·뒷면 광택이 웹 조명에서 사진처럼 보이는지: Blender Cycles 렌더로만 비교했습니다.
