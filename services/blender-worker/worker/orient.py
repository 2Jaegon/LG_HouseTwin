"""스캔 가구의 앞뒤 정하기.

RoomPlan 상자는 긴 변 방향만 알려 주고 어느 쪽이 앞인지는 없다. 그대로 두면 소파가 벽을 보고 앉고
의자가 식탁을 등진다. 사람이 가구를 놓는 방식대로 정한다:
- 의자는 가까운 식탁을 본다.
- 침대는 긴 변 방향으로 눕고 머리가 벽 쪽.
- 그 밖의 가구(소파·수납장 등)는 벽에 붙어 있으면 등을 벽에 댄다.
room.json의 yaw는 폭(w) 축 방향이고 정면은 (-sin yaw, cos yaw)다. 90° 돌릴 때는 폭과 깊이를 바꿔 적는다.
"""
from __future__ import annotations

import math
from collections.abc import Sequence

from core.models import BBox, RoomObject, Wall

NEAR_WALL_M = 0.6     # 등이 벽에서 이 안에 있으면 벽에 붙인 가구로 본다
TABLE_REACH_M = 1.0   # 의자가 식탁 가장자리에서 이 안에 있으면 그 식탁의 의자
BETTER_M = 0.05       # 이만큼은 더 가까워야 돌린다 (스캔 오차로 뒤집히지 않게)
SYMMETRIC = frozenset({"table"})  # 앞뒤가 없는 가구
DEEP_KINDS = frozenset({"bed", "toilet"})  # 긴 변이 깊이(앞뒤)인 가구·설비
WALL_BACKED_FIXTURES = frozenset({"toilet", "sink"})  # 정면이 벽 25cm 안에 박혀 있으면 거꾸로 잡힌 것
FRONT_BLOCKED_M = 0.25
FLIP_CLEAR_M = 0.35

Point = tuple[float, float]


def front_of(yaw: float) -> Point:
    return (-math.sin(yaw), math.cos(yaw))


def _centre(o: RoomObject) -> Point:
    return (o.position[0], o.position[2])


def _wall_dist(p: Point, walls: Sequence[Wall]) -> float:
    best = math.inf
    for w in walls:
        ax, ay, bx, by = *w.start, *w.end
        dx, dy = bx - ax, by - ay
        t = max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / ((dx * dx + dy * dy) or 1e-9)))
        best = min(best, math.hypot(p[0] - ax - dx * t, p[1] - ay - dy * t))
    return best


def _turned(o: RoomObject, quarters: int) -> RoomObject:
    """90°씩 quarters번 돌린 가구. 차지하는 자리는 그대로다."""
    if quarters % 4 == 0:
        return o
    yaw = math.atan2(math.sin(o.yaw_rad + quarters * math.pi / 2), math.cos(o.yaw_rad + quarters * math.pi / 2))
    b = o.bbox_m
    box = BBox(w=b.d, h=b.h, d=b.w) if quarters % 2 else b
    return o.model_copy(update={"yaw_rad": round(yaw, 4), "bbox_m": box})


def _edge_point(table: RoomObject, p: Point) -> Point:
    """식탁 네모에서 p와 가장 가까운 점 (p가 식탁 안이면 식탁 가운데)."""
    c, u, v = _centre(table), (math.cos(table.yaw_rad), math.sin(table.yaw_rad)), front_of(table.yaw_rad)
    rel = (p[0] - c[0], p[1] - c[1])
    a, b = rel[0] * u[0] + rel[1] * u[1], rel[0] * v[0] + rel[1] * v[1]
    ha, hb = table.bbox_m.w / 2, table.bbox_m.d / 2
    if abs(a) <= ha and abs(b) <= hb:
        return c
    a, b = max(-ha, min(ha, a)), max(-hb, min(hb, b))
    return (c[0] + u[0] * a + v[0] * b, c[1] + u[1] * a + v[1] * b)


def _face_table(chair: RoomObject, tables: Sequence[RoomObject]) -> RoomObject | None:
    c = _centre(chair)
    near = min(((math.dist(c, _edge_point(t, c)), t) for t in tables), key=lambda x: x[0], default=None)
    if near is None or near[0] > TABLE_REACH_M:
        return None
    target = _edge_point(near[1], c)
    to = (target[0] - c[0], target[1] - c[1])

    def toward(k: int) -> float:
        f = front_of(chair.yaw_rad + k * math.pi / 2)
        return f[0] * to[0] + f[1] * to[1]
    return _turned(chair, max(range(4), key=lambda k: (round(toward(k), 6), -k)))


