"""계획 단계의 누락/확인 불가, 공식 후드 규칙과 현장 답을 구분한다."""
from copy import deepcopy

import pytest

from recommender import cooktop_install as ci


def evaluate(*args, **kwargs):
    from recommender import kitchen_install
    return kitchen_install.review(*args, **kwargs)


def appliance(category="cooktop", *, island=True, **over):
    p = {"placement_id": "c1", "sku": "BEI3HRBLE", "category": category,
         "center_xz": [2.0, 2.0], "size_m": [.575, .059, .515], "base_m": .9,
         "island": island, "planning_role": category}
    p.update(over)
    return p


def site_answer(state="ok", origin="measured"):
    return {"state": state, "origin": origin}


def site(**over):
    s = {"hood_model": "TEST-HOOD", "hood_mount": "ceiling", "hood_height_mm": 700,
         "hood_height_origin": "measured", "site_checks": {k: site_answer() for k in (
             "hood_support", "beam_clearance", "exhaust_route", "exhaust_exit",
             "hood_power", "cooktop_power", "compatibility", "sink_supply",
             "sink_drain", "dishwasher_connections")}}
    s.update(over)
    return s


def hood_rules(**over):
    # 순수 계산 테스트용 규칙. 실제 제품 또는 카탈로그에 넣지 않는다.
    r = {"model": "TEST-HOOD", "source": {"kind": "official_installation_manual",
         "url": "https://manufacturer.example/test-manual", "title": "시험용 설치 설명서"},
         "mounts": ["ceiling"], "compatible_cooktops": ["BEI3HRBLE"],
         "height_above_cooktop": {"min": 650, "max": 750, "from": "glass"},
         "size_mm": {"width": 900, "depth": 600, "height_min": 400, "height_max": 1200}}
    r.update(over)
    return r


def by_code(result, code):
    return next(x for x in result["checks"] if x["code"] == code)


def test_missing_required_island_hood_is_unknown_not_impossible():
    r = evaluate([appliance()], {})
    assert r["status"] == "check" and not r["blocked_reasons"]
    assert by_code(r, "hood_model")["status"] == "check"


@pytest.mark.parametrize("key", ["hood_support", "beam_clearance", "exhaust_route", "exhaust_exit", "hood_power", "cooktop_power", "compatibility"])
def test_known_impossible_required_hood_is_blocked_even_with_construction_intent(key):
    s = site(construction_willing=True)
    s["site_checks"][key] = site_answer("bad", "reported")
    r = evaluate([appliance()], s)
    assert r["status"] == "blocked" and r["blocked_reasons"]
    assert by_code(r, key)["status"] == "blocked"
    assert r["construction_review"]


@pytest.mark.parametrize("origin", ["scan", "mock", None])
def test_unconfirmed_ok_or_bad_is_not_installation_proof(origin):
    for state in ("ok", "bad"):
        s = site(); s["site_checks"]["hood_support"] = site_answer(state, origin)
        r = evaluate([appliance()], s, hood_rules=hood_rules())
        assert by_code(r, "hood_support")["status"] == "check"


def test_reported_site_ok_does_not_supply_missing_official_model_rules():
    s = site(); s["site_checks"] = {k: site_answer(origin="reported") for k in s["site_checks"]}
    assert evaluate([appliance()], s)["status"] == "check"
    assert by_code(evaluate([appliance()], s), "hood_model")["status"] == "check"


@pytest.mark.parametrize("rules", [{"model": "TEST-HOOD"}, {"model": "TEST-HOOD", "source": {"url": "example"}}, {}, None])
def test_arbitrary_truthy_rules_and_drawn_hood_never_prove_installation(rules):
    r = evaluate([appliance(), appliance("hood", sku="decor:islandhood", placement_id="h1", confirmed=True)], site(), hood_rules=rules)
    assert r["status"] == "check"
    assert by_code(r, "hood_model")["status"] == "check"


