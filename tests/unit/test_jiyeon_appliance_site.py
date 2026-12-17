"""Exact owner SKU site requirements; physical motion never inferred from previews."""
import importlib

import pytest

OVENS = ["ML39BW", "MLJ32ERS", "MLJ32EWSO", "MLJ32HRS", "MLJ32HWS", "MLJ32MRS", "MLJ32PWSO", "MLJ39ER", "MLJ39EW", "MLJ39EWO", "MLJ39HW", "MLJ39KR", "MLJ39PR", "MLJ39WW"]
GAPS = {"left": 100, "right": 100, "back": 100, "top": 200}


def evaluate(sku, **kwargs):
    return importlib.import_module("recommender.appliance_site").evaluate_appliance_site(sku, **kwargs)


def check(result, key):
    return next(c for c in result["checks"] if c["type"] == key)


def answer(value=None, confirmed=None, verified_by="technician"):
    return {"value": value, "confirmed": confirmed, "verified_by": verified_by}


@pytest.mark.parametrize("sku", OVENS)
def test_all_owned_ovens_reject_support_below_850(sku):
    result = evaluate(sku, base_m=.849, clearance_mm=GAPS)
    assert result["status"] == "no_fit"
    item = check(result, "support_height")
    assert item["required"] == 850
    assert item["input"] == pytest.approx(849)
    assert item["source_url"].endswith(sku.lower())


@pytest.mark.parametrize("sku", OVENS)
def test_all_owned_ovens_accept_boundary_but_keep_physical_door_unknown(sku):
    result = evaluate(sku, base_m=.850, clearance_mm=GAPS)
    assert check(result, "support_height")["status"] == "fit"
    assert check(result, "door_path")["status"] == "pending"
    assert result["status"] == "conditional"


@pytest.mark.parametrize("side,minimum", [("left",100),("right",100),("back",100),("top",200)])
def test_oven_heat_clearances_are_checked_separately(side, minimum):
    result = evaluate("MLJ32ERS", base_m=.850, clearance_mm={**GAPS, side:minimum-1})
    assert check(result, "ventilation_"+side)["status"] == "no_fit"


@pytest.mark.parametrize("base", [None, float("nan"),float("inf"),True])
def test_unknown_invalid_or_boolean_support_never_passes(base):
    assert check(evaluate("MLJ32ERS", base_m=base),"support_height")["status"] == "pending"


def test_saved_confirmation_cannot_override_actual_low_oven_position():
    result = evaluate("MLJ32ERS",base_m=.75,answers={"support_height":answer(850)})
    assert check(result,"support_height")["status"] == "no_fit"


def test_unverified_model_is_not_given_other_model_oven_requirements():
    result = evaluate("UNVERIFIED-MICROWAVE",base_m=.75)
    assert result["supported"] is False
    assert result["checks"] == []


@pytest.mark.parametrize("case", [None,"right_side","unknown"])
def test_tap_layout_missing_or_unverified_mirror_keeps_unknown(case):
    answers = {"laundry_tap_case":answer(case)} if case else {}
    result = evaluate("W2421EEAMR",answers=answers)
    assert check(result,"laundry_tap_case")["status"] == "pending"


def test_tap_specific_clearance_uses_measured_projection_end_not_body_gap():
    answers={"laundry_tap_case":answer("rear"), "laundry_tap_rear":answer(200),
             "laundry_tap_left":answer(299),"laundry_tap_right":answer(50)}
    result=evaluate("W2421EEAMR",answers=answers)
    assert check(result,"laundry_tap_left")["status"] == "no_fit"
    assert check(result,"laundry_tap_left")["required"] == 300


def test_documented_left_tap_case_is_not_forced_to_rear_case():
    answers={"laundry_tap_case":answer("left_side_as_illustrated"),
             "laundry_tap_rear":answer(100),"laundry_tap_left":answer(150),"laundry_tap_right":answer(50)}
    result=evaluate("W2421EEAMR",answers=answers)
    assert check(result,"laundry_tap_left")["status"] == "fit"
    assert check(result,"laundry_tap_rear")["status"] == "fit"


def test_customer_layout_and_positive_confirmation_do_not_become_verified():
    result=evaluate("W2421EEAMR",answers={"laundry_tap_case":answer("rear",verified_by="customer"),
                    "water":answer(confirmed=True,verified_by="customer")})
    assert check(result,"laundry_tap_case")["status"] == "pending"
    assert check(result,"water")["status"] == "pending"


