"""가구 밀착·충돌 막기 (docs/specs/collide.md).

끄는 가구(또는 그룹)가 다른 가구·벽을 지나가지 못하게, 이동 경로를 따라 처음 닿는 자리에서 멈춘다.
화면(apps/web/js/collide.js)과 같은 계산이다. 둘이 같은 답을 내는지 tests/unit/test_collide.py가 견준다.

상자(body) = {id, xz: [x, y], yaw, w, d, y0, y1}. 평면에서는 돌린 직사각형, 높이는 y0~y1.
폭 축 u = (sin yaw, -cos yaw), 깊이 축 v = (cos yaw, sin yaw) — snap.js와 같다.
- 맞닿음(겹친 깊이 ≤ CONTACT_M)은 겹침이 아니다. 높이가 겹치지 않으면(상부장 ↔ 하부장) 평면에서 겹쳐도 괜찮다.
- 처음부터 겹쳐 있던 것(예전에 저장된 자리)은 빼낼 수는 있고 더 깊이 넣을 수는 없다.
- 막히면 그 자리에서 맞닿은 면을 따라 남은 만큼 미끄러진다 (한 번).
- 문·트인 곳은 벽이 아니다 (그 위 윗벽만 막는다). 벽 너머로 넘기는 것(moveThrough)은 화면에만 있다: 서버는 도착 자리만 본다.
"""
from __future__ import annotations

import math

EPS_M = 1e-6       # 부동소수 오차
CONTACT_M = 2e-4   # 옮길 때 이 깊이까지는 막지 않는다 (저장할 때 0.1 mm로 반올림한 자리끼리 걸리지 않게. 판정은 recommender.pose가 그대로 엄격하게 본다)
JOIN_M = 0.005     # 바닥 테두리: 이만큼 어긋난 벽 끝은 이어진 것으로 본다 (옮긴 벽은 mm 반올림이라 1 mm 안쪽으로 어긋난다)
GAP_M = 1e-5       # 막혀 멈출 때는 이만큼 덜 가서 선다 (판정 recommender.pose.overlaps가 맞닿음으로 보게)
WALL_SLACK_M = 0.002  # 집에 원래 있던 가구가 벽에 이만큼 걸치는 것은 막지 않는다 (도면·스캔 자리의 mm 반올림)
STEP_M = 0.01      # 경로를 이 간격으로 본다 (가장 얇은 벽·장보다 훨씬 작다)
MAX_STEPS = 4000
BISECT = 40
WALL_H_M = 100.0   # 벽은 높이 제한 없이 막는다


def tucks(a: str | None, b: str | None) -> bool:
    """식탁과 의자는 서로 막지 않는다: 의자는 식탁 밑으로 들어가고, 식탁은 밑에 넣어 둔 의자 위로 지나간다 (웹 collide.js와 같다)"""
    return {a, b} == {"table", "chair"}
PASS_SILL_M, PASS_H_M = 0.1, 1.8  # 바닥까지 내려온 이만큼 높은 유리문은 지나다닌다 (화면 walk.js passable과 같다)


def _axes(yaw: float):
    return (math.sin(yaw), -math.cos(yaw)), (math.cos(yaw), math.sin(yaw))


def _r(x: float) -> float:
    return round(x, 12)


def env(x: dict) -> dict:
    """본체 밖으로 그린 만큼 (m): front 손잡이·스펙보다 깊은 모델, top 천장 마감판·수전·스펙보다 큰 모델, left·right."""
    e = x.get("env_m") or {}
    return {k: float(e.get(k) or 0.0) for k in ("front", "top", "left", "right")}


