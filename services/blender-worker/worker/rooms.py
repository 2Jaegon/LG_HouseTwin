"""방 나누기: 벽으로 닫힌 칸 하나가 방 하나다. 벽지는 방마다 따로 칠한다.

벽 끝이 조금 떨어져 있어도(TOL 이내) 이어진 것으로 보고, 다른 벽 중간에 붙은 벽 끝에서는 그 벽을 나눈다.
벽 하나에는 두 면이 있다. 벽 start→end 방향으로 서서 왼쪽 면(left)과 오른쪽 면(right)이 각각 어느 방을 보는지 정한다.
긴 벽이 방 여러 개에 걸치면 구간마다 따로 적는다. 닫힌 칸에 안 들어가는 벽(끝이 떠 있는 벽)은 면 앞쪽이 들어 있는 방을 본다.
"""
from __future__ import annotations

import hashlib
import math
import re

from .outline import MIN_AREA, TOL, _area, crossings

PROBE_M = 0.2  # 떠 있는 벽: 면에서 이만큼 앞이 어느 방인지 본다

# 방 이름 단서: 그 방에 있는 가구·가전 종류
CLUES = [
    ("욕실", {"toilet", "bathtub", "bidet"}),
    ("주방", {"refrigerator", "stove", "oven", "sink", "dishwasher", "cooktop", "range", "hood", "kimchi"}),
    ("침실", {"bed"}),
    ("거실", {"sofa", "television", "tvstand", "tv"}),
]


def _graph(walls, tol):
    nodes: list[tuple[float, float]] = []

    def nid(p) -> int:
        for i, q in enumerate(nodes):
            if math.hypot(p[0] - q[0], p[1] - q[1]) <= tol:
                return i
        nodes.append((float(p[0]), float(p[1])))
        return len(nodes) - 1

    ends = [(nid(w.start), nid(w.end)) for w in walls]
    for p in crossings(walls):
        nid(p)
    edges: dict[tuple[int, int], int] = {}  # (작은 번호, 큰 번호) → 벽 번호
    for wi, (a, b) in enumerate(ends):
        if a == b:
            continue
        ax, ay = nodes[a]
        dx, dy = nodes[b][0] - ax, nodes[b][1] - ay
        L2 = dx * dx + dy * dy
        on = []
        for c, (cx, cy) in enumerate(nodes):
            if c in (a, b):
                continue
            t = ((cx - ax) * dx + (cy - ay) * dy) / L2
            if 0 < t < 1 and math.hypot(ax + t * dx - cx, ay + t * dy - cy) <= tol:
                on.append((t, c))
        chain = [a, *[c for _, c in sorted(on)], b]
        for u, v in zip(chain, chain[1:]):
            if u != v:
                edges.setdefault((min(u, v), max(u, v)), wi)
    return nodes, edges


def _faces(nodes, edges):
    """닫힌 칸들 (시계 반대 방향으로 도는 꼭짓점 번호). 끝이 떠 있는 벽은 먼저 뗀다."""
    adj: dict[int, set[int]] = {}
    for u, v in edges:
        adj.setdefault(u, set()).add(v)
        adj.setdefault(v, set()).add(u)
    loose = [n for n, nb in adj.items() if len(nb) < 2]
    while loose:
        n = loose.pop()
        for m in adj.pop(n, ()):
            adj[m].discard(n)
            if len(adj[m]) < 2:
                loose.append(m)
    ang = lambda a, b: math.atan2(nodes[b][1] - nodes[a][1], nodes[b][0] - nodes[a][0])
    seen, faces = set(), []
    for u in adj:
        for v in adj[u]:
            if (u, v) in seen:
                continue
            path, a, b = [], u, v
            for _ in range(4 * len(edges) + 4):
                seen.add((a, b))
                path.append(a)
                back = ang(b, a)
                # b에서 들어온 길(back)에서 시계 방향으로 가장 먼저 만나는 벽: 왼쪽 칸을 따라 돈다
                c = min(adj[b], key=lambda w: ((back - ang(b, w)) % (2 * math.pi)) or 2 * math.pi)
                a, b = b, c
                if (a, b) == (u, v):
                    break
            else:
                continue
            pts = [nodes[i] for i in path]
            signed = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(pts, pts[1:] + pts[:1])) / 2
            if signed > 0 and signed >= MIN_AREA:
                faces.append(path)
    return faces


def _inside(p, poly) -> bool:
    x, y, c = p[0], p[1], False
    for (ax, ay), (bx, by) in zip(poly, poly[1:] + poly[:1]):
        if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay):
            c = not c
    return c


