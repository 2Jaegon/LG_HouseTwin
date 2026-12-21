"""집 방향: 창이 어느 쪽(남향·북향…)을 보는지, 북쪽을 모를 때의 추정.

north_deg = 평면도 위쪽(-y)에서 북쪽까지 시계 방향 각도. 북쪽 벡터 n = (sin, -cos), 동쪽 e = (cos, sin).
스캔(RoomPlan USDZ)에는 나침반 정보가 없고, 주소는 해 위치(위도·경도)만 알려 준다.
집이 어느 쪽을 보는지는 두 가지로만 안다 (north_known):
  - plan: 도면에 그려진 방위표(N 화살표)를 도면 읽을 때 같이 읽었다
  - manual: 평면·미니맵의 나침반을 직접 돌렸다 (항상 이긴다)
둘 다 없으면 가장 큰 창이 남쪽을 본다고 보고(건물 외곽선을 알면 그 변에 맞춰) 추정만 하고, 화면은 '방위 미정'이라고 알린다.
"""
from __future__ import annotations

import math
from typing import Optional, Sequence

from core.models import Room
from recommender.pose import _inward

DIRS = ["북", "북동", "동", "남동", "남", "남서", "서", "북서"]


KNOWN_BASES = ("plan", "manual")
UNKNOWN_NORTH_NOTE = "집 방위(북쪽)는 아직 몰라요: 가장 큰 창이 남쪽을 본다고 보고 계산했어요. 도면 방위표나 평면 나침반으로 정하면 정확해져요"  # 이 둘만 확정. 나머지(main_window_south·building_footprint)는 추정


def north_known(site: dict | None) -> bool:
    """북쪽을 도면 방위표나 직접 돌린 나침반으로 정했는지"""
    return bool(site) and site.get("north_deg") is not None and site.get("north_basis") in KNOWN_BASES


def plan_north_to_room(plan_north_deg: float, rot_deg: float) -> float:
    """도면 좌표의 북쪽 → 스캔 좌표의 북쪽. 도면 = R(rot) · 스캔 이고 R(φ)는 방위각을 φ만큼 돌린다"""
    return round((plan_north_deg - rot_deg) % 360, 3) % 360


def bearing_label(deg: float) -> str:
    return DIRS[int(((deg % 360) + 22.5) // 45) % 8]


def _bearing0(v: tuple[float, float]) -> float:
    """north_deg = 0(평면 위쪽이 북)일 때 평면 벡터의 방위각."""
    return math.degrees(math.atan2(v[0], -v[1])) % 360


def _window_walls(room: Room) -> list[tuple[str, float, tuple[float, float]]]:
    """창이 있는 벽: (wall_id, 창 넓이 합, 바깥쪽 방향). 넓은 순."""
    area: dict[str, float] = {}
    for op in room.openings:
        if op.type == "window" and op.wall_id:
            area[op.wall_id] = area.get(op.wall_id, 0.0) + op.width_m * op.height_m
    out = []
    for wid, a in area.items():
        try:
            f = _inward(room, room.wall(wid))
        except KeyError:
            continue
        out.append((wid, a, (-f.v_axis[0], -f.v_axis[1])))
    return sorted(out, key=lambda x: -x[1])


def window_facings(room: Room, north_deg: float) -> list[dict]:
    """창이 있는 벽마다 바라보는 방위. 창이 넓은 벽부터."""
    out = []
    for wid, a, o in _window_walls(room):
        b = (_bearing0(o) - north_deg) % 360
        out.append({"wall_id": wid, "area_m2": round(a, 2), "bearing_deg": round(b, 1), "label": bearing_label(b) + "향"})
    return out


def footprint_axis_deg(ring: Sequence[Sequence[float]]) -> Optional[float]:
    """건물 외곽선([경도, 위도] 고리)의 주된 변 방향 (북에서 시계 방향, 0~90°). 변 길이로 가중한다."""
    if len(ring) < 4:
        return None
    lat0 = math.radians(sum(p[1] for p in ring) / len(ring))
    sx = sy = 0.0
    for (lon1, lat1), (lon2, lat2) in zip(ring, ring[1:]):
        e, n = (lon2 - lon1) * math.cos(lat0), lat2 - lat1
        length = math.hypot(e, n)
        if length < 1e-9:
            continue
        t = 4 * math.atan2(e, n)  # 90° 주기로 접는다
        sx += length * math.cos(t)
        sy += length * math.sin(t)
    if math.hypot(sx, sy) < 1e-12:
        return None
    return (math.degrees(math.atan2(sy, sx)) / 4) % 90


def estimate_north(room: Room, axis_deg: Optional[float] = None) -> Optional[dict]:
    """가장 큰 창이 남쪽(건물 방향을 알면 그 변 중 남쪽에 가장 가까운 면)을 본다고 보고 north_deg를 정한다."""
    walls = _window_walls(room)
    if not walls:
        return None
    wid, _, o = walls[0]
    target = 180.0
    if axis_deg is not None:
        target = min(((axis_deg % 90) + k * 90 for k in range(4)), key=lambda b: abs((b - 180 + 180) % 360 - 180))
    return {"north_deg": round((_bearing0(o) - target) % 360, 1) % 360, "main_wall_id": wid,
            "basis": "building_footprint" if axis_deg is not None else "main_window_south"}
