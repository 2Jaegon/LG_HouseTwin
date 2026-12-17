"""도면에 겹쳐 맞추기: 스캔 평면을 도면 위에 겹쳐 놓고 벽선을 도면 벽에 붙인 결과로 벽 길이를 고친다. 순수 계산.

화면에서는 스캔 평면 전체를 옮기고·돌리고·키워 도면에 겹친 뒤, 어긋난 벽을 도면 벽선으로 민다(벽마다 법선 방향 거리).
겹치는 데 쓴 옮기기·돌리기·키우기는 길이를 바꾸지 않는다. 길이를 바꾸는 것은
1) 벽을 민 거리: 끝이 붙은 이웃 벽이 그만큼 늘거나 준다 (끝 = 민 두 벽선이 만나는 점)
2) 치수가 적힌 도면이면 겹치려고 키운 배율: 스캔 전체 배율 오차를 도면 치수로 바로잡는다.
규칙은 docs/specs/fit-rules.md '도면에 겹쳐 맞추기'와 같아야 한다.
"""
from __future__ import annotations

import math

JOIN_M = 0.15        # 벽 끝끼리 이만큼 가까우면 붙은 모서리로 본다
PARALLEL_SIN = 0.05  # 두 벽이 이보다 나란하면 만나는 점을 구하지 않는다 (약 3°)
MAX_SHIFT_M = 0.5    # 벽 하나를 이보다 멀리 밀면 다른 벽에 붙인 것
SAME_M = 0.003       # 이보다 작게 바뀐 벽은 고치지 않는다
MIN_SCALE, MAX_SCALE = 0.7, 1.3
SNAP_M = 0.15        # 스캔 벽에서 이 안쪽에 나란한 도면 벽 면이 있으면 그 면에 붙인다
SNAP_SIN = 0.05      # 이보다 나란해야 같은 벽 (약 3°)
SNAP_OVERLAP = 0.5   # 스캔 벽 길이의 이만큼은 도면 면과 겹쳐야 같은 벽
OBJECT_OVERLAP = 0.3  # 같은 종류 스캔 물건이 작은 쪽 바닥 넓이의 이만큼 넘게 겹치면 도면 물건을 놓지 않는다
SAME_OBJECT = {"cabinet": "storage"}  # 스캔 장(cabinet)과 수납장·붙박이장(storage)은 같은 종류
KITCHEN_RUN_IDS = ("kc", "kt", "ks")  # 도면 주방 줄(하부장·쿡탑·개수대, plan_room._kitchen이 붙이는 id). 스캔이 본 주방은 스캔 것을 쓴다
DEFAULT_THICK_M = 0.1  # 도면 치수로 정한 배율이 이 밖이면 벽을 잘못 골랐거나 치수를 잘못 넣은 것


class PlanFitError(ValueError):
    """화면에 그대로 보여 줄 수 있는 이유"""


def _dir(w):
    dx, dy = w.end[0] - w.start[0], w.end[1] - w.start[1]
    L = math.hypot(dx, dy)
    return (dx / L, dy / L) if L > 1e-9 else (0.0, 0.0)


def _normal(w):
    ux, uy = _dir(w)
    return (-uy, ux)  # 왼쪽 법선


def _shifted(w, d):
    nx, ny = _normal(w)
    return ((w.start[0] + nx * d, w.start[1] + ny * d), (w.end[0] + nx * d, w.end[1] + ny * d))


def _cross(a, b):
    return a[0] * b[1] - a[1] * b[0]


def _meet(p, u, q, v):
    """선 p + t·u 와 q + s·v 가 만나는 점. 나란하면 None"""
    den = _cross(u, v)
    if abs(den) < PARALLEL_SIN:
        return None
    t = _cross((q[0] - p[0], q[1] - p[1]), v) / den
    return (p[0] + u[0] * t, p[1] + u[1] * t)


def _partner(walls, i, end):
    """walls[i]의 start(end=0)·end(end=1)에 붙은 다른 벽 (가장 가까운 하나)"""
    pt = walls[i].end if end else walls[i].start
    best, best_d = None, JOIN_M
    for j, o in enumerate(walls):
        if j == i:
            continue
        for q in (o.start, o.end):
            dd = math.dist(pt, q)
            if dd <= best_d:
                best, best_d = j, dd
    return best


def outline(walls, shifts: dict[str, float]) -> dict[str, tuple[tuple[float, float], tuple[float, float]]]:
    """벽을 민 뒤의 벽선 {wall_id: (start, end)}. 붙은 모서리는 두 벽선이 만나는 점으로 옮긴다."""
    lines = {w.wall_id: _shifted(w, shifts.get(w.wall_id, 0.0)) for w in walls}
    out = {}
    for i, w in enumerate(walls):
        s, e = lines[w.wall_id]
        u = _dir(w)
        ends = []
        for k, p in ((0, s), (1, e)):
            j = _partner(walls, i, k)
            hit = None
            if j is not None:
                o = walls[j]
                hit = _meet(p, u, lines[o.wall_id][0], _dir(o))
            ends.append(hit or p)
        out[w.wall_id] = (ends[0], ends[1])
    return out


def fit_lengths(walls, shifts: dict[str, float], scale: float = 1.0) -> dict[str, float]:
    """민 거리(m, 왼쪽 법선 +)와 배율로 고친 벽 길이 {wall_id: m}.

    배율: 스캔을 도면에 겹치려고 키운 배율. 치수가 적힌 도면이면 도면 축척이 맞으니 스캔 길이에 이 배율을 곱한다.
    바뀌지 않은 벽은 빠진다. 길이는 스캔 길이 × (민 뒤 벽선 길이 / 스캔 벽선 길이) × 배율.
    """
    if not (math.isfinite(scale) and MIN_SCALE <= scale <= MAX_SCALE):
        raise PlanFitError("도면과 스캔 크기가 너무 달라요. 도면에 맞추기에서 크기를 다시 맞춰 주세요")
    ids = {w.wall_id for w in walls}
    for wid, d in shifts.items():
        if wid not in ids:
            raise PlanFitError(f"없는 벽이에요: {wid}")
        if not math.isfinite(d) or abs(d) > MAX_SHIFT_M:
            raise PlanFitError("벽 하나를 너무 멀리 옮겼어요. 옆 벽에 붙인 건 아닌지 확인해 주세요")
    lines = outline(walls, shifts)
    moved = {}
    for w in walls:
        drawn = math.dist(w.start, w.end)
        now = math.dist(*lines[w.wall_id])
        moved[w.wall_id] = w.scanned.length_m * (now / drawn if drawn > 1e-9 else 1.0)
    out = {}
    for w in walls:
        L = moved[w.wall_id] * scale
        if abs(L - w.scanned.length_m) >= SAME_M:
            out[w.wall_id] = round(L, 4)
    return out


