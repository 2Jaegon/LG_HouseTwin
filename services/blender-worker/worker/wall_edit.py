"""도면 벽 확인: 고객이 잘못 읽힌 벽을 지우고 빠진 벽을 그린 대로 room.json을 고친다 (docs/specs/api.md '벽 확인').

새 벽의 두께·높이는 옆 벽을 따른다. 이어 그린 벽은 그 벽과 똑같이, 가로로 새로 막는 벽은 닿는 벽 가운데
가장 얇은 두께(칸막이)와 가장 높은 높이로 세운다.
스캔 + 도면 집은 도면을 다시 맞추면 벽을 새로 만들기 때문에, 고친 것을 도면 좌표로 적어 두고(log_edit) 다시 적용한다(replay).
"""
from __future__ import annotations

import math
import re
from statistics import median

from core.models import Opening, Room, ScannedDims, Wall

from .tidy import NoRoom, tidy_openings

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


DOOR_H, WINDOW_H, WINDOW_SILL = 2.1, 1.2, 0.9
HEAD_GAP = 0.05  # 문·창 위로 남기는 벽 (천장에 닿지 않게)


def _new_id(taken: set[str]) -> str:
    n = 1
    while f"c{n}" in taken:
        n += 1
    return f"c{n}"


REPLACE_M = 0.05  # 새로 넣은 문·창과 벽 따라 이만큼 넘게 겹친 원래 문·창은 바꾼다 (웹 walk.js replacedOpenings와 같은 값)


def edit_openings(room: Room, put: list[tuple] = (), take: set[str] = frozenset()) -> tuple[Room, list[str]]:
    """고객이 벽 확인에서 넣은 문·창을 세우고(put), 잘못 읽힌 문·창을 뺀다(take). (고친 집, 새 문·창 id).

    put: [(벽 id, "door" | "window", 벽 start에서 m, 폭 m)]. 벽 끝을 넘으면 안으로 들이고, 닿는 벽은 비켜
    가까운 빈자리로 조금 옮긴다(tidy). 같은 벽에서 REPLACE_M 넘게 겹친 원래 문·창은 새 것으로 바꾼다.
    들어갈 자리가 없으면 NoRoom, 없는 벽이면 KeyError."""
    walls = {w.wall_id: w for w in room.walls}
    openings = [o for o in room.openings if o.opening_id not in take]
    taken = {o.opening_id for o in room.openings}
    new = []
    for wid, kind, offset, width in put:
        if kind not in ("door", "window"):
            raise ValueError(kind)
        w = walls[wid]
        L, width = math.dist(w.start, w.end), float(width)
        if width > L:
            raise NoRoom(wid)
        top = ((w.measured.height_m if w.measured else None) or w.scanned.height_m or DEFAULT_H) - HEAD_GAP
        if kind == "door":
            sill, height = 0.0, min(DOOR_H, top)
        else:
            sill = min(WINDOW_SILL, max(0.0, top - WINDOW_H))
            height = min(WINDOW_H, top - sill)
        oid = _new_id(taken)
        taken.add(oid)
        new.append(Opening(opening_id=oid, type=kind, wall_id=wid, offset_m=round(min(max(float(offset), 0.0), L - width), 3),
                           width_m=round(width, 3), height_m=round(height, 3), sill_m=round(sill, 3),
                           hinge=None, swing=None))  # 여는 쪽은 모른다: 3D·평면도가 집 가운데 쪽으로 연다 (walk.js doorHang)
    # 이미 문·창이 있던 자리에 넣으면 새로 넣은 것이 그 자리를 차지한다 (지예, 2026-12-09): 벽 따라 겹친 원래 것은 뺀다
    openings = [o for o in openings if not any(n.wall_id == o.wall_id and min(n.offset_m + n.width_m, o.offset_m + o.width_m)
                                                   - max(n.offset_m, o.offset_m) > REPLACE_M for n in new)]
    fixed = tidy_openings(room.model_copy(update={"openings": openings + new}))
    left = {o.opening_id for o in fixed.openings}
    if any(o.opening_id not in left for o in new):
        raise NoRoom(next(o.wall_id for o in new if o.opening_id not in left))
    return fixed, [o.opening_id for o in new]


def opening_span(room: Room, o: Opening) -> Seg:
    """문·창이 벽 위에서 차지하는 두 끝 (집 좌표)"""
    w = room.wall(o.wall_id)
    L = math.dist(w.start, w.end) or 1.0
    at = lambda t: (w.start[0] + (w.end[0] - w.start[0]) * t / L, w.start[1] + (w.end[1] - w.start[1]) * t / L)  # noqa: E731
    return at(o.offset_m), at(o.offset_m + o.width_m)


def _covered(a, b, seg) -> bool:
    """선분 a-b가 seg 위에 놓이는가 (같은 벽을 나눠 다시 만든 조각도 포함)"""
    length = math.dist(seg[0], seg[1])
    return all(d <= SAME_LINE_M and -SAME_LINE_M <= t <= length + SAME_LINE_M
               for t, d in (_off(p, seg[0], seg[1]) for p in (a, b)))


