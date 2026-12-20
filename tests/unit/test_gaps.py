"""옆·뒤·위 남는 틈 재기와 빈틈에 맞춰 폭 늘리기 — 테스트 먼저.

좌표: 4m x 3m 방, 벽 두께 0.1 (안쪽 면은 중심선에서 0.05).
yaw = 정면 방향. UP(π/2)이면 정면이 +y, 등이 아래 벽 w1. 이때 폭 축은 +x라 왼쪽 = -x, 오른쪽 = +x.
"""
import math

import pytest

from core.models import Clearance, Dims, Product, Room, ScannedDims, Wall
from recommender.fit import FitConfig
from recommender.gaps import fill_width, measure, slide_fix
from recommender.pose import Pose, check_pose

UP = math.pi / 2
CFG = FitConfig(margin_scanned_mm=30, margin_measured_mm=5)


def room(h=2.4):
    pts = [((0, 0), (4, 0)), ((4, 0), (4, 3)), ((4, 3), (0, 3)), ((0, 3), (0, 0))]
    return Room(walls=[Wall(wall_id=f"w{i + 1}", start=a, end=b, thickness_m=0.1,
                            scanned=ScannedDims(length_m=math.dist(a, b), height_m=h)) for i, (a, b) in enumerate(pts)],
                openings=[], objects=[])


def item(w=600, h=1860, d=700, side=4, top=15, back=None, sku="T-FM", install="built_in_look"):
    return Product(sku=sku, name="테스트", category="refrigerator", zone_fit=["kitchen"], install_type=install,
                   product_dims_mm=Dims(w=w, h=h, d=d), clearance_mm=Clearance(side=side, top=top, back=back),
                   source_url=None, source_checked_at=None, demo_only=True)


def cab(center, w=0.6, h=2.2, d=0.6, yaw=UP, pid="pl_cab", **extra):
    return {"placement_id": pid, "sku": "decor:tallcab", "center_xz": list(center), "yaw_rad": yaw, "size_m": [w, h, d], **extra}


def test_side_gaps_to_walls_in_mm():
    # 폭 0.6, 가운데 x=1.0 → 왼쪽 면 0.7, 왼쪽 벽 안쪽 면 0.05 → 650 mm. 오른쪽 면 1.3 → 벽 3.95까지 2650 mm
    g = measure(room(), item(), Pose((1.0, 0.45), UP), CFG)
    assert g["left"]["mm"] == pytest.approx(650, abs=0.5) and g["left"]["ref"] == "w4" and g["left"]["kind"] == "wall"
    assert g["right"]["mm"] == pytest.approx(2650, abs=0.5) and g["right"]["ref"] == "w2"


def test_back_and_top_gap():
    # 깊이 0.7, 가운데 y=0.45 → 등 0.10, 벽 안쪽 면 0.05 → 50 mm. 천장 2400 - 1860 = 540 mm
    g = measure(room(), item(), Pose((1.0, 0.45), UP), CFG)
    assert g["back"]["mm"] == pytest.approx(50, abs=0.5) and g["back"]["ref"] == "w1"
    assert g["top"]["mm"] == pytest.approx(540, abs=0.5)


def test_neighbor_cabinet_is_nearer_than_wall():
    # 오른쪽에 키큰장: 왼쪽 면 x=1.31 → 냉장고 오른쪽 면 1.3에서 10 mm
    g = measure(room(), item(), Pose((1.0, 0.45), UP), CFG, others=[cab((1.61, 0.4))])
    assert g["right"]["mm"] == pytest.approx(10, abs=0.5)
    assert g["right"]["ref"] == "pl_cab" and g["right"]["kind"] == "placement"


def test_need_comes_from_product_clearance():
    g = measure(room(), item(side=4, top=15), Pose((1.0, 0.45), UP), CFG, others=[cab((1.61, 0.4))])
    assert g["right"]["need_mm"] == 4 and g["right"]["ok"] is True
    assert g["top"]["need_mm"] == 15 and g["top"]["ok"] is True
    assert g["back"]["need_mm"] is None and g["back"]["ok"] is None  # LGE.COM에 값이 없으면 판단하지 않는다