def _to_scan(p, rot_deg, scale, tx, ty):
    """도면 좌표 → 스캔 좌표 (도면 = scale·R·스캔 + t 를 거꾸로)"""
    c, s = math.cos(math.radians(rot_deg)), math.sin(math.radians(rot_deg))
    x, y = (p[0] - tx) / scale, (p[1] - ty) / scale
    return (c * x + s * y, -s * x + c * y)


def snap_shifts(scan_walls, plan_walls, rot_deg: float, scale: float, tx: float, ty: float) -> dict[str, float]:
    """스캔 벽마다, 겹쳐 놓은 도면 벽의 가까운 면까지 민 거리 {wall_id: m(왼쪽 법선 +)}.

    스캔 벽은 벽 안쪽 면이고 도면 벽은 중심선과 두께라서 도면 벽의 양쪽 면 가운데 가까운 쪽에 붙인다.
    나란하고, 반 넘게 겹치고, SNAP_M 안쪽인 면만 본다. 붙일 면이 없는 벽은 그대로 둔다.
    """
    faces = []
    for w in plan_walls:
        a, b = _to_scan(w.start, rot_deg, scale, tx, ty), _to_scan(w.end, rot_deg, scale, tx, ty)
        L = math.dist(a, b)
        if L < 1e-6:
            continue
        nx, ny = -(b[1] - a[1]) / L, (b[0] - a[0]) / L
        h = (w.thickness_m or DEFAULT_THICK_M) / 2 / scale
        faces += [((a[0] + nx * h, a[1] + ny * h), (b[0] + nx * h, b[1] + ny * h)),
                  ((a[0] - nx * h, a[1] - ny * h), (b[0] - nx * h, b[1] - ny * h))]
    out = {}
    for w in scan_walls:
        L = math.dist(w.start, w.end)
        if L < 0.2:
            continue
        ux, uy = _dir(w)
        nx, ny = -uy, ux
        best = None
        for a, b in faces:
            fl = math.dist(a, b)
            fx, fy = (b[0] - a[0]) / fl, (b[1] - a[1]) / fl
            if abs(ux * fy - uy * fx) > SNAP_SIN:
                continue
            t0 = (a[0] - w.start[0]) * ux + (a[1] - w.start[1]) * uy
            t1 = (b[0] - w.start[0]) * ux + (b[1] - w.start[1]) * uy
            if min(max(t0, t1), L) - max(min(t0, t1), 0.0) < SNAP_OVERLAP * L:
                continue
            # 면 위 스캔 벽 가운데에 가장 가까운 점까지 법선 방향 거리
            mx, my = (w.start[0] + w.end[0]) / 2, (w.start[1] + w.end[1]) / 2
            d = (a[0] - mx) * nx + (a[1] - my) * ny
            if abs(d) <= SNAP_M and (best is None or abs(d) < abs(best)):
                best = d
        if best is not None and abs(best) >= 0.001:
            out[w.wall_id] = round(best, 4)
    return out


OPENING_SNAP_M = 0.3   # 도면 문·창(중심선 위)이 스캔 벽 면에서 이 안이면 그 벽의 문·창 (두꺼운 바깥벽 반 + 여유)
OPENING_MATCH_M = 0.3  # 스캔 문·창과 도면 문·창이 겹치거나 사이가 이 안쪽이어야 같은 것
SAME_KIND = {"door": "door", "window": "window", "opening": "window"}  # 베란다 유리문은 창 (fit-rules.md)


def _plan_opening_line(o, plan_walls, place):
    """도면 문·창 → 스캔 좌표의 양 끝"""
    w = next((q for q in plan_walls if q.wall_id == o.wall_id), None)
    if w is None:
        return None
    L = math.dist(w.start, w.end)
    if L < 1e-9:
        return None
    ux, uy = (w.end[0] - w.start[0]) / L, (w.end[1] - w.start[1]) / L
    a = (w.start[0] + ux * o.offset_m, w.start[1] + uy * o.offset_m)
    b = (a[0] + ux * o.width_m, a[1] + uy * o.width_m)
    return _to_scan(a, *place), _to_scan(b, *place)


def fit_openings(walls, openings, plan_walls, plan_openings, place, add_missing: bool = True):
    """문·창을 도면에 맞춘다. place = (rot_deg, scale, tx, ty), walls = 스캔 벽(이미 도면 벽에 붙인 자리).

    도면 문·창마다 나란하고 가까운(OPENING_SNAP_M) 스캔 벽을 찾는다. 그 벽에 같은 종류(문↔문, 창↔창)이고
    자리가 겹치는 스캔 문·창이 있으면 도면 자리·폭으로 옮기고(높이·창턱은 도면에 없어 스캔 그대로),
    없으면 add_missing일 때 도면 문·창을 새로 단다(id는 fp로 시작). 스캔 밖 벽의 도면 문·창은 쓰지 않는다.
    돌려주는 것: (새 문·창 목록, 고친 id, 새로 단 id)
    """
    out = {o.opening_id: o for o in openings}
    changed, added, used = [], [], set()
    for po in plan_openings:
        line = _plan_opening_line(po, plan_walls, place)
        if line is None:
            continue
        (ax, ay), (bx, by) = line
        cx, cy = (ax + bx) / 2, (ay + by) / 2
        width = po.width_m  # 도면 치수 그대로 (m)
        host, best = None, None
        for w in walls:
            L = math.dist(w.start, w.end)
            if L < 0.2:
                continue
            ux, uy = _dir(w)
            fx, fy = bx - ax, by - ay
            fl = math.hypot(fx, fy) or 1.0
            if abs(ux * fy / fl - uy * fx / fl) > SNAP_SIN:
                continue
            t = (cx - w.start[0]) * ux + (cy - w.start[1]) * uy
            d = abs((cx - w.start[0]) * -uy + (cy - w.start[1]) * ux)
            if d <= OPENING_SNAP_M and 0 <= t <= L and (best is None or d < best):
                host, best = (w, t, L), d
        if host is None:
            continue
        w, t, L = host
        width = min(width, L)
        offset = round(min(max(t - width / 2, 0.0), L - width), 4)
        kind = SAME_KIND.get(po.type, po.type)
        # 같은 벽, 같은 종류, 자리가 겹치는 스캔 문·창
        match = None
        for o in openings:
            if o.opening_id in used or o.wall_id != w.wall_id or SAME_KIND.get(o.type, o.type) != kind:
                continue
            oc = o.offset_m + o.width_m / 2
            gap = abs(oc - t) - (o.width_m + width) / 2
            if gap <= OPENING_MATCH_M:  # 겹치거나 사이가 이만큼 안쪽
                if match is None or abs(oc - t) < abs(match.offset_m + match.width_m / 2 - t):
                    match = o
        if match is not None:
            used.add(match.opening_id)
            new = match.model_copy(update={"offset_m": offset, "width_m": round(width, 4)})
            if new != match:
                out[match.opening_id] = new
                changed.append(match.opening_id)
        elif add_missing and not any(
                o.wall_id == w.wall_id and abs(o.offset_m + o.width_m / 2 - t) < (o.width_m + width) / 2 for o in out.values()):
            # 다른 종류라도 이미 그 자리에 문·창이 있으면 겹쳐 달지 않는다 (스캔이 베란다 문을 창으로 읽은 경우 등)
            n = len(added) + 1
            oid = f"fp{'d' if po.type == 'door' else 'win'}{n}"
            out[oid] = po.model_copy(update={"opening_id": oid, "wall_id": w.wall_id, "offset_m": offset, "width_m": round(width, 4)})
            added.append(oid)
    return list(out.values()), changed, added


