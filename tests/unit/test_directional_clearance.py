"""모델별 비대칭 이격을 폭 합계와 실제 배치에서 같은 방향으로 검사한다."""
import math

import pytest

from core.models import Clearance, Dims, Product, Room, ScannedDims, Wall
from recommender.fit import FitConfig, required_space
from recommender.gaps import measure
from recommender.pose import Pose, check_pose


def product(**gap):
    return Product(sku="directional-fixture", name="비대칭 시험 제품", category="air_purifier",
                   zone_fit=["living"], install_type="freestanding", demo_only=True,
                   source_url=None, source_checked_at=None,
                   product_dims_mm=Dims(w=600, h=1000, d=600),
                   clearance_mm=Clearance(top=0, back=0, **gap))


def room():
    points = [(0, 0), (4, 0), (4, 4), (0, 4)]
    return Room(walls=[Wall(wall_id=f"w{i}", start=p, end=points[(i+1) % 4],
                           thickness_m=.1, scanned=ScannedDims(length_m=4, height_m=2.4))
                       for i, p in enumerate(points)], openings=[], objects=[])


def cabinet(x):
    return {"placement_id": "cab", "sku": "decor:tallcab", "center_xz": [x, 2],
            "yaw_rad": math.pi / 2, "size_m": [.6, 2, .6]}


def test_cabinet_width_sums_distinct_sides_instead_of_doubling():
    need, unknown = required_space(product(left=30, right=40))
    assert need["width"] == 670
    assert unknown is False


def test_one_missing_side_remains_unknown_and_counts_known_side():
    need, unknown = required_space(product(left=30))
    assert need["width"] == 630
    assert unknown is True


@pytest.mark.parametrize("side,gap,blocked", [("left", 30, False), ("left", 29.9, True),
                                             ("right", 40, False), ("right", 39.9, True)])
def test_each_model_side_keeps_its_own_threshold(side, gap, blocked):
    prod, pose = product(left=30, right=40), Pose((2, 2), math.pi / 2)
    obstacle = cabinet(2 + (-1 if side == "left" else 1) * (.6 + gap / 1000))
    gaps = measure(room(), prod, pose, others=[obstacle])
    assert gaps[side]["need_mm"] == (30 if side == "left" else 40)
    assert gaps[side]["ok"] is (not blocked)
    result = check_pose(room(), prod, pose, FitConfig(margin_scanned_mm=0, passage_mm=0), others=[obstacle])
    assert (result.verdict.value == "no_fit") is blocked


def test_directional_override_preserves_symmetric_default_on_other_side():
    prod = product(side=50, left=30)
    assert required_space(prod)[0]["width"] == 680
    gaps = measure(room(), prod, Pose((2, 2), math.pi / 2))
    assert [gaps[x]["need_mm"] for x in ("left", "right")] == [30, 50]


@pytest.mark.parametrize("yaw", [0, math.pi / 2, math.pi, -math.pi / 2])
def test_directional_requirements_rotate_with_product(yaw):
    # right face plus 35 mm: sufficient for left (30), insufficient for right (40).
    ux, uy = math.cos(yaw-math.pi/2), math.sin(yaw-math.pi/2)
    obstacle = cabinet(0)
    obstacle.update(center_xz=[2+ux*.635, 2+uy*.635], yaw_rad=yaw)
    gaps = measure(room(), product(left=30, right=40), Pose((2, 2), yaw), others=[obstacle])
    assert gaps["right"]["ref"] == "cab"
    assert gaps["right"]["ok"] is False


@pytest.mark.parametrize("sign,need", [(-1, 30), (1, 40)])
def test_moving_neighbor_cabinet_keeps_appliance_facing_side_requirement(sign, need):
    other = cabinet(2)
    other.update(sku="directional-fixture", clearance_mm={"left": 30, "right": 40, "back": 50})
    target = product(side=0)
    side = "right" if sign == -1 else "left"
    result = measure(room(), target, Pose((2+sign*.635, 2), math.pi/2), others=[other])
    assert result[side]["need_mm"] == need
    assert result[side]["ok"] is (need <= 35)


def test_space_recommendations_reject_a_narrow_asymmetric_envelope():
    from core.kitchen_context import _comparison_fits
    from core.appliance_rank import _fits
    prod = product(left=30, right=40).model_copy(update={
        "clearance_mm": Clearance(left=30, right=40, back=70, top=25)})
    assert not _comparison_fits(prod, [[0, 0], [.65, 0], [.65, 2.1], [0, 2.1]])
    assert _fits(prod, 650, 2100) is False
    assert _comparison_fits(prod, [[0, 0], [.67, 0], [.67, 2.1], [0, 2.1]])
    assert _fits(prod, 670, 2100) is True


@pytest.mark.parametrize("yaw", [0, math.pi/4, math.pi/2])
def test_nearest_wall_distance_counts_rotated_body_not_center(yaw):
    from recommender.gaps import nearest_wall_distance
    projected = .3*(abs(math.cos(yaw))+abs(math.sin(yaw)))
    result = nearest_wall_distance(room(), [2, 2], yaw, [.6, 1, .6])
    assert result == {"mm": pytest.approx((1.95-projected)*1000), "complete": True}


def test_wall_distance_uses_opening_jambs_and_preserves_unknown_geometry():
    from recommender.gaps import nearest_wall_distance
    from core.models import Opening
    target = room()
    target.openings = [Opening(opening_id="open", wall_id="w0", type="opening", offset_m=1,
                              width_m=2, height_m=2.2)]
    # Through an opening the nearest solid is a diagonal jamb, not a fake closed wall.
    distance = nearest_wall_distance(target, [2, .5], math.pi/2, [.6, 1, .6])
    assert distance["mm"] == pytest.approx(math.hypot(.7, .15)*1000)
    assert distance["complete"] is True
    assert nearest_wall_distance(target, [2, 2], 0, [.6, 1, .6], hidden_walls=["w0", "w1", "w2", "w3"])["complete"] is False
