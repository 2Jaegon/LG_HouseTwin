"""공식 문 앞 확보량과 실제 장애물 거리. 문 각도·래크·사람 폭을 섞지 않는다."""
from copy import deepcopy
import json
import math
from pathlib import Path

import pytest

from core.models import Product
from recommender import cabinet_fit as cf
from recommender.cabinet import normalize

ROOT = Path(__file__).resolve().parents[2]
PRODUCT = next(x for x in json.loads((ROOT / "data/catalog/products.json").read_text(encoding="utf-8"))["products"] if x["sku"] == "DUE5BGL2E")


def helpers():
    from recommender import door_clearance
    return door_clearance


def product():
    return Product.model_validate(PRODUCT)


def cabinet():
    return normalize({"kind": "dishwasher", "mode": "existing", "outer_mm": {"w": 636, "h": 850, "d": 600},
                      "measured_mm": {"w": 600, "h": 820, "d": 600}, "parts": {"toe_kick": 150}})


def placement(yaw=0, **over):
    x = {"placement_id": "dw", "sku": "DUE5BGL2E", "center_xz": [2., 2.], "yaw_rad": yaw,
         "size_m": [.598, .815, .567], "base_m": 0.}
    x.update(over)
    return x


def obstacle(x, gap, *, side=0, yaw=None, **over):
    a = x["yaw_rad"]; f = (math.cos(a), math.sin(a)); u = (math.sin(a), -math.cos(a))
    at = x["size_m"][2] / 2 + gap + .3
    ob = {"placement_id": "ob", "label": "앞 장", "center_xz": [x["center_xz"][i] + f[i] * at + u[i] * side for i in (0, 1)],
          "size_m": [.6, .8, .6], "yaw_rad": a if yaw is None else yaw, "base_m": 0.}
    ob.update(over)
    return ob


def door_check(result):
    return next(x for x in result["checks"] if x["code"] == "door_front")


def test_exact_du_model_has_sourced_official_590_without_mutating_inputs():
    p, r = product(), cf.load_rules().get("DUE5BGL2E")
    before = deepcopy((p.model_dump(), r))
    requirement = helpers().door_front_requirement(p, r)
    assert requirement["mm"] == 590 and requirement["confirmed"] is True
    assert requirement["source"]["rule_id"] == "dw-builtin-du"
    assert requirement["source"]["checked_at"] == "2026-12-07"
    assert requirement["source"]["reference_plane"] == "product_front"
    assert requirement["source"]["url"].startswith("https://www.lge.co.kr/")
    assert (p.model_dump(), r) == before


@pytest.mark.parametrize("sku", ["DEE6BGE", "DFE6BGE", "MISSING", "DUE5BGL2E-OTHER"])
def test_no_sibling_or_prefix_inheritance(sku):
    p = {**PRODUCT, "sku": sku}
    requirement = helpers().door_front_requirement(p, cf.load_rules().get("DUE5BGL2E"))
    assert requirement["mm"] is None and not requirement["confirmed"]


@pytest.mark.parametrize("missing", ["source", "url", "checked_at", "confirmed", "kind"])
def test_unverified_source_never_provides_a_confirmed_projection(missing):
    r = deepcopy(cf.load_rules().get("DUE5BGL2E"))
    if missing in ("source", "confirmed"):
        r["door_front"].pop(missing, None)
    else:
        r["door_front"]["source"].pop(missing, None)
    requirement = helpers().door_front_requirement(product(), r)
    assert requirement["mm"] is None and not requirement["confirmed"]
    check = door_check(cf.judge(product(), cabinet(), r, {"front_checked": True, "front": [{"dist_mm": 100}]}))
    assert check["status"] == "check"


def test_schema_two_uses_its_own_exact_source_and_never_rig_estimates():
    r = cf.load_rules().get("DUE6BGL1E")
    p = {"sku": "DUE6BGL1E", "category": "dishwasher"}
    got = helpers().door_front_requirement(p, r)
    assert got["confirmed"] and got["mm"] == 590
    assert got["source"]["checked_at"] == "2026-11-30"
    assert helpers().door_front_requirement({"sku": "DUE5BGL2E", "category": "dishwasher"}, r)["mm"] is None
    assert helpers().door_front_requirement(p, {"applies_to": [p["sku"]], "hinges": {"max_deg": 90}, "drawers": {"travel_m": .49}})["mm"] is None


