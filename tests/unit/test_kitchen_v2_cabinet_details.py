"""사진의 천장 수납·긴 프레임 유리장·후드를 실제 부재로 생성한다."""
from collections import Counter
import copy
import json
from pathlib import Path
import subprocess

import pytest

from recommender.autofill import fill_wall
from recommender.cabinet import normalize
from recommender.ceiling_finish import plan_finish
from recommender.kitchen_composition import COMPOSITION_PROFILES, from_reference, normalize_composition, pantry_request
from recommender.runs import preset_cfg
from worker.cabinet_parts import cabinet_layout
from worker.glb import boxes_for_room
from core.models import Room
from .test_kitchen_composition import context, FRIDGE, SINK, DW, COOK

ROOT = Path(__file__).resolve().parents[2]
CEILING = {"mm": 3050, "ok": True, "confirmed": False, "origin": "scan"}


def overlap(a, b):
    return all(min(a[i+3], b[i+3])-max(a[i], b[i]) > 1e-6 for i in range(3))


def test_large_ceiling_gap_has_real_storage_bodies_shelves_and_separate_doors():
    cab = normalize({"kind": "wall"})
    before = copy.deepcopy(cab)
    out = plan_finish(cab, CEILING)
    assert out.get("mode") == "storage"
    assert len(out["modules"]) == 2
    assert all(120 <= m["height_mm"] <= 600 for m in out["modules"])
    for m in out["modules"]:
        parts = [p for p in out["parts"] if p.get("module_id") == m["id"]]
        assert {"body", "shelf", "front"} <= {p["role"] for p in parts}
        assert any(p["name"].endswith("side_l") and p["box"][5]-p["box"][2] > 200 for p in parts)
        assert sum(p.get("door", False) for p in parts) >= 1
    assert max(p["box"][4] for p in out["parts"])+cab["base_mm"] == CEILING["mm"]
    assert out["ceiling"] == CEILING and out["installation_verified"] is False
    assert cab == before


def test_small_scribe_and_low_or_unknown_ceiling_do_not_invent_storage():
    cab = normalize({"kind": "wall"})
    small = plan_finish(cab, {**CEILING, "mm": 2210})
    assert small.get("mode") == "scribe" and small.get("modules") == []
    assert all(p["role"] == "front" for p in small["parts"])
    assert plan_finish(cab, {"mm": None, "ok": False})["parts"] == []
    assert plan_finish(cab, {**CEILING, "mm": 2000})["state"] == "above_ceiling"
    assert plan_finish(cab, CEILING, blocked_opening=True)["parts"] == []
    assert plan_finish(normalize({"kind": "base"}), CEILING)["parts"] == []


@pytest.mark.parametrize("kind", ["fridge", "oven_tall", "hood_cab"])
def test_appliance_storage_preserves_verified_voids_and_separate_unknown_air_path(kind):
    # 냉장고는 위 수납장 없이 칸이 윗면까지 열린 경우만 공기 길이 천장 수납장으로 간다 (위 수납장이 있으면 test_ceiling_finish)
    cab = normalize({"kind": kind, **({"parts": {"upper_h": 0}} if kind == "fridge" else {})})
    h, w, d = (cab["outer_mm"][a] for a in "hwd")
    void = [-w/5, h, -d/2, w/5, 3100, d/2]
    cab["installation_voids_mm"] = [void]
    out = plan_finish(cab, {**CEILING, "mm": 3100})
    assert out.get("modules")
    assert out["reserved_voids_mm"] == [void]
    assert out.get("design_voids_mm")
    assert all(not overlap(p["box"], v) for p in out["parts"] for v in [void, *out["design_voids_mm"]])
    assert out["ventilation"]["state"] == "unknown" and out["installation_verified"] is False
    assert any(c["code"] == "finish_ventilation" and c["status"] == "check" for c in out["checks"])
    assert not any("vent_" in p["name"] for p in out["parts"])


def test_height_change_replaces_storage_modules_and_does_not_change_appliance_body():
    cab = normalize({"kind": "fridge"})
    initial = copy.deepcopy(cab)
    high = plan_finish(cab, {**CEILING, "mm": 3100})
    low = plan_finish({**cab, "ceiling_finish": high}, {**CEILING, "mm": 2500})
    assert high.get("modules") and low.get("modules")
    assert max(p["box"][4] for p in low["parts"]) <= 2500
    assert high["parts"] != low["parts"]
    assert cab == initial


def test_narrow_finish_is_not_faked_as_a_tall_scribe_and_chimney_stays_hollow():
    narrow = normalize({"kind":"wall","outer_mm":{"w":180,"h":700,"d":350}})
    out = plan_finish(narrow,CEILING)
    assert out["mode"] == "unavailable" and out["parts"] == []
    assert any(c["code"]=="ceiling_storage_clearance" for c in out["checks"])
    cab = normalize(preset_cfg("hood_chimney"))
    out = plan_finish(cab,CEILING)
    assert out["mode"] == "chimney" and not out["modules"]
    assert out["parts"] and all(p["role"]=="handle" for p in out["parts"])
    assert all(not overlap(p["box"],v) for p in out["parts"] for v in out["design_voids_mm"])


def test_optional_display_and_hood_fields_do_not_change_legacy_profiles():
    for profile in COMPOSITION_PROFILES.values():
        assert normalize_composition(profile) == profile
    ref = {"referenceId": "photo2", "detailPreferences": {"display_tall": True, "hood_style": "chimney"}}
    got = from_reference(ref)
    assert got.get("display_tall") == "prefer" and got.get("hood_style") == "chimney"
    assert got["upper"] == "closed"
    with pytest.raises(ValueError):
        normalize_composition({"display_tall": "all"})


