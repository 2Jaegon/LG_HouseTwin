"""레퍼런스의 수납 기능은 실제 preset으로 생성하며 가전·필수 작업 공간은 바꾸지 않는다."""
import copy
from collections import Counter

import pytest

from recommender.autofill import fill_wall
from recommender.cabinet import normalize
from recommender.runs import preset_cfg

FRIDGE = {"key":"fridge1","preset":"bay_fridge","kind":"fridge","w":958,"h":2300,"d":720,"sku":"LG_FRIDGE_TEST"}
SINK = {"key":"sink","preset":"sink_800","kind":"sink","w":800,"h":910,"d":600}
DW = {"key":"dw","preset":"bay_dishwasher","kind":"dishwasher","w":600,"h":910,"d":600,"sku":"LG_DW_TEST"}
COOK = {"key":"cook","preset":"bay_cooktop","kind":"cooktop_base","w":800,"h":910,"d":600,"sku":"LG_COOK_TEST"}
BALANCED = {"lower":"mixed","upper":"glass_mixed","pantry":"prefer"}


def context(length=6000, composition=None, **kw):
    c = {"length_mm":length,"openings":[],"obstacles":[],"ends":{"l":"wall","r":"wall"},
         "ceiling":{"mm":2600,"ok":True,"confirmed":False},"tall":[copy.deepcopy(FRIDGE)],
         "base":{"sink":copy.deepcopy(SINK),"dishwasher":copy.deepcopy(DW),"cooktop":copy.deepcopy(COOK)},"tall_side":"l"}
    if composition is not None:
        c["composition"] = copy.deepcopy(composition)
    c.update(kw)
    return c


def modules(plan, **attrs):
    return [m for m in plan["modules"] if all(m.get(k)==v for k,v in attrs.items())]


def dimensions(plan):
    return [(m["key"],m["s0"],m["w"],m["h"],m["d"]) for m in plan["modules"]]


def test_balanced_profile_creates_actual_glass_drawer_and_pantry_presets():
    p = fill_wall(context(composition=BALANCED))
    assert p["ok"],p["issues"]
    ids = {m["preset"] for m in p["modules"]}
    assert {"wall_glass","wall_door","base_drawer2","tall_pullout"} <= ids
    glass = modules(p,preset="wall_glass")
    assert glass and all(m["kind"]=="glass_wall" for m in glass)
    for m in p["modules"]:
        if not m.get("preset"):
            continue
        cfg = normalize(preset_cfg(m["preset"]))
        assert cfg["kind"] == m["kind"]
    assert p["composition"]["applied"]


def test_profile_does_not_change_appliance_dimensions_quantities_or_required_prep():
    c = context(composition=BALANCED)
    before = copy.deepcopy(c)
    p = fill_wall(c)
    assert Counter(m["sku"] for m in p["modules"] if m.get("sku")) == Counter([FRIDGE["sku"],DW["sku"],COOK["sku"]])
    for item in (FRIDGE,SINK,DW,COOK):
        actual = next(m for m in p["modules"] if m["key"]==item["key"])
        assert [actual[k] for k in ("w","h","d")] == [item[k] for k in ("w","h","d")]
    assert sum(m["w"] for m in modules(p,role="prep")) >= 600
    assert all(m["preset"]=="base_drawer3" for m in modules(p,role="prep"))
    assert c == before and p["ceiling"]["confirmed"] is False


def test_glass_accent_protects_sink_cooktop_dishwasher_and_hood():
    p = fill_wall(context(composition=BALANCED))
    assert modules(p,preset="wall_glass")
    protected = [m for m in p["modules"] if m["role"] in ("sink","dishwasher","cooktop")]
    for glass in modules(p,preset="wall_glass"):
        assert all(min(glass["s0"]+glass["w"],b["s0"]+b["w"])-max(glass["s0"],b["s0"]) <= .5 for b in protected)
    assert modules(p,kind="hood_cab")
    assert all(m["preset"]=="bay_hood" for m in modules(p,kind="hood_cab"))


def test_narrow_wall_keeps_successful_full_plan_when_pantry_cannot_fit():
    base = fill_wall(context(4200))
    p = fill_wall(context(4200,composition=BALANCED))
    assert base["ok"] and p["ok"]
    assert dimensions(p)==dimensions(base)
    assert not modules(p,preset="tall_pullout")
    assert any(x["feature"]=="pantry" and x["reason"] for x in p["composition"]["skipped"])
    assert Counter(m["sku"] for m in p["modules"] if m.get("sku")) == Counter([FRIDGE["sku"],DW["sku"],COOK["sku"]])


def test_existing_pantry_is_not_duplicated_or_retyped():
    explicit = {"key":"user_pantry","preset":"tall_pantry","kind":"tall","w":600,"h":2300,"d":720}
    p = fill_wall(context(composition=BALANCED,tall=[copy.deepcopy(FRIDGE),explicit]))
    assert p["ok"]
    non_hosts = [m for m in p["modules"] if m["role"]=="tall" and not m.get("sku")]
    assert len(non_hosts)==1 and non_hosts[0]["key"]=="user_pantry" and non_hosts[0]["preset"]=="tall_pantry"


