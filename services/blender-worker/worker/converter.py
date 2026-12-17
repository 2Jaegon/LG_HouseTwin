"""USDZ(RoomPlan 계열) → 내부 표준 room.json (기획 §8.2). Blender 없이 usd-core(pxr)로 처리.

분류 규칙은 프림 이름 기반이며 CLASSIFY_RULES로 바꿀 수 있다.
- 이름이 규칙에 맞고 숫자를 포함한 프림(예: Wall0, Door3, Storage0)을 요소 1개로 본다.
- 이미 요소로 잡힌 프림의 자손은 건너뛴다 (지오메트리 자식 중복 방지).
- 'Walls', 'Architecture'처럼 숫자 없는 컨테이너와 '_grp'로 끝나는 그룹은 요소가 아니다.
  실제 UGScan 내보내기는 Wall_N_grp 안에 WallN·WindowK·DoorK가 함께 들어 있어서,
  그룹을 요소로 잡으면 문·창이 사라진다. 같은 그룹의 벽에 개구부를 붙인다.
- RoomPlan 가구 메시는 자기 변환 행렬(xformOp:transform)을 갖는다. 로컬 x가 폭, z가 깊이, +z가 앞이라
  자리·크기·앞쪽을 그 행렬에서 그대로 읽는다. 행렬이 없는 파일만 앞쪽을 짐작한다(orient.py).
- Section_grp(방 구역 라벨)는 가구가 아니다. 구역 이름(livingRoom0, bedroom1 …)과 가운데 점만 room.labels로 옮긴다.
구조 분석: docs/specs/usdz-analysis-2026-11-18.md
"""
from __future__ import annotations

import math
import re
from collections import Counter
from pathlib import Path

import numpy as np
from pxr import Gf, Usd, UsdGeom

from core.models import BBox, Opening, Room, RoomLabel, RoomObject, ScannedDims, Wall

from .ceiling import level_ceiling
from .pointcloud import aligned, apply_layers, levels, measure_objects
from .sidecar import alignment, attach, joined_groups, read_sidecar
from .orient import clear_side_walls, fix_wall_facing_fixtures, orient_objects, seat_on_wall
from .tidy import GAP_M, _thick, _touches, tidy_openings

CLASSIFY_RULES: list[tuple[str, str]] = [
    # (정규식, 종류) — 위에서부터 먼저 맞는 규칙 사용
    (r"(?i)^wall", "wall"),
    (r"(?i)^door", "door"),
    (r"(?i)^window", "window"),
    (r"(?i)^opening", "opening"),
    (r"(?i)^(floor|ceiling)", "skip"),
    (r"(?i)^([a-z]+?)(?:_?\d+)", "object"),  # Storage0, Refrigerator_1, washerDryer2 ...
]


# RoomPlan 구역 라벨 → 방 이름. unidentified는 이름을 붙이지 않는다
SECTION_NAMES = {"livingroom": "거실", "bedroom": "침실", "bathroom": "욕실", "kitchen": "주방", "diningroom": "식당"}


def classify(name: str) -> tuple[str, str] | None:
    if re.match(r"(?i)^section_grp$", name):
        return "skip", "skip"
    if re.search(r"(?i)_grp$", name) or not re.search(r"\d", name):
        return None
    for pat, kind in CLASSIFY_RULES:
        m = re.match(pat, name)
        if m:
            if kind == "object":
                return kind, _snake(m.group(1))
            return kind, kind
    return None


