"""놓은 자리의 본체 이격, 문 앞 개폐 여유와 통행 공간을 제품 좌표와 mm로 잰다."""
from __future__ import annotations

import math
from typing import Iterable, Optional, Sequence

from core.models import Product, Room

from . import geometry as g
from .door_clearance import door_front_context, wall_solid_obstacles
from .fit import DOOR_CATEGORIES, FitConfig, front_space, opens_upward
from .collide import env, span
from .pose import EPS, WALL_LIKE, Pose, _clear, _nearest_wall, _side_clear, _wall_height, product_size, rect, wall_obstacles, overlaps

BAND_TRIM_M = 0.002   # 띠를 이만큼 줄여서 모서리만 스치는 것(등 뒤 벽 등)은 옆 틈으로 세지 않는다
TOP_SLACK_M = 0.005   # 올려 둔 제품: 윗면이 밑면보다 이만큼 안으로만 높은 가구는 같은 높이로 이어진 윗면이다 (높이 mm 반올림·스캔 오차)
OK_TOL_MM = EPS * 1000  # 부동소수 오차만 허용; 표시 반올림을 제조사 설치 여유로 더하지 않는다


def nearest_wall_distance(room, center_xz, yaw_rad, size_m, base_m=0, *, hidden_walls=(), hidden_openings=(),
                          placements=(), hidden_placements=()):
    """제품 외곽과 실제 벽·가벽 solid 사이 최단 3D 거리. 일반 가구는 벽이 아니다."""
    width, height, depth = size_m
    body = rect(tuple(center_xz), yaw_rad-math.pi/2, width, depth)
    distances, complete = [], True
    solids = wall_solid_obstacles(room, hidden_walls, hidden_openings)
    hidden = set(hidden_placements)
    for placement in placements:
        if placement.get("sku") not in WALL_LIKE or placement.get("placement_id") in hidden:
            continue
        # 가벽의 실제 배치 치수를 쓴다. 잘못된 저장 치수는 먼 원래 벽만 보고 적합 처리하지 않는다.
        try:
            w, h, d = placement["size_m"]
            x, z = placement["center_xz"]
            yaw = placement.get("yaw_rad", 0)
            base = placement.get("base_m") or 0
            values = (w, h, d, x, z, yaw, base)
            if not all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in values):
                raise ValueError("unknown partition geometry")
            if min(w, h, d) <= 0 or base < 0:
                raise ValueError("invalid partition dimensions")
        except (KeyError, TypeError, ValueError):
            complete = False
            continue
        solids.append({"poly": rect((x, z), yaw-math.pi/2, w, d), "y0": base, "y1": base+h})
    for wall in solids:
        poly = wall.get("poly")
        if not poly:
            complete = False
            continue
        planar = 0 if overlaps(body, poly) else min(
            g.distance_to_boundary(p, other) for shape, other in ((body, poly), (poly, body)) for p in shape)
        vertical = max(wall["y0"]-(base_m+height), base_m-wall["y1"], 0)
        distances.append(math.hypot(planar, vertical)*1000)
    return {"mm": min(distances) if distances else None, "complete": complete and bool(distances)}


def _clip(poly: Sequence[g.Pt], axis: int, lo: float, hi: float) -> list[g.Pt]:
    """볼록 다각형을 한 축의 [lo, hi] 띠로 자른다 (Sutherland–Hodgman)."""
    for bound, keep in ((lo, lambda v, b: v >= b), (hi, lambda v, b: v <= b)):
        out: list[g.Pt] = []
        for i, p in enumerate(poly):
            q = poly[(i + 1) % len(poly)]
            pin, qin = keep(p[axis], bound), keep(q[axis], bound)
            if pin:
                out.append(p)
            if pin != qin:
                t = (bound - p[axis]) / (q[axis] - p[axis])
                out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
        poly = out
        if not poly:
            return []
    return list(poly)


