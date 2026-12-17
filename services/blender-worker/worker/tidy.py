"""읽은 문·창 자리 바로잡기.

스캔이나 도면에서 읽은 문·창은 가끔 있을 수 없는 자리에 놓인다: 다른 벽이 와 닿는 곳에 걸친 문,
한 벽에서 서로 겹친 문, 모서리를 같이 쓰는 두 문. 그런 것은 같은 벽에서 가까운 빈자리로 조금 옮기고,
옮길 자리가 없는 문은 뺀다. 창은 빼지 않는다 (자리가 없으면 그대로 둔다).
"""
from __future__ import annotations

import math

from core.models import BBox, Opening, Room, RoomObject, Wall

GAP_M = 0.05          # 문·창 사이, 닿는 벽과의 사이에 남기는 틈
MAX_SHIFT_M = 0.6     # 이보다 멀리 옮겨야 하면 잘못 읽은 것으로 본다
SAME_M = 0.5          # 같은 종류가 이만큼 넘게 겹치면 같은 것을 두 번 읽은 것 (겹친 비율)
DEFAULT_T = 0.1


def _len(w: Wall) -> float:
    return math.dist(w.start, w.end)


def _thick(w: Wall) -> float:
    return w.thickness_m or DEFAULT_T


def _touches(w: Wall, o: Wall) -> list[float]:
    """벽 o가 벽 w에 닿거나 가로지르는 자리들 (w의 start에서 잰 거리)."""
    L = _len(w)
    if L < 1e-6:
        return []
    ux, uy = (w.end[0] - w.start[0]) / L, (w.end[1] - w.start[1]) / L
    tol = (_thick(w) + _thick(o)) / 2 + 0.02

    def uv(p):  # 벽 w 기준: 따라간 거리, 옆으로 벗어난 거리
        dx, dy = p[0] - w.start[0], p[1] - w.start[1]
        return dx * ux + dy * uy, -dx * uy + dy * ux

    (u1, v1), (u2, v2) = uv(o.start), uv(o.end)
    if abs(v1) <= tol and abs(v2) <= tol:
        return []  # 같은 줄에 나란히 놓인 벽: 이어진 벽이지 와 닿는 벽이 아니다
    out = []
    if abs(v1) <= tol:
        out.append(u1)
    elif abs(v2) <= tol:
        out.append(u2)
    elif v1 * v2 < 0:  # 가로지른다
        out.append(u1 + (u2 - u1) * (-v1) / (v2 - v1))
    return [u for u in out if -tol <= u <= L + tol]