# ---- 도면 기준 구조 (지예, 2026-12-02) ----
# 도면을 맞추면 집 전체 벽·문·창·바닥은 도면으로 만들고, 스캔은 가구와 3D 표현에 쓴다.
LOW_WALL_GAP_M = 0.3  # 도면 천장보다 이만큼 넘게 낮은 벽은 난간·허리벽 (walk.js ceilingHeight와 같은 기준)
HOST_M = 0.3   # 스캔 벽·문·창이 도면 벽 면에서 이 안이면 그 도면 벽 위의 것
FAR_HOST_M = 2.5   # 실제 방이 도면보다 짧을 때, 스캔 창을 이 안쪽의 도면 바깥벽으로 옮겨 단다
SILL_OPEN_M = 0.15  # 창턱이 이보다 높으면 드나들 수 없는 창 (그 밑은 바닥까지 내려오는 유리문)
DOOR_ON_WINDOW = 0.5  # 스캔 문이 도면 창과 좁은 쪽 폭의 이만큼 겹치면 같은 자리


def plan_transform(scan_walls, place, keep_size: bool):
    """도면 좌표 → 스캔 좌표 함수와 길이 배율.

    keep_size(치수가 적힌 도면): 도면 길이를 그대로 믿고, 스캔한 곳 가운데를 기준으로만 돌리고 옮긴다.
    아니면(어림한 도면): 겹쳐 맞춘 배율을 그대로 써서 크기를 스캔에 맞춘다."""
    rot, scale, tx, ty = place
    if not keep_size:
        return (lambda p: _to_scan(p, rot, scale, tx, ty)), 1 / scale
    xs = [q[0] for w in scan_walls for q in (w.start, w.end)] or [0.0]
    ys = [q[1] for w in scan_walls for q in (w.start, w.end)] or [0.0]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    px, py = scale * (c * cx - s * cy) + tx, scale * (s * cx + c * cy) + ty  # 스캔 가운데가 도면에서 놓인 곳

    def f(p):
        qx, qy = p[0] - px, p[1] - py
        return (c * qx + s * qy + cx, -s * qx + c * qy + cy)
    return f, 1.0


def _host(walls, pt, dir_xy, extra=0.0):
    """점 pt를 지나고 dir_xy와 나란한 벽 가운데 가장 가까운 것 (벽, 벽 시작에서 거리)"""
    best = None
    for w in walls:
        L = math.dist(w.start, w.end)
        if L < 0.2:
            continue
        ux, uy = _dir(w)
        if dir_xy is not None and abs(ux * dir_xy[1] - uy * dir_xy[0]) > SNAP_SIN * 2:
            continue
        t = (pt[0] - w.start[0]) * ux + (pt[1] - w.start[1]) * uy
        d = abs((pt[0] - w.start[0]) * -uy + (pt[1] - w.start[1]) * ux)
        if d <= (w.thickness_m or DEFAULT_THICK_M) / 2 + HOST_M + extra and -0.05 <= t <= L + 0.05 and (best is None or d < best[2]):
            best = (w, t, d)
    return (best[0], best[1]) if best else (None, None)


def _far_host(walls, pt, dir_xy, scan_floors, width):
    """스캔 방 바깥쪽으로 FAR_HOST_M 안에서 처음 만나는 나란한 도면 벽 (벽, 벽 시작에서 거리). 바깥쪽을 모르면 없음"""
    nx, ny = -dir_xy[1], dir_xy[0]
    inside = [any(_in_poly((pt[0] + s * nx * HOST_M, pt[1] + s * ny * HOST_M), fl) for fl in scan_floors) for s in (1, -1)]
    if inside[0] == inside[1]:
        return None, None
    s = -1 if inside[0] else 1
    best = None
    for w in walls:
        L = math.dist(w.start, w.end)
        ux, uy = _dir(w)
        if L < width or abs(ux * dir_xy[1] - uy * dir_xy[0]) > SNAP_SIN * 2:
            continue
        t = (pt[0] - w.start[0]) * ux + (pt[1] - w.start[1]) * uy
        d = ((w.start[0] - pt[0]) * nx + (w.start[1] - pt[1]) * ny) * s
        if HOST_M < d <= FAR_HOST_M and 0 <= t <= L and (best is None or d < best[2]):
            best = (w, t, d)
    return (best[0], best[1]) if best else (None, None)


def _in_poly(p, poly) -> bool:
    hit = False
    for i in range(len(poly)):
        (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % len(poly)]
        if (y1 > p[1]) != (y2 > p[1]) and p[0] < x1 + (p[1] - y1) * (x2 - x1) / (y2 - y1):
            hit = not hit
    return hit


