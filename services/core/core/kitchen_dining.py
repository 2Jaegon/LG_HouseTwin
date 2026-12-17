"""가구를 생성하지 않는 식탁·의자 인출 자리 예약. m 단위의 가상 장애물."""
from __future__ import annotations

import hashlib
import json
import math
from contextlib import contextmanager
from contextvars import ContextVar
from copy import deepcopy

from .kitchen_area import polygon_inside, _cuts, in_poly


_RESERVATIONS = ContextVar("dining_reservations", default=None)


@contextmanager
def reservation_cache():
    """현재 배치안 계산 한 번에 한해 동일한 입력의 식탁 자리를 재사용한다."""
    token = _RESERVATIONS.set({})
    try:
        yield
    finally:
        _RESERVATIONS.reset(token)


def overlap(a, b):
    """일반 단순 다각형 교차. 오목한 형상을 볼록 SAT로 합치지 않는다."""
    if any(in_poly(p, b) for p in a) or any(in_poly(p, a) for p in b):
        return True
    return any(_cuts(p, q, r, s) for p,q in zip(a, a[1:]+a[:1]) for r,s in zip(b, b[1:]+b[:1]))


def _box(x, z, w, d, yaw):
    u,v=(math.cos(yaw), math.sin(yaw)),(-math.sin(yaw),math.cos(yaw))
    return [[round(x+a*u[0]+b*v[0],5), round(z+a*u[1]+b*v[1],5)] for a,b in ((-w/2,-d/2),(w/2,-d/2),(w/2,d/2),(-w/2,d/2))]


def _bounds(polygon):
    xs, zs = zip(*polygon)
    return min(xs), min(zs), max(xs), max(zs)


def _blocked(clearance, obstacles):
    # 확실히 떨어진 벽만 건너뛴다. 경계가 닿거나 겹치면 원래 다각형 검사를 거친다.
    left, top, right, bottom = _bounds(clearance)
    for (x0, z0, x1, z1), polygon in obstacles:
        if x1 < left or right < x0 or z1 < top or bottom < z0:
            continue
        if overlap(clearance, polygon):
            return True
    return False


def reservations(polygon, seats, obstacles=(), *, limit=16):
    """선택 영역에 전체 본체+의자 인출 공간이 들어가는 결정적 후보. 치수는 설계 가정."""
    cache = _RESERVATIONS.get()
    if cache is None:
        return _reservations(polygon, seats, obstacles, limit)

    key = json.dumps([polygon, seats, obstacles, limit], separators=(",", ":"))
    if key not in cache:
        cache[key] = _reservations(polygon, seats, obstacles, limit)
    return deepcopy(cache[key])


def _reservations(polygon, seats, obstacles, limit):
    if len(polygon) < 3:
        return []
    seats = min(6, max(1, seats))
    width = 900 if seats <= 2 else 1400 if seats <= 4 else 1800
    depth = 800 if seats <= 4 else 900
    # Chairs are on the two long sides. 750 mm is a planning allowance for
    # pulling out a chair; actual chosen chairs/table must be measured later.
    ew, ed = width/1000 + .2, depth/1000 + 1.5
    x0,x1=min(p[0] for p in polygon),max(p[0] for p in polygon)
    z0,z1=min(p[1] for p in polygon),max(p[1] for p in polygon)
    angles = sorted({round(math.atan2(b[1]-a[1],b[0]-a[0]) % math.pi,6) for a,b in zip(polygon,polygon[1:]+polygon[:1])})
    bounded = [(_bounds(o), o) for o in obstacles if o]
    out=[]
    for yaw in angles:
        bw=abs(math.cos(yaw))*ew+abs(math.sin(yaw))*ed
        bd=abs(math.sin(yaw))*ew+abs(math.cos(yaw))*ed
        if bw>x1-x0 or bd>z1-z0:
            continue
        nx,nz=max(1,math.ceil((x1-x0-bw)/.35)), max(1,math.ceil((z1-z0-bd)/.35))
        for iz in range(nz+1):
            for ix in range(nx+1):
                x=x0+bw/2+(x1-x0-bw)*ix/nx
                z=z0+bd/2+(z1-z0-bd)*iz/nz
                clearance=_box(x,z,ew,ed,yaw)
                if not polygon_inside(clearance, polygon, tol=0) or _blocked(clearance, bounded):
                    continue
                table=_box(x,z,width/1000,depth/1000,yaw)
                ident=hashlib.sha1(json.dumps([table,seats],sort_keys=True).encode()).hexdigest()[:12]
                out.append({"hint_id":ident,"mode":"separate","table_polygon_m":table,"clearance_polygons_m":[clearance],
                    "seats":seats,"label":f"식탁 추천 자리 · {seats}석 가정 · 의자 인출 공간 포함",
                    "dimensions_mm":[width,depth,750],"source":"planning_default","confirmed":False,
                    "assumptions":["제품 미선택: 식탁·의자 크기는 설계 가정", "별도 식탁·의자는 실제 가구로 추가하지 않아요"],
                    "_key":(-z, x, yaw)})
    # Spread candidates rather than retaining sixteen neighboring grid cells.
    out.sort(key=lambda r:r.pop("_key"))
    chosen=[]
    for r in out:
        p=r["table_polygon_m"]; center=[sum(x[i] for x in p)/4 for i in (0,1)]
        if any(math.dist(center,[sum(x[i] for x in c["table_polygon_m"])/4 for i in (0,1)]) < .7 for c in chosen):
            continue
        chosen.append(r)
        if len(chosen)>=limit:
            break
    return chosen


