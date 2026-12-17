"""전용 앱(RoomScan)이 함께 찍은 LiDAR 포인트로 스캔 물체를 다시 잰다.

RoomPlan 물체 상자는 키큰장 높이·장 깊이를 자주 틀린다(뒤·위를 못 봄). 폰이 본 면의 점으로 장의 너비·높이·깊이를 다시 잡는다.
벽·문·창은 건드리지 않는다 (PLAN-FIRST: 벽은 도면, 스캔은 물체와 디테일).

바닥·천장 높이(벽 높이 근처 점 높이의 최빈값), 벽 띠 빼기, 점-벽 정렬 확인은
github.com/a01020886714-source/RoomScan (커밋 1c3230d) StructureAnalysis.swift를 옮겼다. 물체 다시 재기는 여기서 새로 만들었다.
좌표는 변환기와 같다: 평면 (x, z), y는 변환기 floor_y 기준 높이(m).
"""
from __future__ import annotations

import math
import re
from collections.abc import Sequence

import numpy as np

from core.models import BBox, RoomObject, Wall

from .orient import _gap_behind

# ---------- PLY ----------
_PLY_TYPES = {"char": "i1", "int8": "i1", "uchar": "u1", "uint8": "u1", "short": "i2", "int16": "i2",
              "ushort": "u2", "uint16": "u2", "int": "i4", "int32": "i4", "uint": "u4", "uint32": "u4",
              "float": "f4", "float32": "f4", "double": "f8", "float64": "f8"}


def read_ply(data: bytes) -> np.ndarray:
    """바이너리 리틀엔디언 PLY의 정점 x, y, z → (N, 3) float32. 다른 속성(색·라벨)은 버린다"""
    end = data.find(b"end_header")
    if not data.startswith(b"ply") or end < 0:
        raise ValueError("PLY 파일이 아닙니다")
    body = data.index(b"\n", end) + 1
    lines = [ln.strip() for ln in data[:end].decode("ascii", "replace").splitlines()]
    if "format binary_little_endian 1.0" not in lines:
        raise ValueError("바이너리 리틀엔디언 PLY만 읽습니다")
    count, fields, in_vertex = None, [], False
    for ln in lines:
        p = ln.split()
        if not p:
            continue
        if p[0] == "element":
            if count is not None and in_vertex:
                break  # 정점 뒤 다른 요소(면)는 읽지 않는다
            in_vertex = p[1] == "vertex"
            if not in_vertex:
                raise ValueError("정점이 맨 앞에 있는 PLY만 읽습니다")
            count = int(p[2])
        elif p[0] == "property" and in_vertex:
            if p[1] == "list" or p[1] not in _PLY_TYPES:
                raise ValueError(f"읽을 수 없는 PLY 속성: {ln}")
            fields.append((p[2], "<" + _PLY_TYPES[p[1]]))
    names = [f[0] for f in fields]
    if count is None or not {"x", "y", "z"} <= set(names):
        raise ValueError("PLY에 x, y, z 정점이 없습니다")
    dt = np.dtype(fields)
    if len(data) - body < count * dt.itemsize:
        raise ValueError("PLY 파일이 잘렸습니다")
    v = np.frombuffer(data, dtype=dt, count=count, offset=body)
    pts = np.stack([v["x"], v["y"], v["z"]], axis=1).astype(np.float32)
    return pts[np.isfinite(pts).all(axis=1)]


# ---------- 바닥·천장, 정렬 (RoomScan StructureAnalysis) ----------
LEVEL_BELOW, LEVEL_ABOVE, LEVEL_BIN, LEVEL_MIN = 0.35, 0.30, 0.02, 200


def _dominant(y: np.ndarray, guess: float) -> float | None:
    lo = guess - LEVEL_BELOW
    y = y[(y >= lo) & (y <= guess + LEVEL_ABOVE)]
    if not len(y):
        return None
    counts = np.bincount(((y - lo) / LEVEL_BIN).astype(int))
    k = int(np.argmax(counts))
    return None if counts[k] < LEVEL_MIN else float(lo + (k + 0.5) * LEVEL_BIN)


def levels(pts: np.ndarray, wall_floor: float, wall_top: float) -> tuple[float, float]:
    """실제 바닥·천장 높이. RoomPlan 벽 아랫변·윗변은 몇 cm 어긋나서 그 근처 점이 가장 많은 높이를 쓴다. 점이 모자라면 벽 높이"""
    f, c = _dominant(pts[:, 1], wall_floor), _dominant(pts[:, 1], wall_top)
    return (wall_floor if f is None else f), (wall_top if c is None else c)