def _object_overlap_area(o, at, so) -> float:
    """스캔 좌표의 두 가구 외곽이 바닥에서 겹친 넓이. 입력 가구는 바꾸지 않는다."""
    from .gaps import _clip
    from .pose import rect

    w, d = o.bbox_m.w, o.bbox_m.d
    ux, uy = math.cos(o.yaw_rad), math.sin(o.yaw_rad)
    local = [((x - at[0]) * ux + (y - at[1]) * uy, -(x - at[0]) * uy + (y - at[1]) * ux)
             for x, y in rect((so.position[0], so.position[2]), so.yaw_rad, so.bbox_m.w, so.bbox_m.d)]
    cut = _clip(_clip(local, 0, -w / 2, w / 2), 1, -d / 2, d / 2)
    return abs(sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(cut, cut[1:] + cut[:1]))) / 2


def _covered(o, at, scan_objects) -> bool:
    """도면 물건 o(스캔 좌표 at에 놓임)를 같은 종류 스캔 물건이 바닥에서 OBJECT_OVERLAP 넘게 덮는가"""
    kind = SAME_OBJECT.get(o.category, o.category)
    for so in scan_objects:
        if SAME_OBJECT.get(so.category, so.category) != kind:
            continue
        if _object_overlap_area(o, at, so) > OBJECT_OVERLAP * min(o.bbox_m.w * o.bbox_m.d, so.bbox_m.w * so.bbox_m.d):
            return True
    return False


def plan_builtin_scan_duplicates(scan_objects, plan_objects) -> dict[str, list[str]]:
    """새 붙박이장과 강하게 일치하는 일반 스캔 장 ID만 반환한다. 원본·수동 placements는 바꾸지 않는다.

    양쪽 바닥의 80%, 높이의 75%가 겹치고 방향 차이가 10도 이내인 경우만 같은 장으로 본다.
    하나의 스캔 장에 도면 장 후보가 여럿이면 자동 대체하지 않는다. 반환 ID는 표현용 조합에만 쓴다.
    """
    candidates = {}
    for ob in plan_objects:
        if not ob.plan_builtin or SAME_OBJECT.get(ob.category, ob.category) != "storage":
            continue
        ids = []
        for so in scan_objects:
            if so.plan_builtin or SAME_OBJECT.get(so.category, so.category) != "storage":
                continue
            area = _object_overlap_area(ob, (ob.position[0], ob.position[2]), so)
            vertical = min(ob.position[1] + ob.bbox_m.h/2, so.position[1] + so.bbox_m.h/2) - max(ob.position[1] - ob.bbox_m.h/2, so.position[1] - so.bbox_m.h/2)
            if (area + 1e-9 >= .8 * max(ob.bbox_m.w * ob.bbox_m.d, so.bbox_m.w * so.bbox_m.d)
                    and vertical + 1e-9 >= .75 * max(ob.bbox_m.h, so.bbox_m.h)
                    and abs(math.sin(ob.yaw_rad - so.yaw_rad)) <= math.sin(math.radians(10))):
                ids.append(so.object_id)
        candidates[ob.object_id] = ids
    return {oid: unique for oid, ids in candidates.items()
            if (unique := [sid for sid in ids if sum(sid in group for group in candidates.values()) == 1])}


def _fit_plan_builtin_height(ob, height_m, reviews):
    """추정한 천장형 장만 스캔 높이에 맞춘다. 명시 높이나 낮은 장 의도는 유지한다."""
    from core.models import PlanBuiltinReview

    meta = ob.plan_builtin
    base = ob.position[1] - ob.bbox_m.h / 2
    estimated = bool(set(meta.estimated_fields) & {"height", "height_m", "height_mm"})
    if estimated and "low_cabinet_text" not in meta.evidence and "height_dimension" not in meta.evidence:
        height = height_m - base  # 반올림으로 실제 천장보다 높아지지 않게 한다.
        if math.isfinite(height) and height > 0:
            return ob.model_copy(update={"bbox_m": ob.bbox_m.model_copy(update={"h": height}),
                                         "position": (ob.position[0], base + height/2, ob.position[2])})
    elif base + ob.bbox_m.h <= height_m + 1e-6:
        return ob
    if reviews is not None:
        reviews.append(PlanBuiltinReview(source_id=meta.source_id,
            message="붙박이장 높이가 스캔 천장 높이에 맞지 않아 생성을 보류했어요. 실제 높이를 확인해 주세요."))
    return None


SAME_WALL_M = 0.35     # 도면 벽과 스캔 벽이 이 안에서 나란하면 같은 자리의 벽
SAME_WALL_SHARE = 0.5  # 도면 벽 길이의 이만큼 넘게 스캔 벽이 따라가야 한다


def _scanned_full(a, b, scan_walls, height_m: float) -> bool:
    """도면 벽 a-b 자리에서 스캔이 천장까지 선 벽을 쟀는지. 도면이 낮게 본 벽이라도 실제로 높으면 높게 세운다"""
    L = math.dist(a, b)
    if L < 1e-6:
        return False
    ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
    for sw in scan_walls:
        h = (sw.measured.height_m if sw.measured and sw.measured.height_m else None) or sw.scanned.height_m
        if h < height_m - LOW_WALL_GAP_M:
            continue
        ends = [((p[0] - a[0]) * ux + (p[1] - a[1]) * uy, -(p[0] - a[0]) * uy + (p[1] - a[1]) * ux) for p in (sw.start, sw.end)]
        if max(abs(v) for _, v in ends) > SAME_WALL_M:
            continue
        us = sorted(u for u, _ in ends)
        if min(us[1], L) - max(us[0], 0.0) > SAME_WALL_SHARE * L:
            return True
    return False


