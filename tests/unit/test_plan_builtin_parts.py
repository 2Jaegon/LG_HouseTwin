"""One selectable built-in envelope; construction parts never extend beyond it."""
import json
import math
import struct
from types import SimpleNamespace

import pytest

from core.models import BBox, Room, RoomObject
from worker.glb import boxes_for_room, room_to_glb
from worker.plan_builtin_parts import builtin_parts


@pytest.mark.parametrize("size,doors", [((3.4, 2.4, .79), 8), ((1.7, 2.65, .6), 3), ((1.2, .95, .45), 2), ((12,2.4,.65),32)])
def test_parts_fill_the_envelope_without_crossing_its_outline(size, doors):
    parts = builtin_parts(size, doors)
    assert len([p for p in parts if p["key"].startswith("door_")]) == doors
    assert {"side_finish_l", "side_finish_r", "top_finish", "back", "bottom"} <= {p["key"] for p in parts}
    w, h, d = size
    for part in parts:
        assert all(s > 0 for s in part["size"])
        for i, (lo, hi) in enumerate([(-w/2, w/2), (0, h), (-d/2, d/2)]):
            assert part["center"][i] - part["size"][i]/2 >= lo - 1e-8
            assert part["center"][i] + part["size"][i]/2 <= hi + 1e-8
    assert max(p["center"][1]+p["size"][1]/2 for p in parts) == pytest.approx(h)
    leaves = sorted((p for p in parts if p["key"].startswith("door_")), key=lambda p:p["center"][0])
    assert max(h - p["center"][1]-p["size"][1]/2 for p in leaves) < .03
    assert all(b["center"][0]-b["size"][0]/2 > a["center"][0]+a["size"][0]/2 for a,b in zip(leaves,leaves[1:]))


def _room(builtin=True):
    ob = RoomObject(object_id="builtin:test", category="storage", bbox_m=BBox(w=2.4,h=2.4,d=.65), position=(2,1.2,1))
    # A metadata protocol double keeps the renderer tests independent of recognition schema changes.
    if builtin:
        object.__setattr__(ob, "plan_builtin", SimpleNamespace(door_count=4, model_dump=lambda **kw: {"source_id":"test","door_count":4,"estimated_fields":["height"]}))
    return Room(walls=[], objects=[ob])


def test_glb_carries_parts_on_one_selectable_object_not_generic_storage_duplicates(tmp_path):
    room = _room()
    boxes = [b for b in boxes_for_room(room) if b["kind"] == "object"]
    assert len(boxes) == 1
    assert boxes[0]["extras"]["builtin_parts"] == builtin_parts((2.4,2.4,.65),4)
    data = room_to_glb(room, tmp_path / "builtin.glb").read_bytes()
    n = struct.unpack_from("<I", data,12)[0]
    gltf = json.loads(data[20:20+n])
    objects = [n for n in gltf["nodes"] if n.get("extras",{}).get("kind") == "object"]
    assert len(objects) == 1
    assert objects[0]["extras"]["plan_builtin"]["source_id"] == "test"


def test_old_and_manually_placed_storage_is_not_materialized_as_builtin():
    box = next(b for b in boxes_for_room(_room(False)) if b["kind"] == "object")
    assert not box.get("extras", {}).get("builtin_parts")


@pytest.mark.parametrize("yaw", [0,math.pi/2,math.pi,-math.pi/2,.37])
def test_door_face_follows_existing_room_object_front_direction(yaw):
    from worker.orient import front_of
    parts = builtin_parts((2.4,2.4,.65),4)
    doors = [p for p in parts if p["key"].startswith("door_")]
    x,z = [sum(p["center"][i] for p in doors)/len(doors) for i in (0,2)]
    world_front = (math.cos(yaw)*x-math.sin(yaw)*z,math.sin(yaw)*x+math.cos(yaw)*z)
    expected = front_of(yaw)
    assert sum(a*b for a,b in zip(world_front,expected)) > .25  # 문은 손잡이가 나오는 만큼 장 앞면에서 물러난다


@pytest.mark.parametrize("size", [(0,2,.6), (2,float('nan'),.6), (2,2,-1)])
def test_invalid_envelope_has_no_parts(size):
    assert builtin_parts(size,4) == []


def test_glb_draws_the_saved_design():
    state = {"object_designs": {"builtin:test": {"door": "rib", "front": "walnut"}}}
    extras = next(b for b in boxes_for_room(_room(), state) if b["kind"] == "object")["extras"]
    assert any(p["key"] == "rib_1" for p in extras["builtin_parts"])
    assert extras["builtin_design"]["front"]["id"] == "walnut"
