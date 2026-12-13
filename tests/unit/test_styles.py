"""스타일 말 → 하위 스타일 → 레퍼런스 (docs/hauni-flow/PLAN.md 2-A). 같은 말은 늘 같은 해석."""
import json
import re

from core.config import ROOT
from recommender.styles import STYLES, interpret, pick_reference, style_words

TAGS = json.loads((ROOT / "data" / "references" / "style_tags.json").read_text(encoding="utf-8"))["references"]


def test_europe_expands_to_fixed_substyles_one_per_plan():
    a = interpret(style_words("유럽풍으로 꾸며줘"))
    assert a["axes"] == ["french_classic", "nordic", "mediterranean"]
    assert a == interpret(style_words("유럽풍으로 꾸며줘"))  # 같은 말 두 번 → 같은 해석


def test_single_meaning_words_make_one_style_with_modifiers():
    r = interpret(style_words("화이트 톤 모던한 주방이랑 거실, 500만 원 안"))
    assert r["axes"] == ["white"] and r["modifiers"] == ["modern"]
    assert "화이트" in r["label"] and "모던" in r["label"]


def test_no_style_words_offers_three_defaults():
    r = interpret([])
    assert len(r["axes"]) == 3 and len(set(r["axes"])) == 3


def test_every_style_has_a_palette_and_an_image_reference():
    for sid, s in STYLES.items():
        assert s["label"] and all(re.fullmatch(r"#[0-9a-f]{6}", h) for h in s["palette"]), sid
        assert any(sid in t["styles"] and t["image"] for t in TAGS.values()), f"{sid}: 사진 있는 레퍼런스가 없어요"


def test_pick_reference_prefers_tag_match_photo_and_avoids_reuse():
    tags = {"a": {"styles": ["white", "modern"], "image": True}, "b": {"styles": ["white"], "image": True},
            "c": {"styles": ["white", "modern"], "image": False}}
    assert pick_reference("white", ["modern"], tags, set()) == "a"
    assert pick_reference("white", ["modern"], tags, {"a"}) == "b"
    assert pick_reference("vintage", [], tags, set()) is None


def test_europe_plans_get_three_different_photo_references():
    used, got = set(), []
    for s in interpret(style_words("유럽풍"))["axes"]:
        r = pick_reference(s, [], TAGS, used)
        assert r and TAGS[r]["image"]
        used.add(r)
        got.append(r)
    assert len(set(got)) == 3
