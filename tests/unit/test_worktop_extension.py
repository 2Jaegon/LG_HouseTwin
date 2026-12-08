"""좌석용 뒤쪽 상판은 몸체/가전 크기를 늘리지 않는 공통 부재다."""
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
EXTENSION = {"name": "seat_rear_top", "box": [-400, 880, -600, 400, 910, -300]}


def cfg(kind="base"):
    return {"kind": kind, "outer_mm": {"w": 800, "h": 910, "d": 600}, "parts": {"island": True},
            "worktop_extension_parts": [copy.deepcopy(EXTENSION)]}


@pytest.mark.parametrize("kind", ["base", "sink", "cooktop_base"])
def test_normalize_keeps_extension_without_changing_body_or_builtin_cutouts(kind):
    c = cfg(kind)
    if kind == "cooktop_base":
        c["parts"].update(cutout_w=560, cutout_d=480)
    before = copy.deepcopy(c)
    out = normalize(c)
    assert out.get("worktop_extension_parts") == [EXTENSION]
    assert out["outer_mm"] == c["outer_mm"]
    if kind == "cooktop_base":
        assert out["parts"]["cutout_w"] == 560 and out["parts"]["cutout_d"] == 480
    assert c == before


@pytest.mark.parametrize("part", [{"name":"bad","box":[0]*6}, {"name":"bad","box":[0,0,0,1,2]},
                                  {"name":"bad","box":[0,0,0,1,float("inf"),1]}, {"name":"", "box":[0,0,0,1,1,1]}])
def test_invalid_extension_cannot_enter_geometry(part):
    with pytest.raises(ValueError):
        normalize({**cfg(),"worktop_extension_parts":[part]})


def test_web_and_worker_draw_same_rear_extension_in_world_coordinates(tmp_path):
    cab = normalize(cfg("cooktop_base"))
    cab["asm"] = {"counter":True}  # 연속상판이 기존 top을 숨겨도 좌석돌출부는 남아야 한다
    script = tmp_path / "extension.mjs"
    script.write_text('import {layout} from ' + json.dumps((ROOT / "apps/web/js/cabinet.js").as_uri()) +
                      ';console.log(JSON.stringify(layout(JSON.parse(process.argv[2])).parts.filter(p=>p.worktop_extension)));',encoding="utf-8")
    parts = json.loads(subprocess.run(["node",str(script),json.dumps(cab)],capture_output=True,text=True,check=True).stdout)
    assert len(parts) == 1 and parts[0]["box"] == EXTENSION["box"] and parts[0]["role"] == "top"
    room = Room.model_validate_json((ROOT/"data/samples/synthetic_room.room.json").read_text())
    for yaw in (math.pi/2,0,-.8):
        pl = {"placement_id":"island", "sku":"decor:cab_cooktop_base", "cab":cab, "island":True,
              "size_m":[.8,.91,.6],"center_xz":[2,2],"yaw_rad":yaw,"base_m":0}
        appliance = {"placement_id":"lg", "sku":"SELECTED_LG", "in_cab":"island", "size_m":[.59,.055,.52],
                     "center_xz":[2,2],"yaw_rad":yaw,"base_m":.91}
        before = copy.deepcopy([pl,appliance])
        boxes = boxes_for_room(room,{"placements":[pl,appliance]})
        rear = [b for b in boxes if b["name"].startswith("worktop:")]
        assert len(rear) == 1
        q = yaw-math.pi/2
        assert rear[0]["center"] == pytest.approx([2+math.sin(q)*.45,.895,2-math.cos(q)*.45])
        assert rear[0]["size"] == pytest.approx([.8,.03,.3])
        assert rear[0]["color"] == "#EEEDE9"
        assert [pl,appliance] == before
        assert next(b for b in boxes if b["name"]=="product:SELECTED_LG")["size"] == [.59,.055,.52]