def test_official_rules_and_confirmed_conditions_can_pass_pure_hood_review():
    r = evaluate([appliance()], site(), hood_rules=hood_rules(), ceiling={"height_m": 2.6, "origin": "measured"})
    assert r["status"] == "pass"
    assert all(x["status"] == "pass" for x in r["checks"])


@pytest.mark.parametrize("gap", [620, 760])
def test_actual_model_height_range_is_enforced(gap):
    r = evaluate([appliance()], site(hood_height_mm=gap), hood_rules=hood_rules())
    assert by_code(r, "hood_height")["status"] == "blocked"


def test_scanned_height_within_range_and_unknown_ceiling_stay_check():
    r = evaluate([appliance()], site(hood_height_origin="scan"), hood_rules=hood_rules())
    assert by_code(r, "hood_height")["status"] == "check"
    assert by_code(r, "ceiling_height")["status"] == "check"


def test_official_mount_compatibility_and_ceiling_space_fail_independently():
    r = evaluate([appliance()], site(hood_mount="wall"), hood_rules=hood_rules(), ceiling={"height_m": 1.8, "origin": "measured"})
    assert by_code(r, "hood_mount")["status"] == "blocked"
    assert by_code(r, "hood_space")["status"] == "blocked"
    r = evaluate([appliance()], site(), hood_rules=hood_rules(compatible_cooktops=["OTHER"]))
    assert by_code(r, "hood_compatibility")["status"] == "blocked"


def test_sink_island_keeps_cooktop_on_wall_as_independent_alternative():
    wall = appliance(island=False)
    r = evaluate([wall, appliance("sink", sku="decor:sink", placement_id="s1")], {})
    assert not any(x["code"] == "hood_model" for x in r["checks"])
    assert by_code(r, "sink_supply")["status"] == "check"
    assert by_code(r, "cooktop_power")["status"] == "check"


def test_sink_dishwasher_conditions_follow_actual_roles_and_positions():
    ps = [appliance("sink", sku="decor:sink", placement_id="s1"), appliance("dishwasher", sku="DW", placement_id="d1")]
    s = site(); s["site_checks"]["sink_drain"] = site_answer("bad")
    r = evaluate(ps, s)
    assert r["status"] == "blocked"
    assert {x["placement_id"] for x in r["checks"] if x["code"] in ("sink_supply", "sink_drain", "dishwasher_connections")} == {"s1", "d1"}


def test_utility_candidate_is_construction_review_without_false_pass_or_hard_impossibility():
    utilities = {"d1": {"complete": False, "work": ["move_plumbing"], "items": [{"code": "water_loc", "label": "급수", "status": "unmet", "why": "이설 후보", "pin_status": "candidate"}]}}
    r = evaluate([appliance("dishwasher", placement_id="d1")], site(), utility_reviews=utilities)
    assert r["status"] == "check" and r["construction_review"]


def test_official_cooktop_fail_is_not_overturned_by_good_hood():
    rows = {"c1": {"sections": [{"key": "cooktop", "items": [{"code": "cutout_w", "verdict": "fail", "reason": "공식 타공 폭보다 작음", "used_origin": "measured"}]}]}}
    r = evaluate([appliance()], site(), cooktop_reviews=rows, hood_rules=hood_rules())
    assert r["status"] == "blocked"
    assert by_code(r, "cutout_w")["status"] == "blocked"


def test_unknown_official_conditions_never_become_pass_and_input_is_not_mutated():
    rows = {"c1": {"sections": [{"key": "cooktop", "items": [{"code": "corner_radius", "verdict": "check", "reason": "공식값 없음"}, {"code": "cutout_w", "verdict": "candidate", "used_origin": "mock"}]}]}}
    ps, s = [appliance()], site(); before = deepcopy((ps, s, rows))
    r = evaluate(ps, s, cooktop_reviews=rows, hood_rules=hood_rules())
    assert by_code(r, "corner_radius")["status"] == "check"
    assert by_code(r, "cutout_w")["status"] == "check"
    assert (ps, s, rows) == before


def test_empty_target_does_not_assess_unrelated_kitchen_equipment():
    assert evaluate([], site())["status"] == "pass"


