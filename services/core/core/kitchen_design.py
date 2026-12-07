"""주방 후보의 기능 구성·장애물 회피 동선·사전식 평가. 모델 판단을 호출하지 않는다."""
from __future__ import annotations

import math

from .kitchen_area import foot, room_outlines, near_or_in


def island_program(function, items, seating=0):
    """가전장 폭은 공식 치수 그대로, 작업·내려놓기 모듈만 더한다 (mm)."""
    def storage(role,width):
        return {"role":role,"w":width,"d":600,"preset":"base_drawer3","h":910}
    modules=[storage("landing",300)]
    if function in ("sink","mixed"):
        modules.append({"role":"sink","preset":"sink_800",**items["sink"]})
        if items.get("dishwasher"):
            modules.append({"role":"dishwasher","preset":"bay_dishwasher",**items["dishwasher"]})
    modules.append(storage("prep",600 if function != "storage" else 900))
    if function in ("cooktop","mixed") and items.get("cooktop"):
        modules.append({"role":"cooktop","preset":"bay_cooktop",**items["cooktop"]})
    modules.append(storage("landing",300))
    needed=seating*600-sum(m["w"] for m in modules)
    if needed>0:
        from recommender.assembly import split_width
        i=next(i for i,m in enumerate(modules) if m["role"]=="prep")
        modules[i:i+1]=[storage("prep",w) for w in split_width(modules[i]["w"]+needed)]
    d=max(600,max(m["d"] for m in modules))+(300 if seating else 0)
    return {"function":function,"modules":modules,"w":sum(m["w"] for m in modules),"d":d,
            "aisle_mm":1000,"seating":seating,"seating_clearance_mm":1100 if seating else 1000}


def rank_key(installation, movement, aesthetics):
    """작은 값부터. 뒤의 기준은 앞의 기준을 상쇄할 수 없다."""
    return ( {"pass":0,"check":1,"blocked":2}[installation["status"]],
        movement.get("unreachable",0),
        movement.get("narrow_count",0),movement.get("sequence_penalty",0),
        round(movement.get("length_m") or 0,2),-(aesthetics.get("score") or 0))


def movement_review(room, placements, points, hidden=()):
    """같은 점유 격자를 출입구·세척→손질→조리에 재사용한다. 집 밖과 대각선 틈은 통과하지 않는다."""
    from recommender.pose import rect
    from sim.flow import FlowConfig, _Grid, _astar, _entrance
    cfg=FlowConfig(cell_m=.10)
    hidden=set(hidden)
    polys=[rect((o.position[0],o.position[2]),o.yaw_rad,o.bbox_m.w,o.bbox_m.d)
           for o in room.objects if o.object_id not in hidden]
    polys += [foot(p) for p in placements if p.get("center_xz") and p.get("size_m")
              and (p.get("base_m") or 0)<1.4 and not p.get("in_cab") and not p.get("on")]
    g=_Grid(room,cfg,polys)
    outlines=room_outlines(room)
    for j in range(g.ny):
        for i in range(g.nx):
            if outlines and not any(near_or_in(g.center(i,j),a,0.) for a in outlines):
                g.block[j][i]=True
    g.clear=g._distance()
    def ok(n):
        i,j=n
        return 0<=i<g.nx and 0<=j<g.ny and not g.block[j][i] and g.clear[j][i]>=cfg.body_width_m/2
    def locate(p):
        if p is None:
            return None
        c=g.cell(p)
        if ok(c):
            return c
        # 통로 건너편으로 이동시키지 않고 격자 반올림 오차만 허용한다.
        nearby=[(i,j) for j in range(c[1]-2,c[1]+3) for i in range(c[0]-2,c[0]+3) if ok((i,j))]
        return min(nearby,key=lambda n:math.dist(p,g.center(*n))) if nearby else None
    def route(a,b,label):
        start,goal=locate(a),locate(b)
        path=_astar(g,start,goal,cfg,ok) if start and goal else None
        if not path:
            return {"label":label,"reachable":False,"length_m":None,"min_width_m":None,"path":[]}
        world=[g.center(*p) for p in path]
        return {"label":label,"reachable":True,"length_m":round(sum(math.dist(a,b) for a,b in zip(world,world[1:])),2),
                "min_width_m":round(min(2*g.clear[j][i] for i,j in path[3:-3] or path),2),
                "path":[[round(x,3),round(y,3)] for x,y in world]}
    entrance=_entrance(room)
    entries=[route(entrance["point"],p,k) for k,p in points.items()] if entrance else []
    sequence=[k for k in ("fridge","sink","prep","cooktop") if k in points]
    work=[route(points[a],points[b],a+" → "+b) for a,b in zip(sequence,sequence[1:])]
    routes=entries+work
    return {"entrance_status":"known" if entrance else "check","entry_routes":entries,"work_routes":work,
            "unreachable":sum(not r["reachable"] for r in routes),
            "narrow_count":sum(r["reachable"] and r["min_width_m"]<.9 for r in routes),
            "length_m":round(sum(r["length_m"] or 0 for r in routes),2),"sequence_penalty":0,
            "checks":[] if entrance else ["실제 출입구 위치와 연결 경로 확인 필요"],
            "assumptions":["몸 폭 600 mm, 동선 격자 100 mm", "문·서랍 사용 공간은 별도 설치 검사"]}
