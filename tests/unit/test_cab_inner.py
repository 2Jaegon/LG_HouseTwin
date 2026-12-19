"""맞춤장 안쪽 칸 나누기: 칸 수·칸 치수를 직접 정해도 장 바깥 크기는 그대로다 (지예 12-19)."""
import pytest

from recommender.cab_inner import MIN_MM, boards, cells, check, lines_of, merge_parts, regions, split
from recommender.cabinet import KINDS, normalize, STYLES


def cell(mm=None, **k):
    return {"mm": mm, **k}


def line(*c, mm=None):
    return {"mm": mm, "cells": list(c) or [cell()]}


def clear(cfg, key):
    """그 자리의 칸 (너비, 높이, 깊이) 목록."""
    r = regions(cfg)[key]
    return [(round(c["w"], 1), round(c["h"], 1), round(c["d"], 1)) for c in cells(r, lines_of(cfg, key, r))]


# ---- 치수 나누기 ----
def test_untouched_cells_share_what_the_fixed_ones_leave():
    assert split(664, [300, None, None], 18) == [300, 164, 164]


def test_fixed_sizes_shrink_together_when_the_cabinet_gets_smaller():
    a = split(400, [300, 300, None], 18)
    assert a[0] == a[1] and a[2] == MIN_MM and sum(a) + 36 == pytest.approx(400)


def test_all_fixed_cells_scale_to_fill_exactly():
    assert sum(split(500, [100, 200], 18)) + 18 == pytest.approx(500)


def test_too_many_cells_for_the_space_stay_positive_and_equal():
    a = split(200, [None] * 5, 18)
    assert len(set(a)) == 1 and a[0] > 0


# ---- 오픈 상부장 (지예 예시) ----
def open_wall(**parts):
    return normalize({"kind": "wall", "parts": {"style": "open", **parts}})


def test_open_wall_cabinet_starts_with_three_equal_spaces():
    c = clear(open_wall(), "main")
    assert len(c) == 3 and len({h for _, h, _ in c}) == 1
    assert c[0][0] == 764 and sum(h for _, h, _ in c) == pytest.approx(700 - 36 - 36, abs=.2)


def test_five_spaces_with_one_exact_height_keep_the_outer_size():
    inner = {"main": [line(cell(250), cell(), cell(), cell(), cell())]}
    c = open_wall(inner=inner)
    assert c["outer_mm"] == {"w": 800, "h": 700, "d": 350}
    hs = [h for _, h, _ in clear(c, "main")]
    assert hs[0] == 250 and len(set(hs[1:])) == 1 and len(hs) == 5
    assert c["parts"]["shelves"] == 2  # 기본으로 되돌릴 때 쓰는 처음 개수는 그대로


def test_columns_have_their_own_shelves():
    c = open_wall(inner={"main": [line(cell(), cell(), mm=300), line(cell(), cell(), cell())]})
    got = clear(c, "main")
    assert [w for w, _, _ in got] == [300, 300, 446, 446, 446]
    bs = boards(c, "main")
    assert len([b for b in bs if "divider" in b["name"]]) == 1
    assert len([b for b in bs if b["name"].startswith("shelf")]) == 3
    assert len({b["name"] for b in bs}) == len(bs)


def test_shallow_cell_gets_a_false_back_and_keeps_its_front_line():
    c = open_wall(inner={"main": [line(cell(d=200), cell())]})
    r = regions(c)["main"]
    back, = [b for b in boards(c, "main") if "back" in b["name"]]
    assert back["box"][5] == pytest.approx(r["box"][5] - 200)
    assert [d for _, _, d in clear(c, "main")] == [200, r["box"][5] - r["box"][2]]


# ---- 모든 장 종류 ----
NONE = {"dishwasher", "hood_cab", "counter", "filler", "end_panel"}


@pytest.mark.parametrize("kind", [k for k in KINDS if k not in NONE])
def test_every_storage_cabinet_can_be_divided(kind):
    for style in STYLES.get(kind, (None,)):
        cfg = normalize({"kind": kind, "parts": {"style": style} if style else {}})
        rs = regions(cfg)
        assert rs, (kind, style)
        o = cfg["outer_mm"]
        for key, r in rs.items():
            x0, y0, z0, x1, y1, z1 = r["box"]
            assert -o["w"] / 2 <= x0 < x1 <= o["w"] / 2 and 0 <= y0 < y1 <= o["h"] and -o["d"] / 2 <= z0 < z1, (kind, style, key)
            two = {"inner": {key: [line(cell(), cell()), line()]}}
            cut = normalize({**cfg, "parts": {**cfg["parts"], **two}})
            assert cut["outer_mm"] == o
            got = cells(regions(cut)[key], lines_of(cut, key, regions(cut)[key]))
            assert len(got) == 3 and all(c["w"] > 0 and c["h"] > 0 for c in got)


@pytest.mark.parametrize("kind", sorted(NONE))
def test_appliance_bays_and_panels_have_nothing_to_divide(kind):
    assert regions(normalize({"kind": kind})) == {}


def test_sink_spaces_stay_under_the_bowl():
    assert regions(normalize({"kind": "sink"}))["main"]["box"][4] == 850 - 200
    assert regions(normalize({"kind": "sink", "parts": {"bowl": False}}))["main"]["box"][4] == 850 - 30


