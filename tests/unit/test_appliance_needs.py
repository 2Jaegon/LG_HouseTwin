"""하우니 대화에서 가전 구매 조건 읽기 (core/appliance_needs.py). 예문 분기가 아니라 말의 구조로 읽는지 본다."""
import pytest

from core.appliance_needs import merge_needs, read_needs


@pytest.mark.parametrize("text,count", [
    ("4인 가구예요", 4),
    ("넷이 살아요", 4),
    ("저희 부부랑 아이 둘이에요", 4),
    ("네 식구고 식기세척기랑 냉장고를 살 거야", 4),
    ("2인가구고 냉장고, 인덕션, 식기세척기 구매할 예정이야", 2),
    ("아, 다섯 명이야", 5),
    ("혼자 살아요", 1),
    ("셋이서 지내요", 3),
    ("남편이랑 둘이 살고 아이 한 명 있어요", 3),
    ("부모님이랑 저까지 세 명이요", 3),
    ("아내와 저, 그리고 딸 하나", 3),
])
def test_household_count_from_different_wordings(text, count):
    assert read_needs(text)["people_count"] == count


@pytest.mark.parametrize("text", [
    "4구 인덕션이 좋아요",
    "2인용 식탁도 놓을 거예요",
    "14인용 식기세척기 보여줘",
    "냄비를 세 개 같이 써",
    "냉장고는 4도어로",
    "식탁에 4명 앉을 수 있게",
])
def test_product_specs_are_not_household(text):
    assert read_needs(text).get("people_count") is None


def test_buy_order_follows_the_sentence():
    got = read_needs("2인가구고 냉장고, 인덕션, 식기세척기 구매할 예정이야")
    assert got["buy"] == ["refrigerator", "cooktop", "dishwasher"]
    assert got["drop"] == []


def test_owned_items_are_not_bought_and_kimchi_is_separate():
    got = read_needs("냉장고는 있고 인덕션이랑 식기세척기를 살래")
    assert got["buy"] == ["cooktop", "dishwasher"]
    assert got["drop"] == ["refrigerator"]
    assert "kimchi_refrigerator" not in got["buy"]


def test_no_longer_needed_wording_is_not_a_purchase():
    got = read_needs("배관은 건드리기 싫고, 냉장고는 됐고 식세기만")
    assert got["buy"] == ["dishwasher"] and got["drop"] == ["refrigerator"]
    assert read_needs("냉장고는 새로 추천해 주고 와인냉장고는 그대로 둘게")["buy"] == ["refrigerator"]


def test_keep_and_focus_in_one_sentence():
    got = read_needs("냉장고는 그냥 쓰고 인덕션부터 볼래")
    assert got["drop"] == ["refrigerator"]
    assert got["buy"] == ["cooktop"]
    assert got["focus"] == "cooktop"


@pytest.mark.parametrize("text,scope", [
    ("냉장고랑 인덕션 각각 100만 원 안으로", "each"),
    ("냉장고랑 인덕션 합쳐서 300만 원", "total"),
    ("냉장고랑 인덕션 100만 원 안으로", None),
])
def test_budget_and_its_scope(text, scope):
    got = read_needs(text)
    assert got["budget_krw"] in (1_000_000, 3_000_000)
    assert got.get("budget_scope") == scope


def test_sort_and_habits_become_product_preferences():
    got = read_needs("인덕션은 저렴한 순으로 보여줘. 냄비를 세 개 같이 써")
    assert got["sort"] == "price_asc"
    assert got["prefs"]["burners_min"] == 3
    assert read_needs("4구 인덕션")["prefs"]["burners"] == 4
    assert read_needs("12인용 식기세척기")["prefs"]["place_settings"] == 12
    assert read_needs("냉장고는 대용량으로")["prefs"]["capacity"] == "large"
    assert read_needs("화이트 냉장고")["prefs"]["color"] == "화이트"


