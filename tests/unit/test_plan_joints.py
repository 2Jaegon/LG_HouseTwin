"""도면으로 만든 벽은 다른 벽이 와 닿는 자리에서 나눈다: 벽 한 장 길이가 도면 치수 한 칸과 같게."""
import math

from core.models import Opening, Room, ScannedDims, Wall
from worker.joints import split_at_joints


def W(i, a, b, t=0.1):
    return Wall(wall_id=i, start=a, end=b, thickness_m=t, scanned=ScannedDims(length_m=math.dist(a, b), height_m=2.4))


def lengths(room):
    return sorted(round(w.scanned.length_m, 3) for w in room.walls)


def test_t_joint_splits_the_long_wall_into_dimension_pieces():
    # 0→10.97 벽에 x=5에서 세로벽이 와 닿는다 (집도면 위쪽 발코니 줄: 5,000 + 5,970)
    room = Room(source="floorplan_image", walls=[W("w1", (0, 0), (10.97, 0)), W("w2", (5, 0), (5, 3))], openings=[], objects=[])
    out = split_at_joints(room)
    assert lengths(out) == [3.0, 5.0, 5.97]
    assert all(w.scanned.length_m == round(math.dist(w.start, w.end), 3) for w in out.walls)


def test_crossing_walls_both_split():
    room = Room(source="floorplan_image", walls=[W("w1", (0, 2), (6, 2)), W("w2", (4, 0), (4, 5))], openings=[], objects=[])
    assert lengths(split_at_joints(room)) == [2.0, 2.0, 3.0, 4.0]


def test_openings_move_to_their_piece_with_offset_from_the_piece_start():
    room = Room(source="floorplan_image", walls=[W("w1", (0, 0), (10, 0)), W("w2", (4, 0), (4, 3))],
                openings=[Opening(opening_id="win1", type="window", wall_id="w1", offset_m=6.0, width_m=2.0, height_m=1.2, sill_m=0.9),
                          Opening(opening_id="d1", type="door", wall_id="w1", offset_m=0.5, width_m=0.9, height_m=2.1, hinge="start", swing="left")],
                objects=[])
    out = split_at_joints(room)
    walls = {w.wall_id: w for w in out.walls}
    win = next(o for o in out.openings if o.opening_id == "win1")
    d = next(o for o in out.openings if o.opening_id == "d1")
    assert walls[win.wall_id].start == (4.0, 0.0) and win.offset_m == 2.0
    assert walls[d.wall_id].start == (0.0, 0.0) and d.offset_m == 0.5 and d.hinge == "start"


def test_an_opening_over_the_joint_keeps_the_wall_whole_there():
    # 발코니 통창이 칸막이 끝을 지나가면 그 자리는 나누지 않는다 (창이 두 벽에 걸칠 수 없다)
    room = Room(source="floorplan_image", walls=[W("w1", (0, 0), (8, 0)), W("w2", (4, 0), (4, 3))],
                openings=[Opening(opening_id="win1", type="window", wall_id="w1", offset_m=3.0, width_m=2.0, height_m=2.1, sill_m=0.1)],
                objects=[])
    out = split_at_joints(room)
    assert lengths(out) == [3.0, 8.0]


def test_joint_at_the_end_or_a_parallel_neighbour_is_not_a_split():
    room = Room(source="floorplan_image",
                walls=[W("w1", (0, 0), (5, 0), 0.2), W("w2", (5, 0), (5, 3), 0.2), W("w3", (5, 0), (9, 0), 0.2), W("w4", (0, 0.04), (3, 0.04))],
                openings=[], objects=[])
    assert lengths(split_at_joints(room)) == [3.0, 3.0, 4.0, 5.0]


def test_ids_stay_unique_and_short():
    room = Room(source="floorplan_image", walls=[W("w1", (0, 0), (10, 0)), W("w2", (3, 0), (3, 3)), W("w3", (6, 0), (6, 3))], openings=[], objects=[])
    ids = [w.wall_id for w in split_at_joints(room).walls]
    assert len(ids) == len(set(ids)) == 5 and all(i.startswith("w") for i in ids)


def test_a_short_overshoot_past_the_last_joint_is_trimmed():
    # 그림에서 벽 끝이 만나는 벽을 6 cm 지나 그려졌다: 나누고 나면 6 cm 조각이 남는데 그건 벽이 아니다
    room = Room(source="floorplan_image", walls=[W("w1", (12.229, 7.517), (14.52, 7.517)), W("w2", (12.291, 4.42), (12.291, 9.0))],
                openings=[], objects=[])
    out = split_at_joints(room)
    assert lengths(out) == [1.483, 2.229, 3.097]


def test_a_short_piece_between_two_joints_stays():
    # 양쪽이 다 벽에 닿은 짧은 조각(두 벽 사이 틈)은 벽이다
    room = Room(source="floorplan_image", walls=[W("w1", (0, 0), (5, 0)), W("w2", (2, 0), (2, 3)), W("w3", (2.1, 0), (2.1, -3))],
                openings=[], objects=[])
    assert 0.1 in lengths(split_at_joints(room))


def test_rejoin_puts_back_pieces_whose_joint_wall_was_taken_away():
    from worker.joints import rejoin
    # 세로벽을 빼고 나면 0~4, 4~10 두 조각 사이에 닿는 벽이 없다: 다시 한 장 (도면 치수 10 m 그대로)
    room = Room(source="floorplan_image", walls=[W("w1", (0, 0), (4, 0)), W("w2", (4, 0), (10, 0)), W("w3", (10, 0), (10, 3))],
                openings=[Opening(opening_id="win1", type="window", wall_id="w2", offset_m=1.0, width_m=2.0, height_m=1.2, sill_m=0.9)],
                objects=[])
    out = rejoin(room, [(4, 0), (4, 3)])  # (4, 0)에 닿던 세로벽을 뺐다
    assert lengths(out) == [3.0, 10.0]
    win = out.openings[0]
    assert next(w for w in out.walls if w.wall_id == win.wall_id).scanned.length_m == 10.0 and win.offset_m == 5.0


def test_rejoin_keeps_pieces_apart_where_a_wall_still_meets_or_heights_differ():
    from worker.joints import rejoin
    low = W("w2", (4, 0), (10, 0)).model_copy(update={"scanned": ScannedDims(length_m=6.0, height_m=1.2)})
    room = Room(source="floorplan_image", walls=[W("w1", (0, 0), (4, 0)), low, W("w3", (10, 0), (13, 0)), W("w4", (10, 0), (10, 3))],
                openings=[], objects=[])
    assert lengths(rejoin(room, [(4, 0), (10, 0)])) == [3.0, 3.0, 4.0, 6.0]


def test_rejoin_leaves_walls_the_plan_drew_apart():
    from worker.joints import rejoin
    room = Room(source="floorplan_image", walls=[W("w1", (0, 0), (0.5, 0)), W("w2", (0.5, 0), (2.8, 0))], openings=[], objects=[])
    assert lengths(rejoin(room, [])) == [0.5, 2.3]
