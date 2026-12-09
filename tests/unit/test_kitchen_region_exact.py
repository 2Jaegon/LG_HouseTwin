"""선택 영역은 꼭짓점뿐 아니라 배치·변 전체를 포함해야 한다."""
from types import SimpleNamespace
import math

from core import kitchen_area as area


def test_foot_cannot_bridge_a_narrow_concave_notch():
    polygon = [[0, 0], [4, 0], [4, 4], [2.02, 4], [2.02, 1], [2.01, 1], [2.01, 4], [0, 4]]
    placement = {"center_xz": [2, 2], "size_m": [3, 1, 3], "yaw_rad": 0}
    assert all(area.near_or_in(point, polygon, 0.001) for point in area.foot(placement))
    assert not area.foot_inside(placement, [polygon])


def test_foot_is_not_allowed_to_span_two_separate_areas():
    regions = [[[0, 0], [2, 0], [2, 2], [0, 2]], [[3, 0], [5, 0], [5, 2], [3, 2]]]
    placement = {"center_xz": [2.5, 1], "size_m": [1, 1, 4], "yaw_rad": 0}
    assert not area.foot_inside(placement, regions)


def test_required_use_space_must_fit_in_the_same_region():
    region = [[0, 0], [4, 0], [4, 0.8], [0, 0.8]]
    placement = {"center_xz": [2, 0.35], "size_m": [1, 1, 0.6], "yaw_rad": math.pi / 2,
                 "required_front_m": 0.6}
    assert not area.foot_inside(placement, [region])


def test_self_intersecting_region_is_rejected():
    room = SimpleNamespace(floor=[(0, 0), (5, 0), (5, 5), (0, 5)], floors=[], walls=[])
    assert area.check_zone(room, [[0.5, 0.5], [4.5, 4.5], [0.5, 4.5], [3.5, 0.5]])


def test_disconnected_intersections_on_a_real_wall_are_not_filled_across():
    polygon = [[0, 0], [1.5, 0], [1.5, 1], [2.5, 1], [2.5, 0], [4, 0], [4, 3], [0, 3]]
    frame = {"origin": (0, 0), "r": (1, 0), "v": (0, 1), "face": 0, "L": 4}
    transform = lambda fr, point: (point[0] * 1000, point[1] * 1000)
    assert area.wall_spans(frame, transform, [polygon], 4000, 0.02) == [[0.0, 1500.0], [2500.0, 4000.0]]
