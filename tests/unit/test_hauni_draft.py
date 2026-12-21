"""하우니와 설계하기: 한 마디 → 설계 초안 조건(patch) + 다음에 물을 것 하나 (core/hauni_draft.py).

- 말에서 읽는 것은 조건뿐이다. 모델 찾기·배치·판정·가격은 기존 코드가 한다.
- 이미 아는 것은 다시 묻지 않고, 한 번에 하나만 묻는다 (공간 → 가전 → 공사 범위 → 수납·동선 → 색·마감).
- '나중에'로 넘긴 것은 다시 묻지 않는다. 설비를 옮긴다고 가정하지 않는다.
"""
from core.hauni_draft import read_design_turn, read_patch, wants_design_mode
import pytest


def test_space_words_set_the_scope():
    assert read_design_turn("주방 전체 설계해 줘")["patch"]["scope"] == "kitchen"
    assert read_design_turn("냉장고 있는 벽 한 면만 꾸며 줘")["patch"]["scope"] == "wall"
    assert read_design_turn("이 벽만 해 줘")["patch"]["scope"] == "wall"


def test_appliances_said_before_the_space_are_kept_as_categories():
    out = read_design_turn("식기세척기랑 냉장고 넣고 싶어")
    assert out["patch"]["categories"] == ["dishwasher", "refrigerator"]
    assert "scope" not in out["patch"]
    assert out["ask"]["key"] == "scope"  # 공간부터 묻는다 (가전은 기억해 둔다)


def test_all_catalog_categories_are_available_without_claiming_auto_layout():
    assert read_design_turn("세탁기랑 인덕션")["patch"]["categories"] == ["washer", "cooktop"]


def test_construction_scope_never_assumes_moving_utilities():
    assert read_design_turn("기존 설비 그대로 쓸게요")["patch"]["construction"] == "keep"
    assert read_design_turn("가구만 바꾸고 싶어")["patch"]["construction"] == "furniture"
    assert read_design_turn("급배수랑 전기 옮기는 것도 검토해 줘")["patch"]["construction"] == "utilities"
    assert "construction" not in read_design_turn("주방 전체 설계해 줘")["patch"]


@pytest.mark.parametrize("answer, scope", [
    ("기존 설비 그대로", "keep"),
    ("가구만 바꿔 줘", "furniture"),
    ("전기 급배수 변경 검토", "utilities"),
])
def test_guided_construction_answer_keeps_four_appliances_and_moves_to_finishes(answer, scope):
    zone = {"zone_id": "k1", "purpose": "kitchen", "name": "우리 주방"}
    draft = {"area_first": True, "guided_kitchen": True, "furniture_review_started": True,
             "zone_id": "k1", "zone_purpose": "kitchen", "zones": [zone], "scope": "kitchen",
             "skus": ["S836MDS002", "ML39BW", "BEI3HRBLE", "DUB61TBE"], "asked": "construction"}
    turn = read_design_turn(answer, draft)
    assert turn["patch"] == {"construction": scope}
    assert turn["ask"]["key"] == "finish_profiles"
    unanswered = read_design_turn("미리보기 만들어 줘", draft)
    assert unanswered["patch"] == {}
    assert unanswered["ask"]["key"] == "construction"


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


def area_draft(purpose, **kw):
    return {"area_first": True, "zone_id": "selected", "zone_purpose": purpose,
            "zones": [{"zone_id": "selected", "name": "선택 영역", "purpose": purpose}], **kw}


@pytest.mark.parametrize("said", ["식기세척기를 새로 추가할게", "인덕션 모델 추천해 줘", "모델 추천해 줘"])
def test_area_kitchen_explicit_appliance_addition_clears_furniture_only_choice(said):
    d = area_draft("kitchen", scope="kitchen", no_appliances=True)
    assert read_design_turn(said, d)["patch"]["no_appliances"] is False
    # Asking about an existing model without a new selection is not an add.
    assert "no_appliances" not in read_design_turn("기존 식기세척기는 유지할게", d)["patch"]