def span(x: dict, outer: bool = False) -> tuple[float, float]:
    """배치의 밑면·윗면 높이 (m). base_m = 놓는 면 (바닥·가구 윗면·벽에 건 높이).
    drop_m = 몸통이 그 면 아래로 들어간 깊이 (빌트인 인덕션: 상판에 닿는 면이 원점인 모델). 화면 모델과 같은 상자다.
    outer면 본체 위로 나온 부재(env_m.top)까지."""
    y0 = float(x.get("base_m") or 0.0) - float(x.get("drop_m") or 0.0)
    return y0, y0 + float(x["size_m"][1]) + (env(x)["top"] if outer else 0.0)


def body(x: dict, kind: str = "placement") -> dict:
    """배치 하나 → 상자. 겹침은 화면에 그린 외곽으로 본다: 본체 + 손잡이·마감판·수전(env_m), 높이는 span."""
    w, _h, d = x["size_m"]
    y0, y1 = span(x, outer=True)
    e = env(x)
    (ux, uy), (vx, vy) = _axes(float(x["yaw_rad"]))
    du, dv = (e["right"] - e["left"]) / 2, e["front"] / 2  # 등은 그대로, 앞으로만 는다
    cx, cz = float(x["center_xz"][0]) + ux * du + vx * dv, float(x["center_xz"][1]) + uy * du + vy * dv
    return {"id": x["placement_id"], "xz": [cx, cz], "yaw": float(x["yaw_rad"]),
            "w": float(w) + e["left"] + e["right"], "d": float(d) + e["front"], "y0": y0, "y1": y1}


def _passable(o: dict) -> bool:
    return o.get("type") != "window" or (float(o.get("sill_m") or 0.0) <= PASS_SILL_M and o["height_m"] >= PASS_H_M)


def _walls(wl: dict, openings) -> list[dict]:
    """벽 → 막는 상자들. 지나다니는 문 자리는 비우고 그 위 윗벽만 남긴다. 같은 벽 토막은 key로 가린다."""
    (sx, sy), (ex, ey) = wl["start"], wl["end"]
    dx, dy = ex - sx, ey - sy
    L = math.hypot(dx, dy)
    if L < 1e-6:
        return []
    out: list[dict] = []

    def piece(u0, u1, y0):
        if u1 - u0 <= EPS_M:
            return
        m = (u0 + u1) / 2 / L
        out.append({"id": wl["wall_id"], "key": f"{wl['wall_id']}#{len(out)}", "xz": [sx + dx * m, sy + dy * m],
                    "yaw": math.atan2(dy, dx) + math.pi / 2, "w": u1 - u0, "d": float(wl.get("thickness_m") or 0.1),
                    "y0": y0, "y1": WALL_H_M})

    u = 0.0
    for o in sorted((o for o in openings if o.get("wall_id") == wl["wall_id"] and _passable(o)), key=lambda o: o["offset_m"]):
        u0, u1 = max(u, float(o["offset_m"])), min(L, float(o["offset_m"]) + float(o["width_m"]))
        if u1 - u0 <= EPS_M:
            continue
        piece(u, u0, 0.0)
        piece(u0, u1, float(o.get("sill_m") or 0.0) + float(o["height_m"]))
        u = u1
    piece(u, L, 0.0)
    return out


def thin_walls(obstacles: list[dict], m: float = WALL_SLACK_M) -> list[dict]:
    """집에 원래 있던 가구를 옮길 때: 벽 상자를 사방 m만큼 얇게 본다 (칸에 꼭 맞는 붙박이장이 mm 반올림만으로 옆벽에 걸리지 않게)."""
    return [{**o, "w": max(0.0, o["w"] - 2 * m), "d": max(0.0, o["d"] - 2 * m)} if o.get("key") else o for o in obstacles]


def _object(o: dict) -> dict:
    # 스캔 가구는 3D에서 -yaw로 돌려 그린다 (폭 = 3D x축) → 배치 yaw로는 +90°
    bb, pos = o["bbox_m"], o["position"]
    return {"id": o["object_id"], "xz": [float(pos[0]), float(pos[2])], "yaw": float(o.get("yaw_rad") or 0.0) + math.pi / 2,
            "w": float(bb["w"]), "d": float(bb["d"]), "y0": float(pos[1]) - bb["h"] / 2, "y1": float(pos[1]) + bb["h"] / 2}


