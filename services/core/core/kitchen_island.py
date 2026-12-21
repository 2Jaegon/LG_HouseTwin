"""기존 가구 프리셋과 가전 매입부를 이용한 독립형/반도형 모듈 조립."""
from __future__ import annotations
import math

from recommender.runs import frame, from_s
from recommender.pose import overlaps, rect
from recommender.island_finish import plan_rear_finish
from recommender.door_clearance import door_front_requirement
from .kitchen_area import foot, foot_inside
from .kitchen_design import island_program


def _link_island_appliance(service, project, spec, cabinet_id, sku):
    from .service_runs import app_keep_home

    allowed = spec.get("reuse_ids") or ()
    existing = next((p for p in project["scene_state"]["placements"]
                     if p["placement_id"] in allowed and p["sku"] == sku and not p.get("in_cab") and not p.get("cab")), None)
    if existing is not None:
        app_keep_home(existing)
    service._run_link(project, cabinet_id, {"id": existing["placement_id"]} if existing else {"sku": sku})


def wall_dishwasher_aisle(service, plan):
    sku = next((m["sku"] for m in plan.get("modules", ()) if m["role"] == "dishwasher" and m.get("sku")), None)
    if sku is None:
        return 0
    front = door_front_requirement(service.catalog.get(sku), service.cab_rules.get(sku))
    return front["mm"] + service.fit_cfg.passage_mm if front["confirmed"] else 0


def build(service, room, project, spec, apps, wall_plan):
    if spec.get("island_shape") or spec.get("island_size_mm"):
        return _build_shaped(service,room,project,spec,apps,wall_plan)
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
    front_min=max(1000,wall_dishwasher_aisle(service,plan))
    front_preferred=max(1020,front_min)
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
    from .island_shapes import reservation_polygons
    scans+=reservation_polygons(spec)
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
            _link_island_appliance(service, project, spec, ident, sku)
            child=next(p for p in existing if p.get("in_cab")==ident)
            child.update(island=True,planning_role=m["role"],utility_moved=m["role"]=="dishwasher")
        pos+=m["w"]
    service._rejudge_all(room,project)
    return {"placement_id":ids[0],"placement_ids":ids,"function":function,"w":width,"d":depth,
            "aisle_mm":chosen["aisle_mm"],"seating":program["seating"],"peninsula":bool(pen),"modules":program["modules"],
            "workface":{"wall_id":wid,"front":"working_aisle","yaw_rad":yaw},"rear_extension_mm":rear}


