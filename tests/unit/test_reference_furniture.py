"""Photograph features become real parts, with no invented appliances or fitting facts."""
import copy
from collections import Counter
import json
import math
from pathlib import Path
import subprocess

import pytest

from recommender.autofill import fill_wall
from recommender.cabinet import normalize
from recommender.kitchen_composition import COMPOSITION_PROFILES, compose, from_reference, normalize_composition, pantry_request
from recommender.runs import preset_cfg
from worker.cabinet_parts import cabinet_layout

ROOT = Path(__file__).resolve().parents[2]
PROFILE = {"lower":"drawers","upper":"niche_mixed","pantry":"off"}
FRIDGE = {"key":"fridge1","preset":"bay_fridge","kind":"fridge","w":958,"h":2300,"d":720,"sku":"SELECTED_FRIDGE"}
SINK = {"key":"sink","preset":"sink_800","kind":"sink","w":800,"h":910,"d":600}
DW = {"key":"dw","preset":"bay_dishwasher","kind":"dishwasher","w":600,"h":910,"d":600,"sku":"SELECTED_DW"}
COOK = {"key":"cook","preset":"bay_cooktop","kind":"cooktop_base","w":800,"h":910,"d":600,"sku":"SELECTED_COOK"}


def context(profile=None, **kw):
    value = {"length_mm":6000,"openings":[],"obstacles":[],"ends":{"l":"wall","r":"wall"},
             "ceiling":{"mm":2600,"ok":True,"confirmed":False},"tall":[copy.deepcopy(FRIDGE)],
             "base":{"sink":copy.deepcopy(SINK),"dishwasher":copy.deepcopy(DW),"cooktop":copy.deepcopy(COOK)},"tall_side":"l"}
    if profile is not None:
        value["composition"] = copy.deepcopy(profile)
    return {**value, **kw}


def signature(plan):
    return [(m["key"],m["s0"],m["w"],m["h"],m["d"]) for m in plan["modules"]]


def upper(**kw):
    return {"key":"up","tier":"wall","role":"upper","preset":"wall_door","kind":"wall","s0":0,"w":600,"h":600,"d":370,"var":True,"fill":True,**kw}


def test_reference_without_explicit_glass_does_not_invent_glass():
    assert from_reference({"cabinetRules":{"upper":"to_ceiling","door_style":"flat"}})["upper"] == "closed"


def test_reference_niche_is_a_functional_feature_not_glass_or_open_whole_cabinet():
    ref = {"referenceId":"photo1","cabinetRules":{"upper":"to_ceiling","door_style":"flat"},
           "detailPreferences":{"upper_niche":True}}
    assert from_reference(ref)["upper"] == "niche_mixed"
    ref["cabinetRules"]["upper"] = "none"
    assert from_reference(ref)["upper"] == "none"


@pytest.mark.parametrize("requested,expected", [(True,"prefer"),(False,"off"),(None,"off")])
def test_only_explicit_appliance_niche_is_requested(requested, expected):
    assert from_reference({"detailPreferences":{"appliance_niche":requested}})["appliance_niche"] == expected


def test_legacy_profiles_and_none_keep_their_existing_contract():
    assert normalize_composition(None) is None
    for profile in COMPOSITION_PROFILES.values():
        assert normalize_composition(profile) == profile
        assert "appliance_niche" not in normalize_composition(profile)
    assert normalize_composition({**PROFILE,"appliance_niche":"prefer"})["appliance_niche"] == "prefer"


@pytest.mark.parametrize("value", [True,"force",0])
def test_unknown_appliance_niche_values_are_rejected(value):
    with pytest.raises(ValueError):
        normalize_composition({**PROFILE,"appliance_niche":value})


