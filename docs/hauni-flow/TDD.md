# 하우니 흐름 수정 TDD 기록

계획: [PLAN.md](PLAN.md) (요청서 항목 → 한 일 → 받아들임 기준). 브랜치 `taeboshim-hauni`, ECC `tdd-workflow`·`blueprint`.
먼저 실패(RED)는 테스트를 실제로 돌려 의도한 까닭으로 실패한 것을 본 것만 적었다. 앞 두 커밋(c7164c96, 5425d648)은 커밋 메시지에 통과 수만 남아 RED 기록이 없다.

## 사용자 흐름

- 고객으로서 "화이트 톤 모던한 주방이랑 거실, 500만 원 안" 한 문장으로 주방과 거실이 모두 든 안 2~3개를 받고 싶다. 온보딩에서 답한 것은 다시 묻지 않기를 바란다.
- 고객으로서 만든 안에서 "디자인만 화이트 우드로", "4인용에 맞춰 식기세척기 넣어 줘"처럼 지금 것을 고치고, 바뀌는 것을 먼저 보고, 한 번에 되돌리고 싶다.
- 고객으로서 하우니와 직접 설계하기 패널이 같은 스타일·같은 엔진으로 같은 답을 내기를 바란다.

## 단계별 기록

| 커밋 | 한 일 | RED (실제로 본 실패) | GREEN |
|---|---|---|---|
| c7164c96 | 하우니 주방 비교안을 패널 엔진으로, 온보딩 답·기존 장 철거 | 기록 없음 | `test_hauni_flow.py` 7, `test_hauni_kitchen.py` 10 통과(`--all`), 전체 5308 통과 |
| 5425d648 | 한 문장 → 주방+거실 설계안 | 기록 없음 | `test_hauni_design.py` 7, 관련 40, `test_hauni_kitchen.py` 병렬 10 통과 |
| d3e59c0f | 지금 것 고치기 | `test_hauni_edit.py` 4개 실패 (고치기 길이 없음) | 4 passed (22 s) |
| d3e59c0f | 적용 뒤 판정 까닭에 미리 보기 이름 | `test_hauni_kitchen` 적용 테스트: 까닭에 `{'new1','new2',…}` 남음 | `_rejudge_all` 뒤 통과, 하우니 묶음 40 passed |
| d3e59c0f | 설계안 카드 | `designplan.test.mjs`: 모듈 없음 | 4 pass |
| 23c66395 | 패널에서 고른 사진 → 집 스타일 | `test_photo_picked_in_the_panel_sets_the_shared_style`: 422 (style 필수) | 2 passed |
| 23c66395 | 패널 머리 스타일 | `panelstyle.test.mjs` 실패 | 3 pass, 웹 1053 |
| 23c66395 | 조사 `ro`, 조합 한 줄 | `test_josa.py`: `cannot import name 'ro'`, `'auto_cats_note'` | 4 passed |
| 23c66395 | 가구원 수 한 목록 | `test_people_choices_are_one_list_for_onboarding_and_hauni`: `people.js` 없음 | 42 passed (`test_web_guide`, `test_josa`) |
| 12a2eac8 | 인원으로 기본 가전 | `test_kitchen_defaults_follow_people`: `cannot import name 'default_kitchen'` | 통과 |
| 12a2eac8 | 가진 정수기 확인, notes 나눔 | `test_owned_outside_kitchen_slots_is_known_and_notes_are_not_left_out`: known에 '정수기' 없음 | 통과 |
| 12a2eac8 | 저장안 다시 만들기 | `test_saved_plans_are_rebuilt_when_the_design_code_changes`: `DESIGN_V` 없음 | `test_hauni_design.py` 11 passed |
| 12a2eac8 | 카드 근거 줄·제목·안내 | `designplan.test.mjs` 새 테스트: 근거 줄 2번 (actual 2, expected 1) | 5 pass |
| f830c44a | 되돌리기가 집 스타일·적용 표시·따로 치운 가구까지 (리뷰) | `test_undo_returns_style_and_applied_plan_and_keeps_what_you_hid_after`: 되돌린 뒤 스타일이 '화이트' 그대로 | 통과 |
| f830c44a | 식기세척기 예산은 식기세척기에만 (리뷰) | `test_dishwasher_budget_is_for_the_dishwasher_alone`: 1순위 값을 200만 원으로 올리면 인덕션 값까지 더해 850,000원 모델로 내려감 | 통과 |
| f830c44a | '4인 이상'에 5인이면 5명 (리뷰) | `test_five_people_on_a_four_plus_profile_records_five`: 바뀌는 것 없음(`[]`) | 통과 |
| f830c44a | '2 만들어'는 예산 아님 (리뷰) | `test_people_and_budget_forms`: `budget_krw=20000` | 14 passed, 되돌리기·하우니 묶음 102 passed |

