"""읽은 문·창 가운데 있을 수 없는 자리(벽이 가로지르는 문, 서로 겹친 문)를 바로잡는 규칙."""
from core.models import Opening, Room, ScannedDims, Wall
import pytest

from worker.tidy import NoRoom, resize_opening, tidy_openings


def wall(wid, start, end, t=0.1):
    length = ((end[0] - start[0]) ** 2 + (end[1] - start[1]) ** 2) ** 0.5
    return Wall(wall_id=wid, start=start, end=end, thickness_m=t, scanned=ScannedDims(length_m=length, height_m=2.4))


def door(oid, wid, off, width=0.9):
    return Opening(opening_id=oid, type="door", wall_id=wid, offset_m=off, width_m=width, height_m=2.1)


def window(oid, wid, off, width=1.2):
    return Opening(opening_id=oid, type="window", wall_id=wid, offset_m=off, width_m=width, height_m=1.2, sill_m=0.9)


def box(openings, extra=()):
    walls = [wall("w1", (0, 0), (6, 0), 0.2), wall("w2", (6, 0), (6, 4), 0.2), wall("w3", (6, 4), (0, 4), 0.2), wall("w4", (0, 4), (0, 0), 0.2)]
    return Room(source="floorplan_image", walls=walls + list(extra), openings=list(openings), objects=[])


def by_id(room):
    return {o.opening_id: o for o in room.openings}


def test_good_openings_are_left_alone():
    room = box([door("d1", "w1", 1.0), window("win1", "w1", 3.0), door("d2", "w3", 2.0)])
    assert tidy_openings(room) == room


def test_door_moves_off_a_wall_that_runs_into_it():
    # 칸막이 벽이 x = 3.2에서 w1에 닿는데 문이 2.5 ~ 3.4에 걸쳐 있다
    room = box([door("d1", "w1", 2.5)], extra=[wall("w5", (3.2, 0), (3.2, 2.0))])
    d = by_id(tidy_openings(room))["d1"]
    assert d.offset_m + d.width_m <= 3.2 - 0.05 and d.offset_m >= 2.0  # 조금만 옮긴다


def test_door_with_no_room_on_its_wall_is_dropped():
    # 길이 1.2 m 벽 한가운데(0.5 m)를 다른 벽이 가로지른다: 0.9 m 문이 들어갈 자리가 없다
    cross = [wall("w5", (0, 2.0), (6, 2.0)), wall("w6", (3.2, 1.5), (3.2, 2.7))]
    room = box([door("d1", "w6", 0.2)], extra=cross)
    assert tidy_openings(room).openings == []


def test_overlapping_doors_on_one_wall_are_separated():
    room = box([door("d1", "w1", 2.0), door("d2", "w1", 2.6)])
    out = by_id(tidy_openings(room))
    a, b = sorted(out.values(), key=lambda o: o.offset_m)
    assert len(out) == 2 and b.offset_m >= a.offset_m + a.width_m + 0.05


def test_same_door_read_twice_is_kept_once():
    room = box([door("d1", "w1", 2.0), door("d2", "w1", 2.05)])
    assert [o.opening_id for o in tidy_openings(room).openings] == ["d1"]


def test_doors_at_a_corner_do_not_share_the_corner():
    # w1 끝과 w2 시작이 같은 모서리 (6, 0). 두 문이 모서리에 붙어 서로 겹친다
    room = box([door("d1", "w1", 5.1), door("d2", "w2", 0.0)])
    out = by_id(tidy_openings(room))
    assert out["d1"].offset_m + out["d1"].width_m <= 6 - 0.1
    assert out["d2"].offset_m >= 0.1


def test_window_is_never_dropped_only_moved():
    room = box([window("win1", "w1", 2.5)], extra=[wall("w5", (3.2, 0), (3.2, 2.0))])
    w = by_id(tidy_openings(room))["win1"]
    assert not (w.offset_m < 3.2 < w.offset_m + w.width_m)


