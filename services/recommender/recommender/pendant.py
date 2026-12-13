"""천장 펜던트 조명: 등마다 천장 찾기·줄 길이·부딪힘 판정 (docs/specs/ceiling-lights.md). 순수 계산.

좌표: 평면 (x, y) m = 3D (x, z). 높이는 바닥 0에서 mm.
- 천장은 천장 데이터(ceiling)에서만 찾는다: 확인한 방 천장(base)과 천장면 구역(zones: ceiling·beam·opening).
  상부장 윗면이나 다른 메시는 천장으로 보지 않는다 (다른 kind는 무시).
- 독립 천장판은 등마다 자기 천장판 전체가 닿는 천장을 따로 찾는다 (그룹 가운데 높이를 복사하지 않는다).
  공용 레일은 레일 전체가 한 높이의 천장면에 닿아야 한다. 단차·보·개구부를 가로지르면 부착 불가.
- 경사 천장은 지원하지 않는다 (천장면은 모두 수평). 줄과 갓은 늘 수직으로 내려온다.
- 일자형 조명(footprint: rect)은 갓 평면을 등줄 방향 사각형으로, 여러 줄로 거는 조명(canopies_mm)은 천장판마다 천장을 본다.
- 줄 길이 = 천장 접촉면 높이 − 조명 최하단 높이 − 고정 길이(천장판·소켓·갓). 갓 크기와 천장판 자리는 그대로.
- 판정이 'blocked'이면 줄 길이를 내지 않는다 (적용하지 않음). 숫자는 웹 동작 확인용이며 시공 기준이 아니다.
"""
from __future__ import annotations

import math
from collections.abc import Sequence

Pt = tuple[float, float]
CEILING_KINDS = frozenset({"ceiling", "beam", "opening"})  # 이 밖의 kind(상부장 윗면 등)는 천장으로 보지 않는다
RING = 48          # 천장판 둘레에서 천장을 확인하는 점 수
RAIL_STEP_M = 0.01  # 레일을 따라 천장을 확인하는 간격
RAIL_W_M = 0.06     # 공용 레일 폭 (시험용)
RAIL_END_M = 0.06   # 끝 등 바깥으로 나오는 레일 길이 (시험용)
WALL_GAP_M = 0.01   # 갓과 벽 사이에 남길 틈
WALKWAY_LOW_MM = 2000  # 식탁 없이 이보다 낮게 내려오면 통행 높이 안내

EDGE_LABEL = "천장판이 천장 단차·보 모서리에 걸려요 — 이 위치에 부착 불가"
OPENING_LABEL = "천장판이 천장 개구부에 걸려요 — 이 위치에 부착 불가"
NEED_LABEL = "천장 높이 확인 필요"


# ---------------------------------------------------------------- 기하
def _in_poly(p: Pt, poly: Sequence[Sequence[float]]) -> bool:
    x, y = p
    c = False
    j = len(poly) - 1
    for i in range(len(poly)):
        ax, ay = poly[i]
        bx, by = poly[j]
        if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay):
            c = not c
        j = i
    return c


def _seg_dist(p: Pt, a: Pt, b: Pt) -> float:
    ax, ay = a
    dx, dy = b[0] - ax, b[1] - ay
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / L2))
    return math.hypot(p[0] - (ax + t * dx), p[1] - (ay + t * dy))


def _local(p: Pt, c: Pt, axis_rad: float) -> Pt:
    """c 기준, axis_rad를 u축으로 한 좌표 (u, v)."""
    dx, dy = p[0] - c[0], p[1] - c[1]
    ca, sa = math.cos(axis_rad), math.sin(axis_rad)
    return dx * ca + dy * sa, -dx * sa + dy * ca


def _circle_hits_rect(p: Pt, r: float, c: Pt, axis_rad: float, w: float, d: float) -> bool:
    u, v = _local(p, c, axis_rad)
    cu, cv = max(-w / 2, min(w / 2, u)), max(-d / 2, min(d / 2, v))
    return math.hypot(u - cu, v - cv) < r - 1e-9


# ---------------------------------------------------------------- 천장 찾기
def _surface_at(ceiling: dict, p: Pt) -> tuple:
    """한 점의 천장면: (id, kind, height_mm). 나중 구역이 앞 구역을 덮는다. 구역 밖이면 방 천장(base)."""
    hit = None
    for z in ceiling.get("zones") or []:
        if z.get("kind") in CEILING_KINDS and _in_poly(p, z["polygon_m"]):
            hit = z
    if hit is not None:
        return hit.get("id"), hit["kind"], hit.get("height_mm")
    base = ceiling.get("base") or {}
    return "base", "base", base.get("mm") if base.get("ok") else None


