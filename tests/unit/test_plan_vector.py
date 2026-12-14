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

pytestmark = pytest.mark.slow  # 도면 이미지를 그려서 읽어 오래 걸린다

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


def test_door_in_a_wall_split_between_two_numbers_stays_a_door():
    """위 10,970 · 아래 10,900을 가리키는 한 줄 벽은 가장 큰 끊긴 자리에서 나눈다. 그 자리가 문이면 문으로 남는다
    (집도면 현관 양개문: 위 14,520 · 아래 14,700 벽 사이)"""
    res, truth = build("c")
    dx, dy = shifted(res.plan, truth)
    doors = []
    for o in res.plan.openings:
        w = res.plan.walls[o.wall]
        if o.type == "door" and w.x1 == w.x2:
            y = min(w.y1, w.y2) + o.offset_mm - dy
            doors.append((round(w.x1 - dx, -1), round(y, -2), round(o.width_mm, -2)))
    assert any(abs(x - 10970) <= 80 and y == 3000 and width == 900 for x, y, width in doors), doors


def test_plan_becomes_a_room_with_exact_lengths():
    res, truth = build("a")
    room = room_from_plan(res.plan)
    lengths = sorted(round(w.scanned.length_m, 3) for w in room.walls)
    # 벽이 만나는 자리마다 나눠서 벽 한 장 = 치수 한 칸 (아래 3,300 · 4,500 · 3,600, 왼쪽 4,200, 오른쪽 3,000 · 3,900)
    assert {3.3, 4.5, 3.6, 4.2, 3.0, 3.9} <= set(lengths)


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


@pytest.mark.parametrize("name,deg", [("c", 0.5), ("c", -1.5), ("a", 1.0), ("b", 3.0)])
def test_tilted_scan_is_straightened_first(name, deg):
    # 스캔·사진 도면은 살짝 기울어 있다. 바로 세운 뒤 재면 치수 구간은 그대로 10 mm 안
    res, truth = build(name, rotate_deg=deg)
    assert res is not None
    plan = res.plan
    dx, dy = shifted(plan, truth)
    xs, ys = coords(plan, "x"), coords(plan, "y")
    wx, wy = wall_coords(truth)
    for t in sorted(set(truth["xs"]) & wx):
        assert min(abs(x - dx - t) for x in xs) <= MM, ("x", t)
    for t in sorted(set(truth["ys"]) & wy):
        if not (name == "c" and t == 15290):
            assert min(abs(y - dy - t) for y in ys) <= MM, ("y", t)


@pytest.mark.parametrize("unit", [10, 1000])
def test_numbers_written_in_cm_or_m_become_mm(unit):
    # 집은 가로세로 수 m~수십 m다. 줄 합이 너무 작으면 cm(×10)나 m(×1000)로 적은 도면이다
    data, truth = draw_plan("a")
    vals = {s: [[v / unit for v in row] for row in rows] for s, rows in truth["values"].items()}
    res = vectorize(Image.open(io.BytesIO(data)), vals)
    room = room_from_plan(res.plan)
    xs = [p[0] for w in room.walls for p in (w.start, w.end)]
    assert round(max(xs) - min(xs), 3) == 11.4


def test_part_row_that_disagrees_with_the_total_is_anchored_where_most_of_it_fits():
    # 오른쪽 나눈 줄은 처음은 왼쪽 0과, 끝은 전체 15,290과 겹친다 (한 칸 숫자가 틀려 합이 15,200).
    # 둘 중 하나를 고를 때는 눈금 거의 다가 이미 정한 축과 맞는 쪽(위에서부터)을 따른다. 끝 눈금 px가 조금 흔들려도 같아야 한다
    from worker.plan_vector import _axis

    k, pad = 0.075, 2600
    px = lambda mm: (mm + pad) * k  # noqa: E731
    left = ("left", [px(v) + 0.5 for v in (0, 1000, 5120, 9620, 13440, 15540)], [1000, 4120, 4500, 3820, 2100])  # 다른 변 눈금은 0.5 px 비껴 찾힌다
    whole = ("right", [px(0), px(15290)], [15290])
    for wobble in (-0.4, 0.0, 0.4):
        parts = ("right", [px(v) for v in (0, 800, 4330, 6630, 8980, 13400)] + [px(15290) + wobble],
                 [800, 3530, 2300, 2350, 4420, 1800])
        knots = _axis([left, whole, parts], [])
        near = min(knots, key=lambda kn: abs(kn.px - px(4330)))
        assert abs(near.mm - 4330) <= 10, (wobble, near)