def _mid(s) -> tuple[float, float]:
    return (s[0][0] + s[1][0]) / 2, (s[0][1] + s[1][1]) / 2


def log_edit(log: dict | None, removed: list[Seg], added: list[Seg], put: list = (), take: list[Seg] = ()) -> dict:
    """지금까지 고객이 지운 벽과 그린 벽, 넣은 문·창(put: (끝, 끝, 종류))과 뺀 문·창(take).
    직접 그린 벽·넣은 문을 다시 지우면 '그린 것'·'넣은 것'에서만 뺀다."""
    def row(s):
        return [[round(float(v), 3) for v in s[0]], [round(float(v), 3) for v in s[1]]]

    log = log or {}
    gone = list(log.get("removed") or [])
    drawn = list(log.get("added") or [])
    for s in removed:
        left = [d for d in drawn if not _covered(d[0], d[1], s)]
        if len(left) == len(drawn):
            gone.append(row(s))
        drawn = left
    doors = list(log.get("doors") or [])
    no_doors = list(log.get("no_doors") or [])
    for s in take:
        left = [d for d in doors if not _covered(_mid(d), _mid(d), s)]
        if len(left) == len(doors):
            no_doors.append(row(s))
        doors = left
    out = {"removed": gone, "added": drawn + [row(s) for s in added]}
    doors += [[*row((a, b)), kind] for a, b, kind in put]
    if doors or no_doors:
        out.update(doors=doors, no_doors=no_doors)
    if log.get("hangs"):
        out["hangs"] = log["hangs"]
    return out


_HINGE_END = {"start": "a", "end": "b", "both": "both"}


def log_hang(log: dict | None, span: Seg, hinge: str, swing: str) -> dict:
    """고객이 정한 문 여는 쪽. span: 문 두 끝(벽 start 쪽이 먼저, 도면 좌표). 경첩은 그 끝(a·b)으로, 여는 쪽은 a→b 기준으로 적는다.
    같은 문을 다시 정하면 앞의 것을 바꾼다."""
    log = dict(log or {})
    row = [[round(float(v), 3) for v in span[0]], [round(float(v), 3) for v in span[1]]]
    hangs = [h for h in log.get("hangs") or [] if not _covered(_mid(h), _mid(h), span)]
    log["hangs"] = hangs + [[*row, _HINGE_END[hinge], swing]]
    return log


def _apply_hangs(room: Room, hangs: list, at) -> Room:
    """적어 둔 여는 쪽을 가운데가 그 자리에 오는 문에 다시 단다. 다시 만든 벽이 거꾸로 가면 뒤집어 단다."""
    walls = {w.wall_id: w for w in room.walls}
    ops = list(room.openings)
    for a, b, end, swing in hangs:
        a, b = at(a), at(b)
        for i, o in enumerate(ops):
            w = walls.get(o.wall_id)
            if o.type != "door" or w is None or not _covered(_mid(opening_span(room, o)), _mid(opening_span(room, o)), (a, b)):
                continue
            same = _off(a, w.start, w.end)[0] <= _off(b, w.start, w.end)[0]
            hinge = "both" if end == "both" else ("start" if (end == "a") == same else "end")
            side = swing if same else {"left": "right", "right": "left"}[swing]
            ops[i] = o.model_copy(update={"hinge": hinge, "swing": side})
    return room.model_copy(update={"openings": ops})


def replay(room: Room, log: dict, at) -> tuple[Room, list[str], list[str]]:
    """다시 만든 벽에 고객이 고친 것을 다시 적용한다. at: 적어 둔 좌표 → 지금 집 좌표.

    (고친 집, 지운 벽 id, 새 벽 id)를 돌려준다."""
    gone = [(at(a), at(b)) for a, b in log.get("removed") or []]
    remove = [w.wall_id for w in room.walls if any(_covered(w.start, w.end, s) for s in gone)]
    room, added = edit_walls(room, set(remove), [(at(a), at(b)) for a, b in log.get("added") or []], unseen=True)
    # 문·창: 뺀 것은 가운데가 적어 둔 자리에 오는 것, 넣은 것은 두 끝이 놓이는 벽에 다시 넣는다 (벽이 없으면 건너뛴다)
    no = [(at(a), at(b)) for a, b in log.get("no_doors") or []]
    ids = {w.wall_id for w in room.walls}
    take = {o.opening_id for o in room.openings if o.wall_id in ids and
            any(_covered(_mid(opening_span(room, o)), _mid(opening_span(room, o)), s) for s in no)}
    if take:
        room, _ = edit_openings(room, take=take)
    for a, b, kind in log.get("doors") or []:
        a, b = at(a), at(b)
        w = next((w for w in room.walls if _covered(a, b, (w.start, w.end))), None)
        if w is None:
            continue
        t0, t1 = sorted((_off(a, w.start, w.end)[0], _off(b, w.start, w.end)[0]))
        try:
            room, _ = edit_openings(room, put=[(w.wall_id, kind, round(t0, 3), round(t1 - t0, 3))])
        except (NoRoom, ValueError):
            continue
    if log.get("hangs"):
        room = _apply_hangs(room, log["hangs"], at)
    return room, remove, added
