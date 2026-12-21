"""영역을 정한 뒤 추천을 요청하면 질문 반복 없이 가전 선택 단계로 간다."""
import copy

import pytest

from core.hauni_draft import guided_question, read_design_turn


def kitchen_draft(**extra):
    return {"area_first": True, "zone_id": "k", "scope": "kitchen", "skus": [], "existing": 0,
            "zones": [{"zone_id": "k", "name": "kitchen", "purpose": "kitchen"}], **extra}


def test_guided_total_budget_accepts_formatted_won_without_a_unit():
    draft = kitchen_draft(zone_purpose="kitchen", guided_kitchen=True, guide_survey=True,
                          people_count=6, needs={"wanted": ["dishwasher", "refrigerator"]})
    assert guided_question(draft) == "budget"
    patch = read_design_turn("5,000,000", draft)["patch"]
    assert patch["needs"]["budget_krw"] == 5_000_000
    assert patch["needs"]["budget_scope"] == "total"
    assert patch["guide_budget_done"] is True
    assert guided_question({**draft, **patch}) is None


@pytest.mark.parametrize("prompt", ["새 가전을 추천해 줘", "새 가전 추가", "식기세척기 추천해 줘"])
def test_add_and_recommend_enter_product_selection_without_reasking(prompt):
    draft = kitchen_draft()
    before = copy.deepcopy(draft)
    got = read_design_turn(prompt, draft)
    assert got["patch"].get("recommend") is True
    assert got["patch"]["no_appliances"] is False
    assert got["ask"]["key"] == "appliance_selection"
    assert any(c.get("action") == "appliances" for c in got["ask"]["choices"])
    assert "어떤 가전을 쓰실래요" not in got["message"]
    assert "주방" in got["message"] and "kitchen" not in got["message"]
    assert not got["patch"].get("skus") and not got["patch"].get("zone_id")
    assert draft == before


def test_named_category_survives_reader_that_only_understood_recommend():
    got = read_design_turn("식기세척기 추천해 줘", kitchen_draft(), reader=lambda *args: {"recommend": True})
    assert got["patch"]["categories"] == ["dishwasher"]
    assert got["ask"]["key"] == "appliance_selection"


def test_selection_mode_is_an_answer_without_forcing_skus_or_household():
    got = read_design_turn("좋아", kitchen_draft(appliance_mode="recommend"))
    assert got["ask"]["key"] == "appliance_selection"
    assert not got["patch"].get("skus")


def test_keep_and_no_appliance_paths_still_skip_appliance_selection():
    for text in ("기존 가전을 유지할게요", "가전 없이 가구와 마감만 바꿀게요"):
        got = read_design_turn(text, kitchen_draft(appliance_mode="recommend"))
        assert got["patch"]["no_appliances"] is True
        assert got["ask"]["key"] not in ("appliances", "appliance_selection")


def test_request_does_not_remove_existing_or_already_selected_appliances():
    draft = kitchen_draft(existing=2, skus=["R", "R"], appliance_mode="keep")
    before = copy.deepcopy(draft)
    first = read_design_turn("새 가전을 추천해 줘", draft)
    assert first == read_design_turn("새 가전을 추천해 줘", draft)
    assert first["ask"]["key"] == "appliance_selection"
    assert not first["patch"].get("skus") and not first["patch"].get("existing")
    assert draft == before


@pytest.mark.parametrize("text", ["냉장고는 빼고 식기세척기 추천해 줘", "기존 냉장고는 유지하고 식기세척기 추천해 줘"])
def test_keep_or_excluded_category_is_not_reintroduced(text):
    for reader in (None, lambda *args: {"categories": ["dishwasher"], "recommend": True}):
        got = read_design_turn(text, kitchen_draft(), reader=reader)
        assert got["patch"]["categories"] == ["dishwasher"]
        assert "냉장고부터" not in got["message"]


def test_explicit_model_addition_does_not_restart_recommendation_selection():
    got = read_design_turn("DEE6BGE 추가해 줘", kitchen_draft(), reader=lambda *args: {"skus": ["DEE6BGE"]})
    assert got["patch"]["skus"] == ["DEE6BGE"]
    assert got["patch"]["no_appliances"] is False
    assert not got["patch"].get("recommend")
    assert got["ask"]["key"] not in ("appliances", "appliance_selection")


def test_keep_wine_fridge_does_not_cancel_regular_fridge_recommendation():
    text = "냉장고는 새로 추천해 주고 와인냉장고는 그대로 둘게"
    for reader in (None, lambda *args: {"categories": ["refrigerator"], "recommend": True}):
        got = read_design_turn(text, kitchen_draft(), reader=reader)
        assert got["patch"]["categories"] == ["refrigerator"]
        assert got["ask"]["key"] == "appliance_selection"

def test_household_and_purchase_list_open_recommendations_in_spoken_order():
    got = read_design_turn("2인가구고 냉장고, 인덕션, 식기세척기 구매할 예정이야", kitchen_draft())
    p = got["patch"]
    assert p["people_count"] == 2
    assert p["needs"]["wanted"] == ["refrigerator", "cooktop", "dishwasher"]
    assert p["categories"] == ["refrigerator", "cooktop", "dishwasher"]
    assert p.get("recommend") is True and not p.get("skus")
    assert got["ask"]["key"] == "appliance_selection"
    assert "냉장고·인덕션·전기레인지·식기세척기" in got["message"]
    assert "가구원 2명" in got["message"]


def test_follow_up_turns_replace_needs_only_where_said():
    d = kitchen_draft()
    first = read_design_turn("네 식구고 식기세척기랑 냉장고를 살 거야", d)["patch"]
    second = read_design_turn("냉장고는 그냥 쓰고 인덕션부터 볼래", kitchen_draft(needs=first["needs"]))["patch"]
    assert second["needs"]["wanted"] == ["cooktop", "dishwasher"]
    assert "people_count" not in second
    third = read_design_turn("아, 다섯 명이야", kitchen_draft(needs=second["needs"]))["patch"]
    assert third["people_count"] == 5
    assert "needs" not in third and "categories" not in third  # 인원만 바뀌고 품목 목록은 그대로 둔다


def test_reader_people_count_is_used_only_when_rules_found_none():
    got = read_design_turn("우리 가족은 여섯이야", kitchen_draft(), reader=lambda *a: {"people_count": 6})
    assert got["patch"]["people_count"] == 6
    got = read_design_turn("4인 가구예요", kitchen_draft(), reader=lambda *a: {"people_count": 3})
    assert got["patch"]["people_count"] == 4
