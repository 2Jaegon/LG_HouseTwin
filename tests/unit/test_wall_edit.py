"""도면 벽 확인: 잘못 읽은 벽을 지우고 빠진 벽을 그린다 (worker/wall_edit.py)."""
import pytest

from core.models import MeasuredDims, Opening, Room, ScannedDims, Wall
from worker.tidy import NoRoom
from worker.wall_edit import edit_openings, edit_walls, log_edit, log_hang, replay


def wall(wid, a, b, t=0.2, h=2.4):
    length = round(((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5, 3)
    return Wall(wall_id=wid, start=a, end=b, thickness_m=t, scanned=ScannedDims(length_m=length, height_m=h))


def house(*extra, openings=()):
    """4 × 3 m 방: 바깥벽 4장"""
    outer = [wall("w1", (0, 0), (4, 0)), wall("w2", (4, 0), (4, 3)), wall("w3", (4, 3), (0, 3)), wall("w4", (0, 3), (0, 0))]
    return Room(source="floorplan_image", walls=[*outer, *extra], openings=list(openings))


def door(oid, wid, offset=1.0):
    return Opening(opening_id=oid, type="door", wall_id=wid, offset_m=offset, width_m=0.9, height_m=2.1)


def test_removed_wall_goes_away_with_its_doors():
    room = house(wall("w5", (2, 0), (2, 3), t=0.1), openings=[door("d1", "w5"), door("d2", "w1", 0.5)])
    after, added = edit_walls(room, {"w5"}, [])
    assert [w.wall_id for w in after.walls] == ["w1", "w2", "w3", "w4"]
    assert [o.opening_id for o in after.openings] == ["d2"]
    assert added == []


def test_new_wall_gets_a_fresh_id_and_a_length():
    room = house(wall("w9", (3, 0), (3, 3), t=0.1))
    after, added = edit_walls(room, {"w9"}, [((2.0, 0.0), (2.0, 3.0))])
    assert added == ["w10"]  # 지운 번호를 다시 쓰지 않는다
    new = after.wall("w10")
    assert new.start == (2.0, 0.0) and new.end == (2.0, 3.0) and new.scanned.length_m == 3.0


def test_new_partition_takes_the_thinnest_neighbour_and_the_tallest_height():
    room = house(wall("w5", (0, 1), (1, 1), t=0.12, h=2.4))
    room.walls[0].scanned.height_m = 1.2  # 위 벽은 난간
    after, [wid] = edit_walls(room, set(), [((1.0, 1.0), (1.0, 0.0))])
    new = after.wall(wid)
    assert new.thickness_m == 0.12 and new.scanned.height_m == 2.4


def test_wall_that_continues_another_looks_the_same():
    room = house(wall("w5", (2, 0), (2, 1), t=0.15, h=1.2))
    after, [wid] = edit_walls(room, set(), [((2.0, 1.0), (2.0, 2.0))])  # w5를 이어 그림
    assert after.wall(wid).thickness_m == 0.15 and after.wall(wid).scanned.height_m == 1.2


def test_wall_touching_nothing_takes_the_house_default():
    room = house()
    after, [wid] = edit_walls(room, set(), [((1.0, 1.0), (2.0, 1.0))])
    assert after.wall(wid).thickness_m == 0.2 and after.wall(wid).scanned.height_m == 2.4


def test_wall_touching_nothing_takes_the_house_ceiling_not_a_railing():
    # 난간이 많아도 집 높이(천장까지 닿는 벽)로 세운다
    room = house(wall("w5", (0, 1), (1, 1), h=1.0), wall("w6", (3, 1), (4, 1), h=1.0), wall("w7", (0, 2), (1, 2), h=1.0),
                 wall("w8", (3, 2), (4, 2), h=1.0), wall("w9", (0, 2.5), (1, 2.5), h=1.0))
    for w in room.walls[:4]:
        w.scanned.height_m = 2.6
    after, [wid] = edit_walls(room, set(), [((1.8, 1.5), (2.2, 1.5))])
    assert after.wall(wid).scanned.height_m == 2.6


def test_new_wall_follows_the_measured_house_height():
    room = house()
    room = room.model_copy(update={"walls": [w.model_copy(update={"measured": MeasuredDims(height_m=2.55)}) for w in room.walls]})
    after, [wid] = edit_walls(room, set(), [((1.0, 1.0), (2.0, 1.0))])
    after2, [wid2] = edit_walls(room, set(), [((2.0, 0.0), (2.0, 3.0))])
    assert after.wall(wid).scanned.height_m == 2.55 and after2.wall(wid2).scanned.height_m == 2.55


def test_door_crossed_by_a_new_wall_moves_aside():
    room = house(openings=[door("d1", "w1", 1.6)])  # 위 벽 x 1.6 ~ 2.5
    after, _ = edit_walls(room, set(), [((2.0, 0.0), (2.0, 3.0))])
    d = after.openings[0]
    assert d.offset_m + d.width_m <= 2.0 or d.offset_m >= 2.0


def test_log_keeps_what_the_customer_removed_and_drew():
    log = log_edit(None, removed=[((2, 0), (2, 3))], added=[((1, 0), (1, 3))])
    assert log == {"removed": [[[2, 0], [2, 3]]], "added": [[[1, 0], [1, 3]]]}
    # 직접 그린 벽을 다시 지우면 '그린 것'에서만 빠진다
    log = log_edit(log, removed=[((1, 0), (1, 3))], added=[])
    assert log == {"removed": [[[2, 0], [2, 3]]], "added": []}


def test_replay_removes_the_same_wall_even_when_it_was_rebuilt_in_pieces():
    rebuilt = house(wall("p1", (2.02, 0), (2.02, 1.4), t=0.1), wall("p2", (2.02, 1.4), (2.02, 3), t=0.1))
    log = {"removed": [[[2, 0], [2, 3]]], "added": [[[1, 0], [1, 3]]]}
    after, removed, added = replay(rebuilt, log, lambda p: p)
    assert removed == ["p1", "p2"]
    assert [w.wall_id for w in after.walls][:4] == ["w1", "w2", "w3", "w4"]
    assert after.wall(added[0]).start == (1.0, 0.0)


def test_door_goes_where_the_customer_tapped_with_a_usual_size():
    room = house()
    after, [oid] = edit_openings(room, put=[("w1", "door", 1.0, 0.9)])
    d = next(o for o in after.openings if o.opening_id == oid)
    assert (d.type, d.wall_id, d.offset_m, d.width_m, d.sill_m) == ("door", "w1", 1.0, 0.9, 0.0)
    assert d.height_m == 2.1 and d.operation == "swing" and d.hinge is None and d.swing is None  # 집 가운데 쪽으로 열린다


def test_window_sits_on_a_sill_and_stays_under_the_ceiling():
    room = house()
    room.walls[1].scanned.height_m = 2.2
    after, [oid] = edit_openings(room, put=[("w2", "window", 1.0, 1.2)])
    win = next(o for o in after.openings if o.opening_id == oid)
    assert win.sill_m == 0.9 and win.sill_m + win.height_m <= 2.2 - 0.05


def test_opening_past_the_wall_end_slides_back_inside():
    after, [oid] = edit_openings(house(), put=[("w2", "door", 2.8, 0.9)])  # w2 길이 3 m
    d = next(o for o in after.openings if o.opening_id == oid)
    assert d.offset_m + d.width_m <= 3.0


def test_new_opening_ids_never_clash():
    room = house(openings=[door("c1", "w1", 0.3)])
    after, [oid] = edit_openings(room, put=[("w3", "window", 1.0, 1.2)])
    assert oid != "c1" and len({o.opening_id for o in after.openings}) == 2


def test_wrongly_read_opening_can_be_taken_out():
    room = house(openings=[door("d1", "w1", 0.5), door("d2", "w3", 0.5)])
    after, added = edit_openings(room, take={"d1"})
    assert [o.opening_id for o in after.openings] == ["d2"] and added == []


def test_opening_that_does_not_fit_is_refused():
    room = house(wall("w5", (0, 1), (0.6, 1), t=0.1))
    with pytest.raises(NoRoom):
        edit_openings(room, put=[("w5", "door", 0.0, 0.9)])


def test_unknown_wall_or_type_is_refused():
    with pytest.raises(KeyError):
        edit_openings(house(), put=[("w99", "door", 0.0, 0.9)])
    with pytest.raises(ValueError):
        edit_openings(house(), put=[("w1", "gate", 0.0, 0.9)])


def test_log_keeps_doors_put_and_taken_out_as_drawing_spans():
    log = log_edit(None, [], [], put=[((1, 0), (1.9, 0), "door")], take=[((0, 3.5), (0, 2.6))])
    assert log["doors"] == [[[1, 0], [1.9, 0], "door"]] and log["no_doors"] == [[[0, 3.5], [0, 2.6]]]
    # 직접 넣은 문을 다시 빼면 '넣은 것'에서만 빠진다
    log = log_edit(log, [], [], take=[((1, 0), (1.9, 0))])
    assert log["doors"] == [] and log["no_doors"] == [[[0, 3.5], [0, 2.6]]]


def test_replay_puts_the_doors_back_on_the_rebuilt_walls():
    room = house(openings=[door("d1", "w3", 1.0)])  # 위 벽 w3: (4,3)→(0,3), x 3.0 ~ 2.1
    log = {"removed": [], "added": [[[2, 0], [2, 3]]], "doors": [[[2, 1.0], [2, 1.9], "door"], [[0.5, 0], [1.7, 0], "window"]],
           "no_doors": [[[3.0, 3], [2.1, 3]]]}
    after, _, [wid] = replay(room, log, lambda p: p)
    ops = {(o.wall_id, o.type): o for o in after.openings}
    assert "d1" not in {o.opening_id for o in after.openings}
    assert ops[(wid, "door")].offset_m == 1.0 and ops[(wid, "door")].width_m == 0.9
    assert ops[("w1", "window")].offset_m == 0.5 and ops[("w1", "window")].width_m == 1.2


def test_replay_skips_a_door_whose_wall_is_gone():
    log = {"removed": [], "added": [], "doors": [[[9, 9], [9.9, 9], "door"]]}
    after, _, _ = replay(house(), log, lambda p: p)
    assert after.openings == []


def test_replay_moves_the_log_to_where_the_drawing_now_sits():
    log = {"removed": [], "added": [[[1, 0], [1, 3]]]}
    after, _, [wid] = replay(house(), log, lambda p: (p[0] + 0.5, p[1]))
    assert after.wall(wid).start == (1.5, 0.0) and after.wall(wid).end == (1.5, 3.0)


# ── 문 여는 쪽 ──
def test_hang_log_keeps_the_last_choice_per_door():
    log = log_hang(None, ((1, 0), (1.9, 0)), "start", "left")
    log = log_hang(log, ((1, 0), (1.9, 0)), "end", "right")
    assert log["hangs"] == [[[1, 0], [1.9, 0], "b", "right"]]  # 경첩이 벽 end 쪽 = 적어 둔 둘째 끝


def test_replay_turns_the_door_the_way_the_customer_set_it():
    room = house(openings=[door("d1", "w1", 1.0)])  # w1: (0,0)→(4,0), 문 x 1.0 ~ 1.9
    log = log_hang(None, ((1, 0), (1.9, 0)), "end", "right")
    after, _, _ = replay(room, log, lambda p: p)
    d = after.openings[0]
    assert (d.hinge, d.swing) == ("end", "right")


def test_replay_keeps_the_hang_when_the_rebuilt_wall_runs_the_other_way():
    flipped = house()
    flipped.walls[0] = wall("w1", (4, 0), (0, 0))  # 같은 벽을 거꾸로 다시 만듦
    room = flipped.model_copy(update={"openings": [door("d1", "w1", 2.1)]})  # x 1.9 ~ 1.0
    log = log_hang(None, ((1, 0), (1.9, 0)), "end", "right")  # 처음엔 (0,0)→(4,0) 벽에서 x 1.9 쪽 경첩, 오른쪽
    after, _, _ = replay(room, log, lambda p: p)
    d = after.openings[0]
    assert (d.hinge, d.swing) == ("start", "left")

def _area(r):
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(r, list(r[1:]) + [r[0]]))) / 2


