"""주방 영역 검사 (core.kitchen_area.check_zone): 꼭짓점만이 아니라 변 전체가 방 안이어야 한다."""
from types import SimpleNamespace

from core.kitchen_area import check_zone
from core.kitchen_area import foot, foot_inside
import math
import pytest

# ㄱ자 방: 4 × 4 m에서 오른쪽 위 2 × 2 m가 빠졌다 (빠진 곳은 방 밖)
L_ROOM = SimpleNamespace(floors=[[(0, 0), (4, 0), (4, 2), (2, 2), (2, 4), (0, 4)]], floor=None, walls=[])


@pytest.mark.parametrize("yaw",[0, math.pi/2, .6])
def test_island_footprint_includes_real_rear_parts_and_front_space(yaw):
    p={"center_xz":[2,2],"size_m":[1,.91,.6],"yaw_rad":yaw,"cab":{
       "rear_finish":{"parts":[{"box":[-500,80,-368,500,910,-350]}]},
       "worktop_extension_parts":[{"box":[-500,880,-600,500,910,-300]}]}}
    f=(math.cos(yaw),math.sin(yaw))
    depths=[(x-2)*f[0]+(z-2)*f[1] for x,z in foot(p)]
    assert min(depths)==pytest.approx(-.6)
    assert max(depths)==pytest.approx(.3)
    # The appliance body remains 600mm; extension geometry must not silently escape the selected area.
    assert p["size_m"][2]==.6
    u=(-f[1],f[0])
    region=[(2+a*.6*u[0]+b*f[0],2+a*.6*u[1]+b*f[1]) for a,b in [(-1,-.4),(1,-.4),(1,1),(-1,1)]]
    assert not foot_inside(p,[region],required_front_m=.6)


def test_rect_inside_the_l_room_is_fine():
    assert check_zone(L_ROOM, [[0, 0], [4, 0], [4, 2], [0, 2]]) is None
    assert check_zone(L_ROOM, [[1.5, 1.5], [4.0, 1.5], [4.0, 1.9], [1.5, 1.9]]) is None


def test_edge_crossing_the_missing_corner_is_refused():
    # 꼭짓점 넷은 다 방 안인데 변 하나가 빠진 곳(x > 2, y > 2)을 가로지른다
    diag = [[0.5, 3.5], [1.0, 3.5], [3.9, 1.9], [3.9, 1.0]]
    assert check_zone(L_ROOM, diag) is not None


def test_two_floors_with_a_gap_between_are_not_one_area():
    room = SimpleNamespace(floors=[[(0, 0), (2, 0), (2, 2), (0, 2)], [(3, 0), (5, 0), (5, 2), (3, 2)]], floor=None, walls=[])
    assert check_zone(room, [[0.5, 0.5], [4.5, 0.5], [4.5, 1.5], [0.5, 1.5]]) is not None


def test_a_few_cm_past_the_scanned_floor_edge_is_wall_thickness():
    room = SimpleNamespace(floors=[[(0, 0), (4, 0), (4, 4), (0, 4)]], floor=None, walls=[])
    assert check_zone(room, [[-0.06, 1], [1, 1], [1, 3], [-0.06, 3]]) is None  # 스캔 바닥 테두리 6 cm 밖 (벽 두께 안)
    assert check_zone(room, [[-0.3, 1], [1, 1], [1, 3], [-0.3, 3]]) is not None