def _judge(ceiling: dict, pts: list[Pt], edge_code: str, edge_label: str) -> dict:
    surf = [_surface_at(ceiling, q) for q in pts]
    if any(k == "opening" for _, k, _ in surf):
        return {"state": "blocked", "mm": None, "src": None, "code": "canopy_on_opening", "label": OPENING_LABEL}
    ids = {i for i, _, _ in surf}
    if len(ids) > 1:
        heights = {h for _, _, h in surf}
        if len(heights) > 1 or None in heights:  # 높이가 같은 이웃 구역은 한 면으로 본다
            return {"state": "blocked", "mm": None, "src": None, "code": edge_code, "label": edge_label}
    sid, kind, h = surf[0]
    if h is None:
        return {"state": "need_ceiling", "mm": None, "src": sid, "code": "ceiling_unknown", "label": NEED_LABEL}
    return {"state": "ok", "mm": int(round(h)), "src": sid, "kind": kind, "code": None, "label": None}


def ceiling_under(ceiling: dict, center: Pt, radius_m: float) -> dict:
    """천장판(원) 전체가 닿는 천장면. 걸치면 blocked, 확인 안 한 방 천장이면 need_ceiling."""
    pts = [center] + [(center[0] + radius_m * math.cos(2 * math.pi * k / RING),
                       center[1] + radius_m * math.sin(2 * math.pi * k / RING)) for k in range(RING)]
    return _judge(ceiling, pts, "canopy_on_edge", EDGE_LABEL)


def ceiling_rail(ceiling: dict, a: Pt, b: Pt) -> dict:
    """공용 레일(a→b, 양끝 RAIL_END_M 더) 전체가 한 높이의 천장면에 닿는지."""
    L = math.dist(a, b) + 2 * RAIL_END_M
    ang = math.atan2(b[1] - a[1], b[0] - a[0]) if L > 2 * RAIL_END_M else 0.0
    ux, uy, vx, vy = math.cos(ang), math.sin(ang), -math.sin(ang), math.cos(ang)
    mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    n = max(2, int(L / RAIL_STEP_M) + 1)
    pts = []
    for k in range(n):
        s = -L / 2 + L * k / (n - 1)
        for off in (-RAIL_W_M / 2, 0.0, RAIL_W_M / 2):
            pts.append((mid[0] + ux * s + vx * off, mid[1] + uy * s + vy * off))
    r = _judge(ceiling, pts, "rail_crosses_step", "공용 레일이 천장 단차·보를 가로질러요 — 이 위치에 부착 불가 (레일을 꺾거나 띄우지 않아요)")
    if r["code"] == "canopy_on_opening":
        r.update(code="rail_crosses_step", label="공용 레일이 천장 개구부에 걸려요 — 이 위치에 부착 불가")
    return r


# ---------------------------------------------------------------- 일자형·여러 천장판 (선택 항목)
# 카탈로그 footprint: "rect"이면 갓 평면을 등줄 방향(u) 길이 shade.w × 폭 shade.d 사각형으로 본다 (기본은 지름 max(w, d) 원).
# canopies_mm: 한 등의 천장판 가운데 자리 [[u, v], ...] (mm, u = 등줄 방향, v = 그 왼쪽 90°). 없으면 [[0, 0]].
#   모두 canopy_d_mm 원이며 같은 높이의 천장면에 닿아야 한다 (한 조명을 여러 줄로 거는 일자 바·고리 등).
# shade.center_mm: 갓 평면 가운데가 등 자리에서 비켜 있으면 [u, v] (mm).
# shade.r_mm: 둥근 갓 판정 반지름 (갓이 비스듬해 max(w, d)/2보다 멀리 나가면).
SPLIT_LABEL = "천장판들이 높이가 다른 천장면에 걸쳐요 — 이 위치에 부착 불가 (한 조명의 천장판은 같은 높이 천장에 닿아야 해요)"


def _to_world(a: Pt, row: float, u_mm: float, v_mm: float) -> Pt:
    ux, uy = math.cos(row), math.sin(row)
    return a[0] + (u_mm * ux - v_mm * uy) / 1000, a[1] + (u_mm * uy + v_mm * ux) / 1000