def test_removing_an_outer_wall_keeps_the_floor_under_it():
    """바닥은 벽이 닫는 모양을 따른다. 바깥벽을 지워도 그 방 바닥·천장은 남아야 한다 (발코니 벽 철거)"""
    from worker.glb import floor_rings
    room = house(wall("w5", (2, 0), (2, 3), t=0.1))
    after, _ = edit_walls(room, {"w2"}, [])
    assert sum(_area(r) for r in floor_rings(after)) == pytest.approx(12.0)


def test_removing_an_inner_wall_leaves_the_floor_to_the_walls():
    room = house(wall("w5", (2, 0), (2, 3), t=0.1))
    after, _ = edit_walls(room, {"w5"}, [])
    assert not after.floor and not after.floors


def window(oid, wid, offset=1.0, width=1.2):
    return Opening(opening_id=oid, type="window", wall_id=wid, offset_m=offset, width_m=width, height_m=1.2, sill_m=0.9)


def test_new_door_takes_the_place_of_a_window_it_was_put_on():
    """이미 창이 있던 자리에 문을 넣으면 새 문이 그 자리를 차지한다 (지예, 2026-12-09). 예전에는 둘이 겹쳐 남았다."""
    room = house(openings=[window("win1", "w1", 1.0), door("d9", "w3", 0.5)])
    after, [oid] = edit_openings(room, put=[("w1", "door", 1.1, 0.9)])
    assert {o.opening_id for o in after.openings} == {oid, "d9"}
    d = next(o for o in after.openings if o.opening_id == oid)
    assert (d.type, d.offset_m) == ("door", 1.1)  # 누른 자리 그대로


