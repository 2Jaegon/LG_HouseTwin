# LG 정수기 BUILTIN-DUAL-WU9X3 — 웹개발자 적용 안내 (v01)

이 묶음은 **개발 환경 검수용 전달본**입니다. 운영(housetwin 배포)·index.json 에는 반영하지 않았습니다.

| 항목 | 값 |
|---|---|
| 대상 SKU | WU923AS.AKOR, WU923ACB.AKOR, WU823AS.AKOR (3개) |
| GLB | `web/BUILTIN-DUAL-WU9X3-body.glb`, `web/BUILTIN-DUAL-WU9X3-faucet.glb` (텍스처 내장, 카메라·조명 없음, meshopt 압축 안 함) |
| 공통 형상 | SKU 3개(WU923AS 실버·WU923ACB 베이지·WU823AS 실버) 같은 모양. 출력 2개: 언더싱크 본체(은색 몸통·검은 뚜껑·받침) + 듀얼 스윙 파우셋(지름 48 기둥, 길이 188 위 머리 + 출수구, 아래 스윙 팔 + 출수구, 두 팔을 +z 로 접은 자세) |
| 묶은 근거 | 사양표 세 SKU 본체 170×420×410·파우셋 48×264×188·듀얼 스윙 출수구 O 같음(무게 12.8/12.8/11.4). 갤러리 사진 구도 같고 색·윗면 표시만 다름 |
| 브라우저 검수 | GLB 검사로 대신함(통과) — 같은 설치 방식의 브라우저 로더 검사는 BUILTIN-WU523 에서 통과, 편집기 배치는 미실시 (`qa/web-check.json`) |

## 1. 복사할 파일
1. `web/BUILTIN-DUAL-WU9X3-body.glb`, `web/BUILTIN-DUAL-WU9X3-faucet.glb` → `apps/web/models/products/`
2. `apps/web/models/products/index.json` 의 `models` 에 아래 항목을 **더하거나 바꿉니다**. 파일 전체를 바꾸지 마세요. 키 = 카탈로그 sku.

```json
"WU923AS": {"file": "BUILTIN-DUAL-WU9X3-body.glb", "variant": "WU923AS.AKOR", "layout": "handoff", "bbox_mm": {"w": 170, "h": 420, "d": 410}},
"WU923ACB": {"file": "BUILTIN-DUAL-WU9X3-body.glb", "variant": "WU923ACB.AKOR", "layout": "handoff", "bbox_mm": {"w": 170, "h": 420, "d": 410}},
"WU823AS": {"file": "BUILTIN-DUAL-WU9X3-body.glb", "variant": "WU823AS.AKOR", "layout": "handoff", "bbox_mm": {"w": 170, "h": 420, "d": 410}}
```

3. 파우셋은 `apps/web/models/products/companions.json` 의 `models` 에 더합니다 (본체 바닥 가운데 기준 offset_m [x, 위, 앞]).

```json
"WU923AS": {"file": "BUILTIN-DUAL-WU9X3-faucet.glb", "variant": "WU923AS.AKOR", "offset_m": [0, 0.85, -0.03]},
"WU923ACB": {"file": "BUILTIN-DUAL-WU9X3-faucet.glb", "variant": "WU923ACB.AKOR", "offset_m": [0, 0.85, -0.03]},
"WU823AS": {"file": "BUILTIN-DUAL-WU9X3-faucet.glb", "variant": "WU823AS.AKOR", "offset_m": [0, 0.85, -0.03]}
```

- `WU923AS`: 지금 `WU-dual-body-b66-facec5.glb` (bbox {'w': 170, 'h': 420, 'd': 410}) → 이 묶음 파일로 **바꿉니다**.
- `WU923ACB`: 지금 `WU-dual-body-b66-facec5.glb` (bbox {'w': 170, 'h': 420, 'd': 410}) → 이 묶음 파일로 **바꿉니다**.
- `WU823AS`: 지금 `WU-dual-body-b66-facec5.glb` (bbox {'w': 170, 'h': 420, 'd': 410}) → 이 묶음 파일로 **바꿉니다**.
- `WU923AWB`: {'file': 'WU-dual-body-b66-facec5.glb', 'companion': 'WU-dual-faucet-b66-part.glb', 'variant': 'WU923AWB.AKOR', 'reason': '이번 대상 20개 밖 SKU 지만 기존 듀얼 파일을 같이 씀. 새 GLB 에 WU923AWB variant 가 없으므로 기존 파일·키를 지우지 않는다'}

