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


def area_sides(walls, areas):
    """벽 면마다 앞에 있는 영역 구간. areas = [{id, polygon}] (직접 그린 영역, 벽으로 닫히지 않아도 된다).
    → {wall_id: {"left": [[t0, t1, id]...], "right": [...]}} (find_rooms의 sides와 같은 모양). 영역 밖 면은 빈 목록."""
    areas = [a for a in areas if len(a.get("polygon") or []) >= 3]
    size = {a["id"]: abs(_area([tuple(p) for p in a["polygon"]])) for a in areas}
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
                hit = [a for a in areas if _inside(p, a["polygon"])]
                if hit:
                    segs.append([t0, t1, min(hit, key=lambda a: size[a["id"]])["id"]])
            s[side] = [[round(a, 4), round(b, 4), z] for a, b, z in _merge(segs)]
        out[w.wall_id] = s
    return out


def split_by_spots(poly, spots) -> list[list]:
    """벽 없이 이어진 한 칸(주방·거실)을 이름 자리마다 가장 가까운 곳끼리 나눈다. spots[i] 몫이 i번째 조각.
    두 자리의 수직 이등분선으로 자른다 (오목한 칸도 반평면 자르기는 된다)."""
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
