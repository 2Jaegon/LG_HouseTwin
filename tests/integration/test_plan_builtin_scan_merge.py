"""A scan's generic box is represented once by its evidenced plan-built-in.
The raw scan survives re-analysis and returning to the scan-only scene.
"""
from pathlib import Path
import sys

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