def test_display_tall_uses_one_real_preset_and_preserves_required_models_worktops():
    c = context(composition={"lower": "mixed", "upper": "closed", "pantry": "off", "display_tall": "prefer"})
    item, why = pantry_request(c)
    assert item and item["preset"] == "display_tall" and not why
    plan = fill_wall(c)
    assert plan["ok"], plan["issues"]
    display = [m for m in plan["modules"] if m["preset"] == "display_tall"]
    assert len(display) == 1 and not display[0].get("sku")
    assert Counter(m["sku"] for m in plan["modules"] if m.get("sku")) == Counter([FRIDGE["sku"], DW["sku"], COOK["sku"]])
    for required in (FRIDGE, SINK, DW, COOK):
        actual = next(m for m in plan["modules"] if m["key"] == required["key"])
        assert [actual[a] for a in "whd"] == [required[a] for a in "whd"]
    assert sum(m["w"] for m in plan["modules"] if m["role"] == "prep") >= 600
    assert any(i["code"] == "display_lighting_unverified" and i["level"] == "check" for i in plan["issues"])


@pytest.mark.parametrize("kwargs", [{"length_mm": 4200}, {"tall": []}, {"ceiling": {"ok": False, "mm": None}}, {"ceiling": {"ok": True, "mm": 2000}}])
def test_display_without_room_anchor_or_ceiling_is_omitted_with_reason(kwargs):
    c = context(composition={"pantry": "off", "display_tall": "prefer"})
    c.update(kwargs)
    plan = fill_wall(c)
    assert not any(m["preset"] == "display_tall" for m in plan["modules"])
    assert any(x["feature"] == "display_tall" and x["reason"] for x in plan["composition"]["skipped"])


@pytest.mark.parametrize("style,preset", [("hidden", "bay_hood"), ("chimney", "hood_chimney")])
def test_hood_form_changes_only_hood_geometry_and_remains_unverified(style, preset):
    c = context(composition={"pantry": "off", "hood_style": style})
    plan = fill_wall(c)
    hood = next(m for m in plan["modules"] if m["role"] == "hood")
    assert hood["preset"] == preset and hood["kind"] == "hood_cab" and not hood.get("sku")
    assert any(i["code"] == "hood_model_unverified" and i["level"] == "check" for i in plan["issues"])
    assert next(m for m in plan["modules"] if m["key"] == COOK["key"])["sku"] == COOK["sku"]


@pytest.mark.parametrize("preset", ["display_tall", "hood_chimney", "bay_hood"])
def test_new_details_match_web_real_parts_and_export_geometry(tmp_path, preset):
    cab = normalize(preset_cfg(preset))
    before = copy.deepcopy(cab)
    script = 'import {layout} from '+json.dumps((ROOT/"apps/web/js/cabinet.js").as_uri())+';console.log(JSON.stringify(layout(JSON.parse(process.argv[1]))))'
    web = json.loads(subprocess.run(["node", "--input-type=module", "-e", script, json.dumps(cab)], capture_output=True, text=True, check=True).stdout)
    assert cabinet_layout(cab) == web
    if preset == "display_tall":
        frames = [p for p in web["parts"] if p["role"] == "frame"]
        lights = [p for p in web["parts"] if p["role"] == "light"]
        assert frames and lights and all(p["box"][4]-p["box"][1] > 1500 for p in lights)
        assert any(p["role"] == "glass" and p["box"][4]-p["box"][1] > 1800 for p in web["parts"])
    else:
        assert any(p["name"].startswith("hood_filter") for p in web["parts"])
        assert any(p["name"].startswith("hood_duct") for p in web["parts"])
        assert not any(p["role"] == "front" for p in web["parts"]) if preset == "hood_chimney" else any(p["role"] == "front" for p in web["parts"])
    assert cab == before
    room = Room.model_validate_json((ROOT/"data/samples/synthetic_room.room.json").read_text())
    placement = {"placement_id": "detail", "sku": "decor:cab_"+cab["kind"], "cab": cab, "center_xz": [2, 1], "yaw_rad": 1.5707963267948966,
                 "size_m": [cab["outer_mm"][a]/1000 for a in "whd"]}
    boxes = [b for b in boxes_for_room(room, {"placements": [placement]}) if b["name"].startswith("cabinet:detail:")]
    assert len(boxes) == len(web["parts"])
    if preset == "display_tall":
        assert all(b["color"] == "#1F1F1F" for b in boxes if b["part"] == "frame")
        assert all(b["material"].get("emissive") for b in boxes if b["part"] == "light")


@pytest.mark.parametrize("preset", ["bay_hood", "hood_chimney"])
def test_official_hood_void_is_not_closed_by_filter_or_cover(preset):
    cab = normalize(preset_cfg(preset))
    d,h = (cab["outer_mm"][a] for a in "dh")
    cab["installation_voids_mm"] = [[-110,0,-d/2,110,h,-d/2+220]]
    parts = cabinet_layout(cab)["parts"]
    assert all(not overlap(p["box"],v) for p in parts for v in cab["installation_voids_mm"])
    script = 'import {layout} from '+json.dumps((ROOT/"apps/web/js/cabinet.js").as_uri())+';console.log(JSON.stringify(layout(JSON.parse(process.argv[1]))))'
    web = json.loads(subprocess.run(["node", "--input-type=module", "-e", script, json.dumps(cab)],capture_output=True,text=True,check=True).stdout)
    assert cabinet_layout(cab) == web
