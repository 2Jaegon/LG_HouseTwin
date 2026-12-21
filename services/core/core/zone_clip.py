"""새로 그린 영역이 덮은 자리를 기존 영역에서 떼어 낸다. 남은 곳은 이어진 곳마다 다각형 하나로 돌려준다.
가운데가 빠져 구멍이 생기면 바깥 테두리와 구멍을 폭 없는 다리로 이은 한 고리로 준다 (짝홀 규칙으로 안팎을 가린다).

영역 꼭짓점의 x·y 값으로 칸을 나누고, 기존 영역 안이면서 새 영역 밖인 칸만 모아 외곽을 딴다.
영역은 보통 벽 방향(축)을 따르므로 두 영역의 변이 가장 많이 따르는 방향으로 돌려서 계산한다.
"""
import math
from collections import defaultdict

from .kitchen_area import in_poly, poly_area

MIN_OVERLAP_M2 = 0.05  # 이보다 덜 겹치면(꼭짓점 붙이기 오차, 맞닿은 변) 기존 영역을 그대로 둔다
MIN_PIECE_M2 = 0.3  # 이보다 작거나
MIN_SIDE_M = 0.3  # 이보다 좁은 남은 조각은 버린다
STEP_M = 0.05  # 비스듬한 변 둘레 칸 크기
SLIVER_M = 0.04  # 두 영역 테두리가 mm~cm 어긋나 생긴 이보다 얇은 줄은 남은 곳으로 치지 않는다


def _edges(poly):
    return list(zip(poly, poly[1:] + poly[:1]))


def _angle(*polys) -> float:
    """변들이 가장 많이(길이 합) 따르는 축 방향 (-45°~45°, 라디안). 0.5° 단위로 묶어 센다"""
    votes, best = defaultdict(float), {}
    for poly in polys:
        for a, b in _edges(poly):
            t = math.atan2(b[1] - a[1], b[0] - a[0]) % (math.pi / 2)
            k = round(math.degrees(t) * 2) % 180
            votes[k] += math.dist(a, b)
            if math.dist(a, b) > best.get(k, (0, 0))[0]:
                best[k] = (math.dist(a, b), t)
    t = best[max(votes, key=votes.get)][1]
    return t - math.pi / 2 if t > math.pi / 4 else t


def _turn(poly, t: float):
    if abs(t) < 1e-9:
        return [(float(x), float(y)) for x, y in poly]
    c, s = math.cos(t), math.sin(t)
    return [(x * c - y * s, x * s + y * c) for x, y in poly]


def _ticks(axis: int, polys, slanted, lo, hi):
    out = {round(p[axis], 4) for poly in polys for p in poly}
    for a, b in slanted:  # shortcut: 비스듬한 변은 그 둘레만 5 cm 계단으로 근사한다. 비스듬한 영역이 흔해지면 다각형 차집합 라이브러리로
        s, e = max(lo, min(a[axis], b[axis]) - STEP_M), min(hi, max(a[axis], b[axis]) + STEP_M)
        out |= {round(s + i * STEP_M, 4) for i in range(int((e - s) / STEP_M) + 1)}
    return sorted(v for v in out if lo - 1e-9 <= v <= hi + 1e-9)


def _groups(cells: set) -> list[set]:
    out, left = [], set(cells)
    while left:
        todo, g = [left.pop()], set()
        while todo:
            i, j = todo.pop()
            g.add((i, j))
            for n in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
                if n in left:
                    left.remove(n)
                    todo.append(n)
        out.append(g)
    return out


def _slivers(cells: set, xs, ys) -> set:
    """가로나 세로로 이어진 폭이 SLIVER_M보다 얇은 칸들. 새 영역이 벽 축에 맞춰 살짝 돌아가 있으면
    기존 테두리와 새 테두리 사이에 1~2 cm 실오라기가 남아, 남은 영역이 새 영역 둘레를 따라 돌았다 (12-21)"""
    out = set()
    for axis, ticks in ((0, xs), (1, ys)):
        lines = defaultdict(list)
        for c in cells:
            lines[c[1 - axis]].append(c[axis])
        for k, idx in lines.items():
            idx.sort()
            start = 0
            for n in range(1, len(idx) + 1):
                if n < len(idx) and idx[n] == idx[n - 1] + 1:
                    continue
                if ticks[idx[n - 1] + 1] - ticks[idx[start]] < SLIVER_M:
                    out |= {(i, k) if axis == 0 else (k, i) for i in idx[start:n]}
                start = n
    return out


