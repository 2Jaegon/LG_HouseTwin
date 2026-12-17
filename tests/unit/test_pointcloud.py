"""전용 앱 포인트 클라우드로 스캔 물체 다시 재기 (worker/pointcloud.py).

합성 방: x 0~4, z 0~3 (평면 m), 벽 두께 0.1(가운데 줄이 x=0·4, z=0·3), 천장 2.4.
점은 폰이 보는 면만 2 cm 간격으로 찍는다 (뒷면·벽에 붙은 면은 없음).
"""
from __future__ import annotations

import math
import struct

import numpy as np
import pytest

from core.models import BBox, RoomObject, ScannedDims, Wall
from worker import pointcloud as pc

STEP = 0.02
CEIL = 2.4


def walls():
    def w(i, s, e):
        return Wall(wall_id=f"w{i}", start=s, end=e, thickness_m=0.1, scanned=ScannedDims(length_m=4.0, height_m=CEIL))
    return [w(1, (0, 0), (4, 0)), w(2, (4, 0), (4, 3)), w(3, (4, 3), (0, 3)), w(4, (0, 3), (0, 0))]


def rect(a0, a1, b0, b1, fn):
    """두 축 범위를 2 cm 격자로 채운 점들. fn(a, b) → (x, y, z) 배열"""
    a, b = np.meshgrid(np.arange(a0, a1 + 1e-9, STEP), np.arange(b0, b1 + 1e-9, STEP))
    return np.stack(fn(a.ravel(), b.ravel()), axis=1)


def room_points():
    """바닥·천장·네 벽 안쪽 면"""
    return np.concatenate([
        rect(0.05, 3.95, 0.05, 2.95, lambda x, z: (x, np.zeros_like(x), z)),
        rect(0.05, 3.95, 0.05, 2.95, lambda x, z: (x, np.full_like(x, CEIL), z)),
        rect(0.05, 3.95, 0.0, CEIL, lambda x, y: (x, y, np.full_like(x, 0.05))),
        rect(0.05, 3.95, 0.0, CEIL, lambda x, y: (x, y, np.full_like(x, 2.95))),
        rect(0.05, 2.95, 0.0, CEIL, lambda z, y: (np.full_like(z, 0.05), y, z)),
        rect(0.05, 2.95, 0.0, CEIL, lambda z, y: (np.full_like(z, 3.95), y, z)),
    ])


def box_points(x0, x1, y0, y1, z0, z1, top=True, sides=True):
    """벽 z=0 앞에 선 장: 앞면(z1)은 늘, 윗면·옆면은 보일 때만"""
    parts = [rect(x0, x1, y0, y1, lambda x, y: (x, y, np.full_like(x, z1)))]
    if top:
        parts.append(rect(x0, x1, z0, z1, lambda x, z: (x, np.full_like(x, y1), z)))
    if sides:
        parts += [rect(z0, z1, y0, y1, lambda z, y: (np.full_like(z, x0), y, z)),
                  rect(z0, z1, y0, y1, lambda z, y: (np.full_like(z, x1), y, z))]
    return np.concatenate(parts)


def obj(oid, cat, x, w, h, d, z_front, y0=0.0):
    """앞이 +z(yaw 0)인 스캔 물체. RoomPlan이 잡은 상자"""
    return RoomObject(object_id=oid, category=cat, bbox_m=BBox(w=w, h=h, d=d),
                      position=(x, y0 + h / 2, z_front - d / 2), yaw_rad=0.0)


def measure(objs, pts):
    out, deep = pc.measure_objects(objs, pts.astype(np.float32), walls(), floor=0.0, ceiling=CEIL)
    return {o.object_id: o for o in out}, deep


# ---------- PLY ----------
def roomscan_ply(points: np.ndarray) -> bytes:
    """RoomScan PointCloudPLY 형식: float x y z · uchar r g b label (16바이트)"""
    head = ("ply\nformat binary_little_endian 1.0\ncomment RoomScan\n"
            f"element vertex {len(points)}\n"
            "property float x\nproperty float y\nproperty float z\n"
            "property uchar red\nproperty uchar green\nproperty uchar blue\nproperty uchar label\nend_header\n")
    body = b"".join(struct.pack("<fffBBBB", *p, 10, 20, 30, 3) for p in points)
    return head.encode() + body


