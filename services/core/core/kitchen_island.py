"""기존 가구 프리셋과 가전 매입부를 이용한 독립형/반도형 모듈 조립."""
from __future__ import annotations
import math

from recommender.runs import frame, from_s
from recommender.pose import overlaps, rect
from recommender.island_finish import plan_rear_finish
from recommender.door_clearance import door_front_requirement
from .kitchen_area import foot, foot_inside
from .kitchen_design import island_program


def build(service, room, project, spec, apps, wall_plan):
    wid, plan=wall_plan
    fr=frame(service._wall_info(room,wid,project))
    function=spec.get("island_function") or "storage"
    items={"sink":service._asm_item("sink","sink_800",None,False)}
    for role,pre in (("dishwasher","bay_dishwasher"),("cooktop","bay_cooktop")):
        if apps.get(role):
            items[role]=service._asm_item(role,pre,apps[role]["sku"],False)
    program=island_program(function,items,spec.get("island_seating") or 0)
    width=program["w"]
    configs=[]
    front_min,front_preferred=1000,1020
    for m in program["modules"]:
        sku=m.get("sku")
        cfg=service._run_cfg({"preset":m["preset"],**({"app":{"sku":sku}} if sku else {})},None,sku)
        if not sku:
            cfg=service._cab_cfg({**cfg,"outer_mm":{**cfg["outer_mm"],"w":m["w"]}})
        elif m.get("h") is not None:
            cfg=service._cab_cfg({**cfg,"outer_mm":{**cfg["outer_mm"],"h":m["h"]}})
        cfg["parts"]["island"]=True
        cfg.pop("ceiling_finish",None)
        cfg.pop("top_fill_mm",None)
        app_back=None
        if sku:
            product=service.catalog.get(sku)
            dims=[getattr(product.product_dims_mm,k)/1000 for k in "whd"]
            app_center,_=service._cab_slot({"cab":cfg,"center_xz":[0,0],"yaw_rad":0},dims,sku)
            app_back=(app_center[0]-dims[2]/2)*1000
            if m["role"]=="dishwasher":
                requirement=door_front_requirement(product,service.cab_rules.get(sku))
                if requirement["confirmed"]:
                    # 600mm body passage / 900mm preferred walking space are project planning values.
                    front_min=max(front_min,requirement["mm"]+600)
                    front_preferred=max(front_preferred,requirement["mm"]+900)
        cfg["rear_finish"]=plan_rear_finish(cfg,appliance_rear_z_mm=app_back,seating_overhang_mm=300 if program["seating"] else 0)
        if program["seating"]:
            o=cfg["outer_mm"]
            cfg["worktop_extension_parts"]=[{"name":"seating_overhang","box":[-o["w"]/2,o["h"]-cfg["parts"].get("counter",30),-o["d"]/2-300,
                o["w"]/2,o["h"],-o["d"]/2]}]
        configs.append(cfg)
    body_depth=max(cfg["outer_mm"]["d"] for cfg in configs)
    rear=max([cfg["rear_finish"]["additional_rear_mm"] for cfg in configs]+[300 if program["seating"] else 0])
    depth=body_depth+rear
    if program["seating"] and width < program["seating"]*600:
        return None
    areas=spec.get("area") or []
    existing=project["scene_state"]["placements"]
    hidden=set(project["scene_state"].get("hidden_objects") or [])
    obstacles=[foot(x) for x in existing if (x.get("base_m") or 0)<1.4 and x.get("size_m") and not x.get("in_cab")]
    detached_obstacles=[foot(x) for x in existing if (x.get("base_m") or 0)<1.4 and x.get("size_m") and not x.get("in_cab")
                        and not (x.get("wall_id")==wid and x.get("cab"))]
    scans=[rect((o.position[0],o.position[2]),o.yaw_rad,o.bbox_m.w,o.bbox_m.d) for o in room.objects if o.object_id not in hidden]
    obstacles+=scans
    detached_obstacles+=scans
    # 문짝이 열리는 위치도 통로 예약 공간에서 제외한다.
    for o in room.openings:
        if o.type not in ("door","opening") or not o.wall_id:
            continue
        ofr=frame(service._wall_info(room,o.wall_id,project))
        c=from_s(ofr,(o.offset_m+o.width_m/2)*1000,min(o.width_m,.9)*500)
        obstacles.append(foot({"center_xz":c,"yaw_rad":ofr["yaw"],"size_m":[o.width_m,2,min(o.width_m,.9)]}))
        detached_obstacles.append(obstacles[-1])
    cts=plan["finishes"]["countertops"]
    center=(max(cts,key=lambda c:c["s1"]-c["s0"])["s0"]+max(cts,key=lambda c:c["s1"]-c["s0"])["s1"])/2 if cts else fr["L"]*500
    maxwall=max((x["size_m"][2]*1000 for x in existing if x.get("wall_id")==wid and x.get("cab")),default=625)
    pen=spec.get("peninsula")
    candidates=[]
    if pen:
        side=pen["side"]
        yaw=fr["yaw"]+(-math.pi/2 if side=="l" else math.pi/2)
        s=1000+depth/2 if side=="l" else fr["L"]*1000-depth/2-1000
        candidates=[(from_s(fr,s,50+width/2),yaw,front_min)]
    else:
        # 같은 면적도 종횡비·실제 벽·오목부에 따라 가능한 위치가 달라진다.
        for aisle in dict.fromkeys((front_preferred,front_min)):
            for off_extra in (0,300,600):
                for shift in (0,-300,300,-600,600):
                    candidates.append((from_s(fr,center+shift,maxwall+aisle+depth/2+off_extra),fr["yaw"]+math.pi,aisle))
    chosen=None
    for center_xz,yaw,aisle in candidates:
        body={"center_xz":center_xz,"yaw_rad":yaw,"size_m":[width/1000,.91,depth/1000]}
        if areas and not foot_inside(body,areas):
            continue
        # 사방 통로와 좌석 인출 공간을 전체 다각형으로 확보한다.
        back_clear=program["seating_clearance_mm"]
        clearance={**body,"center_xz":[center_xz[0]+math.cos(yaw)*(front_min-back_clear)/2000,
                                      center_xz[1]+math.sin(yaw)*(front_min-back_clear)/2000],
                   "size_m":[(width+2000)/1000,.91,(depth+front_min+back_clear)/1000]}
        if pen:
            # 벽 연결 끝을 제외한 세 방향에 통로를 확보한다.
            clearance={**body,"center_xz":[center_xz[0]+math.cos(yaw+math.pi/2)*.5,center_xz[1]+math.sin(yaw+math.pi/2)*.5],
                       "size_m":[(width+1000)/1000,.91,(depth+2000)/1000]}
        if areas and not foot_inside(clearance,areas):
            continue
        if pen and any(overlaps(foot(body),poly) for poly in obstacles):
            continue
        if any(overlaps(foot(clearance),poly) for poly in (detached_obstacles if pen else obstacles)):
            continue
        chosen=body
        chosen["aisle_mm"]=aisle
        break
    if chosen is None:
        return None
    yaw=chosen["yaw_rad"]
    right=(math.sin(yaw),-math.cos(yaw))
    pos=-width/2
    ids=[]
    for i,(m,cfg) in enumerate(zip(program["modules"],configs)):
        sku=m.get("sku")
        # 후면 마감/좌석을 포함한 예약 외경의 중심에서 몸체를 작업면 쪽으로 보정한다.
        front=(math.cos(yaw),math.sin(yaw))
        xz=[chosen["center_xz"][j]+right[j]*(pos+m["w"]/2)/1000+front[j]*rear/2000 for j in (0,1)]
        ident=f"new_island_{i}"
        x={"placement_id":ident,"sku":"decor:cab_"+cfg["kind"],"cab":cfg,"center_xz":xz,"yaw_rad":yaw,
            "size_m":[cfg["outer_mm"][k]/1000 for k in "whd"],"base_m":0.,"wall_id":None,"zone_id":None,"planning_zone_id":spec.get("zone_id"),
            "kind":"decor","on":None,"tabletop":False,"color":None,"hex":None,"verdict":"unknown","reasons":[],
            "island":True,"planning_role":m["role"],"utility_moved":m["role"] in ("sink","dishwasher")}
        existing.append(x)
        ids.append(ident)
        if sku:
            service._run_link(project,ident,{"sku":sku})
            child=next(p for p in existing if p.get("in_cab")==ident)
            child.update(island=True,planning_role=m["role"],utility_moved=m["role"]=="dishwasher")
        pos+=m["w"]
    service._rejudge_all(room,project)
    return {"placement_id":ids[0],"placement_ids":ids,"function":function,"w":width,"d":depth,
            "aisle_mm":chosen["aisle_mm"],"seating":program["seating"],"peninsula":bool(pen),"modules":program["modules"],
            "workface":{"wall_id":wid,"front":"working_aisle","yaw_rad":yaw},"rear_extension_mm":rear}