def test_new_door_replaces_the_door_already_there():
    """같은 자리 문에 문을 넣어도 예전에는 같은 문을 두 번 읽은 것으로 보고 새 문을 버려 '자리가 없다'가 났다."""
    room = house(openings=[Opening(opening_id="d1", type="door", wall_id="w1", offset_m=1.0, width_m=1.0, height_m=2.1)])
    after, [oid] = edit_openings(room, put=[("w1", "door", 1.05, 0.9)])
    assert [o.opening_id for o in after.openings] == [oid]


def test_new_window_replaces_a_door_and_neighbours_stay():
    room = house(openings=[door("d1", "w1", 1.0), window("win2", "w1", 2.6, 1.0)])
    after, [oid] = edit_openings(room, put=[("w1", "window", 0.9, 1.2)])
    assert {o.opening_id for o in after.openings} == {oid, "win2"}  # 겹친 문만 바뀌고 옆 창은 그대로


def _glb_corners(room):
    from worker.glb import boxes_for_room
    from worker.wall_gaps import corner_notches, end_gaps, slabs_of_boxes

    slabs = slabs_of_boxes(boxes_for_room(room))
    return corner_notches(slabs), end_gaps(slabs, 0.3)


def test_new_wall_drawn_a_little_off_another_wall_is_set_onto_it():
    # 3D에서 손으로 찍은 벽 끝은 옆 벽에 딱 안 맞는다. 몇 cm 떠 있으면 모서리에 세로 홈이 생겼다 (지예 12-21)
    after, [wid] = edit_walls(house(), set(), [((1.0, 0.13), (1.0, 2.0))])
    assert after.wall(wid).start == (1.0, 0.0)
    assert _glb_corners(after) == ([], [])


