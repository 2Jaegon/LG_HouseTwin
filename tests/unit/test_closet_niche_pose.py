"""붙박이장을 치운 빈 칸: 장 앞면 구멍은 벽이 아니라서 다른 장을 넣어도 '벽을 뚫고 들어감'이 아니다 (지예 12-19)."""
import math

import pytest

from core.decor import decor_product
from core.models import Opening, Room, ScannedDims, Wall
from recommender.fit import FitConfig
from recommender.pose import Pose, check_pose

CFG = FitConfig(scanned_max_conditional=False)
UP = math.pi / 2


def _room(closet=True, height=2.4):
    """안쪽 깊이 0.5 m 칸(y 0~0.6) 앞에 벽(y 0.6), 그 벽의 x 1~3이 붙박이장 앞면."""
    pts = [(0, 0), (6, 0), (6, 4), (0, 4)]
    wall = lambda i, a, b: Wall(wall_id=i, start=a, end=b, thickness_m=0.1, scanned=ScannedDims(length_m=math.dist(a, b), height_m=2.4))
    return Room(walls=[*(wall(f"w{i}", pts[i], pts[(i + 1) % 4]) for i in range(4)), wall("front", (0, 0.6), (6, 0.6))],
                openings=[Opening(opening_id="op1", type="opening", wall_id="front", offset_m=1.0, width_m=2.0, height_m=height, closet=closet)])


def _codes(room, x=2.0):
    prod = decor_product("decor:wardrobe", [1.8, 2.0, 0.6])  # 앞이 벽 두께 안까지 나온다
    return {r["code"] for r in check_pose(room, prod, Pose((x, 0.35), UP), CFG).reasons}


def test_cabinet_deeper_than_the_niche_stands_in_the_closet_front():
    assert "hits_wall" not in _codes(_room())


@pytest.mark.parametrize("room,x", [(_room(), 3.0), (_room(height=1.9), 2.0), (_room(closet=False), 2.0)],
                         ids=["구멍 옆 벽", "구멍 위 윗벽", "붙박이장 앞이 아닌 구멍"])
def test_the_rest_of_that_wall_still_blocks(room, x):
    assert "hits_wall" in _codes(room, x)