def _back_to_wall(o: RoomObject, walls: Sequence[Wall], turns: Sequence[int]) -> RoomObject:
    def back_gap(k: int) -> float:
        t = _turned(o, k)
        f, c = front_of(t.yaw_rad), _centre(t)
        return _wall_dist((c[0] - f[0] * t.bbox_m.d / 2, c[1] - f[1] * t.bbox_m.d / 2), walls)
    best = min(turns, key=lambda k: (round(back_gap(k), 6), k))
    keep = turns[0]
    if best != keep and back_gap(best) <= NEAR_WALL_M and back_gap(best) + BETTER_M < back_gap(keep):
        return _turned(o, best)
    return _turned(o, keep)


def orient_objects(objects: Sequence[RoomObject], walls: Sequence[Wall]) -> list[RoomObject]:
    tables = [o for o in objects if o.category == "table"]
    out = []
    for o in objects:
        if o.category in SYMMETRIC:
            out.append(o)
        elif o.category == "chair":
            out.append(_face_table(o, tables) or _back_to_wall(o, walls, (0, 1, 2, 3)))
        elif o.category in DEEP_KINDS:  # 스캔은 긴 변을 폭으로 적는다. 침대·변기는 긴 변이 앞뒤(깊이)
            out.append(_back_to_wall(o, walls, (1, 3) if o.bbox_m.w > o.bbox_m.d else (0, 2)))
        else:
            out.append(_back_to_wall(o, walls, (0, 2)))
    return out


def fix_wall_facing_fixtures(objects: Sequence[RoomObject], walls: Sequence[Wall]) -> list[RoomObject]:
    """스캔 행렬이 있더라도 변기·세면대 앞코가 벽 바로 앞을 보고 뒤가 방 안으로 뚫려 있으면 180° 바로잡는다."""
    if not walls:
        return list(objects)
    out: list[RoomObject] = []
    for o in objects:
        if o.category in WALL_BACKED_FIXTURES:
            f, c = front_of(o.yaw_rad), _centre(o)
            hd = o.bbox_m.d / 2
            front_d = _wall_dist((c[0] + f[0] * hd, c[1] + f[1] * hd), walls)
            back_d = _wall_dist((c[0] - f[0] * hd, c[1] - f[1] * hd), walls)
            if front_d <= FRONT_BLOCKED_M and back_d > front_d + FLIP_CLEAR_M:
                out.append(_turned(o, 2))
                continue
        out.append(o)
    return out


# ---------- 스캔이 못 본 벽 ----------
BUILT_IN = frozenset({"storage", "refrigerator", "oven", "dishwasher", "washer_dryer"})  # 벽에 붙여 짓는 장·가전
CARCASS = frozenset({"storage"})  # 벽까지 깊이를 늘려도 되는 것: 장 몸통. 가전·설비는 제 치수가 있다
DEFAULT_DEPTH_M = 0.6  # RoomPlan이 깊이를 못 쟀을 때 채우는 값
DEPTH_TOL_M = 0.002
BEHIND_MAX_M = 0.8   # 등 뒤 틈이 이보다 넓으면 사람이 지나가는 통로다: 깊이가 기본값이어도 그대로 둔다
ROW_FRONT_M = 0.06   # 앞면이 이 안으로 맞으면 같은 줄
ROW_NEXT_M = 0.15    # 줄에서 옆 장과 이 안으로 붙어 있어야 같은 줄
ALONG_SIN = math.sin(math.radians(8.0))  # 등이 벽과 이 안으로 나란해야 그 벽을 등진 것
ON_WALL_SHARE = 0.4  # 가구 폭의 이만큼은 벽 길이 안에 있어야 그 벽 앞
MIN_WALL_M = 0.3