def test_read_ply_roomscan_format():
    pts = np.array([[1.0, 2.0, 3.0], [-0.5, 0.25, 4.0]], dtype=np.float32)
    got = pc.read_ply(roomscan_ply(pts))
    assert got.shape == (2, 3) and got.dtype == np.float32
    assert np.allclose(got, pts)


def test_read_ply_other_property_order():
    head = ("ply\nformat binary_little_endian 1.0\nelement vertex 1\n"
            "property uchar red\nproperty double z\nproperty float x\nproperty float y\nend_header\n").encode()
    got = pc.read_ply(head + struct.pack("<Bdff", 7, 3.5, 1.0, 2.0))
    assert np.allclose(got, [[1.0, 2.0, 3.5]])


def test_read_ply_truncated_is_error():
    data = roomscan_ply(np.zeros((3, 3), dtype=np.float32))
    with pytest.raises(ValueError):
        pc.read_ply(data[:-5])


def test_read_ply_not_ply_is_error():
    with pytest.raises(ValueError):
        pc.read_ply(b"hello")


# ---------- 바닥·천장, 정렬 ----------
def test_levels_from_points():
    pts = room_points() + np.array([0, 0.03, 0])  # 벽 아랫변보다 3 cm 위가 실제 바닥
    floor, ceil = pc.levels(pts, wall_floor=0.0, wall_top=CEIL)
    assert floor == pytest.approx(0.03, abs=0.015)
    assert ceil == pytest.approx(CEIL + 0.03, abs=0.015)


def test_aligned_room_points():
    assert pc.aligned(room_points(), walls())


def test_shifted_points_not_aligned():
    assert not pc.aligned(room_points() + np.array([0.25, 0, 0.25]), walls())


# ---------- 물체 다시 재기 ----------
def test_tall_cabinet_height_from_front_face():
    """RoomPlan이 0.9 m로 잡은 키큰장(실제 2.1 m): 앞면이 2.1 m까지 이어지면 높이 2.1. 윗면은 눈높이 위라 안 보임"""
    pts = np.concatenate([room_points(), box_points(1.0, 2.2, 0.0, 2.1, 0.05, 0.65, top=False)])
    got, _ = measure([obj("o1", "storage", 1.6, 1.2, 0.9, 0.6, 0.65)], pts)
    o = got["o1"]
    assert o.bbox_m.h == pytest.approx(2.1, abs=0.04)
    assert o.position[1] - o.bbox_m.h / 2 == pytest.approx(0.0, abs=0.01)  # 바닥에 선 장
    assert o.bbox_m.w == pytest.approx(1.2, abs=0.04)
    assert o.position[2] + o.bbox_m.d / 2 == pytest.approx(0.65, abs=0.03)  # 앞면 그대로


def test_width_corrected_from_front_face():
    """RoomPlan이 0.9 m로 좁게 잡은 1.5 m 장"""
    pts = np.concatenate([room_points(), box_points(1.0, 2.5, 0.0, 0.85, 0.05, 0.65)])
    got, _ = measure([obj("o1", "storage", 1.6, 0.9, 0.85, 0.6, 0.65)], pts)
    assert got["o1"].bbox_m.w == pytest.approx(1.5, abs=0.04)
    assert got["o1"].position[0] == pytest.approx(1.75, abs=0.03)


def test_depth_from_top_surface_reaches_wall():
    """윗면이 보이는 하부장: RoomPlan 깊이 0.45(뒤 0.2)를 벽(안쪽 면 0.05)까지 0.6으로"""
    pts = np.concatenate([room_points(), box_points(1.0, 2.2, 0.0, 0.85, 0.05, 0.65)])
    got, deep = measure([obj("o1", "storage", 1.6, 1.2, 0.85, 0.45, 0.65)], pts)
    o = got["o1"]
    assert o.bbox_m.d == pytest.approx(0.6, abs=0.03)
    assert o.position[2] - o.bbox_m.d / 2 == pytest.approx(0.05, abs=0.02)
    assert "o1" in deep


