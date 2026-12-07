# LG 공기청정기 AERO-CATTOWER — 웹개발자 적용 안내 (v01)

이 묶음은 **개발 환경 검수용 전달본**입니다. 운영(housetwin 배포)·index.json 에는 반영하지 않았습니다.

| 항목 | 값 |
|---|---|
| 대상 SKU | AS065CWHA.AKOR (1개) |
| GLB | `web/AERO-CATTOWER-floor.glb` (텍스처 내장, 카메라·조명 없음, meshopt 압축 안 함) |
| 공통 형상 | 트랙 모양 디딤판 베이스(두께 25) 뒤쪽에 세로 살 원뿔대 몸체·흰 윗부분(LG 로고)·방사형 배출구, 그 위 구를 비스듬히 자른 캣 돔(안쪽 펠트·방석, 앞 아래 상태표시), 베이스 앞쪽에 스툴(디딤판 원반: 기둥 + 펠트 방석) |
| 묶은 근거 | SKU 1개 그룹. 사양표 710 x 800 x 422·11.6 kg |
| 브라우저 검수 | GLB 검사로 대신함(통과) — 같은 설치 방식의 브라우저 로더 검사는 PLUS-2T 에서 통과, 편집기 배치는 미실시 (`qa/web-check.json`) |

## 1. 복사할 파일
1. `web/AERO-CATTOWER-floor.glb` → `apps/web/models/products/`
2. `apps/web/models/products/index.json` 의 `models` 에 아래 항목을 **더하거나 바꿉니다**. 파일 전체를 바꾸지 마세요. 키 = 카탈로그 sku.

```json
"AS065CWHA": {"file": "AERO-CATTOWER-floor.glb", "variant": "AS065CWHA.AKOR", "layout": "handoff", "bbox_mm": {"w": 422.0, "h": 800.0, "d": 710.0}}
```

- 이 그룹 SKU 는 index.json 에 기존 항목이 없습니다(새 키). 카탈로그(`data/catalog/products.json`)에는 같은 sku 가 있습니다.

## 2. 좌표·단위
- GLB: m, Y 위, 정면 +Z, 배율 1. **단위 변환이나 축 회전을 더 하지 마세요.**
- 원점 = bbox 바닥 가운데(캣 돔 뒤 끝 ~ 스툴 앞 끝의 가운데, 몸체 축은 z -152, 스툴 축은 z 217.2).
- 앞(+Z) = LG 로고·캣 돔 상태표시부·스툴 쪽입니다(설명서 p18). 그래서 사양표 W 710 은 GLB 깊이(z), D 422 는 폭(x)입니다.
- 바닥에 닿는 것은 디딤판 베이스(폭 326 × 길이 659, 추정)뿐이고, 캣 돔이 베이스 뒤로 약 36 mm, 스툴 방석이 앞으로 약 15 mm 나와 있습니다.

## 3. 색 연결
- `KHR_materials_variants` 이름 = 전체 SKU. 순서는 `metadata/family.json` 의 outputs[].variants.
- variant 재질 `AS065CWHA.AKOR__body`(베이스·흰 몸체·캣 돔), `__body_slat`(세로 살), `__grille`(배출구), `__felt`(캣 돔 안·스툴 방석), `__cushion`(캣 돔 방석), `__pole`(스툴 기둥)
- 재질 이름은 앱 `surface.js` 가 덮어쓰는 패턴(`glass`, `finish`, `__case_finish`, `__door_finish`, `__trim_finish`, `__panel_`)과 겹치지 않습니다.

## 4. 설치 규칙 연결
- `metadata/installation/<SKU>.json`: 사양표 치수·무게, 각 SKU 사용설명서(OWM) '설치 장소 정하기'·'제품 규격' 숫자. 바닥형: 벽면에서 1 m 이상(설명서 p19, 미만이면 '확인 필요'). 놓을 자리 422 × 710(GLB x × z), 위 공간 800(미만 부적합). 캣 돔에 고양이가 올라가는 제품(0.4 kg 이상 감지, p24)
- 공식 자료에 없는 값은 `value: null` + `reason`. 추정값으로 채우지 마세요.
- 판정 참고 구현: `integration/install_check.py` (`evaluate(rules, site)`). 결과는 **'적합 후보'가 최고**입니다. 시험 결과는 `qa/installation-tests.json`.

## 5. 결정할 것
- 지금 웹에 이 SKU 키가 없습니다(새 키).
- 사양표 'W 710 × D 422' 를 웹 배치의 폭·깊이로 쓰는 경우, GLB 는 앞(LG 로고·스툴)이 +Z 라 폭 422·깊이 710 으로 놓입니다(90° 돌리면 사양표와 같은 방향).
- 놓을 자리를 bbox 422 × 710 으로 볼지, 바닥에 닿는 베이스(326 × 659, 추정)로 볼지.
- 벽 1 m 간격을 배치 경고로 쓸지(설명서 문구는 성능 권장).

## 6. 테스트 방법
1. 샘플 집 바닥에 AS065CWHA 를 놓고 크기 0.422×0.800×0.710 m, 베이스만 바닥에 닿는지, LG 로고·스툴이 방 쪽(+Z)인지 봅니다.
2. 벽에서 1 m 안쪽으로 옮겨 경고(확인 필요)가 나오는지 봅니다(앱이 규칙을 쓰는 경우).

## 7. 되돌리기
- index.json(·companions.json)에 더한 키를 지우고 GLB 파일을 지우면 끝입니다. 바꾼 키는 위 1번의 기존 파일 이름으로 되돌립니다.

## 8. 확인하지 못한 것
- 앱 편집기 배치·새로고침 유지 (편집기 배치는 추가 설치가 필요해 하지 않음)
- 웹 조명에서의 흰색·펠트 밝기 (Blender 렌더로만 비교)
- 캣 돔 아랫면 조작 버튼·회색 판, 베이스 잠금 표시, 캣 돔 안쪽 깊이(사진으로 직접 안 보임), 뒷면

