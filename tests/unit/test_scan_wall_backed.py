"""스캔이 못 본 벽 앞의 장은 앞면을 그대로 두고 벽까지 깊어진다 (우리 집 주방 키큰장 줄에서 잰 숫자).

RoomPlan은 천장까지 닿는 장 뒤의 벽을 못 본다. 잰 것은 장 앞면뿐이고, 깊이는 0.600 m로 채우고 벽은 옆 벽을 이어 짐작해서
우리 집 스캔 원본에서 키큰장 줄(폭 1.543·깊이 0.6·높이 2.312 등)의 등이 벽 면에서 0.535 ~ 0.742 m 떠 있었다.
앞면·옆 자리·앞쪽은 스캔 그대로 두고 깊이만 벽 안쪽 면까지 늘린다. 스캔이 적은 깊이는 scan_depth_m에 남긴다.
"""
import math

import pytest
from test_scan_truth import _roomplan_like

from worker.orient import front_of

FACE_M = 0.001  # 벽 면에 닿았다고 보는 오차


def _back(o):
    """4 m 네모 방의 z = 0 벽 면에서 가구 등까지 거리 (+면 방 안쪽으로 떠 있음)"""
    return o.position[2] - front_of(o.yaw_rad)[1] * o.bbox_m.d / 2


def _front(o):
    return o.position[2] + front_of(o.yaw_rad)[1] * o.bbox_m.d / 2


def _one(room, cat):
    return next(o for o in room.objects if o.category == cat)


def test_default_depth_cabinet_off_an_unseen_wall_deepens_to_it_and_keeps_its_front(tmp_path):
    """키큰장(1.543 × 2.312 × 0.6)의 등이 벽에서 0.641 m 떠 있다 → 앞면(z=1.241)은 그대로, 등은 벽 면, 깊이 1.241"""
    room = _roomplan_like(tmp_path, [("Storage0", 1.543, 2.312, 0.6, 2.0, 0.641 + 0.3, 0.0)])
    o, = room.objects
    assert abs(_back(o)) < FACE_M
    assert _front(o) == pytest.approx(1.241, abs=FACE_M)
    assert o.bbox_m.d == pytest.approx(1.241, abs=FACE_M) and o.scan_depth_m == pytest.approx(0.6, abs=FACE_M)
    assert o.position[0] == pytest.approx(2.0, abs=FACE_M)
    assert (o.bbox_m.w, o.bbox_m.h) == pytest.approx((1.543, 2.312), abs=FACE_M)
    assert front_of(o.yaw_rad)[1] > 0.99


def test_aisle_between_island_and_cabinet_row_stays_as_scanned(tmp_path):
    """아일랜드(2.967 × 0.908 × 1.25) 가장자리와 장 앞면 사이 통로 1.16 m는 스캔이 잰 값이라 바뀌지 않는다"""
    row_front = 0.641 + 0.6
    room = _roomplan_like(tmp_path, [("Storage0", 1.543, 2.312, 0.6, 2.0, 0.941, 0.0),
                                     ("Storage1", 2.967, 0.908, 1.25, 2.0, row_front + 1.16 + 0.625, 180.0)])
    row, island = sorted(room.objects, key=lambda o: o.position[2])
    assert (island.position[2] - island.bbox_m.d / 2) - _front(row) == pytest.approx(1.16, abs=FACE_M)
    assert island.bbox_m.d == pytest.approx(1.25, abs=FACE_M) and island.scan_depth_m is None


def test_oven_and_sink_in_a_deepened_cabinet_stay_where_scanned(tmp_path):
    """장이 벽까지 깊어져도 그 안 오븐(0.64 × 0.771 × 0.6)과 위 개수대는 앞면에서 잰 자리 그대로"""
    room = _roomplan_like(tmp_path, [("Storage0", 2.0, 0.888, 0.6, 2.0, 0.93, 0.0), ("Oven0", 0.64, 0.771, 0.6, 1.5, 0.93, 0.0),
                                     ("Sink0", 0.51, 0.268, 0.43, 2.5, 0.98, 0.0)])
    assert abs(_back(_one(room, "storage"))) < FACE_M and _front(_one(room, "storage")) == pytest.approx(1.23, abs=FACE_M)
    oven, sink = _one(room, "oven"), _one(room, "sink")
    assert (oven.position[0], oven.position[2], oven.bbox_m.d) == pytest.approx((1.5, 0.93, 0.6), abs=FACE_M)
    assert (sink.position[0], sink.position[2], sink.bbox_m.d) == pytest.approx((2.5, 0.98, 0.43), abs=FACE_M)