def _obstacles(room: Room, others: Iterable[dict], hidden: Iterable[str], base: float, top: float, hidden_openings):
    """(종류, id, 바닥 사각형, 옆 가전이 요구하는 옆 여유 mm). 높이가 겹치지 않는 것은 뺀다."""
    hidden = set(hidden)
    floor = base + (TOP_SLACK_M if base > EPS else EPS)  # 이 높이보다 윗면이 높아야 옆 가구다
    openings = [o for o in room.openings if o.opening_id not in hidden_openings]
    out = [("wall", w.wall_id, poly, 0.0) for w in room.walls if w.wall_id not in hidden
           for poly, lo in wall_obstacles(w, openings) if lo < top - EPS]
    for o in room.objects:
        if o.object_id in hidden:
            continue
        lo, hi = o.position[1] - o.bbox_m.h / 2, o.position[1] + o.bbox_m.h / 2
        if hi > floor and lo < top - EPS:
            out.append(("object", o.object_id, rect((o.position[0], o.position[2]), o.yaw_rad, o.bbox_m.w, o.bbox_m.d), 0.0))
    for o in others:
        if (o.get("placement_id") or o.get("sku")) in hidden:
            continue
        sw, sh, sd = o["size_m"]
        lo, hi = span(o)  # 상판에 묻힌 인덕션은 몸통이 상판 아래로 들어간다
        if hi > floor and lo < top - EPS:
            out.append(("placement", o.get("placement_id") or o.get("sku"),
                        rect(tuple(o["center_xz"]), o.get("yaw_rad", 0.0) - math.pi / 2, sw, sd),
                        {**o["clearance_mm"], "yaw_rad": o.get("yaw_rad", 0.0)} if o.get("clearance_mm") else float(o.get("side_mm") or 0.0)))
    return out


def _entry(mm: Optional[float], need: Optional[float], kind=None, ref=None, line=None, raw: Optional[float] = None) -> dict:
    """raw: 겹치면 음수인 틈(m). 맞추기(slide_fix)가 겹친 만큼을 알아야 해서 따로 둔다 (화면의 mm는 0에서 멈춘다)."""
    ok = None if mm is None or need is None else mm >= need - OK_TOL_MM
    return {"mm": None if mm is None else round(mm, 1), "need_mm": need, "ok": ok, "kind": kind, "ref": ref,
            "line": [[round(x, 4), round(y, 4)] for x, y in line] if line else None, "raw_m": raw}



def _above(room: Room, footprint, top: float, others: Iterable[dict], hidden: set[str]):
    """본체 평면과 겹치는 위쪽 장애물의 밑면. 문·뚜껑의 동작 범위와는 별개인 닫힌 본체의 틈이다."""
    candidates = []
    for o in room.objects:
        if o.object_id in hidden:
            continue
        lo, hi = o.position[1] - o.bbox_m.h / 2, o.position[1] + o.bbox_m.h / 2
        if hi > top + EPS and overlaps(footprint, rect((o.position[0], o.position[2]), o.yaw_rad, o.bbox_m.w, o.bbox_m.d)):
            candidates.append((max(0.0, lo - top), "object", o.object_id))
    for o in others:
        ref = o.get("placement_id") or o.get("sku")
        if ref in hidden:
            continue
        lo, hi = span(o, outer=True)
        e = env(o)
        poly = rect(tuple(o["center_xz"]), o.get("yaw_rad", 0.0) - math.pi / 2,
                    o["size_m"][0], o["size_m"][2], left=e["left"], right=e["right"], front=e["front"])
        if hi > top + EPS and overlaps(footprint, poly):
            candidates.append((max(0.0, lo - top), "placement", ref))
    return candidates


