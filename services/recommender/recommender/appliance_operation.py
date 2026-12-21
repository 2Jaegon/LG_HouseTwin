"""가전이 열린 상태에서 작업 자리와 앞 통로를 제품 좌표로 검사한다."""
from __future__ import annotations

import math

from sim.flow import FlowConfig

from .collide import PASS_H_M
from .gaps import _clip
from .geometry import dot, sub

EPS = 1e-7
LANE_STEP_M = .10


def _union(intervals):
    merged = []
    for lo, hi in sorted(intervals):
        if hi < lo - EPS:
            continue
        if merged and lo <= merged[-1][1] + EPS:
            merged[-1] = merged[-1][0], max(hi, merged[-1][1])
        else:
            merged.append((lo, hi))
    return merged


def _intersect(a, b):
    return _union((max(l1, l2), min(h1, h2)) for l1, h1 in a for l2, h2 in b)


def _vertical_section(floors, x):
    lines = []
    for floor in floors:
        cross = []
        for a, b in zip(floor, floor[1:] + floor[:1]):
            if (a[0] <= x < b[0]) or (b[0] <= x < a[0]):
                cross.append(a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0]))
        levels = sorted(cross)
        lines.extend(zip(levels[::2], levels[1::2]))
    return _union(lines)


def _floor_section(floors, lo, hi, front):
    cuts = sorted({lo, hi, *(x for floor in floors for x, _ in floor if lo < x < hi)})
    free = [(-math.inf, math.inf)]
    for a, b in zip(cuts, cuts[1:]):
        edge = min(EPS, (b - a) / 3)
        for x in (a + edge, (a + b) / 2, b - edge):
            free = _intersect(free, _vertical_section(floors, x))
            if not free:
                return front
    return max((end for start, end in free if start - .001 <= front <= end + EPS), default=front)


def _projection(polygons, lo, hi):
    for polygon in polygons:
        clipped = _clip(polygon, 0, lo, hi)
        if len(clipped) >= 3:
            values = [v for _, v in clipped]
            yield min(values), max(values)


def _lane(floors, solids, x0, x1, radius, front):
    lo, hi = x0 - radius, x1 + radius
    end = _floor_section(floors, lo, hi, front)
    within_floor = end > front + EPS
    before = [(a, b, solid) for solid, poly in solids for a, b in _projection([poly], lo, hi)]
    start = front
    stopper = None
    for initial, final in _union((a,b) for a,b,_ in before):
        if final <= start + EPS:
            continue
        if initial < front - EPS:
            # 제품과 같은 열의 장 옆판·상판 앞끝부터 빈 깊이를 잰다.
            start = final
        else:
            if initial <= end + EPS:
                end = min(end, initial)
                stopper = min((solid for a, _, solid in before if abs(a-initial) <= EPS),
                              key=lambda solid: solid["id"])
            break
    if start >= end - EPS and any(a < front - EPS and b >= end - EPS and solid["kind"] == "wall"
                                 for a, b, solid in before):
        within_floor = False
    return lo, hi, min(start, end), end, stopper, within_floor


def _open_ranges(lane, opened):
    lo, hi, start, end, _, _ = lane
    occupied = _union((max(start, a), min(end, b)) for a, b in _projection(opened, lo, hi))
    clear, edge = [], start
    for a, b in occupied:
        if b - a <= EPS:
            continue
        if a > edge + EPS:
            clear.append((edge, a))
        edge = max(edge, b)
    if end > edge + EPS:
        clear.append((edge, end))
    return clear


def _crossing(lanes, opened, radius):
    """폭을 가진 사람의 옆 이동을 잇는다. 다음 구간과 같은 깊이에서 연결될 수 있어야 한다."""
    reachable = None
    bottleneck = math.inf
    stopper = None
    for lane in lanes:
        clear = _open_ranges(lane, opened)
        available = max((b - a for a, b in clear), default=0)
        if available < bottleneck:
            bottleneck, stopper = available, lane[4]
        intervals = [(a + radius, b - radius) for a, b in clear if b - a >= 2*radius - EPS]
        if reachable is None:
            reachable = intervals
        else:
            reachable = [interval for interval in intervals if _intersect([interval], reachable)]
    return bool(reachable), bottleneck if math.isfinite(bottleneck) else 0, stopper


def _work_depth(lanes, opened):
    best = 0.
    stopper = None
    for index, (lo, hi, start, end, solid, _) in enumerate(lanes):
        # 같은 자리에 열린 문이 있으면 그 끝에서 앞쪽으로 서고, 빈 반대쪽 자리도 검사한다.
        edge = max([start, *(b for a, b in _projection(opened, lo, hi) if a < end and b > start)])
        if index == 0 or end-edge > best:
            best, stopper = max(0., end-edge), solid
    return best, stopper


