"""주방 영역(바닥 다각형, 보통 사각형) 계산: 방 안인지, 배치 바닥이 영역 안인지, 벽에서 영역이 덮는 구간.

영역은 통로까지 포함한 설계 범위다. 영역 테두리를 벽으로 보지 않는다 (벽은 실제 room.walls만).
단위: 영역·방 좌표 m (평면 x, y = 3D x, z), 벽 구간 mm (정면도 s).
"""
from __future__ import annotations

import math

EDGE_TOL_M = 0.10   # 방 테두리 판정 여유: 스캔 바닥 테두리와 벽 안쪽 면 차이 (벽 두께 반쯤). 설치 공차가 아니다
EDGE_STEP_M = 0.10  # 변을 이 간격으로 나눠 본다 (꼭짓점만 보면 ㄱ자 방의 빠진 곳을 지나는 변을 못 잡는다)
FOOT_TOL_M = 0.02   # 배치 바닥이 영역 안인지 볼 때 계산 오차
MIN_AREA_M2 = 0.25  # 이보다 좁은 영역은 잘못 그린 것으로 본다 (0.5 m × 0.5 m)


def _seg_dist(p, a, b) -> float:
    ax, ay = b[0] - a[0], b[1] - a[1]
    L2 = ax * ax + ay * ay or 1e-12
    t = max(0.0, min(1.0, ((p[0] - a[0]) * ax + (p[1] - a[1]) * ay) / L2))
    return math.dist(p, (a[0] + ax * t, a[1] + ay * t))


def in_poly(p, poly) -> bool:
    inside = False
    for i in range(len(poly)):
        a, b = poly[i], poly[(i + 1) % len(poly)]
        if (a[1] > p[1]) != (b[1] > p[1]) and p[0] < (b[0] - a[0]) * (p[1] - a[1]) / (b[1] - a[1]) + a[0]:
            inside = not inside
    return inside


def near_or_in(p, poly, tol: float) -> bool:
    return in_poly(p, poly) or min(_seg_dist(p, poly[i], poly[(i + 1) % len(poly)]) for i in range(len(poly))) <= tol


def poly_area(poly) -> float:
    n = len(poly)
    return abs(sum(poly[i][0] * poly[(i + 1) % n][1] - poly[(i + 1) % n][0] * poly[i][1] for i in range(n))) / 2


def room_outlines(room) -> list[list[tuple[float, float]]]:
    """방 바닥 테두리: 스캔 바닥(방마다) → 바닥 하나 → 벽 끝점을 감싼 사각형."""
    if getattr(room, "floors", None):
        return [[tuple(p) for p in f] for f in room.floors if len(f) >= 3]
    if getattr(room, "floor", None) and len(room.floor) >= 3:
        return [[tuple(p) for p in room.floor]]
    xs = [c for w in room.walls for c in (w.start[0], w.end[0])]
    ys = [c for w in room.walls for c in (w.start[1], w.end[1])]
    if not xs:
        return []
    return [[(min(xs), min(ys)), (max(xs), min(ys)), (max(xs), max(ys)), (min(xs), max(ys))]]


def check_zone(room, polygon) -> str | None:
    """주방 영역이 잘못 그려졌으면 까닭, 괜찮으면 None. 화면 검사를 믿지 않고 서버에서도 본다."""
    try:
        pts = [(float(x), float(y)) for x, y in polygon]
    except (TypeError, ValueError):
        return "영역 좌표가 숫자가 아니에요"
    if len(pts) < 3 or not all(math.isfinite(v) for p in pts for v in p):
        return "영역 좌표가 잘못됐어요"
    if poly_area(pts) < MIN_AREA_M2:
        return "영역이 너무 좁아요 (0.5 m × 0.5 m보다 넓게 그려 주세요)"
    outs = room_outlines(room)
    if outs and not all(any(near_or_in(p, o, EDGE_TOL_M) for o in outs) for p in _edge_points(pts)):
        return "주방 영역이 방 밖으로 나가요. 방 안쪽으로 다시 그려 주세요"
    return None


def _edge_points(pts) -> list[tuple[float, float]]:
    """꼭짓점 + 변 위 점(EDGE_STEP_M 간격) + 가운데. 변이 방 밖을 지나도 잡는다."""
    out, n = [], len(pts)
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        k = max(1, math.ceil(math.dist(a, b) / EDGE_STEP_M))
        out += [(a[0] + (b[0] - a[0]) * t / k, a[1] + (b[1] - a[1]) * t / k) for t in range(k)]
    out.append((sum(p[0] for p in pts) / n, sum(p[1] for p in pts) / n))
    return out


def foot(p: dict) -> list[tuple[float, float]]:
    """배치 바닥 사각형 네 모서리 (m). yaw는 장 앞쪽(벽 안쪽) 방향: 깊이 (cos, sin), 폭은 그에 수직."""
    (cx, cz), (w, _h, d), yaw = p["center_xz"], p["size_m"], p.get("yaw_rad") or 0.0
    vx, vz = math.cos(yaw), math.sin(yaw)
    ux, uz = -vz, vx
    return [(cx + a * w / 2 * ux + b * d / 2 * vx, cz + a * w / 2 * uz + b * d / 2 * vz) for a in (-1, 1) for b in (-1, 1)]


def foot_inside(p: dict, areas) -> bool:
    """바닥 네 모서리가 다 영역 안 (중심점만 보지 않는다)."""
    return all(any(near_or_in(c, a, FOOT_TOL_M) for a in areas) for c in foot(p))


def wall_limit(fr: dict, to_s, areas, L: float, touch_m: float) -> list[float] | None:
    """벽 정면도에서 영역이 덮는 구간 [s0, s1] mm. 벽 면에서 touch_m 안에 있는 영역 테두리 점의 s 범위.
    영역이 벽에 안 닿으면 None (그 벽은 이 영역의 벽이 아니다)."""
    ss = []
    for a in areas:
        n = len(a)
        for i in range(n):  # 변을 잘게 나눠 벽 가까운 부분만 본다
            p, q = a[i], a[(i + 1) % n]
            for k in range(21):
                t = k / 20
                s, off = to_s(fr, (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
                if -touch_m * 1000 <= off <= touch_m * 1000:
                    ss.append(s)
    if not ss:
        return None
    s0, s1 = max(0.0, min(ss)), min(L, max(ss))
    return [round(s0, 1), round(s1, 1)] if s1 > s0 else None