def _build_shaped(service,room,project,spec,apps,wall_plan):
    """실제 장과 공통 상판 부재로 형태를 만든다. 가전 치수·설치 조건은 원래 경로가 판정한다."""
    from recommender.assembly import split_width
    from recommender.door_clearance import wall_solid_obstacles
    from recommender.runs import to_s
    from .island_shapes import SHAPES,GUIDE_URL,reservation_polygons,rectangle_union_outline
    from .kitchen_area import polygon_inside,room_outlines

    shape=spec.get("island_shape") or "rectangle"
    if shape not in SHAPES or shape=="peninsula" and not spec.get("peninsula"):
        return None
    reservations=spec.get("dining_reservations")
    if reservations is None:
        reservations=[spec.get("dining_reservation")]
    if not reservations:
        return None
    wid,plan=wall_plan;fr=frame(service._wall_info(room,wid,project))
    function=spec.get("island_function") or "storage"
    items={"sink":service._asm_item("sink","sink_800",None,False)} if function in ("sink","mixed") else {}
    for role,pre in (("dishwasher","bay_dishwasher"),("cooktop","bay_cooktop")):
        moved=function in (("sink","mixed") if role=="dishwasher" else ("cooktop","mixed"))
        if moved and apps.get(role):items[role]=service._asm_item(role,pre,apps[role]["sku"],False)
    program=island_program(function,items,spec.get("island_seating") or 0,shape=shape,
                           target_size_mm=spec.get("island_size_mm"),variant=spec.get("island_variant"),
                           role_order=spec.get("island_order"))
    width=program["w"];seating=program["seating"];templates=[]
    front_min=max(1067,wall_dishwasher_aisle(service,plan))
    front_preferred=front_min

    def config(module,deep=False):
        sku=module.get("sku")
        cfg=service._run_cfg({"preset":module["preset"],**({"app":{"sku":sku}} if sku else {})},None,sku)
        if not sku:
            dims={**cfg["outer_mm"],"w":module["w"]}
            if deep:dims["d"]=max(dims["d"],program["d"]-68)
            cfg=service._cab_cfg({**cfg,"outer_mm":dims})
        elif module.get("h") is not None:
            cfg=service._cab_cfg({**cfg,"outer_mm":{**cfg["outer_mm"],"h":module["h"]}})
        cfg["parts"]["island"]=True;cfg.pop("ceiling_finish",None);cfg.pop("top_fill_mm",None)
        app_back=None
        if sku:
            dims=[getattr(service.catalog.get(sku).product_dims_mm,a)/1000 for a in "whd"]
            center,_=service._cab_slot({"cab":cfg,"center_xz":[0,0],"yaw_rad":0},dims,sku)
            app_back=(center[0]-dims[2]/2)*1000
        rear=plan_rear_finish(cfg,appliance_rear_z_mm=app_back)
        if seating:
            rear=plan_rear_finish(cfg,appliance_rear_z_mm=app_back,
                                  seating_overhang_mm=rear["additional_rear_mm"]+program["knee_depth_mm"])
        cfg["rear_finish"]=rear
        return cfg

    if not seating and shape!="l_return" and program["d"]-68>1500:
        return None
    pos=-width/2
    for module in program["modules"]:
        cfg=config(module,deep=not seating and shape!="l_return" and module["role"] in ("landing","prep"))
        if module.get("sku") and module["role"]=="dishwasher":
            product=service.catalog.get(module["sku"]);need=door_front_requirement(product,service.cab_rules.get(module["sku"]))
            if need["confirmed"]:
                front_min=max(front_min,need["mm"]+600);front_preferred=max(front_preferred,need["mm"]+900)
        templates.append({"module":{**module,**cfg["outer_mm"]},"cfg":cfg,"r":pos+module["w"]/2,"f":-cfg["outer_mm"]["d"]/2,"turn":0})
        pos+=module["w"]
    max_body=max(t["cfg"]["outer_mm"]["d"] for t in templates)
    rear=max(t["cfg"]["rear_finish"]["additional_rear_mm"] for t in templates)
    depth=max(program["d"],max_body+rear+(program["knee_depth_mm"] if seating else 0))
    for t in templates:
        cfg=t["cfg"];o=cfg["outer_mm"]
        tops=[p["box"][2] for p in cfg["rear_finish"]["parts"] if p["role"]=="top"]
        back=-depth+o["d"]/2;end=min(tops) if tops else -o["d"]/2
        if back<end-.001:
            cfg["worktop_extension_parts"]=[{"name":"seating_overhang" if seating else "island_depth_extension",
                "box":[-o["w"]/2,o["h"]-cfg["parts"].get("counter",30),back,o["w"]/2,o["h"],end]}]
        if spec.get("peninsula"):
            # 손잡이 외곽으로 비워 둔 10mm를 실제 상판 부재로 이어 벽면 작업대와 연결한다.
            cfg.setdefault("worktop_extension_parts",[]).append({"name":"peninsula_counter_join",
                "box":[-o["w"]/2,o["h"]-cfg["parts"].get("counter",30),o["d"]/2,o["w"]/2,o["h"],o["d"]/2+10]})
    if shape in ("waterfall","dining_recess"):
        for t,side in ((templates[0],-1),(templates[-1],1)):
            cfg=t["cfg"];o=cfg["outer_mm"];x=side*o["w"]/2
            cfg.setdefault("worktop_extension_parts",[]).append({"name":("waterfall" if shape=="waterfall" else "seating_support")+f"_{side}",
                "box":[min(x,x+side*30),0,-depth+o["d"]/2,max(x,x+side*30),o["h"],o["d"]/2]})
    if shape=="l_return":
        pos=0
        for module_width in split_width(program["return_mm"]):
            module={"role":"return_storage","w":module_width,"preset":"base_drawer3","h":910,"d":600}
            cfg=config(module);o=cfg["outer_mm"];extra=cfg["rear_finish"]["additional_rear_mm"]
            templates.append({"module":{**module,**o},"cfg":cfg,"r":width/2-extra-o["d"]/2,
                              "f":-depth-pos-module_width/2,"turn":math.pi/2})
            pos+=module_width
    local_rects=[]
    for t in templates:
        cfg=t["cfg"]
        points=foot({"cab":cfg,"center_xz":[t["r"]/1000,t["f"]/1000],"yaw_rad":math.pi/2+t["turn"],
                     "size_m":[cfg["outer_mm"][a]/1000 for a in "whd"]})
        x,z=zip(*points);local_rects.append([round(min(x)*1000,6),round(min(z)*1000,6),round(max(x)*1000,6),round(max(z)*1000,6)])
    bounds=[min(r[0] for r in local_rects),min(r[1] for r in local_rects),max(r[2] for r in local_rects),max(r[3] for r in local_rects)]
    seat_center=0
    if seating and shape=="l_return":
        right_limit=min(r[0] for r,t in zip(local_rects,templates) if t["turn"])-600
        if right_limit+width/2<seating*program["seat_width_mm"]-.1:return None
        seat_center=(-width/2+right_limit)/2
    seat_rects=[[seat_center+(i-seating/2)*program["seat_width_mm"],-depth-program["seating_clearance_mm"],
                 seat_center+(i+1-seating/2)*program["seat_width_mm"],-depth] for i in range(seating)]
    def local_polygon(box):
        return [(box[0]/1000,box[1]/1000),(box[2]/1000,box[1]/1000),(box[2]/1000,box[3]/1000),(box[0]/1000,box[3]/1000)]
    if any(overlaps(local_polygon(seat),local_polygon(body)) for seat in seat_rects for body in local_rects):
        return None
    scene=project["scene_state"];existing=scene["placements"];hidden=set(scene.get("hidden_objects") or [])
    obstacles=[foot(p) for p in existing if p.get("size_m") and (p.get("base_m") or 0)<1.4 and not p.get("in_cab")]
    detached=[foot(p) for p in existing if p.get("size_m") and (p.get("base_m") or 0)<1.4 and not p.get("in_cab")
              and not (p.get("wall_id")==wid and p.get("cab"))]
    extras = [rect((o.position[0],o.position[2]),o.yaw_rad,o.bbox_m.w,o.bbox_m.d) for o in room.objects
               if o.object_id not in hidden and o.position[1]-o.bbox_m.h/2<1.4]
    extras += [w["poly"] for w in wall_solid_obstacles(room,scene.get("hidden_walls") or [],scene.get("hidden_openings") or [])
               if w.get("poly") and w["y0"]<1.4 and w["y1"]>0]
    for opening in room.openings:
        if opening.type not in ("door","opening") or not opening.wall_id:continue
        wall=room.wall(opening.wall_id);length=math.dist(wall.start,wall.end) or 1
        u=[(wall.end[i]-wall.start[i])/length for i in (0,1)];ofr=frame(service._wall_info(room,opening.wall_id,project))
        at=[wall.start[i]+u[i]*(opening.offset_m+opening.width_m/2)+ofr["v"][i]*(ofr["face"]+min(opening.width_m,.9)/2) for i in (0,1)]
        extras.append(foot({"center_xz":at,"yaw_rad":ofr["yaw"],"size_m":[opening.width_m,2,min(opening.width_m,.9)]}))
    obstacles+=extras;detached+=extras
    wall_pls=[p for p in existing if p.get("wall_id")==wid and p.get("cab") and (p.get("base_m") or 0)<1.4]
    maxwall=max((to_s(fr,v)[1] for p in wall_pls for v in foot(p)),default=625)
    cts=plan["finishes"]["countertops"]
    center=sum((max(cts,key=lambda c:c["s1"]-c["s0"])[k] for k in ("s0","s1")))/2 if cts else fr["L"]*500
    reference = spec.get("reference") if spec.get("photo_materials") is not None else None
    layout_pref = (reference or {}).get("layoutPreferences") or {}
    position = layout_pref.get("island_position")
    alignment = layout_pref.get("island_alignment")
    base_modules = [m for m in plan.get("modules", ()) if m["tier"] == "base"]
    run_start = min((m["s0"] for m in base_modules), default=0)
    run_end = max((m["s0"] + m["w"] for m in base_modules), default=fr["L"] * 1000)
    run_width = run_end - run_start
    run_center = (run_start + run_end) / 2
    # Reuse the prior counter reference unless the photo actually describes placement.
    if position not in (None, "unknown"):
        center = run_center
    pen=spec.get("peninsula");candidates=[]
    authored_center = spec.get("island_center_m")
    if authored_center is not None:
        # Modules use the work-face edge as their anchor. Position their actual
        # outline around the proposed center, including rear and end panels.
        yaw = fr["yaw"] + (math.pi if spec["island_alignment"] == "parallel" else -math.pi / 2)
        r = (bounds[0] + bounds[2]) / 2000
        f = (bounds[1] + bounds[3]) / 2000
        anchor = [authored_center[0] - math.sin(yaw) * r - math.cos(yaw) * f,
                  authored_center[1] + math.cos(yaw) * r - math.sin(yaw) * f]
        edge = min(to_s(fr, (anchor[0] + (math.sin(yaw) * x + math.cos(yaw) * z) / 1000,
                             anchor[1] + (-math.cos(yaw) * x + math.sin(yaw) * z) / 1000))[1]
                   for x in (bounds[0], bounds[2]) for z in (bounds[1], bounds[3]))
        candidates = [(anchor, yaw, round(max(0, edge - maxwall)))]
    elif pen:
        left=pen["side"]=="l";yaw=fr["yaw"]+(-math.pi/2 if left else math.pi/2)
        s=1000+depth if left else fr["L"]*1000-1000-depth
        candidates=[(from_s(fr,s,50+width/2),yaw,front_min)]
    else:
        shifts = [0, -300, 300, -600, 600]
        if position in ("offset_start", "offset_end"):
            target = -1 if position == "offset_start" else 1
            shifts = [target * 600, target * 300, 0, -target * 300, -target * 600]
        # Rotate only work/storage islands with no dedicated work-face appliance.
        # Any new orientation still has to fit its complete body and all use clearances below.
        directions = [(fr["yaw"] + math.pi, bounds[3])]
        if alignment == "perpendicular" and function == "storage":
            directions.insert(0, (fr["yaw"] - math.pi / 2, max(abs(bounds[0]), abs(bounds[2]))))
        for yaw, wall_offset in directions:
            for aisle in dict.fromkeys((front_preferred, front_min)):
                for extra in (0, 300, 600):
                    for shift in shifts:
                        candidates.append((from_s(fr, center + shift, maxwall + aisle + wall_offset + extra), yaw, aisle))
    areas=spec.get("area") or room_outlines(room)
    def world(anchor,yaw,r,f):
        return [anchor[0]+(math.sin(yaw)*r+math.cos(yaw)*f)/1000,
                anchor[1]+(-math.cos(yaw)*r+math.sin(yaw)*f)/1000]
    def polygon(anchor,yaw,box):
        return [world(anchor,yaw,r,f) for r,f in ((box[0],box[1]),(box[2],box[1]),(box[2],box[3]),(box[0],box[3]))]
    base_cache={}
    def base_pose(index):
        if index in base_cache:
            return base_cache[index]
        base_cache[index]=None
        anchor,yaw,aisle=candidates[index]
        bodies=[polygon(anchor,yaw,r) for r in local_rects]
        if areas and not all(any(polygon_inside(poly,a) for a in areas) for poly in bodies):return None
        if any(overlaps(poly,ob) for poly in bodies for ob in obstacles):return None
        if authored_center is not None and spec.get("movement_priority") == "advisory":
            # The shared appliance validator still checks official operating
            # clearance, including the swept doors. Only walking space is advisory.
            base_cache[index] = (bodies, [])
            return base_cache[index]
        clears=[]
        for r,t in zip(local_rects,templates):
            back=program["seating_clearance_mm"] if seating else 1000
            if t["turn"]:
                clear=[r[0]-1000,r[1]-1000,r[2]+1000,r[3]+1000]
            elif pen:
                clear=[r[0]-(1000 if pen["side"]=="l" else 0),r[1]-1000,r[2]+(0 if pen["side"]=="l" else 1000),r[3]+1000]
            else:clear=[r[0]-1000,r[1]-back,r[2]+1000,r[3]+front_min]
            clears.append(polygon(anchor,yaw,clear))
        if areas and not all(any(polygon_inside(poly,a) for a in areas) for poly in clears):return None
        if any(overlaps(poly,ob) for poly in clears for ob in (detached if pen else obstacles)):return None
        base_cache[index]=(bodies,clears)
        return base_cache[index]
    chosen=None;selected_reservation=None
    # 예약 우선순위는 유지한다. 단, 예약과 무관한 설정/장애물/각 위치의 실제 외곽은 한 번만 계산한다.
    # lazy cache로 첫 예약/첫 위치가 바로 가능한 경우에도 불필요한 나머지 위치를 계산하지 않는다.
    for reservation in reservations:
        reserved=reservation_polygons({"dining_reservation":reservation})
        for index in range(len(candidates)):
            geometry=base_pose(index)
            if geometry is None:continue
            bodies,clears=geometry
            if any(overlaps(poly,ob) for poly in bodies for ob in reserved):continue
            if any(overlaps(poly,ob) for poly in clears for ob in reserved):continue
            chosen=candidates[index];selected_reservation=reservation
            break
        if chosen is not None:break
    if chosen is None:return None
    anchor,yaw,aisle=chosen;ids=[]
    for i,t in enumerate(templates):
        module,cfg=t["module"],t["cfg"];ident=f"new_island_{i}";sku=module.get("sku")
        x={"placement_id":ident,"sku":"decor:cab_"+cfg["kind"],"cab":cfg,"center_xz":world(anchor,yaw,t["r"],t["f"]),
           "yaw_rad":yaw+t["turn"],"size_m":[cfg["outer_mm"][a]/1000 for a in "whd"],"base_m":0.,"wall_id":None,"zone_id":None,
           "planning_zone_id":spec.get("zone_id"),"kind":"decor","on":None,"tabletop":False,"color":None,"hex":None,
           "verdict":"unknown","reasons":[],"island":True,"planning_role":module["role"],"utility_moved":module["role"] in ("sink","dishwasher")}
        existing.append(x);ids.append(ident)
        if sku:
            _link_island_appliance(service, project, spec, ident, sku)
            child=next(p for p in existing if p.get("in_cab")==ident)
            child.update(island=True,planning_role=module["role"],utility_moved=module["role"]=="dishwasher")
    bays=[]
    for i in range(seating):
        lo=seat_center+(i-seating/2)*program["seat_width_mm"];hi=lo+program["seat_width_mm"]
        bays.append({"polygon_m":polygon(anchor,yaw,[lo,-depth,hi,-depth+program["knee_depth_mm"]]),
                     "chair_clearance_polygon_m":polygon(anchor,yaw,seat_rects[i]),
                     "width_mm":program["seat_width_mm"],"depth_mm":program["knee_depth_mm"],
                     "clear_height_mm":min(t["cfg"]["outer_mm"]["h"]-t["cfg"]["parts"].get("counter",30) for t in templates),
                     "source":GUIDE_URL,"installation_verified":False})
    service._rejudge_all(room,project)
    outline=[world(anchor,yaw,r,f) for r,f in rectangle_union_outline(local_rects)]
    geometry = {}
    if reference:
        body_center = world(anchor, yaw, (bounds[2] + bounds[0]) / 2, (bounds[3] + bounds[1]) / 2)
        shift = to_s(fr, body_center)[0] - run_center
        threshold = max(200, min(350, run_width * .045))
        geometry = {"reference_geometry": {
            "wall_run_mm": round(run_width),
            "position": "offset_start" if shift < -threshold else "offset_end" if shift > threshold else "center",
            "alignment": "parallel" if abs(math.cos(yaw - fr["yaw"])) > .5 else "perpendicular",
        }}
    return {"placement_id":ids[0],"placement_ids":ids,"function":function,"shape":shape,"variant":spec.get("island_variant") or "standard",
            **geometry,
            "dining_hint_id":(selected_reservation or {}).get("hint_id"),
            "w":bounds[2]-bounds[0],"d":bounds[3]-bounds[1],"actual_size_mm":[bounds[2]-bounds[0],bounds[3]-bounds[1]],
            "outline_m":outline,"seating_bays":bays,"aisle_mm":aisle,"seating":seating,"peninsula":bool(pen),
            "modules":[t["module"] for t in templates],"workface":{"wall_id":wid,"front":"working_aisle","yaw_rad":yaw},
            "rear_extension_mm":rear,"geometry_checks":[{"code":"island_structure","status":"check",
                "label":"상판 지지·석재 측면 고정·서랍 열림·전기/급배수와 모델별 방열은 현장 확인이 필요해요"}],
            "design_sources":[{"url":GUIDE_URL,"role":"design_guideline"}]}
