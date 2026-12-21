"""가구 요청 읽기 (docs/hauni-furniture-style/PLAN.md 2장): 색만 / 가구까지 / 소파만 / 소파는 그대로 / ○○풍으로 꾸며.

규칙으로만 읽는다 (LLM 없음). 기존 주방 사진 흐름이 받던 말(색·마감만, 나머지 가구 유지)은 가구 요청이 아니다.
"""
import pytest

from recommender.furniture_request import read


@pytest.mark.parametrize("text", [
    "색만 바꿔줘",
    "사진처럼 색만 바꿔 줘",
    "이 사진 느낌으로 색상만 맞춰줘",
    "상부장과 하부장, 아일랜드는 위치랑 치수를 그대로 두고 도어와 상판, 측판의 색이랑 재질만 입혀줘.",
    "냉장고만 놔두고 식기세척기는 없앨 거야. 나머지 가구는 다 유지해 주고 사진과 같이 분위기만 바꿔 줘.",
])
def test_finish_only_keeps_every_model(text):
    r = read(text)
    assert r["scope"] == "finish"
    assert not r["furniture"]


def test_furniture_too_replaces_and_may_rearrange():
    r = read("가구까지 이 느낌으로 바꿔줘")
    assert r["scope"] == "furnish" and r["furniture"]
    assert r["only"] == [] and r["keep"] == [] and r["rearrange"]


def test_sofa_only_replaces_only_the_sofa_in_place():
    r = read("소파만 바꿔줘")
    assert r["scope"] == "furnish" and r["furniture"]
    assert r["only"] == ["sofa"] and not r["rearrange"]


def test_keep_words_win_over_the_photo():
    r = read("소파는 그대로 두고 이 사진 분위기로 가구 바꿔줘")
    assert r["keep"] == ["sofa"] and r["furniture"] and r["only"] == []
    r = read("TV장은 유지하고 소파랑 테이블을 바꿔줘")
    assert r["keep"] == ["tv_console"] and set(r["only"]) == {"sofa", "table"}


def test_category_words():
    assert read("1인 소파만 바꿔 줘")["only"] == ["armchair"]
    assert read("커피 테이블만 바꿔 줘")["only"] == ["coffee_table"]
    assert read("식탁이랑 의자 바꿔 줘")["only"] == ["dining_table", "chair"]
    assert read("티비장만 교체해줘")["only"] == ["tv_console"]
    assert read("사이드보드만 골라줘")["only"] == ["storage"]


def test_style_decorating_reads_style_axes():
    r = read("유럽풍으로 꾸며줘")
    assert r["decorate"] and not r["furniture"] and r["scope"] == "furnish"
    assert r["style"]["axes"] == ["french_classic", "nordic", "mediterranean"] and r["style"]["spread"]
    assert read("북유럽풍으로 꾸며줘")["style"]["axes"] == ["nordic"]
    assert read("클래식 유럽풍으로 꾸며줘")["style"]["axes"] == ["french_classic"]
    assert read("이 분위기에 맞게 꾸며줘")["decorate"]


def test_unclear_photo_request_is_left_to_ask():
    r = read("사진처럼 바꿔줘")
    assert r["scope"] is None and not r["furniture"] and not r["decorate"]


def test_plain_appliance_or_question_is_not_furniture():
    for text in ["냉장고 추천해줘", "식기세척기 넣어줘", "이 집에 맞는 TV 보여줘", "좋아"]:
        r = read(text)
        assert not r["furniture"] and not r["decorate"], text


@pytest.mark.parametrize("text", [
    "소파 옆에 공기청정기 놓아 줘",
    "TV장 위에 TV 넣어 줘",
    "식탁 옆에 냉장고 넣어 줘",
    "소파 맞은편에 TV 놔줘",
    "TV를 소파 바로 앞에 놓아 줘",
])
def test_furniture_named_as_a_place_is_not_what_changes(text):
    """'소파 옆에'는 자리를 가리킨 말이다. 소파를 바꾸라는 말로 읽으면 하우니 직접 놓기(service_agent)로 갈 말을 가로챈다."""
    r = read(text)
    assert not r["furniture"] and r["only"] == [] and r["scope"] is None


def test_place_words_do_not_hide_the_furniture_that_changes():
    assert read("소파 앞에 테이블 놓아 줘")["only"] == ["table"]
    assert read("소파를 창문 옆에 놓아 줘")["only"] == ["sofa"]
    assert read("소파 위치도 바꿔 줘")["only"] == ["sofa"]
