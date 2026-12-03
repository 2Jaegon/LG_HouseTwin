"""그림에서 찾은 벽·눈금과 AI가 읽은 치수 숫자로 mm 벽 좌표를 만드는 규칙.

지예가 정한 것: 치수가 적힌 구간은 숫자와 10 mm 안, 치수가 없는 벽은 그림 비율로 어림, 치수가 서로 안 맞으면 전체 치수 우선.
AI가 읽는 것은 숫자뿐이라 여기서는 합성 도면에 적힌 숫자를 그대로 준다.
"""
import io

import pytest
from PIL import Image

from plan_synth import draw_plan
from worker.plan_room import room_from_plan
from worker.plan_vector import vectorize

MM = 10


def build(name, values=None, **kw):
    data, truth = draw_plan(name, **kw)
    out = vectorize(Image.open(io.BytesIO(data)), truth["values"] if values is None else values)
    return out, truth


def coords(plan, axis):
    return sorted({round(getattr(w, axis + n)) for w in plan.walls for n in "12"})


def shifted(plan, truth):
    """도면 원점(집 왼쪽 위 벽 중심)과 맞춰 비교한다"""
    x0 = min(min(w.x1, w.x2) for w in plan.walls)
    y0 = min(min(w.y1, w.y2) for w in plan.walls)
    tx0 = min(min(w["x1"], w["x2"]) for w in truth["walls"])
    ty0 = min(min(w["y1"], w["y2"]) for w in truth["walls"])
    return x0 - tx0, y0 - ty0


def wall_coords(truth):
    xs = {c for w in truth["walls"] for c in (w["x1"], w["x2"])}
    ys = {c for w in truth["walls"] for c in (w["y1"], w["y2"])}
    return xs, ys


CASES = [("a", {}), ("b", {}), ("c", {}), ("c", dict(k=0.03, jpeg=60, floor=(205, 140, 70), watermark=True)),
         ("b", dict(furniture=True, jpeg=70)), ("a", dict(wall="gray"))]


@pytest.mark.parametrize("name,kw", CASES)
def test_dimensioned_walls_match_the_written_numbers_within_10mm(name, kw):
    res, truth = build(name, **kw)
    plan = res.plan
    dx, dy = shifted(plan, truth)
    xs, ys = coords(plan, "x"), coords(plan, "y")
    wx, wy = wall_coords(truth)
    for t in sorted(set(truth["xs"]) & wx):
        assert min(abs(x - dx - t) for x in xs) <= MM, ("x", t, xs)
    for t in sorted(set(truth["ys"]) & wy):
        if name == "c" and t == 15290:
            continue  # 오른쪽은 나눠 적은 합(15,200)과 전체(15,290)가 달라 따로 본다
        assert min(abs(y - dy - t) for y in ys) <= MM, ("y", t, ys)


@pytest.mark.parametrize("name,kw", CASES)
def test_undimensioned_walls_are_close_by_picture_ratio(name, kw):
    # 치수가 없는 벽은 그림에서 3 px 안 (집도면 해상도로 약 120 mm)
    res, truth = build(name, **kw)
    plan = res.plan
    dx, dy = shifted(plan, truth)
    xs, ys = coords(plan, "x"), coords(plan, "y")
    wx, wy = wall_coords(truth)
    per_px = 1 / truth["k"]
    for t in wx:
        assert min(abs(x - dx - t) for x in xs) <= max(60, 3 * per_px), ("x", t)
    for t in wy:
        assert min(abs(y - dy - t) for y in ys) <= max(60, 3 * per_px), ("y", t)


def test_overall_dimension_wins_when_parts_do_not_add_up():
    res, truth = build("c")
    dx, dy = shifted(res.plan, truth)
    ys = coords(res.plan, "y")
    assert min(abs(y - dy - 15290) for y in ys) <= MM
    assert any("15,290" in w and "15,200" in w for w in res.warnings)


def test_two_walls_70mm_apart_keep_their_own_numbers():
    res, truth = build("c")
    dx, _ = shifted(res.plan, truth)
    xs = coords(res.plan, "x")
    assert min(abs(x - dx - 10900) for x in xs) <= MM and min(abs(x - dx - 10970) for x in xs) <= MM


def test_plan_becomes_a_room_with_exact_lengths():
    res, truth = build("a")
    room = room_from_plan(res.plan)
    lengths = sorted(round(w.scanned.length_m, 3) for w in room.walls)
    assert 11.4 in lengths and 9.0 in lengths and 8.4 in lengths


def test_doors_and_windows_come_from_the_gaps():
    res, truth = build("a")
    kinds = sorted(o.type for o in res.plan.openings)
    assert kinds.count("door") == 3 and kinds.count("window") == 2
    room = room_from_plan(res.plan)
    widths = sorted(round(o.width_m, 1) for o in room.openings)
    assert widths == [0.9, 0.9, 0.9, 2.4, 3.0]


def test_rows_given_outer_first_or_missing_still_work():
    data, truth = draw_plan("c")
    vals = {s: list(reversed(rows)) for s, rows in truth["values"].items()}
    vals["top"] = vals["top"][:1]  # 위는 전체 줄만 읽었다
    res = vectorize(Image.open(io.BytesIO(data)), vals)
    dx, dy = shifted(res.plan, truth)
    xs = coords(res.plan, "x")
    for t in (5000, 10900, 14700, 19860):  # 아래 줄로 맞춘다
        assert min(abs(x - dx - t) for x in xs) <= MM


def test_no_dimension_numbers_means_none():
    data, _ = draw_plan("a")
    assert vectorize(Image.open(io.BytesIO(data)), {}) is None


def test_a_picture_without_walls_means_none():
    assert vectorize(Image.new("RGB", (300, 200), "white"), {"top": [[1000]]}) is None


def test_rows_read_in_reverse_order_still_fit():
    # 왼쪽·오른쪽 줄은 돌려서 읽으니 아래→위로 읽어 올 수 있다. 숫자 차례가 거꾸로여도 그림 눈금에 맞춘다
    data, truth = draw_plan("c")
    vals = {s: [list(reversed(r)) for r in rows] if s in ("left", "right") else rows for s, rows in truth["values"].items()}
    res = vectorize(Image.open(io.BytesIO(data)), vals)
    dx, dy = shifted(res.plan, truth)
    ys = coords(res.plan, "y")
    for t in (1000, 5120, 9620, 13440, 15540):
        assert min(abs(y - dy - t) for y in ys) <= MM, t
    assert not any("찾지 못했어요" in w for w in res.warnings)