def _without_slivers(cells: set, xs, ys) -> set:
    cells = set(cells)
    while bad := _slivers(cells, xs, ys):  # 줄을 빼면 그 끝이 또 얇아질 수 있어 더 없을 때까지
        cells -= bad
    return cells


def _loops(g: set):
    """칸 묶음의 테두리 고리들 (격자 번호, 안쪽이 왼쪽: 바깥은 반시계, 구멍은 시계).
    꼭짓점만 닿은 칸은 그 점에서 오른쪽으로 꺾어 한 고리로 잇는다 (8자 모양)"""
    out = defaultdict(list)
    for i, j in g:
        for n, a, b in (((i, j - 1), (i, j), (i + 1, j)), ((i + 1, j), (i + 1, j), (i + 1, j + 1)),
                        ((i, j + 1), (i + 1, j + 1), (i, j + 1)), ((i - 1, j), (i, j + 1), (i, j))):
            if n not in g:
                out[a].append(b)
    loops = []
    while out:
        start = next(iter(out))
        loop, prev, cur = [], None, start
        while True:
            nexts = out[cur]
            if prev is not None and len(nexts) > 1:  # 오른쪽으로 가장 많이 꺾는 쪽 (외적이 가장 작은)
                d = (cur[0] - prev[0], cur[1] - prev[1])
                nexts.sort(key=lambda q: d[0] * (q[1] - cur[1]) - d[1] * (q[0] - cur[0]))
            loop.append(cur)
            nxt = nexts.pop(0)
            if not nexts:
                del out[cur]
            prev, cur = cur, nxt
            if cur == start and start not in out:
                break
        loops.append(loop)
    return loops


