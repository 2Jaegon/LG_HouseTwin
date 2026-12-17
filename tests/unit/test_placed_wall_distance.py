"""놓은 가벽만 제조사 벽 이격에 포함하고 현재 3D 외곽을 사용한다."""
import math

import pytest

from core.models import Room
from recommender.gaps import nearest_wall_distance


def room():
    pts = [[0, 0], [10, 0], [10, 10], [0, 10]]
    return Room.model_validate({"floor": pts, "walls": [
        {"wall_id": f"w{i}", "start": pts[i], "end": pts[(i+1) % 4],
         "thickness_m": .1, "scanned": {"length_m": 10, "height_m": 3}}
        for i in range(4)]})


def partition(**changes):
    return {"placement_id": "partition", "sku": "decor:wall", "center_xz": [5.8, 5],
            "yaw_rad": 0, "size_m": [2, 2.4, .1], "base_m": 0, **changes}


def measure(walls, **kw):
    return nearest_wall_distance(room(), [5, 5], 0, [.4, .4, .4], placements=walls, **kw)


@pytest.mark.parametrize("sku", ["decor:wall", "decor:partition"])
def test_exact_wall_like_skus_are_nearest_wall(sku):
    assert measure([partition(sku=sku)]) == {"mm": pytest.approx(550), "complete": True}


@pytest.mark.parametrize("sku", ["decor:tallcab", "decor:bookshelf", "decor:wall-shelf", "unverified:wall"])
def test_furniture_and_similar_names_do_not_become_walls(sku):
    assert measure([partition(sku=sku)])["mm"] == pytest.approx(4750)


@pytest.mark.parametrize("yaw,expected", [(0, 1150), (math.pi/2, 200),
    (math.pi/4, (1.4/math.sqrt(2)-math.sqrt(2)*.2-.05)*1000)])
def test_partition_rotation_uses_its_faces_not_center(yaw, expected):
    result = measure([partition(center_xz=[6.4, 5], yaw_rad=yaw)])
    assert result == {"mm": pytest.approx(expected), "complete": True}


@pytest.mark.parametrize("height,base,expected", [(.5, 1.5, math.hypot(.55, 1)*1000),
                                                (1.6, 1.5, 550)])
def test_low_partition_uses_height_separation(height, base, expected):
    result = measure([partition(size_m=[2, height, .1])], base_m=base)
    assert result["mm"] == pytest.approx(expected)


def test_elevated_partition_and_hidden_partition():
    assert measure([partition(base_m=2)])["mm"] == pytest.approx(math.hypot(.55, 1.6)*1000)
    assert measure([partition()], hidden_placements=["partition"])["mm"] == pytest.approx(4750)
    assert measure([partition()], hidden_walls=["w0", "w1", "w2", "w3"])["mm"] == pytest.approx(550)


@pytest.mark.parametrize("changes", [{"size_m": None}, {"size_m": [2, 0, .1]},
    {"size_m": [2, -1, .1]}, {"center_xz": [float("nan"), 5]}, {"yaw_rad": float("inf")}])
def test_unknown_partition_geometry_prevents_complete_distance(changes):
    result = measure([partition(**changes)])
    assert result["complete"] is False
    assert result["mm"] == pytest.approx(4750)
