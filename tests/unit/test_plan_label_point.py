"""도면 칸 이름 자리: 칸 한가운데 (긴 칸에서 왼쪽 끝으로 쏠리지 않는다)"""
from core.plan_read import _inner_point
from worker.rooms import _inside


def test_long_strip_name_sits_at_its_middle():
    x, y = _inner_point([(0, 0), (5000, 0), (5000, 1170), (0, 1170)])
    assert abs(x - 2500) < 150 and abs(y - 585) < 60


def test_rectangular_room_name_sits_at_its_middle():
    x, y = _inner_point([(0, 0), (5000, 0), (5000, 2950), (0, 2950)])
    assert abs(x - 2500) < 150 and abs(y - 1475) < 100


def test_l_shaped_room_name_stays_inside_the_wide_part():
    poly = [(0, 0), (4000, 0), (4000, 1000), (1000, 1000), (1000, 4000), (0, 4000)]
    p = _inner_point(poly)
    assert _inside(p, poly)