def _rings(g: set) -> list[list]:
    """칸 묶음 하나(이어진 곳)를 고리 하나로. 구멍은 다리로 이어 붙인다"""
    loops = _loops(g)
    if len(loops) == 1:
        return loops
    one = _joined(g, loops)
    if one:
        return [one]
    # shortcut: 다리를 못 놓으면(거의 없다) 예전처럼 가운데 열·행에서 둘로 나눈다
    for a in (0, 1):
        vals = sorted({c[a] for c in g})
        halves = [{c for c in g if c[a] < vals[len(vals) // 2]}, {c for c in g if c[a] >= vals[len(vals) // 2]}]
        if all(halves):
            return [r for h in halves for part in _groups(h) for r in _rings(part)]
    return [max(loops, key=_signed)]


def _signed(loop):
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in _edges(loop)) / 2


def _joined(g: set, loops: list) -> list | None:
    """구멍 고리들을 바깥 고리에 폭 없는 다리(격자 줄을 따라 곧게, 칸 안으로만)로 이어 고리 하나로. 못 이으면 None"""
    loops = sorted(loops, key=_signed, reverse=True)
    merged, holes, blocked = list(loops[0]), [list(h) for h in loops[1:]], set()

    def inside(v, d):  # v에서 d로 한 칸 가는 줄이 묶음 안(양쪽 칸이 다 묶음)인지
        i, j = v
        if d[0] == 0:
            jj = min(j, j + d[1])
            return (i - 1, jj) in g and (i, jj) in g
        ii = min(i, i + d[0])
        return (ii, j - 1) in g and (ii, j) in g

    while holes:
        on = {v: k for k, v in enumerate(merged)}
        best = None
        for hi, h in enumerate(holes):
            for vi, v in enumerate(h):
                for d in ((0, -1), (0, 1), (-1, 0), (1, 0)):
                    cur, path = v, []
                    while inside(cur, d):
                        nxt = (cur[0] + d[0], cur[1] + d[1])
                        if frozenset((cur, nxt)) in blocked:
                            break
                        path.append(frozenset((cur, nxt)))
                        cur = nxt
                        if cur in on and merged.count(cur) == 1:
                            if best is None or len(path) < len(best[3]):
                                best = (hi, vi, on[cur], path)
                            break
                        if cur in h or any(cur in o for o in holes):
                            break
        if best is None:
            return None
        hi, vi, ti, path = best
        h = holes.pop(hi)
        merged = merged[:ti + 1] + h[vi:] + h[:vi + 1] + merged[ti:]
        blocked |= set(path)
    return merged


def _straight(pts):
    """한 줄에 놓인 가운데 점과 겹친 점을 뺀다. 두 번 지나는 점(구멍으로 가는 다리 끝)과 되짚어 가는 점은 남긴다"""
    out, i = list(pts), 0
    twice = {p for p in pts if pts.count(p) > 1}
    while i < len(out) and len(out) > 3:
        a, b, c = out[i - 1], out[i], out[(i + 1) % len(out)]
        if b == a or (b not in twice and abs((b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])) < 1e-9
                      and (b[0] - a[0]) * (c[0] - b[0]) + (b[1] - a[1]) * (c[1] - b[1]) > 0):
            out.pop(i)
            i = max(i - 1, 0)
        else:
            i += 1
    return out


def _simplify(pts, tol: float):
    """계단 모양을 tol(m) 안에서 줄인다 (닫힌 다각형 Douglas-Peucker). 넓이가 5% 넘게 바뀌면 그대로"""
    def dp(seq):
        a, b = seq[0], seq[-1]
        L = math.dist(a, b)
        if L < 1e-9 and len(seq) > 2:  # 같은 점으로 돌아오는 줄(구멍 한 바퀴): 가장 먼 점에서 나눈다
            k = max(range(len(seq)), key=lambda i: math.dist(a, seq[i]))
            return dp(seq[:k + 1])[:-1] + dp(seq[k:])
        L = L or 1e-12
        far, k = 0.0, 0
        for i, p in enumerate(seq[1:-1], 1):
            d = abs((b[0] - a[0]) * (a[1] - p[1]) - (a[0] - p[0]) * (b[1] - a[1])) / L
            if d > far:
                far, k = d, i
        return dp(seq[:k + 1])[:-1] + dp(seq[k:]) if far > tol else [a, b]
    if len(pts) < 8:
        return pts
    twice = [i for i, p in enumerate(pts) if pts.count(p) > 1]  # 구멍으로 가는 다리 끝: 그대로 두고 그 사이만 줄인다
    if twice:
        pts = pts[twice[0]:] + pts[:twice[0]]
        cuts = [i for i, p in enumerate(pts) if pts.count(p) > 1] + [len(pts)]
        ring = pts + [pts[0]]
        out = [q for a, b in zip(cuts, cuts[1:]) for q in dp(ring[a:b + 1])[:-1]]
        return out if abs(poly_area(out) - poly_area(pts)) < 0.05 * poly_area(pts) else pts
    k = max(range(len(pts)), key=lambda i: math.dist(pts[0], pts[i]))
    out = dp(pts[:k + 1])[:-1] + dp(pts[k:] + [pts[0]])[:-1]
    return out if len(out) >= 3 and abs(poly_area(out) - poly_area(pts)) < 0.05 * poly_area(pts) else pts


def leftover(old, new):
    """old에서 new가 덮은 자리를 뺀 조각들(큰 것부터, m). 거의 안 겹치면 None, 다 덮였으면 []"""
    r = clip(old, new)
    return None if r is None else r["pieces"]


def clip(old, new):
    """leftover와 같고, 겹친 넓이(area, m²)와 겹친 곳의 평균 두께(thick, m: 넓이 ÷ 긴 변)도 준다. 거의 안 겹치면 None"""
    t = _angle(old, new)
    a, b = _turn(old, -t), _turn(new, -t)
    lo_x, hi_x = min(p[0] for p in a), max(p[0] for p in a)
    lo_y, hi_y = min(p[1] for p in a), max(p[1] for p in a)
    if (max(p[0] for p in b) <= lo_x or min(p[0] for p in b) >= hi_x
            or max(p[1] for p in b) <= lo_y or min(p[1] for p in b) >= hi_y):
        return None
    slanted = [e for e in _edges(a) + _edges(b) if abs(e[0][0] - e[1][0]) > 1e-4 and abs(e[0][1] - e[1][1]) > 1e-4]
    xs = _ticks(0, (a, b), slanted, lo_x, hi_x)
    ys = _ticks(1, (a, b), slanted, lo_y, hi_y)
    # 겹친 넓이는 new 둘레 상자 안 칸만 보면 안다: 벽 하나를 사이에 둔 옆 방처럼 살짝 닿기만 한 쌍은 여기서 끝낸다
    # (영역·설비 창을 열 때 모든 쌍을 보니, 집 전체를 칸마다 훑으면 영역 19개에 몇 초씩 걸렸다)
    bx = (max(lo_x, min(p[0] for p in b)), min(hi_x, max(p[0] for p in b)))
    by = (max(lo_y, min(p[1] for p in b)), min(hi_y, max(p[1] for p in b)))
    near = 0.0
    for x0, x1 in zip(xs, xs[1:]):
        if x1 <= bx[0] or x0 >= bx[1]:
            continue
        for y0, y1 in zip(ys, ys[1:]):
            if y1 <= by[0] or y0 >= by[1]:
                continue
            mid = ((x0 + x1) / 2, (y0 + y1) / 2)
            if in_poly(mid, a) and in_poly(mid, b):
                near += (x1 - x0) * (y1 - y0)
    if near < MIN_OVERLAP_M2:
        return None
    keep, gone, cut_box = set(), 0.0, [math.inf, math.inf, -math.inf, -math.inf]
    for i, (x0, x1) in enumerate(zip(xs, xs[1:])):
        for j, (y0, y1) in enumerate(zip(ys, ys[1:])):
            mid = ((x0 + x1) / 2, (y0 + y1) / 2)
            if not in_poly(mid, a):
                continue
            if in_poly(mid, b):
                gone += (x1 - x0) * (y1 - y0)
                cut_box = [min(cut_box[0], x0), min(cut_box[1], y0), max(cut_box[2], x1), max(cut_box[3], y1)]
            else:
                keep.add((i, j))
    if gone < MIN_OVERLAP_M2:
        return None
    out = []
    for g in _groups(_without_slivers(keep, xs, ys)):
        for loop in _rings(g):
            piece = _straight([(xs[i], ys[j]) for i, j in loop])
            if slanted:
                piece = _simplify(piece, STEP_M * 0.6)
            w = max(p[0] for p in piece) - min(p[0] for p in piece)
            h = max(p[1] for p in piece) - min(p[1] for p in piece)
            # 두께는 넓이 ÷ 긴 변: 비스듬한 세모 띠는 둘레 상자가 넓어도 실제로는 얇다 (12-17)
            if poly_area(piece) >= MIN_PIECE_M2 and min(w, h, poly_area(piece) / max(w, h)) >= MIN_SIDE_M:
                out.append([(round(x, 4), round(y, 4)) for x, y in _turn(piece, t)])
    long_side = max(cut_box[2] - cut_box[0], cut_box[3] - cut_box[1])
    return {"pieces": sorted(out, key=poly_area, reverse=True), "area": gone, "thick": gone / long_side}


def thin(poly) -> bool:
    """남은 조각으로 두기엔 얇은지: 벽 방향으로 돌려 본 짧은 변이나 평균 두께(넓이 ÷ 긴 변)가 MIN_SIDE_M보다 작다"""
    a = _turn(poly, -_angle(poly))
    w = max(p[0] for p in a) - min(p[0] for p in a)
    h = max(p[1] for p in a) - min(p[1] for p in a)
    return min(w, h, poly_area(a) / max(w, h, 1e-9)) < MIN_SIDE_M


def union(polys):
    """변을 맞대고 이어진 영역들을 다각형 하나로 (구멍은 다리로 이은 한 고리). 한 덩어리로 안 이어지면 None"""
    t = _angle(*polys)
    ps = [_turn(p, -t) for p in polys]
    lo_x, hi_x = min(p[0] for q in ps for p in q), max(p[0] for q in ps for p in q)
    lo_y, hi_y = min(p[1] for q in ps for p in q), max(p[1] for q in ps for p in q)
    slanted = [e for q in ps for e in _edges(q) if abs(e[0][0] - e[1][0]) > 1e-4 and abs(e[0][1] - e[1][1]) > 1e-4]
    xs, ys = _ticks(0, ps, slanted, lo_x, hi_x), _ticks(1, ps, slanted, lo_y, hi_y)
    cells = {(i, j) for i, (x0, x1) in enumerate(zip(xs, xs[1:])) for j, (y0, y1) in enumerate(zip(ys, ys[1:]))
             if any(in_poly(((x0 + x1) / 2, (y0 + y1) / 2), q) for q in ps)}
    groups = _groups(cells)
    rings = _rings(groups[0]) if len(groups) == 1 else []
    if len(rings) != 1:
        return None
    piece = _straight([(xs[i], ys[j]) for i, j in rings[0]])
    if slanted:
        piece = _simplify(piece, STEP_M * 0.6)
    return [(round(x, 4), round(y, 4)) for x, y in _turn(piece, t)]


def _doubles_back(poly) -> bool:
    """거의 왔던 길로 되돌아가는(170° 넘게 꺾는) 꼭짓점이 있는지. 구멍으로 가는 다리 끝은 같은 점을 두 번 지나니 뺀다"""
    pts = [tuple(p) for p in poly]
    for i, b in enumerate(pts):
        a, c = pts[i - 1], pts[(i + 1) % len(pts)]
        u, v = (b[0] - a[0], b[1] - a[1]), (c[0] - b[0], c[1] - b[1])
        lu, lv = math.hypot(*u), math.hypot(*v)
        if lu > 1e-9 and lv > 1e-9 and pts.count(b) == 1 and (u[0] * v[0] + u[1] * v[1]) / (lu * lv) < -0.985:
            return True
    return False


def unsliver(poly):
    """예전에 실오라기(SLIVER_M보다 얇은 줄)가 붙은 채 저장된 영역 모양에서 그것만 뗀 모양. 뗄 게 없거나
    떼고 나서 한 덩어리가 아니면 None (그대로 둔다). 실오라기는 늘 되짚어 가는 꼭짓점을 남기니 그런 점이 없으면 칸을 나눠 보지 않는다"""
    if not _doubles_back(poly):
        return None
    t = _angle(poly)
    a = _turn(poly, -t)
    lo_x, hi_x = min(p[0] for p in a), max(p[0] for p in a)
    lo_y, hi_y = min(p[1] for p in a), max(p[1] for p in a)
    slanted = [e for e in _edges(a) if abs(e[0][0] - e[1][0]) > 1e-4 and abs(e[0][1] - e[1][1]) > 1e-4]
    xs, ys = _ticks(0, (a,), slanted, lo_x, hi_x), _ticks(1, (a,), slanted, lo_y, hi_y)
    cells = {(i, j) for i, (x0, x1) in enumerate(zip(xs, xs[1:])) for j, (y0, y1) in enumerate(zip(ys, ys[1:]))
             if in_poly(((x0 + x1) / 2, (y0 + y1) / 2), a)}
    if not _slivers(cells, xs, ys):
        return None
    groups = _groups(_without_slivers(cells, xs, ys))
    rings = _rings(groups[0]) if len(groups) == 1 else []
    if len(rings) != 1:
        return None
    piece = _straight([(xs[i], ys[j]) for i, j in rings[0]])
    if slanted:
        piece = _simplify(piece, STEP_M * 0.6)
    return [(round(x, 4), round(y, 4)) for x, y in _turn(piece, t)]