def _snake(s: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", "_", s).lower()


def _obb_corners(prim, scale: float, up: str) -> np.ndarray:
    """요소 프림 아래 모든 지오메트리의 extent 꼭짓점을 월드 좌표로 (m, Y-up 정규화).
    회전된 벽도 정확한 방향 박스를 얻기 위해 축 정렬 bbox 대신 각 지오메트리의 로컬 extent를 변환한다."""
    t = Usd.TimeCode.Default()
    pts = []
    for p in Usd.PrimRange(prim):
        if not p.IsA(UsdGeom.Boundable):
            continue
        b = UsdGeom.Boundable(p)
        ext = UsdGeom.Boundable.ComputeExtentFromPlugins(b, t) or b.GetExtentAttr().Get(t)
        if not ext:
            continue
        lo, hi = ext[0], ext[1]
        m = b.ComputeLocalToWorldTransform(t)
        for x in (lo[0], hi[0]):
            for y in (lo[1], hi[1]):
                for z in (lo[2], hi[2]):
                    q = m.Transform(Gf.Vec3d(x, y, z))
                    pts.append((q[0], q[1], q[2]))
    if not pts:
        return np.empty((0, 3))
    a = np.array(pts) * scale
    if up == "Z":  # Z-up → Y-up (x, z, -y)
        a = np.stack([a[:, 0], a[:, 2], -a[:, 1]], axis=1)
    return a


def _sections(stage: Usd.Stage, scale: float, up: str) -> list[RoomLabel]:
    """Section_grp 아래 구역마다 (방 이름, 가운데 점 평면 m)"""
    out: list[RoomLabel] = []
    for grp in stage.Traverse():
        if grp.GetName().lower() != "section_grp":
            continue
        for sec in grp.GetChildren():
            m = re.match(r"(?i)^([a-z]+?)_?\d+$", sec.GetName())
            name = SECTION_NAMES.get(m.group(1).lower()) if m else None
            if not name or not sec.IsA(UsdGeom.Xformable):
                continue
            t = UsdGeom.Xformable(sec).ComputeLocalToWorldTransform(Usd.TimeCode.Default()).ExtractTranslation()
            x, z = t[0] * scale, (-t[1] if up == "Z" else t[2]) * scale
            out.append(RoomLabel(text=name, at=(_r(x, 3), _r(z, 3))))
    return out


FLOOR_TOP_TOL_M = 0.005  # 바닥 윗면으로 보는 높이 차


def _floor_ring(prim, scale: float, up: str) -> list[tuple[float, float]] | None:
    """바닥 메시 윗면의 바깥 테두리 (평면 m). 윗면 세모들의 한 번만 쓰인 변을 이어 한 바퀴로"""
    mesh = UsdGeom.Mesh(prim)
    pts, counts, idx = (mesh.GetPointsAttr().Get(), mesh.GetFaceVertexCountsAttr().Get(),
                        mesh.GetFaceVertexIndicesAttr().Get())
    if not pts or not counts or not idx:
        return None
    m = mesh.ComputeLocalToWorldTransform(Usd.TimeCode.Default())
    a = np.array([tuple(m.Transform(Gf.Vec3d(*p))) for p in pts]) * scale
    if up == "Z":
        a = np.stack([a[:, 0], a[:, 2], -a[:, 1]], axis=1)
    top = a[:, 1].max()
    key = [(round(float(x), 3), round(float(z), 3)) for x, z in a[:, [0, 2]]]
    edges: Counter = Counter()
    k = 0
    for c in counts:
        f = list(idx[k:k + c])
        k += c
        if all(abs(a[i, 1] - top) <= FLOOR_TOP_TOL_M for i in f):
            for i, j in zip(f, f[1:] + f[:1]):
                if key[i] != key[j]:
                    edges[frozenset((key[i], key[j]))] += 1
    nxt: dict = {}
    for e, n in edges.items():
        if n == 1:
            p, q = tuple(e)
            nxt.setdefault(p, []).append(q)
            nxt.setdefault(q, []).append(p)
    if len(nxt) < 3 or any(len(v) != 2 for v in nxt.values()):
        return None  # 한 바퀴로 이어지지 않는 바닥
    start = min(nxt)
    ring, prev, cur = [start], None, start
    while True:
        q = nxt[cur][0] if nxt[cur][0] != prev else nxt[cur][1]
        if q == start:
            break
        ring.append(q)
        prev, cur = cur, q
    if len(ring) != len(nxt):
        return None
    n = len(ring)
    keep = [ring[i] for i in range(n)
            if abs((ring[i][0] - ring[i - 1][0]) * (ring[(i + 1) % n][1] - ring[i - 1][1])
                   - (ring[i][1] - ring[i - 1][1]) * (ring[(i + 1) % n][0] - ring[i - 1][0])) > 1e-6]
    return [(_r(x, 3), _r(z, 3)) for x, z in keep] if len(keep) >= 3 else None


def _floors(stage: Usd.Stage, scale: float, up: str) -> list[list[tuple[float, float]]]:
    """스캔 바닥 테두리들. 방마다 바닥이 따로면 넓은 것부터 전부"""
    def area(r):
        return abs(sum(x0 * z1 - x1 * z0 for (x0, z0), (x1, z1) in zip(r, r[1:] + r[:1]))) / 2
    rings = [r for p in stage.Traverse() if re.match(r"(?i)^floor_?\d+$", p.GetName()) and p.IsA(UsdGeom.Mesh)
             if (r := _floor_ring(p, scale, up))]
    return sorted(rings, key=area, reverse=True)


def _scan_frame(prim, scale: float, up: str):
    """RoomPlan 가구 메시의 자기 틀 → (가운데 x,y,z, 폭, 높이, 깊이, yaw). 행렬이 없는 메시는 None.
    yaw는 로컬 x(폭) 방향이라 앞쪽 (-sin yaw, cos yaw)가 로컬 +z와 같다."""
    if up != "Y" or not prim.IsA(UsdGeom.Mesh):  # RoomPlan 내보내기는 Y-up이다
        return None
    xf = UsdGeom.Xformable(prim)
    if not any(op.GetOpType() == UsdGeom.XformOp.TypeTransform for op in xf.GetOrderedXformOps()):
        return None
    pts = UsdGeom.Mesh(prim).GetPointsAttr().Get()
    if not pts:
        return None
    a = np.array(pts, dtype=float)
    lo, hi = a.min(0), a.max(0)
    m = np.array(xf.ComputeLocalToWorldTransform(Usd.TimeCode.Default()))
    rows = m[:3, :3]
    norms = np.linalg.norm(rows, axis=1)
    if np.any(norms < 1e-9):
        return None
    c = (np.append((lo + hi) / 2, 1.0) @ m)[:3] * scale
    ax = rows[0] / norms[0]
    w, h, d = (hi - lo) * norms * scale
    if abs(ax[1]) > 0.1:  # 눕혀 놓은 틀은 믿지 않는다
        return None
    return c, float(w), float(h), float(d), math.atan2(ax[2], ax[0])


def _wall_frame(prim, up: str):
    """RoomPlan 벽 메시의 자기 틀 → (벽 방향, 잰 면 쪽) 평면 단위벡터. 로컬 x = 벽 방향, z = 0이 잰 면(방 쪽), z < 0 쪽으로 두께.
    행렬이 없거나 눕힌 메시는 None"""
    if up != "Y" or not prim.IsA(UsdGeom.Mesh):
        return None
    xf = UsdGeom.Xformable(prim)
    if not any(op.GetOpType() == UsdGeom.XformOp.TypeTransform for op in xf.GetOrderedXformOps()):
        return None
    m = np.array(xf.ComputeLocalToWorldTransform(Usd.TimeCode.Default()))
    x, z = m[0, :3], m[2, :3]
    if np.linalg.norm(x) < 1e-9 or abs(x[1]) > 0.1 * np.linalg.norm(x) or np.linalg.norm(z[[0, 2]]) < 1e-9:
        return None
    return x[[0, 2]] / np.linalg.norm(x[[0, 2]]), z[[0, 2]] / np.linalg.norm(z[[0, 2]])


SINGLE_DOOR_M = 1.3  # 이보다 넓은 문은 한 짝으로 세우면 큰 문 하나가 된다: 양개문으로 둔다 (도면 읽기 plan_doors.DOOR_MM 위 끝과 같은 기준)
GLASS_DOOR_M = 2.4   # 이보다 넓은 '문'은 양개문도 아니다: 바닥까지 내려오는 유리문(창)으로 둔다 (도면 읽기 plan_doors.DOUBLE_MM과 같은 기준)
HOLE_MIN_M = 0.3      # 이보다 좁거나 낮은 벽 메시 구멍은 보지 않는다
HOLE_SHARE = 0.5      # 문·창이 구멍 폭의 이만큼 넘게 차지하면 그 문·창의 구멍이다
PASS_SILL_M = 0.15    # 바닥에서 이보다 높이 시작하는 구멍은 걸어서 지나는 통로가 아니다: 턱 있는 구멍(창)으로 둔다 (planfit.SILL_OPEN_M과 같은 기준)


def _wall_holes(prim, scale: float, up: str) -> list[tuple[np.ndarray, np.ndarray, float, float]]:
    """RoomPlan 벽 메시의 구멍 → [(한쪽 끝 평면점, 다른 끝 평면점, 아래 y, 위 y)] (m, 월드).

    RoomPlan 벽은 바깥 상자가 아니라 문·창·트인 곳 자리를 비운 판이다. 로컬 x(벽 방향)·y(높이) 격자로 나눠
    벽 면(z 방향 면)이 덮지 않는 칸을 모아 네모 구멍으로 만든다. 행렬 없는 메시·Z-up은 보지 않는다."""
    if up != "Y" or not prim.IsA(UsdGeom.Mesh):
        return []
    xf = UsdGeom.Xformable(prim)
    if not any(op.GetOpType() == UsdGeom.XformOp.TypeTransform for op in xf.GetOrderedXformOps()):
        return []
    mesh = UsdGeom.Mesh(prim)
    pts = np.array(mesh.GetPointsAttr().Get() or [], dtype=float)
    counts, idx = mesh.GetFaceVertexCountsAttr().Get() or [], list(mesh.GetFaceVertexIndicesAttr().Get() or [])
    if len(pts) < 3:
        return []
    tris, k = [], 0
    for n in counts:
        f = pts[idx[k:k + n]]
        k += n
        if n >= 3 and np.ptp(f[:, 2]) < 1e-4:  # 벽 면 (두께 방향을 보는 면)
            tris += [(f[0, :2], f[i, :2], f[i + 1, :2]) for i in range(1, n - 1)]
    if not tris:
        return []
    xs = np.unique(np.round(pts[:, 0], 4))
    ys = np.unique(np.round(pts[:, 1], 4))

    def covered(p):
        for a, b, c in tris:
            d1 = (p[0] - b[0]) * (a[1] - b[1]) - (a[0] - b[0]) * (p[1] - b[1])
            d2 = (p[0] - c[0]) * (b[1] - c[1]) - (b[0] - c[0]) * (p[1] - c[1])
            d3 = (p[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (p[1] - a[1])
            if not ((d1 < 0 or d2 < 0 or d3 < 0) and (d1 > 0 or d2 > 0 or d3 > 0)):
                return True
        return False

    # 칸마다 비었는지 → 세로로 이어진 빈 칸 묶음 → 옆 칸과 세로 범위가 이어지면(아치·사선 포함) 하나로 합친다
    norms = np.linalg.norm(m := np.array(xf.ComputeLocalToWorldTransform(Usd.TimeCode.Default()))[:3, :3], axis=1)
    sill_tol = 0.35 / max(norms[1] * scale, 1e-6)
    runs_by_col = []
    for i in range(len(xs) - 1):
        cx, runs, j = (xs[i] + xs[i + 1]) / 2, [], 0
        while j < len(ys) - 1:
            if covered((cx, (ys[j] + ys[j + 1]) / 2)):
                j += 1
                continue
            j0 = j
            while j < len(ys) - 1 and not covered((cx, (ys[j] + ys[j + 1]) / 2)):
                j += 1
            runs.append((ys[j0], ys[j]))
        runs_by_col.append(runs)
    rects, active = [], []  # [x0, min_y0, max_y1, prev_y0, prev_y1]
    for i, runs in enumerate(runs_by_col + [[]]):
        used = set()
        still = []
        for a in active:
            x0, y0_min, y1_max, py0, py1 = a
            match = None
            for idx_r, (ry0, ry1) in enumerate(runs):
                if idx_r in used:
                    continue
                ov = min(py1, ry1) - max(py0, ry0)
                if ov >= 0.5 * min(py1 - py0, ry1 - ry0) and abs(ry0 - py0) <= sill_tol:
                    match = idx_r
                    break
            if match is not None:
                used.add(match)
                ry0, ry1 = runs[match]
                still.append([x0, min(y0_min, ry0), max(y1_max, ry1), ry0, ry1])
            else:
                rects.append((x0, xs[i], y0_min, y1_max))
        for idx_r, (ry0, ry1) in enumerate(runs):
            if idx_r not in used:
                still.append([xs[i], ry0, ry1, ry0, ry1])
        active = still
    m4 = np.array(xf.ComputeLocalToWorldTransform(Usd.TimeCode.Default()))
    out = []
    for x0, x1, y0, y1 in rects:
        if (x1 - x0) * norms[0] * scale < HOLE_MIN_M or (y1 - y0) * norms[1] * scale < HOLE_MIN_M:
            continue
        p0, p1 = (np.array([x0, y0, 0.0, 1.0]) @ m4)[:3] * scale, (np.array([x1, y1, 0.0, 1.0]) @ m4)[:3] * scale
        out.append((p0[[0, 2]], p1[[0, 2]], float(min(p0[1], p1[1])), float(max(p0[1], p1[1]))))
    return out


def _hole_openings(walls_raw, walls: list[Wall], openings: list[Opening], floor_y: float) -> list[Opening]:
    """문·창 요소가 차지하지 않은 벽 메시 구멍. 바닥부터 뚫렸으면 트인 곳(벽 일부만 트인 거실·주방 사이 같은 곳), 높이 뚫렸으면 창.
    구멍은 스캔이 잰 자리 그대로 둔다: 닿는 벽 몸통에 걸친 만큼만 빼고, 옆 문·창과 5 cm 틈만 둔다"""
    out: list[Opening] = []
    count = {t: sum(1 for o in openings if o.type == t) for t in ("opening", "window")}
    for (_, _, _, _, holes, _, _), w in zip(walls_raw, walls):
        a, b = np.array(w.start), np.array(w.end)
        L = float(np.linalg.norm(b - a))
        if not holes or L < 1e-6:
            continue
        u = (b - a) / L
        mine = [(o.offset_m, o.offset_m + o.width_m) for o in openings if o.wall_id == w.wall_id]
        bodies = [(t - _thick(o) / 2, t + _thick(o) / 2) for o in walls if o.wall_id != w.wall_id for t in _touches(w, o)]
        for p0, p1, y0, y1 in holes:
            lo, hi = sorted((float((p0 - a) @ u), float((p1 - a) @ u)))
            lo, hi = max(lo, 0.0), min(hi, L)
            if any(min(hi, e) - max(lo, s) > HOLE_SHARE * min(hi - lo, e - s) for s, e in mine):
                continue
            for s_, e_ in bodies:  # 구멍 끝이 닿는 벽 몸통 안이면 그 벽 면까지만
                if s_ <= lo < e_:
                    lo = e_
                if s_ < hi <= e_:
                    hi = s_
            for s_, e_ in mine:  # 바로 옆 문·창과는 틈을 둔다: 스캔한 문·창을 밀어내지 않고 구멍 쪽을 줄인다
                if -1e-6 <= lo - e_ < GAP_M:
                    lo = e_ + GAP_M
                if -1e-6 <= s_ - hi < GAP_M:
                    hi = s_ - GAP_M
            if hi - lo < HOLE_MIN_M:
                continue
            sill = max(0.0, y0 - floor_y)
            kind = "opening" if sill <= PASS_SILL_M else "window"
            count[kind] += 1
            out.append(Opening(opening_id=f"{'op' if kind == 'opening' else 'win'}{count[kind]}", type=kind, wall_id=w.wall_id,
                               offset_m=_r(lo), width_m=_r(hi - lo), height_m=_r(y1 - y0), sill_m=_r(sill)))
    return out


def _plan_obb(corners: np.ndarray, axis: np.ndarray | None = None):
    """평면(x,z) 투영의 주축 분석 → (중심, 주축 단위벡터, 길이, 두께), 높이 범위.
    axis: 스캔이 알려 준 방향(RoomPlan 벽 행렬의 로컬 x). 없으면 긴 쪽을 주축으로 본다."""
    p = corners[:, [0, 2]]
    c = (p.min(0) + p.max(0)) / 2
    q = p - p.mean(0)
    if axis is None and np.allclose(q, 0):
        axis = np.array([1.0, 0.0])
    elif axis is None:
        _, _, vt = np.linalg.svd(q, full_matrices=False)
        axis = vt[0]
    if axis[0] < -1e-9 or (abs(axis[0]) <= 1e-9 and axis[1] < 0):
        axis = -axis
    perp = np.array([-axis[1], axis[0]])
    u, v = q @ axis, q @ perp
    center = p.mean(0) + axis * (u.max() + u.min()) / 2 + perp * (v.max() + v.min()) / 2
    return center, axis, float(u.max() - u.min()), float(v.max() - v.min()), (float(corners[:, 1].min()), float(corners[:, 1].max()))


def _r(x: float, nd: int = 4) -> float:
    v = round(float(x), nd)
    return 0.0 if v == 0 else v


def convert_stage(stage: Usd.Stage, points: np.ndarray | None = None, layers: dict | None = None,
                  sidecar: dict | None = None) -> Room:
    """points: 전용 앱 LiDAR 점(N×3, USDZ와 같은 세계 좌표), layers: 앱 objects.json,
    sidecar: 룸스캔 정보 파일 RoomScan-housetwin.json (worker/sidecar.py). 셋 다 물체만 바꾼다 (벽·문·창은 USDZ 그대로)"""
    sidecar = read_sidecar(sidecar)
    scale = UsdGeom.GetStageMetersPerUnit(stage) or 1.0
    up = UsdGeom.GetStageUpAxis(stage)

    elements: list[tuple[str, str, str, np.ndarray, object, object, str]] = []  # (kind, category, parent path, corners, 스캔 틀, 벽 방향, 이름)
    it = iter(Usd.PrimRange(stage.GetPseudoRoot()))
    for prim in it:
        if not prim.IsA(UsdGeom.Imageable) or prim.GetParent().IsPseudoRoot():  # 맨 위 프림은 파일 전체다: 이름에 숫자가 있어도 요소가 아니다
            continue
        c = classify(prim.GetName())
        if c is None:
            continue
        it.PruneChildren()
        kind, cat = c
        if kind == "skip":
            continue
        corners = _obb_corners(prim, scale, up)
        if len(corners):
            frame = _scan_frame(prim, scale, up) if kind == "object" else _wall_holes(prim, scale, up) if kind == "wall" else None
            own = _wall_frame(prim, up) if kind == "wall" else None  # 벽 방향 = 행렬의 로컬 x (짧은 벽도 눕지 않게), 잰 면 쪽 = +z
            elements.append((kind, cat, str(prim.GetParent().GetPath()), corners, frame, own, prim.GetName()))

    walls_raw = [e for e in elements if e[0] == "wall"]
    floor_y = min((e[3][:, 1].min() for e in walls_raw), default=0.0)

    walls: list[Wall] = []
    wall_by_group: dict[str, Wall] = {}
    for i, (_, _, parent, cs, _, own, _) in enumerate(walls_raw):
        center, axis, length, thick, (y0, y1) = _plan_obb(cs, own[0] if own else None)
        s, e = center - axis * length / 2, center + axis * length / 2
        side = None if own is None else (1 if float(np.array([-axis[1], axis[0]]) @ own[1]) > 0 else -1)
        walls.append(Wall(
            wall_id=f"w{i + 1}", start=(_r(s[0]), _r(s[1])), end=(_r(e[0]), _r(e[1])),
            thickness_m=_r(thick), scanned=ScannedDims(length_m=_r(length), height_m=_r(y1 - floor_y)), face_side=side,
        ))
        if parent.endswith("_grp"):
            wall_by_group[parent] = walls[-1]

    openings: list[Opening] = []
    objects: list[RoomObject] = []
    known: set[str] = set()  # 스캔이 앞쪽을 알려 준 가구
    counters: dict[str, int] = {}
    names: dict[str, str] = {}  # object_id → 메시 이름 (룸스캔 usdzNames로 UUID를 찾는다)
    for kind, cat, parent, cs, frame, _, name in elements:
        if kind == "wall":
            continue
        center, axis, length, depth, (y0, y1) = _plan_obb(cs)
        if kind in ("door", "window", "opening"):
            if kind == "door" and length > GLASS_DOOR_M:  # 문짝으로 세울 수 없는 폭: 베란다 쪽 큰 유리문
                kind = "window"
            own = wall_by_group.get(parent)
            wall, u = _nearest_wall([own] if own else walls, center)
            counters[kind] = counters.get(kind, 0) + 1
            prefix = {"door": "d", "window": "win", "opening": "op"}[kind]
            openings.append(Opening(
                opening_id=f"{prefix}{counters[kind]}", type=kind, wall_id=wall.wall_id if wall else None,
                offset_m=_r(max(0.0, u - length / 2)), width_m=_r(length), height_m=_r(y1 - y0),
                sill_m=_r(max(0.0, y0 - floor_y)), hinge="both" if kind == "door" and length > SINGLE_DOOR_M else None,
            ))
        elif frame is not None:
            counters["o"] = counters.get("o", 0) + 1
            (cx, cy, cz), w, h, d, yaw = frame
            objects.append(RoomObject(
                object_id=f"o{counters['o']}", category=cat, bbox_m=BBox(w=_r(w), h=_r(h), d=_r(d)),
                position=(_r(cx), _r(cy - floor_y), _r(cz)), yaw_rad=_r(yaw),
            ))
            known.add(objects[-1].object_id)
            names[objects[-1].object_id] = name
        else:
            counters["o"] = counters.get("o", 0) + 1
            objects.append(RoomObject(
                object_id=f"o{counters['o']}", category=cat,
                bbox_m=BBox(w=_r(length), h=_r(y1 - y0), d=_r(depth)),
                position=(_r(center[0]), _r((y0 + y1) / 2 - floor_y), _r(center[1])),
                yaw_rad=_r(math.atan2(axis[1], axis[0])),
            ))
            names[objects[-1].object_id] = name
    deep: set[str] = set()  # 점으로 깊이까지 잰 장
    if layers:
        before = {o.object_id for o in objects}
        objects = apply_layers(objects, layers, floor_y)
        known |= {o.object_id for o in objects} - before  # 더한 덩어리는 앞쪽이 없다: 돌리지 않는다
    if points is not None and len(points):
        rel = points - np.array([0.0, floor_y, 0.0], dtype=points.dtype)
        if aligned(rel, walls):  # 다른 좌표계면 점을 쓰지 않는다
            lo, hi = levels(rel, 0.0, max((w.scanned.height_m or 0.0) for w in walls))
            objects, deep = measure_objects(objects, rel, walls, lo, hi)
    floors = _floors(stage, scale, up)
    guessed = {o.object_id: o for o in orient_objects(objects, walls)}
    objects = fix_wall_facing_fixtures([o if o.object_id in known else guessed[o.object_id] for o in objects], walls)
    if sidecar:  # 앞쪽을 정한 뒤, 벽에 대고 집을 돌리기 전: 정보 파일과 아직 같은 좌표다
        objects = attach(objects, names, sidecar)
    measured = {o.object_id: o for o in objects if o.object_id in deep}
    objects = [measured.get(o.object_id, o) for o in seat_on_wall(objects, walls)]  # 스캔이 못 본 벽 앞에 떠 있는 붙박이 장·가전은 벽에 댄다. 점으로 깊이를 잰 장은 그대로
    aside = {o.object_id: o for o in clear_side_walls(objects, walls)}  # 옆 벽에 묻힌 줄은 빼낸다: 벽 면을 잰 RoomPlan 스캔만 (벽을 가운데 줄로 그린 파일은 그대로)
    objects = [aside[o.object_id] if o.object_id in known else o for o in objects]
    openings = tidy_openings(Room(walls=walls, openings=openings)).openings  # 문·창 요소만 바로잡는다. 벽 메시 구멍은 잰 자리 그대로
    openings += _hole_openings(walls_raw, walls, openings, floor_y)
    room = Room(walls=walls, openings=openings, objects=objects, labels=_sections(stage, scale, up),
                floor=floors[0] if floors else None, floors=floors or None,
                **({"joined_groups": joined_groups(objects, sidecar), "lidar_alignment": alignment(sidecar)} if sidecar else {}))
    return square_up(level_ceiling(room))  # 천장까지 선 벽은 스캔 최대 높이로 (worker/ceiling.py)


# ---------- 비스듬한 스캔 ----------
SQUARE_MIN_DEG = 0.05  # 이보다 덜 돌아간 스캔은 그대로


def square_up(room: Room) -> Room:
    """스캔 좌표는 폰을 든 방향대로 아무 각도로나 돌아가 있다: 벽 방향(길이로 가중, 90° 주기)에 맞춰 집 전체를 돌린다"""
    c = s = 0.0
    for w in room.walls:
        dx, dy = w.end[0] - w.start[0], w.end[1] - w.start[1]
        L, t = math.hypot(dx, dy), math.atan2(dy, dx)
        c, s = c + L * math.cos(4 * t), s + L * math.sin(4 * t)
    if c == s == 0.0:
        return room
    phi = -math.atan2(s, c) / 4
    if abs(math.degrees(phi)) < SQUARE_MIN_DEG:
        return room
    cp, sp = math.cos(phi), math.sin(phi)

    def rot(p):
        return (_r(p[0] * cp - p[1] * sp), _r(p[0] * sp + p[1] * cp))

    def ring(r):
        return [rot(p) for p in r] if r else r

    def place(o):
        x, z = rot((o.position[0], o.position[2]))
        yaw = o.yaw_rad + phi
        return o.model_copy(update={"position": (x, o.position[1], z), "yaw_rad": _r(math.atan2(math.sin(yaw), math.cos(yaw)))})

    return room.model_copy(update={
        "walls": [w.model_copy(update={"start": rot(w.start), "end": rot(w.end)}) for w in room.walls],
        "objects": [place(o) for o in room.objects],
        "labels": [lb.model_copy(update={"at": rot(lb.at)}) for lb in room.labels],
        "floor": ring(room.floor),
        "floors": [ring(r) for r in room.floors] if room.floors else room.floors,
        "turned_deg": _r(math.degrees(phi), 3),
    })


def _nearest_wall(walls: list[Wall], pt) -> tuple[Wall | None, float]:
    best, best_d, best_u = None, float("inf"), 0.0
    for w in walls:
        a, b = np.array(w.start), np.array(w.end)
        ab = b - a
        L = float(np.linalg.norm(ab)) or 1e-9
        t = float(np.clip(np.dot(np.array(pt) - a, ab) / L ** 2, 0, 1))
        d = float(np.linalg.norm(np.array(pt) - (a + ab * t)))
        if d < best_d:
            best, best_d, best_u = w, d, t * L
    return best, best_u


def convert_usdz(path: str | Path, points: np.ndarray | None = None, layers: dict | None = None,
                 sidecar: dict | None = None) -> Room:
    p = Path(path).resolve()
    try:
        stage = Usd.Stage.Open(str(p))
    except Exception:
        stage = None
    if stage is None and not str(p).isascii():
        import shutil
        import tempfile

        with tempfile.TemporaryDirectory(prefix="lgb_usd_") as td:
            tmp = Path(td) / f"scan{p.suffix or '.usdz'}"
            shutil.copy2(p, tmp)
            stage = Usd.Stage.Open(str(tmp))
            if stage is not None:
                return convert_stage(stage, points, layers, sidecar)
    if stage is None:
        raise ValueError(f"USD 파일을 열 수 없음: {path}")
    return convert_stage(stage, points, layers, sidecar)


if __name__ == "__main__":
    import sys
    print(convert_usdz(sys.argv[1]).model_dump_json(indent=2))
