"""도면 가구 삭제는 생성 번호가 아니라 원본 도면과 형상 ID를 따라간다."""
import copy
import json
from types import SimpleNamespace

from core.service import Service


def room(*items):
    return SimpleNamespace(objects=[SimpleNamespace(object_id=oid, plan_builtin=SimpleNamespace(source_id=source) if source else None)
                                    for oid, source in items])


def project(drawing="drawing-a"):
    return {"floorplan": {"source_id": drawing}, "scene_state": {"placements": [], "hidden_objects": []}}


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