def _merge(segs):
    out = []
    for t0, t1, rid in sorted(segs):
        if out and out[-1][2] == rid and t0 <= out[-1][1] + 1e-6:
            out[-1][1] = max(out[-1][1], t1)
        else:
            out.append([t0, t1, rid])
    return [[round(a, 4), round(b, 4), r] for a, b, r in out]


def find_rooms(walls, tol: float = TOL):
    """→ (rooms, sides). rooms = [{room_id, polygon [[x, y]...], area_m2, wall_ids}],
    sides = {wall_id: {"left": [[t0, t1, room_id]...], "right": [...]}}: 벽 start(0)→end(1) 사이 어디부터 어디까지 그 면이 어느 방을 보는지.
    긴 바깥벽이 방 여러 개에 걸치면 조각이 여러 개다. 방이 없는 쪽(집 밖)은 빈 목록."""
    walls = list(walls)
    nodes, edges = _graph(walls, tol)
    rooms, segs = [], {}  # segs[(벽 번호, 면)] = [[t0, t1, room_id]]
    for path in _faces(nodes, edges):
        wis = []
        for a, b in zip(path, path[1:] + path[:1]):
            wi = edges[(min(a, b), max(a, b))]
            w = walls[wi]
            dx, dy = w.end[0] - w.start[0], w.end[1] - w.start[1]
            L2 = dx * dx + dy * dy or 1
            ta, tb = (((nodes[i][0] - w.start[0]) * dx + (nodes[i][1] - w.start[1]) * dy) / L2 for i in (a, b))
            side = "left" if tb > ta else "right"  # 칸은 도는 방향의 왼쪽에 있다
            wis.append((wi, side, max(0.0, min(ta, tb)), min(1.0, max(ta, tb))))
        ids = sorted({walls[wi].wall_id for wi, *_ in wis})
        rid = "rm_" + hashlib.sha1("|".join(ids).encode()).hexdigest()[:8]
        poly = [[round(nodes[i][0], 3), round(nodes[i][1], 3)] for i in path]
        rooms.append({"room_id": rid, "polygon": poly, "area_m2": round(_area([tuple(p) for p in poly]), 3), "wall_ids": ids})
        for wi, side, t0, t1 in wis:
            segs.setdefault((wi, side), []).append([t0, t1, rid])
    sides = {}
    for wi, w in enumerate(walls):
        s = {}
        for side in ("left", "right"):
            got = segs.get((wi, side))
            if got:
                s[side] = _merge(got)
                continue
            dx, dy = w.end[0] - w.start[0], w.end[1] - w.start[1]
            L = math.hypot(dx, dy) or 1
            k = 1 if side == "left" else -1
            p = ((w.start[0] + w.end[0]) / 2 - k * dy / L * PROBE_M, (w.start[1] + w.end[1]) / 2 + k * dx / L * PROBE_M)
            hit = [r for r in rooms if _inside(p, r["polygon"])]
            s[side] = [[0.0, 1.0, min(hit, key=lambda r: r["area_m2"])["room_id"]]] if hit else []
        sides[w.wall_id] = s
    return rooms, sides


NEAR_ROOM_M = 1.0  # 어느 칸에도 안 닿은 벽(닫히지 않은 덕트 상자 등)은 이 거리 안 가장 가까운 방 벽지로 칠한다


FILL_M = 0.3  # 벽 면 끝·사이에 이만큼 안 되는 안 칠한 틈은 옆 구간 벽지로 잇는다 (옮긴 벽·스캔 벽 끝)


def _fill(segs, length):
    """한 면의 [[t0, t1, id]] 구간 사이·양 끝의 짧은 틈(FILL_M 이하)을 옆 구간으로 메운다"""
    out = [list(g) for g in segs]
    if not out or length <= 0:
        return out
    gap = FILL_M / length
    if out[0][0] <= gap:
        out[0][0] = 0.0
    if 1 - out[-1][1] <= gap:
        out[-1][1] = 1.0
    for a, b in zip(out, out[1:]):
        if 0 < b[0] - a[1] <= gap:
            a[1] = b[0] = round((a[1] + b[0]) / 2, 4)
    return _merge(out)


def _dist_to(p, poly) -> float:
    if _inside(p, poly):
        return 0.0
    best = math.inf
    for a, b in zip(poly, poly[1:] + poly[:1]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / ((dx * dx + dy * dy) or 1)))
        best = min(best, math.hypot(a[0] + t * dx - p[0], a[1] + t * dy - p[1]))
    return best