@pytest.mark.parametrize("ceiling", [{"mm":2250,"ok":True},{"mm":None,"ok":False}])
def test_optional_pantry_requires_known_ceiling_and_does_not_pierce_it(ceiling):
    from recommender.kitchen_composition import pantry_request
    c = context(composition=BALANCED,ceiling=ceiling,tall=[{**FRIDGE,"h":2200}])
    item,why = pantry_request(c)
    assert item is None and why


def test_no_anchor_wall_cannot_get_an_automatic_pantry():
    from recommender.kitchen_composition import pantry_request
    item,why = pantry_request(context(composition=BALANCED,tall=[]))
    assert item is None and why


def test_pantry_window_conflict_falls_back_without_covering_window():
    # 현재 냉장고 폭은 들어가지만 바로 옆 400mm 팬트리 위에는 창이 있다.
    win = {"id":"win","type":"window","s0":1008,"s1":1800,"y0":1100,"y1":2500}
    c = context(composition=BALANCED,openings=[win])
    p = fill_wall(c)
    assert p["ok"] and not modules(p,preset="tall_pullout")
    assert any(x["feature"]=="pantry" for x in p["composition"]["skipped"])


def test_open_profile_uses_real_open_shelf_preset_and_keeps_dimensions():
    c = context(composition={"lower":"doors","upper":"open","pantry":"off"})
    base = fill_wall({k:v for k,v in c.items() if k!="composition"})
    p = fill_wall(c)
    assert modules(p,preset="wall_open")
    assert dimensions(p)==dimensions(base)
    assert not modules(p,preset="tall_pullout")


def test_small_upper_run_keeps_closed_storage_with_clear_omission_reason():
    from recommender.kitchen_composition import compose
    m = {"key":"up1","tier":"wall","role":"upper","preset":"wall_door","kind":"wall","s0":0,"w":600,"h":600,"d":370,"var":True,"fill":True}
    p = compose({"ok":True,"modules":[m],"issues":[]},context(composition={**BALANCED,"pantry":"off"}))
    assert p["modules"]==[m]
    assert any(s["feature"]=="glass" and s["reason"] for s in p["composition"]["skipped"])


@pytest.mark.parametrize("flag", ["locked","preserve","existing"])
def test_manual_or_locked_modules_are_preserved(flag):
    from recommender.kitchen_composition import compose
    m = {"key":"manual","tier":"base","role":"storage","preset":"base_door","kind":"base","s0":0,"w":600,"h":910,"d":600,"var":True,flag:True}
    plan = {"ok":True,"modules":[m],"issues":[]}
    before = copy.deepcopy(plan)
    out = compose(plan,context(composition={"lower":"drawers","upper":"closed","pantry":"off"}))
    assert out["modules"]==[m] and plan==before


def test_reference_fields_map_to_function_profile_with_existing_reference_id():
    from recommender.kitchen_composition import from_reference
    ref = {"referenceId":"ref_2","cabinetRules":{"lower":"drawers","upper":"to_ceiling","door_style":"glass"},
           "tallUnitPreferences":{"contents":["fridge","pantry"]}}
    assert from_reference(ref)=={"lower":"drawers","upper":"glass_mixed","pantry":"prefer","reference_id":"ref_2"}
    ref["cabinetRules"].update(lower="doors",upper="open_shelf",door_style="flat")
    ref["tallUnitPreferences"]["contents"]=["fridge"]
    assert from_reference(ref)=={"lower":"doors","upper":"open","pantry":"off","reference_id":"ref_2"}


def test_profile_sources_are_design_references_linked_to_reference_id_not_installation_rules():
    p = fill_wall(context(composition={**BALANCED,"reference_id":"ref_2"}))
    sources = p["composition"]["sources"]
    assert sources and all(s["reference_id"]=="ref_2" and s["role"]=="design_reference" and s["url"].startswith("https://") for s in sources)
    assert any("ikea.com" in s["url"] for s in sources)


def test_named_profiles_are_distinct_and_none_keeps_legacy_plan():
    from recommender.kitchen_composition import COMPOSITION_PROFILES
    assert set(COMPOSITION_PROFILES)=={"balanced","storage","display"}
    assert len({tuple(sorted(p.items())) for p in COMPOSITION_PROFILES.values()})==3
    legacy = fill_wall(context())
    assert "composition" not in legacy
    assert legacy==fill_wall(context())


@pytest.mark.parametrize("bad", [{"lower":"magic"},{"upper":"mirror"},{"pantry":"force"},{"reference_id":42},{"unknown":True}])
def test_unknown_profile_values_are_rejected_instead_of_guessing(bad):
    with pytest.raises(ValueError):
        fill_wall(context(composition=bad))