def test_rice_cooker_on_counter_not_height():
    """하부장 위 밥솥은 장 높이에 넣지 않는다"""
    pts = np.concatenate([room_points(), box_points(0.5, 2.3, 0.0, 0.85, 0.05, 0.65),
                          box_points(1.0, 1.3, 0.85, 1.15, 0.2, 0.5)])
    got, _ = measure([obj("o1", "storage", 1.4, 1.8, 0.85, 0.6, 0.65)], pts)
    assert got["o1"].bbox_m.h == pytest.approx(0.85, abs=0.03)


def test_upper_cabinet_not_joined_to_base():
    """하부장 위로 떨어져 달린 상부장은 하부장 높이에 붙지 않는다"""
    pts = np.concatenate([room_points(), box_points(0.5, 2.3, 0.0, 0.85, 0.05, 0.65),
                          box_points(0.5, 2.3, 1.5, 2.2, 0.05, 0.4, top=False)])
    got, _ = measure([obj("o1", "storage", 1.4, 1.8, 0.85, 0.6, 0.65)], pts)
    assert got["o1"].bbox_m.h == pytest.approx(0.85, abs=0.03)


def test_neighbour_object_points_not_taken():
    """옆에 붙은 냉장고(따로 잡힌 물체)의 점은 장 폭에 넣지 않는다"""
    pts = np.concatenate([room_points(), box_points(0.5, 1.7, 0.0, 0.85, 0.05, 0.65),
                          box_points(1.7, 2.6, 0.0, 1.8, 0.05, 0.75, top=False)])
    got, _ = measure([obj("o1", "storage", 1.1, 1.2, 0.85, 0.6, 0.65),
                      obj("o2", "refrigerator", 2.15, 0.9, 1.8, 0.7, 0.75)], pts)
    assert got["o1"].bbox_m.w == pytest.approx(1.2, abs=0.04)


def test_few_points_keeps_scan_box():
    pts = room_points()
    o = obj("o1", "storage", 1.6, 1.2, 0.9, 0.6, 0.65)
    got, deep = measure([o], pts)
    assert got["o1"] == o and not deep


def test_soft_furniture_untouched():
    """소파·의자처럼 상자가 아닌 가구는 다시 재지 않는다"""
    pts = np.concatenate([room_points(), box_points(1.0, 3.0, 0.0, 0.8, 1.5, 2.4)])
    o = obj("o1", "sofa", 2.0, 1.6, 0.6, 0.9, 2.4)
    got, _ = measure([o], pts)
    assert got["o1"] == o


def test_turned_cabinet_on_side_wall():
    """옆 벽(x=0)에 선 하부장(앞이 +x, yaw -90°)도 같은 규칙: 깊이 0.45 → 벽까지 0.6, 폭 1.2"""
    pts = np.concatenate([room_points(),
                          rect(1.0, 2.2, 0.0, 0.85, lambda z, y: (np.full_like(z, 0.65), y, z)),
                          rect(1.0, 2.2, 0.05, 0.65, lambda z, x: (x, np.full_like(z, 0.85), z))])
    o = RoomObject(object_id="o1", category="storage", bbox_m=BBox(w=1.0, h=0.85, d=0.45),
                   position=(0.65 - 0.225, 0.425, 1.6), yaw_rad=-math.pi / 2)
    got, deep = measure([o], pts)
    g = got["o1"]
    assert g.bbox_m.w == pytest.approx(1.2, abs=0.04) and g.bbox_m.d == pytest.approx(0.6, abs=0.03)
    assert g.position[0] == pytest.approx(0.35, abs=0.02) and g.position[2] == pytest.approx(1.6, abs=0.02)
    assert "o1" in deep