def plan_structure(scan_walls, scan_openings, plan_walls, plan_openings, place, keep_size: bool, height_m: float,
                   plan_labels=(), plan_objects=(), scan_floors=(), outside_walls=None, scan_objects=(), builtin_reviews=None):
    """도면 집 전체를 스캔 좌표의 벽·문·창으로 만든다. 순수 계산.

    - 벽: 도면 벽 전부 (id 'f' + 도면 id), 높이는 스캔 천장 높이. 도면이 난간·턱으로 본 낮은 벽은 그 높이 그대로
      (그 자리에서 스캔이 천장까지 선 벽을 쟀으면 천장까지).
    - 문·창: 도면 것. 같은 자리에 같은 종류 스캔 문·창이 있으면 그 id와 높이·창턱을 이어받는다(숨긴 문·창 기억이 이어진다).
      문 열림(경첩·열리는 쪽)은 도면 것을 쓴다. 도면에 없는 스캔 문·창은 가까운 도면 벽으로 옮겨 단다.
      스캔 문이 도면 창과 같은 자리면 가장 많이 겹친 창 하나가 스캔 문이 된다 (창턱 있는 창은 도면 자리·폭, 바닥까지 내려오는 유리문은 스캔 자리·폭). 가까운 도면 벽이 없는 스캔 창은 방 바깥쪽 도면 벽에 단다.
      도면에 없는 스캔 창은 집 밖을 보는 도면 벽(outside_walls: 바깥벽·발코니에 닿은 벽의 도면 id)에만 단다. 그런 벽이 없으면 달지 않는다.
      스캔 문·트인 곳은 안쪽 벽도 연다. outside_walls를 안 주면 가리지 않는다.
    - 방 이름 글자(plan_labels): 도면 자리를 벽과 같은 식으로 스캔 좌표로 옮긴다.
    - 도면 물건(plan_objects: 욕실 설비·붙박이장): 전부 같은 식으로 옮겨 놓는다 (id 'f' + 도면 id). 스캔 바닥 안이어도 놓는다.
      일반 물건은 같은 종류 스캔 물건이 겹치면 스캔 것을 쓴다. 근거 있는 붙박이장은 강한 중복만 도면 것을 쓰고 애매한 겹침은 보류한다.
      추정한 천장형 붙박이장 높이는 스캔에 맞춘다. 명시 높이 초과·애매한 겹침은 builtin_reviews에 남긴다.
      도면 주방 줄(하부장·쿡탑·개수대)만은 전처럼 스캔이 안 본 곳(scan_floors 밖)의 것만 놓는다.
    돌려주는 것: (벽, 문·창, 도면에만 있던 문·창 id, 스캔 문·창을 이어받은 id, 스캔 벽 id → 도면 벽 id, 방 이름 글자, 도면 물건)
    """
    from core.models import Opening, ScannedDims, Wall

    f, k = plan_transform(scan_walls, place, keep_size)
    labels = [lb.model_copy(update={"at": tuple(round(v, 3) for v in f(lb.at))}) for lb in plan_labels]
    spots = [f((o.position[0], o.position[2])) for o in plan_objects]
    walls = []
    ceiling = max((w.scanned.height_m for w in plan_walls), default=height_m)
    for w in plan_walls:
        a, b = f(w.start), f(w.end)
        a, b = (round(a[0], 4), round(a[1], 4)), (round(b[0], 4), round(b[1], 4))
        low = w.scanned.height_m < ceiling - LOW_WALL_GAP_M and not _scanned_full(a, b, scan_walls, height_m)
        walls.append(Wall(wall_id="f" + w.wall_id, start=a, end=b, thickness_m=w.thickness_m,
                          scanned=ScannedDims(length_m=round(math.dist(a, b), 3), height_m=w.scanned.height_m if low else height_m)))
    if not keep_size:  # 어림한 도면: 겹쳐 맞춘 배율은 벽 바깥 면에 붙을 때가 있어, 스캔 방 안쪽 크기로 한 번 더 맞춘다
        walls, r = _match_scan_size(scan_walls, walls)
        k *= r
        cx, cy = _scan_center(scan_walls)
        labels = [lb.model_copy(update={"at": (round(cx + (lb.at[0] - cx) * r, 3), round(cy + (lb.at[1] - cy) * r, 3))})
                  for lb in labels]
        spots = [(cx + (x - cx) * r, cy + (y - cy) * r) for x, y in spots]
    # 정면은 평면 (−sin yaw, cos yaw): 도면 → 스캔은 −rot만큼 도는 것이라 yaw도 그만큼 뺀다
    objects = [o.model_copy(update={"object_id": "f" + o.object_id, "position": (round(x, 3), o.position[1], round(y, 3)),
                                    "yaw_rad": round(o.yaw_rad - math.radians(place[0]), 4)})
               for o, (x, y) in zip(plan_objects, spots)]
    objects = [fitted for o in objects if (fitted := _fit_plan_builtin_height(o, height_m, builtin_reviews) if o.plan_builtin else o) is not None]
    duplicates = plan_builtin_scan_duplicates(scan_objects, objects)
    seen = lambda o: any(_in_poly((o.position[0], o.position[2]), fl) for fl in scan_floors)
    kept_objects = []
    for ob in objects:
        if ob.plan_builtin:
            ambiguous = any(SAME_OBJECT.get(so.category, so.category) == "storage"
                            and so.object_id not in duplicates.get(ob.object_id, ())
                            and _object_overlap_area(ob, (ob.position[0], ob.position[2]), so) > 1e-6
                            for so in scan_objects)
            if ambiguous:
                if builtin_reviews is not None:
                    from core.models import PlanBuiltinReview
                    builtin_reviews.append(PlanBuiltinReview(source_id=ob.plan_builtin.source_id,
                        message="붙박이장과 스캔 수납장이 겹치지만 같은 장인지 확인되지 않아 생성을 보류했어요."))
                continue
        elif seen(ob) if ob.object_id[1:3] in KITCHEN_RUN_IDS else _covered(ob, (ob.position[0], ob.position[2]), scan_objects):
            continue
        kept_objects.append(ob)
    objects = kept_objects
    by_id = {w.wall_id: w for w in walls}
    # 도면에 없는 스캔 창을 달 수 있는 벽: 방과 방 사이 벽에 창이 생기지 않게 집 밖을 보는 벽만 (도면 먼저, 지예 2026-12-07)
    window_walls = walls if outside_walls is None else [w for w in walls if w.wall_id[1:] in outside_walls]

    def center(o, ws):
        w = ws.get(o.wall_id)
        if w is None:
            return None, None
        ux, uy = _dir(w)
        c = o.offset_m + o.width_m / 2
        return (w.start[0] + ux * c, w.start[1] + uy * c), (ux, uy)

    scan_by_wall = {w.wall_id: w for w in scan_walls}
    openings, added, kept, used = [], [], [], set()
    for po in plan_openings:
        host = by_id.get("f" + po.wall_id)
        if host is None:
            continue
        width = round(po.width_m * k, 4)
        offset = round(po.offset_m * k, 4)
        mid = offset + width / 2
        ux, uy = _dir(host)
        pc = (host.start[0] + ux * mid, host.start[1] + uy * mid)
        kind = SAME_KIND.get(po.type, po.type)
        match = None
        for so in scan_openings:
            if so.opening_id in used or SAME_KIND.get(so.type, so.type) != kind:
                continue
            sc, sd = center(so, scan_by_wall)
            if sc is None:
                continue
            w2, t = _host([host], sc, sd)
            if w2 is None:
                continue
            if abs(t - mid) - (so.width_m + width) / 2 <= OPENING_MATCH_M and (match is None or abs(t - mid) < match[1]):
                match = (so, abs(t - mid))
        if match:
            so = match[0]
            used.add(so.opening_id)
            openings.append(Opening(opening_id=so.opening_id, type=so.type, wall_id=host.wall_id, offset_m=offset,
                                    width_m=width, height_m=so.height_m, sill_m=so.sill_m, hinge=po.hinge, swing=po.swing,
                                    operation=po.operation))
            kept.append(so.opening_id)
        else:
            oid = "f" + po.opening_id
            openings.append(po.model_copy(update={"opening_id": oid, "wall_id": host.wall_id, "offset_m": offset, "width_m": width}))
            added.append(oid)
    for so in scan_openings:  # 도면에 없는 스캔 문·창·트인 곳
        if so.opening_id in used:
            continue
        sc, sd = center(so, scan_by_wall)
        if sc is None:
            continue
        near = window_walls if so.type == "window" else walls
        host, t = _host(near, sc, sd)
        if host is None and so.type == "window":  # 실제 방이 도면보다 짧은 곳: 창은 그쪽 도면 바깥벽에 단다
            host, t = _far_host(near, sc, sd, scan_floors, so.width_m)
        if host is None:
            continue
        L = math.dist(host.start, host.end)
        width = min(so.width_m, L)
        offset = round(min(max(t - width / 2, 0.0), L - width), 4)
        mid_s = offset + width / 2
        # 스캔에서는 드나드는 문인데 도면은 창으로 본 자리: 가장 많이 겹친 도면 창 하나를 스캔 문이 대신한다 (뚫린 곳은 막지 않는다)
        if so.type == "door":
            lap = lambda o: min(o.offset_m + o.width_m, offset + width) - max(o.offset_m, offset)
            over = [o for o in openings if o.wall_id == host.wall_id and o.type == "window" and o.opening_id in added
                    and lap(o) >= DOOR_ON_WINDOW * min(o.width_m, width)]
            if over:
                pw = max(over, key=lap)
                # 창턱 있는 창: 자리·폭은 도면, 문·높이는 스캔. 바닥까지 내려오는 큰 창(유리문): 스캔 문이 제 자리·제 폭으로
                at = {"offset_m": pw.offset_m, "width_m": pw.width_m} if pw.sill_m > SILL_OPEN_M else                      {"offset_m": offset, "width_m": round(width, 4)}
                openings[openings.index(pw)] = so.model_copy(update={"wall_id": host.wall_id, **at})
                added = [oid for oid in added if oid != pw.opening_id]
                kept.append(so.opening_id)
                continue
        # 스캔에서 바닥부터 크게 뚫린 통로(opening)는 같은 자리의 더 좁은 도면 방문을 대체해 막히지 않게 한다
        if so.type == "opening" and so.sill_m <= 0.15:
            narrow = [o.opening_id for o in openings
                      if o.wall_id == host.wall_id and width > o.width_m + 0.15
                      and abs(o.offset_m + o.width_m / 2 - mid_s) < (o.width_m + width) / 2]
            if narrow:
                openings = [o for o in openings if o.opening_id not in narrow]
                added = [oid for oid in added if oid not in narrow]
        if any(o.wall_id == host.wall_id and abs(o.offset_m + o.width_m / 2 - mid_s) < (o.width_m + width) / 2
               for o in openings):
            continue
        openings.append(so.model_copy(update={"wall_id": host.wall_id, "offset_m": offset, "width_m": round(width, 4)}))
        kept.append(so.opening_id)
    wall_map = {}
    for sw in scan_walls:
        ux, uy = _dir(sw)
        mid = ((sw.start[0] + sw.end[0]) / 2, (sw.start[1] + sw.end[1]) / 2)
        host, _ = _host(walls, mid, (ux, uy), extra=0.1)
        if host is not None:
            wall_map[sw.wall_id] = host.wall_id
    return walls, openings, added, kept, wall_map, labels, objects