def test_two_new_walls_drawn_into_an_l_by_hand_meet_with_a_square_corner():
    after, [a, b] = edit_walls(house(), set(), [((1.0, 1.0), (3.0, 1.0)), ((3.07, 1.05), (3.07, 2.5))])
    assert after.wall(b).start == after.wall(a).end
    assert after.wall(b).end == (3.0, 2.5)  # 붙인 만큼 옆으로 같이 옮겨 반듯함은 그대로
    assert _glb_corners(after) == ([], [])


def test_new_wall_alongside_another_wall_is_not_bent_onto_it():
    # 나란히 붙여 그린 벽은 옆 벽 줄로 끌려가지 않는다
    after, [wid] = edit_walls(house(), set(), [((1.0, 0.2), (3.0, 0.2))])
    assert after.wall(wid).start == (1.0, 0.2) and after.wall(wid).end == (3.0, 0.2)


def test_new_wall_between_two_walls_stays_on_both():
    # 양쪽 끝을 다 붙여도 먼저 붙인 끝이 다시 떨어지지 않는다
    after, [wid] = edit_walls(house(), set(), [((2.04, 0.12), (1.97, 2.9))])
    w = after.wall(wid)
    assert w.start[1] == 0.0 and w.end[1] == 3.0
    assert _glb_corners(after) == ([], [])