def bodies_from(placements: list[dict], walls: list[dict], objects: list[dict], movers: list[str], *,
                flat=(), hidden=(), slot_hosts=(), scan_hosts=(), openings=()) -> list[dict]:
    """끄는 것(movers)이 부딪힐 수 있는 상자들.

    빼는 것: 끄는 것 자신(그룹이면 구성원 모두), 같이 움직이는 것(위에 올린 가전·장 속 가전·같이 놓은 하부장),
    장 속에 든 가전(장이 대신 막는다), 바닥에 까는 것(러그), 치운 가구·철거한 벽.
    slot_hosts가 있으면(장 칸에 끼우는 빌트인을 끄는 중) 그 장들과 스캔 하부장(scan_hosts)은 막지 않는다 — 끼우기 규칙이 따로 있다.
    """
    move = set(movers)
    by_id = {x.get("placement_id"): x for x in placements}
    me = [by_id[i] for i in movers if i in by_id]
    linked = set()
    for m in me:
        for k in ("on", "in_cab", "host_of"):
            if m.get(k):
                linked.add(m[k])
    gone, flat, hosts, scans = set(hidden), set(flat), set(slot_hosts), set(scan_hosts)
    out = []
    for x in placements:
        i = x.get("placement_id")
        if i in move or i in linked or not x.get("size_m") or x.get("sku") in flat or x.get("in_cab"):
            continue
        if any(x.get(k) in move for k in ("on", "host_of")):
            continue
        if x.get("sku") in hosts:
            continue
        out.append(body(x))
    for wl in walls:
        if wl.get("wall_id") not in gone:
            out += _walls(wl, openings)
    for o in objects:
        if o.get("object_id") in gone or (hosts and o.get("object_id") in scans):
            continue
        out.append(_object(o))
    return out


def penetration(a: dict, b: dict):
    """a가 b에 들어간 깊이와 b → a 방향(빼내는 쪽). 음수면 떨어져 있다. 높이가 안 겹치면 (-1, None)."""
    if min(a["y1"], b["y1"]) - max(a["y0"], b["y0"]) <= EPS_M:
        return -1.0, None
    ua, va = _axes(a["yaw"])
    ub, vb = _axes(b["yaw"])
    dx, dy = a["xz"][0] - b["xz"][0], a["xz"][1] - b["xz"][1]
    best, normal = math.inf, None
    for ax in (ua, va, ub, vb):
        ra = a["w"] / 2 * abs(ua[0] * ax[0] + ua[1] * ax[1]) + a["d"] / 2 * abs(va[0] * ax[0] + va[1] * ax[1])
        rb = b["w"] / 2 * abs(ub[0] * ax[0] + ub[1] * ax[1]) + b["d"] / 2 * abs(vb[0] * ax[0] + vb[1] * ax[1])
        dist = dx * ax[0] + dy * ax[1]
        ov = ra + rb - abs(dist)
        if ov < best:
            best = ov
            normal = (ax[0], ax[1]) if dist >= 0 else (-ax[0], -ax[1])
    return best, normal


def _at(bx: dict, dx: float, dy: float) -> dict:
    return {**bx, "xz": [bx["xz"][0] + dx, bx["xz"][1] + dy]}


def _near(movers, delta, obstacles):
    """경로 근처에 있는 것만 본다 (빠르게)."""
    out = []
    L = math.hypot(*delta)
    for o in obstacles:
        ro = math.hypot(o["w"], o["d"]) / 2
        for m in movers:
            rm = math.hypot(m["w"], m["d"]) / 2
            mid = (m["xz"][0] + delta[0] / 2, m["xz"][1] + delta[1] / 2)
            if math.dist(mid, o["xz"]) <= rm + ro + L / 2 + 1e-6:
                out.append(o)
                break
    return out