def _hosts(cells, sides, walls, keep) -> dict[str, str]:
    """방으로 안 치는 좁은 칸마다 그 칸을 품을 방: 벽을 사이에 두고 가장 길게 맞댄 방. 좁은 칸끼리 붙어 있으면 건너서 찾는다."""
    length = {w.wall_id: math.dist(w.start, w.end) for w in walls}
    touch: dict[tuple[str, str], float] = {}
    for wid, s in sides.items():
        for a0, a1, a in s.get("left", []):
            for b0, b1, b in s.get("right", []):
                d = (min(a1, b1) - max(a0, b0)) * length.get(wid, 0)
                if a != b and d > 1e-6:
                    touch[(a, b)] = touch.get((a, b), 0) + d
                    touch[(b, a)] = touch.get((b, a), 0) + d
    hosts = {r: r for r in keep}
    left = [c["room_id"] for c in cells if c["room_id"] not in keep]
    while left:
        got = {}
        for n in left:
            near = [(d, hosts[m]) for (x, m), d in touch.items() if x == n and m in hosts]
            if near:
                got[n] = max(near)[1]
        if not got:
            break
        hosts.update(got)
        left = [n for n in left if n not in got]
    return hosts


def paint_sides(cells, sides, walls, keep) -> dict:
    """벽지 칠할 면 (GET /rooms의 sides). find_rooms의 sides에서 방으로 안 치는 좁은 칸(붙박이장 띠·발코니 바깥 띠·설비 칸, keep 밖)은
    맞닿은 방 것으로 바꾼다. 양쪽 면 다 어느 칸에도 안 닿은 벽은 NEAR_ROOM_M 안 가장 가까운 방. 방 id는 그대로라 칠해 둔 벽지가 안 풀린다."""
    hosts = _hosts(cells, sides, walls, keep)
    rooms = [c for c in cells if c["room_id"] in keep]
    out = {}
    for w in walls:
        s = sides.get(w.wall_id, {})
        got = {k: _merge([[a, b, hosts[r]] for a, b, r in s.get(k, []) if r in hosts]) for k in ("left", "right")}
        if not any(s.get(k) for k in ("left", "right")) and rooms:
            dx, dy = w.end[0] - w.start[0], w.end[1] - w.start[1]
            L = math.hypot(dx, dy) or 1
            for side, k in (("left", 1), ("right", -1)):
                p = ((w.start[0] + w.end[0]) / 2 - k * dy / L * PROBE_M, (w.start[1] + w.end[1]) / 2 + k * dx / L * PROBE_M)
                d, rid = min((_dist_to(p, r["polygon"]), r["room_id"]) for r in rooms)
                if d <= NEAR_ROOM_M:
                    got[side] = [[0.0, 1.0, rid]]
        out[w.wall_id] = {k: _fill(v, math.dist(w.start, w.end)) for k, v in got.items()}
    return out


NOOK_SHORT_M = 0.9  # 짧은 쪽이 이보다 좁고
NOOK_MAX_M2 = 6.0   # 이보다 작은 칸은 방이 아니다 (붙박이장·벽장, 발코니 밖 좁은 바닥 띠)
NOOK_MIN_M2 = 1.2   # 이보다 작으면 모양과 상관없이 방이 아니다


CLOSET_WORDS = ("붙박이장", "벽장")  # 도면 읽기가 붙박이장 칸에 붙이는 이름 (worker/plan_room.py CLOSET_NAME)


def is_nook(room, labels=()) -> bool:
    """붙박이장·벽장처럼 좁은 칸, 발코니 바깥 얇은 바닥 띠. 짧은 쪽 폭 ≈ 넓이 ÷ 가장 긴 변.
    labels(도면 방 이름)에 붙박이장이라 적힌 칸은 폭과 상관없이 붙박이장이다 (벽 사이 폭이 0.9 m를 조금 넘는 장도 있다)."""
    poly, a = room["polygon"], room.get("area_m2") or _area([tuple(p) for p in room["polygon"]])
    longest = max((math.dist(p, q) for p, q in zip(poly, poly[1:] + poly[:1])), default=0) or 1
    if a < NOOK_MIN_M2 or (a < NOOK_MAX_M2 and a / longest < NOOK_SHORT_M):
        return True
    return any(lb.text.strip() in CLOSET_WORDS and _inside(lb.at, poly) for lb in labels)


