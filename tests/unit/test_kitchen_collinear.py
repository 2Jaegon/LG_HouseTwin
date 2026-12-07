"""같은 직선 위의 떨어진 경계는 교차점이 아니다. 실제 중첩 구간만 분할한다."""
from types import SimpleNamespace

import pytest

from core.kitchen_area import _cuts, check_zone, polygon_inside


NOTCH = [[0, 0], [1.5, 0], [1.5, 1], [2.5, 1], [2.5, 0], [4, 0], [4, 3], [0, 3]]
ROOM = SimpleNamespace(floor=[[0, 0], [4, 0], [4, 3], [0, 3]], floors=[], walls=[])


@pytest.mark.parametrize("a,b,c,d", [
    ((0, 0), (1.5, 0), (2.5, 0), (4, 0)),
    ((0, 0), (1, 0), (-2, 0), (-1, 0)),
    ((0, 0), (1, 0), (3, 0), (2, 0)),
    ((1, 0), (0, 0), (2, 0), (3, 0)),
    ((0, 0), (0, 1), (0, 2), (0, 3)),
    ((0, 0), (1, 1), (2, 2), (3, 3)),
    ((0, 0), (1, 0), (2, 0), (2, 0)),
])
def test_disjoint_collinear_segments_have_no_intersection(a, b, c, d):
    assert _cuts(a, b, c, d) == []


@pytest.mark.parametrize("c,d,expected", [
    ((.25, 0), (.75, 0), [.25, .75]),
    ((.75, 0), (.25, 0), [.25, .75]),
    ((-.5, 0), (.5, 0), [0., .5]),
    ((.5, 0), (1.5, 0), [.5, 1.]),
    ((-1, 0), (2, 0), [0., 1.]),
    ((1, 0), (2, 0), [1.]),
    ((-.5, 0), (0, 0), [0.]),
    ((.5, 0), (.5, 0), [.5]),
])
def test_collinear_overlap_returns_only_actual_interval_boundaries(c, d, expected):
    assert _cuts((0, 0), (1, 0), c, d) == pytest.approx(expected)


def test_valid_notched_zone_does_not_confuse_separated_edges_with_crossings():
    assert check_zone(ROOM, NOTCH) is None
    assert check_zone(ROOM, list(reversed(NOTCH))) is None


def test_actual_crossing_and_parallel_offset_behavior_stays_intact():
    assert _cuts((0, 0), (1, 0), (.5, -1), (.5, 1)) == [.5]
    assert _cuts((0, 0), (1, 0), (0, 1), (1, 1)) == []
    assert check_zone(ROOM, [[0, 0], [4, 3], [0, 3], [4, 0]]) is not None
    # 네 꼭짓점은 주방 안이어도 오목하게 빠진 곳을 가로지르는 가구는 거절한다.
    assert not polygon_inside([[.5, .4], [3.5, .4], [3.5, .6], [.5, .6]], NOTCH)
