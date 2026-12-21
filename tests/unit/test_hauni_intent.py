"""하우니에게 한 말의 의도 읽기 (docs/hauni-flow/PLAN.md P0-1·P0-5).

단어 하나(냉장고·비교)로 '모델 고르기'로 보내지 않는다. 스타일·예산·공간이 섞이면 설계 요청,
'지금 만든 것에서 ~만 바꿔'는 지금 것 고치기. 규칙만 쓰므로 같은 말은 늘 같은 결과다.
"""
from core.hauni_intent import read_request


def test_design_sentence_during_kitchen_flow_is_not_a_model_pick():
    r = read_request("화이트 톤 모던한 주방과 거실로 꾸며줘, 가전은 냉장고랑 식기세척기, 500만 원 안", kitchen_active=True)
    assert r.intent == "design_request"
    assert r.spaces == ["kitchen", "living"]
    assert r.budget_krw == 5_000_000
    assert r.categories == ["refrigerator", "dishwasher"]
    assert "화이트" in r.style_words and "모던" in r.style_words


def test_bare_appliance_talk_during_kitchen_flow_is_a_model_pick():
    assert read_request("냉장고랑 식기세척기", kitchen_active=True).intent == "pick_model"
    assert read_request("냉장고는 G646GBB341로 할래", kitchen_active=True).intent == "pick_model"
    assert read_request("식기세척기 두 대로", kitchen_active=True).intent == "pick_model"
    assert read_request("이걸로 비교해 줘", kitchen_active=True).intent == "pick_model"


def test_appliance_talk_outside_kitchen_flow_is_not_a_model_pick():
    assert read_request("냉장고랑 식기세척기").intent != "pick_model"


def test_kitchen_and_living_both_kept():
    r = read_request("화이트 톤 모던한 주방과 거실로 꾸며줘, 500만 원 안")
    assert r.intent == "design_request"
    assert r.spaces == ["kitchen", "living"]
    assert read_request("거실이랑 부엌 꾸며 줘").spaces == ["living", "kitchen"]


def test_style_only_is_a_design_request_without_spaces():
    r = read_request("유럽풍으로 꾸며줘")
    assert r.intent == "design_request"
    assert r.spaces == []           # 공간을 안 말하면 집(온보딩)에서 고른 공간을 쓴다
    assert r.style_words == ["유럽풍"]


def test_edit_current_keeps_what_was_made():
    r = read_request("내가 지금까지 만든 거에서 디자인만 화이트 우드로 바꿔 주고, 4인용에 맞춰서 식기세척기 넣어 줘",
                     has_design=True)
    assert r.intent == "edit_current"
    assert r.people_count == 4
    assert r.categories == ["dishwasher"]
    assert "화이트" in r.style_words and "우드" in r.style_words
    assert read_request("지금 배치는 유지하고 바닥만 헤링본으로", has_design=True).intent == "edit_current"


def test_edit_words_without_a_design_are_a_new_design():
    assert read_request("디자인만 화이트 우드로 바꿔 줘", has_design=False).intent == "design_request"


def test_ambiguous_change_on_an_existing_design_asks_first():
    assert read_request("식기세척기 넣어 줘", has_design=True).intent == "clarify"


def test_product_question_stays_a_question():
    r = read_request("600리터 넘는 냉장고")
    assert r.intent == "other"
    assert r.categories == ["refrigerator"]


def test_product_attributes_do_not_start_a_room_design():
    for prompt in ("300만 원 이하 냉장고 보여 줘", "베이지색 김치냉장고 있어?", "김냉 베이지로",
                   "800L 이상 화이트 냉장고", "주방에 둘 냉장고 300만 원 이하로 찾아 줘", "베이지 톤 김치냉장고"):
        assert read_request(prompt).intent == "other", prompt
    assert read_request("화이트 냉장고를 넣어서 주방을 꾸며 줘").intent == "design_request"
    assert read_request("냉장고 포함 주방 배치 추천해 줘").intent == "design_request"
    assert read_request("거실과 주방을 300만 원 안으로 꾸며 줘").intent == "design_request"


def test_explicit_current_color_edit_stays_in_existing_design():
    for prompt in ("현재 냉장고 색만 화이트로", "냉장고 색만 화이트로"):
        assert read_request(prompt, has_design=True).intent == "edit_current", prompt
    for prompt in ("베이지 냉장고 추천해 줘", "300만 원 이하 냉장고 보여 줘"):
        assert read_request(prompt, has_design=True).intent == "other", prompt


def test_people_and_budget_forms():
    assert read_request("4인 가족 주방, 300만원").people_count == 4
    assert read_request("4인 가족 주방, 300만원").budget_krw == 3_000_000
    assert read_request("혼자 사는 집 주방").people_count == 1
    assert read_request("1,200만 원 안으로 주방").budget_krw == 12_000_000
    assert read_request("주방 꾸며 줘").budget_krw is None
    assert read_request("식탁 2 만들어 줘").budget_krw is None   # '만들어'의 '만'은 돈이 아니다


def test_same_sentence_same_reading():
    t = "유럽풍으로 주방이랑 거실 꾸며줘, 700만 원"
    assert read_request(t) == read_request(t)


# ---- 포인터로 고른 벽·영역 + '주방 꾸며 줘' (지예 12-22) ----
import pytest  # noqa: E402
from core.hauni_intent import read_space  # noqa: E402


@pytest.mark.parametrize("text,clear,fill", [
    ("해당 벽을 포함해서 주방 꾸미고 싶어. 현재 배치되어 있는 오브젝트는 제거하고 모두 너의 추천대로 배치해줘", True, True),
    ("이 벽으로 주방 꾸며 줘", False, False),
    ("여기에 주방 만들어 줘. 있는 가구는 다 치우고", True, False),
    ("주방 새로 설계해 줘, 알아서 해", False, True),
    ("이 벽 포함해서 부엌 리모델링 해 줘 가전까지 다 넣어서", False, True),
])
def test_read_space_kitchen(text, clear, fill):
    got = read_space(text)
    assert got is not None and got["space"] == "kitchen"
    assert (got["clear"], got["fill"]) == (clear, fill)


@pytest.mark.parametrize("text", ["이 벽에 맞춤장 설계해 줘", "이거 지워 줘", "벽지 바꿔 줘", "주방 벽 쪽으로 30cm 옮겨 줘",
                                  "냉장고 넣어 줘"])
def test_read_space_ignores_other_asks(text):
    assert read_space(text) is None


def test_read_space_keeps_style_words():
    assert read_space("화이트 톤으로 주방 꾸며 줘")["style_words"] == ["화이트"]