def canopy_points(model: dict, a: Pt, row: float) -> list[Pt]:
    return [_to_world(a, row, u, v) for u, v in (model.get("canopies_mm") or [[0, 0]])]


def shade_r(model: dict) -> float:
    """둥근 갓 판정 반지름 (m): shade.r_mm(등 자리에서 갓의 가장 먼 점)이 있으면 그것, 없으면 max(w, d)/2."""
    sh = model["shade"]
    return (sh.get("r_mm") or max(sh["w_mm"], sh["d_mm"]) / 2) / 1000


def is_rect(model: dict) -> bool:
    return model.get("footprint") == "rect"


def shade_rect(model: dict, a: Pt, row: float) -> tuple:
    """(가운데, u축 각도, 길이 m, 폭 m)"""
    cu, cv = model["shade"].get("center_mm") or [0, 0]
    return _to_world(a, row, cu, cv), row, model["shade"]["w_mm"] / 1000, model["shade"]["d_mm"] / 1000


def _corners(c: Pt, axis: float, w: float, d: float) -> list[Pt]:
    ca, sa = math.cos(axis), math.sin(axis)
    return [(c[0] + ca * u - sa * v, c[1] + sa * u + ca * v) for u, v in ((-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2))]


def _pt_rect_dist(p: Pt, c: Pt, axis: float, w: float, d: float) -> float:
    u, v = _local(p, c, axis)
    return math.hypot(max(abs(u) - w / 2, 0.0), max(abs(v) - d / 2, 0.0))