def test_legacy_review_does_not_accept_arbitrary_hood_rules_as_official_model():
    h = {"confirmed": True, "base_m": 1.6, "size_m": [.9, .6, .6], "cover": "full"}
    r = ci.review("BEI3HRBLE", None, {"hood_plan": "new"}, {}, h, {"model": "made-up"})
    row = next(x for s in r["sections"] for x in s["items"] if x["code"] == "hood_model")
    assert row["verdict"] == "check"


@pytest.mark.parametrize("patch", [{"source": "official"}, {"mounts": "ceiling"}, {"mounts": [["ceiling"]]},
                                   {"height_above_cooktop": "650-750"}, {"size_mm": True}])
def test_malformed_server_hood_rule_is_unknown_instead_of_crashing_or_passing(patch):
    assert not ci.valid_hood_rules(hood_rules(**patch))


def test_narrow_hood_envelope_requires_official_capture_space_confirmation():
    r = evaluate([appliance()], site(), hood_rules=hood_rules(size_mm={"width": 500, "depth": 400, "height_min": 400, "height_max": 1200}))
    assert by_code(r, "hood_cover")["status"] == "check"


def test_hood_model_loader_rejects_unknown_names_and_requires_exact_source_rules(tmp_path, monkeypatch):
    import json
    monkeypatch.setattr(ci, "HOOD_RULES_DIR", tmp_path)
    for name in (None, "../TEST-HOOD", "MISSING", 7):
        assert ci.hood_rules_for(name) is None
    path = tmp_path / "TEST-HOOD.json"
    path.write_text(json.dumps(hood_rules()), encoding="utf-8")
    assert ci.hood_rules_for("TEST-HOOD")["model"] == "TEST-HOOD"
    path.write_text(json.dumps(hood_rules(model="OTHER")), encoding="utf-8")
    assert ci.hood_rules_for("TEST-HOOD") is None


def test_legacy_hood_space_is_unknown_without_any_ceiling_height():
    h = {"confirmed": True, "base_m": 1.6, "size_m": [.9, .6, .6], "cover": "full"}
    r = ci.review("BEI3HRBLE", None, {"hood_plan": "new"}, {}, h)
    row = next(x for s in r["sections"] for x in s["items"] if x["code"] == "space")
    assert row["verdict"] == "check"


def test_explicit_required_wall_hood_is_checked_and_known_bad_is_blocked():
    c = appliance(island=False, install={"hood_need": "required", "hood_plan": "none"})
    s = site(hood_mount="wall"); s["site_checks"]["hood_support"] = site_answer("bad", "reported")
    r = evaluate([c], s)
    assert r["status"] == "blocked"
    assert by_code(r, "hood_support")["status"] == "blocked"


def test_required_wall_hood_missing_model_stays_check_instead_of_impossible():
    r = evaluate([appliance(island=False, install={"hood_need": "required"})], {})
    assert r["status"] == "check" and not r["blocked_reasons"]
    assert by_code(r, "hood_model")["status"] == "check"


def test_confirmed_ceiling_hood_failure_is_not_reused_for_independent_required_wall_hood():
    s = site(hood_mount="ceiling"); s["site_checks"]["hood_support"] = site_answer("bad", "reported")
    c = appliance(island=False, install={"hood_need": "required"})
    r = evaluate([c], s, hood_rules=hood_rules())
    assert r["status"] == "check" and not r["blocked_reasons"]
    assert by_code(r, "hood_support")["status"] == "check"
    assert by_code(r, "hood_model")["status"] == "check"
    island = evaluate([appliance()], s, hood_rules=hood_rules())
    assert by_code(island, "hood_support")["status"] == "blocked"


def test_verified_wall_hood_rules_are_independent_from_ceiling_duct_cover_length():
    c = appliance(island=False, install={"hood_need": "required"})
    r = evaluate([c], site(hood_mount="wall"), hood_rules=hood_rules(mounts=["wall"],
                 size_mm={"width": 900, "depth": 600, "height_min": 400, "height_max": 800}),
                 ceiling={"height_m": 2.8, "origin": "measured"})
    assert r["status"] == "pass"
    assert by_code(r, "hood_space")["status"] == "pass"


