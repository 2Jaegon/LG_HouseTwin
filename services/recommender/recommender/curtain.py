"""이중 커튼 계산 (순수 Python). 단위: 방 m, 사양·결과 mm.

창 틀(WindowFrame): 커튼을 다는 기준. 스캔·도면 창(Room.openings)과 사용자가 넣은 창(decor:window 배치) 둘 다.
좌표: n = 실내 쪽 법선, u = (n[1], -n[0]) = GLB +X. 실내에서 창을 보면 +u가 오른쪽.
설계: docs/curtain-double-2026-12-09.design.md
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable

from core.models import Room

from .pose import _inward, _thick
from .wallspan import wall_chains

CORNER_M = 0.35      # 벽 끝점이 이만큼 안이면 이어진 옆 벽으로 본다 (service_runs와 같은 값)
CORNER_GAP_M = 0.02  # 옆 벽 면과 띄우는 여유

MISSING = ("window_missing", "연결한 창이 없어졌어요. 다시 연결해 주세요")
NOT_WINDOW = ("not_window", "창문을 골라 주세요")


class CurtainTargetError(ValueError):
    def __init__(self, code: str, label: str):
        super().__init__(label)
        self.code = code
        self.label = label


@dataclass(frozen=True)
class WindowFrame:
    kind: str
    id: str
    wall_id: str | None
    center: tuple[float, float]   # 벽 실내 면 위 창 가운데 (m)
    n: tuple[float, float]        # 실내 쪽 단위 법선
    u: tuple[float, float]        # (n[1], -n[0]) = GLB +X
    width_m: float
    sill_m: float
    height_m: float
    free_left_m: float            # 창 가장자리에서 −u 쪽 모서리·문까지
    free_right_m: float           # 창 가장자리에서 +u 쪽 모서리·문까지


def _dot(a, b) -> float:
    return a[0] * b[0] + a[1] * b[1]


def _free(room: Room, wall_id: str, mid: tuple[float, float], width: float, u: tuple[float, float],
          hidden_walls: set, hidden_openings: set, skip: str | None) -> tuple[float, float]:
    """창 양옆 여유 (−u, +u): 같은 줄로 이어진 벽 끝(옆 벽 두께만큼 뺌) 또는 그 사이 다른 개구부 가장자리까지."""
    walls = [w.model_dump() for w in room.walls if w.wall_id not in hidden_walls]
    span = next((s for s in wall_chains(walls) if wall_id in s["wall_ids"]), None)
    if span is None:
        return 0.0, 0.0
    a, b = tuple(span["start"]), tuple(span["end"])
    L = math.dist(a, b) or 1e-9
    ax = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)

    def inset(p, sign):
        best = 0.0
        for o in room.walls:
            if o.wall_id in span["wall_ids"] or o.wall_id in hidden_walls:
                continue
            q = min((tuple(o.start), tuple(o.end)), key=lambda e: math.dist(p, e))
            if math.dist(p, q) > CORNER_M:
                continue
            along = sign * ((q[0] - p[0]) * ax[0] + (q[1] - p[1]) * ax[1])
            best = max(best, along + _thick(o) / 2 + CORNER_GAP_M)
        return best

    lo, hi = inset(a, 1), L - inset(b, -1)
    s_mid = (mid[0] - a[0]) * ax[0] + (mid[1] - a[1]) * ax[1]
    s_lo, s_hi = s_mid - width / 2, s_mid + width / 2
    for o in room.openings:
        if o.opening_id == skip or o.opening_id in hidden_openings or o.wall_id not in span["wall_ids"]:
            continue
        w = room.wall(o.wall_id)
        wl = math.dist(w.start, w.end) or 1e-9
        d = ((w.end[0] - w.start[0]) / wl, (w.end[1] - w.start[1]) / wl)
        ends = [(w.start[0] + d[0] * t - a[0]) * ax[0] + (w.start[1] + d[1] * t - a[1]) * ax[1]
                for t in (o.offset_m, o.offset_m + o.width_m)]
        e0, e1 = min(ends), max(ends)
        if e1 <= s_lo + 1e-6:
            lo = max(lo, e1)
        elif e0 >= s_hi - 1e-6:
            hi = min(hi, e0)
    neg, pos = max(0.0, s_lo - lo), max(0.0, hi - s_hi)
    return (neg, pos) if _dot(ax, u) > 0 else (pos, neg)


def _scan_wall(room: Room, wall_id: str | None, hidden_walls: set):
    if not wall_id or wall_id in hidden_walls:
        return None
    try:
        return room.wall(wall_id)
    except KeyError:
        return None


def frame_from_opening(room: Room, opening_id: str, hidden_walls: Iterable[str] = (),
                       hidden_openings: Iterable[str] = ()) -> WindowFrame:
    hidden_walls, hidden_openings = set(hidden_walls), set(hidden_openings)
    op = next((o for o in room.openings if o.opening_id == opening_id), None)
    if op is None or op.opening_id in hidden_openings:
        raise CurtainTargetError(*MISSING)
    if op.type != "window":
        raise CurtainTargetError(*NOT_WINDOW)
    wall = _scan_wall(room, op.wall_id, hidden_walls)
    if wall is None:
        raise CurtainTargetError(*MISSING)
    fr = _inward(room, wall)
    n, d = fr.v_axis, fr.u_axis
    t = op.offset_m + op.width_m / 2
    mid = (wall.start[0] + d[0] * t, wall.start[1] + d[1] * t)
    u = (n[1], -n[0])
    left, right = _free(room, wall.wall_id, mid, op.width_m, u, hidden_walls, hidden_openings, op.opening_id)
    h = _thick(wall) / 2
    return WindowFrame("opening", op.opening_id, wall.wall_id, (mid[0] + n[0] * h, mid[1] + n[1] * h), n, u,
                       op.width_m, op.sill_m, op.height_m, left, right)


def frame_from_placement(room: Room, placement: dict, hidden_walls: Iterable[str] = ()) -> WindowFrame:
    hidden_walls = set(hidden_walls)
    if placement.get("sku") != "decor:window":
        raise CurtainTargetError(*NOT_WINDOW)
    wall_id = placement.get("wall_id")
    if wall_id and wall_id in hidden_walls:
        raise CurtainTargetError(*MISSING)
    w_m, h_m, d_m = (float(v) for v in placement["size_m"])
    c = tuple(float(v) for v in placement["center_xz"])
    sill = float(placement.get("base_m") or 0.0)
    wall = _scan_wall(room, wall_id, hidden_walls)
    if wall is not None:  # 스캔 벽에 단 창: 그 벽의 실내 면 기준 (창 깊이는 벽보다 얇다)
        fr = _inward(room, wall)
        n, d = fr.v_axis, fr.u_axis
        t = (c[0] - wall.start[0]) * d[0] + (c[1] - wall.start[1]) * d[1]
        mid = (wall.start[0] + d[0] * t, wall.start[1] + d[1] * t)
        u = (n[1], -n[0])
        left, right = _free(room, wall.wall_id, mid, w_m, u, hidden_walls, set(), None)
        h = _thick(wall) / 2
        center = (mid[0] + n[0] * h, mid[1] + n[1] * h)
    else:  # 가벽·벽 없이 둔 창: 창 앞(yaw) 방향이 실내, 옆 여유는 모른다
        yaw = float(placement.get("yaw_rad") or 0.0)
        n = (math.cos(yaw), math.sin(yaw))
        u = (n[1], -n[0])
        left = right = 0.0
        center = (c[0] + n[0] * d_m / 2, c[1] + n[1] * d_m / 2)
    return WindowFrame("placement", placement["placement_id"], wall.wall_id if wall is not None else wall_id,
                       center, n, u, w_m, sill, h_m, left, right)