BEAM_MIN_DROP_M = 0.15  # 통로 윗선이 천장에서 이만큼은 내려와 있어야 스캔이 보를 잰 것이다
BEAM_REACH_M = 0.6      # 통로 끝에서 이 안쪽의 도면 벽까지 보를 잇는다 (문·창 자리 바로잡기 MAX_SHIFT_M과 같은 거리)
BEAM_MIN_LEN_M = 0.3


def scan_beams(scan_walls, scan_openings, walls, ceiling_m: float):
    """스캔이 잰 보를 도면 집에 얹는다. 순수 계산. walls = 스캔 좌표로 옮긴 도면 벽 (합친 집의 벽).

    도면은 보를 그리지 않는다: 스캔 벽의 바닥부터 트인 통로 위에 벽이 BEAM_MIN_DROP_M 넘게 남아 있고, 그 자리에 도면 벽이 없으면
    (도면에서는 그냥 통로) 그 윗벽만 보로 남긴다. 밑면은 스캔 통로 윗선, 윗면은 천장, 두께는 스캔 벽 두께.
    길이는 도면 통로에 맞춘다: 통로 끝에서 BEAM_REACH_M 안에 있는 도면 벽(이어진 벽의 끝, 가로지르는 벽의 면)까지 늘이거나 줄이고,
    이어진 도면 벽이 있으면 그 벽과 한 줄에 놓는다. 가까운 도면 벽이 없는 끝은 스캔 자리 그대로.
    도면에 벽이 있는 자리의 통로는 그 도면 벽의 트인 곳으로 들어가 윗벽이 벽과 함께 그려지므로 보를 달지 않는다."""
    from core.models import Beam

    by = {w.wall_id: w for w in scan_walls}
    out = []
    for so in scan_openings:
        sw = by.get(so.wall_id)
        bottom = so.sill_m + so.height_m
        if sw is None or so.type != "opening" or so.sill_m > SILL_OPEN_M:
            continue
        if min(sw.scanned.height_m, ceiling_m) - bottom < BEAM_MIN_DROP_M:
            continue
        (ox, oy), (ux, uy) = sw.start, _dir(sw)
        a, b = so.offset_m, so.offset_m + so.width_m
        mid = (a + b) / 2
        along, across = [], []  # 통로 줄 위에서 도면 벽이 막는 구간: 이어진 벽 (시작, 끝, 벽), 가로지르는 벽 (앞면, 뒷면)
        for w in walls:
            wx, wy = _dir(w)
            half = (w.thickness_m or DEFAULT_THICK_M) / 2
            (t0, v0), (t1, v1) = (((p[0] - ox) * ux + (p[1] - oy) * uy, -(p[0] - ox) * uy + (p[1] - oy) * ux) for p in (w.start, w.end))
            if abs(ux * wy - uy * wx) <= SNAP_SIN * 2:
                if abs((v0 + v1) / 2) <= half + HOST_M:
                    along.append((min(t0, t1), max(t0, t1), w))
            elif min(v0, v1) - half <= 0 <= max(v0, v1) + half and abs(v1 - v0) > 1e-9:
                t = t0 + (t1 - t0) * (0 - v0) / (v1 - v0)
                across.append((t - half, t + half))
        if any(s0 <= mid <= s1 for s0, s1, _ in along):
            continue
        stops = [(s0, s1) for s0, s1, _ in along] + across
        before = max((s1 for _, s1 in stops if s1 <= mid), default=None)
        after = min((s0 for s0, _ in stops if s0 >= mid), default=None)
        if before is not None and before >= a - BEAM_REACH_M:
            a = before
        if after is not None and after <= b + BEAM_REACH_M:
            b = after
        if b - a < BEAM_MIN_LEN_M:
            continue
        p, q = (ox + ux * a, oy + uy * a), (ox + ux * b, oy + uy * b)
        for s0, s1, w in along:  # 이어진 도면 벽이 있으면 그 벽 끝에서 그 벽 방향 그대로 뻗는다 (벽과 보가 한 줄)
            if abs(s1 - a) < 1e-6 or abs(s0 - b) < 1e-6:
                wx, wy = _dir(w)
                k = 1 if wx * ux + wy * uy > 0 else -1
                near = min((w.start, w.end), key=lambda e: math.dist(e, p if abs(s1 - a) < 1e-6 else q))
                if abs(s1 - a) < 1e-6:
                    p, q = near, (near[0] + k * wx * (b - a), near[1] + k * wy * (b - a))
                else:
                    p, q = (near[0] - k * wx * (b - a), near[1] - k * wy * (b - a)), near
                break
        rnd = lambda e: (round(e[0], 4), round(e[1], 4))
        out.append(Beam(beam_id=f"b{len(out) + 1}", start=rnd(p), end=rnd(q), thickness_m=sw.thickness_m or DEFAULT_THICK_M,
                        bottom_m=round(bottom, 4), top_m=round(ceiling_m, 4)))
    return out


