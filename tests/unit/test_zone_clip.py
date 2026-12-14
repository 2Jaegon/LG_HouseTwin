"""겹친 영역 떼어 내기 기하 (core.zone_clip)."""
import math

import pytest
from core.kitchen_area import poly_area
from core.zone_clip import leftover


def box(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def turn(poly, deg):
    t = math.radians(deg)
    return [(x * math.cos(t) - y * math.sin(t), x * math.sin(t) + y * math.cos(t)) for x, y in poly]


def test_hole_in_the_middle_comes_back_as_pieces_without_holes():
    rest = leftover(box(0, 0, 8, 4.5), box(2, 1, 5, 3.5))
    assert len(rest) >= 2
    assert sum(map(poly_area, rest)) == pytest.approx(36 - 7.5, abs=1e-6)


def test_l_shaped_leftover_stays_one_piece():
    rest = leftover(box(0, 0, 4, 4), box(2, 2, 5, 5))
    assert len(rest) == 1 and len(rest[0]) == 6
    assert poly_area(rest[0]) == pytest.approx(12, abs=1e-6)


def test_touching_edges_and_snap_slivers_do_not_count():
    assert leftover(box(0, 0, 4, 4), box(4, 0, 8, 4)) is None
    assert leftover(box(0, 0, 4, 4), box(3.99, 0, 8, 4)) is None


def test_fully_covered_is_empty_and_thin_strip_is_dropped():
    assert leftover(box(1, 1, 2, 2), box(0, 0, 3, 3)) == []
    assert leftover(box(0, 0, 4, 4), box(0.1, 0, 4, 4)) == []


def test_rotated_house_keeps_exact_shape():
    rest = leftover(turn(box(0, 0, 4, 4), 30), turn(box(2, 0, 6, 4), 30))
    assert len(rest) == 1 and poly_area(rest[0]) == pytest.approx(8, abs=1e-3) and len(rest[0]) == 4


def test_slanted_edge_is_approximated_by_area():
    rest = leftover(box(0, 0, 4, 4), [(2, 0), (6, 0), (6, 4), (3, 4)])  # 비스듬한 변
    assert len(rest) == 1 and poly_area(rest[0]) == pytest.approx(10, abs=0.15)


def test_hole_is_cut_through_its_middle_not_into_a_thin_strip():
    rest = leftover(box(0, 0, 5, 6), box(0.5, 4.5, 2, 5.6))  # 거실 구석 가까이 그린 드레스룸
    assert len(rest) == 2
    for piece in rest:
        xs, ys = [p[0] for p in piece], [p[1] for p in piece]
        assert min(max(xs) - min(xs), max(ys) - min(ys)) > 0.9


def test_dragged_slanted_corner_is_quick_and_stays_simple():
    import time
    t = time.time()
    rest = leftover(box(0, 0, 5, 6), [(0.3, 0.3), (3, 0.3), (3.4, 3.2), (0.3, 2.5)])  # 꼭짓점 하나를 비스듬히 끈 주방
    assert time.time() - t < 1.0
    assert all(len(p) <= 30 for p in rest)
    assert sum(map(poly_area, rest)) == pytest.approx(30 - poly_area([(0.3, 0.3), (3, 0.3), (3.4, 3.2), (0.3, 2.5)]), abs=0.15)