def front_clearances(room: Room, product: Product, pose: Pose, cfg: FitConfig, others=(), hidden=(), base=0.0,
                     *, front_requirement=None, excluded_ids=(), hidden_openings=()) -> dict:
    """제품 앞면부터 가장 가까운 장애물을 재고 개폐와 사람 통로를 따로 비교한다."""
    size = product_size(product)
    if size is None or product.category not in DOOR_CATEGORIES:
        return {}
    need, assumed = front_space(product, cfg, front_requirement)
    upward = opens_upward(product)
    if upward and cfg.passage_mm <= 0:
        return {}
    hidden = set(hidden)
    walls = wall_solid_obstacles(room, hidden, hidden_openings)
    objects = []
    for ob in room.objects:
        if ob.object_id in hidden:
            continue
        pos, bbox = ob.position, ob.bbox_m
        objects.append({"id": ob.object_id, "poly": rect((pos[0], pos[2]), ob.yaw_rad, bbox.w, bbox.d),
                        "y0": pos[1] - bbox.h / 2, "y1": pos[1] + bbox.h / 2})
    placements = [o for o in others if (o.get("placement_id") or o.get("sku")) not in hidden]
    app = {"size_m": size, "center_xz": pose.center_xz, "yaw_rad": pose.yaw_rad, "base_m": base}
    context = door_front_context(app, [*walls, *objects, *placements], excluded_ids)
    hit = next(iter(context["front"]), None)
    distance = hit["dist_mm"] if hit else None
    ref = hit["id"] if hit else None
    kind = ("wall" if any(w["id"] == ref for w in walls) else
            "object" if any(o["id"] == ref for o in objects) else "placement") if hit else None
    forward = (math.cos(pose.yaw_rad), math.sin(pose.yaw_rad))

    def point(offset_mm):
        reach = size[2] / 2 + offset_mm / 1000
        return [c + f * reach for c, f in zip(pose.center_xz, forward)]

    def entry(start, actual, required, basis):
        line = None if distance is None or actual is None else [point(start), point(distance)]
        result = {**_entry(actual, required, kind, ref, line), "basis": basis}
        if actual is not None and required is not None:
            result["ok"] = actual + 1e-6 >= required
            if result["ok"] is False and required - result["mm"] < 0.1:
                result["mm"] = round(actual, 6)
        if result["ok"] is True and not context["front_checked"]:
            result["ok"] = None
        return result

    out = {}
    if not upward:
        basis = "unknown" if need is None else "assumed" if assumed else "official"
        out["front"] = entry(0, distance, need, basis)
        if need is not None and not assumed:
            out["front"]["source"] = (front_requirement or {}).get("source") or {"url": product.source_url}
    if cfg.passage_mm > 0:
        start = need or 0
        remaining = None if distance is None or distance < start - 1e-6 else max(0, distance - start)
        out["passage"] = entry(start, remaining, cfg.passage_mm, "design")
        out["passage"]["after_opening"] = need is not None
    return out


