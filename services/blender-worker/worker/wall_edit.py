"""도면 벽 확인: 고객이 잘못 읽힌 벽을 지우고 빠진 벽을 그린 대로 room.json을 고친다 (docs/specs/api.md '벽 확인').

새 벽의 두께·높이는 옆 벽을 따른다. 이어 그린 벽은 그 벽과 똑같이, 가로로 새로 막는 벽은 닿는 벽 가운데
가장 얇은 두께(칸막이)와 가장 높은 높이로, 아무 데도 안 닿은 벽은 지금 집 높이로 세운다. 높이는 잰 값이 먼저다.
스캔 + 도면 집은 도면을 다시 맞추면 벽을 새로 만들기 때문에, 고친 것을 도면 좌표로 적어 두고(log_edit) 다시 적용한다(replay).
"""
from __future__ import annotations

import math
import re
from statistics import median

from core.models import Opening, Room, ScannedDims, Wall
from recommender.planfit import LOW_WALL_GAP_M

from .outline import floor_outline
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


SNAP_M = 0.25        # 새 벽 끝이 다른 벽 가운데 줄에서 이 안이면 그 줄 위로 붙인다 (웹 wallsnap.js REACH_M과 같은 값)
SNAP_SIN = 0.5       # 이만큼은 꺾여 만나는 벽에만 붙인다 (나란히 그린 벽은 그대로)


def _snap(p, other, walls: list[Wall]):
    """손으로 찍은 새 벽 끝 p를 가까운 벽 가운데 줄 위로(벽 끝 가까이면 그 끝점으로) 옮긴다.
    몇 cm 떠 있으면 ㄱ·T자 모서리에 세로 홈이 남았다 (지예 12-21). other: 새 벽 반대쪽 끝"""
    L = math.dist(p, other)
    if L < 1e-6:
        return p
    ux, uy = (other[0] - p[0]) / L, (other[1] - p[1]) / L
    best, gap = p, SNAP_M
    for w in walls:
        ex, ey = w.end[0] - w.start[0], w.end[1] - w.start[1]
        l2 = ex * ex + ey * ey
        if not l2 or abs(ux * ey - uy * ex) / math.sqrt(l2) < SNAP_SIN:
            continue
        t = max(0.0, min(1.0, ((p[0] - w.start[0]) * ex + (p[1] - w.start[1]) * ey) / l2))
        q = (round(w.start[0] + ex * t, 3), round(w.start[1] + ey * t, 3))
        if (d := math.dist(p, q)) < gap:
            best, gap = q, d
    return best


def _snapped(p, other, walls: list[Wall]):
    """p를 옆 벽에 붙이고, 옆으로 옮긴 만큼 반대쪽 끝도 옮겨 그린 방향(반듯함)을 지킨다"""
    q = _snap(p, other, walls)
    L = math.dist(p, other)
    if q == p or L < 1e-6:
        return p, other
    ux, uy = (other[0] - p[0]) / L, (other[1] - p[1]) / L
    dx, dy = q[0] - p[0], q[1] - p[1]
    along = dx * ux + dy * uy
    sx, sy = dx - along * ux, dy - along * uy
    return q, (round(other[0] + sx, 3), round(other[1] + sy, 3))


def _dims(walls: list[Wall], a, b) -> tuple[float, float]:
    touching = [w for w in walls if _near(a, w) or _near(b, w)]
    same = next((w for w in touching if _continues(w, a, b)), None)
    if same is not None:
        return same.thickness_m or DEFAULT_T, _height(same)
    if touching:
        return min(w.thickness_m or DEFAULT_T for w in touching), max(_height(w) for w in touching)
    if not walls:
        return DEFAULT_T, DEFAULT_H
    # 아무 데도 안 닿은 벽은 지금 집 높이(천장까지 닿는 벽 중 가장 낮은 높이, 난간·허리벽 빼고. walk.js ceilingHeight와 같은 규칙)
    hs = [_height(w) for w in walls]
    return median(w.thickness_m or DEFAULT_T for w in walls), min(h for h in hs if h >= max(hs) - LOW_WALL_GAP_M)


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
        was = a
        a, b = _snapped(a, b, keep + new)
        b, a = _snapped(b, a, keep + new) if a == was else (_snap(b, a, keep + new), a)  # 붙인 끝은 다시 안 옮긴다
        n += 1
        while f"w{n}" in taken:
            n += 1
        thick, height = _dims(keep + new, a, b)
        new.append(Wall(wall_id=f"w{n}", start=a, end=b, thickness_m=thick, seen_m=(0.0, 0.0) if unseen else None,
                        scanned=ScannedDims(length_m=round(math.dist(a, b), 3), height_m=height)))
    openings = [o for o in room.openings if o.wall_id not in remove]
    update = {"walls": keep + new, "openings": openings}
    if remove and not room.floor and not room.floors:
        # 바닥·천장은 벽이 닫는 모양을 따른다. 바깥벽을 지우면 그 방 바닥이 사라지니 지우기 전 모양을 바닥으로 남긴다.
        # shortcut: 남긴 뒤 벽을 더 바깥에 새로 세워도 바닥은 늘지 않는다. 그런 요청이 오면 그때 넓힌다.
        was, now = floor_outline(room.walls), floor_outline(keep + new)
        if was and (now is None or _ring_area(now) < _ring_area(was) - 0.01):
            update["floor"] = [(round(x, 3), round(y, 3)) for x, y in was]
    return tidy_openings(room.model_copy(update=update)), [w.wall_id for w in new]


