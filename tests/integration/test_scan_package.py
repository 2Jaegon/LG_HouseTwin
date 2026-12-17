"""전용 앱(RoomScan) 스캔 묶음 zip으로 집 만들기.

묶음 = room.usdz(RoomPlan 구조) + points.ply(LiDAR 점) + objects.json(앱이 나눈 물체 층) + metadata.json 등.
벽·문·창은 room.usdz 그대로, 장 크기는 점으로 다시 재고, 앱이 임시 물체로 뺀 것은 넣지 않는다.
"""
from __future__ import annotations

import io
import json
import struct
import zipfile

import numpy as np
import pytest

from core.service import Invalid, Service
from worker.fixtures import DEMO_ROOM, BoxSpec, build_usdz
from worker.runner import process_scan

H = 2.4
# DEMO_ROOM 벽·문·창 + RoomPlan이 0.9 m로 잘못 잡은 키큰장(실제 2.1 m, 벽 z=0 앞 x 1.0~2.2, z 0.05~0.65) + 낮은 의자(사실 박스)
BOXES = [*DEMO_ROOM[:6],
         BoxSpec("Object/Storage/Storage0", (1.6, 0.45, 0.35), (1.2, 0.9, 0.6), 0),
         BoxSpec("Object/Chair/Chair0", (3.0, 0.25, 2.0), (0.5, 0.5, 0.5), 0)]


def grid(a0, a1, b0, b1, fn, step=0.02):
    a, b = np.meshgrid(np.arange(a0, a1 + 1e-9, step), np.arange(b0, b1 + 1e-9, step))
    return np.stack(fn(a.ravel(), b.ravel()), axis=1)


def points() -> np.ndarray:
    """방 안쪽 면 + 키큰장 앞면(2.1 m까지). 좌표는 USDZ와 같은 세계 좌표"""
    return np.concatenate([
        grid(0.05, 5.15, 0.05, 3.55, lambda x, z: (x, np.zeros_like(x), z), 0.04),
        grid(0.05, 5.15, 0.05, 3.55, lambda x, z: (x, np.full_like(x, H), z), 0.04),
        grid(0.05, 5.15, 0.0, H, lambda x, y: (x, y, np.full_like(x, 0.05)), 0.04),
        grid(0.05, 5.15, 0.0, H, lambda x, y: (x, y, np.full_like(x, 3.55)), 0.04),
        grid(0.05, 3.55, 0.0, H, lambda z, y: (np.full_like(z, 0.05), y, z), 0.04),
        grid(0.05, 3.55, 0.0, H, lambda z, y: (np.full_like(z, 5.15), y, z), 0.04),
        grid(1.0, 2.2, 0.0, 2.1, lambda x, y: (x, y, np.full_like(x, 0.65))),
    ]).astype(np.float32)


def ply(pts: np.ndarray) -> bytes:
    head = ("ply\nformat binary_little_endian 1.0\ncomment RoomScan colored point cloud (meters, ARSession world)\n"
            f"element vertex {len(pts)}\nproperty float x\nproperty float y\nproperty float z\n"
            "property uchar red\nproperty uchar green\nproperty uchar blue\nproperty uchar label\nend_header\n")
    rec = np.zeros(len(pts), dtype=[("x", "<f4"), ("y", "<f4"), ("z", "<f4"), ("r", "u1"), ("g", "u1"), ("b", "u1"), ("l", "u1")])
    rec["x"], rec["y"], rec["z"] = pts[:, 0], pts[:, 1], pts[:, 2]
    return head.encode() + rec.tobytes()


def layer_item(oid, source, cat, layer, centre, dims):
    return {"id": oid, "source": source, "category": cat, "confidence": "", "layer": layer, "decidedBy": "rule",
            "reason": "", "transform": [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, *centre, 1], "dimensions": list(dims)}


