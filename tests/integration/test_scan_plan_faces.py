"""스캔 벽 면과 도면 벽 면 (2026-12-07, 우리 집 RoomPlan 스캔 + 집도면).

room.json 벽선은 벽 두께의 가운데 줄이다 (RoomPlan 벽 상자 z = -두께 ~ 0의 가운데, 웹·Blender도 가운데 줄 ± 두께 반으로 그린다).
도면에 맞출 때는 스캔이 실제로 잰 방 쪽 면으로 견줘야 한다. 가운데 줄로 견주면 벽마다 두께 반(8 cm)씩 어긋나
'도면보다 7 ~ 31 cm 안쪽' 같은 거짓 차이가 나고, 맞춘 뒤 방이 사방으로 8 cm씩 커졌다.
"""
import math

import pytest
from pxr import Gf, Sdf, Usd, UsdGeom, UsdUtils

from core.service import Service
from worker.plan_room import PlanRead, PlanWall

T_SCAN = 0.16   # RoomPlan 벽 두께
ROOM = 4.0      # 스캔한 방 안쪽 4 × 4 m (안쪽 면이 0 ~ 4)


def _roomplan_square(tmp_path):
    """RoomPlan처럼 벽마다 행렬을 단 4 × 4 m 방. 벽 로컬 z = 0이 방 쪽 면, z < 0 쪽으로 두께"""
    usdc = tmp_path / "rp.usdc"
    st = Usd.Stage.CreateNew(str(usdc))
    UsdGeom.SetStageUpAxis(st, UsdGeom.Tokens.y)
    UsdGeom.SetStageMetersPerUnit(st, 1.0)
    for i, (x, z, yaw) in enumerate([(2, 0, 0), (4, 2, 270), (2, 4, 180), (0, 2, 90)]):
        m = UsdGeom.Mesh.Define(st, f"/RoomPlan/Mesh_grp/Arch_grp/Wall_{i}_grp/Wall{i}")
        pts = [Gf.Vec3f(px, py, pz) for px in (-2.0, 2.0) for py in (-1.25, 1.25) for pz in (-T_SCAN, 0.0)]
        m.GetPointsAttr().Set(pts)
        m.GetFaceVertexCountsAttr().Set([4] * 6)
        m.GetFaceVertexIndicesAttr().Set([0, 1, 3, 2, 4, 6, 7, 5, 0, 4, 5, 1, 2, 3, 7, 6, 0, 2, 6, 4, 1, 5, 7, 3])
        r = Gf.Matrix4d().SetRotate(Gf.Rotation(Gf.Vec3d(0, 1, 0), yaw))
        m.AddTransformOp().Set(r * Gf.Matrix4d().SetTranslate(Gf.Vec3d(x, 1.25, z)))
    st.GetRootLayer().Save()
    out = tmp_path / "rp.usdz"
    assert UsdUtils.CreateNewUsdzPackage(Sdf.AssetPath(str(usdc)), str(out))
    return out.read_bytes()


def _plan_same_as_scan():
    """스캔한 방이 왼쪽 방인 집 도면 (mm). 바깥벽 0.2 m, 가운데 칸막이 0.1 m. 왼쪽 방 안쪽 면이 스캔과 똑같이 0 ~ 4 m"""
    lines = [((-100, -100), (7100, -100), True), ((7100, -100), (7100, 4100), True), ((7100, 4100), (-100, 4100), True),
             ((-100, 4100), (-100, -100), True), ((4050, -100), (4050, 4100), False)]
    return PlanRead(readable=True, scale_from="dimensions",
                    walls=[PlanWall(x1=a[0], y1=a[1], x2=b[0], y2=b[1], exterior=e) for a, b, e in lines])


def _faces(w):
    (ax, ay), (bx, by) = w.start, w.end
    L = math.dist(w.start, w.end)
    nx, ny = -(by - ay) / L, (bx - ax) / L
    h = (w.thickness_m or 0.1) / 2
    return [((ax + nx * s, ay + ny * s), (bx + nx * s, by + ny * s)) for s in (h, -h)]


def _gap_to_nearest_face(walls, a, b):
    """스캔 면 a-b(가운데 점)에서 나란한 3D 벽 면까지 가장 가까운 거리"""
    L = math.dist(a, b)
    ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
    mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
    best = math.inf
    for w in walls:
        for (fa, fb) in _faces(w):
            fl = math.dist(fa, fb)
            fx, fy = (fb[0] - fa[0]) / fl, (fb[1] - fa[1]) / fl
            if abs(ux * fy - uy * fx) > 0.05:
                continue
            best = min(best, abs((mx - fa[0]) * -fy + (my - fa[1]) * fx))
    return best


@pytest.fixture()
def merged(tmp_path, monkeypatch):
    monkeypatch.setenv("USE_BLENDER", "0")
    svc = Service(storage=tmp_path / "store")
    svc.plan_reader = lambda data, content_type, name: _plan_same_as_scan()
    pid = svc.create_project_from_usdz(_roomplan_square(tmp_path), "room.usdz")["project_id"]
    scan = svc._load_room(pid)
    svc.set_floorplan(pid, b"\x89PNG\r\n\x1a\n" + b"0" * 64, "도면.png")
    p = svc.apply_floorplan(pid)
    return scan, svc._load_room(pid), p["floorplan"]


def test_scan_that_matches_the_plan_reports_no_moved_walls(merged):
    _, _, fp = merged
    assert fp["place"]["found"]
    assert fp["place"]["scale"] == pytest.approx(1.0, abs=0.005)  # 가운데 줄로 견주면 16 cm 큰 방을 줄이려 0.97까지 내려갔다
    assert [d for d in fp["diffs"] if d["kind"] == "moved"] == []


def test_merged_walls_keep_their_room_side_face_on_the_scanned_surface(merged):
    scan, room, _ = merged
    # 스캔 좌표에서 스캔이 잰 면 (방 안쪽 면)은 변환기 벽선에서 방 쪽으로 두께 반
    surfaces = [((0, 0), (ROOM, 0)), ((ROOM, 0), (ROOM, ROOM)), ((ROOM, ROOM), (0, ROOM)), ((0, ROOM), (0, 0))]
    ox = min(min(w.start[0], w.end[0]) for w in scan.walls) + T_SCAN / 2  # 변환기는 집을 돌리지 않는다 (네모 방)
    oy = min(min(w.start[1], w.end[1]) for w in scan.walls) + T_SCAN / 2
    for a, b in surfaces:
        a, b = (a[0] + ox, a[1] + oy), (b[0] + ox, b[1] + oy)
        assert _gap_to_nearest_face(scan.walls, a, b) < 0.005  # 스캔만으로 만든 3D는 이미 맞다
        assert _gap_to_nearest_face(room.walls, a, b) < 0.01, (a, b)
