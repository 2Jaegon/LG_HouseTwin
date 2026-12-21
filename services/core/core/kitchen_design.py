"""주방 후보의 기능 구성·장애물 회피 동선·사전식 평가. 모델 판단을 호출하지 않는다."""
from __future__ import annotations

import math

from .kitchen_area import foot, room_outlines, near_or_in


def island_program(function, items, seating=0, *, target_size_mm=None,shape=None,variant=None,role_order=None):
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
    if function == "mixed" and role_order == "cooktop_then_sink":
        # Keep the wash pair adjacent when the photo calls for the opposite order.
        modules.reverse()
    explicit=shape is not None or target_size_mm is not None
    if shape=="dining_recess" and not seating:
        seating=2  # 형태를 직접 고른 경우의 표시용 기본값. 실측/사진에서 읽은 수가 아니다.
    seat_width=610 if explicit else 600
    # L 복귀장(600+68+손잡이10)과 그 앞 600mm 사용 공간은 좌석 너비에 포함하지 않는다.
    # 600mm는 프로젝트 계획값이며 제조사 서랍 스트로크의 확인값이 아니다.
    desired=max(seating*seat_width+(1278 if shape=="l_return" and seating else 0),(target_size_mm or [0,0])[0])
    needed=desired-sum(m["w"] for m in modules)
    if needed>0:
        from recommender.assembly import split_width
        i=next(i for i,m in enumerate(modules) if m["role"]=="prep")
        modules[i:i+1]=[storage("prep",w) for w in split_width(modules[i]["w"]+needed)]
    body_depth=max(600,max(m["d"] for m in modules))
    knee=381 if explicit else 300
    d=body_depth+((68+knee) if explicit and seating else 300 if seating else 68 if explicit else 0)
    if target_size_mm and shape!="l_return":
        d=max(d,target_size_mm[1])
    return {"function":function,"modules":modules,"w":sum(m["w"] for m in modules),"d":d,
            "aisle_mm":1000,"seating":seating,"seating_clearance_mm":(1118 if explicit else 1100) if seating else 1000,
            "knee_depth_mm":knee if seating else 0,"seat_width_mm":seat_width,
            "shape":shape,"variant":variant,"return_mm":max(600,(target_size_mm or [0,1500])[1]-d) if shape=="l_return" else 0}


def rank_key(installation, movement, aesthetics):
    """작은 값부터. 뒤의 기준은 앞의 기준을 상쇄할 수 없다."""
    return ( {"pass":0,"check":1,"blocked":2}[installation["status"]],
        movement.get("unreachable",0)+movement.get("operation_unreachable",0),
        movement.get("narrow_count",0)+movement.get("operation_narrow_count",0),movement.get("sequence_penalty",0),
        round((movement.get("length_m") or 0)+(movement.get("operation_length_m") or 0),2),-(aesthetics.get("score") or 0))


