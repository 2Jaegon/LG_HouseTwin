"""스캔 + 도면: 스캔이 잰 보는 도면과 합쳐도 남는다 (우리 집 거실·주방 사이, 12-08).

스캔한 방(주방)의 벽 하나가 끝에서 2.5 m 트여 있고 그 위로 40 cm 윗벽(보)이 있다. 도면은 그 자리에 벽을 1.7 m만 그렸다.
합친 집: 벽은 도면대로(통로 위에 벽 없음), 보는 스캔이 잰 높이·두께로 도면 통로 위 천장 밑에. 도면을 빼면 보도 같이 빠지고 스캔 벽으로 돌아간다.
"""
import math

import pytest
from pxr import Gf, Sdf, Usd, UsdGeom, UsdUtils

from core.service import Service
from worker.plan_room import PlanOpening, PlanRead, PlanWall

T = 0.16
H = 2.5
HOLE = (-0.5, 2.0, -H / 2, 0.85)   # 벽 로컬 x -0.5 ~ 2.0(벽 끝), 바닥부터 2.1 m: 평면에서 y 1.5 ~ 4.0


def _scan_with_passage(tmp_path):
    """RoomPlan 4 × 4 m 방 (안쪽 면 0 ~ 4). 오른쪽 벽(x = 4)은 구멍을 비운 판: 통로 위로 40 cm가 남는다"""
    usdc = tmp_path / "rp.usdc"
    st = Usd.Stage.CreateNew(str(usdc))
    UsdGeom.SetStageUpAxis(st, UsdGeom.Tokens.y)
    UsdGeom.SetStageMetersPerUnit(st, 1.0)
    for i, (x, z, yaw) in enumerate([(2, 0, 0), (4, 2, 270), (2, 4, 180), (0, 2, 90)]):
        hole = HOLE if i == 1 else None
        xs = sorted({-2.0, 2.0, *(hole[:2] if hole else ())})
        ys = sorted({-H / 2, H / 2, *(hole[2:] if hole else ())})
        pts, counts, idx = [], [], []
        for a, b in zip(xs, xs[1:]):
            for c, d in zip(ys, ys[1:]):
                if hole and hole[0] < (a + b) / 2 < hole[1] and hole[2] < (c + d) / 2 < hole[3]:
                    continue
                for zz in (0.0, -T):
                    n = len(pts)
                    pts += [Gf.Vec3f(a, c, zz), Gf.Vec3f(b, c, zz), Gf.Vec3f(b, d, zz), Gf.Vec3f(a, d, zz)]
                    counts.append(4)
                    idx += [n, n + 1, n + 2, n + 3]
        m = UsdGeom.Mesh.Define(st, f"/RoomPlan/Mesh_grp/Arch_grp/Wall_{i}_grp/Wall{i}")
        m.GetPointsAttr().Set(pts)
        m.GetFaceVertexCountsAttr().Set(counts)
        m.GetFaceVertexIndicesAttr().Set(idx)
        r = Gf.Matrix4d().SetRotate(Gf.Rotation(Gf.Vec3d(0, 1, 0), yaw))
        m.AddTransformOp().Set(r * Gf.Matrix4d().SetTranslate(Gf.Vec3d(x, H / 2, z)))
    win = UsdGeom.Mesh.Define(st, "/RoomPlan/Mesh_grp/Arch_grp/Wall_3_grp/Window0")   # 왼쪽 벽 가운데 창: 방이 놓일 방향을 하나로 정한다
    win.GetPointsAttr().Set([Gf.Vec3f(px, py, pz) for px in (-0.6, 0.6) for py in (-0.5, 0.5) for pz in (-T / 2, 0.0)])
    win.GetFaceVertexCountsAttr().Set([4] * 6)
    win.GetFaceVertexIndicesAttr().Set([0, 1, 3, 2, 4, 6, 7, 5, 0, 4, 5, 1, 2, 3, 7, 6, 0, 2, 6, 4, 1, 5, 7, 3])
    win.AddTransformOp().Set(Gf.Matrix4d().SetRotate(Gf.Rotation(Gf.Vec3d(0, 1, 0), 90)) * Gf.Matrix4d().SetTranslate(Gf.Vec3d(0, 1.5, 2)))
    st.GetRootLayer().Save()
    out = tmp_path / "rp.usdz"
    assert UsdUtils.CreateNewUsdzPackage(Sdf.AssetPath(str(usdc)), str(out))
    return out.read_bytes()


