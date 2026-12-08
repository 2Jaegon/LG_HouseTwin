"""영역/벽 구간에 속한 사진 부재를 교체한다. 설치 판정이나 가구 상태는 변경하지 않는다.

reference_designs는 소유 범위별 원본이며 호환 reference_design.parts는 보존 부재의 합이다.
호환 report/checks/reference는 방금 만든 후보만 설명한다. 기본 구성은 빈 활성 보고를 쓴다.
"""
from __future__ import annotations

from copy import deepcopy
import math


def _empty_report():
    return {"applied":[],"changed":[],"excluded":[],"unknown":[],"furniture":[]}


def _interval(value):
    if not isinstance(value,(list,tuple)) or len(value)!=2:
        return None
    if not all(isinstance(x,(int,float)) and math.isfinite(x) for x in value) or value[1]<=value[0]:
        return None
    return value


def _walls(spec):
    out=set(spec.get("wall_ids") or [])
    for wall in spec.get("walls") or []:
        if wall.get("wall_id"):
            out.add(wall["wall_id"])
        out.update(wall.get("wall_ids") or [])
    return out


def _key(design,spec):
    if spec.get("scope")!="wall" and design.get("zone_id"):
        return "zone:"+design["zone_id"]
    walls=sorted(_walls(spec))
    key="wall:"+",".join(walls) if walls else "legacy:"+str(design.get("reference_id") or "unknown")
    span=_interval(spec.get("wall_range_mm"))
    return key+(":"+":".join(format(x,"g") for x in span) if span else "")


def _hits(part,walls,span):
    extras=part.get("extras") or {}
    if (extras.get("wall_id") or part.get("wall_id")) not in walls:
        return False
    own=_interval(extras.get("wall_range_mm") or part.get("wall_range_mm"))
    # 배포 전 단일 사진 상태에는 interval이 없었다. 소속 벽 전체로 보수적으로 교체한다.
    return span is None or own is None or max(span[0],own[0])<min(span[1],own[1])-1e-7


def _remaining(part,span):
    """선택 범위 밖 벽 마감 조각만 보존한다. interval은 실제 box 폭의 mm 좌표다."""
    own=_interval((part.get("extras") or {}).get("wall_range_mm") or part.get("wall_range_mm"))
    if span is None or own is None or not part.get("size") or not part.get("center") or "yaw" not in part:
        return []
    ranges=[(own[0],min(own[1],span[0])),(max(own[0],span[1]),own[1])]
    out=[]
    for start,end in ranges:
        if end-start<=1e-7:
            continue
        kept=deepcopy(part)
        shift=((start+end)-(own[0]+own[1]))/2000
        kept["size"][0]=(end-start)/1000
        kept["center"][0]+=math.cos(part["yaw"])*shift
        kept["center"][2]+=math.sin(part["yaw"])*shift
        kept.setdefault("extras",{})["wall_range_mm"]=[start,end]
        if "wall_range_mm" in kept:
            kept["wall_range_mm"]=[start,end]
        kept["name"]=(part.get("name") or "reference_part")+f":keep:{start:g}:{end:g}"
        out.append(kept)
    return out


def replace_reference_state(assembly:dict,spec:dict,new_design:dict|None=None,reference:dict|None=None)->dict:
    """assembly를 제자리 갱신하고 반환한다. caller의 recipe/부재와는 mutable 참조를 공유하지 않는다.

    kitchen+zone은 그 영역 전체, wall은 해당 실제 벽의 선택 interval만 교체한다.
    서비스는 실제 report/furniture 생성 후 호출하며, 기본 구성에서도 new_design=None으로 호출한다.
    """
    designs=deepcopy(assembly.get("reference_designs") or {})
    if not designs and assembly.get("reference_design"):
        old=deepcopy(assembly["reference_design"])
        legacy_key="zone:"+old["zone_id"] if old.get("zone_id") else "legacy:"+str(old.get("reference_id") or "unknown")
        designs[legacy_key]=old
    zone=spec.get("zone_id")
    if spec.get("scope")!="wall" and zone:
        designs={k:d for k,d in designs.items() if d.get("zone_id")!=zone}
    else:
        walls,span=_walls(spec),_interval(spec.get("wall_range_mm"))
        for key,design in list(designs.items()):
            old=design.get("parts") or []
            kept=[]
            changed=False
            for part in old:
                if _hits(part,walls,span):
                    kept.extend(_remaining(part,span))
                    changed=True
                else:
                    kept.append(part)
            if not changed:
                continue
            if not kept:
                del designs[key]
                continue
            design["parts"]=kept
            unknown=deepcopy((design.get("report") or {}).get("unknown") or [])
            design["report"]={**_empty_report(),"unknown":unknown}
    active=None
    if new_design is not None:
        active=deepcopy(new_design)
        if zone:
            active["zone_id"]=zone
        stored=deepcopy(active)
        if _walls(spec):
            stored["wall_ids"]=sorted(_walls(spec))
        designs[_key(stored,spec)]=stored
    assembly.pop("reference",None)
    if not designs:
        assembly.pop("reference_designs",None)
        assembly.pop("reference_design",None)
        return assembly
    assembly["reference_designs"]=designs
    combined=deepcopy(active) if active is not None else {"reference_id":None,"zone_id":zone,"report":_empty_report(),"checks":[]}
    combined["parts"]=deepcopy([part for key in sorted(designs) for part in designs[key].get("parts") or []])
    assembly["reference_design"]=combined
    if active is not None:
        assembly["reference"]=deepcopy(reference if reference is not None else {"id":active.get("reference_id"),"report":active.get("report") or _empty_report()})
    return assembly
