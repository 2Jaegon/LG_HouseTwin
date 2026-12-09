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


def _scan(tmp_path, *, turn=0.0, divider_door=False, divider_holes=(), sections=True, chair=None, stub=None, front_door=None, divider_len=4.0):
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

    walls = [(4, 0, 8, 0), (8, 2, 4, 90), (4, 4, 8, 0), (0, 2, 4, 90), (4, 2, divider_len, 90)]  # (x, z, 길이, 각°) 마지막이 가운데 벽
    for i, (x, z, L, a) in enumerate(walls):
        holes = divider_holes if i == 4 else ()
        wall(f"/RoomPlan/Mesh_grp/Arch_grp/Wall_{i}_grp/Wall{i}", L, 2.4, x, z, a, holes)
    if front_door:  # 아래 벽(z = 0) 주방 쪽 가운데(x = 6)에 RoomPlan 문 요소 (폭 m)
        box("/RoomPlan/Mesh_grp/Arch_grp/Wall_0_grp/Door0", front_door, 2.28, T / 2, 6, 1.14, 0.0, 0)
    if stub:  # 두 벽 면이 조금 어긋난 이음매에 RoomPlan이 넣는 아주 짧은 벽 (우리 집 스캔 Wall9: 길이 2 cm, 두께 16 cm)
        wall("/RoomPlan/Mesh_grp/Arch_grp/Wall_5_grp/Wall5", *stub)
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


def test_wall_shorter_than_its_thickness_keeps_the_scanned_direction(tmp_path):
    """벽 방향은 RoomPlan 행렬의 로컬 x다. 길이(2 cm)가 두께(16 cm)보다 짧아도 길이·두께를 바꿔 90° 눕히지 않는다"""
    room = _scan(tmp_path, stub=(0.02, 2.4, 6.0, 0.0, 90))  # 아래 벽(x 방향) 위 x = 6에 z 방향 2 cm 벽
    w = min(room.walls, key=_len)
    assert _len(w) == pytest.approx(0.02, abs=0.005)
    assert w.thickness_m == pytest.approx(T, abs=0.005)
    assert abs(w.end[0] - w.start[0]) < 0.005  # z 방향 (평면 y)



def test_door_wider_than_a_double_door_is_a_glass_door(tmp_path):
    """RoomPlan이 문으로 준 4.9 m 자리(우리 집 거실 베란다 쪽)는 문짝 하나로 세우면 4.9 m 문이 된다.
    양개문(2.4 m)보다 넓으면 도면 읽기와 같이 바닥까지 내려오는 유리문(창, 문턱 0)으로 둔다"""
    room = _scan(tmp_path, front_door=3.0)
    o, = [o for o in room.openings if o.wall_id == "w1"]
    assert o.type == "window" and o.sill_m == pytest.approx(0.0, abs=0.01)
    assert o.width_m == pytest.approx(3.0, abs=0.01) and o.height_m == pytest.approx(2.28, abs=0.01)


def test_ordinary_scanned_door_stays_a_door(tmp_path):
    room = _scan(tmp_path, front_door=1.56)
    o, = [o for o in room.openings if o.wall_id == "w1"]
    assert o.type == "door" and o.width_m == pytest.approx(1.56, abs=0.01)


def test_scanned_door_wider_than_one_leaf_opens_both_ways(tmp_path):
    """1.56 m 문(우리 집 스캔 Door0)을 문짝 하나로 세우면 1.56 m 큰 문 하나가 된다.
    한 짝 문(도면 읽기 plan_doors.DOOR_MM 1.3 m)보다 넓으면 양개문(경첩 양쪽)으로 둔다"""
    o, = [o for o in _scan(tmp_path, front_door=1.56).openings if o.wall_id == "w1"]
    assert o.type == "door" and o.hinge == "both"


def test_scanned_single_door_keeps_hinge_unknown(tmp_path):
    o, = [o for o in _scan(tmp_path, front_door=0.9).openings if o.wall_id == "w1"]
    assert o.type == "door" and o.hinge is None


def test_arched_hole_in_scanned_wall_becomes_an_opening(tmp_path):
    """구멍 윗부분이 호(아치)를 그려 세로 칸마다 윗높이가 조금씩 달라도 막힌 벽이 아니라 하나의 트인 곳으로 읽는다"""
    slices = []
    n = 12
    x0, x1 = -0.9, 0.9
    for i in range(n):
        xa, xb = x0 + (x1 - x0) * i / n, x0 + (x1 - x0) * (i + 1) / n
        xm = (xa + xb) / 2
        # 호: 양 끝 1.65 m(y=0.45)에서 한가운데 2.15 m(y=0.95)로 둥글게 올라간다 (칸 폭 0.15 m < HOLE_MIN_M 0.3 m)
        top = 0.45 + 0.50 * math.sqrt(max(0.0, 1.0 - (xm / 0.9) ** 2))
        slices.append((round(xa, 4), round(xb, 4), -1.2, round(top, 4)))
    r = _scan(tmp_path, divider_holes=slices)
    op, = r.openings
    assert op.type == "opening"
    assert op.width_m == pytest.approx(1.8, abs=0.03)
    assert op.sill_m == pytest.approx(0.0, abs=0.01)
    assert op.height_m == pytest.approx(2.15, abs=0.03)