def test_only_exact_sourced_official_requirement_makes_wall_hood_required(monkeypatch):
    original = ci.rules_for("BEI3HRBLE")
    rules = deepcopy(original)
    rules["hood_required"] = {"value": True, "status": "공식", "source": "M2"}
    monkeypatch.setattr(ci, "rules_for", lambda sku: rules if sku == "BEI3HRBLE" else None)
    s = site(hood_mount="wall"); s["site_checks"]["hood_support"] = site_answer("bad")
    assert evaluate([appliance(island=False)], s)["status"] == "blocked"
    rules["hood_required"]["status"] = "확인 필요"
    r = evaluate([appliance(island=False)], s)
    assert not any(x["code"] == "hood_model" for x in r["checks"])
    assert r["status"] != "blocked"
    rules["hood_required"] = True
    assert not any(x["code"] == "hood_model" for x in evaluate([appliance(island=False)], s)["checks"])


@pytest.mark.parametrize("island,mount", [(True, "ceiling"), (False, "wall")])
def test_known_lg_minimum_gap_fails_without_verified_hood_model(island, mount):
    c = appliance(island=island, install={"hood_need": "required"})
    r = evaluate([c], site(hood_mount=mount, hood_height_mm=100),
                 ceiling={"height_m": 2.6, "origin": "measured"})
    assert r["status"] == "blocked"
    gap = by_code(r, "hood_height")
    assert gap["status"] == "blocked" and gap["min_mm"] == 600
    assert gap["source"] and by_code(r, "hood_model")["status"] == "check"


@pytest.mark.parametrize("island,mount", [(True, "ceiling"), (False, "wall")])
def test_confirmed_ceiling_cannot_contain_even_lg_minimum_gap_without_any_hood_model(island, mount):
    c = appliance(island=island, install={"hood_need": "required"}, glass_top_m=.904)
    r = evaluate([c], site(hood_mount=mount, hood_height_mm=None),
                 ceiling={"height_m": 1.4, "origin": "measured"})
    assert r["status"] == "blocked"
    assert by_code(r, "hood_space")["status"] == "blocked"
    assert by_code(r, "hood_model")["status"] == "check"


def test_lg_minimum_alone_does_not_confirm_unknown_hood_range_or_body_space():
    r = evaluate([appliance()], site(hood_height_mm=700), ceiling={"height_m": 2.6, "origin": "measured"})
    assert r["status"] == "check"
    assert by_code(r, "hood_height")["status"] == "check"
    assert by_code(r, "hood_space")["status"] == "check"
    edge = evaluate([appliance()], site(hood_height_mm=None), ceiling={"height_m": 1.504, "origin": "measured"})
    assert by_code(edge, "hood_space")["status"] == "check"


@pytest.mark.parametrize("uncertain", ["scan_gap", "scan_ceiling", "unknown_sku", "unconfirmed_rule"])
def test_uncertain_measurements_or_missing_exact_rules_do_not_prove_minimum_violation(uncertain, monkeypatch):
    c, s, ceiling = appliance(), site(hood_height_mm=100), {"height_m": 1.4, "origin": "measured"}
    if uncertain == "scan_gap":
        s["hood_height_origin"] = "scan"; ceiling["height_m"] = 2.6
    elif uncertain == "scan_ceiling":
        s["hood_height_mm"] = None; ceiling["origin"] = "scan"
    elif uncertain == "unknown_sku":
        c["sku"] = "BEI3HKBLE"
    else:
        rules = deepcopy(ci.rules_for(c["sku"]))
        rules["clearances"]["hood_above_min"]["status"] = "확인 필요"
        monkeypatch.setattr(ci, "rules_for", lambda sku: rules)
    r = evaluate([c], s, ceiling=ceiling)
    assert r["status"] == "check" and not r["blocked_reasons"]
