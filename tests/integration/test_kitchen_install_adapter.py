"""실제 배치와 저장된 최신 현장 답을 설치 평가에 연결한다."""
from copy import deepcopy

import pytest

from core.models import Room, Wall, ScannedDims, MeasuredDims
from core.service import Service


@pytest.fixture
def svc(tmp_path):
    return Service(storage=tmp_path / "st")


def room(measured=False):
    return Room(walls=[Wall(wall_id="w1", start=(0, 0), end=(5, 0), scanned=ScannedDims(length_m=5, height_m=2.4),
                           measured=MeasuredDims(height_m=2.6, by="technician") if measured else None)])


def project():
    return {"scene_state": {"placements": [], "kitchen": {"planning_site": {}}, "home": {"pins": []}}}


def cook(**over):
    p = {"placement_id": "c1", "sku": "BEI3HRBLE", "size_m": [.575, .059, .515], "center_xz": [2, 2],
         "yaw_rad": 0, "base_m": .9, "in_cab": "is1", "planning_role": "cooktop", "island": True}
    p.update(over)
    return p


def test_built_in_cooktop_is_detected_without_legacy_on(svc):
    assert svc._is_cooktop(cook())


def test_unknown_ceiling_has_no_confirmed_default_and_candidate_is_not_placeable(svc):
    r, p, c = Room(walls=[]), project(), cook()
    assert svc._ceiling_at(r, (2, 2)) is None
    h = svc._hood_candidate(r, p, c)
    assert h["state"] == "needs_change"


def test_planner_uses_latest_stored_conditions_and_actual_target_only(svc):
    p, c = project(), cook(); p["scene_state"]["placements"] = [c]
    spec = {"zone_id": "k1", "island_function": "mixed", "requested_skus": [c["sku"]],
            "planning_site": {"site_checks": {"hood_support": {"state": "ok", "origin": "measured"}}}}
    first = svc._kitchen_install_review(room(), p, spec, placements=[c])
    assert first["status"] == "check"
    p["scene_state"]["kitchen"]["planning_site"] = {"site_checks": {"hood_support": {"state": "bad", "origin": "reported"}}}
    latest = svc._kitchen_install_review(room(), p, spec, placements=[c])
    assert latest["status"] == "blocked"
    assert svc._kitchen_install_review(room(), p, spec, placements=[])["status"] == "pass"


def test_in_cab_parent_island_marker_moves_hood_requirement_with_cooktop(svc):
    c, island = cook(island=False), {"placement_id": "is1", "sku": "decor:islandtable", "island": True}
    p = project(); p["scene_state"]["placements"] = [c, island]
    r = svc._kitchen_install_review(room(), p, {}, placements=[c, island])
    assert any(x["code"] == "hood_model" for x in r["checks"])


def test_sink_and_dishwasher_utility_evaluation_uses_new_candidate_location(svc):
    p = project()
    sink = cook(sku="decor:sink", placement_id="s1", planning_role="sink", size_m=[.8, .9, .6])
    dw = cook(sku="DUE6BGE", placement_id="d1", planning_role="dishwasher", size_m=[.6, .815, .6])
    p["scene_state"]["home"]["pins"] = [{"kind": k, "pin_id": k, "status": "candidate", "xz": [2, 2]} for k in ("water", "drain", "power")]
    before = deepcopy(p)
    r = svc._kitchen_install_review(room(), p, {"island_function": "sink"}, placements=[sink, dw])
    assert r["construction_review"] and r["status"] == "check"
    assert any(x.get("placement_id") == "s1" and x["code"] == "water_loc" for x in r["checks"])
    assert any(x.get("placement_id") == "d1" and x["code"] == "hose_drain" for x in r["checks"])
    assert p == before


def test_below_geometry_accounts_for_raised_dishwasher_and_body_bottom(svc):
    c = cook(in_cab=None, on="counter", base_m=1.0)
    dw = cook(sku="DUE6BGE", placement_id="d1", in_cab=None, base_m=.2, size_m=[.6, .75, .6])
    p = project(); p["scene_state"]["placements"] = [c, dw]
    g = svc._cook_geom(room(), p, c)
    assert g["below"]["kind"] == "dishwasher"
    assert g["below"]["gap_mm"] == pytest.approx(-5.0)