def test_convert_usdz_opens_non_ascii_korean_path(tmp_path, monkeypatch):
    """Windows에서 '문서' 같은 한글 폴더 아래 USDZ도 상대·절대 경로 모두 오류 없이 연다"""
    _scan(tmp_path)
    ko_dir = tmp_path / "우리집_문서"
    ko_dir.mkdir()
    ko_usdz = ko_dir / "거실스캔.usdz"
    ko_usdz.write_bytes((tmp_path / "rp.usdz").read_bytes())
    monkeypatch.chdir(ko_dir)
    assert len(convert_usdz("거실스캔.usdz").walls) == 5
    assert len(convert_usdz(ko_usdz).walls) == 5


def test_passage_at_the_end_of_a_scanned_wall_keeps_its_wall_and_the_header_above_it(tmp_path):
    """우리 집 거실·주방 사이 (12-08): 벽 한쪽 끝까지 뚫린 통로와 그 위에 남은 벽(실제 보).
    스캔만으로 만든 집은 벽을 그대로 세우고, 통로는 잰 폭·높이대로 뚫고, 그 위 윗벽은 벽 높이까지 남긴다"""
    r = _scan(tmp_path, divider_holes=[(-2.0, 0.8, -1.2, 0.92)])   # 로컬 x -2.0(벽 끝) ~ 0.8: 폭 2.8 m, 바닥부터 2.12 m
    assert len(r.walls) == 5
    op, = r.openings
    w = r.wall(op.wall_id)
    assert _len(w) == pytest.approx(4.0, abs=0.005) and w.scanned.height_m == pytest.approx(2.4, abs=0.005)
    assert op.type == "opening" and op.sill_m == pytest.approx(0.0, abs=0.005)
    assert op.width_m == pytest.approx(2.8 - T, abs=0.005) and op.height_m == pytest.approx(2.12, abs=0.005)
    # 통로는 닿은 바깥벽 면까지 뚫려 있고 (벽 끝에 걸친 바깥벽 몸통 16 cm만 뺀다), 반대쪽 문설주는 스캔이 잰 자리(벽 끝에서 2.8 m) 그대로다
    ends = sorted((op.offset_m, _len(w) - op.offset_m - op.width_m))
    assert ends == pytest.approx([T, 4.0 - 2.8], abs=0.005)
    boxes = {b["name"]: b for b in boxes_for_room(r)}
    wb, ob = boxes[w.wall_id], boxes[op.opening_id]
    assert wb["size"][1] == pytest.approx(2.4, abs=0.005)            # 벽 상자는 천장까지
    top = ob["center"][1] + ob["size"][1] / 2
    assert top == pytest.approx(2.12, abs=0.005)                      # 뚫린 곳은 2.12 m까지: 그 위 28 cm가 윗벽
    assert wb["size"][1] - top == pytest.approx(0.28, abs=0.01)


def test_passage_reaching_the_end_of_a_wall_that_stops_at_the_outer_wall_face_is_not_moved(tmp_path):
    """RoomPlan 벽은 닿는 벽 면에서 끝난다 (우리 집 거실·주방 사이 벽). 벽 끝까지 뚫린 통로는 잰 그대로다:
    끝에 5 cm 벽 조각을 만들지 않고, 반대쪽 문설주도 옮기지 않는다"""
    L = 4.0 - T
    r = _scan(tmp_path, divider_len=L, divider_holes=[(-0.8, L / 2, -1.2, 0.92)])
    op, = r.openings
    w = r.wall(op.wall_id)
    assert _len(w) == pytest.approx(L, abs=0.005)
    assert op.width_m == pytest.approx(L / 2 + 0.8, abs=0.005)
    ends = sorted((op.offset_m, _len(w) - op.offset_m - op.width_m))
    assert ends == pytest.approx([0.0, L / 2 - 0.8], abs=0.005)


def test_hole_high_up_in_a_scanned_wall_is_not_a_passage(tmp_path):
    """강의실 스캔: 머리 위(바닥에서 2.07 m)에만 뚫린 벽 구멍. 걸어서 지나는 통로(opening)가 아니라 턱 있는 구멍(창)으로 둔다"""
    r = _scan(tmp_path, divider_holes=[(0.2, 1.0, 0.87, 1.2)])
    op, = r.openings
    assert op.type == "window"
    assert op.sill_m == pytest.approx(2.07, abs=0.005) and op.height_m == pytest.approx(0.33, abs=0.005)
    assert op.width_m == pytest.approx(0.8, abs=0.005)


def test_scanned_object_poking_through_the_ceiling_is_cut_at_the_ceiling(tmp_path):
    """우리 집 상부장: 스캔 상자 윗면이 천장(벽 높이 2.313 m)보다 6 cm 높다. 밑면은 잰 그대로 두고 윗면만 천장에 맞춘다"""
    r = _scan(tmp_path, chair=(2.0, 2.2, 2.0, 0))   # 높이 0.8 m 상자가 바닥에서 1.8 ~ 2.6 m (천장 2.4 m)
    o, = r.objects
    assert o.position[1] - o.bbox_m.h / 2 == pytest.approx(1.8, abs=0.002)
    assert o.position[1] + o.bbox_m.h / 2 == pytest.approx(2.4, abs=0.002)
