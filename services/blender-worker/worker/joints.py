"""도면으로 만든 벽을 다른 벽이 와 닿거나 가로지르는 자리에서 나눈다.

도면 치수는 벽이 만나는 자리 사이를 잰다(5,000 · 5,970 …). 벽 한 장이 그 자리를 지나 이어져 있으면
화면에 뜨는 벽 길이(벽 재기 등)가 도면의 어느 숫자와도 맞지 않는다(예: 5,000 + 5,970 = 10,970 한 장).
그래서 나눠서 한 장 = 치수 한 칸이 되게 한다. 문·창이 걸친 자리는 나누지 않는다 (창이 두 벽에 걸칠 수 없다).
"""
from __future__ import annotations

import math

from core.models import Room, ScannedDims, Wall

from worker.tidy import _len, _touches

END_M = 0.05  # 벽 끝에서 이보다 가까운 자리는 나누지 않는다 (모서리)
STUB_M = 0.15  # 마지막 만나는 자리를 이만큼 못 되게 지나 아무 데도 안 닿고 끝나면 그림에서 삐져나온 것: 잘라낸다


def _cuts(w: Wall, room: Room) -> list[float]:
    L = _len(w)
    us = sorted({round(u, 3) for o in room.walls if o.wall_id != w.wall_id for u in _touches(w, o) if END_M < u < L - END_M})
    mine = [o for o in room.openings if o.wall_id == w.wall_id]
    us = [u for u in us if not any(o.offset_m < u < o.offset_m + o.width_m for o in mine)]
    out: list[float] = []
    for u in us:  # 두꺼운 벽 양쪽 면처럼 거의 같은 자리는 하나로
        if not out or u - out[-1] > END_M:
            out.append(u)
    return out


def _free_end(w: Wall, room: Room, at_start: bool) -> bool:
    L = _len(w)
    return not any((u <= END_M) if at_start else (u >= L - END_M)
                   for o in room.walls if o.wall_id != w.wall_id for u in _touches(w, o))


def split_at_joints(room: Room) -> Room:
    pieces: list[Wall] = []
    spans: dict[str, list[tuple[float, int]]] = {}  # 원래 벽 id → (조각 시작 u, pieces 번호)
    for w in room.walls:
        L = _len(w)
        inner = _cuts(w, room)
        cuts = [0.0, *inner, L]
        if inner and inner[0] < STUB_M and _free_end(w, room, True):
            cuts = cuts[1:]
        if inner and L - inner[-1] < STUB_M and _free_end(w, room, False):
            cuts = cuts[:-1]
        ux, uy = ((w.end[0] - w.start[0]) / L, (w.end[1] - w.start[1]) / L) if L > 1e-9 else (0.0, 0.0)

        def at(u: float) -> tuple[float, float]:
            return (round(w.start[0] + ux * u, 3), round(w.start[1] + uy * u, 3))

        for a, b in zip(cuts, cuts[1:]):
            s, e = (w.start if a == 0 else at(a)), (w.end if b == L else at(b))
            spans.setdefault(w.wall_id, []).append((a, len(pieces)))
            pieces.append(w.model_copy(update={
                "start": s, "end": e, "seen_m": w.seen_m if len(cuts) == 2 else None,
                "scanned": ScannedDims(length_m=round(math.dist(s, e), 3), height_m=w.scanned.height_m)}))
    if len(pieces) == len(room.walls) and all(p.start == w.start and p.end == w.end for p, w in zip(pieces, room.walls)):
        return room
    ids = [f"w{n}" for n in range(1, len(pieces) + 1)]
    walls = [p.model_copy(update={"wall_id": ids[i]}) for i, p in enumerate(pieces)]
    openings = []
    for o in room.openings:
        if o.wall_id not in spans:
            openings.append(o)
            continue
        ps = spans[o.wall_id]
        a, i = next((s for s in reversed(ps) if s[0] <= o.offset_m + 1e-9), ps[0])
        openings.append(o.model_copy(update={"wall_id": ids[i], "offset_m": round(max(0.0, o.offset_m - a), 3)}))
    return room.model_copy(update={"walls": walls, "openings": openings})


def _same_line(a: Wall, b: Wall) -> tuple[bool, bool] | None:
    """a.end == b.start처럼 이어지고 한 줄이면 (a를 뒤집어야 하는지, b를 뒤집어야 하는지). 아니면 None"""
    for ra in (False, True):
        for rb in (False, True):
            a0, a1 = (a.end, a.start) if ra else (a.start, a.end)
            b0, b1 = (b.end, b.start) if rb else (b.start, b.end)
            if math.dist(a1, b0) > 1e-3:
                continue
            ux, uy = a1[0] - a0[0], a1[1] - a0[1]
            vx, vy = b1[0] - b0[0], b1[1] - b0[1]
            la, lb = math.hypot(ux, uy), math.hypot(vx, vy)
            if la > 1e-9 and lb > 1e-9 and (ux * vx + uy * vy) / (la * lb) > 0.9999:
                return ra, rb
    return None


def _flipped(o, length: float):
    """벽 방향을 뒤집었을 때의 문·창: 자리는 반대 끝에서, 경첩·열리는 쪽도 반대"""
    swap = {"start": "end", "end": "start", "left": "right", "right": "left"}
    return o.model_copy(update={"offset_m": round(length - o.offset_m - o.width_m, 3),
                                "hinge": swap.get(o.hinge, o.hinge), "swing": swap.get(o.swing, o.swing)})


def rejoin(room: Room, at: list | None = None) -> Room:
    """split_at_joints의 반대: 이어진 한 줄 두 조각 사이에 이제 닿는 벽이 없으면(사이 벽을 뺐으면) 다시 한 장으로.
    at을 주면 그 점들(뺀 벽의 끝)에서만 잇는다 (도면에 원래 따로 그려진 벽은 그대로). 두께·높이가 다르면 다른 벽이라 그대로 둔다."""
    walls, openings = list(room.walls), list(room.openings)
    changed = True
    while changed:
        changed = False
        for i, a in enumerate(walls):
            for j, b in enumerate(walls):
                if i == j or a.thickness_m != b.thickness_m or a.scanned.height_m != b.scanned.height_m:
                    continue
                how = _same_line(a, b)
                if how is None:
                    continue
                ra, rb = how
                joint = a.start if ra else a.end
                if at is not None and not any(math.dist(joint, p) <= 1e-3 for p in at):
                    continue
                if sum(1 for w in walls if math.dist(w.start, joint) <= 1e-3 or math.dist(w.end, joint) <= 1e-3) > 2 or any(
                        u for w in walls if w is not a and w is not b for u in _touches(a, w) if abs(u - (0 if ra else _len(a))) <= END_M):
                    continue
                la = _len(a)
                s, e = (a.end if ra else a.start), (b.start if rb else b.end)
                new = a.model_copy(update={"start": s, "end": e, "seen_m": None,
                                           "scanned": ScannedDims(length_m=round(math.dist(s, e), 3), height_m=a.scanned.height_m)})
                lb = _len(b)
                moved = []
                for o in openings:
                    if o.wall_id == a.wall_id and ra:
                        o = _flipped(o, la)
                    elif o.wall_id == b.wall_id:
                        o = _flipped(o, lb) if rb else o
                        o = o.model_copy(update={"wall_id": a.wall_id, "offset_m": round(la + o.offset_m, 3)})
                    moved.append(o)
                openings = moved
                walls = [new if k == i else w for k, w in enumerate(walls) if k != j]
                changed = True
                break
            if changed:
                break
    return room.model_copy(update={"walls": walls, "openings": openings}) if len(walls) != len(room.walls) else room