def test_gap_smaller_than_need_is_not_ok():
    g = measure(room(), item(side=4), Pose((1.0, 0.45), UP), CFG, others=[cab((1.602, 0.4))])  # 틈 2 mm
    assert g["right"]["mm"] == pytest.approx(2, abs=0.5) and g["right"]["ok"] is False


def test_cabinet_next_to_appliance_inherits_neighbor_need():
    # 장을 고르면: 옆 가전이 요구하는 옆 여유(4 mm)가 그 틈의 기준이 된다
    fridge = {"placement_id": "pl_rf", "sku": "T-FM", "center_xz": [1.0, 0.45], "yaw_rad": UP, "size_m": [0.6, 1.86, 0.7], "side_mm": 4}
    c = item(w=600, h=2200, d=600, side=0, top=0, back=0, sku="decor:tallcab", install="freestanding")
    g = measure(room(), c, Pose((1.602, 0.4), UP), CFG, others=[fridge])
    assert g["left"]["ref"] == "pl_rf" and g["left"]["need_mm"] == 4 and g["left"]["ok"] is False


def test_things_not_beside_are_ignored():
    # 앞쪽 멀리 있는 가구는 옆 틈이 아니다
    g = measure(room(), item(), Pose((1.0, 0.45), UP), CFG, others=[cab((2.0, 2.0))])
    assert g["right"]["ref"] == "w2"


def test_lower_things_do_not_count_for_item_on_top():
    g = measure(room(), item(h=300, d=300, w=300), Pose((1.0, 0.45), UP), CFG, others=[cab((1.5, 0.45), h=0.85)], base=0.9)
    assert g["right"]["ref"] == "w2"


def test_rotated_item_uses_its_own_axes():
    # 정면이 +x (yaw 0) → 등이 왼쪽 벽 w4. 폭 축은 -y라 '왼쪽'은 위쪽 벽 w3
    g = measure(room(), item(), Pose((0.45, 1.5), 0.0), CFG)
    assert g["back"]["ref"] == "w4" and g["back"]["mm"] == pytest.approx(50, abs=0.5)
    assert {g["left"]["ref"], g["right"]["ref"]} == {"w1", "w3"}


def test_gap_has_line_endpoints_for_drawing():
    g = measure(room(), item(), Pose((1.0, 0.45), UP), CFG)
    a, b = g["left"]["line"]
    assert a == pytest.approx([0.7, 0.45], abs=1e-3) and b == pytest.approx([0.05, 0.45], abs=1e-3)


def test_fill_width_between_fridge_and_wall():
    # 냉장고(오른쪽 면 1.3, 옆 4 mm 필요)와 오른쪽 벽(3.95) 사이에 놓인 장 → 1.304 ~ 3.95를 꽉 채운다
    fridge = {"placement_id": "pl_rf", "sku": "T-FM", "center_xz": [1.0, 0.45], "yaw_rad": UP, "size_m": [0.6, 1.86, 0.7], "side_mm": 4}
    c = item(w=600, h=2200, d=600, side=0, top=0, back=0, sku="decor:tallcab", install="freestanding")
    out = fill_width(room(), c, Pose((2.5, 0.4), UP), CFG, others=[fridge])
    assert out is not None
    center, w = out
    assert w == pytest.approx(3.95 - 1.304, abs=1e-3)
    assert center[0] == pytest.approx((3.95 + 1.304) / 2, abs=1e-3) and center[1] == pytest.approx(0.4)


def test_fill_width_refuses_when_overlapping():
    fridge = {"placement_id": "pl_rf", "sku": "T-FM", "center_xz": [1.0, 0.45], "yaw_rad": UP, "size_m": [0.6, 1.86, 0.7], "side_mm": 4}
    c = item(w=600, h=2200, d=600, side=0, top=0, back=0, sku="decor:tallcab", install="freestanding")
    assert fill_width(room(), c, Pose((1.2, 0.4), UP), CFG, others=[fridge]) is None