@pytest.mark.parametrize("said,want", [
    ("소파는 유지하고 TV장을 추가할래", ["tv_storage"]),
    ("TV장은 유지하고 소파를 추가할래", ["sofa"]),
    ("소파와 TV장은 그대로 유지할래", []),
])
def test_area_living_kept_furniture_is_not_an_add_or_replacement_interest(said, want):
    out = read_design_turn(said, area_draft("living"))
    assert out["patch"]["interests"] == want
    assert "유지" in out["message"]


def test_area_keep_only_removes_that_interest_and_retains_other_requested_changes():
    out = read_design_turn("소파는 그대로 유지할게", area_draft("living", interests=["sofa", "tv_storage"]))
    assert out["patch"]["interests"] == ["tv_storage"]


@pytest.mark.parametrize("said", ["기존 가전을 유지할게요", "현재 가전은 그대로 쓸게요", "놓인 가전은 유지하고 가구만 바꿀래"])
def test_area_existing_appliances_keep_is_a_completed_choice(said):
    d = area_draft("kitchen", scope="kitchen", no_appliances=False, existing=0, asked="appliances")
    out = read_design_turn(said, d)
    assert out["patch"]["keep_existing"] is True
    assert out["patch"]["no_appliances"] is True
    assert out["ask"]["key"] not in ("appliances", "construction")


def test_area_keeps_existing_appliances_and_can_add_a_new_one_in_the_same_sentence():
    d = area_draft("kitchen", scope="kitchen", no_appliances=True)
    out = read_design_turn("기존 가전은 유지하고 새 식기세척기를 추가할게", d)
    assert out["patch"]["keep_existing"] is True
    assert out["patch"]["no_appliances"] is False
    assert out["patch"]["categories"] == ["dishwasher"]
    legacy = read_design_turn("기존 가전을 유지할게요", {"scope": "kitchen"})
    assert "keep_existing" not in legacy["patch"] and "no_appliances" not in legacy["patch"]


@pytest.mark.parametrize("purpose", ["dining", "dressroom", "utility", "bathroom", "other"])
def test_area_other_raw_purposes_receive_generic_manual_questions(purpose):
    out = read_design_turn("좋아", area_draft(purpose, scope="space"))
    assert out["ask"]["key"] == "interests"
    text = str(out["ask"])
    assert "가구" in text or "수납" in text
    assert all(word not in text for word in ("냉장고", "싱크", "급배수", "침대", "책상", "옷장"))


def test_area_dining_is_not_a_kitchen_alias_and_its_raw_purpose_is_preserved():
    d = {"area_first": True, "zones": [{"zone_id": "dining_only", "name": "식사 자리", "purpose": "dining"}]}
    out = read_design_turn("주방을 꾸며줘", d)
    assert not out["patch"].get("zone_id") and out["ask"]["key"] == "zone"
    named = read_design_turn("식사 자리를 꾸며줘", d)
    assert named["patch"]["zone_id"] == "dining_only"
    assert named["patch"]["zone_purpose"] == "dining"
    assert named["patch"].get("scope") != "kitchen"


@pytest.mark.parametrize("purpose", ["bedroom", "room", "study"])
def test_only_the_supported_room_purposes_get_room_manual_choices(purpose):
    out = read_design_turn("좋아", area_draft(purpose, scope="space"))
    assert out["ask"]["key"] == "interests" and "침대" in str(out["ask"])


def _spy_reader(calls):
    def reader(text, asked):
        calls.append(text)
        return read_patch(text)
    return reader