def test_real_plan_home_with_a_door_through_a_wall():
    # 실제로 도면에서 읽힌 집: w8이 w5를 가로지르는데 d4(w5)와 d7(w8)이 그 자리에서 겹쳤다
    walls = [wall("w1", (0, 0), (15, 0), 0.2), wall("w2", (15, 0), (15, 9), 0.2), wall("w3", (15, 9), (0, 9), 0.2), wall("w4", (0, 9), (0, 0), 0.2),
             wall("w5", (0, 3.5), (15, 3.5)), wall("w6", (4.2, 3.5), (4.2, 9)), wall("w7", (1.2, 4.2), (3.2, 4.2)),
             wall("w8", (3.2, 3.0), (3.2, 4.2)), wall("w9", (10, 3.5), (10, 9))]
    ops = [door("d4", "w5", 2.5), door("d5", "w5", 5.5, 1.8), door("d6", "w6", 4.0), door("d7", "w8", 0.2), door("d1", "w3", 6.0, 1.2)]
    out = by_id(tidy_openings(Room(source="floorplan_image", walls=walls, openings=ops, objects=[])))
    assert "d7" not in out                                   # 들어갈 자리가 없는 문
    assert out["d4"].offset_m + out["d4"].width_m < 3.2      # 벽을 피해 옆으로
    assert out["d5"].offset_m == 5.5 and out["d6"].offset_m == 4.0 and out["d1"].offset_m == 6.0


def test_tidy_twice_changes_nothing_more():
    room = box([door("d1", "w1", 2.5), door("d2", "w1", 2.9)], extra=[wall("w5", (3.2, 0), (3.2, 2.0))])
    once = tidy_openings(room)
    assert tidy_openings(once) == once


def test_resize_keeps_the_middle_where_it_was():
    room = box([door("d1", "w1", 2.0, 0.9)])
    d = by_id(resize_opening(room, "d1", 1.1))["d1"]
    assert d.width_m == 1.1 and abs(d.offset_m + d.width_m / 2 - 2.45) < 1e-6


def test_resize_slides_away_from_the_corner_and_the_next_window():
    room = box([window("win1", "w1", 0.3, 1.2), window("win2", "w1", 2.2, 1.2)])
    w = by_id(resize_opening(room, "win1", 1.8))["win1"]
    assert w.offset_m >= 0.05 and w.offset_m + w.width_m <= 2.2 - 0.05


def test_resize_with_no_room_is_refused_and_bad_sizes_too():
    room = box([window("win1", "w1", 0.3, 1.2), window("win2", "w1", 2.2, 1.2)])
    with pytest.raises(NoRoom):
        resize_opening(room, "win1", 2.4)
    with pytest.raises(ValueError):
        resize_opening(room, "win1", 0.1)
    with pytest.raises(ValueError):
        resize_opening(room, "win1", 1.2, 2.0)  # 창턱 0.9 + 2.0 > 천장 2.4


def test_resize_height_only():
    room = box([door("d1", "w1", 2.0)])
    d = by_id(resize_opening(room, "d1", None, 2.0))["d1"]
    assert d.height_m == 2.0 and d.width_m == 0.9 and d.offset_m == 2.0


def test_door_drawn_from_wall_face_to_wall_face_is_kept():
    # 도면 현관 양개문·전실 문처럼 두 벽 면 사이를 꽉 채운 문 (2026-12-08): 벽 두께를 그린 대로 세우니
    # 면 옆에 남기는 틈(5 cm) 둘을 빼면 자리가 모자라 문이 빠졌다. 틈은 못 남겨도 면 사이에는 들어간다
    a, b = wall("p1", (2.0, 0), (2.0, 2), 0.2), wall("p2", (3.6, 0), (3.6, 2), 0.2)
    got = by_id(tidy_openings(box([door("d1", "w1", 2.1, 1.4)], [a, b])))["d1"]
    assert (got.offset_m, got.width_m) == (2.1, 1.4)


def test_door_a_little_wider_than_the_faces_is_trimmed_to_them():
    a, b = wall("p1", (2.0, 0), (2.0, 2), 0.2), wall("p2", (3.6, 0), (3.6, 2), 0.2)
    got = by_id(tidy_openings(box([door("d1", "w1", 2.09, 1.43)], [a, b])))["d1"]
    assert got.offset_m == pytest.approx(2.1) and got.width_m == pytest.approx(1.4)
    assert "d2" not in by_id(tidy_openings(box([door("d2", "w1", 2.0, 1.6)], [a, b])))  # 벽을 덮는 문은 여전히 뺀다


