"""겹친 영역 떼어 내기 기하 (core.zone_clip)."""
import math

import pytest
from core.kitchen_area import in_poly, poly_area
from core.zone_clip import leftover


def box(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def turn(poly, deg):
    t = math.radians(deg)
    return [(x * math.cos(t) - y * math.sin(t), x * math.sin(t) + y * math.cos(t)) for x, y in poly]


def test_hole_in_the_middle_stays_one_piece():
    """가운데에 그린 영역 둘레에 남은 곳은 이어져 있으니 한 조각 (예전엔 둘로 잘려 '기타'가 둘이었다, 12-16)"""
    rest = leftover(box(0, 0, 8, 4.5), box(2, 1, 5, 3.5))
    assert len(rest) == 1
    assert poly_area(rest[0]) == pytest.approx(36 - 7.5, abs=1e-6)
    assert not in_poly((3.5, 2.25), rest[0])  # 새 영역 자리는 빠지고
    for p in [(1, 2), (6, 2), (3.5, 0.5), (3.5, 4)]:  # 둘레는 다 들어간다
        assert in_poly(p, rest[0])


def test_hole_under_slanted_edge_stays_one_piece():
    """집도면 거실처럼 윗변이 비스듬한 영역 가운데에 그려도 한 조각"""
    living = [(10.9, 9.8), (10.9, 16.2), (5, 16.2), (5, 9.14)]
    new = box(7, 11.5, 9, 13.5)
    rest = leftover(living, new)
    assert len(rest) == 1
    assert poly_area(rest[0]) == pytest.approx(poly_area(living) - 4, abs=0.15)
    assert not in_poly((8, 12.5), rest[0]) and in_poly((6, 12.5), rest[0]) and in_poly((10, 12.5), rest[0])


def test_two_holes_stay_one_piece():
    rest = leftover(box(0, 0, 10, 4), box(1, 1, 3, 3)) or []
    rest2 = leftover(rest[0], box(6, 1, 8, 3)) if rest else []
    assert len(rest2) == 1 and poly_area(rest2[0]) == pytest.approx(40 - 8, abs=1e-6)
    assert not in_poly((2, 2), rest2[0]) and not in_poly((7, 2), rest2[0]) and in_poly((5, 2), rest2[0])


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


def test_dragged_slanted_corner_is_quick_and_stays_simple():
    import time
    t = time.time()
    rest = leftover(box(0, 0, 5, 6), [(0.3, 0.3), (3, 0.3), (3.4, 3.2), (0.3, 2.5)])  # 꼭짓점 하나를 비스듬히 끈 주방
    assert time.time() - t < 1.0
    assert all(len(p) <= 30 for p in rest)
    assert sum(map(poly_area, rest)) == pytest.approx(30 - poly_area([(0.3, 0.3), (3, 0.3), (3.4, 3.2), (0.3, 2.5)]), abs=0.15)


def test_union_joins_pieces_sharing_an_edge_but_not_a_corner():
    from core.zone_clip import union
    one = union([box(0, 0, 2, 2), box(2, 0, 4, 2)])
    assert one and len(one) == 4 and poly_area(one) == pytest.approx(8, abs=1e-6)
    assert union([box(0, 0, 2, 2), box(2, 2, 4, 4)]) is None  # 꼭짓점만 닿음
    assert union([box(0, 0, 2, 2), box(3, 0, 4, 2)]) is None  # 떨어짐


def test_slanted_sliver_left_by_drawn_zone_is_dropped():
    """대각선으로 나뉜 예전 자동 영역 위에 반듯한 영역을 그리면 남는 세모 띠(평균 두께 0.2 m 남짓)는 '기타'로 남기지 않는다 (12-17)"""
    kitchen = [(-0.91, -0.93), (-0.23, -6.83), (6.0, -6.83), (6.0, -0.93)]  # 집도면 스캔 집 주방 쪽: 거실과 맞닿은 변이 비스듬
    assert leftover(kitchen, box(-0.6, -6.83, 6.0, -0.93)) == []


def _hugs(piece, edge_pts, tol=0.03):
    """piece의 꼭짓점 가운데 edge_pts 근처(tol)에 붙은 것이 있는지"""
    return any(math.dist(p, q) < tol for p in piece for q in edge_pts)


def test_hairline_left_along_new_zone_border_is_not_kept():
    """시험 집(집도면+스캔): 자동 '주방 및 식당' 위에 주방을 다시 그리면 남은 복도가 '기타'가 되는데,
    새 주방이 벽 축에 맞춰 1° 미만 돌아가 있어 두 테두리 사이 1~2 cm 실오라기가 기타 모양에 붙어 주방 둘레를 돌았다.
    그래서 기타를 고르면 주방 테두리까지 같이 골라져 보였다 (12-21). 남은 기타는 복도 띠만이어야 한다"""
    old = [(6.09, -6.8), (6.07, -0.83), (3.38, -0.84), (3.38, 0.57), (1.24, 0.56), (1.23, 2.7), (-0.37, 2.69),
           (-0.36, 1.01), (-0.35, -0.93), (-0.4, -0.93), (-0.38, -6.83), (3.13, -6.81)]
    kitchen = [(1.251104, -6.815511), (6.093001, -6.794383), (6.066971, -0.829144), (3.38308, -0.840856),
               (3.376925, 0.569656), (1.218919, 0.560239)]
    rest = leftover(old, kitchen)
    assert len(rest) == 1
    hall = rest[0]
    assert max(p[0] for p in hall) < 1.3  # 주방 쪽(x 1.25 ~ 6.09)으로 뻗은 꼭짓점이 없다
    assert not _hugs(hall, [(6.09, -6.8), (6.07, -0.83), (6.09, -3.85)])
    assert poly_area(hall) == pytest.approx(poly_area(old) - poly_area(kitchen), abs=0.2)


def test_hairline_left_inside_old_zone_after_drawing_other_is_not_kept():
    """같은 집에서 복도 자리에 기타를 그리면, 남은 주방 모양이 기타 띠 안으로 실오라기를 뻗었다"""
    old = [(6.09, -6.8), (6.07, -0.83), (3.38, -0.84), (3.38, 0.57), (1.24, 0.56), (1.23, 2.7), (-0.37, 2.69),
           (-0.36, 1.01), (-0.35, -0.93), (-0.4, -0.93), (-0.38, -6.83), (3.13, -6.81)]
    other = [(-0.354259, -6.813335), (1.220733, -6.806462), (1.179259, 2.698335), (-0.395733, 2.691462)]
    rest = leftover(old, other)
    assert len(rest) == 1
    assert min(p[0] for p in rest[0]) > 1.1  # 기타 띠(x -0.4 ~ 1.2) 안쪽으로 들어간 꼭짓점이 없다


PROD_HAIRLINE = [  # 운영 시험 집에 저장된 실오라기 붙은 영역 둘 (12-21)
    [(1.2323, 2.6289), (-0.3666, 2.6219), (-0.351, -0.928), (-0.4016, -0.9283), (-0.3758, -6.8282), (6.094, -6.8),
     (6.0812, -3.8501), (6.093, -6.7944), (1.2512, -6.8155)],
    [(1.22, -6.81), (-0.35, -6.81), (-0.38, -0.93), (-0.38, -6.83), (6.09, -6.8), (6.07, -0.83), (3.38, -0.84),
     (3.38, 0.57), (1.24, 0.56), (1.23, 2.7), (1.18, 2.7)],
]


@pytest.mark.parametrize("poly", PROD_HAIRLINE)
def test_unsliver_cleans_saved_hairline_once(poly):
    from core.zone_clip import unsliver
    clean = unsliver(poly)
    assert clean is not None and poly_area(clean) == pytest.approx(poly_area(poly), rel=0.02)
    assert unsliver(clean) is None


@pytest.mark.parametrize("poly", [
    [(0, 0), (6, 0), (5, 3), (1, 3)],  # 사다리꼴
    [(0, 0), (6, 0), (0, 6 * math.tan(math.radians(30)))],  # 30° 뾰족한 끝
    [(0, 0), (6, 0), (6, 6 * math.tan(math.radians(4)))],  # 4° 아주 뾰족한 끝 (일부러 그린 모양은 되짚는 점이 없다)
    [(0.5, 0), (5, 0), (5, 4), (0, 4), (0, 0.5)],  # 모따기
    leftover(box(0, 0, 8, 4.5), box(2, 1, 5, 3.5))[0],  # 구멍을 다리로 이은 고리
    turn(box(0, 0, 4, 3), 0.3),
])
def test_unsliver_leaves_ordinary_shapes_alone(poly):
    from core.zone_clip import unsliver
    assert unsliver(poly) is None