WALL_SNAP_KINDS = frozenset({
    "storage", "refrigerator", "stove", "oven", "dishwasher", "washer",
    "washer_dryer", "sink", "toilet", "bathtub", "tvstand", "shelf", "dresser",
})
DESKEW_SIN = math.sin(math.radians(8.0))
SCAN_BACK_M = 0.18
PLAN_BACK_MAX_M = 0.55
SHIFT_MIN_M = 0.08


def _angle_diff(a: float, b: float) -> float:
    return math.atan2(math.sin(a - b), math.cos(a - b))


def calibrate_scan_objects(objects, scan_walls, plan_walls):
    """도면 벽 구조에 맞춰 스캔 오브젝트의 미세 회전 오차·벽면 간격·옆벽 침범을 깔끔하게 보정한다."""
    if not objects or not plan_walls:
        return list(objects)
    out = []
    for o in objects:
        cx, cy, cz = o.position
        hw, hh, hd = o.bbox_m.w / 2, o.bbox_m.h / 2, o.bbox_m.d / 2
        yaw = o.yaw_rad

        # 1) 벽에 등을 댄 가구·설비의 미세 회전(0.1°~8°)을 도면 벽 각도에 맞춘다
        if o.category not in ("table", "chair"):
            wu = (math.cos(yaw), math.sin(yaw))
            bu = (math.sin(yaw), -math.cos(yaw))
            bp = (cx + bu[0] * hd, cz + bu[1] * hd)
            best_yaw = None
            for pw in plan_walls:
                pL = math.dist(pw.start, pw.end)
                if pL < 0.3 or pw.scanned.height_m < cy - hh + 0.1:
                    continue
                pu = _dir(pw)
                if abs(pu[0] * wu[1] - pu[1] * wu[0]) > DESKEW_SIN:
                    continue
                t = (bp[0] - pw.start[0]) * pu[0] + (bp[1] - pw.start[1]) * pu[1]
                if not (-0.1 <= t <= pL + 0.1):
                    continue
                dn = abs((bp[0] - pw.start[0]) * -pu[1] + (bp[1] - pw.start[1]) * pu[0])
                if dn <= 0.65 and (best_yaw is None or dn < best_yaw[0]):
                    au = pu if (pu[0] * wu[0] + pu[1] * wu[1]) >= 0 else (-pu[0], -pu[1])
                    best_yaw = (dn, math.atan2(au[1], au[0]))
            if best_yaw is not None and 0.002 < abs(_angle_diff(yaw, best_yaw[1])) <= math.radians(8.0):
                yaw = round(best_yaw[1], 4)

        wu = (math.cos(yaw), math.sin(yaw))
        fu = (-math.sin(yaw), math.cos(yaw))
        bu = (-fu[0], -fu[1])

        # 2) 스캔 벽에 붙어 있던 장·가전·설비는 그 벽이 도면에서 밀린 만큼 도면 벽 안쪽 면에 맞춘다
        if o.category in WALL_SNAP_KINDS and scan_walls:
            bp = (cx + bu[0] * hd, cz + bu[1] * hd)
            scan_gap = None
            for sw in scan_walls:
                sL = math.dist(sw.start, sw.end)
                if sL < 0.3:
                    continue
                su = _dir(sw)
                if abs(su[0] * wu[1] - su[1] * wu[0]) > DESKEW_SIN * 1.25:
                    continue
                tc = (cx - sw.start[0]) * su[0] + (cz - sw.start[1]) * su[1]
                ov = min(tc + hw, sL) - max(tc - hw, 0.0)
                if ov < 0.4 * min(o.bbox_m.w, sL):
                    continue
                g = (sw.start[0] - bp[0]) * bu[0] + (sw.start[1] - bp[1]) * bu[1]
                if abs(g) <= SCAN_BACK_M and (scan_gap is None or abs(g) < abs(scan_gap)):
                    scan_gap = g
            if scan_gap is not None:
                best_pw = None
                for pw in plan_walls:
                    pL = math.dist(pw.start, pw.end)
                    if pL < 0.3 or (cy + hh > 1.35 and pw.scanned.height_m < 1.3):
                        continue
                    pu = _dir(pw)
                    if abs(pu[0] * wu[1] - pu[1] * wu[0]) > DESKEW_SIN * 1.25:
                        continue
                    tc = (cx - pw.start[0]) * pu[0] + (cz - pw.start[1]) * pu[1]
                    ov = min(tc + hw, pL) - max(tc - hw, 0.0)
                    if ov < 0.4 * min(o.bbox_m.w, pL):
                        continue
                    dc = (pw.start[0] - cx) * bu[0] + (pw.start[1] - cz) * bu[1]
                    if dc <= -0.15:
                        continue
                    pg = dc - (pw.thickness_m or DEFAULT_THICK_M) / 2 - hd
                    moved = pg - max(0.0, scan_gap)  # 그 벽이 스캔 자리에서 옮겨 간 거리: 가구와 벽 사이 틈은 빼고 잰다
                    if abs(moved) <= PLAN_BACK_MAX_M and (best_pw is None or abs(moved) < abs(best_pw - max(0.0, scan_gap))):
                        best_pw = pg
                if best_pw is not None and o.scan_depth_m is not None:
                    # 스캔이 깊이를 못 재 벽까지 늘려 둔 장: 잰 앞면은 그 자리에 두고 등만 도면 벽 면에 댄다 (스캔 깊이보다 얕아지지는 않게)
                    grow = max(best_pw, o.scan_depth_m - 2 * hd)
                    hd += grow / 2
                    cx, cz = cx + bu[0] * grow / 2, cz + bu[1] * grow / 2
                elif best_pw is not None and abs(best_pw - max(0.0, scan_gap)) >= SHIFT_MIN_M:
                    want = max(0.0, scan_gap)  # 벽과의 틈은 스캔이 잰 그대로: 닿아 있던 것은 닿고, 떨어져 있던 것은 그만큼 떨어진다
                    shift = best_pw - want
                    cx, cz = cx + bu[0] * shift, cz + bu[1] * shift

        # 3) 도면 벽 안쪽 면이 스캔보다 안으로 들어왔거나(8cm 이상) 벽 중심선까지 파고들면 안쪽 면 밖으로 빼낸다
        for pw in plan_walls:
            pL = math.dist(pw.start, pw.end)
            if pL < 0.2 or pw.scanned.height_m <= cy - hh + 0.05:
                continue
            pu = _dir(pw)
            pn = (-pu[1], pu[0])
            tc = (cx - pw.start[0]) * pu[0] + (cz - pw.start[1]) * pu[1]
            ext_u = hw * abs(wu[0] * pu[0] + wu[1] * pu[1]) + hd * abs(fu[0] * pu[0] + fu[1] * pu[1])
            if min(tc + ext_u, pL) - max(tc - ext_u, 0.0) <= 0.05:
                continue
            dn = (cx - pw.start[0]) * pn[0] + (cz - pw.start[1]) * pn[1]
            half_t = (pw.thickness_m or DEFAULT_THICK_M) / 2
            ext_n = hw * abs(wu[0] * pn[0] + wu[1] * pn[1]) + hd * abs(fu[0] * pn[0] + fu[1] * pn[1])
            need = half_t + ext_n
            if not (0.01 < abs(dn) < need - 0.004):
                continue
            s = 1.0 if dn >= 0 else -1.0
            face_x, face_z = pw.start[0] + pn[0] * s * half_t, pw.start[1] + pn[1] * s * half_t
            inward_shift = True
            if scan_walls:
                near_sw = [abs((sw.start[0] - face_x) * pn[0] + (sw.start[1] - face_z) * pn[1])
                           for sw in scan_walls if abs(pu[0] * _dir(sw)[1] - pu[1] * _dir(sw)[0]) <= DESKEW_SIN * 1.25]
                if near_sw and min(near_sw) < SHIFT_MIN_M and abs(dn) >= ext_n:
                    inward_shift = False
            if inward_shift:
                push = (need + 0.002 - abs(dn)) * s
                cx, cz = cx + pn[0] * push, cz + pn[1] * push

        pos = (round(cx, 4), cy, round(cz, 4))
        if pos != o.position or yaw != o.yaw_rad:
            box = o.bbox_m if hd == o.bbox_m.d / 2 else o.bbox_m.model_copy(update={"d": round(2 * hd, 4)})
            out.append(o.model_copy(update={"position": pos, "yaw_rad": yaw, "bbox_m": box}))
        else:
            out.append(o)
    return out