def _width(room) -> float:
    """짧은 쪽 폭 ≈ 넓이 ÷ 가장 긴 변"""
    poly, a = room["polygon"], room.get("area_m2") or _area([tuple(p) for p in room["polygon"]])
    return a / (max((math.dist(p, q) for p, q in zip(poly, poly[1:] + poly[:1])), default=0) or 1)


HALL_MAX_W = 1.3      # 이름 없는 칸이 이보다 좁으면 방이 아니라 복도
BALCONY_MAX_W = 2.4   # 발코니 폭 상한
BALCONY_SASH = 0.25   # 둘레 가운데 창(새시)이 이만큼 넘으면 발코니


def balconies(rooms, sides, walls, openings) -> set[str]:
    """긴 새시를 따라 놓인 좁은 칸 = 발코니. 보통 방은 둘레 가운데 창이 20 %를 넘기 어렵다 (3 × 3.5 m 방에 1.5 m 창이면 12 %)."""
    length = {w.wall_id: math.dist(w.start, w.end) for w in walls}
    wins: dict[str, list] = {}
    for o in openings:
        if o.type == "window" and o.wall_id:
            wins.setdefault(o.wall_id, []).append((o.offset_m, o.offset_m + o.width_m))
    edge: dict[str, float] = {}
    sash: dict[str, float] = {}
    for wid, faces in sides.items():
        L = length.get(wid, 0)
        for segs in faces.values():
            for t0, t1, rid in segs:
                a, b = t0 * L, t1 * L
                edge[rid] = edge.get(rid, 0) + b - a
                sash[rid] = sash.get(rid, 0) + sum(max(0.0, min(b, e) - max(a, s0)) for s0, e in wins.get(wid, []))
    return {r["room_id"] for r in rooms
            if _width(r) <= BALCONY_MAX_W and edge.get(r["room_id"]) and sash.get(r["room_id"], 0) / edge[r["room_id"]] >= BALCONY_SASH}


AUTO_ROOM = re.compile(r"방( \d+)?")


def auto_zone_fixes(zones, cells, labels, nooks=(), balcony_ids=()):
    """예전 집에서 도면 방 이름으로 미리 만든 영역 바로잡기. cells = find_rooms 칸 전부(좁은 칸 포함).
    → [(zone_id, None)] 지울 것, [(zone_id, 새 이름)] 이름 바꿀 것. 칸과 모양이 같고 이름이 자동 이름 그대로인 영역만 건드린다."""
    out = []
    for z in zones:
        poly, name = z.get("polygon_m") or [], z.get("name") or ""
        if len(poly) < 3:
            continue
        a = abs(_area([tuple(p) for p in poly]))
        mid = (sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly))
        c = next((c for c in cells if abs(a - c["area_m2"]) <= 0.05 * c["area_m2"] and _inside(mid, c["polygon"])), None)
        if c is None:
            continue
        texts = list(dict.fromkeys(lb.text.strip() for lb in labels if lb.text.strip() and _inside(lb.at, c["polygon"])))
        auto = AUTO_ROOM.fullmatch(name)
        if auto and (c["room_id"] in nooks or (not texts and _width(c) < HALL_MAX_W)):
            out.append((z["zone_id"], None))
        elif auto and c["room_id"] in balcony_ids:
            out.append((z["zone_id"], "발코니"))
        elif len(texts) > 1 and name == "·".join(texts):
            out.append((z["zone_id"], min(texts, key=_rank)))
    return out


AREA_STEP_M = 0.05  # 영역 경계를 이 간격으로 찾는다


def _nearest_on(p, poly):
    """poly 테두리에서 p에 가장 가까운 점"""
    best = None
    for a, b in zip(poly, poly[1:] + poly[:1]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / ((dx * dx + dy * dy) or 1)))
        q = (a[0] + t * dx, a[1] + t * dy)
        if best is None or math.dist(p, q) < math.dist(p, best):
            best = q
    return best


def _just_inside(p, poly, step=0.15):
    """p에서 가장 가까운 poly 테두리 점을 지나 poly 안쪽으로 step 들어간 점 (못 찾으면 None)"""
    best = None
    for a, b in zip(poly, poly[1:] + poly[:1]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / ((dx * dx + dy * dy) or 1)))
        q = (a[0] + t * dx, a[1] + t * dy)
        d = math.hypot(q[0] - p[0], q[1] - p[1])
        if best is None or d < best[0]:
            best = (d, q)
    if best is None or best[0] < 1e-9:
        return None
    d, q = best
    x = (q[0] + (q[0] - p[0]) / d * step, q[1] + (q[1] - p[1]) / d * step)
    return x if _inside(x, poly) else None


