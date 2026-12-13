"""실가전·가구 크기를 유지하는 탈착형 후면/통풍 마감과 공통 렌더 부재 계약."""
import copy
import json
import math
import subprocess
from pathlib import Path

import pytest
from core.models import Room
from recommender.cabinet import normalize
from worker.glb import boxes_for_room

ROOT = Path(__file__).resolve().parents[2]


def cabinet(kind="sink"):
    return normalize({"kind":kind,"outer_mm":{"w":800,"h":910,"d":600},"parts":{"island":True,"toe_kick":80}})


def rear(cab=None,**kw):
    from recommender.island_finish import plan_rear_finish
    return plan_rear_finish(cab or cabinet(),**kw)


def overlap(a,b):
    return all(min(a[i+3],b[i+3])-max(a[i],b[i])>1e-6 for i in range(3))


@pytest.mark.parametrize("kind", ["sink","dishwasher","cooktop_base","base"])
def test_rear_finish_is_external_removable_vented_and_never_installation_proof(kind):
    cab = cabinet(kind)
    before = copy.deepcopy(cab)
    p = rear(cab)
    assert p["additional_rear_mm"] == 68
    assert p["state"] == "check" and p["installation_verified"] is False
    assert p["ventilation"]["open_face_ratio"] >= .5 and p["ventilation"]["state"] == "unknown"
    assert p["parts"] and all(x["removable"] for x in p["parts"])
    assert all(x["role"] in ("body","top") for x in p["parts"])
    gap = [-400,80,-350,400,880,-300]
    assert all(not overlap(x["box"],gap) for x in p["parts"])
    assert any(c["code"] == "rear_clearance_unknown" and c["status"] == "check" for c in p["checks"])
    assert cab == before and cab["outer_mm"] == {"w":800,"h":910,"d":600}


def test_real_appliance_rear_and_required_gap_are_reserved_before_cover_position():
    p = rear(appliance_rear_z_mm=-340,required_rear_clearance_mm=100)
    assert p["additional_rear_mm"] == 158 and p["service_gap_mm"] == 100
    grill = [x for x in p["parts"] if x["role"]=="body"]
    assert all(x["box"][2] == -458 and x["box"][5] == -440 for x in grill)
    reserved = [-400,80,-440,400,880,-340]
    assert all(not overlap(x["box"],reserved) for x in p["parts"])
    assert p["installation_verified"] is False


@pytest.mark.parametrize("seating,z1", [(0,-300),(40,-340),(300,None)])
def test_real_counter_strip_covers_extra_depth_without_overlapping_seating_top(seating,z1):
    p = rear(seating_overhang_mm=seating)
    tops = [x for x in p["parts"] if x["role"]=="top"]
    if z1 is None:
        assert tops == []
    else:
        assert len(tops)==1 and tops[0]["name"].startswith("rear_counter")
        assert tops[0]["box"] == [-400,880,-368,400,910,z1]
        if seating:
            assert not overlap(tops[0]["box"],[-400,880,-300-seating,400,910,-300])


def test_required_ventilation_and_service_paths_are_subtracted_from_every_part():
    voids = [[-400,200,-400,100,350,-290],[-100,800,-400,400,950,-290]]
    p = rear(reserved_voids_mm=voids)
    assert p["reserved_voids_mm"] == voids
    assert all(not overlap(x["box"],v) for x in p["parts"] for v in voids)
    assert p["installation_verified"] is False


def test_if_required_paths_leave_no_finish_space_shape_is_omitted_with_check():
    p = rear(reserved_voids_mm=[[-500,0,-1000,500,1000,-290]])
    assert p["parts"] == [] and p["state"] == "check"
    assert any(c["code"] == "rear_finish_omitted" for c in p["checks"])


def test_wall_cabinets_do_not_get_island_finish_implicitly():
    cab = normalize({"kind":"base"})
    p = rear(cab)
    assert p["parts"] == [] and p["additional_rear_mm"] == 0


@pytest.mark.parametrize("kw", [{"service_gap_mm":-1},{"service_gap_mm":True},{"appliance_rear_z_mm":float("nan")},
                               {"required_rear_clearance_mm":-1},{"seating_overhang_mm":-10},{"reserved_voids_mm":[[0]*6]}])
def test_invalid_finish_constraints_are_not_silently_accepted(kw):
    with pytest.raises(ValueError):
        rear(**kw)


def test_normalize_preserves_canonical_rear_parts_but_never_promotes_shape_to_verified_installation():
    cab = cabinet()
    cab["rear_finish"] = {"state":"check","additional_rear_mm":68,"installation_verified":True,
                          "parts":[{"name":"rear_vent","role":"body","box":[-400,80,-368,400,104,-350],"removable":True}]}
    got = normalize(cab)
    assert got.get("rear_finish",{}).get("parts") == cab["rear_finish"]["parts"]
    assert got["rear_finish"]["installation_verified"] is False
    cab["rear_finish"]["parts"][0]["role"]="front"
    with pytest.raises(ValueError):
        normalize(cab)


def test_web_and_worker_rear_parts_match_and_actual_dishwasher_is_not_stretched(tmp_path):
    cab = cabinet("dishwasher")
    cab["rear_finish"] = rear(cab)
    cab["asm"] = {"counter":True}
    cab = normalize(cab)
    script = tmp_path / "rear.mjs"
    script.write_text('import {layout} from '+json.dumps((ROOT/"apps/web/js/cabinet.js").as_uri())+
                      ';console.log(JSON.stringify(layout(JSON.parse(process.argv[2])).parts.filter(x=>x.rear_finish)));',encoding="utf-8")
    parts = json.loads(subprocess.run(["node",str(script),json.dumps(cab)],capture_output=True,text=True,check=True).stdout)
    assert [p["box"] for p in parts] == [p["box"] for p in cab["rear_finish"]["parts"]]
    assert all(not p.get("door") and p["role"] in ("body","top") for p in parts)
    room = Room.model_validate_json((ROOT/"data/samples/synthetic_room.room.json").read_text())
    for yaw in (math.pi/2,0,-.8):
        pl = {"placement_id":"dw_host","sku":"decor:cab_dishwasher","cab":cab,"size_m":[.8,.91,.6],
              "center_xz":[2,2],"yaw_rad":yaw,"base_m":0}
        app = {"placement_id":"dw","sku":"SELECTED_LG_DW","in_cab":"dw_host","size_m":[.598,.815,.6],
               "center_xz":[2,2],"yaw_rad":yaw,"base_m":.06}
        original = copy.deepcopy([pl,app])
        boxes = boxes_for_room(room,{"placements":[pl,app]})
        rendered = [b for b in boxes if b["name"].startswith("rear:")]
        assert len(rendered)==len(parts)
        for local,world in zip(parts,rendered):
            b,q = local["box"],yaw-math.pi/2
            x,y,z = [(b[i]+b[i+3])/2000 for i in range(3)]
            assert world["center"] == pytest.approx([2+math.cos(q)*x-math.sin(q)*z,y,2+math.sin(q)*x+math.cos(q)*z])
            assert world["size"] == pytest.approx([(b[i+3]-b[i])/1000 for i in range(3)])
            assert world["color"] == ("#EEEDE9" if local["role"]=="top" else "#F3EFE7")
            assert world["extras"]["installation_verified"] is False
        assert [pl,app] == original
        assert next(b for b in boxes if b["name"]=="product:SELECTED_LG_DW")["size"] == [.598,.815,.6]