def _first_hit(movers, base, obstacles, dx, dy, stop=False, slack=0.0):
    for m in movers:
        for o in obstacles:
            pen, _ = penetration(_at(m, dx, dy), o)
            was = base[(m["id"], o.get("key") or o["id"])]
            if pen > (was - GAP_M if stop else max(was + EPS_M, slack)):  # 겹친 만큼 더해 주면 조금씩 밀어 파고든다
                return m, o
    return None


def _run(movers, delta, obstacles, base, slack=0.0):
    """경로를 따라 처음 막히는 자리까지. (갈 수 있는 이동, 막은 것 (mover, obstacle) 또는 None)"""
    L = math.hypot(*delta)
    if L < 1e-9:
        return (0.0, 0.0), None
    n = min(MAX_STEPS, max(1, math.ceil(L / STEP_M)))
    lo = 0.0
    for i in range(1, n + 1):
        t = i / n
        hit = _first_hit(movers, base, obstacles, delta[0] * t, delta[1] * t, slack=slack)
        if hit:
            hi = t
            for _ in range(BISECT):
                mid = (lo + hi) / 2
                h2 = _first_hit(movers, base, obstacles, delta[0] * mid, delta[1] * mid, stop=True)
                if h2:
                    hi, hit = mid, h2
                else:
                    lo = mid
            return (delta[0] * lo, delta[1] * lo), hit
        lo = t
    return (delta[0], delta[1]), None


def fits(movers: list[dict], delta, obstacles: list[dict]) -> bool:
    """delta만큼 옮긴 자리에서 더 겹치는 것이 없는지 (경로는 안 본다 — 화면이 이미 경로를 검사해 온 자리를 저장할 때)."""
    for m in movers:
        moved = _at(m, float(delta[0]), float(delta[1]))
        for o in obstacles:
            if penetration(moved, o)[0] > max(penetration(m, o)[0] + EPS_M, CONTACT_M):
                return False
    return True


def _obstacle_sweep(movers: list[dict], delta, obstacles: list[dict]) -> dict:
    """movers(같이 움직이는 상자들)를 delta만큼 옮길 때 실제로 갈 수 있는 이동.

    돌려주는 것: {delta: [dx, dy], hit: 막은 것 id 또는 None, by: 부딪힌 구성원 id, normal: 빼내는 쪽}
    """
    delta = (float(delta[0]), float(delta[1]))
    obs = _near(movers, delta, obstacles)
    base = {}
    for m in movers:
        for o in obs:
            base[(m["id"], o.get("key") or o["id"])] = max(0.0, penetration(m, o)[0])
    (dx, dy), hit = _run(movers, delta, obs, base)
    if not hit:
        return {"delta": [_r(dx), _r(dy)], "hit": None, "by": None, "normal": None}
    m, o = hit
    # 맞닿은 면의 방향: 막힌 바로 다음 자리에서 본다
    t_over = 1e-4 / max(math.hypot(*delta), 1e-9)
    _, n = penetration(_at(m, dx + delta[0] * t_over, dy + delta[1] * t_over), o)
    if n:
        rx, ry = delta[0] - dx, delta[1] - dy
        along = rx * n[0] + ry * n[1]
        tx, ty = rx - along * n[0], ry - along * n[1]
        if math.hypot(tx, ty) > 1e-6:
            moved = [_at(mm, dx, dy) for mm in movers]
            (sx, sy), _ = _run(moved, (tx, ty), obs, base)
            dx, dy = dx + sx, dy + sy
    # 반올림만큼 빠듯한 틈 어귀에서 선 것이면 CONTACT_M까지 봐주고 끝까지 간다. 옆 장에 밀어 붙인 것(목표 코앞에서 선 것)은 닿기 전에 선 그대로
    if math.hypot(delta[0] - dx, delta[1] - dy) > 1e-3 and not _run(movers, delta, obs, base, CONTACT_M)[1]:
        return {"delta": [_r(delta[0]), _r(delta[1])], "hit": None, "by": None, "normal": None}
    return {"delta": [_r(dx), _r(dy)], "hit": o["id"], "by": m["id"], "normal": [_r(n[0]), _r(n[1])] if n else None}


