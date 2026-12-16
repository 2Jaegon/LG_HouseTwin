"""예전에 만든 집도 열 때 서로 파고든 스캔 가구를 푼다 (Service._load_room → worker.tidy.tidy_objects).

지예(2026-12-16): 스캔을 넣으면 가구가 있을 수 없게 겹쳐 생긴다. 새 집은 만들 때 풀고,
이미 만든 집은 열 때 한 번 풀어 room.json을 다시 쓴다. 풀기 전 모습은 room_before_objects.json에 한 번만 남긴다.
"""
import pytest

from api import main
from core.models import BBox, Room, RoomObject
from core.service import Service
from worker.tidy import object_overlaps


def test_old_home_with_jammed_chairs_is_untangled_on_open_and_the_old_room_is_kept(tmp_path):
    svc = Service(storage=tmp_path)
    pid = svc.create_project_from_usdz((main.config.ROOT / "data/samples/synthetic_room.usdz").read_bytes(), "s.usdz")["project_id"]
    path = svc.root / svc.get_project(pid)["scan"]["room_json"]
    room = Room.model_validate_json(path.read_text(encoding="utf-8"))
    pts = [p for w in room.walls for p in (w.start, w.end)]
    x, z = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)  # 방 가운데
    jammed = [RoomObject(object_id=f"c{i}", category="chair", bbox_m=BBox(w=0.5, h=0.7, d=0.5), position=(x + 0.3 * i, 0.35, z))
              for i in range(2)]  # 0.2 m 파고든 의자 둘 (예전 집)
    old = room.model_copy(update={"objects": jammed})
    path.write_text(old.model_dump_json(indent=2), encoding="utf-8")
    assert object_overlaps(old)

    fixed = svc._load_room(pid)

    assert not [p for p in object_overlaps(fixed) if {"c0", "c1"} & set(p[:2])]
    assert Room.model_validate_json(path.read_text(encoding="utf-8")) == fixed  # 다시 써 둔다 (다음에 열 때는 그대로)
    keep = path.with_name("room_before_objects.json")
    assert Room.model_validate_json(keep.read_text(encoding="utf-8")) == old  # 되돌릴 수 있게 원래 모습


@pytest.mark.slow
def test_new_scan_home_is_saved_without_jammed_furniture(tmp_path):
    """새 스캔 집: 변환기는 스캔 그대로 두고(test_scan_truth), 집에 쓸 때 겹친 의자·식탁을 푼다"""
    from worker.converter import convert_usdz
    from worker.runner import process_scan

    usdz = main.config.ROOT / "data/samples/ugscan_2026-11-18.usdz"
    assert object_overlaps(convert_usdz(usdz))
    room = process_scan(usdz, tmp_path)
    assert object_overlaps(room) == []
    assert Room.model_validate_json((tmp_path / "room.json").read_text(encoding="utf-8")) == room
