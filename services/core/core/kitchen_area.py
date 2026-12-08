"""주방 영역(바닥 다각형, 보통 사각형) 계산: 방 안인지, 배치 바닥이 영역 안인지, 벽에서 영역이 덮는 구간.

영역은 통로까지 포함한 설계 범위다. 영역 테두리를 벽으로 보지 않는다 (벽은 실제 room.walls만).
단위: 영역·방 좌표 m (평면 x, y = 3D x, z), 벽 구간 mm (정면도 s).
"""
from __future__ import annotations

import math
from recommender.collide import env as model_envelope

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


def _cuts(a, b, c, d):
    """선분 교차의 매개변수. 평행 중첩도 분할한다."""
    u, v = (b[0]-a[0], b[1]-a[1]), (d[0]-c[0], d[1]-c[1])
    cross = lambda x, y: x[0]*y[1]-x[1]*y[0]
    ca = (c[0]-a[0], c[1]-a[1])
    den = cross(u, v)
    if abs(den) < 1e-12:
        if abs(cross(ca, u)) > 1e-9:
            return []
        n = u[0]**2+u[1]**2 or 1e-12
        t0, t1 = sorted(((p[0]-a[0])*u[0]+(p[1]-a[1])*u[1])/n for p in (c,d))
        lo, hi = max(0., t0), min(1., t1)
        if lo > hi:  # 먼저 구간 교집합을 구해야 떨어진 경계를 끝점 교차로 오인하지 않는다.
            return []
        return [lo] if lo == hi else [lo, hi]
    t, s = cross(ca,v)/den, cross(ca,u)/den
    return [max(0., min(1.,t))] if -1e-9 <= t <= 1+1e-9 and -1e-9 <= s <= 1+1e-9 else []


def polygon_inside(body, region, tol=FOOT_TOL_M, interior_tol=None):
    """변을 모든 경계 교차점에서 나눠 검사한다. 좁은 오목부도 건너뛰지 않는다."""
    if not all(near_or_in(p, region, tol) for p in body):
        return False
    for a,b in zip(body, body[1:]+body[:1]):
        ts = sorted(set([0.,1.]+[t for c,d in zip(region,region[1:]+region[:1]) for t in _cuts(a,b,c,d)]))
        for x,y in zip(ts,ts[1:]):
            t=(x+y)/2
            p=(a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t)
            midpoint_tol = interior_tol if interior_tol is not None else tol if tol > FOOT_TOL_M else 1e-8
            if not near_or_in(p,region,midpoint_tol):
                return False
    return True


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
    edges = list(zip(pts,pts[1:]+pts[:1]))
    for i,(a,b) in enumerate(edges):
        if math.dist(a,b) < 1e-8:
            return "영역에 겹친 꼭짓점이 있어요"
        for j,(c,d) in enumerate(edges):
            if j <= i or j == i+1 or (i == 0 and j == len(edges)-1):
                continue
            if _cuts(a,b,c,d):
                return "영역 경계가 서로 교차해요"
    if poly_area(pts) < MIN_AREA_M2:
        return "영역이 너무 좁아요 (0.5 m × 0.5 m보다 넓게 그려 주세요)"
    outs = room_outlines(room)
    if outs and not any(polygon_inside(pts,o,EDGE_TOL_M) for o in outs):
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
    # Cabinet local +X is right and +Z is front. Include real finish geometry,
    # while leaving appliance/body dimensions untouched.
    ux, uz = vz, -vx
    envelope=model_envelope(p)
    x0,x1,z0,z1=-w/2-envelope["left"],w/2+envelope["right"],-d/2,d/2+envelope["front"]
    cab=p.get("cab") or {}
    parts=(cab.get("rear_finish") or {}).get("parts",[])+cab.get("worktop_extension_parts",[])
    for part in parts:
        b=part["box"]
        x0,x1=min(x0,b[0]/1000),max(x1,b[3]/1000)
        z0,z1=min(z0,b[2]/1000),max(z1,b[5]/1000)
    z1+=p.get("_front_extension_m") or 0
    return [(cx+a*ux+b*vx,cz+a*uz+b*vz) for a,b in ((x0,z0),(x1,z0),(x1,z1),(x0,z1))]


def foot_inside(p: dict, areas, required_front_m: float = 0.) -> bool:
    """본체와 필요한 앞쪽 사용 공간이 같은 단일 영역 안에 있어야 한다."""
    q = dict(p)
    required_front_m = max(required_front_m, p.get("required_front_m") or 0.)
    if required_front_m:
        q["_front_extension_m"] = required_front_m
    return any(polygon_inside(foot(q), a) for a in areas)


def wall_spans(fr, to_s, areas, L, touch_m):
    """실제 벽 면과 영역의 교차 구간. 떨어진 구간 사이를 합치지 않는다."""
    result=[]
    for area in areas:
        poly=[to_s(fr,p) for p in area]
        cuts={0.,float(L)}
        for a,b in zip(poly,poly[1:]+poly[:1]):
            cuts.update(max(0.,min(float(L),p[0])) for p in (a,b))
            if (a[1] < 0) != (b[1] < 0):
                cuts.add(max(0.,min(float(L),a[0]+(b[0]-a[0])*(-a[1])/(b[1]-a[1]))))
        cuts=sorted(cuts)
        for a,b in zip(cuts,cuts[1:]):
            if b-a > .1 and near_or_in(((a+b)/2,0.),poly,touch_m*1000):
                if result and abs(result[-1][1]-a)<.1:
                    result[-1][1]=round(b,1)
                else:
                    result.append([round(a,1),round(b,1)])
    return result


def wall_limit(fr: dict, to_s, areas, L: float, touch_m: float) -> list[float] | None:
    """벽 정면도에서 영역이 덮는 구간 [s0, s1] mm. 벽 면에서 touch_m 안에 있는 영역 테두리 점의 s 범위.
    영역이 벽에 안 닿으면 None (그 벽은 이 영역의 벽이 아니다)."""
    spans = wall_spans(fr, to_s, areas, L, touch_m)
    return max(spans, key=lambda x: x[1]-x[0]) if spans else None