식기세척기 예산 테스트는 처음 쓴 모양(지금 카탈로그 값 그대로)으로는 통과했다. 지금은 1순위 식기세척기(710,000원)가 후보 중 가장 싸서
드러나지 않기 때문이라, 1순위 값을 올려 실패를 확인했다. `test_changing_only_owned_appliances_makes_new_plans`는 처음부터 통과했다(가진 가전 변경은 이미 저장 열쇠를 바꿈). 회귀 막이로 남겼다.

## 보장하는 것

| # | 보장 | 테스트 | 종류 |
|---|---|---|---|
| 1 | 목표 문장 → 주방+거실 2~3안, 안마다 반영한 점 3개·참고 사진, 가진 가전은 후보·가격 아님 | `test_goal_sentence_gives_kitchen_and_living_plans` | 통합 |
| 2 | "유럽풍" → 세 하위 스타일, 안마다 다른 사진, 같은 말 두 번 같은 해석 | `test_europe_expands_to_three_substyles_each_with_its_own_photo` | 통합 |
| 3 | 15평 이하 아일랜드·반도형 없음 + 근거 줄 | `test_small_home_gets_no_island_and_an_evidence_line` | 통합 |
| 4 | 1인·4인이 다른 안 | `test_people_count_changes_the_plan` | 통합 |
| 5 | 미리 보기는 저장 안 함, 적용은 되돌리기 한 번 | `test_preview_saves_nothing_and_apply_undoes_in_one_step` | 통합 |
| 6 | 직접 놓은 장 위 적용은 먼저 묻기 | `test_applying_over_cabinets_you_placed_asks_first` | 통합 |
| 7 | 디자인만 바꾸기: 자리 그대로, 새 안 없음 | `test_design_only_keeps_every_position_and_makes_no_new_plans` | 통합 |
| 8 | 하나씩 고르기: 고른 것만 바뀜 | `test_pick_one_change_applies_only_that_one` | 통합 |
| 9 | 4인 + 식기세척기: 되묻기 → 목록 → 적용(가족 수도) → 되돌리기 한 번 | `test_four_people_dishwasher_lists_changes_first_and_undoes_once` | 통합 |
| 10 | 패널 스타일 = 하우니 스타일 | `test_style_chosen_in_the_panel_is_what_hauni_uses`, `test_photo_picked_in_the_panel_sets_the_shared_style` | 통합 |
| 11 | 온보딩 답을 다시 묻지 않음, 가진 가전(칸 밖 포함) 확인 | `test_onboarding_answers_are_used_not_asked_again`, `test_owned_outside_kitchen_slots_is_known_and_notes_are_not_left_out` | 통합 |
| 12 | 스타일 말은 모델 고르기로 가지 않음 | `test_design_sentence_during_kitchen_flow_is_not_a_model_pick` | 단위 |
| 13 | 같은 가전을 넣었다·뺐다 함께 말하지 않음, '에어컨으로' | `test_combo_note_never_says_put_and_dropped_for_one_appliance`, `test_server_ro_matches_web_rule` | 단위 |
| 14 | 가구원 수 한 목록, 하우니는 온보딩 답을 미리 누름 | `test_people_choices_are_one_list_for_onboarding_and_hauni` | 단위(소스) |
| 15 | 인원 → 기본 가전, 면적 → 주방 형태, 통로·좌석 | `tests/unit/test_household.py` | 단위 |
| 16 | 카드: 사진·반영한 점·넣지 못한 것·안내·근거 한 번·가격 | `tests/web/designplan.test.mjs` | 웹 |
| 17 | 패널 머리 "스타일: … [바꾸기]", 사진 고르기는 그 안 | `tests/web/panelstyle.test.mjs` | 웹 |
| 18 | 되돌리기 한 번에 집 스타일·적용 표시도 돌아가고, 적용 뒤 따로 치운 가구는 그대로, 다시 하기도 같게 | `test_undo_returns_style_and_applied_plan_and_keeps_what_you_hid_after` | 통합 |
| 19 | 식기세척기 예산은 식기세척기에만, '4인 이상'에 5인이면 5명 | `test_dishwasher_budget_is_for_the_dishwasher_alone`, `test_five_people_on_a_four_plus_profile_records_five` | 통합 |

## 전체 실행

- `uv run --no-sync pytest --all` (jaegon 합치기 전, 12a2eac8 앞 코드): 5502 passed, 1 skipped, 3 xfailed (12분 21초).
- 같은 명령, jaegon 합친 뒤(6d6c1b30): 5506 passed, 1 skipped, 3 xfailed (10분 36초).
- 리뷰 고침(f830c44a) 뒤 결과는 PR 본문에 적는다.
- `node --test tests/web/*.test.mjs`: jaegon 합친 뒤 1061 pass, 리뷰 고침 뒤 1060 pass·2 fail. 실패 2개(`stops.test.mjs` 길 찾기,
  `wifi.test.mjs` 성능)는 시간 테스트로, 그 파일만 세 번 돌리면 43 pass·0 fail이고 이 브랜치가 건드리지 않은 파일이다.
- 커버리지 도구는 돌리지 않았다. 빈 곳: 사진을 붙여 설계하는 길(AI 키 필요), 웹 `designFlow`의 클릭 흐름(브라우저로만 확인).