def floors_from(room) -> list:
    """집 전체 바닥. 선택한 주방 영역이나 벽의 감싸는 사각형을 쓰지 않는다."""
    get = room.get if isinstance(room, dict) else lambda k, default=None: getattr(room, k, default)
    floors = [f for f in (get("floors") or []) if len(f) >= 3]
    if floors:
        return floors
    if get("floor") and len(get("floor")) >= 3:
        return [get("floor")]
    from worker.outline import floor_outline
    from types import SimpleNamespace
    walls = [SimpleNamespace(**w) if isinstance(w, dict) else w for w in (get("walls") or [])]
    outline = floor_outline(walls, tol=JOIN_M) or floor_outline(walls)
    return [outline] if outline else []


def _cross(a, b):
    return a[0]*b[1]-a[1]*b[0]


def _cuts(a, b, c, d):
    u, v, ca = (b[0]-a[0],b[1]-a[1]), (d[0]-c[0],d[1]-c[1]), (c[0]-a[0],c[1]-a[1])
    den = _cross(u,v)
    if abs(den) < 1e-12:
        if abs(_cross(ca,u)) > 1e-10:
            return []
        n = u[0]**2+u[1]**2 or 1e-12
        lo, hi = sorted(((p[0]-a[0])*u[0]+(p[1]-a[1])*u[1])/n for p in (c,d))
        return [max(0.,lo), min(1.,hi)] if max(0.,lo) <= min(1.,hi) else []
    t, s = _cross(ca,v)/den, _cross(ca,u)/den
    return [max(0.,min(1.,t))] if -1e-10 <= t <= 1+1e-10 and -1e-10 <= s <= 1+1e-10 else []


def _edges(poly):
    return list(zip(poly, poly[1:]+poly[:1]))


def _inside(p, poly, tol=EPS_M):
    inside = False
    for a,b in _edges(poly):
        dx,dy=b[0]-a[0],b[1]-a[1]
        t=max(0.,min(1.,((p[0]-a[0])*dx+(p[1]-a[1])*dy)/(dx*dx+dy*dy or 1e-12)))
        if math.hypot(p[0]-a[0]-t*dx,p[1]-a[1]-t*dy) <= tol:
            return True
        if (a[1]>p[1]) != (b[1]>p[1]) and p[0] < a[0]+dx*(p[1]-a[1])/dy:
            inside = not inside
    return inside


def _pieces(a,b,edges):
    ts=sorted(set([0.,1.]+[t for c,d in edges for t in _cuts(a,b,c,d)]))
    for lo,hi in zip(ts,ts[1:]):
        if hi-lo > 1e-12:
            t=(lo+hi)/2
            yield (a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t)


