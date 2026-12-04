"""스캔 바닥(Floor_grp/Floor0) 모양 → room.json floor. 벽이 다 닫히지 않은 스캔(트인 주방·거실)도 바닥이 집 모양대로 깔리게.

RoomPlan 바닥은 바닥 다각형을 아래로 두께만큼 뽑은 메시다. 윗면 테두리만 평면 좌표(m)로 옮긴다.
"""
import pytest
from pxr import Gf, Sdf, UsdGeom, UsdUtils

from core import config
from worker.converter import convert_usdz
from worker.fixtures import DEMO_ROOM, build_stage
from worker.glb import boxes_for_room

L_SHAPE = [(0, 0), (6, 0), (6, 3), (3, 3), (3, 5), (0, 5)]  # ㄱ자 바닥 (x, z)


def _with_floor(tmp_path, poly, boxes=DEMO_ROOM, top=0.0, t=0.16, **kw):
    usdc = tmp_path / "room.usdc"
    st = build_stage(usdc, boxes=boxes, **kw)
    m = UsdGeom.Mesh.Define(st, "/Room/Floor_grp/Floor0")
    n = len(poly)
    pts = [Gf.Vec3f(x, top, z) for x, z in poly] + [Gf.Vec3f(x, top - t, z) for x, z in poly]
    counts, idx = [], []
    for i in range(1, n - 1):  # 윗면·아랫면 부채꼴 세모
        counts += [3, 3]
        idx += [0, i, i + 1, n, n + i + 1, n + i]
    for i in range(n):         # 옆면
        j = (i + 1) % n
        counts += [4]
        idx += [i, j, n + j, n + i]
    m.GetPointsAttr().Set(pts)
    m.GetFaceVertexCountsAttr().Set(counts)
    m.GetFaceVertexIndicesAttr().Set(idx)
    st.GetRootLayer().Save()
    out = tmp_path / "room.usdz"
    assert UsdUtils.CreateNewUsdzPackage(Sdf.AssetPath(str(usdc)), str(out))
    return convert_usdz(out)


def _same_ring(a, b):
    a, b = [tuple(round(v, 3) for v in p) for p in a], [tuple(float(v) for v in p) for p in b]
    assert len(a) == len(b)
    k = a.index(b[0])
    rot = a[k:] + a[:k]
    assert rot == b or [rot[0]] + rot[1:][::-1] == b


def test_floor_top_outline_is_read(tmp_path):
    r = _with_floor(tmp_path, L_SHAPE)
    _same_ring(r.floor, L_SHAPE)


def test_floor_follows_units(tmp_path):
    r = _with_floor(tmp_path, [(x * 100, z * 100) for x, z in L_SHAPE], meters_per_unit=0.01, top=0.0, t=16)
    _same_ring(r.floor, L_SHAPE)


def test_no_floor_prim_means_no_floor(tmp_path):
    from worker.fixtures import build_usdz
    assert convert_usdz(build_usdz(tmp_path / "r.usdz")).floor is None


def test_real_scan_floor_is_the_eight_corner_room():
    r = convert_usdz(config.ROOT / "data" / "samples" / "ugscan_2026-11-18.usdz")
    assert len(r.floor) == 8
    assert (-5.6371, -6.9172) in [tuple(p) for p in r.floor]  # 벽 방향에 맞춰 1.846° 돌린 뒤 (원래 -5.857, -6.732)


def test_open_walls_floor_uses_the_scan_floor(tmp_path):
    # 벽 두 개만 잡힌 트인 공간: 벽으로는 바닥을 못 닫는다 → 스캔 바닥 모양을 쓴다
    r = _with_floor(tmp_path, L_SHAPE, boxes=DEMO_ROOM[:2])
    floor = boxes_for_room(r)[0]
    assert [tuple(p) for p in floor["outline"]] and len(floor["outline"]) == 6
    assert floor["size"][0] == pytest.approx(6.0) and floor["size"][2] == pytest.approx(5.0)