def movement_review(room, placements, points, hidden=(), door_spaces=(), work_options=None, extra_obstacles=(), point_options=None, required=()):
    """같은 점유 격자를 출입구·세척→손질→조리에 재사용한다. 집 밖과 대각선 틈은 통과하지 않는다.
    point_options: {역할: [서 있을 자리 후보]}. 후보 안에 없는 역할(그 자리에 둔 기존 가전·싱크)을 설 수 있는 첫 자리로 채운다.
    required에 든 역할은 설 자리가 하나도 없어도 첫 자리(앞쪽)를 지점으로 삼는다: 새 가구가 그 가전 앞을 막은 안이 '갈 수 없음'으로 세어지게."""
    from recommender.pose import rect
    from sim.flow import FlowConfig, _Grid, _astar, _entrance
    cfg=FlowConfig(cell_m=.10)
    hidden=set(hidden)
    polys=[rect((o.position[0],o.position[2]),o.yaw_rad,o.bbox_m.w,o.bbox_m.d)
           for o in room.objects if o.object_id not in hidden]
    polys += [foot(p) for p in placements if p.get("center_xz") and p.get("size_m")
              and (p.get("base_m") or 0)<1.4 and not p.get("in_cab") and not p.get("on")]
    polys += list(extra_obstacles)
    outlines=room_outlines(room)
    def grid_for(extra=()):
        grid=_Grid(room,cfg,polys+list(extra),bounds=[p for a in outlines for p in a])
        for j in range(grid.ny):
            for i in range(grid.nx):
                if outlines and not any(near_or_in(grid.center(i,j),a,0.) for a in outlines):
                    grid.block[j][i]=True
        grid.clear=grid._distance()
        return grid
    g=grid_for()
    def ok(n,grid):
        i,j=n
        return 0<=i<grid.nx and 0<=j<grid.ny and not grid.block[j][i] and grid.clear[j][i]>=cfg.body_width_m/2
    def locate(p,grid):
        if p is None:
            return None
        if outlines and not any(near_or_in(p,a,0.) for a in outlines):
            return None
        c=grid.cell(p)
        if ok(c,grid):
            return c
        # 통로 건너편으로 이동시키지 않고 격자 반올림 오차만 허용한다.
        nearby=[(i,j) for j in range(c[1]-2,c[1]+3) for i in range(c[0]-2,c[0]+3) if ok((i,j),grid)]
        return min(nearby,key=lambda n:math.dist(p,grid.center(*n))) if nearby else None
    def route(a,b,label,grid=None):
        grid=grid or g
        start,goal=locate(a,grid),locate(b,grid)
        path=_astar(grid,start,goal,cfg,lambda n:ok(n,grid)) if start and goal else None
        if not path:
            return {"label":label,"reachable":False,"length_m":None,"min_width_m":None,"path":[]}
        world=[grid.center(*p) for p in path]
        return {"label":label,"reachable":True,"length_m":round(sum(math.dist(a,b) for a,b in zip(world,world[1:])),2),
                "min_width_m":round(min(2*grid.clear[j][i] for i,j in path[3:-3] or path),2),
                "path":[[round(x,3),round(y,3)] for x,y in world]}
    points=dict(points)
    for key,options in (point_options or {}).items():
        spot=None if key in points else next((p for p in options if locate(p,g)),options[0] if key in required and options else None)
        if spot is not None:
            points[key]=list(spot)
    if (work_options or {}).get("prep") and points.get("sink") and points.get("cooktop"):
        def prep_rank(point):
            trials=[route(points["sink"],point,"sink → prep"),route(point,points["cooktop"],"prep → cooktop")]
            return (sum(not r["reachable"] for r in trials),sum(r["reachable"] and r["min_width_m"]<.9 for r in trials),sum(r["length_m"] or 0 for r in trials))
        points["prep"]=min(work_options["prep"],key=prep_rank)
    entrance=_entrance(room)
    entries=[route(entrance["point"],p,k) for k,p in points.items()] if entrance else []
    sequence=[k for k in ("fridge","sink","prep","cooktop") if k in points]
    work=[route(points[a],points[b],a+" → "+b) for a,b in zip(sequence,sequence[1:])]
    if "sink" in points and "dishwasher" in points:
        work.append(route(points["sink"],points["dishwasher"],"sink → dishwasher"))
    routes=entries+work
    checks=[] if entrance else ["실제 출입구 위치와 연결 경로 확인 필요"]
    doors=[]
    for space in door_spaces:
        distance=space.get("projection_m")
        if not space.get("confirmed") or not isinstance(distance,(int,float)) or not math.isfinite(distance) or distance<=0:
            checks.append("식기세척기 문 열림 치수·사용 공간 확인 필요")
            continue
        p=space["placement"]
        x,z=p["center_xz"]; w,_,d=p["size_m"]; yaw=p["yaw_rad"]
        front=(math.cos(yaw),math.sin(yaw)); side=(math.sin(yaw),-math.cos(yaw))
        center=[x+front[0]*(d/2+distance/2),z+front[1]*(d/2+distance/2)]
        polygon=foot({"center_xz":center,"yaw_rad":yaw,"size_m":[w,.1,distance]})
        stand=cfg.body_width_m/2+.05
        targets=[[x+front[0]*(d/2+distance+stand),z+front[1]*(d/2+distance+stand)]]
        targets += [[center[0]+side[0]*sign*(w/2+stand),center[1]+side[1]*sign*(w/2+stand)] for sign in (-1,1)]
        doors.append({"polygon":polygon,"targets":targets,"source":space.get("source")})
    operation=[]
    if doors:
        opened=grid_for([d["polygon"] for d in doors])
        operation=[route(points[a],points[b],a+" → "+b,opened) for a,b in zip(sequence,sequence[1:])]
        if entrance:
            operation += [route(entrance["point"],p,"entry → "+k,opened) for k,p in points.items() if k!="dishwasher"]
            for door in doors:
                approaches=[route(entrance["point"],target,"entry → dishwasher",opened) for target in door["targets"]]
                operation.append(min(approaches,key=lambda r:(not r["reachable"],r["length_m"] if r["length_m"] is not None else math.inf)))
        for door in doors if "sink" in points else []:
            load=[route(points.get("sink"),target,"sink → dishwasher",opened) for target in door["targets"]]
            chosen=min(load,key=lambda r:(not r["reachable"],r["length_m"] if r["length_m"] is not None else math.inf))
            operation.append({**chosen,"source":door["source"]})
        operation=[{**r,"mode":"door_open"} for r in operation]
    operation_bad=sum(not r["reachable"] for r in operation)
    if doors and "sink" not in points:
        checks.append("싱크 위치를 확인해야 식기세척기 적재 동선을 비교할 수 있어요")
    operating="blocked" if operation_bad else "check" if len(doors)<len(door_spaces) or doors and "sink" not in points else "pass" if doors else "not_applicable"
    return {"entrance_status":"known" if entrance else "check","entry_routes":entries,"work_routes":work,
            "unreachable":sum(not r["reachable"] for r in routes),
            "narrow_count":sum(r["reachable"] and r["min_width_m"]<.9 for r in routes),
            "length_m":round(sum(r["length_m"] or 0 for r in routes),2),"sequence_penalty":0,
            "checks":checks,"work_points":points,"operating_status":operating,"operation_routes":operation,
            "operation_unreachable":operation_bad,"operation_narrow_count":sum(r["reachable"] and r["min_width_m"]<.9 for r in operation),
            "operation_length_m":round(sum(r["length_m"] or 0 for r in operation),2),
            "assumptions":["몸 폭 600 mm, 동선 격자 100 mm", "식세기 공식 문 열림 공간과 사람 통행 공간은 별도 계산", "문 열림 치수 미확인은 확인 필요로 유지"]}
