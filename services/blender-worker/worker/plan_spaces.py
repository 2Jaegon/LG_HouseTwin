"""도면 칸마다 적힌 방 이름을 room.json에 넣고, 이름이 발코니인 칸에는 바깥 통창을 낸다.

AI는 칸마다 무엇이 적혔는지만 읽는다(core/plan_read.py). 칸 모양과 창 자리는 여기서 코드가 정한다.
평면 좌표 (x, y)는 그림 오른쪽·아래가 +, 단위 m.
"""
from __future__ import annotations

import math

from core.models import Opening, Room, RoomLabel

from .rooms import _inside, find_rooms

BALCONY_WORDS = ("발코니", "베란다")
BALCONY_EDGE_M = 0.15     # 바깥 창을 벽 끝에서 이만큼 띄운다
MIN_BALCONY_WINDOW_M = 0.8


def cell_at(rooms: list[dict], p) -> dict | None:
    """p가 들어 있는 가장 작은 칸"""
    hit = [r for r in rooms if _inside(p, r["polygon"])]
    return min(hit, key=lambda r: r["area_m2"]) if hit else None


def balcony_windows(room: Room, sides: dict, balcony_ids: set[str], dims: dict) -> list[Opening]:
    """발코니 칸의 가장 긴 바깥쪽 변에 창이 하나도 없으면 통창을 낸다 (도면에 바깥 창을 안 그린 발코니).
    바깥쪽 변 = 벽의 이쪽 면은 발코니, 반대쪽 면은 어느 방도 아닌 곳"""
    by_id = {w.wall_id: w for w in room.walls}
    out: list[Opening] = []
    n = sum(o.type == "window" for o in room.openings)
    for rid in sorted(balcony_ids):
        best = None  # (벽, 시작 m, 끝 m)
        for wid, s in sides.items():
            L = math.dist(by_id[wid].start, by_id[wid].end)
            for side, other in (("left", "right"), ("right", "left")):
                for t0, t1, r in s.get(side, []):
                    if r != rid or any(u0 < t1 and t0 < u1 for u0, u1, _ in s.get(other, [])):
                        continue  # 반대쪽도 방이면 안쪽 벽
                    if best is None or (t1 - t0) * L > best[2] - best[1]:
                        best = (wid, t0 * L, t1 * L)
        if best is None:
            continue
        wid, a, b = best
        if any(o.wall_id == wid and o.offset_m < b and a < o.offset_m + o.width_m for o in room.openings + out):
            continue  # 도면에 창이 이미 있다
        width = b - a - 2 * BALCONY_EDGE_M
        if width < MIN_BALCONY_WINDOW_M:
            continue
        n += 1
        out.append(Opening(opening_id=f"win{n}", type="window", wall_id=wid, offset_m=round(a + BALCONY_EDGE_M, 3),
                           width_m=round(width, 3), **dims))
    return out


def apply_spaces(room: Room, spaces, x0: float, y0: float, balcony_dims: dict) -> Room:
    """도면 칸 읽은 것(spaces, mm. x0·y0 = room 원점)을 room에 넣는다: 방 이름 글자, 발코니 바깥 통창"""
    if not spaces:
        return room
    rooms, sides = find_rooms(room.walls)
    labels, balconies = [], set()
    for sp in spaces:
        at = (round((sp.x_mm - x0) / 1000, 3), round((sp.y_mm - y0) / 1000, 3))
        names = [n.strip() for n in sp.names if n.strip()]
        labels += [RoomLabel(text=n, at=at) for n in names]
        cell = cell_at(rooms, at)
        if cell is not None and any(w in n for n in names for w in BALCONY_WORDS):
            balconies.add(cell["room_id"])
    room = room.model_copy(update={"labels": labels})
    extra = balcony_windows(room, sides, balconies, balcony_dims)
    return room.model_copy(update={"openings": room.openings + extra}) if extra else room