def test_upper_niche_changes_only_empty_optional_preset_and_keeps_geometry_models_prep_and_hood():
    baseline = fill_wall(context())
    before = context(PROFILE)
    saved = copy.deepcopy(before)
    out = fill_wall(before)
    assert out["ok"] and any(m["preset"]=="wall_niche" for m in out["modules"])
    assert signature(out) == signature(baseline)
    assert Counter(m["sku"] for m in out["modules"] if m.get("sku")) == Counter([FRIDGE["sku"],DW["sku"],COOK["sku"]])
    assert all(m["kind"]!="glass_wall" for m in out["modules"])
    for role in ("sink","dishwasher","cooktop","hood","prep"):
        actual=[m for m in out["modules"] if m["role"]==role]
        expected=[m for m in baseline["modules"] if m["role"]==role]
        assert actual == expected
    for niche in (m for m in out["modules"] if m["preset"]=="wall_niche"):
        assert all(min(niche["s0"]+niche["w"],m["s0"]+m["w"])-max(niche["s0"],m["s0"])<=.5
                   for m in out["modules"] if m["role"] in ("sink","dishwasher","cooktop"))
    assert before == saved and out["ceiling"]["confirmed"] is False


@pytest.mark.parametrize("flag", ["locked","preserve","existing"])
def test_existing_or_locked_upper_is_not_converted(flag):
    m = upper(**{flag:True})
    out = compose({"ok":True,"modules":[m],"issues":[]},context(PROFILE))
    assert out["modules"] == [m]
    assert any(s["feature"]=="upper_niche" and s["reason"] for s in out["composition"]["skipped"])


@pytest.mark.parametrize("dims", [{"w":300},{"h":300},{"d":150}])
def test_unsupported_small_upper_is_kept_with_reason(dims):
    m = upper(**dims)
    out = compose({"ok":True,"modules":[m],"issues":[]},context(PROFILE))
    assert out["modules"] == [m]
    assert any(s["feature"]=="upper_niche" for s in out["composition"]["skipped"])


def test_empty_appliance_niche_uses_existing_cafe_preset_and_is_not_installation_approval():
    profile={**PROFILE,"upper":"closed","appliance_niche":"prefer"}
    out=fill_wall(context(profile))
    cafe=[m for m in out["modules"] if m["preset"]=="tall_cafe"]
    assert out["ok"] and len(cafe)==1 and cafe[0].get("sku") is None
    assert Counter(m["sku"] for m in out["modules"] if m.get("sku")) == Counter([FRIDGE["sku"],DW["sku"],COOK["sku"]])
    assert any(i["code"]=="appliance_niche_unverified" and i["level"]=="check" for i in out["issues"])
    report=next(a for a in out["composition"]["applied"] if a["feature"]=="appliance_niche")
    assert report["installation_verified"] is False
    assert {"product_model","dimensions","power","heat","ventilation"} <= set(report["requires"])


@pytest.mark.parametrize("change", [{"tall":[]},{"ceiling":{"mm":None,"ok":False}},
                                    {"ceiling":{"mm":2250,"ok":True},"tall":[{**FRIDGE,"h":2200}]}])
def test_appliance_niche_requires_anchor_and_known_sufficient_ceiling(change):
    item,why=pantry_request(context({"appliance_niche":"prefer","pantry":"off"},**change))
    assert item is None and why


def test_narrow_or_window_blocked_cafe_falls_back_preserving_every_selected_appliance():
    for change in ({"length_mm":4200},{"openings":[{"id":"win","type":"window","s0":1008,"s1":2000,"y0":1100,"y1":2500}]}):
        c=context({**PROFILE,"appliance_niche":"prefer"},**change)
        baseline=fill_wall({k:v for k,v in c.items() if k!="composition"})
        out=fill_wall(c)
        assert out["ok"] and signature(out)==signature(baseline)
        assert not any(m["preset"]=="tall_cafe" for m in out["modules"])
        assert any(s["feature"]=="appliance_niche" and "니치" in s["reason"] for s in out["composition"]["skipped"])


