"""물건이 벽 속에 서 있지 않게 한다. 순수 계산.

도면에서 읽은 물건(주방 하부장, 붙박이장, 욕실 설비)은 그림 픽셀에서 잰 자리라 벽 두께 안으로 조금씩 들어간다.
- `overlaps`: 물건 바닥 네모와 벽 네모(가운데 줄 ± 두께 반)가 겹친 깊이를 잰다. 돌아간 집도 잰다.
- `clip_box`: 그림에서 찾은 띠(주방 상판)를 벽 면에서 벽 면까지로 잡는다. 가로·세로로 선 벽만 (도면 좌표).
"""
from __future__ import annotations

import math

from core.models import RoomObject, Wall

TOL_M = 0.001
Box = tuple[float, float, float, float]  # x0, y0, x1, y1


def _rect(center, direction, half_u: float, half_v: float):
    return center, direction, half_u, half_v


def _wall_rect(w: Wall):
    L = math.dist(w.start, w.end)
    u = ((w.end[0] - w.start[0]) / L, (w.end[1] - w.start[1]) / L) if L > 1e-9 else (1.0, 0.0)
    return _rect(((w.start[0] + w.end[0]) / 2, (w.start[1] + w.end[1]) / 2), u, L / 2, (w.thickness_m or 0.1) / 2)


def _object_rect(o: RoomObject):
    return _rect((o.position[0], o.position[2]), (math.cos(o.yaw_rad), math.sin(o.yaw_rad)), o.bbox_m.w / 2, o.bbox_m.d / 2)


def _depth(a, b) -> float:
    """두 네모가 겹친 깊이 (가장 얕은 분리축). 안 겹치면 0 이하"""
    best = math.inf
    for _, u, _, _ in (a, b):
        for ax in (u, (-u[1], u[0])):
            reach = sum(abs(d[0] * ax[0] + d[1] * ax[1]) * hu + abs(-d[1] * ax[0] + d[0] * ax[1]) * hv for _, d, hu, hv in (a, b))
            apart = abs((a[0][0] - b[0][0]) * ax[0] + (a[0][1] - b[0][1]) * ax[1])
            best = min(best, reach - apart)
    return best


def overlaps(objects: list[RoomObject], walls: list[Wall], tol: float = TOL_M) -> list[tuple[str, str, float]]:
    """벽 속에 들어간 물건: (물건 id, 벽 id, 겹친 깊이 m)"""
    rects = [(w.wall_id, _wall_rect(w)) for w in walls]
    return [(o.object_id, wid, round(d, 4)) for o in objects for wid, r in rects if (d := _depth(_object_rect(o), r)) > tol]


def _wall_boxes(walls: list[Wall]) -> list[Box]:
    out = []
    for w in walls:
        h = (w.thickness_m or 0.1) / 2
        if abs(w.start[1] - w.end[1]) < 1e-6:
            out.append((min(w.start[0], w.end[0]), w.start[1] - h, max(w.start[0], w.end[0]), w.start[1] + h))
        elif abs(w.start[0] - w.end[0]) < 1e-6:
            out.append((w.start[0] - h, min(w.start[1], w.end[1]), w.start[0] + h, max(w.start[1], w.end[1])))
    return out


def _pushes(b: Box, w: Box) -> list[tuple[float, int, int]]:
    """네모 b가 벽 w에서 벗어나려면 가야 할 거리: (거리, 축 0 = x · 1 = y, 방향). 가까운 쪽부터. 안 겹치면 빈 목록"""
    if min(b[2], w[2]) - max(b[0], w[0]) <= TOL_M or min(b[3], w[3]) - max(b[1], w[1]) <= TOL_M:
        return []
    return sorted([(b[2] - w[0], 0, -1), (w[2] - b[0], 0, 1), (b[3] - w[1], 1, -1), (w[3] - b[1], 1, 1)])


def clip_box(b: Box, walls: list[Wall]) -> Box:
    """벽에 걸친 쪽을 벽 면에서 자른다 (가장 조금 잘리는 쪽)"""
    for w in _wall_boxes(walls):
        if p := _pushes(b, w):
            d, axis, sign = p[0]
            b = tuple(v - d if (i, sign) == (axis + 2, -1) else v + d if (i, sign) == (axis, 1) else v for i, v in enumerate(b))
    return b
