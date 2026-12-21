"""천장 마감의 공통 로컬 mm 부재. 가전/장 몸체 치수와 설치 적합 판정은 바꾸지 않는다.

그릴의 개방률은 설계 형상 값이며 제조사가 요구하는 환기량의 증명이 아니다.
제조사 통풍·정비 통로가 주어지면 해당 공간을 모든 마감 부재에서 정확히 뺀다.
"""
from __future__ import annotations

import copy
import math

from .cabinet import KINDS

PANEL_MM = 18
SCRIBE_MAX_MM = 60  # 프로젝트 제작 가정. 사진 실측/제조사 설치 기준이 아니다.
MODULE_MAX_H_MM = 600
APPLIANCE_KINDS = {"fridge", "oven_tall", "hood_cab", "tvwall"}


def eligible(cab: dict) -> bool:
    return (KINDS.get(cab.get("kind"), {}).get("band") in ("wall", "tall")
            and not (cab.get("parts") or {}).get("island")
            and not cab.get("island") and cab.get("planning_role") != "island")


def validated_voids(value) -> list[list[float]]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValueError("통풍·정비 공간은 로컬 mm 상자 목록이어야 해요")
    out = []
    for b in value:
        if (not isinstance(b, (list, tuple)) or len(b) != 6
                or any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in b)
                or any(b[i + 3] <= b[i] for i in range(3))):
            raise ValueError("통풍·정비 공간은 양의 폭·높이·깊이를 가진 로컬 mm 상자여야 해요")
        out.append(list(b))
    return out


def _subtract(box: list, void: list) -> list[list]:
    lo = [max(box[i], void[i]) for i in range(3)]
    hi = [min(box[i + 3], void[i + 3]) for i in range(3)]
    if any(hi[i] <= lo[i] for i in range(3)):
        return [box]
    pieces = []
    # 서로 겹치지 않는 최대 여섯 직육면체. 중심점 검사로 통로를 놓치지 않는다.
    inner = list(box)
    for i in range(3):
        if inner[i] < lo[i]:
            a = list(inner)
            a[i + 3] = lo[i]
            pieces.append(a)
        if inner[i + 3] > hi[i]:
            a = list(inner)
            a[i] = hi[i]
            pieces.append(a)
        inner[i], inner[i + 3] = lo[i], hi[i]
    return pieces