def area_sides(walls, areas, paint=None, rooms=()):
    """벽 면마다 앞에 있는 영역 구간. areas = [{id, polygon}] (직접 그린 영역, 벽으로 닫히지 않아도 된다).
    → {wall_id: {"left": [[t0, t1, id]...], "right": [...]}} (find_rooms의 sides와 같은 모양). 영역 밖 면은 빈 목록.
    paint(paint_sides 결과)·rooms(방 칸)를 주면 방 밖 면(붙박이장 띠·덕트 등)은 paint가 정한 방 안쪽 바로 그 자리 영역으로 칠한다."""
    areas = [a for a in areas if len(a.get("polygon") or []) >= 3]
    size = {a["id"]: abs(_area([tuple(p) for p in a["polygon"]])) for a in areas}
    shape = {r["room_id"]: r["polygon"] for r in rooms}

    def zone_at(p):
        hit = [a for a in areas if _inside(p, a["polygon"])]
        return min(hit, key=lambda a: size[a["id"]])["id"] if hit else None

    def borrowed(w, side, m, p):  # 방 밖 면: 그 면을 품은 방 안쪽 바로 그 자리 영역
        if not paint or any(_inside(p, poly) for poly in shape.values()):
            return None
        rid = next((r for a, b, r in paint.get(w.wall_id, {}).get(side, []) if a - 1e-6 <= m <= b + 1e-6), None)
        q = _just_inside(p, shape[rid]) if rid in shape else None
        return zone_at(q) if q else None

    def near(w, k, p):  # 영역이 벽 면까지 안 닿았다 (스캔 벽, 벽만 고친 영역): 이쪽 면 앞 NEAR_ROOM_M 안 가장 가까운 영역
        dx, dy = w.end[0] - w.start[0], w.end[1] - w.start[1]
        L = math.hypot(dx, dy) or 1
        nx, ny = -k * dy / L, k * dx / L
        best = None
        for a in areas:
            q = _nearest_on(p, a["polygon"])
            d = math.dist(p, q)
            # 벽 건너편 영역은 안 된다: 가장 가까운 점이 벽 가운데 줄보다 이쪽에 있어야
            if d <= NEAR_ROOM_M and (q[0] - w.start[0]) * nx + (q[1] - w.start[1]) * ny > 0.02 and (best is None or d < best[0]):
                best = (d, a["id"])
        return best[1] if best else None

    out = {}
    for w in walls:
        dx, dy = w.end[0] - w.start[0], w.end[1] - w.start[1]
        L = math.hypot(dx, dy) or 1
        off = (getattr(w, "thickness_m", None) or 0.1) / 2 + 0.1
        n = max(2, math.ceil(L / AREA_STEP_M))
        s = {}
        for side, k in (("left", 1), ("right", -1)):
            segs = []
            for i in range(n):
                t0, t1 = i / n, (i + 1) / n
                m = (t0 + t1) / 2
                p = (w.start[0] + dx * m - k * dy / L * off, w.start[1] + dy * m + k * dx / L * off)
                z = zone_at(p) or borrowed(w, side, m, p) or near(w, k, p)
                if z:
                    segs.append([t0, t1, z])
            s[side] = _fill(_merge(segs), L)
        out[w.wall_id] = s
    return out


SPLIT_SNAP_M = 0.5  # 자르는 선을 벽 모서리에 맞출 때 이름 자리에서 이만큼은 떨어뜨린다
SPLIT_PAD_M = 0.05  # 맞춘 벽 모서리에서 가운데 쪽으로 이만큼 비켜 자른다