def _wall_dist(pts: np.ndarray, w: Wall, pad: float) -> tuple[np.ndarray, np.ndarray]:
    """(벽 면까지 거리, 벽 길이 안에 드는지). 벽은 가운데 줄 + 두께"""
    sx, sz = w.start
    dx, dz = w.end[0] - sx, w.end[1] - sz
    L = math.hypot(dx, dz) or 1e-9
    rx, rz = pts[:, 0] - sx, pts[:, 2] - sz
    along = (rx * dx + rz * dz) / L
    perp = np.abs(rx * dz - rz * dx) / L - (w.thickness_m or 0.0) / 2
    return perp, (along >= -pad) & (along <= L + pad)


ALIGN_BAND, ALIGN_MEDIAN, ALIGN_MIN, ALIGN_SAMPLE = 0.30, 0.04, 100, 60_000


def aligned(pts: np.ndarray, walls: Sequence[Wall]) -> bool:
    """점과 벽이 같은 좌표계에 놓였는지: 벽 30 cm 띠 안 점의 벽까지 중앙 거리가 4 cm 이하.
    바닥·천장 근처 점은 벽 가장자리라 빼고 본다"""
    if not walls or not len(pts):
        return False
    s = pts[:: max(1, len(pts) // ALIGN_SAMPLE)]
    y0, y1 = np.percentile(s[:, 1], [2, 98])
    s = s[(s[:, 1] > y0 + 0.2) & (s[:, 1] < y1 - 0.2)]
    best = np.full(len(s), np.inf)
    for w in walls:
        perp, inside = _wall_dist(s, w, 0.0)
        best = np.where(inside, np.minimum(best, np.abs(perp)), best)
    near = best[best <= ALIGN_BAND]
    return len(near) >= ALIGN_MIN and float(np.median(near)) <= ALIGN_MEDIAN


# ---------- 물체 다시 재기 ----------
MEASURED = frozenset({"storage", "refrigerator", "oven", "dishwasher", "washer_dryer", "stove", "sink"})  # 상자꼴 장·가전
WALL_BAND, FLOOR_BAND, CEIL_BAND = 0.06, 0.07, 0.08  # 이 안의 점은 벽·바닥·천장 (RoomScan planeTolerance·floor/ceilingTolerance)
REACH = 0.4          # RoomPlan 상자 밖으로 이만큼 + 상자 크기 반까지 점을 찾는다 (위로는 천장까지). 이어진 점만 쓰니 넓게 본다
OWN = 0.02           # 다른 물체 상자 안 점은 그 물체 것
VOXEL = 0.04         # 이어진 점 찾기 칸
MIN_POINTS = 150
BIN, CELL, SHARE = 0.03, 0.05, 0.4  # 축을 3 cm로 나눠, 가로지르는 면이 RoomPlan 폭(높이)의 40 % 넘게 덮인 구간만 장으로 본다
DEEP_RUN = 0.2       # 앞뒤로 이만큼 넘게 덮였으면(윗면이 보임) 깊이까지 잰 것
SNAP_FLOOR, SNAP_CEIL, SNAP_WALL = 0.15, 0.12, 0.12


def _local(pts: np.ndarray, o: RoomObject) -> np.ndarray:
    """물체 틀: x 폭, y 높이, z 앞(+)"""
    c, s = math.cos(o.yaw_rad), math.sin(o.yaw_rad)
    dx, dz = pts[:, 0] - o.position[0], pts[:, 2] - o.position[2]
    return np.stack([dx * c + dz * s, pts[:, 1] - o.position[1], -dx * s + dz * c], axis=1)


def _inside(loc: np.ndarray, o: RoomObject, pad: float) -> np.ndarray:
    b = o.bbox_m
    return (np.abs(loc[:, 0]) <= b.w / 2 + pad) & (np.abs(loc[:, 1]) <= b.h / 2 + pad) & (np.abs(loc[:, 2]) <= b.d / 2 + pad)


def _connected(loc: np.ndarray, seed: np.ndarray) -> np.ndarray:
    """seed 점이 든 칸에서 26-이웃으로 이어진 칸의 점만"""
    keys = np.floor(loc / VOXEL).astype(np.int64)
    uniq, inv = np.unique(keys, axis=0, return_inverse=True)
    inv = inv.ravel()
    cells = {tuple(k): i for i, k in enumerate(uniq.tolist())}
    seen = np.zeros(len(uniq), bool)
    stack = list(np.unique(inv[seed]))
    seen[stack] = True
    steps = [(a, b, c) for a in (-1, 0, 1) for b in (-1, 0, 1) for c in (-1, 0, 1) if a or b or c]
    while stack:
        x, y, z = uniq[stack.pop()]
        for a, b, c in steps:
            j = cells.get((x + a, y + b, z + c))
            if j is not None and not seen[j]:
                seen[j] = True
                stack.append(j)
    return seen[inv]


def _run(v: np.ndarray, cross: np.ndarray, need: float, ref: tuple[float, float]) -> tuple[float, float] | None:
    """v축을 BIN으로 나눠 cross 쪽으로 need칸 넘게 덮인 구간이 이어진 범위 중 RoomPlan 범위(ref)와 가장 많이 겹치는 것.
    한 칸 비는 것은 이어진 것으로 본다(점 간격)"""
    lo = float(v.min())
    b = ((v - lo) / BIN).astype(int)
    c = np.floor(cross / CELL).astype(int)
    pairs = np.unique(np.stack([b, c], axis=1), axis=0)
    cover = np.bincount(pairs[:, 0], minlength=b.max() + 1)
    ok = np.flatnonzero(cover >= max(2.0, need))
    if not len(ok):
        return None
    runs, start = [], ok[0]
    for p, q in zip(ok, ok[1:]):
        if q - p > 2:
            runs.append((start, p))
            start = q
    runs.append((start, ok[-1]))

    def span(r):
        m = (b >= r[0]) & (b <= r[1])
        return float(v[m].min()), float(v[m].max())

    spans = [span(r) for r in runs]
    return max(spans, key=lambda s: (min(s[1], ref[1]) - max(s[0], ref[0]), s[1] - s[0]))


def _remeasure(o: RoomObject, loc: np.ndarray, floor: float, ceiling: float, walls: Sequence[Wall]) -> tuple[RoomObject, bool] | None:
    b = o.bbox_m
    xs = _run(loc[:, 0], loc[:, 1], SHARE * b.h / CELL, (-b.w / 2, b.w / 2))
    ys = _run(loc[:, 1], loc[:, 0], SHARE * b.w / CELL, (-b.h / 2, b.h / 2))
    zs = _run(loc[:, 2], loc[:, 0], SHARE * b.w / CELL, (-b.d / 2, b.d / 2))
    if not (xs and ys and zs):
        return None
    x0, x1 = xs
    y0, y1 = ys[0] + o.position[1], ys[1] + o.position[1]
    deep = zs[1] - zs[0] > DEEP_RUN
    z1, z0 = zs[1], (min(zs[0], -b.d / 2) if deep else -b.d / 2)  # 뒤를 못 봤으면 RoomPlan 뒷면 그대로
    if y0 - floor <= SNAP_FLOOR:  # 바닥 띠 점은 뺐으니 바닥 가까이서 시작하면 바닥에 선 것
        y0 = floor
    if ceiling - y1 <= SNAP_CEIL:
        y1 = ceiling
    w, h, d = x1 - x0, y1 - y0, z1 - z0
    w, x0 = (w, x0) if 0.4 * b.w <= w <= 3 * b.w and w >= 0.1 else (b.w, -b.w / 2)
    h, y0 = (h, y0) if 0.4 * b.h <= h <= 3 * b.h and h >= 0.1 else (b.h, o.position[1] - b.h / 2)
    d, z0 = (d, z0) if 0.4 * b.d <= d <= 3 * b.d and d >= 0.1 else (b.d, -b.d / 2)
    cx, cz = x0 + w / 2, z0 + d / 2
    c, s = math.cos(o.yaw_rad), math.sin(o.yaw_rad)
    out = o.model_copy(update={
        "bbox_m": b.model_copy(update={"w": round(w, 4), "h": round(h, 4), "d": round(d, 4)}),
        "position": (round(o.position[0] + cx * c - cz * s, 4), round(y0 + h / 2, 4), round(o.position[2] + cx * s + cz * c, 4)),
    })
    if deep and (g := _gap_behind(out, walls)) is not None and 1e-4 < g <= SNAP_WALL:
        f = (-s, c)  # 앞쪽. 뒤를 벽 안쪽 면까지
        out = out.model_copy(update={
            "bbox_m": out.bbox_m.model_copy(update={"d": round(out.bbox_m.d + g, 4)}),
            "position": (round(out.position[0] - f[0] * g / 2, 4), out.position[1], round(out.position[2] - f[1] * g / 2, 4))})
    return out, deep


def measure_objects(objects: Sequence[RoomObject], pts: np.ndarray, walls: Sequence[Wall],
                    floor: float, ceiling: float) -> tuple[list[RoomObject], set[str]]:
    """장·가전 상자를 점으로 다시 잰다. → (물체들, 깊이까지 잰 물체 id). 점이 모자란 물체는 그대로"""
    keep = (pts[:, 1] > floor + FLOOR_BAND) & (pts[:, 1] < ceiling - CEIL_BAND)
    for w in walls:
        perp, inside = _wall_dist(pts, w, WALL_BAND)
        keep &= ~(inside & (perp <= WALL_BAND))
    free = pts[keep]
    out, deep = [], set()
    for o in objects:
        if o.category not in MEASURED or not len(free):
            out.append(o)
            continue
        b = o.bbox_m
        reach = REACH + max(b.w, b.d) / 2
        r = math.hypot(b.w, b.d) / 2 + reach
        near = free[(np.abs(free[:, 0] - o.position[0]) <= r) & (np.abs(free[:, 2] - o.position[2]) <= r)]
        loc = _local(near, o)
        m = ((np.abs(loc[:, 0]) <= b.w / 2 + reach) & (np.abs(loc[:, 2]) <= b.d / 2 + reach)
             & (loc[:, 1] >= -b.h / 2 - REACH) & (near[:, 1] <= ceiling))
        for other in objects:
            if other is not o:
                m &= ~_inside(_local(near, other), other, OWN)
        loc = loc[m]
        seed = _inside(loc, o, OWN)
        if seed.sum() < 10:
            out.append(o)
            continue
        loc = loc[_connected(loc, seed)]
        got = _remeasure(o, loc, floor, ceiling, walls) if len(loc) >= MIN_POINTS else None
        if got is None:
            out.append(o)
            continue
        out.append(got[0])
        if got[1]:
            deep.add(o.object_id)
    return out, deep


# ---------- 앱이 나눈 물체 층 (RoomScan ObjectLayers의 objects.json) ----------
SAME_M = 0.3         # RoomPlan 물체가 USDZ 물체와 이 안에서 같은 자리면 같은 것
BLOB_MIN_M = 0.15    # 이보다 작은 덩어리 조각은 더하지 않는다
BLOB_MAX = 30        # 덩어리는 큰 것부터 이만큼까지


def _snake(s: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", "_", s).lower()


def _box(item: dict, floor_y: float) -> tuple[tuple[float, float, float], tuple[float, float, float], float]:
    """(자리 x, 바닥 위 높이, z), (폭, 높이, 깊이), yaw. transform은 열 우선 4×4 (열0 = 로컬 x, 열3 = 자리)"""
    t = item["transform"]
    w, h, d = (float(v) for v in item["dimensions"])
    return (float(t[12]), float(t[13]) - floor_y, float(t[14])), (w, h, d), math.atan2(float(t[2]), float(t[0]))


def apply_layers(objects: Sequence[RoomObject], layers: dict, floor_y: float) -> list[RoomObject]:
    """앱이 '임시 물체'로 나눈 RoomPlan 물체(박스·스티로폼을 가구로 잘못 본 것)는 빼고,
    RoomPlan이 못 잡은 LiDAR 덩어리(가구·가전·확인 필요)는 'unclassified'(기타 물건)로 더한다. 사람이 앱에서 고른 층도 이 파일에 들어 있다"""
    out = list(objects)
    for item in layers.get("temporary") or []:
        if item.get("source") != "roomPlan":
            continue
        (x, _, z), _, _ = _box(item, floor_y)
        cat = _snake(item.get("category", ""))
        hit = min((o for o in out if o.category == cat), default=None,
                  key=lambda o: math.hypot(o.position[0] - x, o.position[2] - z))
        if hit is not None and math.hypot(hit.position[0] - x, hit.position[2] - z) <= SAME_M:
            out.remove(hit)
    blobs = [b for i in layers.get("objects") or [] if i.get("source") == "lidar" for b in [_box(i, floor_y)]
             if max(b[1]) >= BLOB_MIN_M]
    blobs.sort(key=lambda b: -(b[1][0] * b[1][1] * b[1][2]))
    n = max((int(o.object_id[1:]) for o in out if re.fullmatch(r"o\d+", o.object_id)), default=0)
    for (x, y, z), (w, h, d), yaw in blobs[:BLOB_MAX]:
        centre = np.array([[x, y, z]], dtype=float)
        if any(_inside(_local(centre, o), o, 0.05)[0] for o in out):
            continue  # 이미 있는 물체를 두 번 본 것
        n += 1
        out.append(RoomObject(object_id=f"o{n}", category="unclassified", bbox_m=BBox(w=round(w, 4), h=round(h, 4), d=round(d, 4)),
                              position=(round(x, 4), round(y, 4), round(z, 4)), yaw_rad=round(yaw, 4)))
    return out