# ---- 맞추기: 눈으로는 들어갔는데 조금 겹치거나 옆 여유가 모자랄 때 (지예, 2026-12-16) ----
# 냉장고(오른쪽 면 1.3, 옆 4 mm) 오른쪽에 1.304 ~ 1.904 = 꼭 0.6 m 빈틈, 그 오른쪽에 장 B
FRIDGE_PL = {"placement_id": "pl_rf", "sku": "T-FM", "center_xz": [1.0, 0.45], "yaw_rad": UP, "size_m": [0.6, 1.86, 0.7], "side_mm": 4}
B_CAB = cab((2.204, 0.4), pid="pl_b")


def _cab_item(w_mm=600):
    return item(w=w_mm, h=2200, d=600, side=0, top=0, back=0, sku="decor:tallcab", install="freestanding")


def test_slide_fix_pushes_out_of_a_hair_overlap():
    # 0.01 mm 왼쪽으로 치우쳐 냉장고 옆 여유 4 mm를 못 채움 → 오른쪽으로 0.01 mm
    g = measure(room(), _cab_item(), Pose((1.604 - 1e-5, 0.4), UP), CFG, others=[FRIDGE_PL, B_CAB])
    out = slide_fix(g, 0.6)
    assert out["w"] is None and out["short_mm"] is None
    assert out["shift_u"] == pytest.approx(1e-5, abs=2e-6)


def test_slide_fix_moves_away_when_one_side_is_open():
    # 냉장고에 2 mm만 띄움, 오른쪽은 벽까지 비었음 → 오른쪽으로 2 mm
    g = measure(room(), _cab_item(), Pose((1.602, 0.4), UP), CFG, others=[FRIDGE_PL])
    out = slide_fix(g, 0.6)
    assert out["shift_u"] == pytest.approx(0.002, abs=1e-5) and out["w"] is None


def test_slide_fix_shrinks_a_stretchable_cabinet_to_the_slot():
    g = measure(room(), _cab_item(620), Pose((1.604, 0.4), UP), CFG, others=[FRIDGE_PL, B_CAB])
    out = slide_fix(g, 0.62, stretch=True)
    assert out["w"] == pytest.approx(0.6, abs=1e-5) and out["shift_u"] == pytest.approx(0, abs=1e-5)


def test_slide_fix_tells_how_much_a_fixed_size_item_is_short():
    g = measure(room(), _cab_item(620), Pose((1.604, 0.4), UP), CFG, others=[FRIDGE_PL, B_CAB])
    out = slide_fix(g, 0.62)
    assert out["w"] is None and out["short_mm"] == pytest.approx(20, abs=0.1) and out["slot_mm"] == pytest.approx(600, abs=0.1)


def test_slide_fix_does_not_shrink_below_the_smallest_width_allowed():
    # 1.3 m 장을 0.6 m 틈에: 반 넘게 줄여야 하면 줄이지 않고 모자란 mm로
    g = measure(room(), _cab_item(1300), Pose((1.604, 0.4), UP), CFG, others=[FRIDGE_PL, B_CAB])
    out = slide_fix(g, 1.3, stretch=True, min_w=0.65)
    assert out["w"] is None and out["short_mm"] == pytest.approx(700, abs=0.1)

@pytest.mark.parametrize("center,free_mm", [((2.0, 2.185), 350), ((2.0, 2.385), 150)])
def test_door_shortage_changes_with_same_washer_position(center, free_mm):
    p = item(w=700, h=990, d=830, install="freestanding").model_copy(
        update={"category": "washer", "door_swing_mm": 580}
    )
    pose = Pose(center, UP)
    report = measure(room(), p, pose, CFG)
    assert report["front"]["mm"] == free_mm
    assert report["front"]["need_mm"] == 580
    assert report["front"]["basis"] == "official"
    assert report["front"]["ok"] is False
    assert report["passage"]["ok"] is None
    from recommender.pose import check_pose
    reason = next(r for r in check_pose(room(), p, pose, CFG).reasons if r["code"] == "front_blocked")
    assert (reason["have_mm"], reason["need_mm"], reason["short_mm"]) == (free_mm, 580, 580 - free_mm)


