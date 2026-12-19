"""The web parts are the numeric oracle; worker exports must retain their cavities."""
import copy
import json
import math
from pathlib import Path
import struct
import subprocess

import pytest

from core.models import Room
from recommender.cab_inner import regions
from recommender.cabinet import KINDS, STYLES, normalize
from recommender.runs import preset_cfg, presets
from worker.glb import boxes_for_room, write_glb

ROOT = Path(__file__).resolve().parents[2]
SPECIAL = {"corner", "island_storage", "tvwall"}
CASES = [(k, normalize({"kind": k})) for k in KINDS if k not in SPECIAL]
CASES += [(p["id"], normalize(preset_cfg(p["id"]))) for p in presets()["presets"] if p["kind"] not in SPECIAL]
CASES += [
    ("trimmed", normalize({"kind": "base", "outer_mm": {"w": 873, "h": 893, "d": 643},
                           "parts": {"filler_l": 17, "end_r": 21, "back": 9, "doors": 2}})),
    ("push-glass", normalize({"kind": "glass_tall", "finish": {"handle": "push"}, "glass": "bronze"})),
    ("assembled", {**normalize({"kind": "sink"}), "asm": {"counter": True, "plinth": True}}),
    ("dw-kick", normalize({"kind": "dishwasher", "parts": {"kick_across": True, "toe_recess": 0, "back": 9}})),
    ("two-drawers", normalize({"kind": "drawer", "parts": {"drawers": 2}})),
    ("one-drawer", normalize({"kind": "drawer", "parts": {"drawers": 1}})),
    ("no-bowl", normalize({"kind": "sink", "parts": {"bowl": False}})),
    ("cutout", normalize({"kind": "cooktop_base", "parts": {"cutout_w": 560, "cutout_d": 490}})),
    # 홈 손잡이 (주방 사진 레퍼런스): 앞판을 줄이고 들어간 프로파일
    ("groove-drawer3", normalize({**preset_cfg("base_drawer3"), "finish": {"handle": "groove_alu"}})),
    ("groove-door-900", normalize({**preset_cfg("base_door"), "outer_mm": {"w": 900, "h": 910, "d": 600}, "finish": {"handle": "groove_brass"}})),
    ("groove-tall", normalize({**preset_cfg("tall_pantry"), "finish": {"handle": "groove_bronze"}})),
    ("groove-sink", normalize({**preset_cfg("sink_800"), "finish": {"handle": "groove_oak"}})),
    ("groove-wall", normalize({**preset_cfg("wall_door"), "finish": {"handle": "groove_black"}})),
    ("groove-legacy-drawer", normalize({"kind": "drawer", "finish": {"handle": "groove_alu"}})),
    ("counter-holes", {"kind": "counter", "outer_mm": {"w": 2000, "h": 30, "d": 650},
                        "parts": {"holes": [[-400, -200, 100, 200], [-100, -250, 400, 240], [500, 400, 550, 500]]}}),
]
# 안쪽 칸을 직접 나눈 장 (12-19): 종류·문짝마다 세로칸 둘, 선반 수 다르게, 얕은 칸 하나
for _k in KINDS:
    for _st in STYLES.get(_k, (None,)) if _k not in SPECIAL else ():
        _c = normalize({"kind": _k, "parts": {"style": _st} if _st else {}})
        if regions(_c):
            _in = {key: [{"mm": 170, "cells": [{"mm": 130, "d": 120}, {"mm": None}]}, {"mm": None, "cells": [{"mm": None}] * 3}] for key in regions(_c)}
            CASES.append((f"inner-{_k}-{_st}", normalize({**_c, "parts": {**_c["parts"], "inner": _in}})))


@pytest.fixture(scope="module")
def web_parts(tmp_path_factory):
    script = tmp_path_factory.mktemp("parts") / "oracle.mjs"
    script.write_text('import {layout} from ' + json.dumps((ROOT / "apps/web/js/cabinet.js").as_uri()) +
                      '; import {readFileSync} from "node:fs";'
                      ' console.log(JSON.stringify(JSON.parse(readFileSync(0, "utf8")).map(c=>layout(c))));', encoding="utf-8")
    # 경우가 많아 명령줄로 넘기면 Windows 길이 한도(32K)를 넘는다. 표준 입력으로 넘긴다
    result = subprocess.run(["node", str(script)], input=json.dumps([c for _, c in CASES]),
                            capture_output=True, text=True, check=True, encoding="utf-8")
    return json.loads(result.stdout)


@pytest.mark.parametrize("index", range(len(CASES)), ids=[n for n, _ in CASES])
def test_worker_parts_match_web_geometry_and_front_metadata(index, web_parts):
    from worker.cabinet_parts import cabinet_layout
    original = copy.deepcopy(CASES[index][1])
    assert cabinet_layout(original) == web_parts[index]
    assert original == CASES[index][1]


def placement(cab, pid="cab", yaw=math.pi / 2):
    return {"placement_id": pid, "sku": f"decor:cab_{cab['kind']}", "cab": cab,
            "center_xz": [2, 1], "base_m": .1, "yaw_rad": yaw,
            "size_m": [cab["outer_mm"][a] / 1000 for a in "whd"]}


def room():
    return Room.model_validate_json((ROOT / "data/samples/synthetic_room.room.json").read_text())


