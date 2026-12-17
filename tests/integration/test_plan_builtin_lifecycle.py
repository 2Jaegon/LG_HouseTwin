"""새 도면 가구의 삭제·저장복원·같은 도면 재처리. 실제 파일/SQLite/장면 생성, 합성 집만 사용."""
import copy
import hashlib
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from api import main
from core.models import BBox, Room, RoomObject, ScannedDims, Wall
from core.service import Service
from worker.plan_place import Place


def image_bytes(color):
    out = BytesIO()
    Image.new("RGB", (16, 16), color).save(out, format="PNG")
    return out.getvalue()


DRAWING_A, DRAWING_B = image_bytes("white"), image_bytes("gray")


def house(objects=()):
    points = [(0, 0), (4, 0), (4, 3), (0, 3)]
    return Room(walls=[Wall(wall_id=f"w{i}", start=a, end=b, thickness_m=.1,
                           scanned=ScannedDims(length_m=((a[0]-b[0])**2+(a[1]-b[1])**2)**.5, height_m=2.4))
                       for i, (a, b) in enumerate(zip(points, points[1:]+points[:1]))], objects=list(objects),
                floor=points)


def cabinet(oid="cl1", source="shape-a", jitter=0):
    return RoomObject.model_validate({"object_id": oid, "category": "storage", "position": [3+jitter, 1.1, 1.5+jitter],
        "bbox_m": {"w": 1.2+jitter, "h": 2.2, "d": .6+jitter}, "plan_builtin": {"source_id": source,
        "label": "붙박이장", "door_count": 3, "evidence": ["합성 도면 경계"], "estimated_fields": ["height_mm"]}})


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("USE_BLENDER", "0")
    svc = Service(storage=tmp_path / "st")
    pid = "p_builtin"
    ordinary = RoomObject(object_id="scan-chair", category="chair", position=(1, .4, 1), bbox_m=BBox(w=.4, h=.8, d=.4))
    original = house([ordinary])
    path = svc.pdir(pid) / "scan" / "room.json"
    path.parent.mkdir(parents=True)
    path.write_text(original.model_dump_json(), encoding="utf-8")
    p = svc._new_project(pid, "합성 붙박이장", {"source": "ugscan_roomplan_usdz", "usdz": None,
                           "room_json": str(path.relative_to(svc.root))}, None)
    svc.db.put("project", pid, p)
    svc.set_floorplan(pid, DRAWING_A, "plan.png")
    main.app.dependency_overrides[main.get_service] = lambda: svc
    yield svc, TestClient(main.app), pid, original, path
    main.app.dependency_overrides.clear()


def apply(svc, pid, plan):
    p = svc.get_project(pid)
    fp = {**p["floorplan"], "scale_from": "dimensions"}
    return svc._apply_place(p, fp, svc.get_room(pid), plan, Place(0, 1, 0, 0))


def test_hide_save_reopen_restore_preserves_raw_objects_and_neighbours(home):
    svc, c, pid, original, path = home
    apply(svc, pid, house([cabinet()]))
    raw_before = path.read_bytes()
    room_before = svc.get_room(pid)
    assert c.put(f"/api/projects/{pid}/objects/fcl1/hidden", json={"hidden": True}).status_code == 200
    user = {"user_id": "u", "role": "admin", "name": "test"}
    saved = svc.save_snapshot(pid, user)
    reopened = Service(storage=svc.root)
    assert reopened.get_project(pid)["scene_state"]["hidden_objects"] == ["fcl1"]
    visible, _, _ = reopened._scene_inputs(pid)
    assert [o.object_id for o in visible.objects] == ["scan-chair"]
    assert visible.walls == room_before.walls and visible.openings == room_before.openings
    svc.set_object_hidden(pid, "fcl1", False)
    assert not svc.get_project(pid)["scene_state"].get("hidden_plan_builtins")
    svc.restore_save(pid, saved["save_id"], user)
    assert svc.get_project(pid)["scene_state"]["hidden_objects"] == ["fcl1"]
    assert path.read_bytes() == raw_before


def test_actual_reapply_preserves_deletion_after_jitter_and_id_change(home):
    svc, c, pid, original, _ = home
    apply(svc, pid, house([cabinet()]))
    svc.set_object_hidden(pid, "fcl1")
    walls_before = copy.deepcopy(svc.get_room(pid).walls)
    plan = house([cabinet("different-order", "shape-jitter", .01)])
    before = copy.deepcopy(plan)
    apply(svc, pid, plan)
    p, current = svc.get_project(pid), svc.get_room(pid)
    assert p["scene_state"]["hidden_objects"] == ["fdifferent-order"]
    assert sorted(o.object_id for o in current.objects) == ["fdifferent-order", "scan-chair"]
    assert plan == before
    assert current.walls == walls_before
    assert p["floorplan"]["source_id"] == hashlib.sha256(DRAWING_A).hexdigest()
    svc.set_object_hidden(pid, "fdifferent-order", False)
    apply(svc, pid, plan)
    assert svc.get_project(pid)["scene_state"]["hidden_objects"] == []


def test_other_drawing_does_not_inherit_deletion_or_duplicate_previous_plan_objects(home):
    svc, c, pid, _, _ = home
    apply(svc, pid, house([cabinet()]))
    svc.set_object_hidden(pid, "fcl1")
    svc.set_floorplan(pid, DRAWING_B, "other.png")
    replacement = cabinet("replacement", "other-source").model_copy(update={"position": (2.5, 1.1, 2.5), "bbox_m": BBox(w=.8, h=2.2, d=.6)})
    apply(svc, pid, house([replacement]))
    assert svc.get_project(pid)["scene_state"]["hidden_objects"] == []
    assert sorted(o.object_id for o in svc.get_room(pid).objects) == ["freplacement", "scan-chair"]
