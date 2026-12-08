"""스캔 원본과 room.json을 mm 단위로 대조 (실제 UGScan 강의실 스캔).

RoomPlan 내보내기는 요소마다 자기 변환 행렬(xformOp:transform)과 로컬 상자를 갖는다.
- 벽: 로컬 x = 벽 방향, z = 0이 방 안쪽 면, z < 0 쪽으로 두께
- 문·창: 로컬 x = 폭, y = 높이
- 가구: 로컬 x = 폭, z = 깊이, +z가 앞
정답은 이 행렬과 로컬 상자에서 바로 계산하고, 변환기 결과가 10 mm·1° 안인지 본다.
"""
import math

import numpy as np
import pytest
from pxr import Gf, Sdf, Usd, UsdGeom, UsdUtils

from core import config
from worker.converter import classify, convert_usdz
from worker.orient import front_of

SAMPLE = config.ROOT / "data" / "samples" / "ugscan_2026-11-18.usdz"
TOL_M = 0.01
TOL_DEG = 1.0


def _truth(path):
    st = Usd.Stage.Open(str(path))
    out = []
    for p in st.Traverse():
        c = classify(p.GetName())
        if not p.IsA(UsdGeom.Mesh) or not c or c[0] == "skip":
            continue
        pts = np.array(UsdGeom.Mesh(p).GetPointsAttr().Get(), dtype=float)
        lo, hi = pts.min(0), pts.max(0)
        M = np.array(UsdGeom.Mesh(p).ComputeLocalToWorldTransform(0))
        world = np.c_[pts, np.ones(len(pts))] @ M
        ax, az = M[0, :3] / np.linalg.norm(M[0, :3]), M[2, :3] / np.linalg.norm(M[2, :3])
        out.append({"name": p.GetName(), "kind": c[0], "cat": c[1], "center": (np.append((lo + hi) / 2, 1) @ M)[:3],
                    "ax": ax[[0, 2]], "az": az[[0, 2]], "size": (hi - lo) * [np.linalg.norm(M[i, :3]) for i in range(3)],
                    "ymin": world[:, 1].min(), "ymax": world[:, 1].max()})
    return out


def _turned(truth, deg):
    """변환기는 집을 벽 방향에 맞춰 돌린다 (room.turned_deg): 정답도 같은 만큼 돌려 놓고 잰다"""
    a = math.radians(deg or 0.0)
    R = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
    for t in truth:
        t["center"] = t["center"].copy()
        t["center"][[0, 2]] = R @ t["center"][[0, 2]]
        t["ax"], t["az"] = R @ t["ax"], R @ t["az"]
    return truth


@pytest.fixture(scope="module")
def pair():
    room = convert_usdz(SAMPLE)
    return _turned(_truth(SAMPLE), room.turned_deg), room


def _floor(truth):
    return min(t["ymin"] for t in truth if t["kind"] == "wall")


def test_walls_match_scan(pair):
    truth, room = pair
    walls = [t for t in truth if t["kind"] == "wall"]
    assert len(walls) == len(room.walls)
    # 높이만은 잰 값 그대로가 아니다: 천장까지 선 벽(최대 높이에서 0.3 m 안)은 스캔 최대 높이로 (지예 2026-12-08, worker/ceiling.py)
    top = max(t["ymax"] for t in walls) - _floor(truth)
    for t, w in zip(walls, room.walls):
        c, a, L = t["center"][[0, 2]], t["ax"], t["size"][0]
        ends = {tuple(c - a * L / 2), tuple(c + a * L / 2)}
        got = (np.array(w.start), np.array(w.end))
        err = min(max(np.linalg.norm(got[0] - s), np.linalg.norm(got[1] - e)) for s, e in (ends, reversed(list(ends))))
        assert err < TOL_M, (t["name"], err)
        assert abs(w.thickness_m - t["size"][2]) < TOL_M
        h = t["ymax"] - _floor(truth)
        assert abs(w.scanned.height_m - (top if h >= top - 0.3 else h)) < TOL_M


def test_openings_stay_where_scanned(pair):
    """문·창은 스캔 자리 그대로 (벽 따라 잰 가운데, 폭·높이·문턱 10 mm 안)"""
    truth, room = pair
    walls = {w.wall_id: w for w in room.walls}
    for t in (t for t in truth if t["kind"] in ("door", "window", "opening")):
        def along(o):
            w = walls[o.wall_id]
            a, b = np.array(w.start), np.array(w.end)
            u = (b - a) / np.linalg.norm(b - a)
            return abs((t["center"][[0, 2]] - a) @ u - (o.offset_m + o.width_m / 2))  # 벽 두께 방향은 보지 않는다
        o = min((o for o in room.openings if o.type == t["kind"]), key=along)
        assert along(o) < TOL_M, (t["name"], along(o))
        assert abs(o.width_m - t["size"][0]) < TOL_M
        assert abs(o.height_m - (t["ymax"] - t["ymin"])) < TOL_M
        assert abs(o.sill_m - (t["ymin"] - _floor(truth))) < TOL_M