@pytest.mark.parametrize("yaw", [0, math.pi/2, math.pi, 3*math.pi/2])
def test_front_distance_is_from_real_product_front_in_every_direction(yaw):
    p = placement(yaw); ob = obstacle(p, .1)
    before = deepcopy((p, ob))
    context = helpers().door_front_context(p, [p, ob], exclude_ids={"dw"})
    assert context["front_checked"]
    assert context["front"][0]["dist_mm"] == pytest.approx(100)
    assert (p, ob) == before
    report = cf.judge(product(), cabinet(), cf.load_rules().get(p["sku"]), context)
    assert report["verdict"] == "no_fit"
    assert door_check(report)["status"] == "blocked" and door_check(report)["need_mm"] == 590


def test_590_boundary_does_not_include_a_person_or_invent_a_passage_allowance():
    p = placement()
    for gap, status in ((.589, "blocked"), (.590, "ok"), (1.0, "ok")):
        context = helpers().door_front_context(p, [obstacle(p, gap)])
        check = door_check(cf.judge(product(), cabinet(), cf.load_rules().get(p["sku"]), context))
        assert check["status"] == status and check["need_mm"] == 590


def test_missing_scene_context_is_check_and_known_block_survives_other_unknowns():
    r = cf.load_rules().get("DUE5BGL2E")
    assert door_check(cf.judge(product(), cabinet(), r))["status"] == "check"
    bad = cf.judge(product(), cabinet(), r, {"front_checked": False, "front": [{"dist_mm": 100}]})
    assert bad["verdict"] == "no_fit" and door_check(bad)["status"] == "blocked"
    assert door_check(cf.judge(product(), cabinet(), r, {"front_checked": True, "front": []}))["status"] == "ok"


def test_behind_side_high_self_and_host_do_not_block_front():
    p = placement()
    obs = [p, obstacle(p, .1, placement_id="host"), obstacle(p, .1, side=1.5),
           obstacle(p, -1.3, placement_id="behind"), obstacle(p, .1, base_m=1.6, placement_id="high")]
    assert helpers().door_front_context(p, obs, exclude_ids={"dw", "host"})["front"] == []


def test_rotated_polygon_is_clipped_not_replaced_with_its_bounding_box():
    p = placement()
    # local u=x, f=z. 삼각형 AABB는 전면 strip에 닿지만 실제 삼각형은 옆에 있다.
    triangle = {"id": "triangle", "label": "옆 사선", "poly": [[2.1, 1.4], [2.8, 1.4], [2.1, 1.8]], "y0": 0, "y1": 1}
    assert helpers().door_front_context(p, [triangle])["front"] == []
    hit = {"id": "slant", "poly": [[2.4, 1.6], [2.8, 1.8], [2.8, 2.2], [2.4, 2.0]], "y0": 0, "y1": 1}
    assert helpers().door_front_context(p, [hit])["front"][0]["dist_mm"] > 0


def test_unknown_obstacle_or_pose_cannot_confirm_clear_scene():
    assert not helpers().door_front_context(placement(), [{"id": "unknown"}])["front_checked"]
    assert not helpers().door_front_context({"placement_id": "dw"}, []) ["front_checked"]


def test_width_only_test_retains_its_axis_result_but_requires_front_context():
    r = cf.judge(product(), cabinet(), cf.load_rules().get("DUE5BGL2E"))
    assert next(x for x in r["axes"] if x["axis"] == "w")["verdict"] == "fit"
    assert r["verdict"] == "conditional"


@pytest.mark.parametrize("descriptor", ["590", [590], {"mm": 590, "confirmed": True, "source": "official"}])
def test_malformed_rule_cannot_crash_or_confirm_a_projection(descriptor):
    r = deepcopy(cf.load_rules().get("DUE5BGL2E")); r["door_front"] = descriptor
    got = helpers().door_front_requirement(product(), r)
    assert got["mm"] is None and not got["confirmed"]


def test_invalid_polygon_or_unknown_height_keeps_scene_unconfirmed():
    for ob in ({"id": "bad", "poly": [[0, 0]]}, {"id": "height", "poly": [[2.4, 1.8], [2.6, 1.8], [2.6, 2.2]], "y0": None, "y1": 1}):
        assert not helpers().door_front_context(placement(), [ob])["front_checked"]
