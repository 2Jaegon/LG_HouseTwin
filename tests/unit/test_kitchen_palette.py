"""주방 마감 조합(팔레트) 데이터와 검증 (계획 작업 4). 팔레트는 레퍼런스(배치)와 따로 둔다."""
import copy

import pytest

from recommender.kitchen_palette import GROUP_KINDS, PARTS, get, group_of, palettes, validate


@pytest.fixture
def k1():
    return copy.deepcopy(get("pal_k01_marble_oak"))


def test_all_palettes_validate_and_ids_are_unique():
    ps = palettes()
    assert ps
    ids = [p["palette_id"] for p in ps]
    assert len(ids) == len(set(ids))
    for p in ps:
        validate(copy.deepcopy(p))


def test_group_kinds_do_not_overlap():
    seen = set()
    for kinds in GROUP_KINDS.values():
        assert not (seen & kinds)
        seen |= kinds


def test_group_kinds_follow_cabinet_bands():
    from recommender.cabinet import KINDS
    band = {"upper": "wall", "lower": "base", "tall": "tall"}
    for g, kinds in GROUP_KINDS.items():
        assert kinds == {k for k, v in KINDS.items() if v.get("band") == band[g]}, g


@pytest.mark.parametrize("kind, tier, h, want", [
    ("sink", "base", 870, "lower"), ("wall", "wall", 700, "upper"), ("glass_wall", "wall", 700, "upper"),
    ("fridge", "base", 1850, "tall"), ("filler", "wall", 700, "upper"), ("filler", "base", 870, "lower"),
    ("filler", "base", 2100, "tall"), ("end_panel", "base", 870, "lower"),
])
def test_group_of_cabinet(kind, tier, h, want):
    assert group_of(kind, tier, h) == want


def test_unknown_palette_is_refused():
    with pytest.raises(ValueError, match="없는 마감 조합"):
        get("pal_k99_nope")


def test_unknown_finish_is_refused(k1):
    k1["groups"]["island"]["front"] = "marble_nope"
    with pytest.raises(ValueError, match="marble_nope"):
        validate(k1)


def test_finish_must_come_from_the_right_group(k1):
    k1["groups"]["island"]["accent"] = "stone_white"  # 상판 마감을 걸레받이에
    with pytest.raises(ValueError):
        validate(k1)


def test_counter_group_takes_only_top(k1):
    k1["groups"]["counter"] = {"front": "warmwhite_matte"}
    with pytest.raises(ValueError):
        validate(k1)


def test_bad_id_and_photo_numbers_are_refused(k1):
    with pytest.raises(ValueError):
        validate({**k1, "palette_id": "k1"})
    with pytest.raises(ValueError):
        validate({**k1, "photo_ids": [13]})


def test_observed_status_and_principles_are_marked(k1):
    bad = copy.deepcopy(k1)
    bad["observed"][0]["status"] = "guess"
    with pytest.raises(ValueError):
        validate(bad)
    with pytest.raises(ValueError):
        validate({**k1, "principles": [{"text": "벽 쪽 장은 밝게", "status": "fact"}]})


def test_observed_covers_all_nine_parts(k1):
    for p in palettes():
        assert set(PARTS) <= {o["part"] for o in p["observed"]}, p["palette_id"]
    with pytest.raises(ValueError):
        validate({**k1, "observed": [o for o in k1["observed"] if o["part"] != "floor"]})


def test_observed_values_are_in_range(k1):
    bad = copy.deepcopy(k1)
    next(o for o in bad["observed"] if o["part"] == "island")["roughness"] = 1.5
    with pytest.raises(ValueError):
        validate(bad)


def test_k1_matches_photo_observation():
    p = get("pal_k01_marble_oak")
    assert p["photo_ids"] == [1, 2]
    isl = p["groups"]["island"]
    assert isl["front"] == "marble_white_panel" and isl["handle"] == "groove_oak" and isl["accent"] == "oak_medium"
    assert p["groups"]["tall"]["handle"] == "groove_alu"
    assert next(o for o in p["observed"] if o["part"] == "island_counter")["status"] == "unknown"
    assert next(o for o in p["observed"] if o["part"] == "glass")["status"] == "unknown"   # 사진에 유리장 없음
    assert all(x["status"] == "interpretation" for x in p["principles"])