def test_slide_along_the_wall_to_a_new_offset():
    # 3D에서 창·문을 벽 따라 끌어 놓은 자리 (offset_m = 벽 시작에서 문·창 시작까지)
    room = box([door("d1", "w1", 2.0, 0.9)])
    d = by_id(resize_opening(room, "d1", offset_m=0.8))["d1"]
    assert (d.offset_m, d.width_m) == (0.8, 0.9)


def test_slide_onto_the_next_window_stops_beside_it_and_past_the_wall_end_stops_at_the_end():
    room = box([window("win1", "w1", 0.3, 1.2), window("win2", "w1", 2.2, 1.2)])
    w = by_id(resize_opening(room, "win1", offset_m=1.6))["win1"]  # win2(2.2~3.4)에 겹치면 그 옆 빈자리로
    assert w.offset_m + w.width_m <= 2.2 - 0.05 + 1e-9 or w.offset_m >= 3.4 + 0.05 - 1e-9
    w = by_id(resize_opening(room, "win1", offset_m=-1.0))["win1"]
    assert 0.1 <= w.offset_m <= 0.2  # 벽 끝(닿은 벽 면 + 5 cm)에서 멈춘다


def test_slide_can_jump_past_the_next_window_to_free_wall():
    room = box([window("win1", "w1", 0.3, 1.2), window("win2", "w1", 2.2, 1.2)])
    w = by_id(resize_opening(room, "win1", offset_m=3.6))["win1"]
    assert w.offset_m >= 3.4 + 0.05 - 1e-9


def test_dragging_one_end_keeps_the_other_end_where_it_was():
    # 슬라이더로 창 왼쪽 끝만 끌어 넓히면 (offset·폭을 같이 보냄) 오른쪽 끝은 그대로
    room = box([window("win1", "w1", 2.0, 1.2)])
    w = by_id(resize_opening(room, "win1", 1.7, offset_m=1.5))["win1"]
    assert w.offset_m == pytest.approx(1.5) and w.offset_m + w.width_m == pytest.approx(3.2)
    # 위 끝만 내리면 창 아래 높이는 그대로
    w = by_id(resize_opening(room, "win1", None, 1.0, sill_m=0.9))["win1"]
    assert w.sill_m == pytest.approx(0.9) and w.height_m == pytest.approx(1.0)


def test_drag_onto_another_wall_moves_the_opening_there():
    # 지예 12-16: 옆벽 문은 그 벽을 따라서만 움직여 화면에선 앞뒤로만 갔다. 끌다가 다른 벽에 놓으면 그 벽으로 옮긴다
    room = box([door("d1", "w2", 1.0), window("win1", "w1", 2.0)])
    d = by_id(resize_opening(room, "d1", offset_m=4.0, wall_id="w1"))["d1"]
    assert d.wall_id == "w1" and (d.offset_m, d.width_m, d.height_m) == (4.0, 0.9, 2.1)
    d = by_id(resize_opening(room, "d1", offset_m=2.2, wall_id="w1"))["d1"]  # 창(2.0~3.2) 위면 그 옆 빈자리
    assert d.wall_id == "w1" and (d.offset_m + d.width_m <= 2.0 - 0.05 + 1e-9 or d.offset_m >= 3.2 + 0.05 - 1e-9)


def test_moving_a_door_to_another_wall_forgets_its_hinge():
    # 경첩·여는 쪽은 벽 방향 기준이라 다른 벽에서는 뜻이 달라진다. 집 가운데 쪽으로 다시 정하게 비운다
    room = box([door("d1", "w2", 1.0).model_copy(update={"hinge": "start", "swing": "left"})])
    d = by_id(resize_opening(room, "d1", offset_m=1.0, wall_id="w3"))["d1"]
    assert d.wall_id == "w3" and d.hinge is None and d.swing is None


def test_moving_onto_a_wall_too_short_is_refused():
    room = box([window("win1", "w1", 1.0, 3.0)], extra=[wall("w5", (3.0, 2.0), (3.0, 3.0))])
    with pytest.raises(NoRoom):
        resize_opening(room, "win1", offset_m=0.0, wall_id="w5")