def obstacles_for(room, scene, *, product_lookup=None, rule_lookup=None):
    """실제 벽 부피, 장 작동 공간, 유지 가구, 문 스윙을 식탁 예약에서 뺀다."""
    from .kitchen_area import foot
    from recommender.pose import rect
    from worker.wall_gaps import corner_fill, slabs_of_walls
    hidden=set(scene.get("hidden_objects") or [])
    out=[rect((o.position[0],o.position[2]),o.yaw_rad,o.bbox_m.w,o.bbox_m.d) for o in room.objects if o.object_id not in hidden]
    # The selected polygon is a design boundary, not a map of solid walls.
    # Match the rendered wall thickness and filled corners, including short
    # piers entirely inside the table/chair polygon. Visibility never removes
    # a physical wall. Floor-level portals retain their passage clearance below.
    growth=corner_fill(slabs_of_walls(room.walls))
    for wall in room.walls:
        length=math.dist(wall.start,wall.end)
        if length<1e-9:
            continue
        u=[(wall.end[i]-wall.start[i])/length for i in (0,1)]
        g0,g1=growth.get(wall.wall_id,(0.,0.))
        solid=[(-g0,length+g1)]
        for opening in room.openings:
            if opening.wall_id!=wall.wall_id or opening.type not in ("door","opening") or opening.sill_m>0:
                continue
            lo,hi=opening.offset_m,opening.offset_m+opening.width_m
            solid=[piece for a,b in solid for piece in ((a,min(b,lo)),(max(a,hi),b)) if piece[1]-piece[0]>1e-9]
        for lo,hi in solid:
            center=[wall.start[i]+u[i]*(lo+hi)/2 for i in (0,1)]
            out.append(_box(*center,hi-lo,wall.thickness_m or .1,math.atan2(u[1],u[0])))
    for p in scene.get("placements") or []:
        if p.get("center_xz") and p.get("size_m") and (p.get("base_m") or 0)<1.4 and not p.get("in_cab") and not p.get("on"):
            q={**p,"_front_extension_m": max(.6,p.get("required_front_m") or 0)}
            out.append(foot(q))
        if product_lookup and not p.get("cab") and p.get("sku") and p.get("center_xz") and p.get("size_m") and (p.get("base_m") or 0)<1.4:
            from recommender.fit import front_space,FitConfig,DOOR_CATEGORIES
            from recommender.door_clearance import door_front_requirement
            try:
                product=product_lookup(p["sku"])
            except (KeyError,ValueError):
                continue
            mm,_=front_space(product,FitConfig())
            if product.category=="dishwasher":
                requirement=door_front_requirement(product,rule_lookup(p["sku"]) if rule_lookup else None)
                if requirement["confirmed"]:mm=requirement["mm"]
            if mm is None and product.category in DOOR_CATEGORIES:
                mm=product.door_swing_mm or FitConfig().front_default_mm
            if mm:
                out.append(foot({**p,"_front_extension_m":max(.6,mm/1000)}))
    # Project-standard door clearance boxes (model-specific appliance doors are
    # separately rechecked by candidate assessment).
    for opening in room.openings:
        if opening.type not in ("door","opening") or not opening.wall_id:
            continue
        wall=room.wall(opening.wall_id)
        length=math.dist(wall.start,wall.end)
        if not length:
            continue
        u=[(wall.end[i]-wall.start[i])/length for i in (0,1)]
        n=[-u[1],u[0]]
        depth=(opening.width_m/2 if opening.hinge=="both" else opening.width_m) if opening.type=="door" else min(opening.width_m,1.)
        # swing is relative to start→end, independent of wall winding. Unknown
        # swing reserves both sides; it never silently becomes a confirmed door.
        signs=[1] if opening.swing=="left" else [-1] if opening.swing=="right" else [-1,1]
        for sign in signs:
            center=[wall.start[i]+u[i]*(opening.offset_m+opening.width_m/2)+sign*n[i]*depth/2 for i in (0,1)]
            out.append(_box(*center,opening.width_m,depth,math.atan2(u[1],u[0])))
    return out