def _seg_cross(a: Pt, b: Pt, c: Pt, d: Pt) -> bool:
    def orient(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    o1, o2, o3, o4 = orient(a, b, c), orient(a, b, d), orient(c, d, a), orient(c, d, b)
    return (o1 > 0) != (o2 > 0) and (o3 > 0) != (o4 > 0)


def _seg_rect_dist(p: Pt, q: Pt, c: Pt, axis: float, w: float, d: float) -> float:
    """선분 p-q와 회전한 사각형 사이 거리 (겹치면 0)."""
    cs = _corners(c, axis, w, d)
    if _pt_rect_dist(p, c, axis, w, d) == 0 or _pt_rect_dist(q, c, axis, w, d) == 0:
        return 0.0
    if any(_seg_cross(p, q, cs[i], cs[(i + 1) % 4]) for i in range(4)):
        return 0.0
    return min([_seg_dist(k, p, q) for k in cs] + [_pt_rect_dist(p, c, axis, w, d), _pt_rect_dist(q, c, axis, w, d)])


def _rects_overlap(r1: tuple, r2: tuple) -> bool:
    """회전한 사각형 둘 (가운데, 축, 길이, 폭)이 겹치는지 (분리축)."""
    c1, c2 = _corners(*r1), _corners(*r2)
    for ang in (r1[1], r1[1] + math.pi / 2, r2[1], r2[1] + math.pi / 2):
        ax, ay = math.cos(ang), math.sin(ang)
        p1 = [x * ax + y * ay for x, y in c1]
        p2 = [x * ax + y * ay for x, y in c2]
        if max(p1) <= min(p2) + 1e-9 or max(p2) <= min(p1) + 1e-9:
            return False
    return True


# ---------------------------------------------------------------- 배치
def lamp_anchors(model: dict, center: Pt, row_rad: float, spacing_mm: float | None) -> list[Pt]:
    """등 천장판 가운데 자리 (왼쪽 → 오른쪽 = row_rad 방향)."""
    n = int(model["lamps"])
    s = (spacing_mm or 0) / 1000
    ux, uy = math.cos(row_rad), math.sin(row_rad)
    return [(center[0] + ux * s * (i - (n - 1) / 2), center[1] + uy * s * (i - (n - 1) / 2)) for i in range(n)]


def table_frame(pl: dict) -> dict:
    """놓은 식탁·아일랜드(배치 dict)의 윗면 틀. 가구 yaw_rad는 앞쪽 방향이고 폭 축 = yaw − 90° (pose.rect와 같다).
    긴 축(long_rad)과 그 길이(w)·짧은 길이(d), 윗면 높이(top_mm)."""
    w, h, d = pl["size_m"]
    wa = pl.get("yaw_rad", 0.0) - math.pi / 2
    long_rad, L, S = (wa, w, d) if w >= d else (pl.get("yaw_rad", 0.0), d, w)
    return {"c": (float(pl["center_xz"][0]), float(pl["center_xz"][1])), "long_rad": long_rad, "yaw": long_rad,
            "w": L, "d": S, "top_mm": int(round(((pl.get("base_m") or 0.0) + h) * 1000))}


def rel_to_table(frame: dict, center: Pt, row_rad: float) -> dict:
    u, v = _local(center, frame["c"], frame["long_rad"])
    return {"u": round(u, 4), "v": round(v, 4), "row": round(row_rad - frame["long_rad"], 6)}


def follow_pose(frame: dict, rel: dict) -> tuple[Pt, float]:
    a = frame["long_rad"]
    ca, sa = math.cos(a), math.sin(a)
    u, v = rel.get("u", 0.0), rel.get("v", 0.0)
    return (frame["c"][0] + ca * u - sa * v, frame["c"][1] + sa * u + ca * v), a + rel.get("row", 0.0)


def solve(model: dict, setup: dict, ceiling: dict, env: dict) -> dict:
    """setup: center_xz, row_rad, spacing_mm, mode(table|free), top_mm, gap_mm(상판→최하단) 또는 bottom_mm(free), mount.
    env: walls [(a, b, 두께 m)], boxes [{id, label, c, yaw(폭 축), w, d, z0_mm, z1_mm}], inside(점)->bool, table(틀)|None.
    돌려주는 것: state ok|need_ceiling|blocked, issues [{code, level no|check|warn, label, lamp}], lamps [...]."""
    n = int(model["lamps"])
    issues: list[dict] = []

    def add(code: str, level: str, label: str, lamp: int | None = None) -> None:
        issues.append({"code": code, "level": level, "label": label, "lamp": lamp})

    center = (float(setup["center_xz"][0]), float(setup["center_xz"][1]))
    row = float(setup.get("row_rad") or 0.0)
    sp = model.get("spacing")
    spacing = float(setup.get("spacing_mm") or (sp or {}).get("default_mm") or 0) if n > 1 else 0.0
    if n > 1:
        lo = max(sp["min_mm"], model["shade"]["w_mm"] + 20)
        hi = sp["max_mm"]
        if not lo <= spacing <= hi:
            add("spacing_range", "no", f"등 간격은 {lo:,.0f}~{hi:,.0f} mm 안에서 정해 주세요 (시연 조절 범위, 제품 규격 아님)")
    mount = setup.get("mount") or model.get("mount") or "independent_canopies"
    anchors = lamp_anchors(model, center, row, spacing)
    r_can = model["canopy_d_mm"] / 2000
    r_sh = shade_r(model)
    shade_h = model["shade"]["h_mm"]
    if setup.get("mode", "table") == "table":
        top, gap = setup.get("top_mm"), setup.get("gap_mm")
        bottom = None if top is None or gap is None else int(round(top + gap))
    else:
        bottom = None if setup.get("bottom_mm") is None else int(round(setup["bottom_mm"]))
    rail = ceiling_rail(ceiling, anchors[0], anchors[-1]) if mount == "rail" else None
    if rail and rail["state"] == "blocked":
        add(rail["code"], "no", rail["label"])

    lamps = []
    for i, a in enumerate(anchors, start=1):
        L = {"i": i, "anchor_xz": [round(a[0], 4), round(a[1], 4)], "ceiling_mm": None, "ceiling_src": None,
             "anchor_y_mm": None, "cord_mm": None, "cord_calc_mm": None, "bottom_mm": None}
        cps = canopy_points(model, a, row)
        if not env["inside"](a) or not all(env["inside"](q) for q in cps):
            add("outside_room", "no", f"{i}번 등 자리가 방 밖이에요 — 방 안 천장을 골라 주세요", i)
        if rail:
            s = rail
        else:
            ss = [ceiling_under(ceiling, q, r_can) for q in cps]
            s = next((x for x in ss if x["state"] == "blocked"), None) or next((x for x in ss if x["state"] == "need_ceiling"), None) or ss[0]
            if s["state"] == "ok" and len({x["mm"] for x in ss}) > 1:
                s = {"state": "blocked", "mm": None, "src": None, "code": "canopies_split", "label": SPLIT_LABEL}
        if s["state"] == "blocked":
            if not rail:
                add(s["code"], "no", s["label"], i)
        elif s["state"] == "need_ceiling":
            if not any(x["code"] == "ceiling_unknown" for x in issues):
                add("ceiling_unknown", "check", NEED_LABEL, i)
        else:
            L.update(ceiling_mm=s["mm"], ceiling_src=s["src"], anchor_y_mm=s["mm"])
        for p, q, t in env.get("walls") or []:
            gap = (_seg_rect_dist(tuple(p), tuple(q), *shade_rect(model, a, row)) if is_rect(model)
                   else _seg_dist(a, tuple(p), tuple(q)) - r_sh)
            if gap - (t or 0) / 2 < WALL_GAP_M:
                add("hits_wall", "no", f"{i}번 등 갓이 벽에 닿아요 — 벽에서 더 떼어 주세요", i)
                break
        lamps.append(L)

    # 줄 길이: 천장을 찾은 등만
    if bottom is not None:
        for L in lamps:
            if L["ceiling_mm"] is None:
                continue
            cord = L["ceiling_mm"] - bottom - model["fixed_mm"]
            L["cord_calc_mm"] = int(round(cord))
            cmin, cmax = model["cord"]["min_mm"], model["cord"]["max_mm"]
            if cord < cmin:
                add("cord_short", "no", f"{L['i']}번 등 줄이 {cord:,.0f} mm가 돼요. 조절 범위 {cmin:,}~{cmax:,} mm보다 짧아 이 높이로 못 내려요 (시연 범위)", L["i"])
            elif cord > cmax:
                add("cord_long", "no", f"{L['i']}번 등 줄이 {cord:,.0f} mm가 돼요. 조절 범위 {cmin:,}~{cmax:,} mm보다 길어요 (시연 범위)", L["i"])
            else:
                L["cord_mm"], L["bottom_mm"] = int(round(cord)), bottom

    # 상부장·후드·키 큰 가구와 겹침: 갓 높이 구간은 갓 반지름, 그 위(줄·천장판)는 천장판 반지름으로
    for L in lamps:
        if L["bottom_mm"] is None:
            continue
        a = tuple(L["anchor_xz"])
        z_sh = (L["bottom_mm"], L["bottom_mm"] + shade_h)
        z_up = (L["bottom_mm"] + shade_h, L["ceiling_mm"])
        cps = canopy_points(model, a, row)
        for b in env.get("boxes") or []:
            brect = (tuple(b["c"]), b["yaw"], b["w"], b["d"])
            def over(z):
                return z[0] < b["z1_mm"] and b["z0_mm"] < z[1]
            hit_shade = over(z_sh) and (_rects_overlap(shade_rect(model, a, row), brect) if is_rect(model)
                                        else _circle_hits_rect(a, r_sh, *brect))
            hit_up = over(z_up) and any(_circle_hits_rect(q, r_can, *brect) for q in cps)
            if hit_shade or hit_up:
                add("hits_box", "no", f"{L['i']}번 등이 {b.get('label') or '가구'}에 닿아요", L["i"])
                break

    # 통행 쪽 안내 (적용은 한다). 현장 안전을 확인한 것이 아니다
    t = env.get("table")
    if t is not None:
        for L in lamps:
            if is_rect(model):
                uv = [_local(k, tuple(t["c"]), t["yaw"]) for k in _corners(*shade_rect(model, tuple(L["anchor_xz"]), row))]
                out_of_table = any(abs(u) > t["w"] / 2 + 1e-6 or abs(v) > t["d"] / 2 + 1e-6 for u, v in uv)
            else:
                u, v = _local(tuple(L["anchor_xz"]), tuple(t["c"]), t["yaw"])
                out_of_table = abs(u) + r_sh > t["w"] / 2 + 1e-6 or abs(v) + r_sh > t["d"] / 2 + 1e-6
            if out_of_table:
                add("over_walkway", "warn", f"{L['i']}번 등이 식탁 밖으로 나와 지나다니는 쪽에 내려와요. 머리 높이를 확인해 주세요 "
                                            "(화면 배치 안내이며 현장 안전을 확인한 것은 아니에요)", L["i"])
    elif bottom is not None and bottom < WALKWAY_LOW_MM:
        add("free_low", "warn", f"식탁 위가 아닌 곳에 바닥에서 {bottom:,} mm까지 내려와요. 지나다니는 곳이면 머리 높이를 확인해 주세요 "
                                "(현장 안전을 확인한 것은 아니에요)")

    state = "blocked" if any(x["level"] == "no" for x in issues) else "need_ceiling" if any(x["level"] == "check" for x in issues) else "ok"
    if state == "blocked":
        for L in lamps:  # 적용하지 않는다
            L["cord_mm"] = L["bottom_mm"] = None
    return {"state": state, "issues": issues, "lamps": lamps, "bottom_target_mm": bottom, "mount": mount,
            "spacing_mm": spacing if n > 1 else None}