def split_by_spots(poly, spots, apart: bool = True) -> list[list]:
    """벽 없이 이어진 한 칸(주방·거실)을 이름 자리마다 나눈다. spots[i] 몫이 i번째 조각.
    자르는 선은 칸의 벽과 나란하게 긋는다. 예전엔 두 자리의 수직 이등분선이라 경계가 대각선으로 났고,
    그 위에 반듯한 영역을 그리면 세모 자투리가 '기타'로 남았다 (12-17 지예).
    선 너머 한쪽이 둘로 떨어지면 이름 없는 조각은 맞닿은 건너편 몫 (apart=False는 그 전 나누기, 예전 영역 알아보기용).
    이름이 셋 이상이면 자리가 더 퍼진 쪽으로 가장 크게 벌어진 틈에서 둘로 나누기를 되풀이한다 (빈틈·겹침 없게).
    선 자리는 두 이름 사이의 칸 꼭짓점(벽 모서리)이 있으면 가운데에 가장 가까운 것, 없으면 가운데."""
    from core.zone_clip import _angle, _turn

    t = _angle([tuple(p) for p in poly])
    cell, at = _turn([tuple(p) for p in poly], -t), _turn([tuple(p) for p in spots], -t)
    pieces: list[list] = [[] for _ in spots]

    def half(pts, ax, cut, low):  # ax 좌표가 cut 아래(low) 또는 위 쪽만 남긴다
        side = (lambda a: a[ax] - cut) if low else (lambda a: cut - a[ax])  # noqa: E731
        out = []
        for k, a in enumerate(pts):
            b = pts[(k + 1) % len(pts)]
            sa, sb = side(a), side(b)
            if sa <= 0:
                out.append(tuple(a))
            if sa < 0 < sb or sb < 0 < sa:
                u = sa / (sa - sb)
                out.append((a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u))
        return out

    def go(region, idx):
        if len(idx) == 1 or len(region) < 3:
            for i in idx:
                pieces[i] = region
            return
        ax = max((0, 1), key=lambda k: max(at[i][k] for i in idx) - min(at[i][k] for i in idx))
        order = sorted(idx, key=lambda i: at[i][ax])
        g = max(range(len(order) - 1), key=lambda k: at[order[k + 1]][ax] - at[order[k]][ax])
        lo, hi = at[order[g]][ax], at[order[g + 1]][ax]
        mid, room_m = (lo + hi) / 2, min(SPLIT_SNAP_M, (hi - lo) / 4)
        corners = [p[ax] for p in region if lo + room_m < p[ax] < hi - room_m]
        cut = min(corners, key=lambda v: abs(v - mid), default=mid)
        if cut != mid:  # 벽 모서리에서 조금 비켜 자른다: 스캔 벽은 몇 mm씩 어긋나 딱 맞춰 자르면 바늘 같은 꼬리가 남는다
            cut += math.copysign(min(SPLIT_PAD_M, abs(mid - cut)), mid - cut)
        low, high = order[:g + 1], order[g + 1:]
        a, b = apart and cut_apart(region, ax, cut, [at[i] for i in low], [at[i] for i in high]) or (
            half(region, ax, cut, True), half(region, ax, cut, False))
        go(a, low)
        go(b, high)

    def cut_apart(region, ax, cut, low_at, high_at):
        """선 한쪽이 둘 이상으로 떨어지면(장·벽에 막힌 복도 구석 등), 그쪽 이름이 없는 조각은 맞닿은 건너편 몫으로.
        예전엔 선 너머 구석이 막힌 칸인데도 선 아래라서 거실로 붙었다 (12-17 지예). 떨어진 조각이 없으면 None"""
        from core.kitchen_area import in_poly
        from core.zone_clip import STEP_M, _edges, _groups, _rings, _simplify, _straight, _ticks
        slanted = [e for e in _edges(region) if abs(e[0][0] - e[1][0]) > 1e-4 and abs(e[0][1] - e[1][1]) > 1e-4]
        box = [(min(p[k] for p in region), max(p[k] for p in region)) for k in (0, 1)]
        ticks = [_ticks(k, (region,), slanted, *box[k]) for k in (0, 1)]
        ticks[ax] = sorted(set(ticks[ax]) | {round(cut, 4)})
        xs, ys = ticks
        mids = {(i, j): ((x0 + x1) / 2, (y0 + y1) / 2) for i, (x0, x1) in enumerate(zip(xs, xs[1:]))
                for j, (y0, y1) in enumerate(zip(ys, ys[1:]))}
        cells = {c for c, m in mids.items() if in_poly(m, region)}
        sides = [{c for c in cells if mids[c][ax] < cut}, {c for c in cells if mids[c][ax] >= cut}]
        has = lambda g, pts: any(xs[i] <= p[0] <= xs[i + 1] and ys[j] <= p[1] <= ys[j + 1] for i, j in g for p in pts)  # noqa: E731
        stray = [[g for g in _groups(sides[k]) if not has(g, (low_at, high_at)[k])] for k in (0, 1)]
        if not stray[0] and not stray[1]:
            return None
        for k in (0, 1):
            for g in stray[k]:
                sides[k] -= g
                sides[1 - k] |= g
        out = []
        for side in sides:
            gs = _groups(side)
            rings = _rings(gs[0]) if len(gs) == 1 else []
            if len(rings) != 1:
                return None
            piece = _straight([(xs[i], ys[j]) for i, j in rings[0]])
            out.append(_simplify(piece, STEP_M * 0.6) if slanted else piece)
        return out

    go(cell, list(range(len(spots))))
    return [_turn(p, t) if p else [] for p in pieces]