def measure(room: Room, product: Product, pose: Pose, cfg: FitConfig | None = None, others: Iterable[dict] = (),
            hidden: Iterable[str] = (), base: float = 0.0, *,
            front_requirement=None, excluded_ids=(), hidden_openings=(), include_front=True) -> dict:
    """좌우는 가전 정면에서 본 방향이다. excluded_ids는 전방 시야에서만 뺀다."""
    size = product_size(product)
    if size is None:
        return {}
    w, h, d = size
    others, hidden = tuple(others), set(hidden)
    c = product.clearance_mm
    required, dims = product.required_space_mm, product.product_dims_mm
    side_needs = _side_clear(product) if required.w is None or required.w >= dims.w else (c.lateral("left"), c.lateral("right"))
    _, back_need, top_need, unknown = _clear(product)
    # 작은 장 치수는 설치 규칙에 쓰이지만, 다른 기준면의 몸체와 빼서 공식 이격 0 mm로 보여 주지 않는다.
    back_known = "뒤" not in unknown and (c.back is not None or required.d is None or required.d >= dims.d)
    top_known = "위" not in unknown and (c.top is not None or required.h is None or required.h >= dims.h)
    back_need = back_need * 1000 if back_known else None
    top_need = top_need * 1000 if top_known else None
    hidden_openings = set(hidden_openings)
    ux, uy = math.cos(pose.yaw_rad - math.pi / 2), math.sin(pose.yaw_rad - math.pi / 2)
    vx, vy = -uy, ux
    cx, cy = pose.center_xz

    def local(p: g.Pt) -> g.Pt:
        return ((p[0] - cx) * ux + (p[1] - cy) * uy, (p[0] - cx) * vx + (p[1] - cy) * vy)

    def world(u: float, v: float) -> g.Pt:
        return (cx + ux * u + vx * v, cy + uy * u + vy * v)

    obs = [(k, ref, [local(p) for p in poly], side)
           for k, ref, poly, side in _obstacles(room, others, hidden, base, base + h, hidden_openings)]

    def nearest(axis: int, sign: int, half: float, band_half: float):
        """axis 방향(sign)으로 본체 면(half)에서 가장 가까운 것. 띠 = 다른 축의 본체 범위."""
        best = None
        for kind, ref, poly, side in obs:
            cut = _clip(poly, 1 - axis, -band_half + BAND_TRIM_M, band_half - BAND_TRIM_M)
            vals = [sign * p[axis] for p in cut]
            if not vals or max(vals) <= 0:   # 띠 밖이거나 반대쪽에 있는 것
                continue
            raw = min(vals) - half
            if best is None or raw < best[4]:
                need = side
                if isinstance(side, dict):
                    # 이웃 제품에서 현재 제품 쪽으로 향하는 면. 회전 후에도 반대쪽 기준을 쓰지 않는다.
                    nx, ny = ((-sign * ux, -sign * uy) if axis == 0 else (-sign * vx, -sign * vy))
                    angle = side["yaw_rad"] - math.pi / 2
                    a = nx * math.cos(angle) + ny * math.sin(angle)
                    b = -nx * math.sin(angle) + ny * math.cos(angle)
                    face = side.get("right" if a >= 0 else "left")
                    if face is None:
                        face = side.get("side")
                    need = abs(a) * (face or 0) + max(0., -b) * (side.get("back") or 0)
                best = (max(raw, 0.0), kind, ref, need, raw)
        return best

    out = {}
    side_mm = {}
    for name, sign, own_side in zip(("left", "right"), (-1, 1), side_needs):
        hit = nearest(0, sign, w / 2, d / 2)
        if hit is None:
            side_mm[name] = None
            out[name] = _entry(None, own_side)
            continue
        dist, kind, ref, side, raw = hit
        side_mm[name] = dist * 1000
        need = max(own_side or 0.0, side) if (own_side is not None or side > 0) else None
        out[name] = _entry(dist * 1000, need, kind, ref, [world(sign * w / 2, 0), world(sign * (w / 2 + dist), 0)], raw)
    if c.side_total is not None:
        # 편측은 두 틈의 합계가 아니다. 어느 한쪽이라도 실제 요구치를 만족해야 한다.
        known = [name for name in ("left", "right") if side_mm[name] is not None]
        best_name = max(known, key=lambda name: side_mm[name], default=None)
        satisfied = best_name is not None and side_mm[best_name] >= c.side_total - EPS * 1000
        if best_name is not None and (satisfied or len(known) == 2):
            best = out[best_name]
            out["side_any"] = _entry(side_mm[best_name], c.side_total, best["kind"], best["ref"], best["line"])
            out["side_any"]["ok"] = satisfied  # 표시용 반올림 허용치를 필수 설치 기준에 더하지 않는다.
        else:
            out["side_any"] = _entry(None, c.side_total)
    hit = nearest(1, -1, d / 2, w / 2)
    out["back"] = (_entry(None, back_need) if hit is None else
                   _entry(hit[0] * 1000, back_need, hit[1], hit[2], [world(0, -d / 2), world(0, -d / 2 - hit[0])], hit[4]))
    above = _above(room, rect(pose.center_xz, pose.yaw_rad - math.pi / 2, w, d), base + h, others, hidden)
    visible_walls = [wall for wall in room.walls if wall.wall_id not in hidden]
    if visible_walls:
        visible = room.model_copy(update={"walls": visible_walls})
        wall, _ = _nearest_wall(visible, pose.center_xz)
        if _wall_height(wall) > 0:
            above.append((max(0, _wall_height(wall) - (base + h)), "ceiling", wall.wall_id))
    nearest_top = min(above, key=lambda x: x[0], default=None)
    out["top"] = (_entry(None, top_need) if nearest_top is None else
                  _entry(nearest_top[0] * 1000, top_need, nearest_top[1], nearest_top[2]))
    if include_front:
        out.update(front_clearances(room, product, pose, cfg or FitConfig(), others, hidden, base,
                                   front_requirement=front_requirement, excluded_ids=excluded_ids,
                                   hidden_openings=hidden_openings))
    return out