def _local_layout(app, floors, obstacles):
    yaw = app["yaw_rad"]
    right, front = (math.sin(yaw), -math.cos(yaw)), (math.cos(yaw), math.sin(yaw))
    center = app["center_xz"]
    width, _, depth = app["size_m"]
    # 제품에서 충분히 떨어진 물체는 앞 사용 자리나 앞 통로의 처음 빈 구간을 막지 않는다.
    near = max(width, depth) / 2 + 3.

    def local(poly):
        return [(dot(sub(p, center), right), dot(sub(p, center), front)) for p in poly]

    solids = []
    for obstacle in obstacles:
        if "poly" not in obstacle or obstacle["y0"] >= PASS_H_M or obstacle["y1"] <= 0:
            continue
        if obstacle["kind"] == "appliance" and obstacle["id"] == app["placement_id"]:
            continue
        box = obstacle.get("box")
        if box and (box[0] > center[0]+near or box[1] < center[0]-near
                    or box[2] > center[1]+near or box[3] < center[1]-near):
            continue
        polygon = local(obstacle["poly"])
        xs = [x for x, _ in polygon]
        if min(xs) > width/2+.7 or max(xs) < -width/2-.7:
            continue
        solids.append((obstacle, polygon))
    return [local(floor) for floor in floors], solids


def operation_checks(app, row, obstacles, floors, passage_mm, *, against=None, blocked_parts=(), mount_interference=()):
    """실제 완전 개방/인출 상태를 사용한다. 물리적 개폐 불가 사유는 별도 검사에서 낸다."""
    details = {"sku": app["sku"], "placement_id": app["placement_id"], "basis": "editor_open_pose_human_access"}
    if not floors or not row or not app.get("size_m") or not row["parts"] or any(not part.get("opened") for part in row["parts"]):
        return [] if against is not None else [{**details, "code": "appliance_operation_unconfirmed", "status": "check",
                       "label": f"{app['sku']} · 개방 상태와 바닥 치수를 확인해야 사용 공간을 판정할 수 있어요"}]
    width, _, depth = app["size_m"]
    work_width = FlowConfig.body_width_m
    front_offset = ((app.get("env_m") or {}).get("front") or 0) / 2
    front = depth / 2 + front_offset * 2
    base = app.get("base_m") or 0
    local_floor, solids = _local_layout(app, floors, obstacles)
    def changed(solid):
        return against is not None and solid.get("changed_by", solid["id"]) in against

    if against is not None and not any(changed(solid) for solid, _ in solids):
        return []
    steps = max(2, math.ceil(width / LANE_STEP_M))
    points = [-width/2 + width*i/steps for i in range(steps+1)]

    def lanes(polys):
        work = [_lane(local_floor, polys, x, x, work_width/2, front) for x in points]
        pass_radius = passage_mm / 2000
        cross = [_lane(local_floor, polys, a, b, pass_radius, front) for a, b in zip(points, points[1:])] if pass_radius > 0 else []
        # A floor outline can run under a side wall. Trim the outside lanes at
        # either end, while retaining any break between usable lanes.
        usable = [i for i, lane in enumerate(cross) if lane[5]]
        if usable:
            cross = cross[usable[0]:usable[-1] + 1]
        return work, cross, pass_radius

    work, cross, radius = lanes(solids)
    before = lanes([(solid, poly) for solid, poly in solids if not changed(solid)]) if against is not None else None
    checks = []

    def issue(code, title, part, need, have, obstacle):
        missing = None if have is None else max(0, round((need-have)*1000, 1))
        figures = (f" · 현재 {have*1000:.1f} / 필요 {need*1000:g} mm, {missing:g} mm 부족" if missing else
                   f" · 연결된 통로에 필요한 폭 {need*1000:g} mm")
        conditional = part["id"] in mount_interference
        state = "완전 개방 가정" if conditional else "개방 후"
        obstacle_text = f" ({obstacle['label']})" if obstacle else ""
        return {**details, "code": code, "status": "blocked", "part_id": part["id"], "part_label": part["label"], "direction": "front",
                "label": f"{app['sku']} · {part['label']} {state} {title}{obstacle_text}{figures}", "assumes_open": conditional,
                "obstacle_id": obstacle["id"] if obstacle else None, "obstacle_name": obstacle["label"] if obstacle else None,
                "obstacle_kind": obstacle["kind"] if obstacle else None,
                "have_mm": None if have is None else round(have*1000,1),
                "need_mm": round(need*1000,1), "short_mm": missing}

    for part in row["parts"]:
        if part["id"] in blocked_parts:
            continue
        opened = [[(x/1000, z/1000 + front_offset) for x, z in polygon]
                  for y0, y1, polygon in part["opened"] if base+y0/1000 < PASS_H_M and base+y1/1000 > 0]
        depth_open, work_obstacle = _work_depth(work, opened)
        if depth_open + EPS < work_width and (before is None or _work_depth(before[0], opened)[0] + EPS >= work_width):
            checks.append(issue("appliance_work_space", "앞 작업 공간 부족", part, work_width, depth_open, work_obstacle))
        if cross:
            passable, width_open, passage_obstacle = _crossing(cross, opened, radius)
            if not passable and (before is None or _crossing(before[1], opened, radius)[0]):
                need = radius*2
                checks.append(issue("appliance_open_passage", "앞 통로 부족",
                                    part, need, width_open if width_open + EPS < need else None, passage_obstacle))
    return checks