def _in_floors(poly, floors):
    if not floors:
        return True  # 측정 바닥도 닫힌 외곽도 없으면 기존 충돌 판정을 보존한다.
    covered=lambda p:any(_inside(p,f) for f in floors)
    # 대부분의 이동은 바닥 하나 안에서 끝난다. 이 경우 합집합의 내부 구멍은 없다.
    for f in floors:
        if all(_inside(p,f) for p in poly) and all(_inside(p,f) for a,b in _edges(poly) for p in _pieces(a,b,_edges(f))):
            return True
    edges=[e for f in floors for e in _edges(f)]
    if not all(covered(p) for p in poly):
        return False
    if any(not covered(p) for a,b in _edges(poly) for p in _pieces(a,b,edges)):
        return False
    # 외곽이 모두 안이어도 여러 바닥 사이의 빈 구멍을 가구가 덮으면 안 된다.
    # 합집합 내부의 맞닿는 이음새는 양쪽이 모두 covered라 허용한다.
    for a,b in edges:
        if (max(a[0],b[0]) < min(p[0] for p in poly)-EPS_M or min(a[0],b[0]) > max(p[0] for p in poly)+EPS_M
                or max(a[1],b[1]) < min(p[1] for p in poly)-EPS_M or min(a[1],b[1]) > max(p[1] for p in poly)+EPS_M):
            continue
        dx,dy=b[0]-a[0],b[1]-a[1]
        length=math.hypot(dx,dy)
        if length < 1e-12:
            continue
        for p in _pieces(a,b,edges+_edges(poly)):
            for sign in (-1,1):
                q=(p[0]-dy/length*EPS_M*4*sign,p[1]+dx/length*EPS_M*4*sign)
                if _inside(q,poly,0.) and not covered(q):
                    return False
    return True


def _corners(m):
    u,v=_axes(m['yaw'])
    return [(m['xz'][0]+u[0]*m['w']/2*a+v[0]*m['d']/2*b,
             m['xz'][1]+u[1]*m['w']/2*a+v[1]*m['d']/2*b) for a,b in ((-1,-1),(1,-1),(1,1),(-1,1))]


def fits_floor(movers, delta, floors) -> bool:
    """회전한 표시 외곽 전체가 집 바닥 합집합 안인지. 높이·카테고리로 우회하지 않는다."""
    return all(_in_floors(_corners(_at(m,*delta)),floors) for m in movers)


def _hull(points):
    pts=sorted(set(points))
    def half(seq):
        out=[]
        for p in seq:
            while len(out)>1 and _cross((out[-1][0]-out[-2][0],out[-1][1]-out[-2][1]),(p[0]-out[-1][0],p[1]-out[-1][1])) <= 0:
                out.pop()
            out.append(p)
        return out
    return half(pts)[:-1]+half(reversed(pts))[:-1]


def _floor_sweep(movers, delta, floors):
    """평행이동으로 쓸고 간 볼록 외곽을 검사해 1cm보다 좁은 바깥 틈도 건너지 않는다."""
    if not floors:
        return None
    for m in movers:
        if not fits_floor([m],[0,0],floors) and not fits_floor([m],delta,floors):
            return {'delta':[0.,0.], 'hit':'__floor__','by':m['id'],'normal':None}
    starts=[]
    edges=[e for f in floors for e in _edges(f)]
    for m in movers:
        entry=0.
        if not fits_floor([m],[0,0],floors):
            corners=_corners(m)
            # 위상이 달라지는 모든 꼭짓점/변 교차 시각에서 나눠 최초 복귀점을 찾는다.
            ts=sorted(set([0.,1.]+[t for p in corners for a,b in edges for t in _cuts(p,(p[0]+delta[0],p[1]+delta[1]),a,b)]
                +[t for f in floors for p in f for a,b in _edges(corners) for t in _cuts(p,(p[0]-delta[0],p[1]-delta[1]),a,b)]))
            entry=next((lo for lo,hi in zip(ts,ts[1:]) if fits_floor([m],[delta[0]*(lo+hi)/2,delta[1]*(lo+hi)/2],floors)),1.)
        starts.append((m,entry))
    def member_valid(m,entry,t):
        return t < entry or _in_floors(_hull(_corners(_at(m,delta[0]*entry,delta[1]*entry))+_corners(_at(m,delta[0]*t,delta[1]*t))),floors)
    def valid(t):
        return all(member_valid(m,entry,t) for m,entry in starts)
    if valid(1.):
        return None
    lo,hi=0.,1.
    for _ in range(BISECT):
        mid=(lo+hi)/2
        if valid(mid):lo=mid
        else:hi=mid
    t=max(0.,lo-GAP_M/max(math.hypot(*delta),GAP_M))
    failed=next((m for m,entry in starts if not member_valid(m,entry,hi)),starts[0][0])
    return {'delta':[_r(delta[0]*t),_r(delta[1]*t)],'hit':'__floor__','by':failed['id'],'normal':None}