def test_straight_line_with_two_numbers_splits_where_four_rooms_meet():
    """지예(2026-12-14): "도면과 완전 일치하게 벽이 생성 안되는 문제". 집도면 현관 옆 세로벽은 그림에서 곧은 한 줄인데
    위 치수는 14,520, 아래 치수는 14,700이다. 한 숫자로 끝까지 세우면 아래 치수 3,800 · 5,160이 3,620 · 5,340이 된다.
    양쪽에서 벽이 와 닿는 자리(네 칸이 만나는 모서리)에서 나누면 두 숫자를 다 지키고, 어느 방에서 봐도 벽 면은 곧다
    (2026-12-08 "벽이 틀어져 있는데": 문 자리에서 나눠 방 안에서 꺾여 보이던 것)"""
    res, truth = build("e")
    dx, dy = shifted(res.plan, truth)
    line = [w for w in res.plan.walls if w.x1 == w.x2 and 14300 < w.x1 - dx < 14900]
    upper = [w for w in line if min(w.y1, w.y2) - dy < 6000]
    lower = [w for w in line if max(w.y1, w.y2) - dy > 10000]
    assert upper and all(abs(w.x1 - dx - 14520) <= MM for w in upper), [(w.x1 - dx, w.y1 - dy, w.y2 - dy) for w in line]
    assert lower and all(abs(w.x1 - dx - 14700) <= MM for w in lower), [(w.x1 - dx, w.y1 - dy, w.y2 - dy) for w in line]
    # 나눈 자리는 8,980 가로벽 (현관문에 가장 가까운, 양쪽에서 벽이 와 닿는 자리). 현관문은 위 조각에 문으로 남는다
    assert max(max(w.y1, w.y2) for w in line if abs(w.x1 - dx - 14520) <= MM) - dy == pytest.approx(8980, abs=60)
    doors = [o for o in res.plan.openings if o.type == "door" and abs(res.plan.walls[o.wall].x1 - dx - 14520) <= MM]
    assert len(doors) == 1 and doors[0].width_mm == pytest.approx(900, abs=60)


@pytest.mark.parametrize("k", [0.025, 0.03])
def test_side_tick_drawn_just_off_a_wall_from_that_side_measures_that_wall_not_a_far_duct(k):
    """지예(2026-12-14): "아직도 도면의 벽대로 벽이 그대로 생성 안되는 문제". 집도면 오른쪽 800 눈금은 오른쪽에서 들어온
    벽(공용부 윗벽) 바로 위에 그렸는데, 같은 높이에 집 가운데 작은 덕트 벽이 있어 눈금이 덕트 벽을 쟀다.
    그 탓에 오른쪽 눈금 사이가 엉뚱하게 늘어 치수 없는 발코니 창 벽이 200 mm 안쪽에 섰다 (발코니 깊고 침실 얕게)"""
    res, truth = build("f", k=k)
    dx, dy = shifted(res.plan, truth)
    ys = sorted({round(w.y1 - dy) for w in res.plan.walls if w.y1 == w.y2 and min(w.x1, w.x2) - dx > 5500})
    assert any(abs(y - 1100) <= MM for y in ys), ys  # 오른쪽 눈금이 잰 벽은 숫자대로
    assert any(abs(y - 2000) <= 60 for y in ys), ys  # 치수 없는 벽은 그 사이 그림 비율대로
