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
