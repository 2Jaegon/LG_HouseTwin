"""아일랜드 설계 목표와 외곽. 사진/주거 평수를 주방 실측·설치 근거로 쓰지 않는다."""
from __future__ import annotations

import math

SHAPES=("rectangle","waterfall","l_return","dining_recess","peninsula")
GUIDE_URL="https://media.nkba.org/uploads/2022/05/Kitchen-Planning-Guidelines.pdf"
SEAT_WIDTH_MM=610
KNEE_DEPTH_MM=381
SEATED_PASSAGE_MM=1118


def variant_options(polygon,household_count=None,house_area_m2=None,dining_mode=None,shapes=None):
    """영역의 비율별 크기 목표. 실제 벽·문·가구·가전 검사는 build가 다시 한다."""
    if not polygon or len(polygon)<3:
        return []
    if any(len(p)!=2 or any(not isinstance(v,(int,float)) or not math.isfinite(v) for v in p) for p in polygon):
        return []
    boxes=[]
    for a,b in zip(polygon,polygon[1:]+polygon[:1]):
        angle=math.atan2(b[1]-a[1],b[0]-a[0]);c,s=math.cos(angle),math.sin(angle)
        x=[p[0]*c+p[1]*s for p in polygon];z=[-p[0]*s+p[1]*c for p in polygon]
        dims=sorted((max(x)-min(x),max(z)-min(z)),reverse=True)
        boxes.append(dims)
    long,short=min(boxes,key=lambda d:d[0]*d[1])
    max_width=min(4200,math.floor((long*1000-2000)/100)*100)
    max_depth=short*1000-2625  # 625mm 벽 가구+사방 1000mm 프로젝트 통로 가정. 최종 판정이 아니다.
    allowed=list(SHAPES if shapes is None else dict.fromkeys(shapes))
    if set(allowed)-set(SHAPES):
        raise ValueError("지원하지 않는 아일랜드 형태예요")
    seating=household_count if dining_mode=="island" and isinstance(household_count,int) and 1<=household_count<=6 else 0
    out=[]
    for variant,width,depth in (("compact",1500,700),("standard",2400,1000),("generous",max(3000,max_width),1200)):
        for shape in allowed:
            w,d=width,depth
            if shape=="l_return":
                w=max(w,1800);d={"compact":1500,"standard":1800,"generous":2100}[variant]
            if shape=="dining_recess":
                w=max(w,(seating or 2)*SEAT_WIDTH_MM+60);d=max(d,600+68+KNEE_DEPTH_MM)
            elif seating:
                w=max(w,seating*SEAT_WIDTH_MM);d=max(d,600+68+KNEE_DEPTH_MM)
            if w<=max_width+.1 and d<=max_depth+.1:
                out.append({"island_shape":shape,"island_variant":variant,"island_size_mm":[int(w),int(d)]})
    return out


def photo_size_targets(wall_run_mm, aspect, share):
    """Convert relative cues to optional body sizes bounded by the project furniture range."""
    if aspect is None and share is None:
        return []
    target_width = wall_run_mm * share if share is not None else min(wall_run_mm * .55, 2400)
    width = min(4200, max(1500, round(target_width / 50) * 50))
    targets = []
    for w in (width, max(1500, round(.76 * width / 50) * 50)):
        depth = round(w / ((aspect or 2.6) * 50)) * 50
        size = [w, max(700, min(1500, depth))]
        if size not in targets:
            targets.append(size)
    return targets


def reservation_polygons(spec):
    value=spec.get("dining_reservation") or {}
    return ([value["table_polygon_m"]] if value.get("table_polygon_m") else [])+list(value.get("clearance_polygons_m") or [])


def rectangle_union_outline(rectangles):
    """축에 맞춘 실제 부재 사각형들의 외곽. L 빈 곳을 큰 사각형으로 채우지 않는다."""
    xs=sorted({v for r in rectangles for v in (r[0],r[2])})
    ys=sorted({v for r in rectangles for v in (r[1],r[3])})
    edges=set()
    for a,b in zip(xs,xs[1:]):
        for c,d in zip(ys,ys[1:]):
            if not any(r[0]<(a+b)/2<r[2] and r[1]<(c+d)/2<r[3] for r in rectangles):
                continue
            corners=((a,c),(b,c),(b,d),(a,d))
            for start,end in zip(corners,corners[1:]+corners[:1]):
                if (end,start) in edges:edges.remove((end,start))
                else:edges.add((start,end))
    if not edges:
        return []
    first=min(edges)[0];current=first;outline=[]
    while edges:
        following=next((b for a,b in edges if a==current),None)
        if following is None:break
        outline.append(current);edges.remove((current,following));current=following
        if current==first:break
    changed=True
    while changed and len(outline)>3:
        changed=False
        for i,b in enumerate(outline):
            a,c=outline[i-1],outline[(i+1)%len(outline)]
            if abs((b[0]-a[0])*(c[1]-b[1])-(b[1]-a[1])*(c[0]-b[0]))<1e-7:
                outline.pop(i);changed=True;break
    return outline
