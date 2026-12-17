"""영역 꺾이는 곳 직각 보정.

찍은 점이 벽 끝·격자에 따로 붙어 모서리가 89.x°가 되는 것을 편다. 기준은 집 벽 방향(가장 많은 벽이 놓인 방향과 그 직각).
벽 방향에서 TOL_DEG 안쪽으로 어긋난 변만 그 방향으로 돌리고, 꼭짓점은 이웃한 두 변이 만나는 점으로 다시 구한다 (닫힘 유지).
그보다 많이 기운 변(사다리꼴·45° 모따기)은 일부러 그린 것이라 방향을 그대로 둔다. 웹 apps/web/js/areas.js squareZone과 같은 규칙.
"""
from __future__ import annotations

import math

TOL_DEG = 3.0
_EXACT = 1e-9


def _ends(w):
    return (w.start, w.end) if hasattr(w, "start") else (w[0], w[1])


def house_angle(walls) -> float:
    """집 벽 방향(라디안, -45°~45°). 벽 길이로 무게를 준 4배각 평균. 벽이 없으면 0 (x·y축)"""
    s = c = 0.0
    for w in walls:
        a, b = _ends(w)
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy)
        t = 4 * math.atan2(dy, dx)
        s, c = s + L * math.sin(t), c + L * math.cos(t)
    return math.atan2(s, c) / 4 if (s or c) else 0.0


def _off(phi: float, base: float) -> float:
    """변 방향 phi가 가장 가까운 집 축(base + k·90°)에서 얼마나 비켜 있는지 (라디안, -45°~45°)"""
    q = math.pi / 2
    return (phi - base + q / 2) % q - q / 2


def _meet(p, u, q, v):
    """점 p 방향 u 직선과 점 q 방향 v 직선이 만나는 점. 나란하면 None"""
    den = u[0] * v[1] - u[1] * v[0]
    if abs(den) < 1e-12:
        return None
    t = ((q[0] - p[0]) * v[1] - (q[1] - p[1]) * v[0]) / den
    return [p[0] + u[0] * t, p[1] + u[1] * t]


def square_zone(poly: list, walls, tol_deg: float = TOL_DEG) -> list:
    """조금 어긋난 모서리를 직각으로 편 다각형. 고칠 변이 없으면 받은 것을 그대로 돌려준다."""
    pts = [[float(p[0]), float(p[1])] for p in poly]
    n = len(pts)
    if n < 3:
        return poly
    base, tol = house_angle(walls), math.radians(tol_deg)
    # 변마다 [시작, 끝, 펼 방향(없으면 None), 실제로 돌리는지]
    edges = []
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        phi = math.atan2(b[1] - a[1], b[0] - a[0])
        d = _off(phi, base)
        edges.append([a, b, phi - d if abs(d) <= tol else None, _EXACT < abs(d) <= tol])
    if not any(e[3] for e in edges):
        return poly
    # 같은 축으로 펴는 이웃 변 둘은 한 변으로 (사이 꼭짓점이 일직선 위)
    merged = True
    while merged and len(edges) > 3:
        merged = False
        for i in range(len(edges)):
            e, f = edges[i], edges[(i + 1) % len(edges)]
            if e[2] is not None and f[2] is not None and abs(math.sin(e[2] - f[2])) < 1e-9:
                e[1], e[3] = f[1], e[3] or f[3]
                edges.pop((i + 1) % len(edges))
                merged = True
                break
    m = len(edges)
    lines = []
    for i, (a, b, th, _moving) in enumerate(edges):
        if th is None:  # 일부러 기운 변: 원래 두 점을 지나는 그대로
            lines.append((a, (b[0] - a[0], b[1] - a[1])))
            continue
        # 이 변을 어느 점에 걸고 돌릴지: 다른 쪽 변이 안 움직이는 끝점(먼저 찍은 쪽 먼저), 둘 다 움직이면 가운데
        prev_still, next_still = not edges[i - 1][3], not edges[(i + 1) % m][3]
        at = a if prev_still else b if next_still else [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2]
        lines.append((at, (math.cos(th), math.sin(th))))
    out = []
    for i in range(m):
        p = _meet(*lines[i - 1], *lines[i])
        q = p if p is not None else edges[i][0]
        out.append([round(q[0], 6) + 0.0, round(q[1], 6) + 0.0])  # 소수 6자리(1 µm): 계산 찌꺼기(1e-16)를 없앤다
    return out
