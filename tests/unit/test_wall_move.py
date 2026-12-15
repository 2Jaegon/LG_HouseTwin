"""발코니 확장: 벽 하나를 수직으로 옮기면 닿은 벽이 늘고 줄고, 새시까지 밀면 합쳐진다 (worker/wall_edit.move_wall)."""
import pytest

from core.models import MeasuredDims, Opening, Room, ScannedDims, Wall
from worker.wall_edit import move_wall, moved_points, outward, set_wall_height


def wall(wid, a, b, t=0.2, h=2.4):
    length = round(((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5, 3)
    return Wall(wall_id=wid, start=a, end=b, thickness_m=t, scanned=ScannedDims(length_m=length, height_m=h))


def op(oid, wid, offset, kind="door", width=0.9, h=2.1, sill=0.0):
    return Opening(opening_id=oid, type=kind, wall_id=wid, offset_m=offset, width_m=width, height_m=h, sill_m=sill)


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
    after, info = move_wall(room, "w3", 1.5)
    assert "w7" not in {w.wall_id for w in after.walls} and "w7" in info["removed"]
    c1 = next(o for o in after.openings if o.opening_id == "c1")
    assert c1.wall_id == "w3" and c1.offset_m == pytest.approx(2.1)  # x 1.0~1.9 → w3(x 4 → 0)의 2.1 m


def test_wall_running_past_the_moved_wall_keeps_only_the_part_beyond_it():
    # 나란한 벽이 옮긴 벽 끝 너머로 이어지면 겹친 만큼만 줄이고, 너머의 문·창은 제자리
    walls = [wall("w1", (0, 0), (4, 0)), wall("w2", (4, 0), (4, 3)), wall("w3", (4, 3), (0, 3)), wall("w4", (0, 3), (0, 0)),
             wall("w5", (0, 3), (0, 4.5)), wall("w6", (4, 3), (4, 4.5)), wall("w7", (-2, 4.5), (2, 4.5))]
    room = Room(source="floorplan_image", walls=walls, openings=[op("c1", "w7", 0.3, "window", 1.0, 1.2, 0.9),
                                                                 op("c2", "w7", 2.6, "window", 1.0, 1.2, 0.9)])
    after, info = move_wall(room, "w3", 1.5)
    assert ends(after, "w7") == [(-2, 4.5), (0, 4.5)] and "w7" in info["stretched"]
    got = {o.opening_id: o for o in after.openings}
    assert (got["c1"].wall_id, got["c1"].offset_m) == ("w7", pytest.approx(0.3))
    assert (got["c2"].wall_id, got["c2"].offset_m) == ("w3", pytest.approx(2.4))  # x 0.6~1.6 → w3의 2.4~3.4 m


def test_window_carried_out_with_the_sash_stays_on_it():
    room = balcony(openings=[op("v1", "w3", 1.0, "window", 1.5, 1.2, 0.9)])
    after, info = move_wall(room, "w3", 2.0)  # 새시와 합친 뒤 새시째 0.5 m 더
    assert info["carried"] == "w7"
    v = next(o for o in after.openings if o.opening_id == "v1")
    assert v.wall_id == "w7" and v.offset_m == pytest.approx(1.5) and after.wall("w7").start[1] == 5.0


def rail_balcony(openings=(), rail=((0, 4.5), (4, 4.5)), h=1.2):
    """balcony()의 새시 자리가 천장까지 안 닿는 난간벽(도면 발코니 난간 1.2 m · 창 밖 턱 0.3 m)"""
    return Room(source="floorplan_image", openings=list(openings), walls=[
        wall("w7", *rail, t=0.15, h=h) if w.wall_id == "w7" else w for w in balcony().walls])


@pytest.mark.parametrize("h", [1.2, 0.3])
def test_wall_pushed_onto_a_low_rail_stands_there_instead_of_the_rail(h):
    # 12-14: 벽을 발코니까지 확장했는데 창만 옮겨 가고 벽은 낮은 발코니 난간 그대로였다. 옮긴 벽이 남고 난간이 없어진다
    room = rail_balcony([op("d1", "w3", 0.1), op("v1", "w3", 1.0, "window", 2.4)], h=h)
    after, info = move_wall(room, "w3", 1.5)
    assert {w.wall_id for w in after.walls} == {"w1", "w2", "w3", "w4"}
    w3 = after.wall("w3")
    assert ends(after, "w3") == [(4, 4.5), (0, 4.5)] and (w3.scanned.height_m, w3.thickness_m) == (2.4, 0.2)
    assert [(o.opening_id, o.wall_id, o.offset_m) for o in after.openings] == [("v1", "w3", 1.0)]  # 발코니로 나가던 문은 없어진다
    assert info["merged"] and info["merged_into"] is None and info["absorbed"] == ["w7"] and "w7" in info["removed"]


def test_rail_shared_with_the_next_balconies_stays_low_there():
    # 난간이 양옆 발코니까지 한 줄이면 겹친 자리만 없어지고 양옆은 낮은 난간 그대로, 그 위 창도 제자리
    room = rail_balcony([op("c1", "w7", 0.5, "window", 1.0, 0.5, 0.3), op("c2", "w7", 6.5, "window", 1.0, 0.5, 0.3)], rail=((-2, 4.5), (7, 4.5)))
    after, info = move_wall(room, "w3", 1.5)
    [new] = info["added"]
    rails = {tuple(ends(after, i)): (i, after.wall(i).scanned.height_m, after.wall(i).scanned.length_m) for i in ("w7", new)}
    left, right = ((-2, 4.5), (0, 4.5)), ((4, 4.5), (7, 4.5))
    assert {k: v[1:] for k, v in rails.items()} == {left: (1.2, 2.0), right: (1.2, 3.0)}
    assert after.wall("w3").scanned.height_m == 2.4
    got = {o.opening_id: (o.wall_id, o.offset_m) for o in after.openings}
    assert got == {"c1": (rails[left][0], pytest.approx(0.5)), "c2": (rails[right][0], pytest.approx(0.5))}  # 집에서 제자리


def test_rail_taped_lower_than_the_wall_counts_as_low():
    room = balcony()
    room = room.model_copy(update={"walls": [w.model_copy(update={"measured": MeasuredDims(height_m=1.1)}) if w.wall_id == "w7" else w for w in room.walls]})
    assert move_wall(room, "w3", 1.5)[1]["absorbed"] == ["w7"]


def test_wall_pushed_past_a_low_rail_goes_on_by_itself():
    room = rail_balcony([op("v1", "w3", 1.0, "window", 2.4)])
    after, info = move_wall(room, "w3", 2.0)
    assert ends(after, "w3") == [(4, 5), (0, 5)] and after.wall("w3").scanned.height_m == 2.4
    assert {w.wall_id for w in after.walls} == {"w1", "w2", "w3", "w4"} and info["carried"] == "w7"
    assert ends(after, "w2") == [(4, 0), (4, 5)]
    assert [(o.opening_id, o.wall_id) for o in after.openings] == [("v1", "w3")]


def test_low_wall_pushed_to_a_full_sash_still_merges_into_the_sash():
    room = balcony()
    room = room.model_copy(update={"walls": [wall("w3", (4, 3), (0, 3), h=1.2) if w.wall_id == "w3" else w for w in room.walls]})
    after, info = move_wall(room, "w3", 1.5)
    assert info["merged_into"] == "w7" and after.wall("w7").scanned.height_m == 2.4


def test_moving_inward_past_the_end_of_a_side_wall_is_refused():
    with pytest.raises(ValueError):
        move_wall(balcony(), "w3", -3.5)


def test_a_wall_continuing_on_the_same_line_gets_a_short_wall_to_close_the_gap():
    walls = [wall("wa", (0, 0), (2, 0)), wall("wb", (2, 0), (4, 0)), wall("w2", (4, 0), (4, 3)),
             wall("w3", (4, 3), (0, 3)), wall("w4", (0, 3), (0, 0))]
    room = Room(source="floorplan_image", walls=walls)
    after, info = move_wall(room, "wa", 0.5)  # 바깥(-y)으로
    assert ends(after, "wa") == [(0, -0.5), (2, -0.5)]
    assert ends(after, "w4") == [(0, 3), (0, -0.5)]
    assert ends(after, "wb") == [(2, 0), (4, 0)]
    [jog] = info["added"]
    assert sorted(ends(after, jog)) == [(2, -0.5), (2, 0)] and after.wall(jog).thickness_m == 0.2


def test_wall_ending_on_a_wall_that_stays_does_not_follow():
    """T자: 옮기는 벽 끝에 선 칸막이가 그대로 남는 옆 벽에도 닿아 있으면 따라오지 않는다"""
    walls = [wall("wa", (0, 0), (2, 0)), wall("wb", (2, 0), (4, 0)), wall("w2", (4, 0), (4, 3)),
             wall("w3", (4, 3), (0, 3)), wall("w4", (0, 3), (0, 0)), wall("wc", (2, 0), (2, 3), t=0.1)]
    after, _ = move_wall(Room(source="floorplan_image", walls=walls), "wa", 0.5)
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
