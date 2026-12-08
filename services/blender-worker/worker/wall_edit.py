"""도면 벽 확인: 고객이 잘못 읽힌 벽을 지우고 빠진 벽을 그린 대로 room.json을 고친다 (docs/specs/api.md '벽 확인').

새 벽의 두께·높이는 옆 벽을 따른다. 이어 그린 벽은 그 벽과 똑같이, 가로로 새로 막는 벽은 닿는 벽 가운데
가장 얇은 두께(칸막이)와 가장 높은 높이로 세운다.
스캔 + 도면 집은 도면을 다시 맞추면 벽을 새로 만들기 때문에, 고친 것을 도면 좌표로 적어 두고(log_edit) 다시 적용한다(replay).
"""
from __future__ import annotations

import math
import re
from statistics import median

from core.models import Room, ScannedDims, Wall

from .tidy import tidy_openings

DEFAULT_T, DEFAULT_H = 0.1, 2.4
SAME_LINE_M = 0.15   # 이만큼 안에서 같은 줄·같은 벽으로 본다
TOUCH_M = 0.05       # 벽 면에서 이 안이면 그 벽에 닿은 것
PARALLEL_SIN = 0.09  # 약 5°

Seg = tuple[tuple[float, float], tuple[float, float]]


def _off(p, a, b) -> tuple[float, float]:
    """선분 a→b 기준 점 p의 (따라간 거리, 옆으로 벗어난 거리)"""
    length = math.dist(a, b) or 1.0
    ux, uy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
    dx, dy = p[0] - a[0], p[1] - a[1]
    return dx * ux + dy * uy, abs(-dx * uy + dy * ux)


def _near(p, w: Wall) -> bool:
    length = math.dist(w.start, w.end)
    t, d = _off(p, w.start, w.end)
    reach = (w.thickness_m or DEFAULT_T) / 2 + TOUCH_M
    return d <= reach and -reach <= t <= length + reach


def _continues(w: Wall, a, b) -> bool:
    """벽 w를 같은 줄에서 이어 그린 것인가"""
    la, lb = math.dist(w.start, w.end), math.dist(a, b)
    if la < 1e-6 or lb < 1e-6:
        return False
    cross = (w.end[0] - w.start[0]) * (b[1] - a[1]) - (w.end[1] - w.start[1]) * (b[0] - a[0])
    if abs(cross) / (la * lb) > PARALLEL_SIN:
        return False
    return all(_off(p, w.start, w.end)[1] <= SAME_LINE_M for p in (a, b))


def _dims(walls: list[Wall], a, b) -> tuple[float, float]:
    touching = [w for w in walls if _near(a, w) or _near(b, w)]
    same = next((w for w in touching if _continues(w, a, b)), None)
    if same is not None:
        return same.thickness_m or DEFAULT_T, same.scanned.height_m
    if touching:
        return min(w.thickness_m or DEFAULT_T for w in touching), max(w.scanned.height_m for w in touching)
    if not walls:
        return DEFAULT_T, DEFAULT_H
    return median(w.thickness_m or DEFAULT_T for w in walls), median(w.scanned.height_m for w in walls)


def edit_walls(room: Room, remove: set[str], add: list[Seg], unseen: bool = False) -> tuple[Room, list[str]]:
    """벽을 지우고(그 벽의 문·창도) 새 벽을 세운다. (고친 집, 새 벽 id)를 돌려준다.

    unseen: 스캔 + 도면 집. 새 벽은 스캔이 본 적이 없는 벽(seen_m = 0, 0)이다."""
    used = [int(m[1]) for w in room.walls if (m := re.fullmatch(r"w(\d+)", w.wall_id))]
    n = max(used, default=0)
    keep = [w for w in room.walls if w.wall_id not in remove]
    taken = {w.wall_id for w in room.walls}
    new = []
    for a, b in add:
        a, b = (round(float(a[0]), 3), round(float(a[1]), 3)), (round(float(b[0]), 3), round(float(b[1]), 3))
        n += 1
        while f"w{n}" in taken:
            n += 1
        thick, height = _dims(keep + new, a, b)
        new.append(Wall(wall_id=f"w{n}", start=a, end=b, thickness_m=thick, seen_m=(0.0, 0.0) if unseen else None,
                        scanned=ScannedDims(length_m=round(math.dist(a, b), 3), height_m=height)))
    openings = [o for o in room.openings if o.wall_id not in remove]
    return tidy_openings(room.model_copy(update={"walls": keep + new, "openings": openings})), [w.wall_id for w in new]


def _covered(a, b, seg) -> bool:
    """선분 a-b가 seg 위에 놓이는가 (같은 벽을 나눠 다시 만든 조각도 포함)"""
    length = math.dist(seg[0], seg[1])
    return all(d <= SAME_LINE_M and -SAME_LINE_M <= t <= length + SAME_LINE_M
               for t, d in (_off(p, seg[0], seg[1]) for p in (a, b)))


def log_edit(log: dict | None, removed: list[Seg], added: list[Seg]) -> dict:
    """지금까지 고객이 지운 벽과 그린 벽. 직접 그린 벽을 다시 지우면 '그린 것'에서만 뺀다."""
    def row(s):
        return [[round(float(v), 3) for v in s[0]], [round(float(v), 3) for v in s[1]]]

    gone = list((log or {}).get("removed") or [])
    drawn = list((log or {}).get("added") or [])
    for s in removed:
        left = [d for d in drawn if not _covered(d[0], d[1], s)]
        if len(left) == len(drawn):
            gone.append(row(s))
        drawn = left
    return {"removed": gone, "added": drawn + [row(s) for s in added]}


def replay(room: Room, log: dict, at) -> tuple[Room, list[str], list[str]]:
    """다시 만든 벽에 고객이 고친 것을 다시 적용한다. at: 적어 둔 좌표 → 지금 집 좌표.

    (고친 집, 지운 벽 id, 새 벽 id)를 돌려준다."""
    gone = [(at(a), at(b)) for a, b in log.get("removed") or []]
    remove = [w.wall_id for w in room.walls if any(_covered(w.start, w.end, s) for s in gone)]
    room, added = edit_walls(room, set(remove), [(at(a), at(b)) for a, b in log.get("added") or []], unseen=True)
    return room, remove, added