def test_glb_glass_is_transparent_with_separate_frame_and_shelves(tmp_path):
    cab = normalize(preset_cfg("wall_glass"))
    pl = placement(cab, yaw=-.73)
    before = copy.deepcopy(pl)
    boxes = boxes_for_room(room(), {"placements": [pl]})
    bodies = [b for b in boxes if b["name"].startswith("cabinet:cab:")]
    assert any(b["part"] == "glass" for b in bodies)
    assert any(b["part"] == "shelf" for b in bodies)
    assert sum(b["part"] == "frame" for b in bodies) == 4 * cab["parts"]["doors"]
    assert not any(b["name"] == f"product:{pl['sku']}" for b in boxes)
    data = write_glb(boxes, tmp_path / "cab.glb").read_bytes()
    doc = json.loads(data[20:20 + struct.unpack("<I", data[12:16])[0]])
    for node in (n for n in doc["nodes"] if n["extras"].get("cabinet_role") == "glass"):
        primitive = doc["meshes"][node["mesh"]]["primitives"][0]
        mat = doc["materials"][primitive["material"]]
        assert mat["alphaMode"] == "BLEND"
        assert mat["pbrMetallicRoughness"]["baseColorFactor"][3] == .12
        assert node["scale"][2] == pytest.approx(.004)
    assert pl == before


@pytest.mark.parametrize("preset,front", [("tall_pullout", "door1"), ("base_drawer3", "drawer3")])
def test_pantry_and_drawer_fronts_are_individual_parts(preset, front):
    cab = normalize(preset_cfg(preset))
    bodies = boxes_for_room(room(), {"placements": [placement(cab)]})
    selected = next(b for b in bodies if b["name"] == f"cabinet:cab:{front}")
    assert selected["part"] == "front" and selected["size"][2] == .018
    assert selected["extras"]["open"] in {"pullout", "drawer"}


def test_appliance_host_remains_hollow_and_real_appliance_dimensions_unchanged():
    cab = normalize({"kind": "dishwasher"})
    appliance = {"sku": "SELECTED", "placement_id": "dw", "size_m": [.598, .815, .567],
                 "center_xz": [2, 1], "base_m": .02, "yaw_rad": 1.2, "in_cab": "cab"}
    state = {"placements": [placement(cab, yaw=1.2), appliance]}
    before = copy.deepcopy(state)
    boxes = boxes_for_room(room(), state)
    host = [b for b in boxes if b["name"].startswith("cabinet:cab:")]
    assert {b["name"].split(":")[-1] for b in host} == {"side_l", "side_r", "counter"}
    assert next(b for b in boxes if b["name"] == "product:SELECTED")["size"] == [.598, .815, .567]
    assert state == before


def test_continuous_assembly_top_and_plinth_replace_hidden_module_parts_and_keep_hole():
    sink = normalize({"kind": "sink"})
    sink["asm"] = {"counter": True, "plinth": True}
    pl = placement(sink)
    box = {"center_xz": [2, 1], "base_m": .92, "size_m": [1.2, .03, .6], "yaw_rad": math.pi / 2}
    state = {"placements": [pl], "kitchen_assembly": {"runs": [{"run_id": "r1",
             "cabinets": [{"placement_id": "cab", "tier": "base", "s0": 0}],
             "finishes": {"countertops": [{"s0": 0, "s1": 1200, "box": box}],
                          "plinths": [{"s0": 0, "s1": 1200, "box": {**box, "base_m": .1, "size_m": [1.2, .08, .018]}}]}}]}}
    boxes = boxes_for_room(room(), state)
    assert not any(b["part"] in {"top", "kick"} for b in boxes if b["name"].startswith("cabinet:cab:"))
    tops = [b for b in boxes if b["name"].startswith("assembly:r1:counter")]
    assert len(tops) == 4
    for top in tops:
        x, _, z = top["center"]
        w, _, d = top["size"]
        assert not (x-w/2 < 2 < x+w/2 and z-d/2 < 1.01 < z+d/2), "sink hole covered"
    assert any(b["name"].startswith("assembly:r1:plinth") for b in boxes)


def test_rotated_continuous_cutouts_match_web(tmp_path):
    from worker.cabinet_parts import counter_holes
    cabs = [placement(normalize({"kind": "sink"}), yaw=.25),
            placement(normalize({"kind": "cooktop_base", "parts": {"cutout_w": 560, "cutout_d": 490}}), "hob", yaw=-.4)]
    box = {"center_xz": [2, 1], "size_m": [3, .03, .7], "yaw_rad": -.4}
    script = tmp_path / "holes.mjs"
    script.write_text('import {counterHoles} from ' + json.dumps((ROOT / "apps/web/js/cabinet.js").as_uri()) +
                      '; const [b,c]=JSON.parse(process.argv[2]);console.log(JSON.stringify(counterHoles(b,c)));', encoding="utf-8")
    expected = json.loads(subprocess.run(["node", str(script), json.dumps([box, cabs])], capture_output=True,
                                         text=True, check=True).stdout)
    for actual, want in zip(counter_holes(box, cabs), expected, strict=True):
        assert actual == pytest.approx(want)


def test_special_shape_is_explicit_fallback():
    from worker.cabinet_parts import cabinet_layout
    cab = normalize({"kind": "corner"})
    assert cabinet_layout(cab) is None
    b = next(b for b in boxes_for_room(room(), {"placements": [placement(cab)]}) if b["name"].startswith("product:"))
    assert b["extras"]["cabinet_fallback"] is True
