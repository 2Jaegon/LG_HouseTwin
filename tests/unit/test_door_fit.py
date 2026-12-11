"""Expected geometry values computed by hand, independent from JS implementation."""
import json
import math

import pytest
from core import config


def solve(did="D01", install=None, scene=None, room=None):
    from core.door_fit import evaluate
    model = next(m for m in json.loads((config.ROOT / "data/doors/doors.json").read_text(encoding="utf8"))["models"] if m["id"] == did)
    return evaluate(model, {"door_id": did, "opening_id": "O1", "face": "right", "operation": "wall_slide", "open_to": "end", **(install or {})}, room or R, scene or {})


R = {"walls": [{"wall_id": "W1", "start": [0, 0], "end": [6, 0], "thickness_m": .15,
                "scanned": {"length_m": 6, "height_m": 2.6}}],
     "openings": [{"opening_id": "O1", "type": "door", "wall_id": "W1", "offset_m": 2,
                   "width_m": .93, "height_m": 2.2}], "objects": []}


def box(x=3.6, z=.375, w=.6, d=.6, h=.9, base=0):
    return {"placement_id": "cab", "sku": "decor:basecab", "center_xz": [x, z], "yaw_rad": math.pi / 2,
            "size_m": [w, h, d], "base_m": base}


def test_unobstructed_slide_and_clear_passage_width_are_separate():
    r = solve()
    assert (r["status"], r["limit"], r["clear"], r["design"]) == ("full", 980, 930, 980)


def test_swept_path_hits_cabinet_even_when_destination_is_free():
    r = solve(scene={"placements": [box()]})
    assert (r["limit"], r["clear"]) == (320, 270)
    assert r["hit"]["part"] == "Leaf_Body" and r["hit"]["id"] == "cab"


def test_face_direction_and_mount_end_affect_limit():
    assert solve(install={"face": "left"}, scene={"placements": [box()]})["limit"] == 980
    assert solve(install={"open_to": "start"}, scene={"placements": [box(x=1.2)]})["limit"] == 450
    room = json.loads(json.dumps(R))
    room["walls"][0]["end"] = [3.5, 0]
    r = solve(room=room)
    assert r["limit"] == 470 and r["hit"]["kind"] == "wall_end"


def test_fixed_rail_and_upper_geometry_are_checked():
    r = solve(scene={"placements": [box(x=3.3, z=.225, w=.4, d=.3, h=.3, base=2.25)]})
    assert r["limit"] == 70 and r["hit"]["part"] == "rail"
    assert solve(scene={"ceiling": {"height_m": 2.27}})["status"] == "blocked"


def test_checked_pocket_does_not_infer_void_from_wall_thickness():
    r = solve(did="D02", install={"operation": "pocket"})
    assert r["status"] == "hold"


def test_swing_detects_intermediate_collision_including_handle():
    from core.door_fit import fit_door, sweep_swing
    model = {"nominal": {"op_w": 1000, "op_h": 2200, "wall_t": 150}, "leaf": {"w": 1000, "h": 2200, "t": 40, "floor_gap": 0},
             "pivot": [0, 0, 0], "swing": {"hinge_x": -500, "hinge_side": "-x", "passage": [-500, 500]},
             "fit_range": {"w": [.8, 1.2], "h": [.8, 1.2]},
             "moving": [{"name": "Leaf_Handle", "x": [400, 500], "y": [900, 1100], "z": [60, 110]}]}
    fit = fit_door(model, {"width_m": 1, "height_m": 2.2}, "swing", .15)
    # A small obstacle at 45 degrees; both 0 and 90 degree endpoints are clear.
    obs = [{"id": "knob", "kind": "placement", "label": "중간 장애물", "poly": [[.08, .68], [.16, .68], [.16, .76], [.08, .76]], "y": [.9, 1.1]}]
    r = sweep_swing(fit, obs, math.pi / 2)
    assert .4 < r["limit"] < 1.2 and r["hit"]["part"] == "Leaf_Handle"


def test_scanned_object_pose_and_beams_are_obstacles():
    room = json.loads(json.dumps(R))
    room["objects"] = [{"object_id": "scan", "category": "storage", "position": [3.6, .45, .375], "yaw_rad": 0, "bbox_m": {"w": .6, "h": .9, "d": .6}}]
    assert solve(room=room)["limit"] == 320
    assert solve(room=room, scene={"hidden": ["scan"]})["limit"] == 980
    room["objects"] = []
    room["beams"] = [{"beam_id": "B1", "start": [3.4, -.2], "end": [3.4, 1], "thickness_m": .1, "bottom_m": 2.26, "top_m": 2.6}]
    assert solve(room=room)["hit"]["kind"] == "beam"
