"""하우니와 설계하기: 한 마디 → 설계 초안 조건(patch) + 다음에 물을 것 하나 (core/hauni_draft.py).

- 말에서 읽는 것은 조건뿐이다. 모델 찾기·배치·판정·가격은 기존 코드가 한다.
- 이미 아는 것은 다시 묻지 않고, 한 번에 하나만 묻는다 (공간 → 가전 → 공사 범위 → 수납·동선 → 색·마감).
- '나중에'로 넘긴 것은 다시 묻지 않는다. 설비를 옮긴다고 가정하지 않는다.
"""
from core.hauni_draft import read_design_turn, read_patch, wants_design_mode


def test_space_words_set_the_scope():
    assert read_design_turn("주방 전체 설계해 줘")["patch"]["scope"] == "kitchen"
    assert read_design_turn("냉장고 있는 벽 한 면만 꾸며 줘")["patch"]["scope"] == "wall"
    assert read_design_turn("이 벽만 해 줘")["patch"]["scope"] == "wall"


def test_appliances_said_before_the_space_are_kept_as_categories():
    out = read_design_turn("식기세척기랑 냉장고 넣고 싶어")
    assert out["patch"]["categories"] == ["dishwasher", "refrigerator"]
    assert "scope" not in out["patch"]
    assert out["ask"]["key"] == "scope"  # 공간부터 묻는다 (가전은 기억해 둔다)


def test_only_builtin_kitchen_categories_are_taken():
    assert read_design_turn("세탁기랑 인덕션")["patch"]["categories"] == ["cooktop"]


def test_construction_scope_never_assumes_moving_utilities():
    assert read_design_turn("기존 설비 그대로 쓸게요")["patch"]["construction"] == "keep"
    assert read_design_turn("가구만 바꾸고 싶어")["patch"]["construction"] == "furniture"
    assert read_design_turn("급배수랑 전기 옮기는 것도 검토해 줘")["patch"]["construction"] == "utilities"
    assert "construction" not in read_design_turn("주방 전체 설계해 줘")["patch"]


def test_priority_finish_budget_and_actions():
    p = read_design_turn("수납이 제일 중요하고 화이트 톤에 예산 500만 원")["patch"]
    assert p["priority"] == "storage" and "화이트" in p["finish"] and p["budget_krw"] == 5_000_000
    assert read_design_turn("동선 편한 게 좋아")["patch"]["priority"] == "flow"
    assert read_design_turn("미리보기 만들어 줘")["patch"]["preview"] is True
    assert read_design_turn("우리 집에 맞는 가전 추천해 줘")["patch"]["recommend"] is True
    assert read_design_turn("처음부터 다시 설계할래")["patch"]["reset"] is True


def test_named_model_goes_in_as_a_sku():
    assert read_design_turn("DUB61TBE로 할게")["patch"]["skus"] == ["DUB61TBE"]


def test_asks_one_thing_at_a_time_and_not_what_is_known():
    d = {"scope": "kitchen", "skus": [], "existing": 0, "categories": []}
    assert read_design_turn("좋아", d)["ask"]["key"] == "appliances"
    d["skus"] = ["DUB61TBE"]
    assert read_design_turn("좋아", d)["ask"]["key"] == "construction"
    d["construction"] = "keep"
    assert read_design_turn("좋아", d)["ask"]["key"] == "priority"
    d["priority"] = "flow"
    ask = read_design_turn("좋아", d)["ask"]
    assert ask["key"] == "finish" and len(ask["choices"]) >= 2
    d["finish"] = ["화이트"]
    assert read_design_turn("좋아", d)["ask"] is None  # 다 알면 묻지 않고 미리보기를 권한다


def test_existing_appliances_count_as_chosen():
    d = {"scope": "wall", "skus": [], "existing": 1, "categories": []}
    assert read_design_turn("좋아", d)["ask"]["key"] == "construction"


def test_later_skips_the_question_that_was_asked():
    d = {"scope": "kitchen", "skus": ["DUB61TBE"], "existing": 0, "construction": "keep", "asked": "priority"}
    out = read_design_turn("나중에 확인할게요", d)
    assert out["patch"]["skipped"] == ["priority"]
    assert out["ask"]["key"] == "finish"
    d["skipped"] = ["priority", "finish"]
    assert read_design_turn("좋아", d)["ask"] is None


def test_what_is_answered_this_turn_is_not_asked_again():
    d = {"scope": "kitchen", "skus": ["DUB61TBE"], "existing": 0}
    assert read_design_turn("가구 변경만 할게요", d)["ask"]["key"] == "priority"


def test_message_says_what_changed_in_plain_words():
    msg = read_design_turn("주방 전체에 냉장고랑 식기세척기 넣어 줘")["message"]
    assert "주방 전체" in msg and "냉장고" in msg and "식기세척기" in msg


def test_design_mode_phrases():
    assert wants_design_mode("빌트인 주방 설계해줘")
    assert wants_design_mode("하우니와 설계하기")
    assert wants_design_mode("부엌 설계 좀 해 줄래?")
    assert not wants_design_mode("냉장고 추천해 줘")
    assert not wants_design_mode("화이트 톤으로 주방 꾸며 줘")


def test_not_wanting_utility_work_is_not_read_as_moving_utilities():
    # LLM이 한도에 걸리면 규칙으로 읽는다. 공사를 하기 싫다는 말을 '설비 변경 검토'로 적으면 안 된다
    for said in ("전기 공사는 하기 싫어요", "배관 공사는 안 할래요", "콘센트 옮기는 건 하지 않을게요"):
        assert read_patch(said).get("construction") == "keep", said
    assert read_patch("콘센트 위치 바꾸는 것도 검토해 주세요")["construction"] == "utilities"