def test_drawer_heights_are_front_heights_and_a_row_can_split_sideways():
    c = normalize({"kind": "base", "parts": {"style": "drawer", "inner": {"drawers": [line(cell(), cell(), mm=150), line(), line()]}}})
    got = clear(c, "drawers")
    assert len(got) == 4 and got[0][1] == got[1][1] == 150 and got[2][1] == got[3][1]
    assert c["parts"]["drawers"] == 3


def test_wardrobe_rod_hangs_only_where_clothes_fit():
    c = normalize({"kind": "tall", "parts": {"style": "rail", "inner": {"main": [line(cell(300), cell()), line(*[cell()] * 6)]}}})
    rods = [b for b in boards(c, "main") if b["role"] == "rod"]
    assert len(rods) == 1 and rods[0]["box"][3] < 0  # 왼쪽 칸에만


# ---- 검사 ----
@pytest.mark.parametrize("bad", [
    {"nowhere": [line()]}, {"main": []}, {"main": [line()] * 7}, {"main": [line(*[cell()] * 10)]},
    {"main": [line(cell(10))]}, {"main": [line(cell(True))]}, {"main": [line(cell("a"))]}, {"main": "x"}, [1],
    {"main": [line(cell(d=10))]}, {"main": [{"mm": None, "cells": [{"mm": None, "z": 1}]}]},
])
def test_bad_inner_is_rejected(bad):
    with pytest.raises(ValueError):
        open_wall(inner=bad)


def test_cabinet_without_spaces_rejects_inner():
    with pytest.raises(ValueError):
        normalize({"kind": "filler", "parts": {"inner": {"main": [line()]}}})


def test_empty_inner_means_back_to_default():
    assert "inner" not in open_wall(inner={})["parts"]


@pytest.mark.parametrize("lines,word", [
    ([line(cell(600), cell(), cell())], "높이"), ([line(mm=740), line()], "너비"),
    ([line(cell(300), cell(300))], "높이"), ([line(cell(d=320), cell())], "깊이")])
def test_check_says_which_size_does_not_fit(lines, word):
    with pytest.raises(ValueError, match=word):
        check(open_wall(inner={"main": lines}), ["main"])


def test_check_accepts_what_fits():
    check(open_wall(inner={"main": [line(cell(250), cell(), mm=300), line(cell(d=200))]}), ["main"])


def test_양쪽_서랍_아일랜드는_앞뒤_깊이를_반씩_나눈다():
    cab = {"kind": "island_storage", "outer_mm": {"w": 1200, "h": 900, "d": 900},
           "parts": {"counter": 30, "toe_kick": 100, "storage": "both", "drawers": 2}}
    r = regions(cab)
    assert r["front"]["box"][2] == 0 and r["back"]["box"][5] == 0
    assert r["front"]["box"][5] == -r["back"]["box"][2]


@pytest.mark.parametrize("kind,key,parts", [("wall", "main", {"style": "open"}), ("base", "drawers", {"style": "drawer"})])
def test_나눈_칸을_비우면_처음_칸_수로_돌아온다(kind, key, parts):
    base = normalize({"kind": kind, "parts": parts})
    five = normalize({"kind": kind, "parts": {**parts, "inner": {key: [line(*[cell()] * 5)] if key == "main" else [line()] * 5}}})
    assert len(clear(five, key)) == 5
    assert clear(normalize({**five, "parts": {**five["parts"], "inner": {}}}), key) == clear(base, key)


def test_위_수납장을_나눈_뒤에도_없앨_수_있다():
    c = normalize({"kind": "fridge", "parts": {"inner": {"up": [line(), line()]}}})
    gone = normalize({**c, "parts": {**c["parts"], "upper_h": 0}})
    assert regions(gone) == {}
    back = normalize({**gone, "parts": {**gone["parts"], "upper_h": c["parts"]["upper_h"]}})
    assert len(clear(back, "up")) == 2


def test_개수만_새로_정하면_그_자리만_푼다():
    inner = {"main": [line()], "niche": [line()]}
    assert merge_parts({"shelves": 2, "inner": inner}, {"shelves": 1}) == {"shelves": 1, "inner": {"niche": [line()]}}
    assert merge_parts({"inner": inner}, {"shelves": 1, "inner": inner})["inner"] == inner


@pytest.mark.parametrize("style,h,rods", [("hanger", 1150, 1), ("hanger2", 1500, 2)])
def test_옷장_칸_깊이만_고쳐도_옷봉은_그대로(style, h, rods):
    c = normalize({"kind": "tall", "outer_mm": {"w": 600, "h": h, "d": 600}, "parts": {"style": style}})
    r = regions(c)["main"]
    n = lambda cfg: sum(b["role"] == "rod" for b in boards(cfg, "main"))  # noqa: E731
    own = [{"mm": q.get("mm"), "cells": [dict(x) for x in q["cells"]]} for q in r["lines"]]
    own[0]["cells"][0]["d"] = 300
    assert n(c) == n(normalize({**c, "parts": {**c["parts"], "inner": {"main": own}}})) == rods