def package(tmp_path, junk=True, with_points=True) -> bytes:
    usdz = build_usdz(tmp_path / "room.usdz", boxes=BOXES)
    objects = {"formatVersion": 1, "rulesVersion": 2, "units": "m", "floorHeight": 0.0,
               "objects": [layer_item("roomplan:A", "roomPlan", "storage", "fixed", (1.6, 0.45, 0.35), (1.2, 0.9, 0.6)),
                           layer_item("lidar:1", "lidar", "unclassified", "review", (4.4, 0.6, 1.0), (0.8, 1.2, 0.5))],
               "temporary": [layer_item("roomplan:B", "roomPlan", "chair", "temporary", (3.0, 0.25, 2.0), (0.5, 0.5, 0.5))]}
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        d = "6F1C-SCAN/"
        z.writestr(d + "room.usdz", usdz.read_bytes())
        if with_points:
            z.writestr(d + "points.ply", ply(points()))
        z.writestr(d + "objects.json", json.dumps(objects))
        z.writestr(d + "metadata.json", json.dumps({"outcome": "complete", "pointCount": 1}))
        z.writestr(d + "structure.json", "[]")
        z.writestr(d + "room.json", "{}")  # RoomPlan CapturedRoom 원본: 우리 room.json을 덮으면 안 된다
        if junk:
            z.writestr("__MACOSX/6F1C-SCAN/._room.usdz", b"\0\5\26\7junk")
            z.writestr(d + ".DS_Store", b"junk")
    return buf.getvalue()


def objects_by_cat(room):
    out = {}
    for o in room["objects"] if isinstance(room, dict) else room.objects:
        cat = o["category"] if isinstance(o, dict) else o.category
        out.setdefault(cat, []).append(o)
    return out


def test_package_makes_home_with_measured_cabinet(tmp_path):
    s = Service(storage=tmp_path / "st")
    p = s.create_project_from_usdz(package(tmp_path), "RoomScan-6F1C.zip")
    room = s.get_room(p["project_id"])
    cats = objects_by_cat(room)
    cab = cats["storage"][0]
    assert cab.bbox_m.h == pytest.approx(2.1, abs=0.05)  # 점이 본 높이
    assert "chair" not in cats  # 앱이 박스로 뺀 의자
    assert len(cats["unclassified"]) == 1  # RoomPlan이 못 잡은 물건
    assert len(room.walls) == 4  # 벽은 room.usdz 그대로
    proj = s.get_project(p["project_id"])
    assert proj["scan"]["source"] == "roomscan_package"
    scan_dir = s.pdir(p["project_id"]) / "scan"
    assert json.loads((scan_dir / "room.json").read_text(encoding="utf-8"))["walls"]  # 우리 room.json (RoomPlan 원본에 안 덮임)
    assert (scan_dir / "points.ply").exists()


def test_package_without_points_still_drops_temporary(tmp_path):
    s = Service(storage=tmp_path / "st")
    p = s.create_project_from_usdz(package(tmp_path, junk=False, with_points=False), "scan.zip")
    cats = objects_by_cat(s.get_room(p["project_id"]))
    assert cats["storage"][0].bbox_m.h == pytest.approx(0.9, abs=0.01)
    assert "chair" not in cats


def test_zip_without_usdz_refused(tmp_path):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("points.ply", ply(points()))
    with pytest.raises(Invalid):
        Service(storage=tmp_path / "st").create_project_from_usdz(buf.getvalue(), "scan.zip")


def test_zip_with_bad_path_refused(tmp_path):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("../room.usdz", b"x")
    with pytest.raises(Invalid):
        Service(storage=tmp_path / "st").create_project_from_usdz(buf.getvalue(), "scan.zip")


def test_bare_usdz_unchanged(tmp_path):
    """맨 USDZ는 예전과 같은 room.json: 옆에 점 파일이 없으면 점을 쓰지 않는다"""
    from worker.converter import convert_usdz
    from worker.tidy import tidy_objects

    usdz = build_usdz(tmp_path / "room.usdz", boxes=BOXES)
    assert process_scan(usdz, tmp_path / "out") == tidy_objects(convert_usdz(usdz))


def test_misaligned_points_ignored(tmp_path):
    """점이 벽과 다른 좌표계면(여기선 1 m 밀림) 점을 쓰지 않고 RoomPlan 상자 그대로"""
    d = tmp_path / "scan"
    d.mkdir()
    usdz = build_usdz(d / "room.usdz", boxes=BOXES)
    (d / "points.ply").write_bytes(ply(points() + np.array([1.0, 0, 1.0], dtype=np.float32)))
    room = process_scan(usdz, d)
    assert objects_by_cat(room)["storage"][0].bbox_m.h == pytest.approx(0.9, abs=0.01)
