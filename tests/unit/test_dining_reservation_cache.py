"""동일한 식탁 자리 계산만 한 설계 요청 안에서 재사용한다."""
from copy import deepcopy
from unittest.mock import Mock

import pytest

from core import kitchen_dining as dining


FLOOR = [[0, 0], [5, 0], [5, 4], [0, 4]]


@pytest.fixture
def geometry_checks(monkeypatch):
    checks = Mock(wraps=dining.polygon_inside)
    monkeypatch.setattr(dining, "polygon_inside", checks)
    return checks


def test_equal_inputs_share_work_and_return_independent_geometry(geometry_checks):
    expected = dining.reservations(FLOOR, 4)
    with dining.reservation_cache():
        first = dining.reservations(FLOOR, 4)
        assert first == expected
        count = geometry_checks.call_count
        first[0]["clearance_polygons_m"][0][0][0] += 12
        second = dining.reservations(deepcopy(FLOOR), 4)
        assert second == expected
        assert geometry_checks.call_count == count
        second.clear()
        assert dining.reservations(FLOOR, 4) == expected


def test_changes_to_any_input_recompute_even_after_in_place_edit(geometry_checks):
    polygon = deepcopy(FLOOR)
    obstacles = [[[0, 0], [.2, 0], [0, .2]]]
    with dining.reservation_cache():
        def check_fresh(seats=2, limit=4):
            before = geometry_checks.call_count
            dining.reservations(polygon, seats, obstacles, limit=limit)
            assert geometry_checks.call_count > before

        check_fresh()
        polygon[1][0] += 0.0000001
        check_fresh()
        obstacles[0][1][0] += 0.0000001
        check_fresh()
        check_fresh(seats=4)
        check_fresh(seats=4, limit=3)


def test_cache_is_scoped_to_request_even_after_exception(geometry_checks):
    with pytest.raises(RuntimeError), dining.reservation_cache():
        dining.reservations(FLOOR, 4)
        raise RuntimeError("interrupted")
    count = geometry_checks.call_count
    with dining.reservation_cache():
        dining.reservations(FLOOR, 4)
        assert geometry_checks.call_count > count
    count = geometry_checks.call_count
    dining.reservations(FLOOR, 4)
    assert geometry_checks.call_count > count


def test_distant_walls_skip_polygon_intersection_but_touching_walls_are_checked(monkeypatch):
    far = [[9, 0], [10, 0], [10, 4], [9, 4]]
    near = [[2, 0], [2.1, 0], [2.1, 4], [2, 4]]
    expected = dining.reservations(FLOOR, 4, [near])
    checks = Mock(wraps=dining.overlap)
    monkeypatch.setattr(dining, "overlap", checks)
    assert dining.reservations(FLOOR, 4, [far, near]) == expected
    assert checks.called
    assert all(call.args[1] is near for call in checks.call_args_list)
