"""도면 가구 삭제는 생성 번호가 아니라 원본 도면과 형상 ID를 따라간다."""
import copy
import json
from types import SimpleNamespace

import pytest

from core.service import Service


def room(*items):
    return SimpleNamespace(objects=[SimpleNamespace(object_id=oid, plan_builtin=SimpleNamespace(source_id=source) if source else None)
                                    for oid, source in items])


def project(drawing="drawing-a"):
    return {"scan": {}, "floorplan": {"source_id": drawing}, "scene_state": {"placements": [], "hidden_objects": []}}


def test_deleted_builtin_stays_deleted_when_generated_id_gains_prefix():
    svc, p = Service.__new__(Service), project()
    svc._sync_plan_builtin_objects(p, room(("cl1", "closet-a"), ("scan", None)))
    p["scene_state"]["hidden_objects"] = ["cl1", "scan"]
    svc._capture_plan_builtin_hidden(p)
    saved = json.loads(json.dumps(p))
    svc._sync_plan_builtin_objects(saved, room(("fcl9", "closet-a"), ("scan", None)))
    assert saved["scene_state"]["hidden_objects"] == ["scan", "fcl9"]


def test_show_then_reprocess_restores_only_that_source():
    svc, p = Service.__new__(Service), project()
    original = room(("cl1", "one"), ("cl2", "two"))
    svc._sync_plan_builtin_objects(p, original)
    p["scene_state"]["hidden_objects"] = ["cl1", "cl2"]
    svc._capture_plan_builtin_hidden(p)
    p["scene_state"]["hidden_objects"].remove("cl1")
    svc._capture_plan_builtin_hidden(p)
    svc._sync_plan_builtin_objects(p, room(("fcl1", "one"), ("fcl2", "two")))
    assert p["scene_state"]["hidden_objects"] == ["fcl2"]


def test_other_drawing_with_same_shape_id_does_not_inherit_deletion():
    svc, p = Service.__new__(Service), project()
    original = room(("cl1", "one"))
    svc._sync_plan_builtin_objects(p, original)
    p["scene_state"]["hidden_objects"] = ["cl1"]
    svc._capture_plan_builtin_hidden(p)
    p["floorplan"]["source_id"] = "drawing-b"
    svc._sync_plan_builtin_objects(p, original)
    assert p["scene_state"]["hidden_objects"] == []
    p["floorplan"]["source_id"] = "drawing-a"
    svc._sync_plan_builtin_objects(p, original)
    assert p["scene_state"]["hidden_objects"] == ["cl1"]


def test_removed_source_does_not_duplicate_objects_and_keeps_tombstone():
    svc, p = Service.__new__(Service), project()
    original = room(("cl1", "one"))
    svc._sync_plan_builtin_objects(p, original)
    p["scene_state"]["hidden_objects"] = ["cl1"]
    svc._capture_plan_builtin_hidden(p)
    svc._sync_plan_builtin_objects(p, room(("scan", None)))
    svc._capture_plan_builtin_hidden(p)
    assert p["scene_state"]["hidden_objects"] == []
    svc._sync_plan_builtin_objects(p, original)
    assert p["scene_state"]["hidden_objects"] == ["cl1"]
    assert len(original.objects) == 1


def test_old_storage_and_original_room_are_unchanged():
    svc, p = Service.__new__(Service), project()
    p["scene_state"]["hidden_objects"] = ["cl1a", "scan"]
    original = room(("cl1a", None), ("scan", None))
    before = copy.deepcopy((p, original))
    svc._sync_plan_builtin_objects(p, original)
    svc._capture_plan_builtin_hidden(p)
    assert (p, original) == before


def test_save_restoration_reconciles_old_id_map_with_current_drawing():
    svc, saved = Service.__new__(Service), project()
    svc._sync_plan_builtin_objects(saved, room(("cl1", "one")))
    saved["scene_state"]["hidden_objects"] = ["cl1"]
    svc._capture_plan_builtin_hidden(saved)
    restored = {"floorplan": {"source_id": "new-drawing"}, "scene_state": json.loads(json.dumps(saved["scene_state"]))}
    svc._sync_plan_builtin_objects(restored, room(("cl1", "one")))
    assert restored["scene_state"]["hidden_objects"] == []


def shaped(oid, source, x=2, z=1, w=1.2, d=.6):
    o = room((oid, source)).objects[0]
    o.position, o.bbox_m, o.yaw_rad = [x, 1.1, z], SimpleNamespace(w=w, h=2.2, d=d), 0
    return o


