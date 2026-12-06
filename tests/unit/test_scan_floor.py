"""스캔 바닥이 비지 않고, 틀어지지 않게 (지예 12-04: 바닥 없는 구간, 바닥 축이 비틀어짐).

- 방마다 바닥(Floor0, Floor1 …)이 따로인 스캔: 가장 넓은 바닥 하나만 깔아 나머지 방이 비었다 → 모두 깐다.
- 스캔 바닥이 있으면 벽 가운데 선을 이은 모양보다 스캔 바닥이 정답이다. 벽 끝이 조금씩 어긋난 스캔은
  가운데 선을 이으면 모서리가 비스듬히 비틀어진다 (강의실 스캔 기둥 자리 12° 비틀림).
- 살짝 돌아간 네모 방도 네모 상자(축 맞춤)로 깔지 않고 스캔 모양 그대로 깐다.
"""
import math

import pytest
from pxr import Gf, Sdf, UsdGeom, UsdUtils

from core import config
from worker.converter import convert_usdz
from worker.fixtures import DEMO_ROOM, build_stage
from worker.glb import boxes_for_room

SAMPLE = config.ROOT / "data" / "samples" / "ugscan_2026-11-18.usdz"


def _floor_prim(st, path, poly, top=0.0, t=0.16):
    m = UsdGeom.Mesh.Define(st, path)
    n = len(poly)
    pts = [Gf.Vec3f(x, top, z) for x, z in poly] + [Gf.Vec3f(x, top - t, z) for x, z in poly]
    counts, idx = [], []
    for i in range(1, n - 1):
        counts += [3, 3]
        idx += [0, i, i + 1, n, n + i + 1, n + i]
    for i in range(n):
        j = (i + 1) % n
        counts += [4]
        idx += [i, j, n + j, n + i]
    m.GetPointsAttr().Set(pts)
    m.GetFaceVertexCountsAttr().Set(counts)
    m.GetFaceVertexIndicesAttr().Set(idx)


def _scan(tmp_path, floors, boxes=DEMO_ROOM[:2]):
    usdc = tmp_path / "room.usdc"
    st = build_stage(usdc, boxes=boxes)
    for i, poly in enumerate(floors):
        _floor_prim(st, f"/Room/Floor_grp/Floor{i}", poly)
    st.GetRootLayer().Save()
    out = tmp_path / "room.usdz"
    assert UsdUtils.CreateNewUsdzPackage(Sdf.AssetPath(str(usdc)), str(out))
    return convert_usdz(out)


def _rot(poly, deg, c=(0.0, 0.0)):
    a = math.radians(deg)
    return [(c[0] + (x - c[0]) * math.cos(a) - (z - c[1]) * math.sin(a), c[1] + (x - c[0]) * math.sin(a) + (z - c[1]) * math.cos(a))
            for x, z in poly]


def test_every_room_floor_is_kept(tmp_path):
    living = [(0, 0), (5, 0), (5, 4), (0, 4)]
    bedroom = [(5.2, 0), (8.2, 0), (8.2, 3), (5.2, 3)]
    r = _scan(tmp_path, [living, bedroom])
    assert r.floors is not None and len(r.floors) == 2
    floor = boxes_for_room(r)[0]
    assert len(floor["outlines"]) == 2
    assert floor["size"][0] == pytest.approx(8.2) and floor["size"][2] == pytest.approx(4.0)


def test_every_room_floor_reaches_the_glb(tmp_path):
    """웹은 glb 노드 extras를 읽는다: 바닥 모양 여럿이 glb까지 가야 한다"""
    import json
    import struct

    from worker.glb import room_to_glb
    r = _scan(tmp_path, [[(0, 0), (5, 0), (5, 4), (0, 4)], [(5.2, 0), (8.2, 0), (8.2, 3), (5.2, 3)]])
    b = room_to_glb(r, tmp_path / "s.glb").read_bytes()
    n = struct.unpack("<I", b[12:16])[0]
    node = next(x for x in json.loads(b[20:20 + n])["nodes"] if x["name"] == "floor")
    assert len(node["extras"]["outlines"]) == 2


def test_real_scan_floor_follows_the_scan_not_the_wall_centrelines():
    r = convert_usdz(SAMPLE)
    floor = boxes_for_room(r)[0]
    assert [c for p in floor["outline"] for c in p] == pytest.approx([c for p in r.floor for c in p], abs=1e-3)


def test_slightly_turned_square_room_is_not_laid_square(tmp_path):
    sq = _rot([(0, 0), (4, 0), (4, 3), (0, 3)], 0.6, (2, 1.5))
    r = _scan(tmp_path, [sq])
    floor = boxes_for_room(r)[0]
    assert "outline" in floor and len(floor["outline"]) == 4


def test_scan_floor_much_smaller_than_the_walls_does_not_shrink_the_house(tmp_path):
    """벽은 집 전체를 닫는데 스캔 바닥은 방 하나뿐이면 벽 모양 바닥을 쓴다 (빈 곳이 생기지 않게)"""
    r = _scan(tmp_path, [[(0, 0), (1.5, 0), (1.5, 1.5), (0, 1.5)]], boxes=DEMO_ROOM)
    floor = boxes_for_room(r)[0]
    assert "outlines" not in floor
    assert floor["size"][0] > 2.0
