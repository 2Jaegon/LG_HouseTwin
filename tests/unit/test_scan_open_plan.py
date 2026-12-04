"""거실·주방처럼 트인 집 스캔 (지예 집 스캔 12-04: 거실과 주방 사이가 트였는데 벽으로 막혀 보이고, 집이 비스듬해 마루 무늬와 벽이 어긋남).

- RoomPlan은 한 번에 스캔한 트인 공간을 구역(거실·주방·식당)으로 나누고, 구역 경계에 벽을 세워 내보내기도 한다.
  바닥 하나가 그 벽 양쪽을 다 덮고, 벽에 문이 없고, 양쪽 구역 이름이 다르면 실제로는 트인 곳이다 → 벽을 뺀다.
  문이 있거나 구역 이름이 없으면 진짜 벽일 수 있으니 그대로 둔다.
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


def _scan(tmp_path, *, turn=0.0, divider_door=False, sections=True, chair=None):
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

    walls = [(4, 0, 8, 0), (8, 2, 4, 90), (4, 4, 8, 0), (0, 2, 4, 90), (4, 2, 4, 90)]  # (x, z, 길이, 각°) 마지막이 가운데 벽
    for i, (x, z, L, a) in enumerate(walls):
        box(f"/RoomPlan/Mesh_grp/Arch_grp/Wall_{i}_grp/Wall{i}", L, 2.4, T, x, 1.2, z, a)
    if divider_door:
        box("/RoomPlan/Mesh_grp/Arch_grp/Wall_4_grp/Door0", 0.9, 2.1, T, 4, 1.05, 1.0, 90)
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


def test_wall_between_named_areas_of_one_floor_is_open(tmp_path):
    r = _scan(tmp_path)
    assert sorted(round(_len(w), 2) for w in r.walls) == [4.0, 4.0, 8.0, 8.0]


def test_wall_with_a_door_between_areas_stays(tmp_path):
    r = _scan(tmp_path, divider_door=True)
    assert len(r.walls) == 5
    assert [o.type for o in r.openings] == ["door"]


def test_wall_without_area_names_stays(tmp_path):
    """구역 이름이 없으면 트인 곳인지 알 수 없다: 그대로 둔다"""
    assert len(_scan(tmp_path, sections=False).walls) == 5


def test_turned_scan_is_squared_up(tmp_path):
    r = _scan(tmp_path, turn=11.7, divider_door=True, chair=(2, 0.4, 1, 30))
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
