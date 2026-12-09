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

from .collide import penetration
from .pose import MOUNT_SKUS, SWAP_GAP_M, _inward, _thick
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
          hidden_walls: set, hidden_openings: set, skip: str | None, placements: Iterable[dict] = ()) -> tuple[float, float]:
    """창 양옆 여유 (−u, +u): 같은 줄로 이어진 벽 끝(옆 벽 두께만큼 뺌) 또는 그 사이 다른 개구부(직접 단 문·창 포함) 가장자리까지."""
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
    spans = []
    for o in room.openings:
        if o.opening_id == skip or o.opening_id in hidden_openings or o.wall_id not in span["wall_ids"]:
            continue
        w = room.wall(o.wall_id)
        wl = math.dist(w.start, w.end) or 1e-9
        d = ((w.end[0] - w.start[0]) / wl, (w.end[1] - w.start[1]) / wl)
        ends = [(w.start[0] + d[0] * t - a[0]) * ax[0] + (w.start[1] + d[1] * t - a[1]) * ax[1]
                for t in (o.offset_m, o.offset_m + o.width_m)]
        spans.append((min(ends), max(ends)))
    for x in placements:  # 직접 단 문·창: 이 벽 줄 위(SWAP_GAP_M 안)에 나란히 놓인 것만
        if x.get("placement_id") == skip or x.get("sku") not in MOUNT_SKUS or not x.get("size_m") or not x.get("center_xz"):
            continue
        ang = float(x.get("yaw_rad") or 0.0) - math.pi / 2
        if abs(math.cos(ang) * ax[0] + math.sin(ang) * ax[1]) < 0.9:
            continue
        rx, rz = x["center_xz"][0] - a[0], x["center_xz"][1] - a[1]
        if abs(-rx * ax[1] + rz * ax[0]) > SWAP_GAP_M:
            continue
        sc, hw = rx * ax[0] + rz * ax[1], float(x["size_m"][0]) / 2
        spans.append((sc - hw, sc + hw))
    for e0, e1 in spans:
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
                       hidden_openings: Iterable[str] = (), placements: Iterable[dict] = ()) -> WindowFrame:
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
    left, right = _free(room, wall.wall_id, mid, op.width_m, u, hidden_walls, hidden_openings, op.opening_id, placements)
    h = _thick(wall) / 2
    return WindowFrame("opening", op.opening_id, wall.wall_id, (mid[0] + n[0] * h, mid[1] + n[1] * h), n, u,
                       op.width_m, op.sill_m, op.height_m, left, right)


def _wall_under(room: Room, center: tuple[float, float], front: tuple[float, float], depth: float, hidden_walls: set):
    """wall_id 없이 저장된 창(편집기에서 벽 가까이 눌러 단 창)이 걸친 스캔 벽: 창 정면이 벽과 수직이고 창 두께가 벽에 닿는 것."""
    best = None
    for w in room.walls:
        L = math.dist(w.start, w.end)
        if w.wall_id in hidden_walls or L < 1e-9:
            continue
        d = ((w.end[0] - w.start[0]) / L, (w.end[1] - w.start[1]) / L)
        if abs(_dot(d, front)) > 0.1:
            continue
        rx, rz = center[0] - w.start[0], center[1] - w.start[1]
        t, gap = rx * d[0] + rz * d[1], abs(rx * d[1] - rz * d[0])
        if 0 <= t <= L and gap <= _thick(w) / 2 + depth / 2 + 1e-6 and (best is None or gap < best[0]):
            best = (gap, w)
    return best[1] if best else None


