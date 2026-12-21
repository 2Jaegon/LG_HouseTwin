"""벽이 만나는 자리에 빈틈이 없어야 한다 (지예, 2026-12-08: "벽에 빈틈이 있는 경우가 있어. 왜 도면대로 정확히 생성을 못하는거야?").

우리 집(집도면.jpg)에서 찾은 두 가지:
- 그림에서 한 줄인 벽이 위·아래 치수가 달라 둘로 나뉜 자리(위 14,520 · 아래 14,700). 아래 조각에 와 닿는 방문 벽 끝이
  위 조각 숫자(14,520)를 받아 아래 조각 면에 80 mm 못 미쳤다.
- 3D 벽은 가운데 줄 길이 그대로의 상자라, ㄱ자로 만나는 모서리마다 바깥 귀퉁이(두께 반 × 두께 반)가 비었다.
"""
import json
import math
from pathlib import Path

import pytest

from core.models import Room, ScannedDims, Wall
from worker.glb import boxes_for_room
from worker.plan_pixels import PxWall
from worker.plan_vector import Knot, _Axis, _split_conflicts, met_wall
from worker.wall_gaps import corner_notches, end_gaps, slabs_of_boxes, slabs_of_walls

FIXTURES = Path(__file__).resolve().parents[1] / "web" / "fixtures"
GAP_M = 0.005


def W(i, a, b, t=0.2, h=2.4):
    return Wall(wall_id=i, start=a, end=b, thickness_m=t, scanned=ScannedDims(length_m=math.dist(a, b), height_m=h))


def room(*walls):
    return Room(source="floorplan_image", walls=list(walls), openings=[], objects=[])


def test_wall_end_takes_the_number_of_the_piece_it_actually_meets():
    # 세로 한 줄(x = 100 px)이 y = 50에서 둘로 나뉘었다. y = 80의 가로벽은 아래 조각에 닿는다
    upper, lower = PxWall(False, 100, 0, 50, 4), PxWall(False, 100, 50, 120, 4)
    door_wall = PxWall(True, 80, 20, 100, 2)
    assert met_wall(door_wall, 100, [upper, lower, door_wall]) is lower
    assert met_wall(PxWall(True, 30, 20, 100, 2), 100, [upper, lower]) is upper


def test_wall_end_drawn_to_the_far_face_of_the_wall_it_meets_ends_on_that_wall():
    # 그림에서 벽 조각은 만나는 벽의 바깥 면까지 칠해져 있다 (가운데 줄에서 두께 반 = 2 px 더). 그 끝도 만난 벽의 숫자를 받는다.
    # 그림 비율로 따로 바꾸면 6 ~ 8 cm 토막이 벽 밖으로 삐져나온다 (우리 집 복도 벽 둘)
    side = PxWall(False, 100, 0, 120, 4)
    assert met_wall(PxWall(True, 80, 20, 102, 2), 102, [side]) is side
    assert met_wall(PxWall(True, 80, 20, 98.5, 2), 98.5, [side]) is side


def test_wall_end_in_the_open_meets_nothing():
    side = PxWall(False, 100, 0, 50, 4)
    assert met_wall(PxWall(True, 80, 20, 100, 2), 100, [side]) is None   # 그 벽은 y = 50에서 끝난다
    assert met_wall(PxWall(True, 30, 20, 90, 2), 90, [side]) is None     # 10 px 못 미친 끝


def _line_with_a_door(top_px, bottom_px):
    """세로 한 줄 벽(x = 409.5 px, 가운데에 현관문 자리)과, 그 벽을 위 치수는 14,520 · 아래 치수는 14,700이라고 적은 가로축"""
    wall = PxWall(False, 409.5, 60, 430, 5, [(200, 230, False)])
    ax = _Axis([Knot(51.5, 0, "top", 19860), Knot(top_px, 14520, "top", 19860), Knot(bottom_px, 14700, "bottom", 19860),
                Knot(538.5, 19860, "top", 19860)], 40.8)
    return wall, ax


def test_wall_drawn_as_one_straight_line_stays_one_wall_when_the_numbers_disagree():
    # 지예(2026-12-08): "벽이 틀어져 있는데, 도면에서는 그렇지 않아." 위·아래 눈금이 그림에서 같은 자리면 그림은 한 벽이다.
    # 숫자대로 둘로 나누면 현관문 자리에서 벽이 180 mm 옆으로 꺾인다
    wall, ax = _line_with_a_door(409.5, 409.5)
    warn = []
    assert _split_conflicts([wall], ax, _Axis([], 40.8), warn) == [wall]
    assert len(warn) == 1 and "14,520" in warn[0] and "14,700" in warn[0]
    assert "왼쪽 바깥선에서" in warn[0] and "벽 길이가 아니라" in warn[0]  # 14,520은 벽 하나의 길이가 아니다