def _free(L: float, blocked: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """[0, L]에서 막힌 구간을 뺀 빈 구간들."""
    out, cur = [], 0.0
    for a, b in sorted(blocked):
        if a > cur:
            out.append((cur, min(a, L)))
        cur = max(cur, b)
        if cur >= L:
            break
    if cur < L:
        out.append((cur, L))
    return [(a, b) for a, b in out if b - a > 1e-6]


def _fit(o: Opening, free: list[tuple[float, float]]) -> float | None:
    """가장 조금 옮겨서 들어가는 자리. 없으면 None."""
    best = None
    for a, b in free:
        if b - a + 1e-6 < o.width_m:
            continue
        off = min(max(o.offset_m, a), b - o.width_m)
        if best is None or abs(off - o.offset_m) < abs(best - o.offset_m):
            best = off
    return best


def tidy_openings(room: Room, max_shift: float = MAX_SHIFT_M) -> Room:
    """max_shift: 이보다 멀리 비켜야 하는 문은 뺀다 (읽은 자리가 틀린 것). 벽을 옮긴 뒤에는 멀어도 비킨다"""
    walls = {w.wall_id: w for w in room.walls}
    placed: dict[str, list[Opening]] = {}
    result: dict[str, Opening | None] = {}
    # 넓은 문부터 자리를 잡는다 (현관·거실문이 먼저). 창은 문 다음
    order = sorted(room.openings, key=lambda o: (o.type == "window", -o.width_m))
    for o in order:
        w = walls.get(o.wall_id) if o.wall_id else None
        if w is None:
            result[o.opening_id] = o
            continue
        L = _len(w)
        blocked, faces = [], []
        for other in room.walls:
            if other.wall_id == w.wall_id:
                continue
            for u in _touches(w, other):
                half = _thick(other) / 2
                faces.append((u - half, u + half))
                blocked.append((u - half - GAP_M, u + half + GAP_M))
        mine = placed.setdefault(w.wall_id, [])
        twin = next((q for q in mine if q.type == o.type and
                     min(q.offset_m + q.width_m, o.offset_m + o.width_m) - max(q.offset_m, o.offset_m) > SAME_M * min(q.width_m, o.width_m)), None)
        if twin is not None:
            result[o.opening_id] = None  # 같은 문·창을 두 번 읽었다
            continue
        others = [(q.offset_m - GAP_M, q.offset_m + q.width_m + GAP_M) for q in mine]
        off = _fit(o, _free(L, blocked + others))
        if off is None or abs(off - o.offset_m) > max_shift:
            # 닿는 벽 면에서 면까지 꽉 채워 그린 문·창: 틈은 못 남겨도 면 사이에는 둔다. 틈만큼까지 넓으면 면에 맞춰 줄인다
            tight = _free(L, faces + others)
            off = _fit(o, tight)
            if off is None or abs(off - o.offset_m) > max_shift:
                a, b = max(tight, key=lambda f: min(f[1], o.offset_m + o.width_m) - max(f[0], o.offset_m), default=(0.0, 0.0))
                if 0 < o.width_m - (b - a) <= 2 * GAP_M and a - GAP_M <= o.offset_m and o.offset_m + o.width_m <= b + GAP_M:
                    o = o.model_copy(update={"offset_m": round(a, 3), "width_m": round(b - a, 3)})
                    off = o.offset_m
        if off is not None and abs(off - o.offset_m) <= max_shift:
            if abs(off - o.offset_m) > 1e-6:
                o = o.model_copy(update={"offset_m": round(off, 3)})
        elif o.type != "window":
            result[o.opening_id] = None
            continue
        mine.append(o)
        result[o.opening_id] = o
    kept = [result[o.opening_id] for o in room.openings if result[o.opening_id] is not None]
    return room if kept == room.openings else room.model_copy(update={"openings": kept})


MIN_W_M, MAX_W_M = 0.4, 6.0   # 문·창 폭으로 받아 주는 범위
MIN_H_M = 0.3


class NoRoom(ValueError):
    """그 크기로는 벽에 자리가 없다."""


def resize_opening(room: Room, opening_id: str, width_m: float | None = None, height_m: float | None = None,
                   sill_m: float | None = None, style: str | None = None, offset_m: float | None = None,
                   wall_id: str | None = None) -> Room:
    """문·창 하나의 폭(과 높이, 창 아래 높이, 창 종류)을 바꾼다. 가운데는 그대로 두고, 벽 끝·닿는 벽·옆 문·창에 걸리면
    같은 벽에서 가까운 빈자리로 조금 옮긴다. 들어갈 자리가 없으면 NoRoom.
    offset_m을 주면 벽을 따라 그 자리(벽 시작에서 문·창 시작까지)로 옮긴다. 걸리면 그 벽에서 가장 가까운 빈자리로.
    wall_id를 주면 그 벽의 offset_m 자리로 옮긴다 (3D에서 끌다가 다른 벽에 놓은 자리). 경첩·여는 쪽은 벽 방향 기준이라 비운다."""
    o = next((q for q in room.openings if q.opening_id == opening_id), None)
    if o is None:
        raise KeyError(opening_id)
    hop = wall_id is not None and wall_id != o.wall_id
    if hop:
        if offset_m is None:
            raise ValueError("offset")
        if not any(q.wall_id == wall_id for q in room.walls):
            raise KeyError(wall_id)
        o = o.model_copy(update={"wall_id": wall_id, "hinge": None, "swing": None})
    w = next((q for q in room.walls if q.wall_id == o.wall_id), None)
    new_w = o.width_m if width_m is None else float(width_m)
    new_h = o.height_m if height_m is None else float(height_m)
    sill = o.sill_m if sill_m is None else float(sill_m)
    if not (MIN_W_M - 1e-9 <= new_w <= MAX_W_M + 1e-9):
        raise ValueError("width")
    top = 3.0 if w is None else ((w.measured.height_m if w.measured else None) or w.scanned.height_m or 3.0)
    if not (MIN_H_M - 1e-9 <= new_h) or sill < 0 or sill + new_h > top + 1e-6:
        raise ValueError("height")
    off = o.offset_m + (o.width_m - new_w) / 2 if offset_m is None else float(offset_m)
    if w is not None:
        blocked, faces = [], []
        for other in room.walls:
            if other.wall_id == w.wall_id:
                continue
            for u in _touches(w, other):
                half = _thick(other) / 2
                faces.append((u - half, u + half))
                blocked.append((u - half - GAP_M, u + half + GAP_M))
        blocked += [(q.offset_m - GAP_M, q.offset_m + q.width_m + GAP_M) for q in room.openings
                    if q.wall_id == w.wall_id and q.opening_id != opening_id]
        # 지금 있는 칸 안에서만 넓힌다 (옆 문·창을 건너뛰어 딴 자리로 가지 않게)
        here = [(a, b) for a, b in _free(_len(w), blocked) if offset_m is not None or (a < o.offset_m + o.width_m and b > o.offset_m)]
        fit = _fit(o.model_copy(update={"offset_m": off, "width_m": new_w}), here)
        if fit is None:
            raise NoRoom(opening_id)
        off = fit
    new = o.model_copy(update={"offset_m": round(off, 3), "width_m": round(new_w, 3), "height_m": round(new_h, 3), "sill_m": round(sill, 3),
                               **({"style": None if style == "auto" else style} if style else {})})
    return room.model_copy(update={"openings": [new if q.opening_id == opening_id else q for q in room.openings]})


# ---- 스캔 가구끼리 겹친 것 ----
# RoomPlan 상자는 서로 파고든 채 온다 (키 큰 장을 꿰뚫은 윗장, 식탁 모서리에서 겹친 의자).
# 원래 겹치는 것(식탁 밑 의자, 장·상판 속 오븐·개수대·쿡탑)은 그대로 두고, 나머지는
# 같은 것을 두 번 읽었으면 하나만, 장끼리는 겹친 만큼 잘라 내고, 가구는 가장 조금 밀어 뗀다.
TOUCH_M = 0.02        # 이만큼까지 파고든 것은 스캔 오차로 본다
PUSH_MAX_M = 0.3      # 이보다 멀리 밀어야 하면 그대로 둔다 (스캔 자리에서 크게 벗어나지 않게)
PUSH_GAP_M = 0.01
CUT_MIN_M = 0.1       # 잘라서 이보다 얇게 남으면 그 자르기는 안 한다
FLOOR_M = 0.05        # 밑면이 이 안이면 바닥에 선 것 (밑을 잘라 띄우지 않는다)
PARALLEL_RAD = 0.05
BUILT_IN = frozenset({"oven", "stove", "sink", "dishwasher", "refrigerator", "washerDryer", "television"})
HOSTS = frozenset({"storage", "table"})


def _box(o: RoomObject) -> dict:
    from recommender.collide import _object
    return _object(o.model_dump())


def _allowed(a: RoomObject, b: RoomObject) -> bool:
    from recommender.collide import tucks
    ca, cb = a.category, b.category
    return (tucks(ca, cb) or {ca, cb} == {"stove", "oven"}
            or (ca in BUILT_IN and cb in HOSTS) or (cb in BUILT_IN and ca in HOSTS))


def _depth(a: dict, b: dict) -> float:
    """겹친 깊이: 평면에서 빼내야 할 거리와 위아래로 겹친 높이 중 작은 것. 0 이하면 안 겹친다"""
    from recommender.collide import penetration
    pen, _ = penetration(a, b)
    return min(pen, min(a["y1"], b["y1"]) - max(a["y0"], b["y0"]))


def object_overlaps(room: Room) -> list[tuple[str, str, float]]:
    """있을 수 없게 겹친 가구 쌍 (id, id, 깊이 m)"""
    objs = room.objects
    boxes = [_box(o) for o in objs]
    out = []
    for i in range(len(objs)):
        for j in range(i + 1, len(objs)):
            d = _depth(boxes[i], boxes[j])
            if d > TOUCH_M and not _allowed(objs[i], objs[j]):
                out.append((objs[i].object_id, objs[j].object_id, round(d, 3)))
    return out


def _vol(o: RoomObject) -> float:
    return o.bbox_m.w * o.bbox_m.h * o.bbox_m.d


def _twin(a: RoomObject, b: RoomObject) -> RoomObject | None:
    """같은 것을 두 번 읽었으면 지울 쪽 (작은 것)"""
    small, big = sorted((a, b), key=_vol)
    dims = lambda o: sorted((o.bbox_m.w, o.bbox_m.h, o.bbox_m.d))  # noqa: E731
    if a.category != b.category or any(s < 0.7 * g for s, g in zip(dims(small), dims(big))):
        return None
    near = math.dist((a.position[0], a.position[2]), (b.position[0], b.position[2])) <= 0.25 * max(small.bbox_m.w, small.bbox_m.d)
    return small if near else None


def _cut(x: RoomObject, y: RoomObject) -> tuple[float, RoomObject] | None:
    """장 x를 장 y와 안 겹치게 가장 적게 잘라 낸 모습과 잘라 낸 부피. 나란하지 않거나 자를 수 없으면 None"""
    turn = (y.yaw_rad - x.yaw_rad) % (math.pi / 2)
    if min(turn, math.pi / 2 - turn) > PARALLEL_RAD:
        return None
    ux, uz = math.cos(x.yaw_rad), math.sin(x.yaw_rad)
    vx, vz = -uz, ux
    dx, dz = y.position[0] - x.position[0], y.position[2] - x.position[2]
    yu = (math.cos(y.yaw_rad), math.sin(y.yaw_rad))
    yv = (-yu[1], yu[0])

    def reach(ax):  # y가 x의 축 ax 위에서 차지하는 구간
        c = dx * ax[0] + dz * ax[1]
        r = y.bbox_m.w / 2 * abs(yu[0] * ax[0] + yu[1] * ax[1]) + y.bbox_m.d / 2 * abs(yv[0] * ax[0] + yv[1] * ax[1])
        return c - r, c + r

    bb, (px, py, pz) = x.bbox_m, x.position
    y0, y1 = py - bb.h / 2, py + bb.h / 2
    oy0, oy1 = y.position[1] - y.bbox_m.h / 2, y.position[1] + y.bbox_m.h / 2
    best = None
    for ax, size, name in (((ux, uz), bb.w, "w"), ((vx, vz), bb.d, "d")):
        lo, hi = reach(ax)
        for a, b in ((hi, size / 2), (-size / 2, lo)):  # 앞쪽 끝을 자르거나 뒤쪽 끝을 자른다
            a, b = max(a, -size / 2), min(b, size / 2)
            if b - a < CUT_MIN_M:
                continue
            m = (a + b) / 2
            sizes = {"w": bb.w, "h": bb.h, "d": bb.d, name: round(b - a, 4)}
            new = x.model_copy(update={"bbox_m": BBox(**sizes),
                                       "position": (round(px + ax[0] * m, 4), py, round(pz + ax[1] * m, 4))})
            cost = (size - (b - a)) * _vol(x) / size
            if best is None or cost < best[0]:
                best = (cost, new)
    for a, b in ((y0, min(y1, oy0)), (max(y0, oy1) if y0 > FLOOR_M else y1, y1)):  # 위를 자르거나 (떠 있는 장만) 밑을 자른다
        if b - a < CUT_MIN_M:
            continue
        cost = (bb.h - (b - a)) * _vol(x) / bb.h
        if best is None or cost < best[0]:
            best = (cost, x.model_copy(update={"bbox_m": BBox(w=bb.w, h=round(b - a, 4), d=bb.d), "position": (px, round((a + b) / 2, 4), pz)}))
    return best


def _push(m: int, o: int, objs: list[RoomObject], walls: list[dict]) -> RoomObject | None:
    """objs[m]를 objs[o]에서 가장 조금 밀어 뗀 모습. 멀거나 벽·다른 가구에 걸리면 None"""
    from recommender.collide import penetration
    me, other = _box(objs[m]), _box(objs[o])
    pen, n = penetration(me, other)
    if n is None or pen + PUSH_GAP_M > PUSH_MAX_M:
        return None
    k = pen + PUSH_GAP_M
    x, h, z = objs[m].position
    moved = objs[m].model_copy(update={"position": (round(x + n[0] * k, 4), h, round(z + n[1] * k, 4))})
    after = _box(moved)
    for wb in walls:
        if penetration(after, wb)[0] > max(penetration(me, wb)[0], 0.0) + 1e-6:
            return None
    for i, q in enumerate(objs):
        if i != m and not _allowed(moved, q) and _depth(after, _box(q)) > TOUCH_M:
            return None
    return moved


def tidy_objects(room: Room) -> Room:
    """스캔 가구끼리 있을 수 없게 겹친 것을 바로잡는다. 바꿀 게 없으면 room을 그대로 돌려준다"""
    from recommender.collide import _walls
    if len(room.objects) < 2 or not object_overlaps(room):
        return room
    openings = [o.model_dump() for o in room.openings]
    walls = [b for w in room.walls for b in _walls(w.model_dump(), openings)]
    objs = list(room.objects)
    for _ in range(4 * len(objs)):
        idx = {o.object_id: i for i, o in enumerate(objs)}
        pairs = sorted(object_overlaps(room.model_copy(update={"objects": objs})), key=lambda p: -p[2])
        for ia, ib, _d in pairs:
            i, j = idx[ia], idx[ib]
            a, b = objs[i], objs[j]
            gone = _twin(a, b)
            if gone is not None:
                objs = [q for q in objs if q is not gone]
                break
            if a.category == b.category == "storage":
                cuts = [c for c in ((_cut(a, b), i), (_cut(b, a), j)) if c[0]]
                if cuts:
                    (_, new), k = min(cuts, key=lambda c: c[0][0])
                    objs[k] = new
                    break
                continue
            smaller = sorted(((i, j), (j, i)), key=lambda p: objs[p[0]].bbox_m.w * objs[p[0]].bbox_m.d)
            moved = next(((m, r) for m, o in smaller if (r := _push(m, o, objs, walls)) is not None), None)
            if moved:
                objs[moved[0]] = moved[1]
                break
        else:
            break
    return room if objs == list(room.objects) else room.model_copy(update={"objects": objs})
