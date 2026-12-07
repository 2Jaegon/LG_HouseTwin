"""천장 마감의 공통 로컬 mm 부재. 가전/장 몸체 치수와 설치 적합 판정은 바꾸지 않는다.

그릴의 개방률은 설계 형상 값이며 제조사가 요구하는 환기량의 증명이 아니다.
제조사 통풍·정비 통로가 주어지면 해당 공간을 모든 마감 부재에서 정확히 뺀다.
"""
from __future__ import annotations

import copy
import math

from .cabinet import KINDS

PANEL_MM = 18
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
    out = {"state": "none", "height_mm": None, "ceiling": ceiling, "parts": [], "checks": [],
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
    vented = cab["kind"] in APPLIANCE_KINDS
    if vented:
        # 뒤/상면을 막지 않는 탈착형 환기 전면. 18mm 살 사이를 열어 두며 실제 필요 개방면적은 별도 확인한다.
        count = max(2, math.ceil(gap / 72))
        rail = min(PANEL_MM, gap / (2 * count))
        ys = [h + (gap - rail) * i / (count - 1) for i in range(count)]
        boards = [[-w / 2, y, d / 2 - min(PANEL_MM, d), w / 2, y + rail, d / 2] for y in ys]
        out["checks"].append({"code": "finish_ventilation", "status": "check",
                              "label": "환기 전면은 탈착형 제안이에요. 모델별 필요 개방면적·흡배기·정비 공간과 후드 덕트를 확인해 주세요"})
    else:
        boards = [[-w / 2, h, d / 2 - min(PANEL_MM, d), w / 2, h + gap, d / 2]]
    for board in boards:
        fragments = [board]
        for void in out["reserved_voids_mm"]:
            fragments = [p for b in fragments for p in _subtract(b, void)]
        for b in fragments:
            out["parts"].append({"name": f"ceiling_{'vent' if vented else 'fill'}_{len(out['parts'])}",
                                 "role": "front", "box": [round(v, 4) for v in b], "removable": True})
    face_area = sum((p["box"][3] - p["box"][0]) * (p["box"][4] - p["box"][1]) for p in out["parts"])
    out["ventilation"] = {"state": "unknown" if vented else "not_applicable",
                          "open_face_ratio": round(max(0, 1 - face_area / (w * gap)), 4)}
    return out
