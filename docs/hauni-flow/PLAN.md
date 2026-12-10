# 하우니 주방·거실 추천 흐름 수정 + 꾸미기 통합

요청서: 팀 개발 요청 "[개발 요청] 하우니(AI) 주방·거실 추천 흐름 수정 + 꾸미기 기능 통합" (2026-12-10 받음).
브랜치 `taeboshim-hauni`. 요청서는 클라이언트 코드와 실제 응답만 보고 쓴 것이라, 서버 원인은 코드를 읽고 다시 확인했다.
TDD 기록은 [TDD.md](TDD.md).

## 목표 흐름

"화이트 톤 모던한 주방이랑 거실, 500만 원 안" 한 문장으로:

1. 온보딩에서 답한 것(인원·살 가전·가진 가전)은 다시 묻지 않고 "이렇게 알고 있어요"로 확인만 한다.
2. 주방과 거실이 모두 들어간 설계안 2~3개를 참고 사진과 함께 보여 준다.
3. 미리 보기 → "이 안 적용" → "장 고쳐 보기"로 장을 하나씩 고친다. 적용은 되돌리기 한 번에 돌아간다.

말한 문장은 서버가 먼저 의도로 나눈다 (`core/hauni_intent.py`):

| 의도 | 예 | 가는 곳 |
|---|---|---|
| 모델 고르기 | "냉장고랑 식기세척기" (주방 만들기 중) | 주방 카드 `kitchen` |
| 새 설계 | 스타일·예산·공간 말, "유럽풍으로 꾸며 줘" | 설계안 `design` (`service_design.py`) |
| 지금 것 고치기 | "디자인만 화이트 우드로 바꿔 줘" | 바뀌는 것 목록 `edit` |
| 모름 | 만든 안이 있는데 "바꿔 줘"만 | "지금 배치를 고칠까요, 새 안을 만들까요?" `clarify` |
| 그 밖 | 침실·서재, 공간 없는 사진, 생활 이야기로 고른 가전 | 예전 꾸미기 조합 `combos` |

## 항목별로 한 일