def _ring_area(r) -> float:
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(r, list(r[1:]) + [r[0]]))) / 2


DOOR_H, WINDOW_H, WINDOW_SILL = 2.1, 1.2, 0.9
HEAD_GAP = 0.05  # 문·창 위로 남기는 벽 (천장에 닿지 않게)


def _new_id(taken: set[str]) -> str:
    n = 1
    while f"c{n}" in taken:
        n += 1
    return f"c{n}"


REPLACE_M = 0.05  # 새로 넣은 문·창과 벽 따라 이만큼 넘게 겹친 원래 문·창은 바꾼다 (웹 walk.js replacedOpenings와 같은 값)


def edit_openings(room: Room, put: list[tuple] = (), take: set[str] = frozenset(),
                  reserved: set[str] = frozenset()) -> tuple[Room, list[str]]:
    """고객이 벽 확인에서 넣은 문·창을 세우고(put), 잘못 읽힌 문·창을 뺀다(take). (고친 집, 새 문·창 id).

    put: [(벽 id, "door" | "window", 벽 start에서 m, 폭 m)]. 벽 끝을 넘으면 안으로 들이고, 닿는 벽은 비켜
    가까운 빈자리로 조금 옮긴다(tidy). 같은 벽에서 REPLACE_M 넘게 겹친 원래 문·창은 새 것으로 바꾼다.
    들어갈 자리가 없으면 NoRoom, 없는 벽이면 KeyError.
    reserved: 새 문·창이 받지 않을 번호 (지운 문·창 번호: 다시 받으면 새 것이 지운 것으로 숨는다)."""
    walls = {w.wall_id: w for w in room.walls}
    openings = [o for o in room.openings if o.opening_id not in take]
    taken = {o.opening_id for o in room.openings} | set(reserved)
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


def _lerp(a, b, t: float) -> tuple[float, float]:
    return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t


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


# ---- 발코니 확장: 벽 옮기기 · 벽 높이 (docs/superpowers/specs/2026-12-09-balcony-expand-design.md) ----
MAX_MOVE_M = 6.0
GONE_M = 0.05    # 줄어 이보다 짧아진 벽은 없앤다
MERGE_M = 0.05   # 옮긴 벽이 나란한 벽에서 이 안이면 합친다
MIN_OVERLAP_M = 0.1  # 나란한 벽과 길이가 이만큼 겹쳐야 그 벽을 지나가지 못한다 (웹 wallmove.js와 같다)
FLOOR_REACH_M = 0.2  # 바닥 테두리·영역 꼭짓점이 벽 가운데 줄에서 이만큼(+두께 반) 안이면 그 벽 위에 있다
OUTLINE_EDGE_M = 0.05  # 벽에서 이만큼 나간 점이 집 테두리 밖이면 그쪽으로는 못 간다 (테두리 위에 놓인 바깥벽)
OUTLINE_STEP_M = 0.25  # 벽을 따라 이 간격으로 테두리까지 거리를 잰다
OUTLINE_END_M = 0.01   # 벽 끝에서 이만큼 안쪽 점도 잰다 (끝에서 꺾인 테두리)
ON_OUTLINE_M = 0.15    # 문 가운데가 테두리(벽 가운데 줄) 변에서 이 안이고 그 변과 나란하면 바깥 벽의 문
ENTRY_NEAR_M = 3.0     # 도면의 '현관' 글자가 문 가운데에서 이 안이면 현관문
MIN_WALL_H, MAX_WALL_H = 0.1, 5.0
MIN_OPENING_H = 0.3


def _unit(w: Wall) -> tuple[float, float]:
    L = math.dist(w.start, w.end) or 1.0
    return (w.end[0] - w.start[0]) / L, (w.end[1] - w.start[1]) / L


def _parallel(a: Wall, b: Wall) -> bool:
    (ax, ay), (bx, by) = _unit(a), _unit(b)
    return abs(ax * by - ay * bx) <= PARALLEL_SIN


def outward(room: Room, wall_id: str) -> tuple[float, float]:
    """벽에 수직이고 집 가운데(모든 벽 끝점의 평균)에서 멀어지는 쪽. 웹(wallmove.js)과 같은 식"""
    w = room.wall(wall_id)
    ux, uy = _unit(w)
    n = (-uy, ux)
    pts = [q for x in room.walls for q in (x.start, x.end)]
    cx, cy = sum(q[0] for q in pts) / len(pts), sum(q[1] for q in pts) / len(pts)
    mx, my = (w.start[0] + w.end[0]) / 2, (w.start[1] + w.end[1]) / 2
    return n if (mx - cx) * n[0] + (my - cy) * n[1] >= 0 else (-n[0], -n[1])