def bisect_by_spots(poly, spots) -> list[list]:
    """12-17 전 나누기: 두 이름 자리의 수직 이등분선으로 자른다 (경계가 대각선이 될 수 있다).
    그때 저장된 자동 영역을 알아보고 바로잡을 때만 쓴다 (Service._square_split_zones)."""
    def half(pts, p, q):  # p 쪽만 남긴다
        n, m = (q[0] - p[0], q[1] - p[1]), ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
        side = lambda a: (a[0] - m[0]) * n[0] + (a[1] - m[1]) * n[1]  # noqa: E731
        out = []
        for k, a in enumerate(pts):
            b = pts[(k + 1) % len(pts)]
            sa, sb = side(a), side(b)
            if sa <= 0:
                out.append(tuple(a))
            if sa < 0 < sb or sb < 0 < sa:
                t = sa / (sa - sb)
                out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
        return out

    pieces = []
    for i, p in enumerate(spots):
        piece = [tuple(x) for x in poly]
        for j, q in enumerate(spots):
            if i != j and len(piece) >= 3:
                piece = half(piece, p, q)
        pieces.append(piece)
    return pieces


ORDER = ["거실", "주방", "침실", "욕실", "방"]  # 방 고르는 목록에서 보기 좋은 차례 (이 말이 들어간 이름끼리)


def _rank(name: str) -> int:
    return next((i for i, k in enumerate(ORDER) if k in name), len(ORDER))


ROW_M = 1.0  # 가운데 높이가 이만큼 안에서 비슷한 방은 같은 줄로 본다


def reading_order(polys) -> list[int]:
    """방 번호 매길 차례 (지예 12-14): 오른쪽 위부터. 위쪽 줄 먼저, 같은 줄은 오른쪽 먼저 (평면 y가 작을수록 위)"""
    mid = [(sum(p[0] for p in q) / len(q), sum(p[1] for p in q) / len(q)) for q in polys]
    rows: list[list[int]] = []
    for i in sorted(range(len(polys)), key=lambda i: mid[i][1]):
        if rows and mid[i][1] - mid[rows[-1][0]][1] <= ROW_M:
            rows[-1].append(i)
        else:
            rows.append([i])
    return [i for row in rows for i in sorted(row, key=lambda i: -mid[i][0])]


def name_rooms(rooms, things, labels=(), balcony_ids=()):
    """방 이름을 붙인다. labels = 도면에 적힌 방 이름(text, at). 글자가 있는 방은 그 글자를 쓰고(여럿이면 ORDER 차례로 앞선 하나),
    없으면 안에 있는 것(things = [(종류, (x, y))])으로 정한다. 단서가 없으면 가장 큰 방이 거실, 나머지는 방.
    도면 이름이 하나라도 있으면 이름 없는 방을 거실로 짐작하지 않는다 (도면 글자가 더 정확하다)."""
    got: dict[str, str] = {}
    for r in rooms:
        texts = [lb.text.strip() for lb in labels if lb.text.strip() and _inside(lb.at, r["polygon"])]
        if texts:
            got[r["room_id"]] = min(texts, key=_rank)  # 트인 칸(발코니·주방·거실)은 이어 붙이지 않고 거실 하나로
            continue
        if r["room_id"] in balcony_ids:  # 긴 새시를 따라 놓인 좁은 칸 (balconies)
            got[r["room_id"]] = "발코니"
            continue
        cats = {c for c, p in things if _inside(p, r["polygon"])}
        for name, keys in CLUES:
            if cats & keys:
                got[r["room_id"]] = name
                break
    rest = sorted((r for r in rooms if r["room_id"] not in got), key=lambda r: -r["area_m2"])
    if rest and not labels and "거실" not in got.values():
        got[rest.pop(0)["room_id"]] = "거실" if len(rooms) > 1 else "방"
    for r in rest:
        got[r["room_id"]] = "복도" if _width(r) < HALL_MAX_W else "방"
    count: dict[str, int] = {}
    for n in got.values():
        count[n] = count.get(n, 0) + 1
    seen: dict[str, int] = {}
    out = []
    for r in [rooms[i] for i in reading_order([r["polygon"] for r in rooms])]:
        n = got[r["room_id"]]
        if count[n] > 1:
            seen[n] = seen.get(n, 0) + 1
            n = f"{n} {seen[n]}"
        out.append({**r, "name": n})
    return sorted(out, key=lambda r: (_rank(got[r["room_id"]]), r["name"]))  # 고를 때 보기 좋은 차례