def test_furniture_keeps_scanned_place_size_and_front(pair):
    """가구 자리·크기·앞쪽이 스캔 그대로. RoomPlan 가구는 로컬 +z가 앞이다"""
    truth, room = pair
    floor = _floor(truth)
    for t in (t for t in truth if t["kind"] == "object"):
        o = min(room.objects, key=lambda o: np.linalg.norm(np.array(o.position)[[0, 2]] - t["center"][[0, 2]]))
        assert np.linalg.norm(np.array(o.position)[[0, 2]] - t["center"][[0, 2]]) < TOL_M
        assert abs(o.position[1] - (t["center"][1] - floor)) < TOL_M
        assert abs(o.bbox_m.w - t["size"][0]) < TOL_M, t["name"]
        assert abs(o.bbox_m.d - t["size"][2]) < TOL_M, t["name"]
        assert abs(o.bbox_m.h - t["size"][1]) < TOL_M
        f = np.array(front_of(o.yaw_rad))
        assert math.degrees(math.acos(max(-1.0, min(1.0, float(f @ t["az"]))))) < TOL_DEG, t["name"]


def _roomplan_like(tmp_path, objects):
    """RoomPlan처럼 메시마다 변환 행렬을 단 작은 스캔: 4 m 네모 방 + 가구들 (이름, 폭, 높이, 깊이, x, z, 앞쪽 각°)"""
    usdc = tmp_path / "rp.usdc"
    st = Usd.Stage.CreateNew(str(usdc))
    UsdGeom.SetStageUpAxis(st, UsdGeom.Tokens.y)
    UsdGeom.SetStageMetersPerUnit(st, 1.0)

    def box(path, w, h, d, x, y, z, yaw_deg, back=False):
        m = UsdGeom.Mesh.Define(st, path)
        z0, z1 = (-d, 0.0) if back else (-d / 2, d / 2)
        pts = [Gf.Vec3f(px, py, pz) for px in (-w / 2, w / 2) for py in (-h / 2, h / 2) for pz in (z0, z1)]
        m.GetPointsAttr().Set(pts)
        m.GetFaceVertexCountsAttr().Set([4] * 6)
        m.GetFaceVertexIndicesAttr().Set([0, 1, 3, 2, 4, 6, 7, 5, 0, 4, 5, 1, 2, 3, 7, 6, 0, 2, 6, 4, 1, 5, 7, 3])
        r = Gf.Matrix4d().SetRotate(Gf.Rotation(Gf.Vec3d(0, 1, 0), yaw_deg))
        m.AddTransformOp().Set(r * Gf.Matrix4d().SetTranslate(Gf.Vec3d(x, y, z)))

    # 벽: 안쪽 면이 방 쪽을 보게 (로컬 +z = 방 안)
    for i, (x, z, yaw) in enumerate([(2, 0, 0), (4, 2, 270), (2, 4, 180), (0, 2, 90)]):
        box(f"/RoomPlan/Mesh_grp/Arch_grp/Wall_{i}_grp/Wall{i}", 4.0, 2.5, 0.16, x, 1.25, z, yaw, back=True)
    for name, w, h, d, x, z, yaw in objects:
        box(f"/RoomPlan/Mesh_grp/Object_grp/{name.rstrip('0123456789')}_grp/{name}", w, h, d, x, h / 2, z, yaw)
    st.GetRootLayer().Save()
    out = tmp_path / "rp.usdz"
    assert UsdUtils.CreateNewUsdzPackage(Sdf.AssetPath(str(usdc)), str(out))
    return convert_usdz(out)


def test_square_chair_keeps_its_angle(tmp_path):
    """폭과 깊이가 같은 의자도 스캔 각도 그대로 (긴 변으로 방향을 못 정하는 경우)"""
    room = _roomplan_like(tmp_path, [("Chair0", 0.5, 0.8, 0.5, 2.0, 2.0, 30.0)])
    o, = room.objects
    f = np.array(front_of(o.yaw_rad))
    want = np.array([math.sin(math.radians(30)), math.cos(math.radians(30))])
    assert f @ want > math.cos(math.radians(TOL_DEG))
    assert abs(o.bbox_m.w - 0.5) < 1e-3 and abs(o.bbox_m.d - 0.5) < 1e-3


def test_sofa_facing_wall_in_scan_is_not_flipped(tmp_path):
    """스캔이 앞쪽을 알려 주면 짐작으로 뒤집지 않는다 (벽 보고 놓인 책상 의자 등)"""
    room = _roomplan_like(tmp_path, [("Sofa0", 2.0, 0.8, 0.9, 2.0, 0.6, 180.0)])  # 앞(+z)이 벽(z=0) 쪽
    o, = room.objects
    assert front_of(o.yaw_rad)[1] < -0.99


def test_walls_remember_which_side_the_scan_measured(tmp_path):
    """RoomPlan 벽은 로컬 z = 0 면을 잰다(방 쪽). 벽선은 두께 가운데 줄이라 잰 면이 어느 쪽인지 face_side로 남긴다:
    가운데 줄 + face_side × 왼쪽 법선(-dy, dx) × 두께 반 = 스캔이 잰 면 (도면에 견줄 때 쓴다)"""
    room = _roomplan_like(tmp_path, [])   # 방 쪽 면이 0 ~ 4 m 네모
    for w in room.walls:
        (ax, ay), (bx, by) = w.start, w.end
        L = math.dist(w.start, w.end)
        k = w.face_side * w.thickness_m / 2 / L
        fx, fy = (ax + bx) / 2 - (by - ay) * k, (ay + by) / 2 + (bx - ax) * k
        assert min(abs(fx), abs(fx - 4), abs(fy), abs(fy - 4)) < 0.005, (w, fx, fy)
        assert -0.005 < fx < 4.005 and -0.005 < fy < 4.005