def moved_points(points, w: Wall, delta) -> list[tuple[float, float]]:
    """벽 w 위에 있던 점(바닥 테두리·영역 꼭짓점)만 delta만큼 옮긴다"""
    L = math.dist(w.start, w.end)
    reach = (w.thickness_m or DEFAULT_T) / 2 + FLOOR_REACH_M
    out = []
    for p in points:
        t, d = _off(p, w.start, w.end)
        on = d <= reach and -reach <= t <= L + reach
        out.append((round(p[0] + delta[0], 3), round(p[1] + delta[1], 3)) if on else (p[0], p[1]))
    return out


def moved_ring(ring, w: Wall, delta) -> list[tuple[float, float]]:
    """바닥 테두리·영역 다각형: 벽 w를 따라 놓인 변(벽 길이 안에서 겹친 변)의 꼭짓점만 delta만큼 옮긴다.
    벽 끝에 모서리만 닿은 옆 방은 그대로 둔다 (지예 12-15: 그 모서리만 끌려가 집 밖까지 사다리꼴이 됐다)"""
    L = math.dist(w.start, w.end)
    reach = (w.thickness_m or DEFAULT_T) / 2 + FLOOR_REACH_M
    offs = [_off(p, w.start, w.end) for p in ring]
    along = [offs[i][1] <= reach and offs[i - 1][1] <= reach
             and min(L, max(offs[i][0], offs[i - 1][0])) - max(0.0, min(offs[i][0], offs[i - 1][0])) >= MIN_OVERLAP_M
             for i in range(len(ring))]  # 변 (i-1, i)
    return [(round(p[0] + delta[0], 3), round(p[1] + delta[1], 3)) if along[i] or along[(i + 1) % len(ring)] else (p[0], p[1])
            for i, p in enumerate(ring)]


def _overlap(w: Wall, s: Wall) -> float:
    """나란한 벽 s가 w와 길이 방향으로 겹친 길이 m (안 겹치면 0 이하)"""
    ta, tb = _off(s.start, w.start, w.end)[0], _off(s.end, w.start, w.end)[0]
    return min(math.dist(w.start, w.end), max(ta, tb)) - max(0.0, min(ta, tb))


def _point_on(w: Wall, p) -> tuple[float, float]:
    """벽 w 줄 위에서 점 p에 가장 가까운 점"""
    t, (ux, uy) = _off(p, w.start, w.end)[0], _unit(w)
    return w.start[0] + ux * t, w.start[1] + uy * t


def _seg_wall(w: Wall, a, b, **extra) -> Wall:
    a, b = (round(a[0], 3), round(a[1], 3)), (round(b[0], 3), round(b[1], 3))
    m = w.measured
    if m is not None and m.length_m is not None:  # 길이가 바뀌면 줄자 길이는 더 맞지 않는다 (높이는 남긴다)
        m = m.model_copy(update={"length_m": None}) if (m.height_m or m.depth_m) else None
    return w.model_copy(update={"start": a, "end": b, "measured": m,
                                "scanned": w.scanned.model_copy(update={"length_m": round(math.dist(a, b), 3)}), **extra})


BEYOND_MIN_M, BEYOND_MAX_M = 0.3, 30.0  # 너머를 볼 때 몇 cm 어긋나 겹친 벽(스캔·도면)은 건너뛴다


def _outer_wall(walls: list[Wall], w: Wall, s: Wall, c: float, n) -> bool:
    """나란한 벽 s(w에서 바깥쪽 n으로 c m)를 지나면 집 밖인가: 겹친 구간 가운데에서 더 나아가 만나는 벽이 없으면 바깥벽(새시).
    만나는 벽이 있으면 집 안 벽이라 지나갈 수 있다 (웹 wallmove.isOuterWall과 같다)."""
    L = math.dist(w.start, w.end)
    ux, uy = _unit(w)
    ta, tb = _off(s.start, w.start, w.end)[0], _off(s.end, w.start, w.end)[0]
    t = (max(0.0, min(ta, tb)) + min(L, max(ta, tb))) / 2
    k = 1.0 if c > 0 else -1.0
    px, py = w.start[0] + ux * t + n[0] * c, w.start[1] + uy * t + n[1] * c
    dx, dy = n[0] * k, n[1] * k
    for x in walls:
        if x.wall_id in (w.wall_id, s.wall_id):
            continue
        ex, ey = x.end[0] - x.start[0], x.end[1] - x.start[1]
        den = dx * ey - dy * ex
        if abs(den) < 1e-9:
            continue
        qx, qy = x.start[0] - px, x.start[1] - py
        r, v = (qx * ey - qy * ex) / den, (qx * dy - qy * dx) / den  # 반직선 위 거리, 벽 위 비율
        if BEYOND_MIN_M < r <= BEYOND_MAX_M and 0 <= v <= 1:
            return False
    return True


