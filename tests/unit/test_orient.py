"""스캔 가구가 어느 쪽을 보는지 정하기 (worker/orient.py).

RoomPlan 상자에는 앞뒤가 없다. 긴 변 방향만 알 수 있어서, 벽과 식탁을 보고 앞을 정한다.
room.json의 yaw는 폭(w) 축의 방향이고, 정면은 그 축에서 왼쪽으로 90° = (-sin yaw, cos yaw).
"""
import math

import pytest

from core.models import BBox, RoomObject, ScannedDims, Wall
from worker.orient import front_of, orient_objects


def wall(i, a, b):
    return Wall(wall_id=f"w{i}", start=a, end=b, thickness_m=0.1,
                scanned=ScannedDims(length_m=math.dist(a, b), height_m=2.4))


# 6 × 4 m 방: z=0 위쪽 벽, z=4 아래쪽 벽
WALLS = [wall(1, (0, 0), (6, 0)), wall(2, (6, 0), (6, 4)), wall(3, (6, 4), (0, 4)), wall(4, (0, 4), (0, 0))]


def obj(i, cat, x, z, w, d, yaw=0.0, h=0.8):
    return RoomObject(object_id=f"o{i}", category=cat, bbox_m=BBox(w=w, h=h, d=d), position=(x, h / 2, z), yaw_rad=yaw)


def facing(o, target):
    f = front_of(o.yaw_rad)
    v = (target[0] - o.position[0], target[1] - o.position[2])
    return (f[0] * v[0] + f[1] * v[1]) / math.hypot(*v)


def test_sofa_against_a_wall_turns_its_back_to_that_wall():
    sofa = obj(1, "sofa", 3.0, 3.5, 2.0, 0.9, yaw=0.0)  # 아래쪽 벽에 붙어 있고, 앞이 벽을 보고 있다
    out, = orient_objects([sofa], WALLS)
    assert front_of(out.yaw_rad) == pytest.approx((0.0, -1.0), abs=1e-3)  # 방 안쪽(-z)을 본다
    assert (out.bbox_m.w, out.bbox_m.d) == (2.0, 0.9) and out.position == sofa.position


def test_sofa_already_facing_the_room_is_left_alone():
    sofa = obj(1, "sofa", 3.0, 0.5, 2.0, 0.9, yaw=0.0)  # 위쪽 벽에 붙어 있고 앞이 방 안쪽(+z)
    out, = orient_objects([sofa], WALLS)
    assert out.yaw_rad == pytest.approx(0.0)


def test_chairs_face_the_table_whichever_side_they_are_on():
    table = obj(1, "table", 3.0, 2.0, 1.4, 0.8)
    # 의자는 거의 정사각형이라 스캔의 긴 변이 폭인지 깊이인지 알 수 없다
    chairs = [obj(2, "chair", 2.7, 1.35, 0.48, 0.45, yaw=math.pi / 2), obj(3, "chair", 3.3, 2.65, 0.48, 0.45, yaw=math.pi / 2),
              obj(4, "chair", 1.95, 2.0, 0.48, 0.45, yaw=0.0), obj(5, "chair", 4.05, 2.0, 0.45, 0.48, yaw=0.0)]
    out = orient_objects([table, *chairs], WALLS)
    centre = {2: (2.7, 2.0), 3: (3.3, 2.0), 4: (3.0, 2.0), 5: (3.0, 2.0)}
    for o in out[1:]:
        assert facing(o, centre[int(o.object_id[1:])]) > 0.95, o.object_id
    # 90° 돌린 의자는 폭과 깊이를 바꿔 적는다 (차지하는 자리는 그대로)
    assert (out[1].bbox_m.w, out[1].bbox_m.d) == (0.45, 0.48)
    assert out[0] == table


def test_bed_lies_along_its_long_side_with_the_head_at_the_wall():
    bed = obj(1, "bed", 1.1, 2.0, 2.1, 1.6, yaw=0.0, h=0.9)  # 긴 변이 x 방향, 왼쪽 벽(x=0)에 머리
    out, = orient_objects([bed], WALLS)
    assert (out.bbox_m.w, out.bbox_m.d) == (1.6, 2.1)
    assert front_of(out.yaw_rad) == pytest.approx((1.0, 0.0), abs=1e-3)  # 발치가 방 안쪽(+x)


def test_furniture_in_the_middle_of_the_room_is_left_alone():
    t = obj(1, "sofa", 3.0, 2.0, 2.0, 0.9, yaw=0.3)
    assert orient_objects([t], WALLS) == [t]


def test_toilet_turns_long_side_to_depth_and_puts_tank_against_wall():
    """스캔 상자가 긴 변을 폭(w=0.7, d=0.42)으로 잡은 변기도 깊이 0.7로 돌려 물탱크(등)를 벽에 붙인다"""
    toilet = obj(1, "toilet", 0.45, 2.0, 0.7, 0.42, yaw=0.0, h=0.78)  # 왼쪽 벽(x=0)에 붙어 있음
    out, = orient_objects([toilet], WALLS)
    assert (out.bbox_m.w, out.bbox_m.d) == (0.42, 0.7)
    assert front_of(out.yaw_rad) == pytest.approx((1.0, 0.0), abs=1e-3)