def test_two_walls_drawn_a_little_apart_but_found_as_one_line_are_still_split():
    # 눈금이 그림에서도 떨어져 있으면(합성 도면 c: 10,970 · 10,900) 그림이 두 벽이다
    wall, ax = _line_with_a_door(407.5, 411.5)
    warn = []
    assert len(_split_conflicts([wall], ax, _Axis([], 40.8), warn)) == 2 and warn == []


def test_audit_finds_a_wall_end_that_stops_short_of_the_wall_face():
    r = room(W("w1", (0, 0), (0, 4)), W("w2", (-2, 2), (-0.18, 2), t=0.1))
    assert [(g["wall"], g["end"], g["to"], g["gap_m"]) for g in end_gaps(slabs_of_walls(r.walls))] == [("w2", "end", "w1", 0.08)]


def test_audit_is_quiet_when_walls_meet_or_stand_apart():
    r = room(W("w1", (0, 0), (0, 4)), W("w2", (-2, 2), (0, 2), t=0.1), W("w3", (-2, 1), (-0.1, 1), t=0.1), W("w4", (-3, 3), (-1, 3)))
    assert end_gaps(slabs_of_walls(r.walls)) == []


def test_corner_of_two_walls_is_filled_in_3d_and_the_room_keeps_its_lengths():
    r = room(W("w1", (0, 0), (4, 0)), W("w2", (4, 0), (4, 3)), W("w3", (4, 3), (0, 3), t=0.1), W("w4", (0, 3), (0, 0), t=0.1))
    assert len(corner_notches(slabs_of_walls(r.walls))) == 4   # 가운데 줄만으로는 귀퉁이 넷이 빈다
    slabs = slabs_of_boxes(boxes_for_room(r))
    assert corner_notches(slabs) == [] and end_gaps(slabs) == []
    assert [w.scanned.length_m for w in r.walls] == [4, 3, 4, 3]
    # 늘인 벽은 상대 벽 바깥 면에서 끝난다: 집 바깥 치수 = 가운데 줄 + 두께 반씩
    xs = [v for s in slabs for i in (0, 1) for v in (s.end(i)[0],)]
    assert min(xs) >= -0.1 - 1e-9 and max(xs) <= 4.1 + 1e-9


def test_wall_that_ends_on_the_middle_of_another_is_not_stretched():
    r = room(W("w1", (0, 0), (4, 0)), W("w2", (2, 0), (2, 3), t=0.1))
    boxes = {b["name"]: b for b in boxes_for_room(r) if b["kind"] == "wall"}
    assert boxes["w2"]["size"][0] == 3 and boxes["w1"]["size"][0] == 4


def test_low_wall_at_a_corner_does_not_cap_the_full_wall():
    # 난간(1.2 m)과 천장까지 선 벽의 모서리는 높은 벽이 귀퉁이를 채운다
    r = room(W("w1", (0, 0), (4, 0), h=1.2), W("w2", (4, 0), (4, 3)))
    boxes = {b["name"]: b for b in boxes_for_room(r) if b["kind"] == "wall"}
    assert boxes["w1"]["size"][0] == 4 and boxes["w2"]["size"][0] == pytest.approx(3.1)


