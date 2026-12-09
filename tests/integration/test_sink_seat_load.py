"""이미 만든 집도 불러올 때 하부장 안 개수대를 싱크대 칸으로 고친다 (worker/sink_seat.py, Service._load_room)."""
import json

from core.models import BBox, RoomObject
from core.service import Service

SAMPLE = "data/samples/apt_living_kitchen.usdz"


def test_buried_sink_is_seated_when_the_house_is_loaded(tmp_path, monkeypatch):
    monkeypatch.setenv("USE_BLENDER", "0")
    svc = Service(storage=tmp_path)
    with open(SAMPLE, "rb") as f:
        pid = svc.create_project_from_usdz(f.read(), "room.usdz")["project_id"]
    room = svc._load_room(pid)
    island = RoomObject(object_id="zz9", category="storage", bbox_m=BBox(w=2.4, h=0.9, d=1.2), position=(50.0, 0.45, 50.0))
    sink = RoomObject(object_id="zz11", category="sink", bbox_m=BBox(w=0.5, h=0.27, d=0.43), position=(50.6, 0.765, 50.3))
    svc._save_room(pid, room.model_copy(update={"objects": room.objects + [island, sink]}))

    got = {o.object_id: o for o in svc.get_room(pid).objects}
    assert got["zz11"].bbox_m.h == 0.9 and got["zz9"].category == "storage"
    path = tmp_path / svc.get_project(pid)["scan"]["room_json"]
    saved = {o["object_id"]: o for o in json.loads(path.read_text(encoding="utf-8"))["objects"]}
    assert saved["zz11"]["bbox_m"]["h"] == 0.9                       # 고친 것을 써 두어 다음에는 다시 고치지 않는다
