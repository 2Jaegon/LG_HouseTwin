"""새로 그린 영역이 덮은 자리를 기존 영역에서 떼어 낸다. 남은 곳은 구멍 없는 다각형 조각들로 돌려준다.

영역 꼭짓점의 x·y 값으로 칸을 나누고, 기존 영역 안이면서 새 영역 밖인 칸만 모아 외곽을 딴다.
영역은 보통 벽 방향(축)을 따르므로 새 영역의 가장 긴 변 방향으로 돌려서 계산한다.
"""
import math

from .island_shapes import rectangle_union_outline
from .kitchen_area import in_poly, poly_area

MIN_OVERLAP_M2 = 0.05  # 이보다 덜 겹치면(꼭짓점 붙이기 오차, 맞닿은 변) 기존 영역을 그대로 둔다
MIN_PIECE_M2 = 0.3  # 이보다 작거나
MIN_SIDE_M = 0.3  # 이보다 좁은 남은 조각은 버린다
STEP_M = 0.05  # 비스듬한 변이 있을 때 칸 크기


def _angle(poly) -> float:
    a, b = max(zip(poly, poly[1:] + poly[:1]), key=lambda e: math.dist(*e))
    t = math.atan2(b[1] - a[1], b[0] - a[0]) % (math.pi / 2)
    return t - math.pi / 2 if t > math.pi / 4 else t


def _turn(poly, t: float):
    if abs(t) < 1e-9:
        return [(float(x), float(y)) for x, y in poly]
    c, s = math.cos(t), math.sin(t)
    return [(x * c - y * s, x * s + y * c) for x, y in poly]


def _slanted(poly) -> bool:
    return any(abs(a[0] - b[0]) > 1e-4 and abs(a[1] - b[1]) > 1e-4 for a, b in zip(poly, poly[1:] + poly[:1]))


def _ticks(vals, lo, hi, fine: bool):
    out = {round(v, 4) for v in vals}
    if fine:  # shortcut: 비스듬한 변은 5 cm 계단으로 근사한다. 비스듬한 영역이 흔해지면 다각형 차집합 라이브러리로
        out |= {round(lo + i * STEP_M, 4) for i in range(int((hi - lo) / STEP_M) + 1)}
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


def _pieces(g: set, rect, cut) -> list[list]:
    """칸 묶음 하나를 구멍 없는 외곽들로. 외곽 넓이가 칸 넓이와 다르면(구멍, 꼭짓점만 닿은 곳) 나눈다:
    긴 쪽을 가로지르게, 새 영역(구멍) 가운데를 지나는 줄 cut = (열, 행)에서. 그 줄이 묶음을 못 나누면 가운데 열·행"""
    rects = [rect(c) for c in g]
    outline = rectangle_union_outline(rects)
    if outline and abs(poly_area(outline) - sum((r[2] - r[0]) * (r[3] - r[1]) for r in rects)) < 1e-6:
        return [outline]
    x0, y0 = min(r[0] for r in rects), min(r[1] for r in rects)
    x1, y1 = max(r[2] for r in rects), max(r[3] for r in rects)
    axes = (1, 0) if y1 - y0 > x1 - x0 else (0, 1)
    tries = [(a, cut[a]) for a in axes] + [(a, sorted({c[a] for c in g})[len({c[a] for c in g}) // 2]) for a in axes]
    for a, k in tries:
        halves = [{c for c in g if c[a] < k}, {c for c in g if c[a] >= k}]
        if all(halves):
            return [p for h in halves for part in _groups(h) for p in _pieces(part, rect, cut)]
    return []  # 칸 하나짜리는 늘 외곽과 넓이가 같아 여기 오지 않는다


def leftover(old, new):
    """old에서 new가 덮은 자리를 뺀 조각들(큰 것부터, m). 거의 안 겹치면 None, 다 덮였으면 []"""
    t = _angle(new)
    a, b = _turn(old, -t), _turn(new, -t)
    fine = _slanted(a) or _slanted(b)
    lo_x, hi_x = min(p[0] for p in a), max(p[0] for p in a)
    lo_y, hi_y = min(p[1] for p in a), max(p[1] for p in a)
    mx, my = sum(p[0] for p in b) / len(b), sum(p[1] for p in b) / len(b)  # 새 영역 가운데: 구멍이 남으면 여기서 자른다
    xs = _ticks([p[0] for p in a + b] + [mx], lo_x, hi_x, fine)
    ys = _ticks([p[1] for p in a + b] + [my], lo_y, hi_y, fine)
    cut = (sum(x < round(mx, 4) for x in xs), sum(y < round(my, 4) for y in ys))
    keep, gone = set(), 0.0
    for i, (x0, x1) in enumerate(zip(xs, xs[1:])):
        for j, (y0, y1) in enumerate(zip(ys, ys[1:])):
            mid = ((x0 + x1) / 2, (y0 + y1) / 2)
            if not in_poly(mid, a):
                continue
            if in_poly(mid, b):
                gone += (x1 - x0) * (y1 - y0)
            else:
                keep.add((i, j))
    if gone < MIN_OVERLAP_M2:
        return None
    rect = lambda c: (xs[c[0]], ys[c[1]], xs[c[0] + 1], ys[c[1] + 1])
    out = []
    for g in _groups(keep):
        for piece in _pieces(g, rect, cut):
            w = max(p[0] for p in piece) - min(p[0] for p in piece)
            h = max(p[1] for p in piece) - min(p[1] for p in piece)
            if poly_area(piece) >= MIN_PIECE_M2 and min(w, h) >= MIN_SIDE_M:
                out.append([(round(x, 4), round(y, 4)) for x, y in _turn(piece, t)])
    return sorted(out, key=poly_area, reverse=True)
