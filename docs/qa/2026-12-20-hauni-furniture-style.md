# 하우니 가구 제안 (스타일·사진 → 상세 가구 조합·교체) 개발 검수

2026-12-20 · 브랜치 `taeboshim-hauni-furniture-style` · PR #360. 설계는 [PLAN.md](../hauni-furniture-style/PLAN.md).

## 어떻게 봤나
- 실제 개발 편집기를 헤드리스 Chromium(WebGL 켜짐)으로 열어 고객 화면에서 말하고, 3D 바닥을 누르고, 카드 단추를 눌렀다. 결과는 API로 다시 읽어 맞췄다.
- 집은 `data/samples/apt_living_kitchen.usdz`(7.8 × 4.6 m, 거실 소파·낮은 테이블·TV장, 주방 하부장 넷·식탁·의자 넷)이고 거실·주방 영역 두 개를 그었다. 빈 저장소에서 새로 만들어 팀 집은 건드리지 않았다.
- 사진 해석은 고정 관찰값으로 대신했다 (푸른 그림 = 곡선 부클레 크림 소파 + 원형 오크 테이블, 붉은 그림 = 오크 손잡이 없는 아일랜드 + 오크 키큰장 + 펜던트).
- 다시 돌리기:
  - `STORAGE_DIR=<빈 폴더> uv run python tests/e2e/furniture_style_server.py 8031`
  - `node tests/e2e/hauni_furniture_style.js "<찍힌 고객 주소>"`

## 확인한 것 (21개 모두 통과)
| 상황 | 결과 |
|---|---|
| 영역 없이 "북유럽풍으로 꾸며줘" | 3D에서 영역을 고르라고 하고, 거실 바닥을 누르면 같은 말로 이어서 카드 2안 |
| 미리 보기 → 취소 | 3D에 상세 모델(GLB)이 그려지고(임시 상자 아님), 저장된 장면은 그대로 |
| 클래식 유럽풍 vs 북유럽풍 | 겹치는 모델 ID 없음 (아래 표) |
| 같은 사진 + "색만 바꿔줘" | 가구 제안으로 가지 않음 (`design_photo`), 모델·좌표 그대로 |
| 사진 + "가구까지 이 느낌으로 바꿔줘" → 적용 | 스캔 소파 o11 → `sofa_cloud_cream_s`, 낮은 테이블 o6 → `coffee_table_round_oak_fin_l`. 3D 소파는 하나. LG 가전 목록 그대로 |
| 새로 고침 → 되돌리기 | 적용 결과가 남고, 되돌리기가 켜져 있으며, 한 번에 원래 소파·테이블과 자리로 |
| 거실 영역을 고른 채 주방 사진 | 거실에 아일랜드를 넣지 않고 주방 영역을 고르라고 함. 주방을 누르면 사진을 다시 올리지 않고 이어서 |
| 주방 (4.25 × 4.5 m, 식탁·의자 있음) | `storage_tall_oak_m` 키큰장 추가. 아일랜드는 "장 앞과 뒤에 통로 0.9 m를 남길 자리가 없어" 빼고, 펜던트는 "상세 모델이 없어" 뺌. 냉장고·정수기 추가 없음. 하부장 넷은 "주방 장·설비는 주방 설계에서 바꿔요"로 둠 |

pytest(`tests/integration/test_furniture_style_flow.py`)로만 본 것: 고정한 소파는 까닭과 함께 둔다, 비슷한 상세 모델이 없으면 소파를 두고 까닭을 적는다, "소파는 그대로"가 사진보다 앞선다, 적용 직전 장면이 바뀌었으면 409, 가전·단순 상자 sku는 422, 넓은 주방에서는 아일랜드를 통로 0.9 m를 남기고 넣는다.

## 쓴 모델
| 안 | 모델 ID (`decor:` 뒤) | GLB (`apps/web/models/furniture2/models/` 아래) |
|---|---|---|
| 북유럽 | sofa_ivory_box_modular_s, coffee_table_round_oak_fin_l, armchair_pebble_boucle_white_m, sofa_sculpted_white_s, coffee_table_sculptural_pair_m | `<ID>/<ID>.glb` |
| 클래식 | sofa_crescent_cream_m, coffee_table_marble_organic_walnut_m, tv_console_fluted_walnut_m, coffee_table_walnut_pedestal_pair_m | 같음 |
| 사진 (적용함) | sofa_cloud_cream_s, coffee_table_round_oak_fin_l | 같음 |
| 주방 사진 | storage_tall_oak_m | 같음 |

