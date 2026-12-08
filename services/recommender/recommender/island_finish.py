"""아일랜드 후면의 탈착형 통풍 마감. 가전 본체나 설치 적합 판정을 바꾸지 않는다.

기본 50mm는 프로젝트 정비 계획 여유이며 제조사 기준이 아니다. 실제 냉각/배관 통로를
알면 reserved_voids_mm로 모든 부재에서 뺀다. 그릴 개방률만으로 환기 적합을 확정하지 않는다.
"""
from __future__ import annotations

import copy
import math

from .cabinet import KINDS
from .ceiling_finish import _subtract, validated_voids

PANEL_MM = 18


def _number(value, name, *, minimum=None):
    if (isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value)
            or minimum is not None and value < minimum):
        raise ValueError(f"{name}는 유효한 mm 숫자여야 해요")
    return value


def _face_area(parts):
    """깊이 방향으로 나뉜 조각도 중복 계산하지 않는 후면 투영 면적."""
    boxes = [p["box"] for p in parts if p["role"]=="body"]
    cuts = sorted({x for b in boxes for x in (b[0],b[3])})
    area = 0.
    for lo,hi in zip(cuts,cuts[1:]):
        spans = sorted((b[1],b[4]) for b in boxes if b[0]<hi and b[3]>lo)
        end = -math.inf
        for a,b in spans:
            area += (hi-lo)*max(0,b-max(a,end))
            end = max(end,b)
    return area


def validate_rear_finish(value):
    """normalize가 공통 부재를 보존한다. 도형을 설치 완료 사실로 승격하지 않는다."""
    if not isinstance(value,dict) or not isinstance(value.get("parts"),list):
        raise ValueError("후면 마감은 부재 목록이 필요해요")
    out = copy.deepcopy(value)
    for p in out["parts"]:
        if (not isinstance(p,dict) or not isinstance(p.get("name"),str) or not p["name"].strip()
                or p.get("role") not in ("body","top") or not isinstance(p.get("removable",True),bool)):
            raise ValueError("후면 마감은 이름·body/top 역할·탈착 상태가 필요해요")
        p["box"] = validated_voids([p.get("box")])[0]
    out["installation_verified"] = False
    return out


def plan_rear_finish(cab: dict, *, appliance_rear_z_mm=None, required_rear_clearance_mm=None,
                     service_gap_mm=50, reserved_voids_mm=None, seating_overhang_mm=0) -> dict:
    """cab 로컬 mm 좌표에서 외부 후면 부재와 필요한 추가 깊이를 계산한다."""
    service = _number(service_gap_mm,"정비 여유",minimum=.001)
    seating = _number(seating_overhang_mm,"좌석 상판 돌출",minimum=0)
    required = None if required_rear_clearance_mm is None else _number(required_rear_clearance_mm,"가전 뒤 설치 여유",minimum=0)
    app_back = None if appliance_rear_z_mm is None else _number(appliance_rear_z_mm,"실가전 뒤면")
    voids = validated_voids(cab.get("installation_voids_mm")) + validated_voids(reserved_voids_mm)
    out = {"state":"off","parts":[],"additional_rear_mm":0,"service_gap_mm":service,
           "required_rear_clearance_mm":required,"reserved_voids_mm":voids,"bounds_mm":None,
           "checks":[],"installation_verified":False,"ventilation":{"state":"unknown","open_face_ratio":1.}}
    if not (cab.get("parts") or {}).get("island") or KINDS.get(cab.get("kind"),{}).get("band") != "base":
        return out
    w,h,d = (_number(cab["outer_mm"][a],f"가구 {a}",minimum=.001) for a in "whd")
    parts = cab.get("parts") or {}
    counter = _number(parts.get("counter") or 0,"상판 두께",minimum=0)
    toe = _number(parts.get("toe_kick") or 0,"걸레받이 높이",minimum=0)
    top,height = h-counter,h-counter-toe
    if height <= 0:
        raise ValueError("후면 마감을 둘 몸체 높이가 없어요")
    gap = max(service,required or 0)
    inner = min(-d/2,app_back if app_back is not None else -d/2)-gap
    outer = inner-PANEL_MM
    extra = -d/2-outer
    out.update(state="check",additional_rear_mm=round(extra,4),service_gap_mm=gap)
    out["checks"].append({"code":"rear_finish_review","status":"check","label":"후면 마감은 탈착형 설계예요. 정비·급배수 접근과 실제 고정 방법을 확인해 주세요"})
    if required is None:
        out["checks"].append({"code":"rear_clearance_unknown","status":"check","label":"가전 모델별 뒤 이격을 확인하지 못했어요. 50 mm 기본값은 프로젝트 정비 계획값이며 설치 적합 근거가 아니에요"})
    out["checks"].append({"code":"rear_ventilation","status":"check","label":"후면 그릴의 개방률은 형상 값이에요. 모델별 냉각 경로·필요 개방면적과 방열 조건을 확인해 주세요"})
    stile = min(PANEL_MM,w/8)
    boards = [("rear_stile_l","body",[-w/2,toe,outer,-w/2+stile,top,inner]),
              ("rear_stile_r","body",[w/2-stile,toe,outer,w/2,top,inner])]
    count = max(2,math.ceil(height/96))
    rail = min(24,height/(3*count))
    for i in range(count):
        y = toe+(height-rail)*i/(count-1)
        boards.append((f"rear_vent_{i}","body",[-w/2+stile,y,outer,w/2-stile,y+rail,inner]))
    if counter > 0 and extra-seating > .001:
        boards.append(("rear_counter","top",[-w/2,top,outer,w/2,h,-d/2-seating]))
    for name,role,box in boards:
        fragments = [box]
        for void in voids:
            fragments = [piece for b in fragments for piece in _subtract(b,void)]
        for i,b in enumerate(fragments):
            out["parts"].append({"name":name if len(fragments)==1 else f"{name}_{i}","role":role,
                                 "box":[round(v,4) for v in b],"removable":True})
    if out["parts"]:
        out["bounds_mm"] = [min(p["box"][i] for p in out["parts"]) for i in range(3)] + [max(p["box"][i+3] for p in out["parts"]) for i in range(3)]
    else:
        out["checks"].append({"code":"rear_finish_omitted","status":"check","label":"필수 통풍·정비 통로를 막지 않고 둘 후면 부재가 없어 마감 형상을 생략했어요"})
    out["ventilation"]["open_face_ratio"] = round(max(0,1-_face_area(out["parts"])/(w*height)),4)
    return out
