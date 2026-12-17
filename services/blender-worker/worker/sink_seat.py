"""하부장 안에 묻힌 얕은 개수대를 싱크대 칸으로 바꾼다.

스캔(RoomPlan)과 예전 도면 집은 개수대를 상판 높이에 걸친 얕은 상자(0.25 m 안팎)로 하부장 안에 따로 둔다.
3D 싱크대 모델은 하부장·상판·개수대·수전을 다 그리니, 그대로면 하부장 상판이 개수대를 덮어 수전만 보인다.
개수대가 든 하부장 자리를 싱크대 한 칸(바닥 ~ 상판)으로 바꾸고, 남은 하부장은 양옆·뒤 조각으로 남긴다.
"""
from __future__ import annotations

import math
from typing import Callable

from core.models import BBox, Room, RoomObject
from worker.orient import front_of

SHALLOW_M = 0.5      # 이보다 얕은 개수대는 상판에 파인 개수대만 잡힌 것
TOP_TOL_M = 0.06     # 개수대 윗면과 하부장 윗면이 이 안이면 그 하부장 상판에 파인 것
COUNTER_MAX_M = 1.1  # 허리 높이 하부장
FLOOR_TOL_M = 0.2    # 하부장 밑면이 바닥에서 이 안
UNIT_MIN_M = 0.8     # 싱크대 칸 최소 폭 (싱크볼 하나 + 양옆 턱)
EDGE_M = 0.05        # 개수대 둘레 턱 (폭·깊이 양쪽)
SCRAP_M = 0.15       # 이보다 좁게 남는 하부장 조각은 싱크대 칸에 붙인다
DEEP_M = 0.9         # 이보다 깊은 하부장(섬)은 개수대 쪽 앞 칸만 싱크대, 뒤는 하부장
UNIT_DEPTH_M = 0.6


def _frame(o: RoomObject):
    """o의 폭 축 u, 정면 축 v (평면 단위 벡터)"""
    return (math.cos(o.yaw_rad), math.sin(o.yaw_rad)), front_of(o.yaw_rad)


def _local(o: RoomObject, x: float, z: float):
    u, v = _frame(o)
    dx, dz = x - o.position[0], z - o.position[2]
    return dx * u[0] + dz * u[1], dx * v[0] + dz * v[1]


def _host(s: RoomObject, objects: list[RoomObject]) -> RoomObject | None:
    if s.category != "sink" or s.bbox_m.h >= SHALLOW_M:
        return None
    top = s.position[1] + s.bbox_m.h / 2
    for o in objects:
        if o.category != "storage" or o.bbox_m.h > COUNTER_MAX_M or o.position[1] - o.bbox_m.h / 2 > FLOOR_TOL_M:
            continue
        if abs(o.position[1] + o.bbox_m.h / 2 - top) > TOP_TOL_M:
            continue
        a, b = _local(o, s.position[0], s.position[2])
        if abs(a) <= o.bbox_m.w / 2 + 1e-6 and abs(b) <= o.bbox_m.d / 2 + 1e-6:
            return o
    return None