def test_exact_builtin_front_rule_and_pedestrian_depth_are_independent():
    p = item(w=598, h=815, d=567, sku="DUE6BGE", install="built_in").model_copy(update={"category": "dishwasher"})
    from recommender.cabinet_fit import load_rules
    from recommender.door_clearance import door_front_requirement
    from recommender.pose import check_pose

    requirement = door_front_requirement(p, load_rules().get(p.sku))
    # Door has 10 mm spare. Only 10 mm remains for a person; that has its own design criterion.
    result = measure(room(), p, Pose((2.0, 2.0665), UP), CFG, front_requirement=requirement)
    assert (result["front"]["mm"], result["front"]["need_mm"], result["front"]["ok"]) == (600, 590, True)
    assert (result["passage"]["mm"], result["passage"]["need_mm"], result["passage"]["basis"]) == (10, 600, "design")
    pose = Pose((2.0, 2.3165), UP)
    reason = next(r for r in check_pose(room(), p, pose, CFG, front_requirement=requirement).reasons
                  if r["code"] == "front_blocked")
    assert (reason["have_mm"], reason["need_mm"], reason["short_mm"]) == (350, 590, 240)
    assert reason["source"]["reference_plane"] == "product_front"
    unknown = measure(room(), p, pose, CFG)["front"]
    assert unknown["basis"] == "unknown" and unknown["need_mm"] is None and unknown["ok"] is None


def test_appliance_facing_an_opening_measures_to_the_next_real_obstacle():
    from core.models import Opening
    r = room()
    r.openings.append(Opening(opening_id="opening", wall_id="w3", type="opening", offset_m=1.4,
                              width_m=1.2, height_m=2.2))
    p = item(w=700, h=990, d=830, install="freestanding").model_copy(
        update={"category": "washer", "door_swing_mm": 580}
    )
    pose = Pose((2, 2.185), UP)
    assert measure(r, p, pose, CFG)["front"]["mm"] is None
    assert measure(r, p, pose, CFG, hidden_openings={"opening"})["front"]["mm"] == 350
    from recommender.pose import check_pose
    assert "front_blocked" not in {reason["code"] for reason in check_pose(r, p, pose, CFG).reasons}


def test_upward_and_missing_door_dimensions_do_not_look_official():
    p = item(install="freestanding")
    position = Pose((2, 2), UP)
    assert measure(room(), p, position, CFG)["front"]["basis"] == "assumed"
    top_loader = p.model_copy(update={"category": "washer", "options": {"kind": "통돌이"}})
    gaps = measure(room(), top_loader, position, CFG)
    assert "front" not in gaps and gaps["passage"]["basis"] == "design"


def test_rotation_preserves_product_left_and_right_with_asymmetric_requirements():
    p = item().model_copy(update={"clearance_mm": Clearance(left=30, right=40, back=40, top=25)})
    pose = Pose((0.365, 1.5), UP)
    first = measure(room(), p, pose, CFG)
    turned = measure(room(), p, Pose(pose.center_xz, pose.yaw_rad + math.pi), CFG)
    assert (first["left"]["mm"], first["left"]["need_mm"], first["left"]["ref"]) == (15, 30, "w4")
    assert (turned["right"]["mm"], turned["right"]["need_mm"], turned["right"]["ref"]) == (15, 40, "w4")


def test_model_render_envelope_does_not_shift_official_door_reference_plane():
    p = item(w=700, h=990, d=830, install="freestanding").model_copy(
        update={"category": "washer", "door_swing_mm": 580}
    )
    visual = p.model_copy(update={"product_dims_mm": Dims(w=720, h=990, d=1030)})
    original = Pose((2, 2.185), UP)
    shifted = Pose((2, 2.285), UP)
    result = check_pose(room(), visual, shifted, CFG, front_body=(p, original))
    reason = next(row for row in result.reasons if row["code"] == "front_blocked")
    assert (reason["have_mm"], reason["need_mm"], reason["short_mm"]) == (350, 580, 230)