BATH_WORDS = ("욕실", "화장실")
BATH_FIXTURES = {"toilet", "bathtub", "bidet"}
KITCHEN_THINGS = {"refrigerator", "stove", "oven", "dishwasher", "cooktop", "range", "hood"}
BATH_NEAR_M = 2.0  # 닫힌 방으로 못 가릴 때: 변기·욕조가 이 안에 있고 주방 가전보다 가까우면 세면대


def bath_sinks(sinks, rooms, zones, things) -> set[str]:
    """개수대(종류 "sink") 가운데 욕실 세면대인 것의 id. 스캔·도면 둘 다 주방 싱크대와 같은 종류로 들어온다.
    sinks = [(id, (x, y))], rooms = name_rooms 결과, zones = 영역(purpose, name, polygon_m), things = [(종류, (x, y))].
    정하는 차례: 영역(주방 용도면 싱크대, 이름에 욕실·화장실이면 세면대) > 들어 있는 가장 작은 방 이름 > 가까운 변기·욕조."""
    out = set()
    for sid, p in sinks:
        z = next((z for z in zones if len(z.get("polygon_m") or []) >= 3 and _inside(p, z["polygon_m"])), None)
        if z and z.get("purpose") == "kitchen":
            continue
        if z and any(w in (z.get("name") or "") for w in BATH_WORDS):
            out.add(sid)
            continue
        hit = [r for r in rooms if _inside(p, r["polygon"])]
        name = min(hit, key=lambda r: r["area_m2"])["name"] if hit else ""
        if any(w in name for w in BATH_WORDS):
            out.add(sid)
            continue
        if hit and name != "방" and not name.startswith("방 "):
            continue  # 이름이 붙은 다른 방(주방·거실…)이면 그대로 싱크대
        near = lambda keys: min((math.dist(p, q) for c, q in things if c in keys), default=math.inf)  # noqa: E731
        bath = near(BATH_FIXTURES)
        if bath <= BATH_NEAR_M and bath < near(KITCHEN_THINGS):
            out.add(sid)
    return out


def _samples(poly, n=400):
    """poly 안에 고르게 찍은 점 (넓이에 맞춰 많아야 n개쯤)"""
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    step = max(0.05, math.sqrt(max(abs(_area([tuple(p) for p in poly])), 1e-6) / n))
    out, y = [], min(ys) + step / 2
    while y < max(ys):
        x = min(xs) + step / 2
        while x < max(xs):
            if _inside((x, y), poly):
                out.append((x, y))
            x += step
        y += step
    return out


CARRY_SHARE = 0.3  # 새 칸 넓이의 이만큼 넘게 칠한 옛 칸이 차지하고 있었으면 그 칸 것을 이어받는다


def carry_rooms(painted: dict, old, new) -> dict:
    """방마다 칠한 것 {방 id: 값}을 벽을 고친 뒤의 칸(find_rooms)으로 옮긴다. 방 id는 두른 벽 id로 만들어서
    벽을 옮기거나 헐거나 새로 그리면 바뀐다. 없어진 옛 칸 것은 새 칸 넓이 대부분을 차지하던 칸 것을 따른다 (넓힌 방·합친 방·나눈 방).
    옛 칸 id가 아닌 열쇠(영역 id)와 그대로 남은 방은 건드리지 않는다."""
    old_ids, new_ids = {c["room_id"] for c in old}, {c["room_id"] for c in new}
    out = {k: v for k, v in painted.items() if k not in old_ids or k in new_ids}
    gone = [c for c in old if c["room_id"] in painted and c["room_id"] not in new_ids]
    for c in new:
        if not gone or c["room_id"] in out:
            continue
        pts, votes = _samples(c["polygon"]), {}
        for p in pts:
            hit = [o for o in gone if _inside(p, o["polygon"])]
            if hit:
                k = min(hit, key=lambda o: o["area_m2"])["room_id"]
                votes[k] = votes.get(k, 0) + 1
        best = max(votes, key=votes.get, default=None)
        if best and votes[best] >= CARRY_SHARE * len(pts):
            out[c["room_id"]] = painted[best]
    return out