def plan_finish(cab: dict, ceiling: dict, *, enabled: bool = True, blocked_opening: bool = False) -> dict:
    """몸체 위~천장 사이 부재를 생성한다. 미확인 천장은 수치가 있을 때만 제안 형상을 만든다."""
    ceiling = copy.deepcopy(ceiling)
    out = {"state": "none", "mode": None, "height_mm": None, "ceiling": ceiling, "parts": [], "checks": [], "modules": [], "design_voids_mm": [],
           "reserved_voids_mm": validated_voids(cab.get("installation_voids_mm")), "installation_verified": False}
    if not eligible(cab):
        return out
    if not enabled:
        out["state"] = "off"
        return out
    cmm = ceiling.get("mm")
    if not ceiling.get("ok") or not isinstance(cmm, (int, float)) or not math.isfinite(cmm) or cmm <= 0:
        out["state"] = "need_ceiling"
        return out
    w, h, d = (cab["outer_mm"][a] for a in "whd")
    gap = cmm - (cab.get("base_mm") or 0) - h
    if gap < -.5:
        out["state"] = "above_ceiling"
        return out
    if blocked_opening:
        out["state"] = "blocked_opening"
        return out
    out.update(state="on", height_mm=round(max(0, gap), 1))
    if not ceiling.get("confirmed"):
        out["checks"].append({"code": "ceiling_unconfirmed", "status": "check", "label": "천장 높이와 출처를 현장에서 확인해 주세요"})
    if gap <= .5:
        return out
    # 냉장고 위에 수납장(upper_h)이 있으면 천장 수납장은 냉장고 공기 길에 있지 않다: 통로를 비우면 위에서 틈으로만 보인다 (지예 12-22)
    vented = cab["kind"] in APPLIANCE_KINDS and not (cab["kind"] == "fridge" and (cab.get("parts") or {}).get("upper_h", 0) > 0)
    zb, zf = -d / 2, d / 2
    if vented:
        # 공식 공간과 구분한 프로젝트 제안. 실제 개방면적·덕트 규격은 모델 자료로 별도 검증한다.
        if cab["kind"] == "hood_cab":
            dw, dd = min(220, w / 2), min(220, d - PANEL_MM)
            out["design_voids_mm"] = [[-dw/2, h, zb, dw/2, h+gap, zb+dd]]
        else:
            air = min(40, gap / 3)
            out["design_voids_mm"] = [
                [-w/2, h, zb, w/2, h+gap, zb+min(80, d/4)],
                [-w/2, h, zf-PANEL_MM, w/2, h+air, zf],
                [-w/2, h+gap-air, zf-PANEL_MM, w/2, h+gap, zf],
            ]
        out["checks"].append({"code": "finish_ventilation", "status": "check",
                              "label": "상부 수납은 탈착형 제안이에요. 제안 공기 통로는 제조사 확인값이 아니며 모델별 개방면적·흡배기·정비·덕트 조건을 확인해야 해요"})
    voids = out["reserved_voids_mm"] + out["design_voids_mm"]
    def add(name, role, box, **meta):
        fragments = [box]
        for void in voids:
            fragments = [p for b in fragments for p in _subtract(b, void)]
        for i, b in enumerate(fragments):
            out["parts"].append({"name": name if len(fragments)==1 else f"{name}_{i}", "role": role,
                                 "box": [round(v, 4) for v in b], "removable": True, **meta})
    chimney = cab["kind"] == "hood_cab" and (cab.get("parts") or {}).get("hood_style") == "chimney"
    if chimney:
        out["mode"] = "chimney"
        # 中空 덕트 커버만 연장. 도형은 실제 호환 후드/배기 경로의 증거가 아니다.
        half, depth = min(128, w/3), min(238, d-PANEL_MM)
        for name, b in (("l",[-half,h,zb,-half+8,h+gap,zb+depth]),("r",[half-8,h,zb,half,h+gap,zb+depth]),
                        ("front",[-half+8,h,zb+depth-8,half-8,h+gap,zb+depth])):
            add("ceiling_chimney_"+name,"handle",b)
    elif gap <= SCRIBE_MAX_MM:
        out["mode"] = "scribe"
        add("ceiling_scribe", "front", [-w/2,h,zf-min(PANEL_MM,d),w/2,h+gap,zf])
    elif w < 240 or d < 160:
        out["mode"] = "unavailable"
        out["checks"].append({"code":"ceiling_storage_clearance","status":"check","label":"상부 수납 몸체를 둘 폭·깊이가 부족해 임의의 큰 마감판으로 막지 않았어요"})
    else:
        out["mode"] = "storage"
        count = math.ceil(gap / MODULE_MAX_H_MM)
        for i in range(count):
            y0, y1 = h+gap*i/count, h+gap*(i+1)/count
            mid = f"ceiling_m{i}"
            out["modules"].append({"id":mid,"height_mm":round(y1-y0,4),"outer_mm":{"w":w,"h":round(y1-y0,4),"d":d},
                                   "base_local_mm":round(y0,4),"installation_verified":False})
            boards = (("side_l",[-w/2,y0,zb,-w/2+PANEL_MM,y1,zf-PANEL_MM]),
                      ("side_r",[w/2-PANEL_MM,y0,zb,w/2,y1,zf-PANEL_MM]),
                      ("bottom",[-w/2+PANEL_MM,y0,zb,w/2-PANEL_MM,y0+PANEL_MM,zf-PANEL_MM]),
                      ("top",[-w/2+PANEL_MM,y1-PANEL_MM,zb,w/2-PANEL_MM,y1,zf-PANEL_MM]),
                      ("back",[-w/2+PANEL_MM,y0+PANEL_MM,zb,w/2-PANEL_MM,y1-PANEL_MM,zb+9]))
            for name, b in boards:
                add(mid+"_"+name,"body",b,module_id=mid)
            if y1-y0 >= 250:
                ym = (y0+y1)/2
                add(mid+"_shelf","shelf",[-w/2+PANEL_MM,ym-9,zb+9,w/2-PANEL_MM,ym+9,zf-PANEL_MM-4],module_id=mid)
            doors = 2 if w > 650 else 1
            for j in range(doors):
                a,b = -w/2+w*j/doors+2,-w/2+w*(j+1)/doors-2
                add(mid+f"_door{j+1}","front",[a,y0+2,zf-PANEL_MM,b,y1-2,zf],module_id=mid,door=True,open="door",hinge="l" if j==0 else "r")
    face_area = sum((p["box"][3]-p["box"][0])*(p["box"][4]-p["box"][1]) for p in out["parts"] if p["role"]=="front")
    out["ventilation"] = {"state": "unknown" if vented else "not_applicable",
                          "open_face_ratio": round(max(0, 1 - face_area / (w * gap)), 4)}
    return out