def _height(w: Wall) -> float:
    return (w.measured.height_m if w.measured is not None and w.measured.height_m else None) or w.scanned.height_m


def _raise_on(keep: list[Wall], openings: list[Opening], s_id: str, new: Wall, w: Wall, taken: set[str]):
    """옮긴 벽 w가 합쳐진 새시 s에서 그 벽이 온 자리(new)만 w 높이로 세운다. 벽 너머 새시는 원래 높이로 따로 남기고
    그 자리 문·창도 그 토막으로 (지예 12-15: 창 있는 벽을 발코니로 옮기니 허리 높이 새시 벽에 창만 들어갔다)
    → (벽들, 문·창, 새로 생긴 토막 id)"""
    s = next(x for x in keep if x.wall_id == s_id)
    h = _height(w)
    if h <= _height(s) + 1e-6:
        return keep, openings, []
    L, (ux, uy) = math.dist(s.start, s.end), _unit(s)
    at = lambda t: (s.start[0] + ux * t, s.start[1] + uy * t)  # noqa: E731
    ts = sorted(_off(p, s.start, s.end)[0] for p in (new.start, new.end))
    lo, hi = max(0.0, ts[0]), min(L, ts[1])
    mid = _seg_wall(s, at(lo), at(hi))
    mid = mid.model_copy(update={"scanned": mid.scanned.model_copy(update={"height_m": h}),
                                 "measured": mid.measured.model_copy(update={"height_m": h}) if mid.measured is not None and mid.measured.height_m else mid.measured})
    pieces, n = [(lo, hi, mid)], max([int(m[1]) for x in taken if (m := re.fullmatch(r"w(\d+)", x))], default=0)
    for a, b in ((0.0, lo), (hi, L)):
        if b - a >= GONE_M:
            n += 1
            while f"w{n}" in taken:
                n += 1
            pieces.append((a, b, _seg_wall(s, at(a), at(b), wall_id=f"w{n}")))
    out = []
    for o in openings:
        if o.wall_id == s_id:
            a, _, x = next((p for p in pieces if p[0] <= o.offset_m + o.width_m / 2 <= p[1]), pieces[0])
            o = o.model_copy(update={"wall_id": x.wall_id, "offset_m": round(o.offset_m - a, 3)})
        out.append(o)
    i = next(k for k, x in enumerate(keep) if x.wall_id == s_id)
    return keep[:i] + [p[2] for p in pieces] + keep[i + 1:], out, [p[2].wall_id for p in pieces[1:]]


def _inside(ring, p) -> bool:
    out = False
    for a, b in zip(ring, list(ring[1:]) + [ring[0]]):
        if (a[1] > p[1]) != (b[1] > p[1]) and p[0] < a[0] + (p[1] - a[1]) * (b[0] - a[0]) / (b[1] - a[1]):
            out = not out
    return out


def outline_reach(ring, w: Wall, n) -> float:
    """벽 w를 n 쪽으로 옮길 때 집 테두리 ring(벽 가운데 줄)을 넘지 않는 거리 m. 벽을 따라 여러 점에서 n 쪽으로 테두리까지 재어 가장 짧은 것.
    재는 점: 양 끝 1 cm 안쪽, 25 cm 간격, 벽 앞으로 들어온 테두리 꼭짓점 자리 (지예 12-16: 점 사이로 들어온 홈·끝의 꺾임을 놓쳤다).
    한 점이라도 테두리 위에서 바로 앞이 밖이면(바깥벽) 0. 벽 일부가 테두리 밖으로 삐져나온 곳(스캔 벽 끝)의 점은 보지 않는다.
    벽이 통째로 테두리 밖이면(예전에 밖으로 민 벽) 안으로 돌아오는 쪽으로만 간다. 웹 wallmove.outlineReach와 같다"""
    L, (ux, uy) = math.dist(w.start, w.end), _unit(w)
    edges = list(zip(ring, list(ring[1:]) + [ring[0]]))

    def hits(px, py):
        out = []
        for a, b in edges:
            ex, ey = b[0] - a[0], b[1] - a[1]
            den = n[0] * ey - n[1] * ex
            if abs(den) < 1e-12:
                continue
            qx, qy = a[0] - px, a[1] - py
            r, v = (qx * ey - qy * ex) / den, (qx * n[1] - qy * n[0]) / den
            if r > OUTLINE_EDGE_M and -1e-9 <= v <= 1 + 1e-9:
                out.append(r)
        return sorted(out)

    inset = min(OUTLINE_END_M, L / 4)
    k = max(2, math.ceil((L - 2 * inset) / OUTLINE_STEP_M) + 1)
    ts = {inset + (L - 2 * inset) * i / (k - 1) for i in range(k)}
    ts |= {t for t in (((q[0] - w.start[0]) * ux + (q[1] - w.start[1]) * uy) for q in ring) if inset < t < L - inset}
    best, inside, away = math.inf, False, math.inf
    for t in sorted(ts):
        px, py = w.start[0] + ux * t, w.start[1] + uy * t
        if not _inside(ring, (px + n[0] * OUTLINE_EDGE_M, py + n[1] * OUTLINE_EDGE_M)):
            if _inside(ring, (px - n[0] * OUTLINE_EDGE_M, py - n[1] * OUTLINE_EDGE_M)):
                return 0.0
            h = hits(px, py)  # 밖에 있는 점: 테두리로 들어갔다 다시 나가는 데까지. 안 만나면 멀어지는 쪽
            away = min(away, h[1] if len(h) > 1 else (math.inf if h else 0.0))
            continue
        inside = True
        best = min([best] + hits(px, py)[:1])
    return best if inside else away