def _seat(s: RoomObject, o: RoomObject) -> list[RoomObject]:
    """o 안의 개수대 s → [하부장 조각들…, 싱크대 칸]"""
    u, v = _frame(o)
    W, D = o.bbox_m.w, o.bbox_m.d
    a, b = _local(o, s.position[0], s.position[2])
    across = abs(math.cos(s.yaw_rad - o.yaw_rad)) >= math.sqrt(0.5)  # 개수대 폭이 하부장 폭 축을 따른다
    sw, sd = (s.bbox_m.w, s.bbox_m.d) if across else (s.bbox_m.d, s.bbox_m.w)
    uw = max(UNIT_MIN_M, sw + 2 * EDGE_M)
    if uw >= W - SCRAP_M:
        u0, u1 = -W / 2, W / 2
    else:
        u0 = min(max(a - uw / 2, -W / 2), W / 2 - uw)
        u1 = u0 + uw
        u0 = -W / 2 if u0 + W / 2 < SCRAP_M else u0
        u1 = W / 2 if W / 2 - u1 < SCRAP_M else u1
    v0, v1 = -D / 2, D / 2
    if D > DEEP_M:  # 섬: 개수대가 있는 쪽 앞 칸만
        dd = max(UNIT_DEPTH_M, sd + 3 * EDGE_M)
        v0, v1 = (D / 2 - dd, D / 2) if b >= 0 else (-D / 2, -D / 2 + dd)

    def box(oid: str, cat: str, t0: float, t1: float, n0: float, n1: float, yaw: float) -> RoomObject:
        t, n = (t0 + t1) / 2, (n0 + n1) / 2
        x, z = o.position[0] + u[0] * t + v[0] * n, o.position[2] + u[1] * t + v[1] * n
        return o.model_copy(update={"object_id": oid, "category": cat, "yaw_rad": yaw, "position": (x, o.position[1], z),
                                    "bbox_m": BBox(w=t1 - t0, h=o.bbox_m.h, d=n1 - n0)})

    parts = []
    for t0, t1 in ((-W / 2, u0), (u1, W / 2)):  # 양옆 조각
        if t1 - t0 > 1e-9:
            parts.append((t0, t1, -D / 2, D / 2))
    for n0, n1 in ((-D / 2, v0), (v1, D / 2)):  # 뒤(또는 앞) 조각
        if n1 - n0 > 1e-9:
            parts.append((u0, u1, n0, n1))
    out = [box(o.object_id if i == 0 else f"{o.object_id}{chr(ord('b') + i - 1)}", "storage", *p, o.yaw_rad)
           for i, p in enumerate(parts)]
    if (u0, u1, v0, v1) == (-W / 2, W / 2, -D / 2, D / 2):
        unit = o.model_copy(update={"object_id": s.object_id, "category": "sink"})
    else:
        unit = box(s.object_id, "sink", u0, u1, v0, v1, o.yaw_rad if b >= 0 or D <= DEEP_M else o.yaw_rad + math.pi)
    return out + [unit.model_copy(update={"roomplan_id": s.roomplan_id, "lidar": s.lidar})]  # 싱크대 칸은 개수대의 RoomPlan id·룸스캔 값


def seat_sinks(room: Room, bath: Callable[[], set[str]] = set) -> Room:
    """하부장 안 얕은 개수대마다 그 자리를 싱크대 칸으로. 바꿀 게 없으면 room을 그대로 돌려준다.
    bath() = 욕실 세면대 id (세면대는 그대로 둔다). 바꿀 개수대가 있을 때만 부른다 (방 나누기가 무겁다)"""
    objects = list(room.objects)
    if not any(_host(s, objects) for s in objects):
        return room
    skip, changed = bath(), False
    groups = [list(g.object_ids) for g in room.joined_groups]
    for s in [s for s in objects if s.object_id not in skip]:
        host = _host(s, objects)
        if host is None:
            continue
        i = objects.index(host)
        made = _seat(s, host)
        objects = [x for x in objects[:i] + made + objects[i + 1:] if x is not s]
        for g in groups:  # 룸스캔 맞붙은 묶음: 떼어 낸 조각과 싱크대 칸도 하부장 자리에 같이 든다
            if host.object_id in g:
                k = g.index(host.object_id)
                g[k:k + 1] = [m.object_id for m in made if m.object_id == host.object_id or m.object_id not in g]
        changed = True
    if not changed:
        return room
    taken = [o.object_id for o in objects]
    if len(taken) != len(set(taken)):  # 조각 이름이 다른 물건과 겹치면 고치지 않는다 (id가 가리키는 것이 바뀌면 안 된다)
        return room
    return room.model_copy(update={"objects": objects, "joined_groups": [
        g.model_copy(update={"object_ids": ids}) for g, ids in zip(room.joined_groups, groups)]})
