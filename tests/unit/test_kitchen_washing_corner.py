"""세척 코너의 문을 막지 않도록 같은 두 모듈의 위치만 조정한다."""
import copy
import pytest

from core.service_assembly import AssemblyMixin
from recommender.autofill import fill_wall
from recommender.assembly import finishes


def washing(side="l"):
    ctx = {"length_mm": 2880, "ends": {side: "corner", "r" if side == "l" else "l": "open"},
           "corner_mm": {side: 0}, "ceiling": {"mm": 2700, "ok": True},
           "tall_side": "r" if side == "l" else "l",
           "tall": [{"key": "fridge1", "preset": "bay_fridge", "kind": "fridge", "w": 994, "h": 2269, "d": 720, "sku": "G646MEE021"}],
           "base": {"sink": {"key": "sink", "preset": "sink_800", "kind": "sink", "w": 800, "h": 910, "d": 600},
                    "dishwasher": {"key": "dishwasher", "preset": "bay_dishwasher", "kind": "dishwasher", "w": 636, "h": 910, "d": 600, "sku": "DUB61TBE"}}}
    return ctx, fill_wall(ctx)


@pytest.mark.parametrize("side", ["l", "r"])
def test_sink_takes_the_zero_reserved_corner_without_changing_models_dimensions_or_span(side):
    ctx, plan = washing(side)
    original = copy.deepcopy(plan)
    out = AssemblyMixin._asm_washing_corner(plan, ctx)
    sink = next(m for m in out["modules"] if m["role"] == "sink")
    dw = next(m for m in out["modules"] if m["role"] == "dishwasher")
    assert (sink["s0"] < dw["s0"]) if side == "l" else (dw["s0"] < sink["s0"])
    assert abs(max(sink["s0"], dw["s0"]) - min(sink["s0"]+sink["w"], dw["s0"]+dw["w"])) < .1
    def fixed(p):
        return {m["key"]: {k: v for k, v in m.items() if k != "s0"} for m in p["modules"]}
    assert fixed(out) == fixed(original)
    assert out["span"] == original["span"] and plan == original
    assert [m for m in out["modules"] if m["tier"] == "wall"] == [m for m in original["modules"] if m["tier"] == "wall"]
    assert out["finishes"] == finishes(out["modules"])
    plinth = next(p for p in out["finishes"]["plinths"] if p["appliance"])
    assert (plinth["s0"], plinth["s1"]) == (dw["s0"], dw["s0"]+dw["w"])


@pytest.mark.parametrize("mode", ["no_corner", "reserved", "not_adjacent", "already_clear"])
def test_existing_safe_or_nonadjacent_washing_positions_are_kept(mode):
    ctx, plan = washing()
    if mode == "no_corner":
        ctx["corner_mm"] = {}
    elif mode == "reserved":
        ctx["corner_mm"] = {"l": 625}
    elif mode == "not_adjacent":
        next(m for m in plan["modules"] if m["role"] == "sink")["s0"] += 10
    else:
        for m in plan["modules"]:
            m["s0"] += 1000
        ctx["length_mm"] += 1000
    assert AssemblyMixin._asm_washing_corner(plan, ctx) == plan