def _on_outline(ring, a, b) -> bool:
    """문·창 자리 a→b가 집 테두리 위에 있다: 가운데가 테두리 변에서 ON_OUTLINE_M 안이고 그 변과 나란하다"""
    m, L0 = _mid((a, b)), math.dist(a, b) or 1.0
    ux, uy = (b[0] - a[0]) / L0, (b[1] - a[1]) / L0
    for p, q in zip(ring, list(ring[1:]) + [ring[0]]):
        L = math.dist(p, q)
        if L < 1e-9:
            continue
        ex, ey = (q[0] - p[0]) / L, (q[1] - p[1]) / L
        if abs(ux * ey - uy * ex) > PARALLEL_SIN:
            continue
        t, c = (m[0] - p[0]) * ex + (m[1] - p[1]) * ey, (m[0] - p[0]) * ey - (m[1] - p[1]) * ex
        if -ON_OUTLINE_M <= t <= L + ON_OUTLINE_M and abs(c) <= ON_OUTLINE_M:
            return True
    return False


def _outer_doors(room: Room, fixed: Room, ring, walls: set[str]) -> list[str]:
    """확장한 뒤 벽들(walls) 중 도면 바깥 테두리에 놓인 문. 거기엔 현관 말고 문이 있을 수 없다 (지예 12-17).
    현관문 = 옮기기 전에도 바깥 테두리에 있던 문. 도면에 '현관' 이름이 있으면 그 글자 가까이 있는 것만 (없으면 어느 문인지 몰라 남긴다)"""
    named = [x.at for x in room.labels if "현관" in x.text]
    before = {o.opening_id: o for o in room.openings}

    def entrance(o: Opening) -> bool:
        o0 = before.get(o.opening_id)
        if o0 is None or o0.wall_id is None or not any(x.wall_id == o0.wall_id for x in room.walls):
            return False
        span = opening_span(room, o0)
        return _on_outline(ring, *span) and (not named or any(math.dist(_mid(span), q) <= ENTRY_NEAR_M for q in named))

    return [o.opening_id for o in fixed.openings
            if o.type == "door" and o.wall_id in walls and _on_outline(ring, *opening_span(fixed, o)) and not entrance(o)]


