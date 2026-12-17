"""이전 소유 모델 밖의 확인된 공식 설치 조건도 실제 위치로 판정한다."""
import json
from pathlib import Path

import pytest

from core.models import Product
from recommender.appliance_site import evaluate_appliance_site
from recommender.fit import required_space

MICROWAVES = "MW23FDI MWJ23PI MW23FD MW23GDI MW23BDI MW23WDI MW23BPI MW23WD MW23GD MW23BD MW23BP MW30EDN MW20GDN MW20CDN MWE25HD MW25B MWJ25E MWJ20EDN MW22CA MW30BDN MWJ23EI MWJ23P MWJ23E MW22CAI MW25S MWJ25P MW22EA".split()
GAPS = {"left": 100, "right": 100, "back": 100, "top": 200}
ROOT = Path(__file__).resolve().parents[2]


def check(result, name):
    return next(c for c in result["checks"] if c["type"] == name)


@pytest.mark.parametrize("sku", MICROWAVES)
def test_official_microwave_support_is_a_real_height_constraint(sku):
    below = evaluate_appliance_site(sku, base_m=.849, clearance_mm=GAPS)
    assert below["supported"] is True
    assert below["status"] == "no_fit"
    assert check(below, "support_height")["required"] == 850
    boundary = evaluate_appliance_site(sku, base_m=.850, clearance_mm=GAPS)
    assert check(boundary, "support_height")["status"] == "fit"
    assert check(boundary, "door_path")["status"] == "pending"
    assert boundary["status"] == "conditional"


@pytest.mark.parametrize("value", [None, True, float("nan"), float("inf"), -1])
def test_bad_or_missing_microwave_support_never_approves(value):
    assert check(evaluate_appliance_site("MW23FDI", base_m=value), "support_height")["status"] == "pending"


def test_confirmation_cannot_replace_current_microwave_geometry():
    answer = {"support_height": {"verified_by": "technician", "value": 900}}
    result = evaluate_appliance_site("MW23FDI", base_m=.750, answers=answer)
    assert check(result, "support_height")["input"] == 750
    assert result["status"] == "no_fit"


def test_sc5_keeps_asymmetric_minima_and_unknown_hinge_path():
    rows = json.loads((ROOT / "data/catalog/products.json").read_text(encoding="utf8"))["products"]
    p = Product.model_validate(next(x for x in rows if x["sku"] == "SC5GMR80S"))
    assert (p.clearance_mm.lateral("left"), p.clearance_mm.lateral("right")) == (30, 40)
    assert required_space(p)[0] == {"width": 670, "height": 1990, "depth": 670}
    actual = {"left": 30, "right": 39, "back": 50, "top": 25}
    bad = evaluate_appliance_site(p.sku, clearance_mm=actual)
    assert check(bad, "ventilation_right")["status"] == "no_fit"
    good = evaluate_appliance_site(p.sku, clearance_mm={**actual, "right": 40})
    assert good["status"] == "conditional"
    assert check(good, "door_path")["status"] == "pending"


@pytest.mark.parametrize("sku", ["SS4RHS60E", "SS4RWS60E"])
def test_shoe_care_ceiling_and_walls_are_not_front_door_distance(sku):
    result = evaluate_appliance_site(sku, clearance_mm={"left": 50, "right": 50, "back": 50, "top": 199})
    assert result["status"] == "no_fit"
    assert check(result, "ventilation_top")["required"] == 200


def test_performance_recommendation_does_not_become_hard_installation_failure():
    result = evaluate_appliance_site("AS305DWWL", clearance_mm={"left": 100, "right": 100, "back": 100})
    assert result["supported"] is True
    assert result["status"] == "conditional"
    assert all(c["status"] != "no_fit" for c in result["checks"])
    assert any("권장" in c["note"] for c in result["checks"])


def test_corner_air_purifier_requires_real_wall_anchoring_not_a_generic_wall_gap():
    result = evaluate_appliance_site("AS405BWRP", base_m=0)
    assert check(result, "anti_tip_anchor")["status"] == "pending"
    assert not any(c["type"] == "recommended_wall_distance" for c in result["checks"])
    customer = evaluate_appliance_site("AS405BWRP", answers={"anti_tip_anchor": {"confirmed": True, "verified_by": "customer"}})
    assert check(customer, "anti_tip_anchor")["status"] == "pending"
    blocked = evaluate_appliance_site("AS405BWRP", answers={"anti_tip_anchor": {"confirmed": False, "verified_by": "technician"}})
    assert blocked["status"] == "no_fit"


def test_floor_humidifier_cannot_be_approved_on_table_or_near_light():
    result = evaluate_appliance_site("HW500DAS", base_m=.8)
    assert check(result, "floor_support")["status"] == "no_fit"
    result = evaluate_appliance_site("HW500DAS", base_m=0, answers={"light_distance": {"value": 1499, "verified_by": "technician"}})
    assert check(result, "light_distance")["required"] == 1500
    assert check(result, "light_distance")["status"] == "no_fit"


def test_left_right_only_guidance_is_not_copied_behind_product():
    result = evaluate_appliance_site("AS356LSAA")
    assert check(result, "recommended_side_distance")["required"] == 1000
    assert not any(c["type"] == "recommended_wall_distance" for c in result["checks"])


@pytest.mark.parametrize("sku", ["W0082GBE", "W1212GB", "W1213GG"])
def test_verified_wine_cellars_reject_low_upper_shelf(sku):
    result = evaluate_appliance_site(sku, clearance_mm={"left": 100, "right": 100, "back": 100, "top": 99})
    assert check(result, "ventilation_top")["required"] == 100
    assert result["status"] == "no_fit"


@pytest.mark.parametrize("sku", ["HW500DAS", "HW300BBB", "HW300DBL"])
@pytest.mark.parametrize("distance,status", [(999, "no_fit"), (1000, "fit"), (None, "pending")])
def test_humidifier_manufacturer_wall_caution_is_not_performance_guidance(sku, distance, status):
    result = evaluate_appliance_site(sku, base_m=0, facts={"wall_distance_mm": distance, "wall_distance_complete": True})
    wall = check(result, "wall_distance")
    assert wall["status"] == status
    assert wall["required"] == 1000
    assert "권장" not in wall["note"]


def test_incomplete_wall_geometry_does_not_approve_or_hide_known_failure():
    for distance, status in [(900, "no_fit"), (1500, "pending")]:
        result = evaluate_appliance_site("HW500DAS", facts={"wall_distance_mm": distance, "wall_distance_complete": False})
        assert check(result, "wall_distance")["status"] == status


def test_wall_geometry_takes_priority_over_stored_humidifier_confirmation():
    result = evaluate_appliance_site("HW500DAS", facts={"wall_distance_mm": 10, "wall_distance_complete": True},
        answers={"wall_distance": {"value": 2000, "verified_by": "technician"}})
    assert check(result, "wall_distance")["status"] == "no_fit"