@pytest.mark.parametrize("name, depth", [("Refrigerator0", 0.7), ("Storage0", 0.554)])
def test_unit_with_a_measured_depth_standing_off_the_wall_is_not_touched(tmp_path, name, depth):
    """깊이를 잰 냉장고·장(0.600이 아님)은 벽에서 0.5 m 떨어져 있어도 스캔 그대로: 따로 세워 둔 것일 수 있다"""
    room = _roomplan_like(tmp_path, [(name, 0.9, 1.8, depth, 2.0, 0.5 + depth / 2, 0.0)])
    o, = room.objects
    assert (o.position[2], o.bbox_m.d) == pytest.approx((0.5 + depth / 2, depth), abs=FACE_M) and o.scan_depth_m is None


def test_measured_depth_unit_in_a_default_depth_row_reaches_the_wall_too(tmp_path):
    """우리 집 o4(깊이 0.507, 등 틈 0.742)는 0.6 m 장 줄 옆에 앞면을 맞춰 서 있다: 같은 줄이라 같이 벽까지 깊어진다.
    줄 위 상부장(o10, 깊이 0.644, 바닥에서 1.52 m, 앞면 5 cm 안쪽)도 마찬가지"""
    room = _roomplan_like(tmp_path, [("Storage0", 1.543, 2.312, 0.6, 2.2, 0.941, 0.0),
                                     ("Storage1", 0.726, 2.316, 0.507, 1.0, 0.742 + 0.2535, 0.0)])
    for o in room.objects:
        assert abs(_back(o)) < FACE_M, o
    assert sorted(round(_front(o), 3) for o in room.objects) == [1.241, 1.249]


def test_default_depth_cabinet_with_a_walkway_behind_stays(tmp_path):
    """깊이가 0.600이어도 등 뒤가 0.9 m 통로면 벽에 붙여 지은 장이 아니다"""
    room = _roomplan_like(tmp_path, [("Storage0", 1.2, 0.9, 0.6, 2.0, 0.9 + 0.3, 0.0)])
    o, = room.objects
    assert (o.position[2], o.bbox_m.d) == pytest.approx((1.2, 0.6), abs=FACE_M)


def test_chairs_and_tables_near_a_wall_are_left_alone(tmp_path):
    """식탁·의자는 벽에서 떨어져 놓는 가구다 (우리 집 의자 등 틈 0.570 m, 식탁 0.771 m)"""
    room = _roomplan_like(tmp_path, [("Chair0", 0.5, 0.688, 0.6, 1.0, 0.570 + 0.3, 0.0),
                                     ("Table0", 1.723, 0.859, 0.99, 2.6, 0.771 + 0.495, 0.0)])
    assert _back(_one(room, "chair")) == pytest.approx(0.570, abs=FACE_M)
    assert _back(_one(room, "table")) == pytest.approx(0.771, abs=FACE_M)


def test_cabinet_facing_the_wall_is_not_deepened(tmp_path):
    """앞이 벽을 보는 장은 등 뒤에 벽이 없다: 그대로"""
    room = _roomplan_like(tmp_path, [("Storage0", 1.0, 2.0, 0.6, 2.0, 0.8, 180.0)])
    o, = room.objects
    assert (o.position[2], o.bbox_m.d) == pytest.approx((0.8, 0.6), abs=FACE_M)


def test_skewed_default_depth_cabinet_reaches_the_wall_without_entering_it(tmp_path):
    """스캔 각도가 0.5° 틀어진 장도 벽 쪽 모서리가 벽 면에 닿을 만큼만 깊어진다. 각도는 건드리지 않는다"""
    room = _roomplan_like(tmp_path, [("Storage0", 0.726, 2.316, 0.6, 2.0, 0.742 + 0.3, 0.5)])
    o, = room.objects
    f, hw = front_of(o.yaw_rad), o.bbox_m.w / 2
    corners = [o.position[2] - f[1] * o.bbox_m.d / 2 + k * hw * f[0] for k in (-1, 1)]  # 등 쪽 두 모서리의 z
    assert min(corners) == pytest.approx(0.0, abs=FACE_M)
    assert math.degrees(math.atan2(*front_of(o.yaw_rad))) == pytest.approx(0.5, abs=0.1)