@pytest.mark.parametrize("name", ["house-plan", "house-merged", "house-scan"])
def test_our_home_has_no_gap_where_walls_meet(name):
    home = Room.model_validate(json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8")))
    gaps = [g for g in end_gaps(slabs_of_walls(home.walls)) if g["gap_m"] > GAP_M]
    assert gaps == [], gaps
    slabs = slabs_of_boxes(boxes_for_room(home))
    assert [g for g in end_gaps(slabs) if g["gap_m"] > GAP_M] == []
    # 스캔 집도 꼭짓점이 비지 않는다 (w2가 w9 바깥 면에 19 mm 못 미친 곳은 w2를 그만큼 늘여 메운다)
    assert corner_notches(slabs, GAP_M) == []


def _home(name):
    return Room.model_validate(json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8")))


def _off_axis_deg(walls):
    """집의 주 방향(긴 벽들이 향한 쪽)에서 벽마다 벗어난 각도(°). 직각으로 꺾인 벽은 0"""
    turn = [(math.atan2(w.end[1] - w.start[1], w.end[0] - w.start[0]) * 4, math.dist(w.start, w.end)) for w in walls]
    main = math.atan2(sum(n * math.sin(a) for a, n in turn), sum(n * math.cos(a) for a, n in turn))
    return {w.wall_id: abs(math.degrees(math.remainder(a - main, math.tau)) / 4) for w, (a, _) in zip(walls, turn)}


@pytest.mark.parametrize("name", ["house-plan", "house-merged"])
def test_our_home_has_no_wall_turned_away_from_the_drawing(name):
    # 지예(2026-12-08): "첨부한 사진처럼 벽이 틀어져 있는데, 도면에서는 그렇지 않아"
    off = {i: round(d, 3) for i, d in _off_axis_deg(_home(name).walls).items() if d > 0.1}
    assert off == {}


def test_our_home_entrance_wall_is_one_straight_wall():
    # 도면에 곧게 한 줄로 그린 현관 옆 벽이 위·아래 치수가 달라 180 mm 꺾여 섰다 (x 14.52와 14.70)
    plan = _home("house-plan")
    near = {round(w.start[0], 3) for w in plan.walls
            if abs(w.start[0] - w.end[0]) < 1e-6 and 14.4 < w.start[0] < 14.8 and 6.5 < max(w.start[1], w.end[1]) < 11.0}
    assert near == {14.52}


def test_merging_the_scan_keeps_every_plan_wall_length():
    # 스캔에 맞출 때는 도면을 통째로 돌려 옮기기만 한다: 벽 길이는 도면 그대로 (10 mm 안)
    plan = {w.wall_id: math.dist(w.start, w.end) for w in _home("house-plan").walls}
    merged = {w.wall_id[1:]: math.dist(w.start, w.end) for w in _home("house-merged").walls if w.wall_id.startswith("f")}
    assert set(merged) == set(plan)
    assert {i: round(abs(plan[i] - merged[i]), 4) for i in plan if abs(plan[i] - merged[i]) > 0.010} == {}


def test_scanned_walls_that_butt_at_a_face_grow_only_the_wall_that_falls_short():
    # 우리 집 스캔 w2·w9·w10: 스캔은 벽 끝이 상대 벽 면에 닿게 잰다 (가운데 줄 끝이 만나지 않는다). w10은 2 cm 조각.
    # 예전 모서리 메우기는 w9를 양쪽으로 0.159 m씩 늘여 6.800 m 벽이 3D에서 7.118 m가 됐다.
    # w2가 w9 바깥 면에 19 mm 못 미쳐 꼭짓점이 파여 보였다 (지예 12-21: 딱 직각으로): 덜 늘여도 되는 w2만 그만큼 늘인다
    r = room(W("w2", (-5.6003, -1.172), (-5.5972, -6.7424), 0.16, 2.3133),
             W("w9", (-5.5183, -6.6722), (1.2814, -6.7457), 0.1795, 2.3133),
             W("w10", (1.3605, -6.6559), (1.3605, -6.6755), 0.16, 2.21))
    boxes = {b["name"]: b for b in boxes_for_room(r) if b["kind"] == "wall"}
    more = {w.wall_id: boxes[w.wall_id]["size"][0] - math.dist(w.start, w.end) for w in r.walls}
    assert more["w9"] == pytest.approx(0, abs=1e-6) and more["w10"] == pytest.approx(0, abs=1e-6)
    assert 0.015 < more["w2"] < 0.022
    assert corner_notches(slabs_of_boxes(boxes.values()), GAP_M) == []


def test_corner_left_by_a_moved_wall_is_filled():
    # 벽을 옮기고 나면 두 벽 가운데 줄 끝이 한 점에서 안 만난다 (우리 집 w17을 0.3 m 옮긴 뒤 w28·w52, 9 cm 파임)
    r = room(W("w28", (10.97, 0.207), (14.52, 0.207), 0.28, 1.2), W("w52", (10.97, 0.3), (10.97, 0.661), 0.2))
    slabs = slabs_of_boxes(boxes_for_room(r))
    assert corner_notches(slabs, GAP_M) == []
    boxes = {b["name"]: b["size"][0] for b in boxes_for_room(r) if b["kind"] == "wall"}
    assert boxes["w28"] - 3.55 <= 0.1 + 1e-6 and boxes["w52"] - 0.361 <= 0.093 + 0.14 + 1e-6


def test_drawn_walls_meeting_in_an_l_fill_the_outer_corner():
    # 직접 그린 벽(decor:wall) 둘이 ㄱ자로 만나면 바깥 귀퉁이가 비어 보였다 (지예 12-21). 그린 길이(size_m)는 그대로 두고 3D 상자만 늘인다
    r = room(W("w1", (0, 0), (6, 0)))
    a = {"placement_id": "a", "sku": "decor:wall", "center_xz": [2, 3], "yaw_rad": math.pi / 2, "size_m": [2.0, 2.4, 0.1]}
    b = {"placement_id": "b", "sku": "decor:wall", "center_xz": [3, 4], "yaw_rad": math.pi, "size_m": [2.0, 2.4, 0.1]}
    boxes = [x for x in boxes_for_room(r, {"placements": [a, b]}) if x["kind"] == "product"]
    walls = [{**x, "kind": "wall", "name": f"p{i}"} for i, x in enumerate(boxes)]
    assert corner_notches(slabs_of_boxes(walls), GAP_M) == []
    assert a["size_m"] == [2.0, 2.4, 0.1]


def test_wall_is_not_stretched_past_a_short_wall_that_does_not_span_the_corner():
    # 긴 벽 끝 옆에 2 cm 조각이 있다고 긴 벽을 그 조각 '바깥 면'까지 늘이지 않는다
    r = room(W("w1", (0, 0), (4, 0)), W("w2", (4.08, 0.01), (4.08, -0.01), 0.16))
    boxes = {b["name"]: b for b in boxes_for_room(r) if b["kind"] == "wall"}
    assert boxes["w1"]["size"][0] == 4


@pytest.mark.parametrize("name", ["house-plan", "house-merged", "house-scan"])
def test_our_home_3d_walls_grow_only_by_the_corner_square(name):
    # 3D 벽 상자는 room.json 벽보다 모서리마다 상대 벽 두께의 반까지만 길다. 스캔 집은 못 미친 만큼(2 cm 안)만
    home = _home(name)
    half = max((w.thickness_m or 0.1) for w in home.walls) / 2
    boxes = {b["name"]: b["size"][0] for b in boxes_for_room(home) if b["kind"] == "wall"}
    more = {w.wall_id: round(boxes[w.wall_id] - math.dist(w.start, w.end), 4) for w in home.walls}
    limit = 0.02 if name == "house-scan" else 2 * half
    assert {i: d for i, d in more.items() if d > limit + 0.006} == {}


def test_straight_line_with_two_numbers_splits_at_the_wall_running_through_the_doors():
    """집도면 현관 옆 세로벽 그대로 (2026-12-14): 위 14,520 · 아래 14,700. 그림에서 현관문(244 ~ 274 px)과 침실3 문(281 ~ 302 px)은
    한 끊긴 자리로 찾히고, 그 사이를 침실3 윗벽(277.6 px)이 가로질러 지난다. 그 벽 자리에서 나누고 끊긴 자리도 둘로 나눈다"""
    wall = PxWall(False, 409.1, 62.5, 426.5, 6.2, [(244.0, 302.0, True)])
    ax = _Axis([Knot(51.5, 0, "top", 19860), Knot(409.5, 14520, "top", 19860), Knot(409.5, 14700, "bottom", 19860),
                Knot(538.5, 19860, "top", 19860)], 40.8)
    through = PxWall(True, 277.6, 367, 538, 6.8, [(376.0, 401.0, True)])
    one_side = PxWall(True, 223.5, 409.1, 428, 7)       # 현관 윗벽: 오른쪽에서만 와 닿는다
    balcony = [PxWall(True, 388, 318, 409.1, 4), PxWall(True, 388, 409.1, 538, 4)]  # 아래쪽 네 칸 모서리 (문에서 멀다)
    warn = []
    out = _split_conflicts([wall, through, one_side, *balcony], ax, _Axis([], 40.8), warn)
    pieces = [w for w in out if not w.horiz]
    assert [(p.a, p.b) for p in pieces] == [(62.5, 277.6), (277.6, 426.5)]
    assert pieces[0].gaps[0][:2] == (244.0, 277.6 - 3.4) and pieces[1].gaps[0][:2] == (277.6 + 3.4, 302.0)
    assert "모서리에서 나눠" in warn[0]


def test_straight_line_with_two_numbers_and_no_four_way_corner_stays_straight():
    wall = PxWall(False, 409.1, 62.5, 426.5, 6.2, [(244.0, 274.0, True)])
    ax = _Axis([Knot(51.5, 0, "top", 19860), Knot(409.5, 14520, "top", 19860), Knot(409.5, 14700, "bottom", 19860),
                Knot(538.5, 19860, "top", 19860)], 40.8)
    out = _split_conflicts([wall, PxWall(True, 223.5, 409.1, 428, 7)], ax, _Axis([], 40.8), [])
    assert [w for w in out if not w.horiz] == [wall]