def test_ordinary_washer_does_not_inherit_tower_tap_numbers():
    result=evaluate("F24WDLPR",answers={"laundry_tap_case":answer("rear")})
    assert check(result,"laundry_tap_layout")["required"] is None
    assert check(result,"laundry_tap_layout")["status"] == "pending"


def test_dryer_needs_drain_mode_instead_of_always_requiring_external_drain():
    result=evaluate("RD20KNTR")
    assert check(result,"laundry_drain_mode")["status"] == "pending"
    tank=evaluate("RD20KNTR",answers={"laundry_drain_mode":answer("tank"),"drain":answer(confirmed=True)})
    assert check(tank,"laundry_drain_mode")["status"] == "fit"
    assert not any(c["type"]=="drain_route_mm" for c in tank["checks"])


def test_stacked_dryer_tank_mode_is_not_supported():
    result=evaluate("RD20KNTR",facts={"mode":"stacked"},answers={"laundry_drain_mode":answer("tank")})
    assert check(result,"laundry_drain_mode")["status"] == "no_fit"


def test_route_checks_actual_hose_length_and_preserves_unknown_manufacturer_limit():
    answers={"laundry_drain_mode":answer("external_hose"),"drain_route_mm":answer(1201),
             "drain_hose_usable_mm":answer(1200)}
    result=evaluate("RD20KNTR",answers=answers)
    assert check(result,"drain_route_mm")["status"] == "no_fit"
    assert check(result,"drain_hose_spec")["status"] == "pending"
    assert check(result,"drain_hose_spec")["required"] is None


def test_hose_route_without_measured_length_does_not_pass_from_confirmation():
    result=evaluate("F24WDLPR",answers={"water":answer(confirmed=True),"drain":answer(confirmed=True)})
    assert check(result,"inlet_route_mm")["status"] == "pending"
    assert check(result,"drain_route_mm")["status"] == "pending"


@pytest.mark.parametrize("height,status", [(500,"fit"),(501,"no_fit")])
def test_washer_drain_end_height_boundary_is_separate_from_floor_contact(height,status):
    result=evaluate("F24WDLPR",answers={"drain_end_height":answer(height),"drain_end_on_floor":answer(confirmed=False)})
    assert check(result,"drain_end_height")["status"] == status
    assert check(result,"drain_end_on_floor")["status"] == "no_fit"


@pytest.mark.parametrize("value,status",[(49,"no_fit"),(50,"fit"),(1000,"fit"),(1001,"no_fit")])
def test_exact_washer_water_pressure_range(value,status):
    result=evaluate("F24WDLPR",answers={"water_pressure":answer(value)})
    assert check(result,"water_pressure")["status"] == status


def test_documented_pair_requires_its_kit_but_does_not_invent_installed_height():
    facts={"mode":"stacked","lower":"FX25GAR","upper":"RD20ENER"}
    no_kit=evaluate("FX25GAR",facts=facts)
    assert check(no_kit,"installation_kit")["status"] == "pending"
    with_kit=evaluate("FX25GAR",facts={**facts,"kit":"WMKITG"})
    assert check(with_kit,"installation_kit")["status"] == "fit"
    assert check(with_kit,"stack_installed_geometry")["status"] == "pending"
    assert with_kit["status"] == "conditional"


def test_unknown_pair_or_wrong_kit_is_review_not_automatic_fit():
    result=evaluate("FX25GAR",facts={"mode":"stacked","lower":"FX25GAR","upper":"RD20ENER","kit":"WMKITE"})
    assert check(result,"installation_kit")["status"] == "pending"


def test_existing_site_check_format_and_questions_are_compatible():
    module=importlib.import_module("recommender.appliance_site")
    result=evaluate("MLJ32ERS",base_m=.85,clearance_mm=GAPS)
    for item in result["checks"]:
        assert {"type","status","input","required","source_url","note","method","unit"} <= item.keys()
        assert item["status"] in {"fit","pending","no_fit"}
    questions=module.appliance_site_questions("W2421EEAMR")
    assert any(q["type"]=="water" for q in questions)
    assert any(q["type"]=="laundry_tap_case" and q["options"] for q in questions)
    assert module.appliance_site_questions("UNVERIFIED-MICROWAVE")==[]


def test_customer_tap_case_exposes_measurement_questions_without_becoming_confirmed():
    result = evaluate('W2421EEAMR', answers={'laundry_tap_case':answer('rear', verified_by='customer')})
    assert check(result,'laundry_tap_case')['status'] == 'pending'
    assert any(q['type']=='laundry_tap_left' and q['input_type']=='number' for q in result['questions'])
