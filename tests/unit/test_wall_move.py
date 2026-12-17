"""발코니 확장: 벽 하나를 수직으로 옮기면 닿은 벽이 늘고 줄고, 새시까지 밀면 합쳐진다 (worker/wall_edit.move_wall)."""
import pytest

from core.models import MeasuredDims, Opening, Room, RoomLabel, ScannedDims, Wall
from worker.wall_edit import move_wall, moved_points, moved_ring, outward, set_wall_height


def wall(wid, a, b, t=0.2, h=2.4):
    length = round(((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5, 3)
    return Wall(wall_id=wid, start=a, end=b, thickness_m=t, scanned=ScannedDims(length_m=length, height_m=h))


def op(oid, wid, offset, kind="door", width=0.9, h=2.1, sill=0.0):
    return Opening(opening_id=oid, type=kind, wall_id=wid, offset_m=offset, width_m=width, height_m=h, sill_m=sill)


BIG = [(-9, -9), (9, -9), (9, 9), (-9, 9)]  # 테두리와 상관없는 규칙을 보는 시험: 집 테두리를 넉넉히 준다


def balcony(openings=(), floor=None):
    """4 × 3 m 거실(y 0~3) 위로 1.5 m 발코니(y 3~4.5). w3이 거실·발코니 사이 벽, w7이 새시"""
    walls = [wall("w1", (0, 0), (4, 0)), wall("w2", (4, 0), (4, 3)), wall("w3", (4, 3), (0, 3)), wall("w4", (0, 3), (0, 0)),
             wall("w5", (0, 3), (0, 4.5)), wall("w6", (4, 3), (4, 4.5)), wall("w7", (0, 4.5), (4, 4.5))]
    return Room(source="floorplan_image", walls=walls, openings=list(openings), floor=floor)


def ends(room, wid):
    w = room.wall(wid)
    return [tuple(round(v, 3) for v in w.start), tuple(round(v, 3) for v in w.end)]


def test_outward_points_away_from_the_middle_of_the_house():
    room = balcony()
    assert outward(room, "w3") == pytest.approx((0, 1))
    assert outward(room, "w1") == pytest.approx((0, -1))


def test_moving_the_balcony_wall_out_stretches_the_room_walls_and_shrinks_the_balcony_sides():
    room = balcony(openings=[op("d1", "w3", 1.0)])
    after, info = move_wall(room, "w3", 1.0)
    assert ends(after, "w3") == [(4, 4), (0, 4)]
    assert ends(after, "w2") == [(4, 0), (4, 4)] and after.wall("w2").scanned.length_m == 4.0
    assert ends(after, "w4") == [(0, 4), (0, 0)]
    assert ends(after, "w5") == [(0, 4), (0, 4.5)] and after.wall("w5").scanned.length_m == 0.5
    assert ends(after, "w6") == [(4, 4), (4, 4.5)]
    assert [o.opening_id for o in after.openings] == ["d1"] and after.openings[0].offset_m == 1.0  # 문은 벽과 같이 간다
    assert info["merged"] is False and set(info["stretched"]) == {"w2", "w4", "w5", "w6"}


def test_pushing_the_wall_to_the_sash_merges_the_balcony_into_the_room():
    room = balcony(openings=[op("d1", "w3", 1.0), op("c1", "w7", 0.5, "window", 3.0, 1.2, 0.9)])
    after, info = move_wall(room, "w3", 1.5)
    ids = {w.wall_id for w in after.walls}
    assert ids == {"w1", "w2", "w4", "w7"}  # 옮긴 벽은 새시와 겹쳐 없어지고, 발코니 옆벽은 0이 되어 없어진다
    assert ends(after, "w2") == [(4, 0), (4, 4.5)] and ends(after, "w4") == [(0, 4.5), (0, 0)]
    assert [o.opening_id for o in after.openings] == ["c1"]  # 발코니 문은 없어지고 새시 창은 남는다 (창만 새시로 옮겨 간다)
    assert info["merged"] is True and set(info["removed"]) == {"w3", "w5", "w6"}


def test_window_on_the_wall_pushed_to_the_sash_moves_onto_the_sash():
    # 지예 (12-14): 안쪽 벽과 창을 바깥 발코니 벽까지 옮기면 벽이 합쳐지며 창까지 없어졌다. 창은 바깥 줄로 가야 한다.
    # 그 자리의 새시 창은 옮겨 온 창이 차지하고(문·창 자리 대체 규칙), 안 겹치는 새시 창은 그대로
    room = balcony(openings=[op("v1", "w3", 1.0, "window", 1.5, 1.2, 0.9), op("c1", "w7", 2.0, "window", 1.5, 2.0, 0.2),
                             op("c2", "w7", 0.2, "window", 0.6, 2.0, 0.2)])
    after, info = move_wall(room, "w3", 1.5)
    assert info["merged"] and info["merged_into"] == "w7"
    got = {o.opening_id: o for o in after.openings}
    assert set(got) == {"v1", "c2"}
    v = got["v1"]
    assert v.wall_id == "w7" and v.offset_m == pytest.approx(1.5)  # w3의 1.0~2.5 m (x 3.0~1.5)는 w7의 1.5~3.0 m
    assert (v.width_m, v.height_m, v.sill_m) == (1.5, 1.2, 0.9)


def test_wall_pushed_onto_a_sash_in_two_pieces_leaves_one_wall_and_keeps_their_windows():
    # 지예 (12-14): 기존 벽이 있는 자리로 다른 벽을 옮겨 확장했는데 이전 벽이 남아 있다 (문이 있는 자리도 막혔다).
    # 새시가 두 토막이면 어느 한 토막도 벽을 다 덮지 않아 합치지 않고 두 벽이 겹쳐 남았다. 겹친 자리는 옮긴 벽 하나만 남는다
    walls = [wall("w1", (0, 0), (4, 0)), wall("w2", (4, 0), (4, 3)), wall("w3", (4, 3), (0, 3)), wall("w4", (0, 3), (0, 0)),
             wall("w5", (0, 3), (0, 4.5)), wall("w6", (4, 3), (4, 4.5)), wall("w7a", (0, 4.5), (2, 4.5)), wall("w7b", (2, 4.5), (4, 4.5))]
    room = Room(source="floorplan_image", walls=walls, openings=[
        op("d1", "w3", 1.5), op("v1", "w3", 1.8, "window", 0.6, 1.2, 0.9),
        op("c1", "w7a", 0.5, "door", 1.0), op("c2", "w7b", 0.3, "window", 1.2, 2.0, 0.2)])
    after, info = move_wall(room, "w3", 1.5)
    assert {w.wall_id for w in after.walls} == {"w1", "w2", "w3", "w4"}
    assert info["merged"] and {"w7a", "w7b"} <= set(info["removed"])
    got = {o.opening_id: o for o in after.openings}
    assert set(got) == {"v1", "c1", "c2"}  # 옮긴 벽의 발코니 문(d1)만 없어진다
    # w3은 x 4 → 0. 새시 문 c1(x 0.5~1.5)은 w3의 2.5 m, 창 c2(x 2.3~3.5)는 0.5 m. 크기는 그대로
    assert (got["c1"].wall_id, got["c1"].offset_m, got["c1"].width_m) == ("w3", pytest.approx(2.5), 1.0)
    assert (got["c2"].wall_id, got["c2"].offset_m, got["c2"].height_m) == ("w3", pytest.approx(0.5), 2.0)
    assert got["v1"].wall_id == "w3" and got["v1"].offset_m == pytest.approx(1.8)


def test_wall_pushed_onto_a_shorter_wall_with_a_door_takes_its_place_and_its_door():
    # 옮긴 벽보다 짧은 나란한 벽(우리 집 주방 발코니 새시는 덕트 칸만큼 짧다): 겹친 벽은 없어지고 그 문은 옮긴 벽에 남는다
    walls = [wall("w1", (0, 0), (4, 0)), wall("w2", (4, 0), (4, 3)), wall("w3", (4, 3), (0, 3)), wall("w4", (0, 3), (0, 0)),
             wall("w5", (0, 3), (0, 4.5)), wall("w6", (4, 3), (4, 4.5)), wall("w7", (0, 4.5), (3, 4.5)), wall("w8", (3, 4.5), (3, 4.0))]
    room = Room(source="floorplan_image", walls=walls, openings=[op("c1", "w7", 1.0)])
    after, info = move_wall(room, "w3", 1.5, outline=BIG)
    assert "w7" not in {w.wall_id for w in after.walls} and "w7" in info["removed"]
    c1 = next(o for o in after.openings if o.opening_id == "c1")
    assert c1.wall_id == "w3" and c1.offset_m == pytest.approx(2.1)  # x 1.0~1.9 → w3(x 4 → 0)의 2.1 m


def test_wall_running_past_the_moved_wall_keeps_only_the_part_beyond_it():
    # 나란한 벽이 옮긴 벽 끝 너머로 이어지면 겹친 만큼만 줄이고, 너머의 문·창은 제자리
    walls = [wall("w1", (0, 0), (4, 0)), wall("w2", (4, 0), (4, 3)), wall("w3", (4, 3), (0, 3)), wall("w4", (0, 3), (0, 0)),
             wall("w5", (0, 3), (0, 4.5)), wall("w6", (4, 3), (4, 4.5)), wall("w7", (-2, 4.5), (2, 4.5))]
    room = Room(source="floorplan_image", walls=walls, openings=[op("c1", "w7", 0.3, "window", 1.0, 1.2, 0.9),
                                                                 op("c2", "w7", 2.6, "window", 1.0, 1.2, 0.9)])
    after, info = move_wall(room, "w3", 1.5, outline=BIG)
    assert ends(after, "w7") == [(-2, 4.5), (0, 4.5)] and "w7" in info["stretched"]
    got = {o.opening_id: o for o in after.openings}
    assert (got["c1"].wall_id, got["c1"].offset_m) == ("w7", pytest.approx(0.3))
    assert (got["c2"].wall_id, got["c2"].offset_m) == ("w3", pytest.approx(2.4))  # x 0.6~1.6 → w3의 2.4~3.4 m


def test_moving_inward_past_the_end_of_a_side_wall_is_refused():
    with pytest.raises(ValueError):
        move_wall(balcony(), "w3", -3.5)


def test_a_wall_continuing_on_the_same_line_gets_a_short_wall_to_close_the_gap():
    walls = [wall("wa", (0, 0), (2, 0)), wall("wb", (2, 0), (4, 0)), wall("w2", (4, 0), (4, 3)),
             wall("w3", (4, 3), (0, 3)), wall("w4", (0, 3), (0, 0))]
    room = Room(source="floorplan_image", walls=walls)
    after, info = move_wall(room, "wa", 0.5, outline=BIG)  # 바깥(-y)으로
    assert ends(after, "wa") == [(0, -0.5), (2, -0.5)]
    assert ends(after, "w4") == [(0, 3), (0, -0.5)]
    assert ends(after, "wb") == [(2, 0), (4, 0)]
    [jog] = info["added"]
    assert sorted(ends(after, jog)) == [(2, -0.5), (2, 0)] and after.wall(jog).thickness_m == 0.2


def test_wall_ending_on_a_wall_that_stays_does_not_follow():
    """T자: 옮기는 벽 끝에 선 칸막이가 그대로 남는 옆 벽에도 닿아 있으면 따라오지 않는다"""
    walls = [wall("wa", (0, 0), (2, 0)), wall("wb", (2, 0), (4, 0)), wall("w2", (4, 0), (4, 3)),
             wall("w3", (4, 3), (0, 3)), wall("w4", (0, 3), (0, 0)), wall("wc", (2, 0), (2, 3), t=0.1)]
    after, _ = move_wall(Room(source="floorplan_image", walls=walls), "wa", 0.5, outline=BIG)
    assert ends(after, "wc") == [(2, 0), (2, 3)]


def test_opening_on_a_stretched_wall_stays_where_it_was():
    room = balcony(openings=[op("c2", "w4", 1.0, "window", 1.0, 1.2, 0.9)])  # w4는 (0,3)에서 시작: 창은 y 2~1
    after, _ = move_wall(room, "w3", 1.0)
    assert after.openings[0].offset_m == 2.0


def test_stretched_wall_forgets_its_taped_length_but_keeps_the_height():
    room = balcony()
    walls = [w.model_copy(update={"measured": MeasuredDims(length_m=3.0, height_m=2.3, by="customer")}) if w.wall_id == "w2" else w
             for w in room.walls]
    after, _ = move_wall(room.model_copy(update={"walls": walls}), "w3", 1.0)
    assert after.wall("w2").measured.length_m is None and after.wall("w2").measured.height_m == 2.3


def test_floor_outline_on_the_moved_wall_moves_with_it():
    room = balcony(floor=[(0, 0), (4, 0), (4, 3), (0, 3)])
    after, _ = move_wall(room, "w3", 1.0)
    assert [tuple(p) for p in after.floor] == [(0, 0), (4, 0), (4, 4), (0, 4)]


def test_moved_points_leaves_points_off_the_wall_alone():
    w = wall("w3", (4, 3), (0, 3))
    assert moved_points([(0, 0), (2, 3.05), (6, 3)], w, (0, 1)) == [(0, 0), (2, 4.05), (6, 3)]


def test_ring_of_a_room_touching_only_the_end_of_the_wall_keeps_its_shape():
    # 지예 (12-15): 벽을 옮기니 영역이 바닥이 아니라 집 밖 이상한 곳을 사다리꼴로 잡았다.
    # 옮긴 벽 끝에 모서리만 닿은 옆 방은 그 모서리만 끌려가 사다리꼴이 됐다. 벽을 따라 놓인 변이 있는 방만 같이 옮긴다
    w = wall("w3", (4, 3), (0, 3))
    beside = [(-3, 3), (0, 3), (0, 6), (-3, 6)]  # 왼쪽 옆 방: (0, 3) 모서리만 벽 끝에 닿는다
    assert moved_ring(beside, w, (0, 1)) == [(-3, 3), (0, 3), (0, 6), (-3, 6)]
    room = [(0, 0), (4, 0), (4, 3), (0, 3)]  # 벽을 따라 놓인 방은 그 변이 같이 간다
    assert moved_ring(room, w, (0, 1)) == [(0, 0), (4, 0), (4, 4), (0, 4)]


def test_wall_stopped_at_the_face_of_the_sash_still_merges_with_it():
    # 지예 (12-15): 창 있는 벽을 발코니 쪽으로 옮기니 창만 따라가고 발코니 벽(새시)은 그대로 남았다.
    # 끌어 놓으면 새시 면(가운데 줄에서 두 벽 두께 반씩 앞)에 붙어, 합치는 줄(5 cm)에 못 미쳤다. 바깥벽 앞에 붙으면 그 줄로 합친다
    room = balcony(openings=[op("v1", "w3", 1.0, "window", 1.5, 1.2, 0.9)])
    after, info = move_wall(room, "w3", 1.3)
    assert info["merged"] and info["merged_into"] == "w7" and {w.wall_id for w in after.walls} == {"w1", "w2", "w4", "w7"}
    assert [o.opening_id for o in after.openings if o.wall_id == "w7"] == ["v1"]  # 창은 새시 줄로


def test_wall_stopped_short_of_the_sash_face_leaves_the_balcony():
    room = balcony()
    after, info = move_wall(room, "w3", 1.2)  # 새시 면보다 10 cm 앞: 좁은 발코니가 남는다
    assert "w7" in {w.wall_id for w in after.walls} and not info["absorbed"]


def _height(w):
    return (w.measured.height_m if w.measured and w.measured.height_m else None) or w.scanned.height_m


def test_wall_pushed_onto_a_waist_high_sash_keeps_its_full_height():
    # 지예 (12-15): 창 있는 벽을 발코니로 옮기니 허리 높이 발코니 벽(새시 아래벽)에 창만 들어갔다.
    # 합친 자리는 옮긴 벽 높이(천장까지)로 선다
    room = balcony(openings=[op("v1", "w3", 1.0, "window", 1.5, 2.1, 0.0)])
    room = room.model_copy(update={"walls": [wall("w7", (0, 4.5), (4, 4.5), h=1.2) if w.wall_id == "w7" else w for w in room.walls]})
    after, info = move_wall(room, "w3", 1.5)
    line = [w for w in after.walls if abs(w.start[1] - 4.5) < 1e-6 and abs(w.end[1] - 4.5) < 1e-6]
    assert [w.wall_id for w in line] == ["w7"] and _height(line[0]) == 2.4
    assert [(o.opening_id, o.wall_id) for o in after.openings] == [("v1", "w7")]


def test_longer_waist_high_sash_is_raised_only_where_the_wall_came():
    # 새시가 옮긴 벽보다 길면 벽이 온 자리만 높이고, 벽 너머 새시는 허리 높이 그대로 (그 자리 새시 창도 그대로)
    walls = [wall("w1", (0, 0), (4, 0)), wall("w2", (4, 0), (4, 3)), wall("w3", (4, 3), (0, 3)), wall("w4", (0, 3), (0, 0)),
             wall("w5", (0, 3), (0, 4.5)), wall("w6", (4, 3), (4, 4.5)), wall("w7", (-2, 4.5), (6, 4.5), h=1.2)]
    room = Room(source="floorplan_image", walls=walls, openings=[op("c1", "w7", 0.5, "window", 1.0, 1.0, 0.1), op("c2", "w7", 6.5, "window", 1.0, 1.0, 0.1)])
    after, info = move_wall(room, "w3", 1.5)
    line = sorted((w for w in after.walls if abs(w.start[1] - 4.5) < 1e-6 and abs(w.end[1] - 4.5) < 1e-6), key=lambda w: min(w.start[0], w.end[0]))
    assert [(sorted([w.start[0], w.end[0]]), _height(w)) for w in line] == [([-2, 0], 1.2), ([0, 4], 2.4), ([4, 6], 1.2)]
    host = {o.opening_id: after.wall(o.wall_id) for o in after.openings}
    assert sorted([host["c1"].start[0], host["c1"].end[0]]) == [-2, 0] and sorted([host["c2"].start[0], host["c2"].end[0]]) == [4, 6]
    for o in after.openings:  # 창은 집에서 제자리
        w = after.wall(o.wall_id)
        ux = 1 if w.end[0] > w.start[0] else -1
        assert w.start[0] + ux * o.offset_m == pytest.approx({"c1": -1.5, "c2": 4.5}[o.opening_id] if ux > 0 else {"c1": -0.5, "c2": 5.5}[o.opening_id])


def test_unknown_wall_and_too_far_are_refused():
    with pytest.raises(KeyError):
        move_wall(balcony(), "w99", 1.0)
    with pytest.raises(ValueError):
        move_wall(balcony(), "w3", 0.0)


def test_lowering_a_wall_trims_its_windows_and_drops_what_no_longer_fits():
    room = balcony(openings=[op("d1", "w3", 0.2), op("c1", "w3", 2.0, "window", 1.2, 1.2, 0.9)])
    after, gone = set_wall_height(room, "w3", 1.2)
    assert after.wall("w3").scanned.height_m == 1.2
    assert gone == ["c1"]  # 창 아래 900에서 1,200 벽 위까지 30 cm도 안 남는다
    assert after.openings[0].opening_id == "d1" and after.openings[0].height_m == pytest.approx(1.15)


def test_wall_height_must_be_sensible():
    with pytest.raises(ValueError):
        set_wall_height(balcony(), "w3", 0.05)
    with pytest.raises(ValueError):
        set_wall_height(balcony(), "w3", 6.0)


def test_door_on_a_side_wall_that_shrinks_away_moves_onto_the_wall_that_now_runs_there():
    """발코니 옆벽(w5)이 0이 되어 없어져도, 늘어난 방 벽(w4 줄)이 그 자리를 덮으면 그 문은 그 벽으로 옮겨 간다"""
    walls = [wall("w1", (0, 0), (4, 0)), wall("w2", (4, 0), (4, 3)), wall("w3", (4, 3), (0, 3)), wall("w4", (0, 0), (0, 3)),
             wall("w5", (0, 3), (0, 4.5)), wall("w6", (4, 3), (4, 4.5)), wall("w7", (0, 4.5), (4, 4.5))]
    room = Room(source="floorplan_image", walls=walls, openings=[op("d9", "w5", 0.3)])
    after, info = move_wall(room, "w3", 1.5)
    [d] = after.openings
    assert d.wall_id == "w4" and d.offset_m == pytest.approx(3.3)


def test_moved_wall_does_not_add_a_joining_wall_where_a_wall_already_stands():
    # 지예 (12-15): 주방 벽을 새시 쪽으로 옮기면 같은 줄 옆 벽(a)과 벌어진 틈을 막는 벽을 새로 세웠는데, 그 자리에 옆 방 벽(s)이 이미 있었다.
    # 같은 자리에 벽이 두 개 생겨 다음에 옮길 때 '옆 벽 끝을 넘어가요'로 막혔다. 이미 벽이 서 있으면 새로 세우지 않는다
    def w(i, a, b):
        return Wall(wall_id=i, start=a, end=b, thickness_m=0.2, scanned=ScannedDims(length_m=1.0, height_m=2.4))
    room = Room(source="floorplan_image", walls=[
        w("a", (0, 3), (4, 3)), w("m", (4, 3), (8, 3)), w("r", (8, 3), (8, 9)), w("t", (8, 9), (0, 9)), w("l", (0, 9), (0, 3)),
        w("s", (4, 3), (4, 1)), w("r2", (8, 3), (8, 1)), w("b", (4, 1), (8, 1)), w("l2", (0, 3), (0, 1)), w("b2", (0, 1), (4, 1))])
    fixed, info = move_wall(room, "m", 1.0)
    assert info["added"] == []
    assert fixed.wall("s").start == (4, 3) and fixed.wall("s").end == (4, 1)


def test_short_move_still_closes_the_gap_next_to_a_same_line_wall():
    # 틈이 짧아도(10 cm) 옆에 수직으로 지나는 벽을 '이미 선 벽'으로 보지 않는다: 틈은 막는다
    def w(i, a, b):
        return Wall(wall_id=i, start=a, end=b, thickness_m=0.2, scanned=ScannedDims(length_m=1.0, height_m=2.4))
    room = Room(source="floorplan_image", walls=[
        w("a", (0, 3), (4, 3)), w("m", (4, 3), (8, 3)), w("r", (8, 3), (8, 9)), w("t", (8, 9), (0, 9)), w("l", (0, 9), (0, 3)),
        w("r2", (8, 3), (8, 1)), w("b", (4, 1), (8, 1)), w("l2", (0, 3), (0, 1)), w("b2", (0, 1), (4, 1))])
    fixed, info = move_wall(room, "m", 0.1)
    assert len(info["added"]) == 1


def test_door_on_the_wall_pushed_to_the_sash_moves_onto_the_sash_too():
    # 지예 (12-16): 확장하면 문·창이 사라진다. 주방-발코니 벽의 문 둘이 새시와 합칠 때 지워졌다 (발코니로 나가던 문은 없앤다던 규칙을 바꿈).
    # 문도 창처럼 새시 같은 자리로 간다. 새시의 그 자리에 원래 창·문이 있으면 그것이 남는다 (문이 바깥 창을 지우지 않는다)
    # 지예 (12-17): 새시가 도면 바깥 테두리면 거기엔 현관 말고 문이 있을 수 없다. 그래서 여기는 테두리가 넉넉한 집으로 본다
    room = balcony(openings=[op("d1", "w3", 1.0), op("d2", "w3", 2.5, width=1.2), op("c1", "w7", 3.3, "window", 0.6, 2.0, 0.2)])
    after, info = move_wall(room, "w3", 1.5, outline=BIG)
    assert info["merged_into"] == "w7"
    got = {o.opening_id: o for o in after.openings}
    assert set(got) == {"d1", "d2", "c1"}
    assert (got["d1"].wall_id, got["d1"].offset_m) == ("w7", pytest.approx(2.1))  # w3 1.0~1.9 m (x 3.0~2.1)
    assert (got["d2"].wall_id, got["d2"].offset_m, got["d2"].width_m) == ("w7", pytest.approx(0.3), 1.2)


def test_doors_that_end_up_on_the_outermost_wall_after_expanding_are_dropped_but_windows_stay():
    # 지예 (12-17): 확장했을 때 도면 최외곽 벽에는 현관 말고 문이 있을 수 없으니 문은 없앤다 (창은 그대로 새시로)
    room = balcony(openings=[op("d1", "w3", 1.0), op("v1", "w3", 2.5, "window", 1.0, 1.2, 0.9)])
    after, info = move_wall(room, "w3", 1.5)
    assert {o.opening_id for o in after.openings} == {"v1"}
    assert after.openings[0].wall_id == "w7"
    assert info["dropped_doors"] == ["d1"]


def test_door_already_on_the_outer_wall_stays_when_the_plan_names_no_entrance():
    # 현관 이름이 없으면(스캔만 한 집) 어느 문이 현관인지 모른다. 원래 바깥 벽에 있던 문은 현관일 수 있어 남긴다
    room = balcony(openings=[op("d1", "w3", 1.0), op("d7", "w7", 3.0)])
    after, info = move_wall(room, "w3", 1.5)
    assert {o.opening_id for o in after.openings} == {"d7"} and info["dropped_doors"] == ["d1"]


def test_expanding_short_of_the_outline_keeps_the_door():
    room = balcony(openings=[op("d1", "w3", 1.0)])
    after, info = move_wall(room, "w3", 1.0)
    assert [o.opening_id for o in after.openings] == ["d1"] and info["dropped_doors"] == []


def test_entrance_door_on_the_outer_wall_stays_when_a_wall_is_pushed_onto_it():
    # 현관 칸 안쪽 벽을 현관문이 난 바깥 벽까지 밀어도 현관문은 남는다. 옮긴 벽에서 온 문은 없앤다
    room = balcony(openings=[op("d1", "w3", 0.5), op("e1", "w7", 1.5)]).model_copy(
        update={"labels": [RoomLabel(text="현관", at=(2.0, 3.8))]})
    after, info = move_wall(room, "w3", 1.5)
    assert {o.opening_id for o in after.openings} == {"e1"} and info["dropped_doors"] == ["d1"]


def test_door_far_from_the_entrance_label_on_the_outer_wall_is_dropped():
    room = balcony(openings=[op("d7", "w7", 3.0)]).model_copy(update={"labels": [RoomLabel(text="현관", at=(-6.0, 1.0))]})
    after, info = move_wall(room, "w3", 1.5)
    assert after.openings == [] and info["dropped_doors"] == ["d7"]


def test_door_on_a_side_wall_where_the_moved_wall_now_ends_slides_along_instead_of_vanishing():
    # 지예 (12-16): 벽을 옮기면 그 벽 끝이 닿는 옆 벽의 문이 사라졌다. 문 자리를 0.6 m 넘게 비켜야 해서 지웠다.
    # 벽을 옮긴 것이니 그 벽에 빈자리가 있으면 거기로 비켜 남는다
    walls = [wall("a", (0, 0), (2, 0)), wall("x", (2, 0), (5, 0)), wall("p", (2, 0), (2, -3)),
             wall("l", (0, 0), (0, 4)), wall("t", (0, 4), (5, 4)), wall("r", (5, 4), (5, 0)),
             wall("l2", (0, 0), (0, -3)), wall("b", (0, -3), (5, -3)), wall("r2", (5, 0), (5, -3))]
    room = Room(source="floorplan_image", walls=walls, openings=[op("d1", "p", 0.8, width=1.2)])
    assert outward(room, "x") == pytest.approx((0, -1))
    after, _ = move_wall(room, "x", 1.4)  # x 끝이 p의 1.4 m 자리, 문(0.8~2.0 m) 한가운데에 닿는다
    [d] = [o for o in after.openings if o.opening_id == "d1"]
    assert d.wall_id == "p" and (d.offset_m + d.width_m <= 1.3 or d.offset_m >= 1.5)  # x 벽 면(1.3~1.5 m)을 비킨다


def test_wall_stops_at_the_sash_and_does_not_carry_it_out_of_the_house():
    # 지예 (12-16): 확장은 집의 원래 바깥 벽 너머로 가지 않게. 새시째 밖으로 미는 것(12-11)은 뺀다
    room = balcony(openings=[op("v1", "w3", 1.0, "window", 1.5, 1.2, 0.9)])
    with pytest.raises(ValueError, match="outside"):
        move_wall(room, "w3", 2.0)
    after, info = move_wall(room, "w3", 1.5)
    assert info["merged_into"] == "w7" and after.wall("w7").start[1] == 4.5


def test_outer_wall_cannot_be_pushed_out_but_comes_back_to_the_first_outline():
    room = balcony()
    with pytest.raises(ValueError, match="outside"):
        move_wall(room, "w7", 0.5)
    ring = [(0, 0), (4, 0), (4, 4.5), (0, 4.5)]
    inside, _ = move_wall(room, "w7", -0.5, outline=ring)
    back, _ = move_wall(inside, "w7", 0.5, outline=ring)  # 처음 테두리까지는 다시 나간다
    assert back.wall("w7").start[1] == 4.5
    with pytest.raises(ValueError, match="outside"):
        move_wall(inside, "w7", 0.7, outline=ring)


# 지예 12-16: 가장 먼 바깥 벽까지가 아니라 도면 테두리 밖으로 한 점도 못 나가게. 벽을 따라 25 cm마다 재던 점 사이·끝 20 cm는 안 봤다
NOTCH = [(0, 0), (4, 0), (4, 4.5), (2.05, 4.5), (2.05, 3.6), (1.95, 3.6), (1.95, 4.5), (0, 4.5)]  # 위에서 x 2 자리로 10 cm 폭 홈이 3.6까지 들어온다
CORNER = [(0, 0), (4, 0), (4, 3.6), (3.9, 3.6), (3.9, 4.5), (0, 4.5)]  # 오른쪽 끝 10 cm만 3.6에서 꺾인다


@pytest.mark.parametrize("ring", [NOTCH, CORNER])
def test_wall_stops_where_the_outline_dents_in_even_between_or_past_the_measured_points(ring):
    from worker.wall_edit import outline_reach
    room = balcony()
    assert outline_reach(ring, room.wall("w3"), (0, 1)) == pytest.approx(0.6)
    with pytest.raises(ValueError, match="outside"):
        move_wall(room, "w3", 0.7, outline=ring)


def test_small_overshoot_stops_on_the_outline_instead_of_going_past_it():
    ring = [(0, 0), (4, 0), (4, 4.0), (0, 4.0)]  # 새시(4.5)보다 안쪽이 도면 테두리
    room = balcony()
    after, _ = move_wall(room, "w3", 1.04, outline=ring)  # 붙여 주는 5 cm 안이면 넘어가지 않고 테두리에 선다
    assert after.wall("w3").start[1] == pytest.approx(4.0)


def test_wall_already_outside_the_outline_only_moves_back_in():
    from worker.wall_edit import outline_reach
    ring = [(0, 0), (4, 0), (4, 3.5), (0, 3.5)]  # 예전에 새시째 밖으로 민 집: 새시 w7(4.5)이 도면 밖에 있다
    room = balcony()
    assert outline_reach(ring, room.wall("w7"), (0, 1)) == 0
    with pytest.raises(ValueError, match="outside"):
        move_wall(room, "w7", 0.3, outline=ring)
    back, _ = move_wall(room, "w7", -1.0, outline=ring)
    assert back.wall("w7").start[1] == pytest.approx(3.5)
