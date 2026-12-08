"""도면 벽 확인: 잘못 읽은 벽을 지우고 빠진 벽을 그린다 (worker/wall_edit.py)."""
from core.models import Opening, Room, ScannedDims, Wall
from worker.wall_edit import edit_walls, log_edit, replay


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


def test_replay_moves_the_log_to_where_the_drawing_now_sits():
    log = {"removed": [], "added": [[[1, 0], [1, 3]]]}
    after, _, [wid] = replay(house(), log, lambda p: (p[0] + 0.5, p[1]))
    assert after.wall(wid).start == (1.5, 0.0) and after.wall(wid).end == (1.5, 3.0)
