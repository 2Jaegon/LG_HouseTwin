"""스캔이 못 본 벽 앞의 붙박이 가구는 벽에 붙는다 (우리 집 주방 키큰장 줄에서 잰 숫자).

RoomPlan은 천장까지 닿는 장 뒤의 벽을 못 본다. 벽은 옆 벽을 이어 짐작하고 장 깊이는 0.6 m로 채워서,
우리 집 스캔 원본에서 키큰장 줄(폭 1.543·깊이 0.6·높이 2.312 등)의 등이 벽 면에서 0.535 ~ 0.742 m 떠 있었다.
등 뒤로 사람이 못 지나가는 틈은 바닥이 아니다: 크기·옆 자리·앞쪽은 그대로 두고 등을 벽 안쪽 면에 댄다.
"""
import math

import pytest
from test_scan_truth import _roomplan_like

from worker.orient import front_of

FACE_M = 0.001  # 벽 면에 닿았다고 보는 오차


def _back_gap(o, wall_z=0.0):
    """4 m 네모 방의 z = 0 벽 면에서 가구 등까지 거리 (+면 방 안쪽으로 떠 있음)"""
    f = front_of(o.yaw_rad)
    return (o.position[2] - f[1] * o.bbox_m.d / 2) - wall_z


def _one(room, cat):
    return next(o for o in room.objects if o.category == cat)


def test_tall_cabinet_standing_off_an_unseen_wall_is_set_against_it(tmp_path):
    """키큰장(1.543 × 2.312 × 0.6)의 등이 벽에서 0.641 m 떠 있다 → 벽 면에 닿고 크기·옆 자리·앞쪽은 그대로"""
    room = _roomplan_like(tmp_path, [("Storage0", 1.543, 2.312, 0.6, 2.0, 0.641 + 0.3, 0.0)])
    o, = room.objects
    assert abs(_back_gap(o)) < FACE_M
    assert o.position[0] == pytest.approx(2.0, abs=FACE_M)
    assert (o.bbox_m.w, o.bbox_m.h, o.bbox_m.d) == pytest.approx((1.543, 2.312, 0.6), abs=FACE_M)
    assert front_of(o.yaw_rad)[1] > 0.99


def test_oven_built_into_the_cabinet_moves_with_it(tmp_path):
    """장(0.64 × 0.888 × 0.6) 위에 든 오븐(같은 자리, 0.771 높이)도 같이 벽으로 간다 (등 틈 0.630 m)"""
    room = _roomplan_like(tmp_path, [("Storage0", 0.64, 0.888, 0.6, 2.0, 0.93, 0.0), ("Oven0", 0.64, 0.771, 0.6, 2.0, 0.93, 0.0)])
    assert abs(_back_gap(_one(room, "storage"))) < FACE_M
    assert abs(_back_gap(_one(room, "oven"))) < FACE_M


def test_sink_on_a_counter_rides_with_the_counter(tmp_path):
    """하부장이 벽으로 가면 그 위 개수대도 같은 만큼 간다 (상판 안 제자리 그대로)"""
    room = _roomplan_like(tmp_path, [("Storage0", 2.0, 0.9, 0.6, 2.0, 0.7, 0.0), ("Sink0", 0.51, 0.268, 0.43, 2.2, 0.75, 0.0)])
    cab, sink = _one(room, "storage"), _one(room, "sink")
    assert abs(_back_gap(cab)) < FACE_M
    assert sink.position[2] - cab.position[2] == pytest.approx(0.05, abs=FACE_M)
    assert sink.position[0] == pytest.approx(2.2, abs=FACE_M)


def test_island_with_a_walkway_behind_stays(tmp_path):
    """아일랜드(2.967 × 0.908 × 1.25): 등 뒤가 0.9 m 통로면 그대로. 옆면이 벽에서 0.5 m여도 옆으로 밀지 않는다"""
    room = _roomplan_like(tmp_path, [("Storage0", 2.967, 0.908, 1.25, 1.9835, 0.9 + 0.625, 0.0)])
    o, = room.objects
    assert (o.position[0], o.position[2]) == pytest.approx((1.9835, 1.525), abs=FACE_M)


def test_chairs_and_tables_near_a_wall_are_not_pulled_to_it(tmp_path):
    """식탁·의자는 벽에서 떨어져 놓는 가구다 (우리 집 의자 등 틈 0.570 m, 식탁 0.771 m)"""
    room = _roomplan_like(tmp_path, [("Chair0", 0.5, 0.688, 0.575, 1.0, 0.570 + 0.2875, 0.0),
                                     ("Table0", 1.723, 0.859, 0.99, 2.6, 0.771 + 0.495, 0.0)])
    assert _back_gap(_one(room, "chair")) == pytest.approx(0.570, abs=FACE_M)
    assert _back_gap(_one(room, "table")) == pytest.approx(0.771, abs=FACE_M)


def test_cabinet_facing_the_wall_is_not_moved(tmp_path):
    """앞이 벽을 보는 장은 등 뒤에 벽이 없다: 그대로"""
    room = _roomplan_like(tmp_path, [("Storage0", 1.0, 2.0, 0.6, 2.0, 0.8, 180.0)])
    o, = room.objects
    assert o.position[2] == pytest.approx(0.8, abs=FACE_M)


def test_cabinet_row_skewed_a_little_still_reaches_the_wall(tmp_path):
    """스캔 각도가 0.5° 틀어진 장(우리 집 o4)도 벽에 붙인다. 각도는 건드리지 않는다"""
    room = _roomplan_like(tmp_path, [("Storage0", 0.726, 2.316, 0.507, 2.0, 0.742 + 0.2535, 0.5)])
    o, = room.objects
    f, hw = front_of(o.yaw_rad), o.bbox_m.w / 2
    corners = [o.position[2] - f[1] * o.bbox_m.d / 2 + k * hw * f[0] for k in (-1, 1)]  # 등 쪽 두 모서리의 z
    assert min(corners) == pytest.approx(0.0, abs=FACE_M)  # 벽 쪽 모서리가 벽 면에 닿고 묻히지 않는다
    assert math.degrees(math.atan2(*front_of(o.yaw_rad))) == pytest.approx(0.5, abs=0.1)