def frame_from_placement(room: Room, placement: dict, hidden_walls: Iterable[str] = (),
                         placements: Iterable[dict] = ()) -> WindowFrame:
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
    if wall is None and not wall_id:
        yaw = float(placement.get("yaw_rad") or 0.0)
        wall = _wall_under(room, c, (math.cos(yaw), math.sin(yaw)), d_m, hidden_walls)
    if wall is not None:  # 스캔 벽에 단 창: 그 벽의 실내 면 기준 (창 깊이는 벽보다 얇다)
        fr = _inward(room, wall)
        n, d = fr.v_axis, fr.u_axis
        t = (c[0] - wall.start[0]) * d[0] + (c[1] - wall.start[1]) * d[1]
        mid = (wall.start[0] + d[0] * t, wall.start[1] + d[1] * t)
        u = (n[1], -n[0])
        left, right = _free(room, wall.wall_id, mid, w_m, u, hidden_walls, set(), placement.get("placement_id"), placements)
        h = _thick(wall) / 2
        center = (mid[0] + n[0] * h, mid[1] + n[1] * h)
    else:  # 가벽·벽 없이 둔 창: 창 앞(yaw) 방향이 실내, 옆 여유는 모른다 (yaw = 정면 방향, pose.py와 뷰어 규칙)
        yaw = float(placement.get("yaw_rad") or 0.0)
        n = (math.cos(yaw), math.sin(yaw))
        u = (n[1], -n[0])
        left = right = 0.0
        center = (c[0] + n[0] * d_m / 2, c[1] + n[1] * d_m / 2)
    return WindowFrame("placement", placement["placement_id"], wall.wall_id if wall is not None else wall_id,
                       center, n, u, w_m, sill, h_m, left, right)


# ---------- 레일·패널 ----------
STATE_ORDER = ("blocked", "need_ceiling", "conflict", "limited", "ok")
LAYERS = ("inner", "outer")


def _issue(code: str, label: str, level: str = "check") -> dict:
    return {"code": code, "level": level, "label": label}


def _count(spec: dict, layer: str, W: float) -> int:
    L = spec["layers"][layer]
    return max(2, min(L["modules_max"], round(W / L["pitch_closed_mm"])))


def _panel_width(spec: dict, ext: float, width_mm: float) -> float:
    return ext + width_mm / 2 + spec["overlap_mm"] / 2 - spec["rail"]["cap_mm"]


def _wanted_extend(spec: dict, width_mm: float) -> int:
    """다 열었을 때 천 뭉치가 유리를 안 가리는 가장 짧은 확장 (10 mm 단위)."""
    for ext in range(0, 6001, 10):
        W = _panel_width(spec, ext, width_mm)
        if all(_count(spec, k, W) * spec["layers"][k]["pitch_stack_mm"] <= ext for k in LAYERS):
            return ext
    return 6000


def _r(v: float) -> float:
    return round(float(v), 1)


def panel_pose(panel: dict, layer: dict, f: float) -> dict:
    """열림 f(0 닫힘 ~ 1 열림)에서 한쪽 패널의 칸 위치(레일 가운데 기준 mm)와 stack 가중치.

    웹 curtain3d.js panelPose와 같은 계산이다 (tests/web/fixtures/curtain_pose.json으로 묶음).
    칸 수는 그대로 두고 간격만 줄인다: 원단을 납작하게 줄이거나 칸을 숨기지 않는다.
    """
    lead = panel["lead_closed_mm"] + (panel["lead_open_mm"] - panel["lead_closed_mm"]) * f
    left = panel["fixed_mm"] < panel["lead_closed_mm"]
    n = panel["count"]
    p = abs(lead - panel["fixed_mm"]) / n
    w = (layer["pitch_closed_mm"] - p) / (layer["pitch_closed_mm"] - layer["pitch_stack_mm"])
    w = min(1.0, max(-0.25, w))
    xs = [lead - (i + 1) * p if left else lead + i * p for i in range(n)]
    return {"pitch_mm": p, "weight": w, "modules": [{"x_mm": x} for x in xs]}


# ---------- 간섭 ----------
HIT_M = 0.002  # 닫힌 물결과 모인 물결 깊이 차가 ~9 mm라 그보다 작게 (부동소수 오차는 넘게)


def _zone(frame: WindowFrame, origin, x0_mm: float, x1_mm: float, depth_mm: float, y0_mm: float, y1_mm: float) -> dict:
    """레일 가운데 기준 x 구간 × 벽 면에서 depth × 높이 → collide 상자 (yaw = 앞 방향, 폭은 u 축)."""
    xm, w = (x0_mm + x1_mm) / 2000, abs(x1_mm - x0_mm) / 1000
    c = (origin[0] + frame.u[0] * xm + frame.n[0] * depth_mm / 2000, origin[1] + frame.u[1] * xm + frame.n[1] * depth_mm / 2000)
    return {"xz": c, "yaw": math.atan2(frame.n[1], frame.n[0]), "w": w, "d": depth_mm / 1000, "y0": y0_mm / 1000, "y1": y1_mm / 1000}