def test_wall_sink_cabinet_without_planning_role_keeps_drain_failure(svc):
    p = project()
    sink = {"placement_id": "wall_sink", "sku": "decor:cab_sink", "cab": {"kind": "sink"},
            "size_m": [.8, .91, .625], "center_xz": [2, 1], "yaw_rad": 0, "base_m": 0, "wall_id": "w1"}
    p["scene_state"]["kitchen"]["planning_site"] = {"site_checks": {"sink_drain": {"state": "bad", "origin": "reported"}}}
    r = svc._kitchen_install_review(room(), p, {}, placements=[sink])
    assert r["status"] == "blocked"
    assert any(x["code"] == "sink_drain" and x["status"] == "blocked" for x in r["checks"])
    assert any(x["code"] == "water_loc" for x in r["checks"])


def test_confirmed_kitchen_ceiling_is_shared_with_hood_review_and_geometry(svc):
    p, c = project(), cook()
    p["scene_state"]["kitchen"]["ceiling_mm"] = 2800
    r = svc._kitchen_install_review(room(measured=True), p, {}, placements=[c])
    height = next(x for x in r["checks"] if x["code"] == "ceiling_height")
    assert height["used_mm"] == 2800 and height["origin"] == "reported"
    h = svc._hood_candidate(room(measured=True), p, c)
    assert h["base_m"] + h["size_m"][1] == pytest.approx(2.8)


def test_confirmed_input_can_supply_ceiling_without_scan_and_null_still_records_scan(svc):
    p = project(); p["scene_state"]["kitchen"]["ceiling_mm"] = 2800
    assert svc._ceiling_at(Room(walls=[]), (2, 2), p) == 2.8
    p["scene_state"]["kitchen"]["ceiling_mm"] = None
    info = svc._ceiling_info(room(), (2, 2), p)
    assert info["height_m"] == 2.4 and info["origin"] == "scan"


def test_appliance_host_does_not_create_a_second_unknown_cooktop(svc):
    p, c = project(), cook()
    host = {"placement_id": "is1", "sku": "decor:cab_cooktop_base", "cab": {"kind": "cooktop_base"},
            "planning_role": "cooktop", "size_m": [.8, .91, .625], "center_xz": [2, 2], "yaw_rad": 0,
            "island": True, "base_m": 0}
    r = svc._kitchen_install_review(room(), p, {}, placements=[host, c])
    assert not any(x["code"] == "no_rules" and x["sku"].startswith("decor:") for x in r["checks"])
    assert {x["placement_id"] for x in r["checks"] if x["code"] == "cooktop_power"} == {"c1"}


def test_relinked_wall_cooktop_does_not_inherit_old_island_hood_failure(svc):
    p, c = project(), cook(in_cab="wall_cab", island=True)
    host = {"placement_id": "wall_cab", "sku": "decor:cab_cooktop_base", "cab": {"kind": "cooktop_base"},
            "size_m": [.8, .91, .625], "center_xz": [2, 2], "yaw_rad": 0, "wall_id": "w1", "base_m": 0}
    p["scene_state"]["kitchen"]["planning_site"] = {"site_checks": {"hood_support": {"state": "bad", "origin": "reported"}}}
    r = svc._kitchen_install_review(room(), p, {}, placements=[host, c])
    assert not any(x["code"] == "hood_model" for x in r["checks"])
    assert r["status"] != "blocked"


def test_latest_required_wall_hood_conditions_are_rechecked_without_using_island_support(svc):
    p, c = project(), cook(island=False, in_cab=None, on="wall_counter", install={"hood_need": "required"})
    p["scene_state"]["kitchen"]["planning_site"] = {"hood_mount": "ceiling", "site_checks": {"hood_support": {"state": "bad", "origin": "reported"}}}
    first = svc._kitchen_install_review(room(), p, {}, placements=[c])
    assert first["status"] == "check"
    assert any(x["code"] == "hood_support" and x["status"] == "check" for x in first["checks"])
    p["scene_state"]["kitchen"]["planning_site"]["hood_mount"] = "wall"
    latest = svc._kitchen_install_review(room(), p, {}, placements=[c])
    assert latest["status"] == "blocked"
    assert any(x["code"] == "hood_support" and x["status"] == "blocked" for x in latest["checks"])


@pytest.mark.parametrize("gap,ceiling_mm,code", [(100, 2600, "hood_height"), (None, 1400, "hood_space")])
def test_latest_site_blocks_known_lg_minimum_violation_before_hood_model_is_known(svc, gap, ceiling_mm, code):
    p, c = project(), cook()
    p["scene_state"]["kitchen"].update(ceiling_mm=ceiling_mm, planning_site={
        "hood_mount": "ceiling", "hood_height_mm": gap, "hood_height_origin": "measured"})
    r = svc._kitchen_install_review(room(), p, {}, placements=[c])
    assert r["status"] == "blocked"
    assert any(x["code"] == code and x["status"] == "blocked" for x in r["checks"])
    assert any(x["code"] == "hood_model" and x["status"] == "check" for x in r["checks"])
