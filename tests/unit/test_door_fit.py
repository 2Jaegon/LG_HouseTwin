"""Expected geometry values computed by hand, independent from JS implementation."""
import json
import math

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


def test_unchecked_pocket_still_opens_with_a_site_check_note():
    # 지예 12-15: 포켓을 확인하지 않았어도 열어 본다. 벽 두께로 빈 공간을 추정하지 않고 확인 필요를 안내로 단다
    r = solve(did="D02", install={"operation": "pocket"})
    assert r["status"] == "full" and r["limit"] > 0
    assert any("포켓 공간 현장 확인 필요" in n for n in r["notes"])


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


def test_collinear_wall_mounts_join_but_corner_walls_stop_the_rail():
    room = json.loads(json.dumps(R))
    room["walls"][0]["end"] = [3.5, 0]
    room["walls"].append({**R["walls"][0], "wall_id": "extension", "start": [3.5, 0], "end": [7, 0]})
    assert solve(room=room)["status"] == "full"
    assert solve(room=room, scene={"hidden": ["extension"]})["limit"] == 470
    room["walls"] = [*R["walls"], {**R["walls"][0], "wall_id": "corner", "start": [3.6, 0], "end": [3.6, 3]}]
    r = solve(room=room)
    assert r["limit"] == 495 and r["hit"]["part"] == "rail"


def test_adjacent_doorway_is_protected_and_window_is_reported():
    room = json.loads(json.dumps(R))
    room["openings"].append({**R["openings"][0], "opening_id": "O2", "offset_m": 4, "width_m": .8})
    r = solve(room=room)
    assert r["hit"]["kind"] == "doorway" and r["limit"] < 980
    room["openings"][1].update(type="window", sill_m=.8, height_m=1.6)
    assert solve(room=room)["hit"]["kind"] == "casing"


def test_hidden_flat_and_contained_placements_do_not_block():
    assert solve(scene={"placements": [box()], "hidden": ["cab"]})["status"] == "full"
    assert solve(scene={"placements": [{**box(), "sku": "decor:rug"}]})["status"] == "full"
    assert solve(scene={"placements": [{**box(), "in_cab": "host"}]})["status"] == "full"


def test_ceiling_zones_and_wall_height_remain_distinct():
    r = solve(scene={"ceiling": {"height_m": 2.6, "zones": [{"id": "low", "kind": "beam", "polygon_m": [[3.4, -.2], [3.7, -.2], [3.7, 1], [3.4, 1]], "height_m": 2.26}]}})
    assert r["limit"] == 370 and r["hit"]["kind"] == "beam"
    room = json.loads(json.dumps(R))
    room["beams"] = [{"beam_id": "beam", "start": [3.4, -.2], "end": [3.4, 1], "thickness_m": .2, "bottom_m": 2.26, "top_m": 2.6}]
    assert solve(room=room)["limit"] == 270


def test_confirmed_pocket_depth_and_length_can_still_be_insufficient():
    short = {"confirmed": True, "length_mm": 200, "depth_mm": 60}
    r = solve(did="D02", install={"operation": "pocket", "pocket": short})
    assert r["status"] == "partial" and r["hit"]["kind"] == "pocket_len"
    r2 = solve(did="D02", install={"operation": "pocket", "pocket": {**short, "length_mm": 1200, "depth_mm": 20}})
    assert r2["status"] == "blocked" and r2["hit"]["kind"] == "pocket_depth"


def test_missing_or_invalid_opening_never_becomes_a_door():
    assert solve(install={"opening_id": "absent"})["status"] == "invalid"
    room = json.loads(json.dumps(R))
    room["openings"][0]["type"] = "window"
    assert solve(room=room)["status"] == "invalid"
    room["openings"][0].update(type="door", width_m=.2)
    assert solve(room=room)["status"] == "invalid"
    assert solve(install={"operation": "pocket"})["status"] == "invalid"


def test_saved_other_door_leaf_and_fixed_rail_are_obstacles():
    from core.door_fit import door_shapes
    models = json.loads((config.ROOT / "data/doors/doors.json").read_text(encoding="utf8"))["models"]
    room = json.loads(json.dumps(R))
    room["walls"][0]["end"] = [8, 0]
    room["openings"].append({**R["openings"][0], "opening_id": "O2", "offset_m": 4.5})
    installed = {"install_id": "A", "door_id": "D01", "status": "installed", "opening_id": "O1", "face": "right", "operation": "wall_slide", "open_to": "end", "state": {"value": 0}, "limit": {"value": 980}}
    shapes = door_shapes([installed], models, room)
    r = solve(install={"opening_id": "O2", "open_to": "start"}, scene={"doorShapes": shapes}, room=room)
    assert r["hit"]["kind"] == "door" and r["hit"]["part"] == "rail" and r["limit"] == 390
    assert door_shapes([installed], models, room, "A") == []


def test_judgment_basis_is_stable_across_open_state_changes():
    assert solve(install={"state": {"value": 0}})["basis"] == solve(install={"state": {"value": 500}, "updated_at": "later"})["basis"]