# ---------- 앱이 나눈 물체 층 (objects.json) ----------
def layered(oid, source, cat, layer, center, dims, yaw=0.0, by="rule"):
    c, s = math.cos(yaw), math.sin(yaw)
    # RoomScan simd_float4x4 열 우선: 열0 = 로컬 x, 열3 = 자리 (y축 회전)
    t = [c, 0, -s, 0, 0, 1, 0, 0, s, 0, c, 0, *center, 1]
    return {"id": oid, "source": source, "category": cat, "confidence": "", "layer": layer, "decidedBy": by,
            "reason": "", "transform": t, "dimensions": list(dims)}


def layer_file(*items, floor=-1.2):
    return {"formatVersion": 1, "rulesVersion": 2, "units": "m", "floorHeight": floor,
            "objects": [i for i in items if i["layer"] != "temporary"],
            "temporary": [i for i in items if i["layer"] == "temporary"]}


FLOOR_Y = -1.2  # ARSession 월드에서 바닥 높이 (변환기 floor_y)


def test_temporary_roomplan_object_dropped():
    """앱이 임시 물체(박스를 잘못 본 낮은 의자)로 나눈 RoomPlan 물체는 집에 넣지 않는다"""
    chair = obj("o1", "chair", 2.0, 0.5, 0.5, 0.5, 2.0)
    cab = obj("o2", "storage", 1.0, 1.2, 0.85, 0.6, 0.65)
    lf = layer_file(layered("roomplan:A", "roomPlan", "chair", "temporary", (2.0, FLOOR_Y + 0.25, 1.75), (0.5, 0.5, 0.5)),
                    layered("roomplan:B", "roomPlan", "storage", "fixed", (1.0, FLOOR_Y + 0.425, 0.35), (1.2, 0.85, 0.6)))
    out = pc.apply_layers([chair, cab], lf, FLOOR_Y)
    assert [o.object_id for o in out] == ["o2"]


def test_lidar_blob_added_as_object():
    """RoomPlan이 못 잡은 LiDAR 덩어리(가구·가전·확인 필요)는 '기타 물건'으로 더한다. 임시 물체 덩어리는 뺀다"""
    cab = obj("o1", "storage", 1.0, 1.2, 0.85, 0.6, 0.65)
    lf = layer_file(layered("lidar:1", "lidar", "unclassified", "review", (3.0, FLOOR_Y + 0.6, 2.0), (0.8, 1.2, 0.5)),
                    layered("lidar:2", "lidar", "unclassified", "temporary", (2.0, FLOOR_Y + 0.2, 2.0), (0.4, 0.4, 0.4)))
    out = pc.apply_layers([cab], lf, FLOOR_Y)
    assert len(out) == 2
    blob = out[1]
    assert blob.category == "unclassified" and blob.object_id == "o2"
    assert blob.position == pytest.approx((3.0, 0.6, 2.0))
    assert (blob.bbox_m.w, blob.bbox_m.h, blob.bbox_m.d) == pytest.approx((0.8, 1.2, 0.5))


def test_lidar_blob_inside_known_object_skipped():
    """이미 있는 장 안에 든 덩어리(같은 것을 두 번 본 것)와 손바닥보다 작은 조각은 더하지 않는다"""
    cab = obj("o1", "storage", 1.0, 1.2, 0.85, 0.6, 0.65)
    lf = layer_file(layered("lidar:1", "lidar", "unclassified", "review", (1.0, FLOOR_Y + 0.5, 0.4), (0.6, 0.6, 0.4)),
                    layered("lidar:2", "lidar", "unclassified", "review", (3.0, FLOOR_Y + 1.0, 2.0), (0.1, 0.1, 0.1)))
    assert [o.object_id for o in pc.apply_layers([cab], lf, FLOOR_Y)] == ["o1"]


def test_user_choice_respected():
    """사람이 앱에서 '가구·가전'으로 바꾼 덩어리는 objects에 들어 있어 더해진다"""
    lf = layer_file(layered("lidar:3", "lidar", "unclassified", "fixed", (2.0, FLOOR_Y + 0.3, 2.0), (0.6, 0.6, 0.6), by="user"))
    assert len(pc.apply_layers([], lf, FLOOR_Y)) == 1