def test_same_image_ten_mm_read_jitter_keeps_deleted_source_without_copying_objects():
    svc, p = Service.__new__(Service), project()
    original = SimpleNamespace(objects=[shaped("cl1", "shape-original")])
    svc._sync_plan_builtin_objects(p, original, from_plan=True)
    p["scene_state"]["hidden_objects"] = ["cl1"]
    svc._capture_plan_builtin_hidden(p)
    reread = SimpleNamespace(objects=[shaped("changed", "shape-jitter", 2.01, 1.01, 1.21, .61)])
    transformed = SimpleNamespace(objects=[shaped("fchanged", "shape-jitter", 12, 7)])
    before = copy.deepcopy(transformed)
    svc._sync_plan_builtin_objects(p, transformed, from_plan=True, source_room=reread)
    assert p["scene_state"]["hidden_objects"] == ["fchanged"]
    assert transformed == before


def test_two_nearby_candidates_are_not_guessed_as_the_deleted_source():
    svc, p = Service.__new__(Service), project()
    svc._sync_plan_builtin_objects(p, SimpleNamespace(objects=[shaped("cl1", "original")]), from_plan=True)
    p["scene_state"]["hidden_objects"] = ["cl1"]
    svc._capture_plan_builtin_hidden(p)
    uncertain = SimpleNamespace(objects=[shaped("a", "new-a", 2.01), shaped("b", "new-b", 1.99)])
    svc._sync_plan_builtin_objects(p, uncertain, from_plan=True)
    assert p["scene_state"]["hidden_objects"] == []


def test_replacing_reference_image_does_not_change_existing_object_origin():
    svc, p = Service.__new__(Service), project()
    original = SimpleNamespace(objects=[shaped("cl1", "original")])
    svc._sync_plan_builtin_objects(p, original, from_plan=True)
    p["scene_state"]["hidden_objects"] = ["cl1"]
    svc._capture_plan_builtin_hidden(p)
    p["floorplan"]["source_id"] = "reference-only-image"
    svc._sync_plan_builtin_objects(p, original)
    assert p["scene_state"]["hidden_objects"] == ["cl1"]


@pytest.mark.parametrize("key,one,two", [
    ("object_poses", {"center_xz": [1, 2], "yaw_rad": .5, "size_m": {"w": 2}}, {"center_xz": [3, 4]}),
    ("object_colors", "#123456", "#abcdef"),
    ("object_part_colors", {"door": "#123456"}, {"body": "#abcdef"}),
    ("object_designs", {"door": "shaker"}, {"door": "mirror"}),
])
def test_builtin_edits_follow_full_source_when_generated_ids_swap(key, one, two):
    svc, p = Service.__new__(Service), project()
    svc._sync_plan_builtin_objects(p, room(("fcl1", "one"), ("fcl9", "two")))
    p["scene_state"][key] = {"fcl1": one, "fcl9": two, "ordinary": "keep"}
    svc._sync_plan_builtin_objects(p, room(("fcl9", "one"), ("fcl1", "two"), ("ordinary", None)))
    assert p["scene_state"][key] == {"fcl9": one, "fcl1": two, "ordinary": "keep"}


@pytest.mark.parametrize("key", ["object_poses", "object_colors", "object_part_colors", "object_designs"])
@pytest.mark.parametrize("drawing,source", [("drawing-b", "one"), ("drawing-a", "other-source")])
def test_reused_builtin_id_cannot_inherit_another_source_edits(key, drawing, source):
    svc, p = Service.__new__(Service), project()
    svc._sync_plan_builtin_objects(p, room(("fcl1", "one")))
    p["scene_state"][key] = {"fcl1": {"edited": True}, "ordinary": {"untouched": True}}
    p["floorplan"]["source_id"] = drawing
    svc._sync_plan_builtin_objects(p, room(("fcl1", source), ("ordinary", None)))
    assert p["scene_state"][key] == {"ordinary": {"untouched": True}}


def test_jitter_alias_preserves_pose_and_removed_builtin_edits_are_cleared():
    svc, p = Service.__new__(Service), project()
    svc._sync_plan_builtin_objects(p, SimpleNamespace(objects=[shaped("cl1", "first")]), from_plan=True)
    pose = {"center_xz": [8, 9], "yaw_rad": .25}
    p["scene_state"]["object_poses"] = {"cl1": pose, "ordinary": {"center_xz": [3, 4]}}
    svc._sync_plan_builtin_objects(p, SimpleNamespace(objects=[shaped("fcl9", "jitter", 2.01)]), from_plan=True)
    assert p["scene_state"]["object_poses"] == {"fcl9": pose, "ordinary": {"center_xz": [3, 4]}}
    svc._sync_plan_builtin_objects(p, room(("ordinary", None)))
    assert p["scene_state"]["object_poses"] == {"ordinary": {"center_xz": [3, 4]}}
