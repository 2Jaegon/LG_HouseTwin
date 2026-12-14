"""새로 그린 영역이 덮은 자리를 기존 영역에서 떼어 낸다. 남은 곳은 구멍 없는 다각형 조각들로 돌려준다.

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


def _loops(g: set):
    """칸 묶음의 테두리 고리들 (격자 번호, 바깥은 반시계). 한 점에서 두 갈래로 나뉘면(꼭짓점만 닿은 칸) None"""
    nxt = {}
    for i, j in g:
        for n, a, b in (((i, j - 1), (i, j), (i + 1, j)), ((i + 1, j), (i + 1, j), (i + 1, j + 1)),
                        ((i, j + 1), (i + 1, j + 1), (i, j + 1)), ((i - 1, j), (i, j + 1), (i, j))):
            if n not in g:
                if a in nxt:
                    return None
                nxt[a] = b
    loops = []
    while nxt:
        start = next(iter(nxt))
        loop, cur = [], start
        while True:
            loop.append(cur)
            cur = nxt.pop(cur)
            if cur == start:
                break
        loops.append(loop)
    return loops


def _pieces(g: set, cut) -> list[list]:
    """칸 묶음 하나를 구멍 없는 고리들로. 구멍이 있으면 나눈다:
    긴 쪽을 가로지르게, 새 영역(구멍) 가운데를 지나는 줄 cut = (열, 행)에서. 그 줄이 묶음을 못 나누면 가운데 열·행"""
    loops = _loops(g)
    if loops is not None and len(loops) == 1:
        return loops
    vals = ({c[0] for c in g}, {c[1] for c in g})
    axes = (1, 0) if max(vals[1]) - min(vals[1]) > max(vals[0]) - min(vals[0]) else (0, 1)
    tries = [(a, cut[a]) for a in axes] + [(a, sorted(vals[a])[len(vals[a]) // 2]) for a in axes]
    for a, k in tries:
        halves = [{c for c in g if c[a] < k}, {c for c in g if c[a] >= k}]
        if all(halves):
            return [p for h in halves for part in _groups(h) for p in _pieces(part, cut)]
    return []  # 칸 하나짜리는 늘 고리 하나라 여기 오지 않는다


def _straight(pts):
    """한 줄에 놓인 가운데 점을 뺀다"""
    out, i = list(pts), 0
    while i < len(out) and len(out) > 3:
        a, b, c = out[i - 1], out[i], out[(i + 1) % len(out)]
        if abs((b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])) < 1e-9:
            out.pop(i)
            i = max(i - 1, 0)
        else:
            i += 1
    return out


def _simplify(pts, tol: float):
    """계단 모양을 tol(m) 안에서 줄인다 (닫힌 다각형 Douglas-Peucker). 넓이가 5% 넘게 바뀌면 그대로"""
    def dp(seq):
        a, b = seq[0], seq[-1]
        L = math.dist(a, b) or 1e-12
        far, k = 0.0, 0
        for i, p in enumerate(seq[1:-1], 1):
            d = abs((b[0] - a[0]) * (a[1] - p[1]) - (a[0] - p[0]) * (b[1] - a[1])) / L
            if d > far:
                far, k = d, i
        return dp(seq[:k + 1])[:-1] + dp(seq[k:]) if far > tol else [a, b]
    if len(pts) < 8:
        return pts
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
    mx, my = sum(p[0] for p in b) / len(b), sum(p[1] for p in b) / len(b)  # 새 영역 가운데: 구멍이 남으면 여기서 자른다
    xs = _ticks(0, (a, b, [(mx, my)]), slanted, lo_x, hi_x)
    ys = _ticks(1, (a, b, [(mx, my)]), slanted, lo_y, hi_y)
    cut = (sum(x < round(mx, 4) for x in xs), sum(y < round(my, 4) for y in ys))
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
    for g in _groups(keep):
        for loop in _pieces(g, cut):
            piece = _straight([(xs[i], ys[j]) for i, j in loop])
            if slanted:
                piece = _simplify(piece, STEP_M * 0.6)
            w = max(p[0] for p in piece) - min(p[0] for p in piece)
            h = max(p[1] for p in piece) - min(p[1] for p in piece)
            if poly_area(piece) >= MIN_PIECE_M2 and min(w, h) >= MIN_SIDE_M:
                out.append([(round(x, 4), round(y, 4)) for x, y in _turn(piece, t)])
    long_side = max(cut_box[2] - cut_box[0], cut_box[3] - cut_box[1])
    return {"pieces": sorted(out, key=poly_area, reverse=True), "area": gone, "thick": gone / long_side}
