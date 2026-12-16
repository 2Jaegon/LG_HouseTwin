"""Owner dishwasher guide scope, separate from photo rig estimates."""
import importlib
import json
from pathlib import Path

import pytest
from core.models import Product
from recommender.cabinet import normalize
from recommender.cabinet_fit import load_rules
from recommender.door_clearance import door_front_requirement

ROOT=Path(__file__).resolve().parents[2]
CATALOG={p["sku"]:p for p in json.loads((ROOT/"data/catalog/products.json").read_text(encoding="utf-8"))["products"]}
OWNED=["DEE6BGE","DEE6EWE","DUB61TBE","DUE1BGL1E","DUE1BGLE","DUE4BGE","DUE4BGL1E","DUE5BGE","DUE5BGHE","DUE5BGL1E","DUE5BGL2E","DUE5MBL2E","DUE6BGE","DUE6BGL1E","DUE6BGL2E","DUE6BGL3E","DUE6BGLE","DUE6EWL2E","DUE6GLE","DUE6GLHE","DUE6PFL3E"]


def prod(sku="DEE6BGE"):
    return Product.model_validate(CATALOG[sku])


def cab(h=820,d=600,toe=100):
    return normalize({"kind":"dishwasher","mode":"existing","outer_mm":{"w":636,"h":h+30,"d":d},"measured_mm":{"w":600,"h":h,"d":d},"parts":{"toe_kick":toe}})


def checks(c=None, context=None, sku="DEE6BGE"):
    helper=importlib.import_module("recommender.door_clearance").dishwasher_installation_checks
    return {x["code"]:x for x in helper(prod(sku),c or cab(),load_rules().get(sku),context or {})}


@pytest.mark.parametrize("sku", OWNED)
def test_every_owned_model_has_one_exact_official_front_rule(sku):
    rule=load_rules().get(sku)
    assert rule is not None
    got=door_front_requirement(prod(sku),rule)
    assert got["mm"]==590 and got["confirmed"]
    assert got["source"]["reference_plane"]=="product_front"


def test_existing_schema_two_model_is_not_duplicated_or_converted():
    rule=load_rules().get("DUE6BGL1E")
    assert rule["schema"]==2 and rule["id"]=="bay-due6bgl1e"
    assert rule["product"]["toe_type_mm"]["v"]==150


@pytest.mark.parametrize("sku",["DEE6BGE","DEE6EWE"])
def test_de_low_toe_is_an_exact_new_guide_scope_not_du_or_rig_inheritance(sku):
    rule=load_rules().get(sku)
    assert rule["toe_kick_mm"]["nominal"]==100
    assert set(rule["applies_to"])=={"DEE6BGE","DEE6EWE"}
    assert rule["door_front"]["source"]["checked_at"]=="2026-12-16"
    assert rule["door_front"]["source"]["image_url"].endswith("recommend-list04-05.png")
    assert "hinge" not in rule["door_front"]


def test_120_toe_with_820_inside_height_is_confirmed_shortage():
    result=checks(cab(h=820,toe=120))
    assert result["dw_leg_height"]["status"]=="blocked"
    assert result["dw_leg_height"]["need_mm"]==835
    assert result["dw_leg_adjustment"]["need_mm"]==20


def test_120_toe_boundary_has_room_but_actual_leg_and_toe_depth_need_confirmation():
    result=checks(cab(h=835,toe=120))
    assert result["dw_leg_height"]["status"]=="ok"
    assert result["dw_leg_adjustment"]["status"]=="check"
    assert result["dw_toe_recess"]["status"]=="site"


def test_measured_leg_adjustment_is_checked_separately_from_available_height():
    good=checks(cab(h=835,toe=120),{"leg_lift_mm":20})
    bad=checks(cab(h=835,toe=120),{"leg_lift_mm":19})
    assert good["dw_leg_adjustment"]["status"]=="ok"
    assert bad["dw_leg_adjustment"]["status"]=="blocked"


def test_outside_low_toe_guide_scope_does_not_become_fit():
    result=checks(cab(h=880,toe=150),{"leg_lift_mm":50})
    assert result["dw_toe_height"]["status"]=="check"


def test_missing_toe_and_height_do_not_take_default_as_measurement():
    c=cab();c["measured_mm"]["h"]=None
    result=checks(c,{"toe":{"h":None}})
    assert result["dw_toe_height"]["status"]=="check"
    assert result["dw_leg_height"]["status"]=="check"


def test_590_depth_uses_guide_alternative_without_claiming_standard_manual_fit():
    result=checks(cab(d=590))
    assert result["dw_manual_standard"]["status"]=="check"
    assert result["dw_hose_space"]["status"]=="check"
    assert "호스" in result["dw_hose_space"]["detail"]


def test_construction_intent_does_not_verify_recess_hoses_or_fixing():
    result=checks(context={"construction_allowed":True})
    assert result["dw_toe_recess"]["status"]=="site"
    assert result["dw_hose_space"]["status"]=="site"
    assert result["dw_fixation"]["status"]=="site"


def test_confirmed_hose_pinch_or_fixing_failure_is_blocked():
    result=checks(context={"hose":{"confirmed":False,"verified_by":"technician"},"fixation":{"confirmed":False,"verified_by":"technician"}})
    assert result["dw_hose_space"]["status"]=="blocked"
    assert result["dw_fixation"]["status"]=="blocked"


def test_new_helper_does_not_change_existing_du_or_other_category():
    assert checks(sku="DUE5BGL2E")=={}
    helper=importlib.import_module("recommender.door_clearance").dishwasher_installation_checks
    assert helper({"sku":"UNLISTED","category":"dishwasher"},cab(),load_rules().get("DEE6BGE"))==[]