def move_wall(room: Room, wall_id: str, distance_m: float, outline=None) -> tuple[Room, dict]:
    """벽 하나를 수직으로 distance_m 옮긴다 (+ = 바깥쪽, outward). 벽 id는 그대로.

    끝이 이 벽에 닿아 있던 나란하지 않은 벽은 그 끝이 따라와 늘고 준다 (나란한 다른 벽에도 닿아 있으면 그대로).
    같은 줄로 이어지던 벽과는 짧은 벽을 세워 잇는다. 0이 된 벽은 없애고, 반대로 넘어가면 ValueError.
    옮긴 벽이 나란한 벽 위에 겹치면(새시까지 민 것) 옮긴 벽은 없어지고 그 문·창은 그 벽으로 간다.
    outline: 집의 처음 바깥 테두리(벽 가운데 줄). 없으면 지금 벽으로 찾는다. 그 너머로 옮기면 ValueError("outside")
    (지예 12-16: 확장은 원래 바깥 벽 이상으로 넘어가지 않게).
    → (고친 집, {moved, stretched, removed, added, merged})"""
    w = room.wall(wall_id)
    d = float(distance_m)
    if not 0.001 <= abs(d) <= MAX_MOVE_M:
        raise ValueError("distance")
    nx, ny = outward(room, wall_id)
    ring = outline if outline is not None else floor_outline(room.walls)
    k = 1.0 if d > 0 else -1.0
    if ring:
        reach = outline_reach(ring, w, (nx * k, ny * k))
        if abs(d) > reach + MERGE_M or reach < 0.001:
            raise ValueError("outside")
        d = k * min(abs(d), reach)  # 붙여 주는 거리 안으로 조금 넘친 것은 테두리에 세운다
    snap = []  # 바깥벽(새시) 면 앞까지 밀었으면 그 줄로 합친다 (지예 12-15: 면에 붙어 새시가 그대로 남고 창만 따라갔다)
    for s in room.walls:
        if s.wall_id == wall_id or not _parallel(s, w) or _overlap(w, s) < MIN_OVERLAP_M:
            continue
        mid = ((s.start[0] + s.end[0]) / 2, (s.start[1] + s.end[1]) / 2)
        c, gap = (mid[0] - w.start[0]) * nx + (mid[1] - w.start[1]) * ny, ((w.thickness_m or DEFAULT_T) + (s.thickness_m or DEFAULT_T)) / 2
        if abs(c) > gap and c * d > 0 and 0 <= abs(c) - abs(d) <= gap + MERGE_M and _outer_wall(room.walls, w, s, c, (nx, ny)):
            snap.append(c)
    if snap:  # 가장 가까운 줄로 (새시 너머 몇 cm에 겹친 스캔 벽 줄로 붙으면 새시를 지나 집 밖으로 나간다)
        d = min(snap, key=abs)
    delta = (nx * d, ny * d)
    shift = lambda p: (p[0] + delta[0], p[1] + delta[1])  # noqa: E731
    others = [x for x in room.walls if x.wall_id != wall_id]
    walls: dict[str, Wall] = {x.wall_id: x for x in room.walls}
    walls[wall_id] = _seg_wall(w, shift(w.start), shift(w.end), measured=w.measured)
    stays = [x for x in others if _parallel(x, w)]
    for s in stays:  # 나란히 겹친 바깥벽(새시)은 그 줄까지만. 지나가면 집 밖으로 나간다. 집 안 벽은 지나간다 (웹 wallmove.moveRange와 같다)
        if _overlap(w, s) < MIN_OVERLAP_M:
            continue
        mid = ((s.start[0] + s.end[0]) / 2, (s.start[1] + s.end[1]) / 2)
        c = (mid[0] - w.start[0]) * nx + (mid[1] - w.start[1]) * ny
        if abs(c) <= ((w.thickness_m or DEFAULT_T) + (s.thickness_m or DEFAULT_T)) / 2:
            continue  # 몇 cm 어긋나 겹친 벽(스캔·도면)은 막지 않는다
        if ((c > 0 and d > c + MERGE_M) or (c < 0 and d < c - MERGE_M)) and _outer_wall(room.walls, w, s, c, (nx, ny)):
            raise ValueError("through")
    stretched, gone = [], []

    def onward(x: Wall, a, b, p, seen: list[str] | None = None) -> None:
        """옆 벽 x(a는 벽 끝을 따라 p로 가고 b는 그대로)를 줄인다. p가 b를 지나가면 x는 없어지고, 같은 줄로 b에서 이어지는
        벽이 있으면 그 벽을 이어서 줄인다 (지예: 옆 벽이 옆 발코니 벽이 닿는 자리에서 두 토막이라 양옆 발코니 줄에서 막혔다).
        이어 갈 벽은 이 줄에서 지나온 벽(seen)만 빼고 찾는다: 같은 자리에 겹쳐 그려진 옆 벽은 앞 벽이 이미 줄인 다음 토막을 또 따라간다
        (지예 12-15: 웹 wallmove.moveRange처럼. 전에는 없어진 벽을 다 빼서 '옆 벽 끝을 넘어가요'로 막혔다)."""
        seen = seen if seen is not None else []
        if math.dist(p, b) >= GONE_M and (b[0] - p[0]) * (b[0] - a[0]) + (b[1] - p[1]) * (b[1] - a[1]) > 0:
            walls[x.wall_id] = _seg_wall(x, p, b) if x.start == a else _seg_wall(x, b, p)
            stretched.append(x.wall_id)
            return
        gone.append(x.wall_id)
        seen.append(x.wall_id)
        if math.dist(p, b) < GONE_M:
            return
        if d < 0 and any(_near(b, s) and _overlap(w, s) >= MIN_OVERLAP_M for s in stays):
            raise ValueError("crossed")  # 안쪽으로 가다 이음매에 붙은 나란한 벽을 지나면 그 벽이 집 밖에 남는다 (바깥쪽이면 집 안에 남아 괜찮다)
        nxt = next(((y, e, f) for y in others if y not in stays and y.wall_id not in seen and _parallel(y, x)
                    for e, f in ((y.start, y.end), (y.end, y.start))
                    if math.dist(e, b) <= SAME_LINE_M and (f[0] - b[0]) * (b[0] - a[0]) + (f[1] - b[1]) * (b[1] - a[1]) > 0
                    and _off(p, y.start, y.end)[1] <= SAME_LINE_M), None)
        if nxt is None:
            raise ValueError("crossed")
        onward(*nxt, p, seen)

    for x in others:
        if x in stays:
            continue
        a, b = x.start, x.end
        follow = lambda p: _near(p, w) and not any(_near(p, s) for s in stays)  # noqa: E731
        na, nb = (shift(a) if follow(a) else a), (shift(b) if follow(b) else b)
        if (na, nb) == (a, b):
            continue
        if na != a and nb != b:  # 두 끝이 다 따라오면 통째로 옮긴다
            walls[x.wall_id] = _seg_wall(x, na, nb)
            stretched.append(x.wall_id)
            continue
        onward(x, *((a, b, na) if na != a else (b, a, nb)))
    # 같은 줄로 이어지던 벽과 벌어진 틈을 막는다
    used = [int(m[1]) for x in room.walls if (m := re.fullmatch(r"w(\d+)", x.wall_id))]
    n = max(used, default=0)
    added = []
    for e in (w.start, w.end):
        if not any(_continues(s, w.start, w.end) and min(math.dist(e, s.start), math.dist(e, s.end)) <= SAME_LINE_M for s in stays):
            continue
        # 그 틈에 벽이 이미 서 있으면(옆 방 벽) 세우지 않는다 (지예 12-15: 같은 자리 벽 둘이 다음 옮기기를 막았다)
        stand = [x for k, x in walls.items() if k != wall_id and k not in gone and abs(_unit(x)[0] * ny - _unit(x)[1] * nx) <= PARALLEL_SIN]  # 틈과 나란한 벽만
        if all(any(_covered(q, q, (x.start, x.end)) for x in stand) for q in (_lerp(e, shift(e), t / 10) for t in range(11))):
            continue
        n += 1
        while f"w{n}" in walls:
            n += 1
        jog = Wall(wall_id=f"w{n}", start=(round(e[0], 3), round(e[1], 3)), end=(round(shift(e)[0], 3), round(shift(e)[1], 3)),
                   thickness_m=w.thickness_m, seen_m=(0.0, 0.0) if w.seen_m is not None else None,
                   scanned=ScannedDims(length_m=round(abs(d), 3), height_m=w.scanned.height_m))
        walls[jog.wall_id] = jog
        added.append(jog.wall_id)
    new = walls[wall_id]
    into = next((s for s in stays if _off(new.start, s.start, s.end)[1] <= MERGE_M and _off(new.end, s.start, s.end)[1] <= MERGE_M
                 and _covered(new.start, new.end, (s.start, s.end))), None)
    merged = into is not None
    if merged:
        gone.append(wall_id)
    # 한 벽이 다 덮지 못해도(새시가 두 토막, 덕트 칸만큼 짧은 새시) 같은 줄에 겹친 나란한 벽은 겹친 만큼 옮긴 벽 하나로 남긴다.
    # 지예 (12-14): 기존 벽 자리로 벽을 옮겨 확장했는데 이전 벽이 남았다 (그 벽의 문 자리도 막혔다). 그 벽의 문·창은 옮긴 벽으로 온다
    L, laps, lapped = math.dist(new.start, new.end), [], set()
    for s in ([] if merged else stays):
        if max(_off(s.start, new.start, new.end)[1], _off(s.end, new.start, new.end)[1]) > MERGE_M:
            continue
        ta, tb = _off(s.start, new.start, new.end)[0], _off(s.end, new.start, new.end)[0]
        lo, hi = max(0.0, min(ta, tb)), min(L, max(ta, tb))
        if hi - lo < MIN_OVERLAP_M:
            continue
        laps.append((lo, hi))
        lapped.add(s.wall_id)
        out_t = min(ta, tb) if min(ta, tb) < -GONE_M else max(ta, tb) if max(ta, tb) > L + GONE_M else None
        if out_t is None:  # 옮긴 벽 안에 든다
            gone.append(s.wall_id)
            continue
        cut = _point_on(s, new.start if out_t < 0 else new.end)  # 옮긴 벽 끝 너머로 나간 쪽만 남긴다 (방향 그대로)
        walls[s.wall_id] = _seg_wall(s, s.start, cut) if (ta == out_t) else _seg_wall(s, cut, s.end)
        stretched.append(s.wall_id)
    on_new = lambda o: any(lo - SAME_LINE_M <= t <= hi + SAME_LINE_M  # noqa: E731
                           for t in [_off(_mid(opening_span(room, o)), new.start, new.end)[0]] for lo, hi in laps)
    # 문·창: 옮긴 벽은 offset 그대로, 늘고 준 벽은 집에서 제자리 (벽 start가 움직였으면 offset을 고친다)
    openings, came, joined = [], [], []
    keep = [walls[x.wall_id] for x in room.walls if x.wall_id not in gone] + [walls[a] for a in added]
    for o in room.openings:
        if o.wall_id in lapped and on_new(o):
            a, b = opening_span(room, o)
            t = min(_off(a, new.start, new.end)[0], _off(b, new.start, new.end)[0])
            openings.append(o.model_copy(update={"wall_id": wall_id, "offset_m": round(t, 3)}))
            joined.append(openings[-1])
            continue
        if o.wall_id in gone:
            # 줄어 없어진 옆벽의 문·창은 늘어나 그 자리를 덮은 벽으로 옮겨 간다. 합친 벽의 문·창은 새시로 간다
            # (지예: 창까지 없어졌다. 12-16: 문도 사라졌다. 전에는 발코니로 나가던 문이라 없앴다)
            a, b = opening_span(room, o)
            if o.wall_id == wall_id:
                a, b, host = shift(a), shift(b), into
            else:
                host = next((x for x in keep if _covered(a, b, (x.start, x.end))), None)
            if host is not None:
                t = min(_off(a, host.start, host.end)[0], _off(b, host.start, host.end)[0])
                openings.append(o.model_copy(update={"wall_id": host.wall_id, "offset_m": round(t, 3)}))
                if o.wall_id == wall_id:
                    came.append(openings[-1])
            continue
        if o.wall_id in stretched:
            old, cur = room.wall(o.wall_id), walls[o.wall_id]
            p = opening_span(room, o)[0]
            t = _off(p, cur.start, cur.end)[0]
            same_dir = _unit(old)[0] * _unit(cur)[0] + _unit(old)[1] * _unit(cur)[1] > 0
            o = o.model_copy(update={"offset_m": round(t if same_dir else t - o.width_m, 3)})
        openings.append(o)
    def lap(a: Opening, b: Opening) -> bool:  # 같은 벽에서 벽 따라 겹친다
        return a.wall_id == b.wall_id and min(a.offset_m + a.width_m, b.offset_m + b.width_m) - max(a.offset_m, b.offset_m) > REPLACE_M

    def has(xs, o) -> bool:
        return any(o is x for x in xs)

    # 새시로 옮겨 온 창이 새시의 원래 문·창과 겹치면 옮겨 온 창이 그 자리를 차지한다 (edit_openings와 같은 규칙).
    # 옮겨 온 문은 그 자리의 원래 문·창에 자리를 내준다 (바깥 창을 문으로 지우지 않는다)
    stay = [o for o in openings if not has(came, o)]
    won = [n for n in came if n.type == "window" or not any(lap(n, o) for o in stay)]
    openings = [o for o in openings if has(won, o) or (has(stay, o) and not any(lap(n, o) for n in won))]
    # 겹친 벽에서 온 문·창과 옮긴 벽 것이 겹치면: 옮긴 벽의 창이 그 자리를 차지하고, 옮긴 벽의 문은 자리를 내준다
    own = [o for o in openings if o.wall_id == wall_id and not has(joined, o)]
    yield_ = [o for o in own if o.type != "window" and any(lap(o, j) for j in joined)]
    own = [o for o in own if not has(yield_, o)]
    openings = [o for o in openings if not has(yield_, o) and (not has(joined, o) or not any(lap(n, o) for n in own))]
    merged = merged or bool(laps)
    floor = moved_ring(room.floor, w, delta) if room.floor else room.floor
    floors = [moved_ring(r, w, delta) for r in room.floors] if room.floors else room.floors
    if into is not None:
        keep, openings, more = _raise_on(keep, openings, into.wall_id, new, w, {x.wall_id for x in keep})
        added += more
    # 옮긴 벽 끝이 옆 벽의 문 자리에 닿으면 그 벽 빈자리로 비킨다: 멀어도 지우지 않는다 (지예 12-16: 확장하면 문이 사라졌다)
    fixed = tidy_openings(room.model_copy(update={"walls": keep, "openings": openings, "floor": floor, "floors": floors}), max_shift=math.inf)
    dropped = _outer_doors(room, fixed, ring, {wall_id, *lapped, *([into.wall_id] if into is not None else [])}) if ring else []
    if dropped:
        fixed = fixed.model_copy(update={"openings": [o for o in fixed.openings if o.opening_id not in dropped]})
    return fixed, {"dropped_doors": dropped, "moved": wall_id, "delta": [round(delta[0], 3), round(delta[1], 3)], "stretched": stretched,
                   "removed": list(dict.fromkeys(gone)), "added": added, "merged": merged, "merged_into": into.wall_id if into is not None else None,
                   "absorbed": sorted(lapped)}


def set_wall_height(room: Room, wall_id: str, height_m: float) -> tuple[Room, list[str]]:
    """벽 높이를 바꾼다 (허리벽·난간벽, 발코니를 막는 벽). 벽 위로 나가는 문·창은 줄이고, 30 cm도 안 남으면 뺀다.
    → (고친 집, 뺀 문·창 id)"""
    w = room.wall(wall_id)
    h = round(float(height_m), 3)
    if not MIN_WALL_H <= h <= MAX_WALL_H:
        raise ValueError("height")
    m = w.measured.model_copy(update={"height_m": None}) if w.measured and w.measured.height_m else w.measured
    walls = [x.model_copy(update={"scanned": x.scanned.model_copy(update={"height_m": h}), "measured": m}) if x.wall_id == wall_id else x
             for x in room.walls]
    top = h - HEAD_GAP
    openings, gone = [], []
    for o in room.openings:
        if o.wall_id == wall_id and o.sill_m + o.height_m > top:
            if top - o.sill_m < MIN_OPENING_H:
                gone.append(o.opening_id)
                continue
            o = o.model_copy(update={"height_m": round(top - o.sill_m, 3)})
        openings.append(o)
    return room.model_copy(update={"walls": walls, "openings": openings}), gone