def _obstacle(b: dict) -> dict:
    return {"xz": tuple(b["c"]), "yaw": (b.get("yaw") or 0.0) + math.pi / 2, "w": b["w"], "d": b["d"],
            "y0": (b.get("z0_mm") or 0) / 1000, "y1": (b.get("z1_mm") or 0) / 1000}


def _hits(spec: dict, frame: WindowFrame, out: dict, obstacles: Iterable[dict]) -> list[dict]:
    rail, panels = out["rail"], out["panels"]
    outer = spec["layers"]["outer"]
    y0, y1 = spec["floor_gap_mm"], rail["y_mm"]
    half = rail["length_mm"] / 2
    closed = _zone(frame, rail["origin_xz"], -half, half, rail["outer_z_mm"] + outer["amp_closed_mm"], y0, y1)
    opened = {}
    for s in "LR":
        fixed = panels["outer"][s]["fixed_mm"]
        stack = max(panels[k][s]["stack_mm"] for k in LAYERS)
        end = fixed + stack if s == "L" else fixed - stack
        opened[s] = _zone(frame, rail["origin_xz"], fixed, end, rail["outer_z_mm"] + outer["amp_stack_mm"], y0, y1)
    issues = []
    sides = (("L", "왼쪽"), ("R", "오른쪽"))
    for b in obstacles:
        o, label = _obstacle(b), b.get("label") or "가구"
        shut = penetration(closed, o)[0] > HIT_M
        side = next(((s, name) for s, name in sides if penetration(opened[s], o)[0] > HIT_M), None)
        if shut and side:  # 레일 끝 옆 장: 닫힌 천에도, 모인 천에도 닿는다
            issues.append({**_issue("closed_hit", f"닫아도 열어도 {side[1]} {label}에 닿아요"), "ref": b.get("id"), "side": side[0]})
        elif shut:
            issues.append({**_issue("closed_hit", f"닫으면 {label}에 닿아요"), "ref": b.get("id")})
        elif side:
            issues.append({**_issue("open_hit", f"열면 {side[1]} {label}에 걸려요"), "ref": b.get("id"), "side": side[0]})
    return issues