def _gap_behind(o: RoomObject, walls: Sequence[Wall]) -> float | None:
    """가구 등에서 등 뒤 벽의 안쪽 면까지 거리. 등진 벽이 없으면 None"""
    f, c, hw = front_of(o.yaw_rad), _centre(o), o.bbox_m.w / 2
    u = (math.cos(o.yaw_rad), math.sin(o.yaw_rad))
    back = (c[0] - f[0] * o.bbox_m.d / 2, c[1] - f[1] * o.bbox_m.d / 2)
    best = None
    for w in walls:
        dx, dy = w.end[0] - w.start[0], w.end[1] - w.start[1]
        L = math.hypot(dx, dy)
        if L < MIN_WALL_M or abs(dx * u[1] - dy * u[0]) > ALONG_SIN * L:
            continue
        if w.scanned.height_m is not None and w.scanned.height_m < o.position[1] - o.bbox_m.h / 2 + 0.1:
            continue  # 가구 밑에서 끝나는 낮은 벽 (상부장 아래 허리벽)
        t = ((c[0] - w.start[0]) * dx + (c[1] - w.start[1]) * dy) / L
        if min(t + hw, L) - max(t - hw, 0.0) < ON_WALL_SHARE * min(o.bbox_m.w, L):
            continue
        nx, ny = -dy / L, dx / L
        if nx * f[0] + ny * f[1] < 0:  # 법선이 가구 앞쪽(방 안)을 보게
            nx, ny = -nx, -ny
        skew = hw * abs(dx * u[1] - dy * u[0]) / L  # 살짝 틀어진 장은 벽 쪽 모서리가 먼저 닿는다
        gap = (back[0] - w.start[0]) * nx + (back[1] - w.start[1]) * ny - w.thickness_m / 2 - skew
        if gap > -0.01 and (best is None or gap < best):  # 닿아 있는 벽(반올림 오차로 살짝 음수)이 등 뒤 벽이다
            best = gap
    return best


def _same_row(o: RoomObject, seed: RoomObject) -> bool:
    """o가 seed와 같은 쪽을 보고 앞면을 맞춰 나란히 선 장인지 (위아래로 겹친 상부장 포함)"""
    f, fo = front_of(seed.yaw_rad), front_of(o.yaw_rad)
    if f[0] * fo[0] + f[1] * fo[1] < math.cos(math.radians(8.0)):
        return False
    rel = (o.position[0] - seed.position[0], o.position[2] - seed.position[2])
    ahead = rel[0] * f[0] + rel[1] * f[1] + o.bbox_m.d / 2 - seed.bbox_m.d / 2  # 두 앞면의 앞뒤 차이
    aside = abs(rel[0] * f[1] - rel[1] * f[0]) - o.bbox_m.w / 2 - seed.bbox_m.w / 2  # 옆으로 벌어진 틈
    return abs(ahead) <= ROW_FRONT_M and aside <= ROW_NEXT_M


def seat_on_wall(objects: Sequence[RoomObject], walls: Sequence[Wall]) -> list[RoomObject]:
    """스캔이 깊이를 못 잰 장(깊이가 RoomPlan 기본값 0.600 m)은 앞면을 그대로 두고 등 뒤 벽 안쪽 면까지 깊이를 늘린다.
    RoomPlan은 천장까지 닿는 장 뒤의 벽을 못 봐서 잰 것은 앞면뿐이다 (docs/scan3d/README.md). 폭·옆 자리·앞쪽은 그대로고,
    그 장과 앞면을 맞춰 한 줄로 선 장도 같이 늘린다. 스캔이 적은 깊이는 scan_depth_m에 남긴다. 안에 든 오븐·개수대는 건드리지 않는다."""
    gaps = {o.object_id: g for o in objects if o.category in CARCASS
            and (g := _gap_behind(o, walls)) is not None and 1e-4 < g < BEHIND_MAX_M}
    seeds = [o for o in objects if o.object_id in gaps and abs(o.bbox_m.d - DEFAULT_DEPTH_M) <= DEPTH_TOL_M]
    out = []
    for o in objects:
        if o.object_id not in gaps or not any(s is o or _same_row(o, s) for s in seeds):
            out.append(o)
            continue
        f, gap = front_of(o.yaw_rad), gaps[o.object_id]
        out.append(o.model_copy(update={
            "bbox_m": o.bbox_m.model_copy(update={"d": round(o.bbox_m.d + gap, 4)}),
            "position": (round(o.position[0] - f[0] * gap / 2, 4), o.position[1], round(o.position[2] - f[1] * gap / 2, 4)),
            "scan_depth_m": o.bbox_m.d}))
    return out