def test_follow_up_turns_change_only_what_was_said():
    s = merge_needs({}, read_needs("네 식구고 식기세척기랑 냉장고를 살 거야"))
    assert s["wanted"] == ["dishwasher", "refrigerator"]
    s = merge_needs(s, read_needs("냉장고는 그냥 쓰고 인덕션부터 볼래"))
    assert s["wanted"] == ["cooktop", "dishwasher"]
    assert s["owned"] == ["refrigerator"]
    s = merge_needs(s, read_needs("아, 다섯 명이야"))
    assert s["wanted"] == ["cooktop", "dishwasher"]
    s = merge_needs(s, read_needs("냉장고도 같이 볼래"))
    assert s["wanted"] == ["cooktop", "dishwasher", "refrigerator"]
    assert s["owned"] == []
    s = merge_needs(s, read_needs("100만 원 안으로"))
    assert s["budget_krw"] == 1_000_000 and s["budget_scope"] is None
    s = merge_needs(s, read_needs("품목마다 그 금액이야"))
    assert s["budget_krw"] == 1_000_000 and s["budget_scope"] == "each"


def test_same_meaning_same_conditions():
    a = read_needs("저희 부부랑 아이 둘이에요. 식기세척기랑 인덕션 사려고요")
    b = read_needs("4인 가구인데 식기세척기, 인덕션 구매할 거예요")
    assert (a["people_count"], a["buy"]) == (b["people_count"], b["buy"])


def test_restating_the_whole_list_replaces_the_old_order():
    """새로 고친 뒤 이어진 설계에서 품목을 다시 다 말하면 그 순서가 새 목록이다. '도·같이·추가'면 덧붙인다."""
    old = merge_needs({}, read_needs("2인가구고 냉장고, 인덕션, 식기세척기 구매할 예정이야"))
    s = merge_needs(old, read_needs("네 식구고 식기세척기랑 냉장고를 살 거야"))
    assert s["wanted"] == ["dishwasher", "refrigerator"]
    s = merge_needs(old, read_needs("식기세척기랑 김치냉장고도 같이 볼래"))
    assert s["wanted"] == ["refrigerator", "cooktop", "dishwasher", "kimchi_refrigerator"]
    s = merge_needs(old, read_needs("인덕션은 3구로 보여줘"))
    assert s["wanted"] == ["refrigerator", "cooktop", "dishwasher"]


def test_budget_said_about_one_item_is_that_items_cap():
    s = merge_needs({}, read_needs("냉장고랑 인덕션, 식기세척기 볼래"))
    s = merge_needs(s, read_needs("식기세척기는 50만 원 안에서 보여줘"))
    assert s["wanted"] == ["refrigerator", "cooktop", "dishwasher"]
    assert s["caps"] == {"dishwasher": 500_000} and s["budget_krw"] is None
    s = merge_needs(s, read_needs("인덕션은 30만 원 이하로"))
    assert s["caps"] == {"dishwasher": 500_000, "cooktop": 300_000}
    s = merge_needs(s, read_needs("전체 예산은 합쳐서 500만 원이야"))
    assert s["budget_krw"] == 5_000_000 and s["budget_scope"] == "total" and len(s["caps"]) == 2


def test_exact_cooktop_lookup_does_not_inherit_previous_heating_type():
    initial = merge_needs(None, read_needs("인덕션 추천해 줘"))
    assert initial["prefs"]["cooktop_kind"] == "induction"
    exact = merge_needs(initial, {"buy": ["cooktop"], "query": "BEY3SRBLE"})
    assert exact["wanted"] == ["cooktop"] and exact["query"] == "BEY3SRBLE"
    assert "cooktop_kind" not in exact["prefs"]
    updated = merge_needs(initial, read_needs("전체 예산 500만 원"))
    assert updated["prefs"]["cooktop_kind"] == "induction"
    generic = merge_needs(initial, read_needs("전기레인지 보여줘"))
    assert generic["prefs"]["cooktop_kind"] == "electric_range"
