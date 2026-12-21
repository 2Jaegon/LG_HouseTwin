"""Added end panels cannot consume the selected fridge body or known installation space."""
import copy
import pytest

from tests.integration.test_hauni_design import svc
from tests.integration.test_kitchen_design_contract import FRIDGE, kitchen, zone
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


def test_reused_fridge_keeps_eligible_kitchen_candidate(kitchen):
    c, svc, pid = kitchen
    fridge = FRIDGE
    zid = zone(c, pid, [[0, 0], [6, 0], [6, 4.5], [0, 4.5]])
    svc.place_at(pid, fridge, [2.9, 2.6], snap=False, slot=False)
    before = copy.deepcopy(svc.get_project(pid)["scene_state"]["placements"])
    ident = next(p["placement_id"] for p in before if p["sku"] == fridge)
    got = svc.assembly_plans(pid, "kitchen", None, [fridge, "DUB61TBE"], zone_id=zid, reuse_ids=[ident])
    assert got["candidates"], [(x["layout"],x["blocking"]) for x in got.get("rejected",[])]
    assert all(fridge in [sku for _,sku in svc._app_skus(x["apps"])] for x in got["candidates"])
    candidate = got["candidates"][0]
    preview = svc.assembly_apply_candidate(pid, candidate["spec"], candidate["apps"], False)
    assert preview["ok"], preview
    assert [p["placement_id"] for p in preview["scene_state"]["placements"] if p["sku"] == fridge] == [ident]
    assert svc.get_project(pid)["scene_state"]["placements"] == before
