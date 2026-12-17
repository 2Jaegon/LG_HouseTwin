"""상향 뚜껑 형식과 전방 통로를 구분하고, 모르는 개방 높이를 만들지 않는다."""
import json
import math
from pathlib import Path

import pytest

from core.models import Clearance, Product, Room, ScannedDims, Wall, Zone
from recommender.fit import FitConfig, Verdict, check_fit, front_space
from recommender.motion_space import check_motion_space
from recommender.pose import Pose, check_pose

ROOT = Path(__file__).resolve().parents[2]
PRODUCTS = {row["sku"]: Product.model_validate(row) for row in
            json.loads((ROOT / "data/catalog/products.json").read_text(encoding="utf-8"))["products"]}
INDEX = json.loads((ROOT / "apps/web/models/products/index.json").read_text(encoding="utf-8"))["models"]
UPWARD = [p for p in PRODUCTS.values() if p.sku in INDEX and
          ((p.category == "washer" and p.options.get("kind") == "통돌이")
           or (p.category == "kimchi_refrigerator" and p.options.get("kind") == "뚜껑형"))]
UNKNOWN_LIDS = [p for p in UPWARD if not p.install_mm.get("lid_open_height")]
CFG = FitConfig(margin_scanned_mm=0, margin_measured_mm=0, scanned_max_conditional=False, passage_mm=800)
POSE = Pose((4, 3), math.pi / 2)


def room():
    corners = [(0, 0), (8, 0), (8, 8), (0, 8)]
    return Room(floor=corners, walls=[Wall(wall_id=f"w{i}", start=point, end=corners[(i + 1) % 4],
                scanned=ScannedDims(length_m=8, height_m=2.5)) for i, point in enumerate(corners)])


def shelf(bottom):
    return {"placement_id": "shelf", "sku": "decor:cab_wall", "center_xz": [4, 3],
            "yaw_rad": math.pi / 2, "size_m": [1.5, .1, 1.5], "base_m": bottom}


def test_all_current_public_unknown_lid_styles_are_included():
    assert sum(p.category == "washer" for p in UNKNOWN_LIDS) == 26
    assert sum(p.category == "kimchi_refrigerator" for p in UNKNOWN_LIDS) == 4


@pytest.mark.parametrize("product", UNKNOWN_LIDS, ids=lambda p: p.sku)
def test_known_upward_style_does_not_assume_a_front_hinged_door(product):
    assert front_space(product, CFG) == (None, False)


@pytest.mark.parametrize("product", UNKNOWN_LIDS, ids=lambda p: p.sku)
def test_low_front_cabinet_checks_passage_without_blocking_an_upward_lid(product):
    before = product.model_dump()
    low = {"placement_id": "low", "sku": "decor:cab_base", "center_xz": [4, 3 + product.product_dims_mm.d / 2000 + .6],
           "yaw_rad": math.pi / 2, "size_m": [1.5, .4, .2], "base_m": 0}
    result = check_pose(room(), product, POSE, CFG, others=[low])
    codes = {row["code"] for row in result.reasons}
    assert result.verdict == Verdict.CONDITIONAL
    assert not codes & {"front_blocked", "front_space_assumed"}
    assert {"lid_path_unknown", "passage_narrow"} <= codes
    assert product.model_dump() == before
    assert "lid_open_height" not in product.install_mm


@pytest.mark.parametrize("sku", ["TR16DV6", "T18DX7", "K220S111"])
def test_unknown_lid_height_is_still_unconfirmed_under_a_high_shelf(sku):
    product = PRODUCTS[sku].model_copy(update={"clearance_mm": Clearance(side=0, top=0, back=0)})
    obstacle = shelf(product.product_dims_mm.h / 1000 + .05)
    checks = check_motion_space(room(), product, POSE, others=[obstacle])
    pending = next(row for row in checks if row["code"] == "lid_path_unknown")
    assert pending["verdict"] == "conditional"
    assert "need_mm" not in pending, "다른 모델 개방 높이를 대신 쓰면 안 된다"
    assert not any(row["code"] == "lid_open_height" for row in checks)
    result = check_pose(room(), product, POSE, CFG, others=[obstacle])
    assert result.verdict == Verdict.CONDITIONAL


@pytest.mark.parametrize("sku", ["TR16DV6", "T18DX7", "K220S111"])
def test_open_space_and_zone_recommendation_do_not_certify_unknown_lid_path(sku):
    product = PRODUCTS[sku].model_copy(update={"clearance_mm": Clearance(side=0, top=0, back=0)})
    result = check_pose(room(), product, POSE, CFG)
    assert result.verdict == Verdict.CONDITIONAL
    assert any(row["code"] == "lid_path_unknown" for row in result.reasons)
    zone = Zone(zone_id="laundry", purpose="utility", wall_ids=["w0"], polygon_m=[(0, 0), (3, 0), (3, 2), (0, 2)])
    fitted = check_fit(room(), zone, product, CFG)
    assert fitted.verdict == Verdict.CONDITIONAL
    assert "lid_path_unknown" in fitted.notes
    assert "front" not in fitted.dims


@pytest.mark.parametrize("bottom,blocked", [(1.447, True), (1.448, False), (1.449, False)])
def test_exact_k135_open_height_boundary_is_preserved(bottom, blocked):
    product = PRODUCTS["K135LW123"]
    assert product.install_mm["lid_open_height"] == 1448
    assert front_space(product, CFG) == (None, False)
    checks = check_motion_space(room(), product, POSE, others=[shelf(bottom)])
    assert any(row["code"] == "lid_open_height" and row["verdict"] == "no_fit" for row in checks) == blocked
    assert any(row["code"] == "lid_path_unknown" for row in checks)


def test_front_loading_washer_and_unknown_style_keep_their_existing_front_check():
    drum = PRODUCTS["F24WDLPR"]
    assert front_space(drum, CFG)[0] == drum.door_swing_mm
    unknown = PRODUCTS["TR16DV6"].model_copy(update={"options": {}})
    assert front_space(unknown, CFG) == (CFG.front_default_mm, True)