def _plan_with_half_a_partition():
    """집 도면 (mm): 왼쪽 방 안쪽 면이 스캔과 같은 0 ~ 4 m. 가운데 칸막이(0.1 m)는 아래 1.7 m만 있고 그 위는 통로"""
    lines = [((-100, -100), (7100, -100), True), ((7100, -100), (7100, 4100), True), ((7100, 4100), (-100, 4100), True),
             ((-100, 4100), (-100, -100), True), ((4050, -100), (4050, 1700), False)]
    return PlanRead(readable=True, scale_from="dimensions", openings=[PlanOpening(type="window", wall=3, offset_mm=1500, width_mm=1200)],
                    walls=[PlanWall(x1=a[0], y1=a[1], x2=b[0], y2=b[1], exterior=e) for a, b, e in lines])


@pytest.fixture()
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("USE_BLENDER", "0")
    svc = Service(storage=tmp_path / "store")
    svc.plan_reader = lambda data, content_type, name: _plan_with_half_a_partition()
    pid = svc.create_project_from_usdz(_scan_with_passage(tmp_path), "room.usdz")["project_id"]
    scan = svc._load_room(pid)
    svc.set_floorplan(pid, b"\x89PNG\r\n\x1a\n" + b"0" * 64, "도면.png")
    fp = svc.apply_floorplan(pid)["floorplan"]
    return svc, pid, scan, fp


def test_scan_only_home_has_the_wall_with_its_passage_and_no_beam(home):
    _, _, scan, _ = home
    op, = [o for o in scan.openings if o.type == "opening"]
    w = scan.wall(op.wall_id)
    assert scan.beams is None
    assert op.type == "opening" and (op.width_m, op.height_m) == pytest.approx((2.5, 2.1), abs=0.005)
    assert w.scanned.height_m == pytest.approx(H, abs=0.005)   # 통로 위 40 cm는 그 벽의 윗벽으로 그려진다


def test_merged_home_keeps_the_scanned_beam_over_the_plan_passage(home):
    svc, pid, scan, fp = home
    assert fp["place"]["found"]
    room = svc._load_room(pid)
    beam, = room.beams
    assert (beam.bottom_m, beam.top_m) == pytest.approx((2.1, H), abs=0.005)   # 스캔이 잰 통로 윗선 ~ 천장
    assert beam.thickness_m == pytest.approx(T, abs=0.001)
    partition = min((w for w in room.walls if math.dist(w.start, w.end) < 2.5), key=lambda w: math.dist(w.start, w.end))
    assert abs(beam.start[0] - beam.end[0]) < 0.01 and abs(beam.start[0] - partition.start[0]) < 0.01   # 도면 칸막이와 한 줄
    assert math.dist(beam.start, beam.end) == pytest.approx(2.3, abs=0.02)     # 도면 통로: 칸막이 끝(1.7)에서 바깥벽 안쪽 면(4.0)까지
    # 벽은 도면이 정한다: 보 밑에는 벽이 없다 (지나다닐 수 있다)
    mx, my = (beam.start[0] + beam.end[0]) / 2, (beam.start[1] + beam.end[1]) / 2
    for w in room.walls:
        (ax, ay), (bx, by) = w.start, w.end
        L = math.dist(w.start, w.end)
        t = ((mx - ax) * (bx - ax) + (my - ay) * (by - ay)) / L
        d = abs((mx - ax) * -(by - ay) + (my - ay) * (bx - ax)) / L
        assert not (0 <= t <= L and d < 0.3), w
    assert not any(o.type == "opening" for o in room.openings)   # 도면에 벽이 없는 자리라 벽에 낼 트인 곳도 없다


def test_taking_the_plan_away_brings_back_the_scanned_wall_without_a_beam(home):
    svc, pid, scan, _ = home
    svc.clear_floorplan(pid)
    room = svc._load_room(pid)
    assert room.beams is None
    assert [w.wall_id for w in room.walls] == [w.wall_id for w in scan.walls] and len(room.openings) == 2
