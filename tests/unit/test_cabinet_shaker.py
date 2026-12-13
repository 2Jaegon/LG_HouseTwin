"""몰딩 도어: 같은 외곽의 불투명 recessed panel, 웹·GLB 일치."""
import copy
import json
from pathlib import Path
import struct
import subprocess

import pytest

from core.models import Room
from recommender.cabinet import normalize, kinds_list, interior, envelope_mm
from worker.cabinet_parts import cabinet_layout
from worker.glb import boxes_for_room, write_glb

ROOT=Path(__file__).resolve().parents[2]

@pytest.mark.parametrize("kind", ["base","wall","tall","sink","pantry","fridge","glass_wall","glass_tall","oven_tall","hood_cab"])
def test_shaker_normalizes_roundtrips_and_keeps_dimensions(kind):
    flat=normalize({"kind":kind})
    cfg=normalize({"kind":kind,"parts":{"door_profile":"shaker"},"finish":{"handle":"brass"}})
    assert cfg["parts"]["door_profile"]=="shaker"
    assert normalize(json.loads(json.dumps(cfg)))==cfg
    assert cfg["outer_mm"]==flat["outer_mm"]
    assert interior(cfg)==interior(flat)
    assert envelope_mm(cfg)==envelope_mm(flat)

@pytest.mark.parametrize("handle", ["push","groove_alu","groove_black","groove_brass","groove_bronze","groove_oak"])
def test_shaker_rejects_handles_that_would_cut_its_frame(handle):
    with pytest.raises(ValueError,match="steel.*black.*brass"):
        normalize({"kind":"base","parts":{"door_profile":"shaker"},"finish":{"handle":handle}})
    assert normalize({"kind":"base","finish":{"handle":handle}})["finish"]["handle"]==handle

@pytest.mark.parametrize("style", ["open","drawer","pullout"])
def test_shaker_is_not_silently_applied_to_other_front_modes(style):
    with pytest.raises(ValueError,match="몰딩"):
        normalize({"kind":"base","parts":{"style":style,"door_profile":"shaker"}})
    assert normalize({"kind":"base","parts":{"style":style}})["parts"]["style"]==style

def test_profile_options_are_exposed_only_for_supported_door_modules():
    kinds={i["kind"]:i for i in kinds_list()}
    assert kinds["base"]["door_profiles"]==["flat","shaker"]
    assert kinds["glass_wall"]["door_profiles"]==["flat","shaker"]
    assert kinds["counter"]["door_profiles"]==[]
    with pytest.raises(ValueError):normalize({"kind":"base","parts":{"door_profile":"missing"}})

@pytest.mark.parametrize("kind", ["base","wall","tall","sink","fridge","glass_wall","glass_tall","oven_tall","hood_cab"])
def test_shaker_uses_four_opaque_rails_and_recessed_panel_within_18mm_leaf(kind,tmp_path):
    cab=normalize({"kind":kind,"parts":{"door_profile":"shaker"}})
    original=copy.deepcopy(cab)
    worker=cabinet_layout(cab)
    script=tmp_path/"oracle.mjs"
    script.write_text('import {layout} from '+json.dumps((ROOT/"apps/web/js/cabinet.js").as_uri())+';import {readFileSync} from "node:fs";const input=JSON.parse(readFileSync(0,"utf8"));console.log(JSON.stringify(layout(input)));',encoding="utf8")
    web=json.loads(subprocess.run(["node",str(script)],input=json.dumps(cab),capture_output=True,text=True,encoding="utf8",check=True).stdout)
    assert worker==web
    assert cab==original
    assert not any(p["role"] in {"glass","frame"} for p in worker["parts"])
    panels=[p for p in worker["parts"] if p["name"].endswith("_panel") and p.get("door")]
    assert panels
    for panel in panels:
        prefix=panel["name"][:-len("_panel")]
        rails=[p for p in worker["parts"] if p["name"].startswith(prefix+"_frame_")]
        assert len(rails)==4
        assert all(p["role"]=="front" and p["door"] for p in rails+[panel])
        assert all(p["box"][5]-p["box"][2]==18 for p in rails)
        assert panel["box"][5]-panel["box"][2]==6
        assert min(p["box"][2] for p in rails)<panel["box"][2]<panel["box"][5]<max(p["box"][5] for p in rails)
        assert all(p["box"][j+3]>p["box"][j] for p in rails+[panel] for j in range(3))

def test_shaker_glb_is_opaque_and_uses_door_finish(tmp_path):
    cab=normalize({"kind":"wall","parts":{"door_profile":"shaker"},"finish":{"front":"sage_matte","handle":"brass"}})
    room=Room.model_validate_json((ROOT/"data/samples/synthetic_room.room.json").read_text())
    placement={"placement_id":"shaker","sku":"decor:cab_wall","cab":cab,"center_xz":[2,1],"base_m":1.45,"yaw_rad":.3,"size_m":[cab["outer_mm"][a]/1000 for a in "whd"]}
    boxes=boxes_for_room(room,{"placements":[placement]})
    fronts=[b for b in boxes if b["name"].startswith("cabinet:shaker:") and b.get("part")=="front"]
    assert len(fronts)==cab["parts"]["doors"]*5
    assert all(b["material"].get("opacity",1)==1 for b in fronts)
    data=write_glb(boxes,tmp_path/"shaker.glb").read_bytes()
    doc=json.loads(data[20:20+struct.unpack("<I",data[12:16])[0]])
    for node in doc["nodes"]:
        if node.get("extras",{}).get("cabinet_role")!="front":continue
        mesh=doc["meshes"][node["mesh"]]["primitives"][0]
        mat=doc["materials"][mesh["material"]]
        assert mat.get("alphaMode","OPAQUE")=="OPAQUE"
        assert mat["pbrMetallicRoughness"]["baseColorFactor"][3]==1