SIDE_MAX_M = 0.1     # 옆으로 이보다 깊이 묻힌 것은 그 벽 옆에 선 가구가 아니다: 그대로 둔다
SIDE_MIN_M = 0.002
TOUCH_M = 0.02       # 줄에서 이 안으로 붙어 있으면 같이 밀린다


def _reach(o: RoomObject, e: Point) -> float:
    """가구 가운데에서 e 방향으로 상자 끝까지 거리"""
    u, f = (math.cos(o.yaw_rad), math.sin(o.yaw_rad)), front_of(o.yaw_rad)
    return o.bbox_m.w / 2 * abs(u[0] * e[0] + u[1] * e[1]) + o.bbox_m.d / 2 * abs(f[0] * e[0] + f[1] * e[1])


def _buried_side(o: RoomObject, walls: Sequence[Wall]) -> Point | None:
    """옆면이 벽에 묻힌 가구를 벽 면까지 빼내는 이동 (dx, dz). 묻히지 않았으면 None"""
    u, c, hw, hd = (math.cos(o.yaw_rad), math.sin(o.yaw_rad)), _centre(o), o.bbox_m.w / 2, o.bbox_m.d / 2
    best = None
    for w in walls:
        dx, dy = w.end[0] - w.start[0], w.end[1] - w.start[1]
        L = math.hypot(dx, dy)
        if L < MIN_WALL_M or abs(dx * u[0] + dy * u[1]) > ALONG_SIN * L:  # 옆 벽은 가구 폭 방향과 직각
            continue
        if w.scanned.height_m is not None and w.scanned.height_m < o.position[1] - o.bbox_m.h / 2 + 0.1:
            continue
        t = ((c[0] - w.start[0]) * dx + (c[1] - w.start[1]) * dy) / L
        if min(t + hd, L) - max(t - hd, 0.0) < 0.05:
            continue
        nx, ny = -dy / L, dx / L
        s = (c[0] - w.start[0]) * nx + (c[1] - w.start[1]) * ny  # 벽 가운데 줄에서 가구 가운데까지
        pen = w.thickness_m / 2 + hw - abs(s)
        if SIDE_MIN_M < pen <= SIDE_MAX_M and (best is None or pen > best[0]):
            k = pen if s >= 0 else -pen
            best = (pen, (nx * k, ny * k))
    return best[1] if best else None


def clear_side_walls(objects: Sequence[RoomObject], walls: Sequence[Wall]) -> list[RoomObject]:
    """옆면이 벽에 조금 묻힌 붙박이 장·가전을 벽 면까지 옆으로 빼낸다. 밀리는 쪽에 붙어 선 줄과 그 안·위에 든 것도 같이 간다."""
    shift: dict[str, Point] = {}
    queue = []
    for o in objects:
        if o.category in BUILT_IN and (v := _buried_side(o, walls)) is not None:
            shift[o.object_id] = v
            queue.append(o)
    while queue:
        a = queue.pop()
        v = shift[a.object_id]
        s = math.hypot(*v)
        e, p = (v[0] / s, v[1] / s), (-v[1] / s, v[0] / s)
        for b in objects:
            if b.object_id in shift:
                continue
            rel = (b.position[0] - a.position[0], b.position[2] - a.position[2])
            along, across = rel[0] * e[0] + rel[1] * e[1], abs(rel[0] * p[0] + rel[1] * p[1])
            if across >= _reach(a, p) + _reach(b, p) - TOUCH_M:
                continue  # 같은 줄이 아니다
            gap = along - _reach(a, e) - _reach(b, e)
            if abs(along) < max(_reach(a, e), _reach(b, e)):  # 겹쳐 선 것 (장 안 오븐, 위 상부장)
                by = s
            elif along > 0 and -TOUCH_M <= gap < s:           # 밀리는 쪽 옆 칸
                by = s - max(gap, 0.0)
            else:
                continue
            shift[b.object_id] = (e[0] * by, e[1] * by)
            queue.append(b)
    return [o.model_copy(update={"position": (round(o.position[0] + shift[o.object_id][0], 4), o.position[1],
                                              round(o.position[2] + shift[o.object_id][1], 4))})
            if o.object_id in shift else o for o in objects]