@pytest.mark.parametrize("purpose", ["kitchen", "living", "bedroom", "dining"])
def test_area_buttons_do_not_call_the_sentence_reader(purpose):
    # 영역 흐름의 버튼 문구는 뜻이 정해져 있다. 누를 때마다 LLM을 부르면 느리고 돈이 든다.
    zone = {"zone_id": "z_001", "name": "선택 영역", "purpose": purpose}
    first = read_design_turn("", {"area_first": True, "zones": [zone]})
    says = [c["say"] for c in first["ask"]["choices"]]
    draft = area_draft(purpose)
    for _ in range(4):  # 영역 → 가전·관심 → 먼저 볼 것 → 색·마감
        turn = read_design_turn("", draft)
        if not turn["ask"]:
            break
        says += [c["say"] for c in turn["ask"]["choices"]]
        draft = {**draft, **read_design_turn(turn["ask"]["choices"][0]["say"], {**draft, "asked": turn["ask"]["key"]})["patch"]}
    assert len(says) >= 4
    calls = []
    for say in says:
        read_design_turn(say, area_draft(purpose), reader=_spy_reader(calls))
    assert calls == []


def test_area_typed_sentence_goes_to_the_sentence_reader():
    calls = []
    out = read_design_turn("요리할 때 덜 움직였으면 해요", area_draft("kitchen", no_appliances=True), reader=_spy_reader(calls))
    assert calls == ["요리할 때 덜 움직였으면 해요"]
    assert out["patch"].get("zone_id") is None or out["patch"]["zone_id"] == "selected"


def test_only_specific_wall_requests_require_picking_a_wall():
    zone = {"zone_id": "k", "name": "주방", "purpose": "kitchen"}
    draft = {"area_first": True, "zone_id": "k", "zone_purpose": "kitchen", "scope": "kitchen", "zones": [zone]}
    for text in ("냉장고장과 상부장 넣어 줘", "벽면 수납장도 넣어 줘"):
        assert not read_design_turn(text, draft)["patch"].get("needs_wall")
    for text in ("이 벽에 냉장고장 짜 줘", "오른쪽 벽에 인덕션 놓아 줘", "벽 2번으로 바꿔 줘"):
        assert read_design_turn(text, draft)["patch"]["needs_wall"] is True


def test_specific_wall_request_survives_active_appliance_survey():
    zone = {"zone_id": "k", "name": "주방", "purpose": "kitchen"}
    draft = {"area_first": True, "guide_survey": True, "people_count": 4, "zone_id": "k",
             "zone_purpose": "kitchen", "scope": "kitchen", "zones": [zone]}
    patch = read_design_turn("오른쪽 벽에 인덕션 놓아 줘", draft)["patch"]
    assert patch["needs_wall"] is True
    assert patch["needs"]["wanted"] == ["cooktop"]



def test_guided_kitchen_defaults_to_engine_order_and_only_applies_requested_priority():
    draft = {"area_first": True, "guided_kitchen": True, "scope": "kitchen", "zone_id": "k1",
             "zones": [{"zone_id": "k1", "purpose": "kitchen", "name": "주방"}],
             "skus": ["DUB61TBE"], "appliance_mode": "manual"}
    incidental = read_design_turn("수납장은 지금 그대로 둘게요", draft, reader=lambda *_: {"priority": "storage"})
    assert "priority" not in incidental["patch"]
    assert (incidental["ask"] or {}).get("key") != "priority"
    assert read_design_turn("수납을 우선해 줘", draft)["patch"]["priority"] == "storage"
    assert read_design_turn("동선을 넓게 해 줘", draft)["patch"]["priority"] == "flow"



def test_area_first_design_waits_for_a_3d_pick_for_start_and_switch():
    zones = [{"zone_id": "k1", "name": "주방", "purpose": "kitchen"},
             {"zone_id": "l1", "name": "거실", "purpose": "living"}]
    draft = {"area_first": True, "zone_picker_3d": True, "zones": zones}
    for text, current in [("주방을 꾸며 줘", {}), ("거실로 바꿔 줘", {"zone_id": "k1"})]:
        result = read_design_turn(text, {**draft, **current})
        assert result["patch"] == {}
        assert result["ask"]["key"] == "zone"
        assert result["ask"]["choices"] == []
        assert "3D" in result["message"]
