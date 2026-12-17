"""벽 없이 이어진 한 칸을 이름 자리마다 나누기 (worker.rooms.split_by_spots)."""
import math

import pytest
from core.kitchen_area import in_poly, poly_area
from worker.rooms import split_by_spots

# 집도면 스캔 집에서 주방 및 식당·거실이 한 칸으로 잡힌 모양을 반듯하게 줄인 것 (12-17 지예: 경계가 대각선이었다)
CELL = [(6.0, -6.8), (6.0, -0.8), (3.4, -0.8), (3.4, 0.6), (1.2, 0.6), (1.2, 2.7), (-0.4, 2.7), (-0.4, -1.0),
        (-7.3, -1.0), (-7.3, -6.8)]
KITCHEN_AT, LIVING_AT = (2.2, -3.5), (-3.9, -4.6)


def turn(pts, deg):
    t = math.radians(deg)
    return [(x * math.cos(t) - y * math.sin(t), x * math.sin(t) + y * math.cos(t)) for x, y in pts]


def edge_angles(poly):
    out = []
    for a, b in zip(poly, poly[1:] + poly[:1]):
        if math.dist(a, b) > 1e-6:
            out.append(math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 90)
    return out


@pytest.mark.parametrize("deg", [0, 0.25, 30, 269.75])
def test_cut_follows_the_walls_not_a_diagonal(deg):
    cell, spots = turn(CELL, deg), turn([KITCHEN_AT, LIVING_AT], deg)
    pieces = split_by_spots(cell, spots)
    assert len(pieces) == 2
    want = deg % 90
    for piece in pieces:  # 자른 선도 벽과 나란하거나 직각
        for a in edge_angles(piece):
            assert min(abs(a - want), 90 - abs(a - want)) < 0.05, (deg, a)
    assert sum(map(poly_area, pieces)) == pytest.approx(poly_area(cell), abs=1e-6)
    for s, piece in zip(spots, pieces):
        assert in_poly(s, piece)


def test_three_names_split_into_three_without_gaps():
    """주방·거실·현관 셋이 한 칸이면 셋으로, 빈틈·겹침 없이"""
    cell = [(0, 0), (10, 0), (10, 6), (0, 6)]
    spots = [(2, 2), (8, 1.5), (7, 5)]
    pieces = split_by_spots(cell, spots)
    assert len(pieces) == 3
    assert sum(map(poly_area, pieces)) == pytest.approx(60, abs=1e-6)
    for s, piece in zip(spots, pieces):
        assert in_poly(s, piece)
        for a in edge_angles(piece):
            assert min(a, 90 - a) < 1e-6


def test_cut_off_corner_goes_to_the_side_it_opens_onto():
    """자른 선 아래로 떨어져도 거실과 장으로 막힌 복도 칸은 이어진 주방 쪽 몫 (12-17 지예: 붙박이장 옆 복도가 거실로 잡힘)"""
    # 주방(위) 10×4, 거실(왼쪽 아래) 5×6, 오른쪽 아래 복도 2×2는 위 주방으로만 트여 있고 거실과는 장(5~7)으로 막힘
    cell = [(0, 0), (10, 0), (10, 4), (9, 4), (9, 6), (7, 6), (7, 4), (5, 4), (5, 10), (0, 10)]
    kitchen, living = split_by_spots(cell, [(5, 2), (2.5, 7)])
    assert in_poly((8, 5), kitchen) and not in_poly((8, 5), living)
    assert in_poly((2.5, 7), living) and in_poly((5, 2), kitchen)
    assert poly_area(kitchen) + poly_area(living) == pytest.approx(poly_area(cell), abs=0.01)

