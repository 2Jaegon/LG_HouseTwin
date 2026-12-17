"""Added end panels cannot consume the selected fridge body or known installation space."""
import copy
import pytest

from tests.integration.test_hauni_design import c, svc, new, onboard, FRIDGE
from recommender.cabinet import interior
from recommender.fit import required_space


@pytest.mark.parametrize("sku", ["M616GBB0M1", "D646GBB021", "T873MEE111"])
@pytest.mark.parametrize("parts", [{}, {"end_l":18}, {"end_r":18}, {"end_l":18,"end_r":18}])
def test_generated_fridge_uses_exact_body_and_known_clearances(svc, sku, parts):
    assert svc.cab_rules.get(sku) is None
    item = svc._asm_item("fridge1", "bay_fridge", sku, False, parts)
    cfg = svc._run_cfg({"preset":"bay_fridge", "app":{"sku":sku}, "parts":parts,
                        "outer_mm":{a:item[a] for a in "whd"}}, None, sku)
    inside = interior(cfg)
    need, unknown = required_space(svc.catalog.get(sku))
    assert all(inside[a] >= need[k] for a,k in [("w","width"),("h","height"),("d","depth")]), (cfg, inside, need)


def test_reused_fridge_keeps_eligible_kitchen_candidate(c, svc):
    pid = new(c)
    onboard(c, pid, planned=[{"category":"refrigerator","sku":FRIDGE},{"category":"dishwasher"}], owned=[])
    assert c.post(f"/api/projects/{pid}/auto-place", json={"sku": FRIDGE}).status_code == 200
    p, room = svc.get_project(pid), svc.get_room(pid)
    before = copy.deepcopy(p["scene_state"]["placements"])
    space = svc._space(room, p)
    apps, _, _ = svc._design_apps(room, p, [], 5_000_000)
    got = svc.assembly_plans(pid, "kitchen", space["kitchen_wall"], [x["sku"] for x in apps], None, space["clear"],
                             reference_id="ref_k08_white_alu", dining_seats=2)
    assert got["candidates"], [(x["layout"],x["blocking"]) for x in got.get("rejected",[])]
    assert all(FRIDGE in [sku for _,sku in svc._app_skus(x["apps"])] for x in got["candidates"])
    assert svc.get_project(pid)["scene_state"]["placements"] == before