def test_reversed_known_toilet_facing_straight_into_wall_flips_into_room():
    """스캔 행렬이 앞뒤를 거꾸로 잡아 변기 앞코가 벽 5 cm 앞을 보고 있으면 방 안쪽으로 180° 뒤집는다"""
    from worker.orient import fix_wall_facing_fixtures

    toilet = obj(1, "toilet", 3.0, 0.4, 0.42, 0.7, yaw=math.pi, h=0.78)  # 위쪽 벽(z=0)을 정면(0,-1)으로 보고 있음
    out, = fix_wall_facing_fixtures([toilet], WALLS)
    assert front_of(out.yaw_rad) == pytest.approx((0.0, 1.0), abs=1e-3)


# ---------- 옆 벽에 파묻힌 장 줄 (우리 집 주방: 도면 벽이 스캔보다 8 cm 안쪽이라 끝 장이 34 mm 묻혔다) ----------
def _row():
    """위쪽 벽(안쪽 면 z=0.05)에 등을 댄 키큰장 줄. 오른쪽 벽 안쪽 면은 x=5.95, 끝 장이 34 mm 묻혀 있다"""
    cab = lambda i, x0, w: obj(i, "storage", x0 + w / 2, 0.35, w, 0.6, h=2.3)  # noqa: E731
    return [cab(1, 3.200, 0.726), cab(2, 4.019, 0.632), cab(3, 4.651, 0.787), cab(4, 5.438, 0.546)]  # o1은 93 mm 떨어져 있다


def _x_span(o):
    return o.position[0] - o.bbox_m.w / 2, o.position[0] + o.bbox_m.w / 2


def test_cabinet_buried_in_a_side_wall_slides_out_and_takes_its_row_along():
    from worker.orient import clear_side_walls

    far, a, b, end = clear_side_walls(_row(), WALLS)
    assert _x_span(end)[1] == pytest.approx(5.95, abs=0.001)          # 벽 면에 닿고 묻히지 않는다
    assert _x_span(b)[1] <= _x_span(end)[0] + 0.001 and _x_span(a)[1] <= _x_span(b)[0] + 0.001  # 줄 안에서 서로 겹치지 않는다
    assert end.bbox_m.w == 0.546 and end.position[2] == 0.35          # 크기·앞뒤 자리는 그대로
    assert far.position[0] == pytest.approx(3.563, abs=0.001)         # 93 mm 떨어진 장은 밀리지 않는다


def test_oven_inside_a_cabinet_that_slides_goes_with_it():
    from worker.orient import clear_side_walls

    oven = obj(9, "oven", 5.438 + 0.273, 0.35, 0.546, 0.6, h=0.55)
    *_, end, got = clear_side_walls(_row() + [oven], WALLS)
    assert got.position[0] == pytest.approx(end.position[0], abs=0.001)


def test_cabinet_clear_of_the_side_wall_is_left_alone():
    from worker.orient import clear_side_walls

    row = _row()[:3]
    assert clear_side_walls(row, WALLS) == row


def test_low_wall_under_a_wall_cabinet_does_not_push_it():
    """벽에 건 상부장(바닥에서 1.5 m) 밑을 지나는 낮은 턱은 상부장을 밀지 않는다"""
    from worker.orient import clear_side_walls

    low = Wall(wall_id="w9", start=(5.0, 0), end=(5.0, 2), thickness_m=0.1, scanned=ScannedDims(length_m=2.0, height_m=0.3))
    up = RoomObject(object_id="o1", category="storage", bbox_m=BBox(w=1.0, h=0.8, d=0.35), position=(4.5, 1.9, 0.225), yaw_rad=0.0)
    assert clear_side_walls([up], [*WALLS, low]) == [up]


def test_cabinet_already_on_its_wall_is_not_sent_to_a_wall_further_behind():
    """등이 벽 면에 닿은 장(반올림으로 0.1 mm 묻힘)은 그 벽 뒤 0.5 m에 있는 다른 벽으로 넘어가지 않는다"""
    from worker.orient import seat_on_wall

    behind = wall(9, (0, -0.5), (6, -0.5))
    cab = obj(1, "storage", 3.0, 0.3499, 1.0, 0.6, h=2.3)   # 위쪽 벽 안쪽 면 z = 0.05
    assert seat_on_wall([cab], [*WALLS, behind]) == [cab]


def test_seat_on_wall_keeps_the_front_and_records_the_scanned_depth():
    """깊이 0.600 장의 등이 벽 면(z = 0.05)에서 0.63 m 떠 있다 → 앞면 z = 1.28 그대로, 깊이 1.23, 스캔 깊이 0.6을 남긴다"""
    from worker.orient import seat_on_wall

    out, = seat_on_wall([obj(1, "storage", 3.0, 0.98, 1.0, 0.6, h=2.3)], WALLS)
    assert out.bbox_m.d == pytest.approx(1.23, abs=1e-3) and out.position[2] + out.bbox_m.d / 2 == pytest.approx(1.28, abs=1e-3)
    assert out.scan_depth_m == pytest.approx(0.6)