| 항목 | 한 일 | 코드 |
|---|---|---|
| P0-1 의도별로 보내기 | 하우니 말은 모두 `/assist`로 가고 서버가 의도로 나눈다. 스타일·예산·공간 말은 `/kitchen/say`(모델 고르기)로 가지 않는다. "냉장고랑 식기세척기"는 둘 다 넣는다. 이미 고른 가전을 다시 말하면 "이미 넣어 두었어요". | `hauni_intent.py`, `service_design._hauni_route`, `remodel.js ask()` |
| P0-2 주방과 거실 둘 다 | "주방이랑 거실"이면 두 공간이 모두 든 안. 주방은 패널과 같은 배치안 엔진(`assembly_plans`), 거실은 TV 벽에 들어가는 TV 하부장, 식탁은 인원 크기. 주방 가전만 말하면 주방만. | `service_design._design_build` |
| P0-3 온보딩 답 | 인원·살 가전·가진 가전을 기본값으로 쓰고 "이렇게 알고 있어요"로 보여 준다. 가진 가전은 후보·가격에서 빠지고, 주방 칸 밖의 가진 가전(정수기 등)도 문장에 적는다. 가구원 수 선택지는 온보딩·하우니가 한 목록(1인~4인 이상, `js/people.js`). | `service_kitchen._known`, `service_design._design_apps`, `people.js`, `hauni.js` |
| P0-4 기존 주방 가구 | 철거(숨김)하고 계산하는 것이 기본, "그대로 두고 계산"으로 바꿀 수 있다. 1순위 후보가 "기존 가구와 겹침"으로 막히지 않는다. 되돌리기가 철거까지 한 번에 돌린다. | `service_kitchen`, `service_layouts` |
| P0-5 지금 것 고치기 | `edit_current` 의도. 마감만 바꾸기(장 문·몸통/상판/손잡이, 벽, 바닥), 식기세척기 넣기(이웃 하부장을 줄여 칸을 만듦), 가족 수 바꾸기(집 정보도 바꾸고 그렇다고 말함), 식탁 크기. 바뀌는 것 목록 + 3D 미리 보기 + [이대로 바꾸기] [하나씩 고르기] [취소]. 되돌리기 한 번. 그사이 집이 바뀌면 409로 다시 말해 달라고 한다. | `service_design.design_edit`·`design_edit_apply`, `designplan.js editHtml`, `POST /design/edit/apply` |
| P1-1 로그아웃 '하우니로 시작' | 로그아웃이면 버튼을 숨긴다. | `pages.js` |
| P1-2 예시 문구 | 침실·호텔 예시를 "예) 화이트 우드 주방, 식기세척기 넣어서 500만 원 안" 등 주방·거실 예시로. | `remodel.js` |
| P1-3 결과 문구 | 같은 가전을 "넣었어요"와 "뺐어요"로 함께 말하지 않는다(모든 조합에 든 것만 "넣었어요"). "에어컨으로"처럼 받침에 맞는 조사(서버 `recommender.runs.ro`, 웹 `josa.js`). 조합 이름에 말하지 않은 스타일("호텔")을 붙이지 않게 AI 설명을 바꿈. | `service_combos.auto_cats_note`, `combos.js`, `combos.py` |
| P2-1 하우니 창 넘침 | 창에 최대 높이를 두고 대화 기록만 스크롤. 700 px 높이에서도 입력 칸이 보인다. | `studio.css` |
| P2-2 온보딩 창 흔들림 | 창을 위에 붙여 칩을 눌러 줄이 늘어도 움직이지 않는다. | `home.css` |
| 2 엔진 하나 | 하우니 주방·설계안과 패널이 같은 `assembly_plans`를 쓰고, 적용도 패널 조합 적용과 같은 길(`_candidate_scene`). 적용 뒤 "장 고쳐 보기"로 패널에 넘긴다. 살 가전은 `profile.planned`, 가진 가전은 `home.owned`만 원본. | `service_kitchen`, `service_design`, `service_layouts` |
| 2-A 스타일 | 고정 사전: "유럽풍"은 프렌치 클래식·북유럽·지중해 세 안으로. 레퍼런스 태그(`data/references/style_tags.json`). 안마다 참고 사진, 반영한 점 3개, 넣지 못한 것과 까닭, 안내(notes). 붙인 사진이 있으면 레퍼런스 찾기 대신 그 사진 색으로. | `recommender/styles.py`, `style_ref.py`, `service_design` |
| 2-B 인원·면적 | 식탁 좌석·소파·통로는 인원, 살 주방 가전을 모르면 3인 이상은 식기세척기까지. 15평 이하 일자형(아일랜드 없음), 16~25평 ㄱ자·반도형, 26평 이상 ㄷ자·아일랜드. 통로 900 mm(두 사람 1,200 mm). 근거 한 줄 "4인 · 11평 기준으로 일자형 + 4인 식탁을 골랐어요 (평수는 바닥 면적으로 추정)". | `recommender/household.py` |
| 2-C 공용 스타일·패널 | `project.style` 하나를 하우니와 패널이 같이 쓴다. 패널 머리 "스타일: 화이트 [바꾸기]", 사진 고르기는 [바꾸기] 안으로(단계 사이 갤러리 없앰). 따로 열던 "추천 배치" 창(`combos.js` 팝업)을 없앴다. 직접 놓은 장 위에 적용하면 "직접 놓은 장 N개가 바뀌어요"로 먼저 묻는다. 들어가는 곳 이름은 "하우니에게 맡기기" / "직접 설계하기". | `planflow.js styleHeadHtml`, `wallrun.js`, `PUT /design/style`, `remodel.js` |

## 받아들임 기준 (요청서 3절)