def _scan_center(scan_walls):
    xs = [q[0] for w in scan_walls for q in (w.start, w.end)] or [0.0]
    ys = [q[1] for w in scan_walls for q in (w.start, w.end)] or [0.0]
    return (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2


def _match_scan_size(scan_walls, walls):
    """스캔 벽(안쪽 면)과 같은 자리 도면 벽의 안쪽 면이 스캔 방 가운데에서 떨어진 거리를 견줘 크기를 맞춘다"""
    cx, cy = _scan_center(scan_walls)
    ds = dp = 0.0
    for sw in scan_walls:
        if math.dist(sw.start, sw.end) < 0.5:
            continue
        ux, uy = _dir(sw)
        mid = ((sw.start[0] + sw.end[0]) / 2, (sw.start[1] + sw.end[1]) / 2)
        host, _ = _host(walls, mid, (ux, uy), extra=0.5)
        if host is None:
            continue
        hx, hy = _dir(host)
        d_scan = abs((cx - sw.start[0]) * -uy + (cy - sw.start[1]) * ux)
        d_plan = abs((cx - host.start[0]) * -hy + (cy - host.start[1]) * hx) - (host.thickness_m or DEFAULT_THICK_M) / 2
        if d_plan > 0.3:
            ds += d_scan
            dp += d_plan
    if dp <= 0:
        return walls, 1.0
    r = ds / dp
    if not (MIN_SCALE <= r <= MAX_SCALE):
        return walls, 1.0
    sc = lambda p: (round(cx + (p[0] - cx) * r, 4), round(cy + (p[1] - cy) * r, 4))  # noqa: E731
    out = []
    for w in walls:
        a, b = sc(w.start), sc(w.end)
        out.append(w.model_copy(update={"start": a, "end": b, "scanned": w.scanned.model_copy(update={"length_m": round(math.dist(a, b), 3)})}))
    return out, r
