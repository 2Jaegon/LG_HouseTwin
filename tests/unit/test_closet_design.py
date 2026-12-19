"""붙박이장 디자인: 문 스타일·여는 방식·손잡이·문짝 수가 부재로 바뀌고, 부재는 장 자리를 넘지 않는다."""
import itertools

import pytest

from worker.closet_design import DOORS, OPENS, resolve_design
from worker.plan_builtin_parts import builtin_parts

SIZE = (2.4, 2.4, .65)


def keys(parts, head):
    return [p for p in parts if p["key"].startswith(head)]


def make(saved=None, size=SIZE, count=4, estimated=(), colour=None):
    d = resolve_design(size, count, estimated, saved, colour)
    return d, builtin_parts(size, d["doors"], d)


@pytest.mark.parametrize("size", [(3.705, 2.4, .686), (1.582, 2.4, .481), (.5, 2.4, .6), (1.2, .95, .45)])
@pytest.mark.parametrize("door,open_", list(itertools.product(DOORS, OPENS)))
def test_every_design_stays_inside_the_closet(size, door, open_):
    for handle in DOORS[door]:
        d, parts = make({"door": door, "open": open_, "handle": handle}, size, 1)
        assert len(keys(parts, "door_")) == d["doors"]
        for p in parts:
            assert all(s > 0 for s in p["size"]), p
            for i, (lo, hi) in enumerate([(-size[0]/2, size[0]/2), (0, size[1]), (-size[2]/2, size[2]/2)]):
                assert p["center"][i] - p["size"][i]/2 >= lo - 1e-6, p
                assert p["center"][i] + p["size"][i]/2 <= hi + 1e-6, p
        assert len({p["key"] for p in parts}) == len(parts)


def test_default_closet_shows_dark_gaps_and_a_handle_on_every_door():
    d, parts = make()
    assert (d["door"], d["open"], d["handle"], d["doors"]) == ("flat", "hinged", "bar_long", 4)
    assert d["front"]["id"] == "warmwhite_matte" and not d["custom"]
    assert keys(parts, "gap") and len(keys(parts, "handle_")) >= 4
    assert {p["material"] for p in parts} >= {"white", "niche", "gap", "metal"}


def test_shadow_lines_sit_just_behind_the_door_faces():
    """비스듬히 보면 문 옆면만 보여 틈이 사라졌다. 문 앞면 바로 뒤에 어두운 줄을 둔다"""
    _, parts = make()
    face = max(p["center"][2] + p["size"][2]/2 for p in keys(parts, "door_"))
    lines = keys(parts, "line_")
    assert len(lines) == 5 and {p["material"] for p in lines} == {"gap"}
    assert all(0 < face - (p["center"][2] + p["size"][2]/2) < .003 for p in lines)


def test_framed_doors_have_a_shade_line_inside_the_frame():
    assert {p["material"] for p in keys(make({"door": "shaker"})[1], "shade_")} == {"shade"}
    assert not keys(make({"door": "flat"})[1], "shade_")


def test_hinged_handles_meet_in_pairs():
    _, parts = make({"handle": "bar_short"})
    xs = sorted(p["center"][0] for p in keys(parts, "handle_") if not p["key"].endswith(("_a", "_b")))
    assert xs[1] - xs[0] < .2 < xs[2] - xs[1]


def test_thin_vertical_handle_sits_on_one_door_of_each_pair():
    assert len(keys(make({"handle": "edge"})[1], "handle_")) == 2


@pytest.mark.parametrize("door,has", [("slim", "frame_"), ("shaker", "frame_"), ("rib", "rib_"), ("mirror", "frame_"), ("glass", "frame_")])
def test_styles_add_their_own_relief(door, has):
    assert keys(make({"door": door})[1], has) and not keys(make()[1], has)


def test_mirror_and_glass_use_their_own_material_and_glass_shows_shelves():
    assert {p["material"] for p in keys(make({"door": "mirror"})[1], "door_")} == {"mirror"}
    glass = make({"door": "glass"})[1]
    assert {p["material"] for p in keys(glass, "door_")} == {"glass"}
    assert keys(glass, "shelf_") and not keys(glass, "gap")  # 유리 뒤를 가리지 않는다


def test_handle_that_does_not_fit_the_door_falls_back():
    assert make({"door": "mirror", "handle": "knob"})[0]["handle"] == "push"
    assert make({"door": "shaker", "handle": "groove"})[0]["handle"] in DOORS["shaker"]


def test_sliding_doors_run_on_two_layers_with_rails_and_no_handles():
    d, parts = make({"open": "sliding"})
    assert d["handle"] is None and d["handles"] == [] and d["fits"]["mirror"] == ["push", "edge"]
    assert len({round(p["center"][2], 4) for p in keys(parts, "door_")}) == 2
    assert keys(parts, "rail_") and not keys(parts, "handle_")


def test_wide_leaves_read_from_the_plan_become_sliding_doors():
    """도면에 문 두 짝이 1.58 m에 그려져 있으면 여닫이(0.79 m)가 아니라 미닫이다"""
    d, _ = make(size=(1.582, 2.4, .6), count=2)
    assert (d["open"], d["doors"]) == ("sliding", 2)
    guessed, _ = make(size=(1.582, 2.4, .6), count=2, estimated=["door_count"])
    assert (guessed["open"], guessed["doors"]) == ("hinged", 3)


def test_door_count_is_kept_within_buildable_leaves():
    d, _ = make({"doors": 99})
    assert d["doors"] == d["doors_max"] and d["doors_min"] >= 4
    assert make({"doors": 6})[0]["doors"] == 6
    assert make({"open": "sliding"}, size=(.9, 2.4, .6))[0]["opens"] == ["hinged"]


def test_saved_finish_beats_the_old_colour_and_old_colour_beats_the_default():
    assert make(colour="#2F5D62")[0]["front"]["hex"] == "#2F5D62"
    assert make({"front": "walnut"}, colour="#2F5D62")[0]["front"]["id"] == "walnut"
    assert make({"metal": "brass"})[0]["metal"]["id"] == "brass"
    assert make(colour="#8F6A45")[0]["front"]["kind"] == "wood"


def test_many_rib_doors_stay_a_small_part_list():
    _, parts = make({"door": "rib"}, (3.7, 2.4, .69), 8)
    assert len(parts) < 60 and all(p["ribs"] > 5 for p in keys(parts, "rib_"))


@pytest.mark.parametrize("door", list(DOORS))
def test_very_low_closets_have_no_inside_out_parts(door):
    _, parts = make({"door": door}, size=(1.0, .1, .4))
    assert parts and all(min(p["size"]) > 0 for p in parts)
