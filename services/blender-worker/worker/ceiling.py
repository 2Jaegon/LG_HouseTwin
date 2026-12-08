"""천장 높이 (지예, 2026-12-08). 도면만이면 도면 기본 높이, 스캔이 있으면 스캔 벽의 최대 높이.

room.json의 벽 높이를 천장에 맞춰 두면 glb·웹 천장·Blender·판정이 모두 같은 값을 본다.
천장까지 안 닿는 낮은 벽(난간·허리벽)은 잰 높이 그대로 둔다.
"""
from __future__ import annotations

from core.models import Room
from recommender.planfit import LOW_WALL_GAP_M  # 천장보다 이만큼 넘게 낮으면 난간·허리벽 (walk.js ceilingHeight와 같은 기준)

from .plan_room import WALL_HEIGHT_M

CEILING_OUTLIER_M = 0.6  # 스캔 최대 높이가 기본 높이보다 이만큼 넘게 크면 튀는 값으로 보고 기본 높이를 쓴다


def scan_ceiling_m(walls) -> float:
    """스캔 벽들 → 천장 높이 (m)"""
    top = max((w.scanned.height_m for w in walls), default=WALL_HEIGHT_M)
    return top if top <= WALL_HEIGHT_M + CEILING_OUTLIER_M else WALL_HEIGHT_M


def level_ceiling(room: Room) -> Room:
    """천장까지 선 벽을 천장 높이에 맞추고, 그 위로 나온 문·창·트인 곳·물건은 천장까지로 줄인다"""
    top = scan_ceiling_m(room.walls)
    walls = [w.model_copy(update={"scanned": w.scanned.model_copy(update={"height_m": top})})
             if w.scanned.height_m >= top - LOW_WALL_GAP_M else w for w in room.walls]
    openings = [o.model_copy(update={"height_m": round(top - o.sill_m, 4)}) if o.sill_m + o.height_m > top else o
                for o in room.openings]
    return room.model_copy(update={"walls": walls, "openings": openings, "objects": [_under(o, top) for o in room.objects]})


def _under(o, top: float):
    """천장 위로 나온 물건은 밑면을 그대로 두고 윗면만 천장에 맞춘다 (천장을 뚫고 서 있을 수는 없다)"""
    base, over = o.position[1] - o.bbox_m.h / 2, o.position[1] + o.bbox_m.h / 2 - top
    if over <= 1e-6 or base >= top:
        return o
    return o.model_copy(update={"bbox_m": o.bbox_m.model_copy(update={"h": round(top - base, 4)}),
                                "position": (o.position[0], round((base + top) / 2, 4), o.position[2])})