def solve(spec: dict, frame: WindowFrame, setup: dict, ceiling: dict, obstacles: Iterable[dict] = ()) -> dict:
    """창 틀 + 천장 → 레일·패널·열림 가림·간섭. 판정 값이며 시공 승인이 아니다 (installation_state는 늘 unverified)."""
    rail_s = spec["rail"]
    mount = setup.get("mount") or "ceiling"
    ceil_mm = ceiling.get("mm") if ceiling.get("ok") else None
    issues: list[dict] = []
    out = {"geometry_state": "ok", "installation_state": "unverified", "open_limited": False, "issues": issues,
           "rail": None, "panels": None, "drop_mm": None, "coverage_open_mm": None, "ceiling": dict(ceiling)}

    def done(state: str) -> dict:
        out["geometry_state"] = state
        return out

    width_mm = frame.width_m * 1000
    top_mm = (frame.sill_m + frame.height_m) * 1000
    if mount == "ceiling":
        if ceil_mm is None:
            issues.append(_issue("need_ceiling", "천장 높이를 입력해 주세요. 천장형 레일 높이를 정할 수 없어요", "no"))
            return done("need_ceiling")
        y_mm = round(ceil_mm)
    else:
        y_mm = round(top_mm + rail_s["wall_top_above_window_mm"])
        if ceil_mm is not None:
            y_mm = min(y_mm, round(ceil_mm - rail_s["ceiling_margin_mm"]))
        else:
            issues.append(_issue("ceiling_unknown", "천장 높이를 몰라 벽 상단 레일이 천장 아래인지 확인하지 못했어요"))

    want = _wanted_extend(spec, width_mm)
    ext = {"L": min(want, math.floor(frame.free_left_m * 1000)), "R": min(want, math.floor(frame.free_right_m * 1000))}
    over = width_mm + ext["L"] + ext["R"] - rail_s["len_max_mm"]
    if over > 0 and width_mm <= rail_s["len_max_mm"]:  # 넓은 창: 확장을 줄여 최대 레일에 맞추고, 모자란 만큼은 완전 개방 어려움으로 알린다
        cut = min(ext["L"], ext["R"], math.ceil(over / 2))
        ext = {s: ext[s] - cut for s in "LR"}
        big = "L" if ext["L"] >= ext["R"] else "R"
        ext[big] -= max(0, math.ceil(over - 2 * cut))
    length = width_mm + ext["L"] + ext["R"]
    if length < rail_s["len_min_mm"]:
        issues.insert(0, _issue("too_narrow", "창이 좁아 커튼을 달 수 없어요", "no"))
        return done("blocked")
    Ws = {s: _panel_width(spec, ext[s], width_mm) for s in "LR"}
    if length > rail_s["len_max_mm"] or any(W / spec["layers"][k]["pitch_closed_mm"] > spec["layers"][k]["modules_max"] + 0.5
                                            for W in Ws.values() for k in LAYERS):
        issues.insert(0, _issue("too_long", "6 m 넘는 레일은 아직 지원하지 않아요", "no"))
        return done("blocked")

    cap, ov = rail_s["cap_mm"], spec["overlap_mm"]
    x_w = (ext["L"] - ext["R"]) / 2
    panels, cover = {}, {}
    for k in LAYERS:
        pitch_s = spec["layers"][k]["pitch_stack_mm"]
        panels[k], cover[k] = {}, {}
        for s, sign in (("L", -1), ("R", 1)):
            n = _count(spec, k, Ws[s])
            stack = n * pitch_s
            fixed = sign * (length / 2 - cap)
            panels[k][s] = {"count": n, "fixed_mm": _r(fixed), "lead_closed_mm": _r(x_w - sign * ov / 2),
                            "lead_open_mm": _r(fixed - sign * stack), "stack_mm": stack}
            cover[k][s] = max(0, stack - ext[s])
    offset = (ext["R"] - ext["L"]) / 2000
    origin = [frame.center[0] + frame.u[0] * offset, frame.center[1] + frame.u[1] * offset]
    brackets = []
    if mount == "wall_top":
        nb = min(rail_s["brackets_max"], math.ceil(length / 1000) + 1)
        a, b = -length / 2 + 100, length / 2 - 100
        brackets = [_r(a + (b - a) * i / (nb - 1)) for i in range(nb)]
    out.update(rail={"y_mm": y_mm, "length_mm": _r(length), "extend_left_mm": ext["L"], "extend_right_mm": ext["R"],
                     "origin_xz": [round(origin[0], 4), round(origin[1], 4)], "normal_xz": [round(frame.n[0], 6), round(frame.n[1], 6)],
                     "inner_z_mm": rail_s["inner_z_mm"], "outer_z_mm": rail_s["outer_z_mm"], "brackets": brackets, "mount": mount},
               panels=panels, coverage_open_mm=cover,
               drop_mm=y_mm - rail_s["panel_top_below_rail_mm"] - spec["floor_gap_mm"])
    state = "ok"
    hits = _hits(spec, frame, out, obstacles)
    if hits:
        issues.extend(hits)
        state = "conflict"
    worst = {s: max(cover[k][s] for k in LAYERS) for s in "LR"}
    if max(worst.values()) > 5:
        out["open_limited"] = True
        state = "conflict" if state == "conflict" else "limited"
        issues.append(_issue("open_limited", f"완전 개방 어려움: 열어도 왼쪽 {worst['L']} mm·오른쪽 {worst['R']} mm를 가려요"))
    issues.append(_issue("sash_unknown", "창짝 여는 방향·손잡이 위치 확인 필요"))
    issues.append(_issue("fixing_unknown", "레일 고정 바탕(천장 보강·석고) 현장 확인 필요"))
    if ceil_mm is not None and not ceiling.get("confirmed"):
        issues.append(_issue("ceiling_unconfirmed", "천장 높이 확인 필요(스캔값)"))
    return done(state)