| 기준 | 결과 | 근거 |
|---|---|---|
| "유럽풍으로 꾸며줘" → 사진 고르기 없이 주방+거실 2~3안 | 됨 | `test_europe_expands_to_three_substyles_each_with_its_own_photo` |
| 같은 말 두 번 → 같은 결과 | 됨 (같은 집·같은 답이면 저장한 안) | 같은 테스트, `test_same_sentence_same_reading` |
| 1인 → 4인이면 달라짐 | 됨 (식탁 좌석·기본 가전) | `test_people_count_changes_the_plan`, `test_kitchen_defaults_follow_people` |
| 15평 이하는 아일랜드 없음 + 근거 줄 | 됨 | `test_small_home_gets_no_island_and_an_evidence_line` |
| 덮어쓰기 전에 묻기 | 됨 (409 → 확인) | `test_applying_over_cabinets_you_placed_asks_first` |
| "디자인만 화이트 우드로" → 자리 그대로, 새 조합 카드 없음 | 됨 | `test_design_only_keeps_every_position_and_makes_no_new_plans`, 브라우저 |
| "4인용에 맞춰 식기세척기" → 이웃을 줄여 넣고, 목록 먼저, 되돌리기 한 번 | 됨 | `test_four_people_dishwasher_lists_changes_first_and_undoes_once` |
| 하우니·패널 머리 스타일이 같음 | 됨 | `test_style_chosen_in_the_panel_is_what_hauni_uses`, `test_photo_picked_in_the_panel_sets_the_shared_style`, 브라우저 |
| 목표 문장 → 주방+거실 | 됨 | `test_goal_sentence_gives_kitchen_and_living_plans`, 브라우저 |
| 스타일·예산 말에 "모델명을 말해 주세요" 없음 | 됨 | 같은 테스트, `test_design_sentence_during_kitchen_flow_is_not_a_model_pick` |
| 온보딩 답이 채워져 있고 가진 가전은 후보 아님 | 됨 | `test_onboarding_answers_are_used_not_asked_again`, `test_owned_appliance_is_not_counted`, `test_owned_outside_kitchen_slots_is_known_and_notes_are_not_left_out` |
| 1순위 후보가 막히지 않음 | 됨 | `test_first_candidates_make_a_case_that_is_not_blocked_by_old_furniture`, `test_blocked_or_unchecked_case_is_never_top` |
| 하우니와 패널 결과가 같음 | 됨 (같은 엔진·같은 적용 길) | `test_card_and_chat_pick_reach_the_same_state` |
| 로그아웃 '하우니로 시작' 숨김 또는 동작 | 숨김 | 브라우저 (`hauniStart.hidden`) |
| 예시에 침실·호텔 없음 | 됨 | grep, 브라우저 |
| 같은 가전에 "넣었어요"·"뺐어요" 함께 없음 | 됨 | `test_combo_note_never_says_put_and_dropped_for_one_appliance` |
| 700 px 높이에서 하우니 입력 칸 보임 | 됨 | 브라우저 1280×700 (입력 칸 아래 581 px, 창 아래 596 px) |

## 브라우저 점검 (2026-12-10, 로컬 1280×700)

샘플 집 "거실과 주방이 이어진 집"에서 온보딩(4인 이상, 가진 정수기, 주방·거실) → 하우니에 목표 문장 → 2안 →
미리 보기 → 적용(LG 가전 3개 · 3,899,000원) → "디자인만 화이트 우드로 바꿔 줘"(바뀌는 것 4가지) → 적용 → 되돌리기 한 번으로 마감 복원, 자리 그대로.
직접 설계하기 패널 머리 "스타일: 화이트 바꾸기". 이 점검에서 찾아 고친 것:

- 살 가전을 모를 때 4인 가구에도 식기세척기가 빠졌다 → 인원으로 기본 가전
- 가진 정수기를 "알고 있어요"에 적지 않았다 → 주방 칸 밖 가진 가전도 적음
- "넣지 못한 것"에 "살 주방 가전을 몰라 … 골랐어요" 같은 안내가 섞였다 → notes로 나눔
- 예전 코드가 저장한 안이 그대로 나왔다 → 저장 열쇠에 `DESIGN_V`
- 근거 줄이 두 번, 제목이 "화이트 · 화이트 …" → 한 번씩
- 미리 보기 줄 왼쪽이 평면도에 가렸다 → 평면도 오른쪽 가운데
- 쓴 되돌리기 칩을 또 누를 수 있었다(그 앞 적용까지 되돌아감) → 한 번만, 새 변경이 오면 예전 칩을 끔

## 리뷰에서 고친 것 (f830c44a)

코드 리뷰(ECC code-reviewer)가 짚은 것 중 코드를 끝까지 따라가 맞다고 본 것:

- 설계안·지금 것 고치기를 되돌려도 집 스타일과 '적용한 안' 표시가 남았다. 남은 표시 때문에 다음 말을 '지금 것 고치기'로 읽었다 → 되돌리기가 둘 다 돌린다.
- 되돌리기가 숨긴 가구 목록을 통째로 되돌려, 적용 뒤 따로 치운 가구가 다시 나왔다 → 그 작업이 숨기거나 꺼낸 것만 되돌린다.
- "식기세척기 넣어 줘, N원 안"이 이미 놓은 인덕션 값까지 예산에 더했다 → 식기세척기에만.
- 집 정보 '4인 이상'(정확한 수 없음)에 "5인"이면 집 정보가 그대로였다 → 5명을 적는다.
- "식탁 2 만들어 줘"를 예산 2만 원으로 읽었다 → '만들'은 돈이 아니다.
- 적용을 묻는 창이 떠 있는 사이 미리 보기가 닫히면 적용이 오류로 끝났다 → 고른 안을 먼저 잡아 둔다.

## 남은 것 · 알려진 한계

- 사진을 붙여 설계하는 길(2-A 마지막 줄)은 AI 키가 있어야 해서 자동 테스트가 없다. 사진 읽기에 실패하면 말로만 만든다.
- 거실은 TV 하부장(TV 벽)과 식탁 크기만 바꾼다. 소파 좌석 수는 근거에 계산만 하고 소파를 놓지는 않는다.
- 예산이 빠듯하면 추천 순서를 가장 덜 내려가는 조합을 고르는데, 그러다 인덕션이 포터블 모델("확인 필요")로 내려갈 수 있다.
- "내게 맞는 가전"(생활 이야기) 뒤 "이 가전으로 배치 추천 받기", 침실·서재, 공간 없는 사진은 예전 꾸미기 조합(`/combos`)을 그대로 쓴다.
- 하우니 주방 비교안은 집이 바뀐 뒤 미리 보기·적용하면 다시 계산하는데, 다시 계산한 배치 목록에서 예전 번호(layout)를 그대로 쓴다.
  `jaegon`에 있던 동작이라 이번에 바꾸지 않았다 (다시 계산했다는 안내는 나간다).
- LG 가전 탭 버튼 "선택한 가전으로 맞춤가구 설계"는 다른 팀원 컴포넌트라 제목만 "직접 설계하기"로 바꿨다. `redesign.css`의 `.combo-btn` 선택자는 이제 맞는 요소가 없다(해는 없음).

## 바뀐 API

- `POST /api/projects/{pid}/assist` 응답 `type`에 `design`·`edit`·`clarify`가 더해졌다 (`kitchen`·`combos`·`products`·`message`는 그대로).
- `POST /api/projects/{pid}/design/plans/{plan_id}/preview`·`/apply` (`confirm`), `POST /api/projects/{pid}/design/edit/apply` (`edit_id`, `ops`).
- `PUT /api/projects/{pid}/design/style`: `style`이나 `reference_id` 하나만 줘도 된다 (사진만 주면 그 사진 첫 스타일).
- 설계안 `plans[]`에 `notes`(안내)가 생겼고 `left_out`은 실제로 빠진 것만 담는다.