def test_manual_tall_storage_is_not_retyped_or_duplicated_to_make_a_niche():
    manual={"key":"manual","preset":"tall_pantry","kind":"tall","w":600,"h":2300,"d":720,"existing":True}
    out=fill_wall(context({**PROFILE,"appliance_niche":"prefer"},tall=[FRIDGE,manual]))
    tall=[m for m in out["modules"] if m["role"]=="tall" and not m.get("sku")]
    assert len(tall)==1 and tall[0]["key"]=="manual" and tall[0]["preset"]=="tall_pantry"


def web_layout(cab,tmp_path):
    script=tmp_path/"geometry.mjs"
    script.write_text('import {layout} from '+json.dumps((ROOT/'apps/web/js/cabinet.js').as_uri())+
                      '; console.log(JSON.stringify(layout(JSON.parse(process.argv[2]))));',encoding="utf-8")
    return json.loads(subprocess.run(["node",str(script),json.dumps(cab)],capture_output=True,text=True,check=True).stdout)


@pytest.mark.parametrize("height,width,dividers", [(400,600,1),(600,600,1),(840,780,2),(600,400,0)])
def test_web_and_worker_have_real_open_lower_niche_and_closed_upper_without_resizing(height,width,dividers,tmp_path):
    cfg=preset_cfg("wall_niche")
    cfg.update(outer_mm={"w":width,"h":height,"d":370},finish={"handle":"push"})
    cfg["parts"]["niche_dividers"]=dividers
    cab=normalize(cfg)
    before=copy.deepcopy(cab)
    js=web_layout(cab,tmp_path)
    assert cabinet_layout(cab)==js
    assert cab==before and cab["outer_mm"]=={"w":width,"h":height,"d":370}
    assert js["cavity"][1]==18 and js["cavity"][4]==198
    assert len([p for p in js["parts"] if p["name"].startswith("niche_divider")])==dividers
    assert any(p["name"]=="niche_separator" for p in js["parts"])
    assert all(p["box"][1]>=216 for p in js["parts"] if p.get("door"))
    assert not any(p["role"] in ("glass","handle") for p in js["parts"])
    assert all(-width/2<=p["box"][0]<p["box"][3]<=width/2 and 0<=p["box"][1]<p["box"][4]<=height for p in js["parts"])


def test_niche_keeps_ceiling_parts_and_actual_glb_opening(tmp_path):
    from core.models import Room
    from worker.glb import boxes_for_room
    cab=normalize(preset_cfg("wall_niche"))
    finish={"parts":[{"name":"ceiling_front","role":"front","box":[-300,600,167,300,900,185]}]}
    cab["ceiling_finish"]=finish
    js=web_layout(cab,tmp_path)
    assert [p["box"] for p in js["parts"] if p.get("ceiling_finish")]==[finish["parts"][0]["box"]]
    room=Room.model_validate_json((ROOT/'data/samples/synthetic_room.room.json').read_text())
    boxes=boxes_for_room(room,{"placements":[{"placement_id":"niche","sku":"decor:cab_wall","cab":cab,
                "size_m":[.6,.6,.37],"center_xz":[2,1],"yaw_rad":math.pi/2,"base_m":1.5}]})
    assert any(b["name"]=="cabinet:niche:niche_separator" for b in boxes)
    assert any(b.get("part")=="ceiling_finish" for b in boxes)
    # A point just behind the former lower door is actually empty, rather than an opaque cabinet cube.
    point=[1.9,1.6,1.176]
    assert not any(all(b["center"][i]-b["size"][i]/2<point[i]<b["center"][i]+b["size"][i]/2 for i in range(3))
                   for b in boxes if b["name"].startswith("cabinet:niche:"))


@pytest.mark.parametrize("bad", [{"kind":"low","parts":{"style":"niche"}},
                                  {"kind":"wall","outer_mm":{"h":300},"parts":{"style":"niche","niche_h":180}},
                                  {"kind":"wall","parts":{"style":"niche","niche_h":600}},
                                  {"kind":"wall","parts":{"style":"niche","niche_dividers":-1}}])
def test_unsupported_or_physically_impossible_niche_config_is_rejected(bad):
    with pytest.raises(ValueError):
        normalize(bad)
