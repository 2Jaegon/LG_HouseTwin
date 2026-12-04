"""거실·주방처럼 일부가 트인 집 스캔 (지예 집 스캔 12-04: 거실과 주방 사이 벽 일부가 트였는데 막혀 보이고, 집이 비스듬해 마루 무늬와 벽이 어긋남).

- RoomPlan 벽 메시는 바깥 상자가 아니라 구멍 뚫린 판이다. 문·창 요소가 없는 구멍도 있다 (거실·주방 사이 3.4 m × 2.1 m).
  벽은 그대로 두고, 문·창이 차지하지 않은 구멍을 트인 곳(opening)으로 읽는다.
- 스캔 좌표는 폰을 든 방향 따라 아무 각도로나 돌아가 있다. 벽 방향에 맞춰 집을 돌려 놓는다 (돌린 각도는 turned_deg).
"""
import math

import pytest
from pxr import Gf, Sdf, Usd, UsdGeom, UsdUtils

from worker.converter import convert_usdz
from worker.glb import boxes_for_room
from worker.orient import front_of

T = 0.16


def _turn(x, z, deg):
    a = math.radians(deg)
    return x * math.cos(a) - z * math.sin(a), x * math.sin(a) + z * math.cos(a)


def _scan(tmp_path, *, turn=0.0, divider_door=False, divider_holes=(), sections=True, chair=None):
    """8 × 4 m 집을 가운데 벽으로 거실(왼쪽)·주방(오른쪽)으로 나눈 RoomPlan 스캔. 바닥은 하나, 전체를 turn°만큼 돌린다"""
    usdc = tmp_path / "rp.usdc"
    st = Usd.Stage.CreateNew(str(usdc))
    UsdGeom.SetStageUpAxis(st, UsdGeom.Tokens.y)
    UsdGeom.SetStageMetersPerUnit(st, 1.0)

    def box(path, w, h, d, x, y, z, yaw_deg):
        m = UsdGeom.Mesh.Define(st, path)
        pts = [Gf.Vec3f(px, py, pz) for px in (-w / 2, w / 2) for py in (-h / 2, h / 2) for pz in (-d / 2, d / 2)]
        m.GetPointsAttr().Set(pts)
        m.GetFaceVertexCountsAttr().Set([4] * 6)
        m.GetFaceVertexIndicesAttr().Set([0, 1, 3, 2, 4, 6, 7, 5, 0, 4, 5, 1, 2, 3, 7, 6, 0, 2, 6, 4, 1, 5, 7, 3])
        tx, tz = _turn(x, z, turn)
        r = Gf.Matrix4d().SetRotate(Gf.Rotation(Gf.Vec3d(0, 1, 0), yaw_deg - turn))  # USD y축 회전은 (x, z) 평면에서 반대 방향
        m.AddTransformOp().Set(r * Gf.Matrix4d().SetTranslate(Gf.Vec3d(tx, y, tz)))
        return m

    def wall(path, L, H, x, z, yaw_deg, holes=()):
        """RoomPlan 벽처럼: 로컬 x = 벽 방향, y = 높이(가운데 0), z = 0 안쪽 면 ~ -T. 구멍 (x0, x1, y0, y1)은 판을 비운다"""
        xs = sorted({-L / 2, L / 2, *[v for h in holes for v in h[:2]]})
        ys = sorted({-H / 2, H / 2, *[v for h in holes for v in h[2:]]})
        pts, counts, idx = [], [], []
        for i in range(len(xs) - 1):
            for j in range(len(ys) - 1):
                cx, cy = (xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2
                if any(h[0] < cx < h[1] and h[2] < cy < h[3] for h in holes):
                    continue
                for zz in (0.0, -T):
                    n = len(pts)
                    pts += [Gf.Vec3f(xs[i], ys[j], zz), Gf.Vec3f(xs[i + 1], ys[j], zz),
                            Gf.Vec3f(xs[i + 1], ys[j + 1], zz), Gf.Vec3f(xs[i], ys[j + 1], zz)]
                    counts.append(4)
                    idx += [n, n + 1, n + 2, n + 3]
        m = UsdGeom.Mesh.Define(st, path)
        m.GetPointsAttr().Set(pts)
        m.GetFaceVertexCountsAttr().Set(counts)
        m.GetFaceVertexIndicesAttr().Set(idx)
        tx, tz = _turn(x, z, turn)
        r = Gf.Matrix4d().SetRotate(Gf.Rotation(Gf.Vec3d(0, 1, 0), yaw_deg - turn))
        m.AddTransformOp().Set(r * Gf.Matrix4d().SetTranslate(Gf.Vec3d(tx, H / 2, tz)))

    walls = [(4, 0, 8, 0), (8, 2, 4, 90), (4, 4, 8, 0), (0, 2, 4, 90), (4, 2, 4, 90)]  # (x, z, 길이, 각°) 마지막이 가운데 벽
    for i, (x, z, L, a) in enumerate(walls):
        holes = divider_holes if i == 4 else ()
        wall(f"/RoomPlan/Mesh_grp/Arch_grp/Wall_{i}_grp/Wall{i}", L, 2.4, x, z, a, holes)
    if divider_door:  # 가운데 벽 DOOR_HOLE 자리(로컬 x -1.45 ~ -0.55 = 평면 z 3.45 ~ 2.55)에 문 요소
        box("/RoomPlan/Mesh_grp/Arch_grp/Wall_4_grp/Door0", 0.9, 2.1, T / 2, 4, 1.05, 3.0, 90)
    floor = UsdGeom.Mesh.Define(st, "/RoomPlan/Mesh_grp/Floor_grp/Floor0")
    ring = [_turn(x, z, turn) for x, z in [(0, 0), (8, 0), (8, 4), (0, 4)]]
    floor.GetPointsAttr().Set([Gf.Vec3f(x, 0, z) for x, z in ring])
    floor.GetFaceVertexCountsAttr().Set([4])
    floor.GetFaceVertexIndicesAttr().Set([0, 1, 2, 3])
    if sections:
        for name, (x, z) in [("livingRoom0", (2, 2)), ("kitchen0", (6, 2))]:
            tx, tz = _turn(x, z, turn)
            UsdGeom.Xform.Define(st, f"/RoomPlan/Section_grp/{name}").AddTranslateOp().Set(Gf.Vec3d(tx, 0, tz))
    if chair:
        box("/RoomPlan/Mesh_grp/Object_grp/Chair_grp/Chair0", 0.5, 0.8, 0.5, *chair)
    st.GetRootLayer().Save()
    out = tmp_path / "rp.usdz"
    assert UsdUtils.CreateNewUsdzPackage(Sdf.AssetPath(str(usdc)), str(out))
    return convert_usdz(out)


def _len(w):
    return math.dist(w.start, w.end)


DOOR_HOLE = (-1.45, -0.55, -1.2, 0.9)   # 바닥부터 2.1 m (벽 높이 2.4 m, 가운데가 0)
OPEN_HOLE = (0.2, 1.8, -1.2, 0.92)     # 문 요소 없이 폭 1.6 m, 바닥부터 2.12 m, 위로 28 cm 벽이 남는다


def test_hole_without_door_in_scanned_wall_is_an_opening(tmp_path):
    """벽 일부만 트였다: 벽은 그대로 두고 구멍 자리만 트인 곳으로"""
    r = _scan(tmp_path, divider_holes=[OPEN_HOLE])
    assert len(r.walls) == 5
    op, = r.openings
    assert op.type == "opening"
    assert op.width_m == pytest.approx(1.6, abs=0.005)
    assert op.sill_m == pytest.approx(0.0, abs=0.005) and op.height_m == pytest.approx(2.12, abs=0.005)
    w = r.wall(op.wall_id)
    mid = op.offset_m + op.width_m / 2
    at = (w.start[0] + (w.end[0] - w.start[0]) * mid / _len(w), w.start[1] + (w.end[1] - w.start[1]) * mid / _len(w))
    assert at == pytest.approx((3.92, 1.0), abs=0.01)  # 로컬 x 0.2 ~ 1.8 = 평면 z 1.8 ~ 0.2 (벽 가운데 선은 x 3.92)


def test_door_hole_is_not_counted_twice(tmp_path):
    r = _scan(tmp_path, divider_door=True, divider_holes=[DOOR_HOLE, OPEN_HOLE])
    assert sorted(o.type for o in r.openings) == ["door", "opening"]


def test_solid_wall_gets_no_opening(tmp_path):
    r = _scan(tmp_path)
    assert len(r.walls) == 5 and r.openings == []


def test_turned_scan_is_squared_up(tmp_path):
    r = _scan(tmp_path, turn=11.7, divider_door=True, divider_holes=[DOOR_HOLE], chair=(2, 0.4, 1, 30))
    assert r.turned_deg == pytest.approx(-11.7, abs=0.05)
    for w in r.walls:
        a = math.degrees(math.atan2(w.end[1] - w.start[1], w.end[0] - w.start[0])) % 90
        assert min(a, 90 - a) < 0.05, w
    for p, q in zip(r.floor, r.floor[1:] + r.floor[:1]):  # 바닥 테두리도 벽과 같이 돈다
        assert min(abs(p[0] - q[0]), abs(p[1] - q[1])) < 0.01
    living = next(l for l in r.labels if l.text == "거실")
    assert living.at == pytest.approx((2, 2), abs=0.01)  # 벽과 같이 돌아 제자리
    o, = r.objects
    assert o.position[0] == pytest.approx(2, abs=0.01) and o.position[2] == pytest.approx(1, abs=0.01)
    want = (math.sin(math.radians(30)), math.cos(math.radians(30)))  # 스캔에서 본 앞쪽, 집과 같이 돈 뒤
    f = front_of(o.yaw_rad)
    assert f[0] * want[0] + f[1] * want[1] > math.cos(math.radians(1))
    door, = r.openings
    assert door.offset_m + door.width_m / 2 == pytest.approx(1.0, abs=0.01) or \
        door.offset_m + door.width_m / 2 == pytest.approx(3.0, abs=0.01)


def test_square_scan_is_left_alone(tmp_path):
    r = _scan(tmp_path)
    assert not r.turned_deg
    assert sorted(r.floor) == sorted([(0.0, 0.0), (8.0, 0.0), (8.0, 4.0), (0.0, 4.0)])


def test_open_plan_lays_one_floor(tmp_path):
    floor = boxes_for_room(_scan(tmp_path, turn=11.7))[0]
    assert floor["size"][0] == pytest.approx(8.0, abs=0.02) and floor["size"][2] == pytest.approx(4.0, abs=0.02)