def _triangulate(poly: list) -> list[list[int]]:
    """유효 영역의 오목한 부분을 가로지르지 않는 ear clipping (좌표 m)."""
    def cross(a, b, c):
        return (b[0]-a[0])*(c[1]-a[1]) - (b[1]-a[1])*(c[0]-a[0])
    area2 = sum(a[0]*b[1]-b[0]*a[1] for a, b in zip(poly, poly[1:]+poly[:1]))
    if abs(area2) < 1e-10:
        return []
    todo = list(range(len(poly)))
    if area2 < 0:
        todo.reverse()
    triangles = []
    while len(todo) > 3:
        for i, b in enumerate(todo):
            a, c = todo[i-1], todo[(i+1) % len(todo)]
            if cross(poly[a], poly[b], poly[c]) <= 1e-10:
                continue
            if any(all(cross(poly[u], poly[v], poly[p]) >= -1e-10 for u, v in ((a,b),(b,c),(c,a)))
                   for p in todo if p not in (a,b,c)):
                continue
            triangles.append([a,b,c])
            todo.pop(i)
            break
        else:
            return []
    triangles.append(todo)
    return triangles


def surface_for_state(state: dict) -> dict | None:
    """선택된 한 영역의 천장 면. 영역·높이가 없으면 전집 임의 기본값으로 확장하지 않는다."""
    asm = state.get("kitchen_assembly") or {}
    poly = asm.get("zone_polygon_m")
    if (not asm.get("zone_id") or not isinstance(poly, list) or len(poly) < 3
            or any(not isinstance(p, (list, tuple)) or len(p) != 2
                   or any(not isinstance(v, (int,float)) or not math.isfinite(v) for v in p) for p in poly)):
        return None
    triangles = _triangulate(poly)
    if not triangles:
        return None
    mm = (state.get("kitchen") or {}).get("ceiling_mm")
    ceiling = {"mm": mm, "origin": "reported", "confirmed": True}
    if mm is None:
        runs = {r.get("run_id") for r in asm.get("runs") or []}
        ceilings = [((p.get("cab") or {}).get("ceiling_finish") or {}).get("ceiling") or {}
                    for p in state.get("placements") or [] if ((p.get("cab") or {}).get("run") or {}).get("id") in runs]
        if not ceilings or any(not c.get("ok") or not c.get("mm") for c in ceilings):
            return None
        ceiling = dict(min(ceilings, key=lambda c: c["mm"]))
        ceiling["confirmed"] = all(c.get("confirmed") for c in ceilings)
        if any(c.get("origin") == "scan" for c in ceilings):
            ceiling["origin"] = "scan"
        mm = ceiling["mm"]
    if isinstance(mm, bool) or not isinstance(mm, (int,float)) or not math.isfinite(mm) or mm <= 0:
        return None
    return {"zone_id": asm["zone_id"], "polygon_m": copy.deepcopy(poly), "triangles": triangles, "height_m": mm / 1000,
            "origin": ceiling.get("origin", "unknown"), "confirmed": bool(ceiling.get("confirmed"))}