def fill_width(room: Room, product: Product, pose: Pose, cfg: FitConfig | None = None, others: Iterable[dict] = (),
               hidden: Iterable[str] = (), base: float = 0.0, min_w: float = 0.1) -> Optional[tuple[g.Pt, float]]:
    """양옆 빈틈을 꽉 채우는 폭과 가운데 자리. 옆 가전이 요구하는 옆 여유는 남긴다.
    이미 겹쳐 있거나 한쪽이 뚫려 있으면 None."""
    size = product_size(product)
    gp = measure(room, product, pose, cfg, others, hidden, base)
    if size is None or not gp:
        return None
    left, right = gp["left"], gp["right"]
    if left["mm"] is None or right["mm"] is None or left["mm"] <= 0 or right["mm"] <= 0:
        return None
    gl = (left["mm"] - (left["need_mm"] or 0)) / 1000
    gr = (right["mm"] - (right["need_mm"] or 0)) / 1000
    new_w = size[0] + gl + gr
    if new_w < min_w:
        return None
    ux, uy = math.cos(pose.yaw_rad - math.pi / 2), math.sin(pose.yaw_rad - math.pi / 2)
    shift = (gr - gl) / 2
    return (pose.center_xz[0] + ux * shift, pose.center_xz[1] + uy * shift), new_w


def slide_fix(gp: dict, w: float, stretch: bool = False, min_w: float = 0.1) -> dict:
    """맞추기: 옆 틈(measure 결과)만 보고 폭 축으로 얼마나 밀면 양옆 여유가 맞는지.

    shift_u: 폭 축(+ = 오른쪽)으로 옮길 거리(m). 이미 맞으면 0.
    양옆이 다 막혀 틈이 모자라면 stretch(폭을 바꿀 수 있는 장)는 w에 틈에 맞는 폭을, 아니면 short_mm에 모자란 mm를 준다.
    한쪽 면이 본체 가운데를 넘어 들어와 있으면(옆 틈이 아니라 위에 겹침) 밀지 않는다: blocked=True.
    """
    out = {"shift_u": 0.0, "w": None, "short_mm": None, "slot_mm": None, "blocked": False}
    side = {}
    for name in ("left", "right"):
        e = gp.get(name) or {}
        raw = e.get("raw_m")
        if raw is not None and raw <= -w / 2:
            out["blocked"] = True
            return out
        side[name] = (raw, (e.get("need_mm") or 0.0) / 1000)
    (lraw, lneed), (rraw, rneed) = side["left"], side["right"]
    lo = -math.inf if lraw is None else lneed - lraw   # 이만큼은 오른쪽으로 가야 왼쪽 여유가 찬다
    hi = math.inf if rraw is None else rraw - rneed    # 이보다 더 가면 오른쪽 여유가 모자란다
    if lo <= hi + EPS:
        out["shift_u"] = min(max(0.0, lo), hi) if lo <= hi else (lo + hi) / 2
        return out
    slot = lraw + rraw + w - lneed - rneed  # 양옆이 다 막힌 경우만 여기 온다
    out["slot_mm"] = round(slot * 1000, 1)
    if stretch and slot >= min_w:
        out["w"], out["shift_u"] = slot, ((rraw - rneed) - (lraw - lneed)) / 2
    else:
        out["short_mm"] = round((w - slot) * 1000, 1)
    return out
