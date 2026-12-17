"""A scan's generic box is represented once by its evidenced plan-built-in.
The raw scan survives re-analysis and returning to the scan-only scene.
"""
from pathlib import Path
import sys

import pytest

from core.models import BBox
from core.service import Service

sys.path.insert(0, str(Path(__file__).parent))
from test_plan_builtin_lifecycle import home, house, cabinet, apply  # noqa: E402,F401


def test_restore_only_explicitly_replaced_scan_objects_not_other_deleted_furniture():
    scan = cabinet("scan1").model_copy(update={"plan_builtin":None})
    removed = scan.model_copy(update={"object_id":"previously-removed"})
    base = house([scan,removed])
    now = house([cabinet("generated")])
    restored = Service._from_base(base,now,drop=["generated"],restore=["scan1"])
    assert restored.objects == [scan]
    assert base.objects == [scan,removed]


def test_scan_plan_merge_is_one_builtin_and_raw_scan_returns_after_reprocessing(home):
    svc,client,pid,original,path = home
    scan = cabinet("scan-closet").model_copy(update={"plan_builtin":None,
        "bbox_m":BBox(w=1.2,h=2.4,d=.6),"position":(3,1.2,1.5)})
    original = original.model_copy(update={"objects":[*original.objects,scan]})
    path.write_text(original.model_dump_json(),encoding='utf-8')
    plan = house([cabinet().model_copy(update={"bbox_m":BBox(w=1.2,h=2.4,d=.6),"position":(3,1.2,1.5)})])
    apply(svc,pid,plan)
    room=svc.get_room(pid)
    assert [o.object_id for o in room.objects if o.category=='storage'] == ['fcl1']
    assert svc._scan_base(pid).objects == original.objects
    assert next(o for o in room.objects if o.object_id=='fcl1').plan_builtin
    svc.set_object_hidden(pid,'fcl1')
    apply(svc,pid,plan)
    visible,_,_=svc._scene_inputs(pid)
    assert [o.object_id for o in visible.objects] == ['scan-chair']
    assert svc._scan_base(pid).objects == original.objects
    svc.clear_floorplan(pid)
    restored=svc.get_room(pid)
    assert sorted(o.object_id for o in restored.objects) == ['scan-chair','scan-closet']
    assert next(o for o in restored.objects if o.object_id=='scan-closet') == scan


def scan_closet(home):
    svc, _, pid, original, path = home
    scan = cabinet("scan-closet").model_copy(update={"plan_builtin": None})
    path.write_text(original.model_copy(update={"objects": [*original.objects, scan]}).model_dump_json(), encoding="utf-8")
    return svc, pid, path


def test_hidden_scan_closet_stays_hidden_as_builtin_after_reopen_and_reprocess(home):
    svc, pid, path = scan_closet(home)
    svc.set_object_hidden(pid, "scan-closet")
    svc.set_object_hidden(pid, "scan-chair")
    raw = path.read_bytes()
    manual = home[1].post(f"/api/projects/{pid}/placements", json={"sku": "decor:table", "center_xz": [1.5, 2],
        "size_m": [.5, .5, .5], "yaw_rad": 0, "snap": False, "slot": False}).json()["placement"]
    apply(svc, pid, house([cabinet()]))
    state = svc.get_project(pid)["scene_state"]
    assert "fcl1" in state["hidden_objects"]
    assert state["plan_builtin_objects"]["fcl1"] in state["hidden_plan_builtins"]
    reopened = Service(storage=svc.root)
    apply(reopened, pid, house([cabinet("cl9", "jitter", .01)]))
    visible, _, _ = reopened._scene_inputs(pid)
    assert visible.objects == []
    assert reopened._scan_base(pid).model_dump_json().encode() == raw
    kept = reopened.get_project(pid)["scene_state"]["placements"]
    assert len(kept) == 1 and kept[0]["placement_id"] == manual["placement_id"]
    assert kept[0]["center_xz"] == manual["center_xz"]
    reopened.clear_floorplan(pid)
    assert reopened._scene_inputs(pid)[0].objects == []
    assert "plan_builtin_replaced_scan_ids" not in reopened.get_project(pid)["scene_state"]


def test_explicitly_restoring_replacement_does_not_reinherit_old_scan_deletion(home):
    svc, pid, _ = scan_closet(home)
    svc.set_object_hidden(pid, "scan-closet")
    plan = house([cabinet()])
    apply(svc, pid, plan)
    assert "fcl1" in svc.get_project(pid)["scene_state"]["hidden_objects"]
    svc.set_object_hidden(pid, "fcl1", False)
    apply(svc, pid, plan)
    assert sorted(o.object_id for o in svc._scene_inputs(pid)[0].objects) == ["fcl1", "scan-chair"]
    svc.set_object_hidden(pid, "fcl1", True)
    svc.clear_floorplan(pid)
    assert any(o.object_id == "scan-closet" for o in svc.get_room(pid).objects)
    assert [o.object_id for o in svc._scene_inputs(pid)[0].objects] == ["scan-chair"]


@pytest.mark.parametrize("reason", ["height", "overlap"])
def test_planfit_review_reaches_saved_room_without_changing_source_room(home, reason):
    svc, _, pid, _, _ = home
    obj = cabinet()
    if reason == "height":
        obj = obj.model_copy(update={"bbox_m": BBox(w=1.2, h=2.8, d=.6), "position": (3, 1.4, 1.5),
            "plan_builtin": obj.plan_builtin.model_copy(update={"estimated_fields": [], "evidence": ["height_dimension"]})})
    else:
        svc, pid, _ = scan_closet(home)
        obj = obj.model_copy(update={"position": (2.5, 1.1, 1.5)})
    plan = house([obj])
    before = plan.model_dump_json()
    apply(svc, pid, plan)
    current = svc.get_room(pid)
    assert not any(o.plan_builtin for o in current.objects)
    assert len(current.plan_builtin_reviews) == 1
    assert ("높이" if reason == "height" else "겹") in current.plan_builtin_reviews[0].message
    assert plan.model_dump_json() == before