## 2. 좌표·단위
- GLB: m, Y 위, 정면 +Z, 배율 1. **단위 변환이나 축 회전을 더 하지 마세요.**
- 출력마다 원점 = bbox 바닥 가운데. 본체: 받침 밑면 y=0, 앞면 z=+205. 파우셋: 기둥 밑면 y=0, 출수 방향 +z, 기둥 축 x=0·z=-70 mm, 위 출수구 z=+77, 스윙 팔 출수구 z=+53 mm.
- 파우셋 원점은 bbox 바닥 가운데라 **기둥 축(타공 자리)이 원점에서 70 mm 뒤**입니다(z = -0.07 m). 기존 웹 듀얼 파우셋 GLB 는 원점이 기둥 축이었습니다.
- companions offset 은 기존 자리와 같게 [0, 0.85, -0.03] 으로 바꿨습니다(850 mm 조리대·100 mm 뒤는 기존 가정).
- 스윙 팔(`SwingArm`·`SwingNozzle`·`SwingPrint`)은 따로 된 메시라 기둥 축(x 0, z -0.07 m)을 중심으로 y 축 회전시키면 펼친 자세가 됩니다(이번 GLB 는 접은 자세만).
- 본체 색은 공식 그림(WU923AS, 은색)을 세 SKU 에 같게 썼습니다(추정).

## 3. 색 연결
- `KHR_materials_variants` 이름 = 전체 SKU. 순서는 `metadata/family.json` 의 outputs[].variants.
- variant 3개(WU923AS.AKOR·WU923ACB.AKOR·WU823AS.AKOR). 본체 GLB 는 세 variant 가 같은 재질, 파우셋 GLB 는 역할 재질 faucet 과 윗면·스윙 팔·ThinQ 인쇄가 SKU 별로 바뀜(WU823AS 는 온수 표시 없음). 재질: wp_shell_silver, wp_cap_black, wp_plinth_grey, wp_nozzle, <SKU>__faucet, 데칼 wp_print_top_*·lower_*·thinq_*·body_lg
- 재질 이름은 앱 `surface.js` 가 덮어쓰는 패턴(`glass`, `finish`, `__case_finish`, `__door_finish`, `__trim_finish`, `__panel_`)과 겹치지 않습니다.

## 4. 설치 규칙 연결
- `metadata/installation/<SKU>.json`: 사양표 치수·무게, LG 공식 정수기 설치가이드 숫자. 빌트인: 싱크볼(또는 상판) 타공 Ø28, 데코링 Ø52, 파우셋 고정 여유 102×70, 출수구–본체 최대 730 mm(출수구–밸브브라켓 130 + 브라켓–본체 600), 본체 벽 10·옆 100 mm, 출수구 180° 회전 공간. 무게 12.8 kg(WU923)·11.4 kg(WU823AS)
- 공식 자료에 없는 값은 `value: null` + `reason`. 추정값으로 채우지 마세요.
- 판정 참고 구현: `integration/install_check.py` (`evaluate(rules, site)`). 결과는 **'적합 후보'가 최고**입니다. 시험 결과는 `qa/installation-tests.json`.

## 5. 결정할 것
- 파우셋 원점(bbox 바닥 가운데, 기둥 축 z -70 mm)과 companions offset [0, 0.85, -0.03] 을 그대로 쓸지, 원점을 기둥 축으로 옮길지.
- 스윙 팔을 앱에서 돌릴지(따로 된 메시, 회전축 = 기둥 축). 이번 GLB 는 두 팔을 접은 자세.
- WU923AWB(대상 밖)는 기존 `WU-dual-body-b66-facec5.glb`·`WU-dual-faucet-b66-part.glb` 를 그대로 둠(`keep_existing`). 새 GLB 로 바꾸려면 색 근거(갤러리 사진)를 따로 받아야 함.
- 조리대 높이 850 mm·본체 가운데에서 100 mm 뒤는 기존 가정(공식값 아님). 옆 간격 100 mm 한쪽/합 해석.

## 6. 테스트 방법
1. WU923AS 를 싱크대 아래에 놓고 본체 0.170×0.420×0.410 m, 받침만 바닥에 닿는지, 앞면(LG)이 문 쪽(+Z)인지 봅니다.
2. 파우셋이 0.85 m 위에 서고 두 출수구가 +Z 쪽인지, variant 를 WU923ACB.AKOR·WU823AS.AKOR 로 바꿔 파우셋 색·윗면 표시가 바뀌는지 봅니다.
3. WU923AWB 키는 기존 파일 그대로인지 봅니다.
4. 빌트인 로더 브라우저 검사는 BUILTIN-WU523 에서 통과(본체 + companions), 이 그룹은 GLB 검사로 대신(`qa/web-check.json`).

## 7. 되돌리기
- index.json(·companions.json)에 더한 키를 지우고 GLB 파일을 지우면 끝입니다. 바꾼 키는 위 1번의 기존 파일 이름으로 되돌립니다.

## 8. 확인하지 못한 것
- 앱 편집기 배치·새로고침 유지.
- 스윙 팔 펼친 자세(사진 m01~m05·m08), 배관·밸브 브라켓·데코링(만들지 않음).