후보는 57종 171개다. 171개 GLB 모두 웹과 같은 로더(three.js GLTFLoader + meshopt)로 브라우저에서 열렸다.

## 점검에서 찾아 고친 것
- 소파 뒷면이 영역 변에 딱 붙으면 영역 밖으로 보고 기존 소파를 둔 채 새 소파를 더했다 (3D에 소파 둘). 영역 안 가구를 가운데 기준으로 보고, 적용 때도 같은 종류를 둘 두지 못하게 막았다.
- 거실 영역에 주방 사진을 보내면 거실에 아일랜드를 넣었다.
- 새로 고친 뒤 되돌리기가 꺼졌다. 적용 때 저장 번호를 적어 두고, 그 뒤 다른 저장이 없으면 켠다.
- 카드에 "의자 유지"가 네 번씩 나왔다. "의자 4개 유지"로 묶는다.

코드 검토(ECC code-reviewer)에서 찾아 테스트를 먼저 쓰고 고친 것:
- 한 영역에 소파가 둘이면 둘 다 바꾸는 안이 미리 보기·적용 모두 409였다. 한 영역에 하나인 종류는 뺀 만큼만 더하게 개수로 본다.
- 의자를 하나씩 바꾸려 해서 남은 옛 의자와 겹쳐 늘 실패했다. 의자는 한 묶음으로 빼고 식탁 둘레에 다시 놓는다. 옆자리 의자가 비스듬히 놓여 식탁 모서리에 걸리던 것도 고쳤다.
- 적용이 지금 자리(expect) 없는 요청, 같은 가구를 두 번 숨기는 요청, 제안할 수 없는 가구(조명 등)를 숨기는 요청도 받았다. 이제 409·422로 거절한다.

## 자동 검증 (jaegon 합친 뒤)
- Python 전체 `uv run pytest --all -n 4`: 8,120 통과, 14 건너뜀, 3 예상 실패, 실패 1.
  - 실패한 `test_all_api_urls_go_through_api_base`는 `furniturestyle.js`가 API 주소를 변수에 담아 생긴 것이라 고친 뒤 통과했다.
  - 이 PC에서 기본 병렬(물리 코어 수)로 돌리면 86% 즈음 스레드를 못 만들어(`can't start new thread`) 멈춘다. 그래서 일꾼 4개로 돌렸다.
- 웹 전체 `node --test tests/web/*.test.mjs`: 2,227개 가운데 2,221 통과, 4 건너뜀, 실패 2. 둘 다 시간 재는 시험이다.
  - `stops.test.mjs`는 따로 돌리면 통과한다.
  - `wifi.test.mjs` '10×8 m를 150 ms 안에'는 이 PC에서 늘 1.7초쯤 걸린다. 이 브랜치는 와이파이 코드를 건드리지 않았다.
- 가구 제안 흐름 21개, 단위 23개, 웹 카드 8개.
- 실제 편집기 점검 21개 모두 통과.

## 빠진 자산
- 벽걸이 6개(`tv_console_floating_white_*`, `cupboard_upper_shelf_white_*`): 서버가 아직 벽에 걸어 놓지 못해 뺐다.
- 펜던트 조명, 침대·책상·옷장·키큰 주방장: 상세 모델이 없어 사진에 보여도 넣지 않고 까닭을 적는다.
- 예전 늘이는 가구(`apps/web/models/furniture/*.glb`)와 스캔 대체 상자는 후보가 아니다.

## 확인하지 못한 것
- 실제 사진 AI: 워크트리에 AI 키가 없어 고정 관찰값으로 봤다. 실제 사진에서 형태·재질을 읽는 품질은 키가 있는 서버에서 봐야 한다.
- 상세 모델 치수는 카탈로그가 "사진을 참고한 배치용 추정 치수"라고 적은 값이다. 실제 제품 치수가 아니다.
- MCP 도구는 만들지 않았다. Claude Code·Codex 둘 다에서 불러 보는 규칙을 지키려면 따로 해야 한다.
- 앱 안 브라우저 창은 WebGL이 꺼져 있어 쓰지 않았다. 사람이 직접 화면을 눌러 본 것은 아니다.
