"""디자인 프로필: 고객이 말한 색·분위기 → 우리 마감 조합 (recommender/design_profile.py, docs/hauni-flow/REFERENCE_PLAN.md L3).

- 프로필은 우리 마감 id로만 만든다. 없는 id가 있으면 쓰지 못한다.
- 꼬리표는 팀원 레퍼런스 태그 낱말을 그대로 쓰고, 실제 마감과 어긋나면 안 된다 (우드라면 나무 마감이 있어야 한다).
- 줄 세우기는 코드가 한다. 같은 말에는 늘 같은 순서가 나온다.
"""
import pytest

from recommender import design_profile as dp
from recommender import kitchen_palette
from recommender.cabinet import palette

PANEL = {f["id"]: f for f in palette()["panel"]}
TOP = {f["id"]: f for f in palette()["top"]}


def finishes(p):
    g = dp.groups(p)
    panels = [PANEL[v] for grp in g.values() for k, v in grp.items() if k in ("front", "body", "accent")]
    tops = [TOP[v] for grp in g.values() for k, v in grp.items() if k == "top"]
    return panels, tops


def test_every_existing_palette_is_a_profile_and_ids_are_unique():
    ps = dp.profiles()
    assert {p["palette_id"] for p in ps if p.get("palette_id")} == {p["palette_id"] for p in kitchen_palette.palettes()}
    assert len({p["profile_id"] for p in ps}) == len(ps) and all(p["room"] == "kitchen" for p in ps)


def test_tags_agree_with_the_real_finishes():
    for p in dp.profiles():
        panels, tops = finishes(p)
        kinds = {f["kind"] for f in panels} | {f["kind"] for f in tops}
        assert set(p["tags"]) <= set(dp.TAGS), p["profile_id"]
        assert ("wood_look" in p["tags"]) == any(f["kind"] == "wood" for f in panels), p["profile_id"]
        if "stone_look" in p["tags"]:
            assert kinds & {"stone", "stone_veined", "travertine"}, p["profile_id"]
        if "white" in p["tags"]:
            assert any(min(int(f["hex"][i:i + 2], 16) for i in (1, 3, 5)) >= 0xE4 for f in panels), p["profile_id"]
        if "black" in p["tags"]:
            assert any(max(int(f["hex"][i:i + 2], 16) for i in (1, 3, 5)) <= 0x50 for f in panels), p["profile_id"]


def test_we_do_not_promise_what_we_cannot_draw():
    assert not {"moulded_doors", "classic", "yellow", "pink", "colorful"} & set(dp.TAGS)


@pytest.mark.parametrize("bad", [
    {"groups": {"lower": {"front": "no_such_finish"}}},
    {"groups": {"roof": {"front": "walnut"}}},
    {"groups": {}},
    {"palette_id": "pal_k99_none"},
    {"tags": ["sparkly"]},
    {"tags": []},
])
def test_a_profile_with_anything_unknown_is_refused(bad):
    base = {"profile_id": "dp_x", "label": "시험", "room": "kitchen", "tags": ["white"], "groups": {"lower": {"front": "warmwhite_matte"}}}
    if "palette_id" in bad:
        base.pop("groups")
    with pytest.raises(ValueError):
        dp.validate({**base, **bad})


@pytest.mark.parametrize("words, tags", [
    (["화이트", "우드"], ["white", "wood_look"]),
    (["하얀", "원목"], ["white", "wood_look"]),
    (["대리석"], ["stone_look"]),
    (["반짝이"], []),
])
def test_words_become_tags(words, tags):
    assert dp.tags_for(words) == tags


def test_rank_puts_the_closest_first_and_gives_at_most_three():
    top = dp.rank(["화이트", "우드"])
    assert 2 <= len(top) <= 3
    assert {"white", "wood_look"} <= set(top[0]["tags"]) and top[0]["matched"] == ["white", "wood_look"]
    assert top == dp.rank(["화이트", "우드"])


@pytest.mark.parametrize("word, tag", [("그린", "green"), ("네이비", "blue"), ("블랙", "black"), ("그레이", "gray"), ("베이지", "beige"), ("화이트", "white")])
def test_a_color_the_customer_names_is_always_in_the_first_profile(word, tag):
    assert tag in dp.rank([word, "밝은", "따뜻한"])[0]["tags"]


def test_profiles_shown_together_look_different():
    for words in (["화이트"], ["우드"], ["따뜻한"], ["화이트", "대리석"]):
        shown = dp.rank(words)
        # 섬만 다른 조합은 섬이 없는 집에서 똑같이 보인다. 벽 쪽 장만 놓고 견준다
        fronts = [tuple(p["groups"].get(g, {}).get("top" if g == "counter" else "front") for g in ("upper", "lower", "tall", "counter")) for p in shown]
        assert len(set(fronts)) == len(fronts), words


def test_no_match_gives_nothing_instead_of_a_guess():
    assert dp.rank([]) == [] and dp.rank(["반짝이"]) == []