def sweep(movers: list[dict], delta, obstacles: list[dict], *, floors=()) -> dict:
    """기존 벽·물체 충돌과 전체 집 바닥 경계 중 먼저 닿는 곳에서 멈춘다."""
    boundary=_floor_sweep(movers,delta,floors)
    limited=boundary['delta'] if boundary else delta
    result=_obstacle_sweep(movers,limited,obstacles)
    # 벽을 따라 미끄러지는 2차 경로도 바닥 밖으로 나가지 않는다.
    clipped=_floor_sweep(movers,result['delta'],floors)
    return clipped or (boundary if boundary and result['hit'] is None else result)


# ---- 선택 묶음 돌리기 (여러 개를 한 묶음으로, 기준점 둘레로) ----
def turn_body(m: dict, pivot, angle: float) -> dict:
    """상자 하나를 pivot 둘레로 angle만큼 돌린 모습. 자리는 돌리고 방향(yaw)은 같은 만큼 더한다."""
    c, s = math.cos(angle), math.sin(angle)
    dx, dy = m["xz"][0] - pivot[0], m["xz"][1] - pivot[1]
    return {**m, "xz": [pivot[0] + dx * c - dy * s, pivot[1] + dx * s + dy * c], "yaw": m["yaw"] + angle}


def turn_sweep(movers: list[dict], pivot, angle: float, obstacles: list[dict], *, floors=()) -> dict:
    """movers를 pivot 둘레로 angle만큼 같이 돌릴 때 끝 자리와 도는 길을 본다 (옮기기 sweep과 같은 겹침 규칙).

    - 구성원끼리는 같이 돌아 서로 막지 않는다. 처음부터 겹쳐 있던 바깥 상자는 그 구성원에게는 판정하지 않는다
      (겹침 깊이 SAT는 돌리면 저절로 달라져서 제자리에서 돌기만 해도 막게 된다. 식탁 밑에 남긴 의자 같은 허용 겹침).
    - 바닥 경계: 처음에 바닥 안이던 구성원이 도중이나 끝에 바닥 밖으로 나가면 막힌다 ('__floor__').
    돌려주는 것: {ok, hits: [{by: 막힌 구성원, hit: 막은 것}]} — 구성원마다 처음 막힌 것 하나씩. 멈추지 않고 되돌린다는 뜻.
    """
    angle = float(angle)
    if not movers or abs(angle) < 1e-12:
        return {"ok": True, "hits": []}
    reach = max(math.dist(m["xz"], pivot) + math.hypot(m["w"], m["d"]) / 2 for m in movers)
    obs = [o for o in obstacles if math.dist(o["xz"], pivot) <= reach + math.hypot(o["w"], o["d"]) / 2 + 1e-6]
    free = {m["id"]: [o for o in obs if penetration(m, o)[0] <= EPS_M] for m in movers}
    inside = {m["id"] for m in movers if not floors or fits_floor([m], [0, 0], floors)}
    n = min(MAX_STEPS, max(2, math.ceil(reach * abs(angle) / STEP_M)))
    hits: dict[str, str] = {}
    for i in range(1, n + 1):
        a = angle * i / n
        for m in movers:
            if m["id"] in hits:
                continue
            t = turn_body(m, pivot, a)
            o = next((o for o in free[m["id"]] if penetration(t, o)[0] > EPS_M), None)
            if o is not None:
                hits[m["id"]] = o["id"]
            elif floors and m["id"] in inside and not fits_floor([t], [0, 0], floors):
                hits[m["id"]] = "__floor__"
    out = [{"by": m["id"], "hit": hits[m["id"]]} for m in movers if m["id"] in hits]
    return {"ok": not out, "hits": out}
