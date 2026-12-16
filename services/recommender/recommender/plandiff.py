"""도면과 스캔이 다를 때 맞추기. 순수 계산 (지예, 2026-12-07).

벽의 구조와 크기는 도면이 정하고, 스캔은 그 위에 디테일과 물건을 더한다.
도면 기준 구조(planfit.plan_structure)로 만든 벽을 스캔에 견줘서
- 도면 벽은 스캔과 달라도 옮기지 않는다. 스캔에만 있는 벽은 달지 않고, 스캔에 없는 도면 벽도 빼지 않는다.
- 단, 스캔에서 뚫려 있는 곳을 도면 벽이 막으면 안 된다: 스캔 바닥이 지나가는 구간만 트인 곳(opening)으로 낸다.
- 벽마다 스캔이 실제로 본 구간(seen_m)을 적는다. 판정은 스캔이 못 본 구간을 '확인 필요'로 본다.
규칙은 docs/specs/fit-rules.md '도면과 스캔이 다를 때'와 같아야 한다.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

MATCH_M = 0.6      # 스캔 벽에서 이 안쪽의 나란한 도면 벽 면이면 같은 벽
PARALLEL_SIN = 0.05
OVERLAP = 0.5      # 스캔 벽 길이의 이만큼은 도면 벽과 겹쳐야 같은 벽
MIN_SCAN_M = 0.3   # 이보다 짧은 스캔 벽은 견주지 않는다 (벽 이음매 토막. 도면 벽이 나뉜 곳의 50 cm 조각은 견준다)
STEP_M = 0.05      # 도면 벽을 이 간격으로 잘라 뚫린 곳을 찾는다
JOINT_GAP_M = 0.06 # 와 닿는 도면 벽 면에서 트인 곳까지 남기는 틈
MIN_OPEN_M = 0.5   # 이보다 짧게 뚫린 구간은 내지 않는다 (벽 끝 토막)
DEFAULT_THICK_M = 0.1


@dataclass
class Result:
    walls: list
    openings: list
    diffs: list = field(default_factory=list)


def _dir(a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = math.hypot(dx, dy)
    return (dx / L, dy / L) if L > 1e-9 else (0.0, 0.0)


def _cross(u, v):
    return u[0] * v[1] - u[1] * v[0]


def _seg_dist(p, a, b):
    L2 = (b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2
    t = 0.0 if L2 < 1e-12 else max(0.0, min(1.0, ((p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1])) / L2))
    return math.dist(p, (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))


def _inside(p, poly):
    hit = False
    for i in range(len(poly)):
        (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % len(poly)]
        if (y1 > p[1]) != (y2 > p[1]) and p[0] < x1 + (p[1] - y1) * (x2 - x1) / (y2 - y1):
            hit = not hit
    return hit


def _match(sw, plan_walls, center):
    """스캔 벽 sw와 같은 도면 벽과, 그 벽을 왼쪽 법선 방향으로 밀 거리 (벽, 민 거리). 없으면 (None, None)"""
    su = _dir(sw.start, sw.end)
    sL = math.dist(sw.start, sw.end)
    mid = ((sw.start[0] + sw.end[0]) / 2, (sw.start[1] + sw.end[1]) / 2)
    best = (None, None)
    for w in plan_walls:
        u = _dir(w.start, w.end)
        if abs(_cross(u, su)) > PARALLEL_SIN:
            continue
        L = math.dist(w.start, w.end)
        t0 = (sw.start[0] - w.start[0]) * u[0] + (sw.start[1] - w.start[1]) * u[1]
        t1 = (sw.end[0] - w.start[0]) * u[0] + (sw.end[1] - w.start[1]) * u[1]
        if min(max(t0, t1), L) - max(min(t0, t1), 0.0) < OVERLAP * sL:
            continue
        n = (-u[1], u[0])
        dc = (mid[0] - w.start[0]) * n[0] + (mid[1] - w.start[1]) * n[1]  # 스캔 면이 도면 중심선에서 떨어진 거리
        h = (w.thickness_m or DEFAULT_THICK_M) / 2
        side = 1 if (center[0] - w.start[0]) * n[0] + (center[1] - w.start[1]) * n[1] >= 0 else -1
        s = dc - side * h  # 스캔 방 쪽 면이 스캔 면에 오도록 민 거리
        if abs(s) <= MATCH_M and (best[1] is None or abs(s) < abs(best[1])):
            best = (w, s)
    return best


def _open_spans(w, walls, scan_walls, scan_floors, seen):
    """도면 벽 w에서 스캔이 뚫려 있다고 본 구간들 [(시작, 끝)] (벽 start에서 m).
    다른 도면 벽이 와 닿는 자리(그 벽 두께 반 + JOINT_GAP_M)는 남긴다: 문·창 자리 바로잡기(worker.tidy)와 같은 틈"""
    L = math.dist(w.start, w.end)
    u = _dir(w.start, w.end)
    near = [sw for sw in scan_walls if abs(_cross(u, _dir(sw.start, sw.end))) <= PARALLEL_SIN]
    joined = [o for o in walls if o is not w and abs(_cross(u, _dir(o.start, o.end))) > PARALLEL_SIN]
    # 나란한 스캔 벽이 같은 벽으로 볼 거리(MATCH_M) 안이면 그 벽이 조금 비켜 찍힌 것이라 뚫지 않는다.
    # 짝지을 때(_match)는 겹친 길이도 보니, 길이가 달라 짝이 안 된 벽도 여기서 거른다 (우리 집 부엌 옆 벽, 2026-12-16)
    clear = (w.thickness_m or DEFAULT_THICK_M) / 2 + MATCH_M
    covered = []
    for sw in seen:
        ts = [(p[0] - w.start[0]) * u[0] + (p[1] - w.start[1]) * u[1] for p in (sw.start, sw.end)]
        covered.append((min(ts), max(ts)))
    spans, cur = [], None
    n = max(1, round(L / STEP_M))
    for i in range(n):
        t = (i + 0.5) * L / n
        p = (w.start[0] + u[0] * t, w.start[1] + u[1] * t)
        is_open = (any(_inside(p, f) for f in scan_floors) and not any(a <= t <= b for a, b in covered)
                   and all(_seg_dist(p, sw.start, sw.end) > clear for sw in near)
                   and all(_seg_dist(p, o.start, o.end) > (o.thickness_m or DEFAULT_THICK_M) / 2 + JOINT_GAP_M for o in joined))
        if is_open:
            cur = [i * L / n, (i + 1) * L / n] if cur is None else [cur[0], (i + 1) * L / n]
        elif cur is not None:
            spans.append(cur)
            cur = None
    if cur is not None:
        spans.append(cur)
    return [(a, b) for a, b in spans if b - a >= MIN_OPEN_M]


def reconcile(scan_walls, walls, openings, scan_floors) -> Result:
    """walls·openings: 도면 기준 구조(스캔 좌표). scan_walls: 스캔이 잰 방 쪽 면. scan_floors: 스캔 바닥 테두리들.

    벽은 그대로 두고 seen_m만 적는다. 스캔 바닥이 지나가는 도면 벽 구간은 트인 곳으로 내고, 그 구간에 걸친 도면 문·창은 그 트인 곳에 합친다."""
    from core.models import Opening

    xs = [q for w in scan_walls for q in (w.start, w.end)] or [(0.0, 0.0)]
    center = (sum(p[0] for p in xs) / len(xs), sum(p[1] for p in xs) / len(xs))
    seen: dict[str, list] = {}
    for sw in scan_walls:
        if math.dist(sw.start, sw.end) < MIN_SCAN_M:
            continue
        w, _ = _match(sw, walls, center)
        if w is not None:
            seen.setdefault(w.wall_id, []).append(sw)

    walls_out, cuts, gone = [], [], set()
    for w in walls:
        L = math.dist(w.start, w.end)
        u = _dir(w.start, w.end)
        span = (0.0, 0.0)
        ts = [(p[0] - w.start[0]) * u[0] + (p[1] - w.start[1]) * u[1] for sw in seen.get(w.wall_id, []) for p in (sw.start, sw.end)]
        if ts:
            span = (round(max(0.0, min(ts)), 3), round(min(L, max(ts)), 3))
        walls_out.append(w.model_copy(update={"seen_m": span}))
        mine = [o for o in openings if o.wall_id == w.wall_id]
        for k, (a, b) in enumerate(_open_spans(w, walls, scan_walls, scan_floors or [], seen.get(w.wall_id, []))):
            hit = [o for o in mine if min(b, o.offset_m + o.width_m) - max(a, o.offset_m) > 0]
            if any(o.type == "opening" and o.offset_m - a < MIN_OPEN_M and b - o.offset_m - o.width_m < MIN_OPEN_M for o in hit):
                continue  # 도면이 이미 터 둔 곳 (밖으로 나간 만큼은 따로 낼 길이가 못 된다): 스캔이 본 만큼으로 좁히지 않는다
            # 걸친 도면 문·창·트인 곳은 이 트인 곳이 된다. 도면에서 열려 있던 폭은 그대로 열어 둔다
            a = min([a] + [o.offset_m for o in hit])
            b = max([b] + [o.offset_m + o.width_m for o in hit])
            gone.update(o.opening_id for o in hit)
            cuts.append(Opening(opening_id=f"so{w.wall_id}_{k}", type="opening", wall_id=w.wall_id, offset_m=round(a, 4),
                                width_m=round(b - a, 4), height_m=w.scanned.height_m))
    return Result(walls_out, [o for o in openings if o.opening_id not in gone] + cuts)


GAPS_RULE = 2  # 트인 곳 규칙 판. 2: 나란한 스캔 벽이 같은 벽 거리 안이면 안 튼다 (2026-12-16). 예전 판으로 만든 집은 열 때 다시 본다


def stale_gaps(scan_walls, walls, openings, scan_floors) -> set:
    """예전 규칙으로 낸 트인 곳(id 'so…') 가운데 지금 규칙으로는 트지 않을 것들의 id.
    지금 규칙으로 같은 벽에 트일 구간과 겹치면 남긴다. 고객이 옮긴 벽·단 문·창은 보지 않는다 (새로 트지도 않는다)"""
    gaps = [o for o in openings if o.type == "opening" and o.opening_id.startswith("so")]
    if not gaps:
        return set()
    keep = reconcile(scan_walls, walls, [o for o in openings if o not in gaps], scan_floors).openings
    cuts = [o for o in keep if o.opening_id.startswith("so")]
    return {g.opening_id for g in gaps
            if not any(c.wall_id == g.wall_id and min(c.offset_m + c.width_m, g.offset_m + g.width_m) - max(c.offset_m, g.offset_m) > 0
                       for c in cuts)}
