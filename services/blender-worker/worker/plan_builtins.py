"""붙박이장 기호·글자·외곽을 한 객체로 잇는다. 벽이나 개구부를 만들거나 옮기지 않는다."""
from __future__ import annotations

import hashlib
import json
import math

from core.models import BBox, PlanBuiltinMetadata, PlanBuiltinReview, RoomObject

LABEL = "붙박이장"
DEFAULT_CEILING_M, LOW_HEIGHT_M = 2.4, 0.9  # 높이가 없을 때만 쓰고 estimated_fields에 기록
TOL_M = 0.005


def is_builtin_label(text: str) -> bool:
    return "".join(text.split()) == LABEL


def pixel_outline(img, outline, front, walls, mm_per_px, *, snap=None):
    """명시된 후보 근처에서 유일한 닫힌 직선 윤곽을 검증한다. 새 기호 분류나 벽 변경은 하지 않는다."""
    from itertools import product

    import numpy as np

    from worker.plan_doors import _hits, ink_mask
    from worker.plan_pixels import PxWall, _components, _long_runs

    if len(outline) != 4 or len(front) != 2 or mm_per_px <= 0:
        return None
    if not all(math.isfinite(v) for point in outline + front for v in point):
        return None
    xs, ys = [p[0] for p in outline], [p[1] for p in outline]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    width, depth = x1 - x0, y1 - y0
    if min(width, depth) < 4 or any(min(abs(x - x0), abs(x - x1)) > 2 or
                                  min(abs(y - y0), abs(y - y1)) > 2 for x, y in outline):
        return None
    edges = [[(x0, y0), (x1, y0)], [(x1, y0), (x1, y1)],
             [(x1, y1), (x0, y1)], [(x0, y1), (x0, y0)]]
    distance = lambda edge: min(sum(math.dist(a, b) for a, b in zip(front, order)) for order in (edge, edge[::-1]))
    front_index = min(range(4), key=lambda i: distance(edges[i]))
    if distance(edges[front_index]) > 4:
        return None
    radius = min(250 / mm_per_px, max(width, depth) * .15)
    left, top = max(0, math.floor(x0 - radius - 3)), max(0, math.floor(y0 - radius - 3))
    right, bottom = min(img.width, math.ceil(x1 + radius + 4)), min(img.height, math.ceil(y1 + radius + 4))
    if right <= left or bottom <= top:
        return None
    # 색 있는 전면선도 선 근거다. 기존 ink/run 계산을 밝기 그림에 적용한다.
    ink = ink_mask(img.convert("L"))
    local = ink[top:bottom, left:right]
    lines = []
    for horiz, mask, length in ((True, local, width), (False, local.T, depth)):
        for r0, r1, c0, c1 in _components(_long_runs(mask, max(4, int(length * .6)))):
            if r1 - r0 + 1 > 4:
                continue  # 벽 띠 가운데를 장의 외곽으로 사용하지 않는다.
            lines.append(PxWall(horiz, (r0 + r1) / 2 + (top if horiz else left),
                                c0 + (left if horiz else top), c1 - 1 + (left if horiz else top), r1 - r0 + 1))
    # 벽에 맞닿은 뒤/옆면은 이미 검출된 벽의 실내 면을 사용한다.
    for wall in walls:
        center = (y0 + y1) / 2 if wall.horiz else (x0 + x1) / 2
        face = wall.pos + (1 if center > wall.pos else -1) * wall.thick / 2
        lines.append(PxWall(wall.horiz, face, wall.a, wall.b, 1))

    def positions(horiz, expected):
        values = set()
        axis = "y" if horiz else "x"
        for line in lines:
            if line.horiz == horiz and abs(line.pos - expected) <= radius:
                values.add(round(snap(axis, line.pos) if snap else line.pos, 4))
        return sorted(values)

    choices = [positions(False, x0), positions(False, x1), positions(True, y0), positions(True, y1)]
    if any(not c or len(c) > 12 for c in choices):
        return None
    matches = []
    for a, b, c, d in product(*choices):
        if not (.7 * width <= b - a <= 1.3 * width and .6 * depth <= d - c <= 1.4 * depth):
            continue
        poly = [(a, c), (b, c), (b, d), (a, d)]
        candidate_edges = list(zip(poly, poly[1:] + poly[:1]))
        if any(_hits(ink, np.linspace(p[0], q[0], max(8, math.ceil(math.dist(p, q)))),
                     np.linspace(p[1], q[1], max(8, math.ceil(math.dist(p, q))))).mean() < .95
               for p, q in candidate_edges):
            continue
        # 서로 다른 닫힌 외곽이 있으면 어느 것을 뜻하는지 추가 확인해야 한다.
        if not any(max(math.dist(p, q) for p, q in zip(poly, old)) <= 1.5 for old in matches):
            matches.append(poly)
    if len(matches) != 1:
        return None
    poly = matches[0]
    edge = [poly[front_index], poly[(front_index + 1) % 4]]
    if math.dist(front[0], edge[1]) < math.dist(front[0], edge[0]):
        edge.reverse()
    return poly, edge


def _key(points, front=()) -> str:
    """원점 보정한 형상을 mm로 정렬한다. 목록 순서·문선 방향·객체 번호는 ID에 들어가지 않는다."""
    value = [sorted({(round(x * 1000), round(y * 1000)) for x, y in points}),
             sorted({(round(x * 1000), round(y * 1000)) for x, y in front})]
    return "pb_" + hashlib.sha256(json.dumps(value, separators=(",", ":")).encode()).hexdigest()[:16]


def _corners(ob):
    x, _, z = ob.position
    u = (math.cos(ob.yaw_rad), math.sin(ob.yaw_rad))
    v = (-u[1], u[0])  # 정면
    w, d = ob.bbox_m.w / 2, ob.bbox_m.d / 2
    points = [(x + a * w * u[0] + b * d * v[0], z + a * w * u[1] + b * d * v[1])
              for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    return points, points[2:]


def _inside(point, ob):
    x, z = point[0] - ob.position[0], point[1] - ob.position[2]
    c, s = math.cos(ob.yaw_rad), math.sin(ob.yaw_rad)
    return abs(x * c + z * s) <= ob.bbox_m.w / 2 + TOL_M and abs(-x * s + z * c) <= ob.bbox_m.d / 2 + TOL_M


def _overlap(a, b, tolerance=TOL_M):
    """두 볼록 사각형의 실제 겹침. 벽 면에 맞닿는 것은 충돌이 아니다."""
    for poly in (a, b):
        for p, q in zip(poly, poly[1:] + poly[:1]):
            dx, dy = q[0] - p[0], q[1] - p[1]
            length = math.hypot(dx, dy)
            if not length:
                continue
            nx, ny = -dy / length, dx / length
            aa, bb = [x * nx + y * ny for x, y in a], [x * nx + y * ny for x, y in b]
            if min(max(aa), max(bb)) - max(min(aa), min(bb)) <= tolerance:
                return False
    return True


def _strip(a, b, half):
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = math.hypot(dx, dy) or 1
    nx, ny = -dy / length * half, dx / length * half
    return [(a[0] + nx, a[1] + ny), (b[0] + nx, b[1] + ny),
            (b[0] - nx, b[1] - ny), (a[0] - nx, a[1] - ny)]


def _rectangle(points, front):
    if len(points) == 5 and points[0] == points[-1]:
        points = points[:-1]
    if len(points) != 4 or len(front) != 2 or len(set(points)) != 4:
        return None
    if not all(math.isfinite(v) for p in points + front for v in p):
        return None
    cx, cy = (sum(p[a] for p in points) / 4 for a in (0, 1))
    poly = sorted(points, key=lambda p: math.atan2(p[1] - cy, p[0] - cx))
    edges = list(zip(poly, poly[1:] + poly[:1]))
    lengths = [math.dist(a, b) for a, b in edges]
    if min(lengths) < 0.15 or max(lengths) > 12:
        return None
    if any(abs(lengths[i] - lengths[(i + 2) % 4]) > TOL_M for i in (0, 1)):
        return None
    for i, (a, b) in enumerate(edges):
        c = poly[(i + 2) % 4]
        if abs((b[0] - a[0]) * (c[0] - b[0]) + (b[1] - a[1]) * (c[1] - b[1])) > TOL_M * max(lengths):
            return None
    edge = next(((a, b) for a, b in edges if min(math.dist(a, front[0]) + math.dist(b, front[1]),
                                                               math.dist(a, front[1]) + math.dist(b, front[0])) <= 0.05), None)
    if edge is None:
        return None
    a, b = edge
    width = math.dist(a, b)
    fx, fy = (a[0] + b[0]) / 2 - cx, (a[1] + b[1]) / 2 - cy
    depth = 2 * math.hypot(fx, fy)
    if not 0.15 <= depth <= 1.5:
        return None  # 깊은 방/통로를 장으로 채우지 않는다
    return poly, [a, b], (cx, cy), width, depth, math.atan2(-fx, fy)


def _height(candidate, ceiling):
    explicit = candidate.height_mm
    height = explicit / 1000 if explicit is not None else min(LOW_HEIGHT_M, ceiling) if candidate.low else ceiling
    if not math.isfinite(height) or not 0.3 <= height <= ceiling + TOL_M or (candidate.low and height > 1.2):
        return None
    return height


def _local_ceiling(poly, room):
    """장에 닿는 벽의 실측 높이를 우선한다. 낮은 단차·겹치는 보는 높은 방의 최대값으로 덮지 않는다."""
    heights, nearby = [], []
    for w in room.walls:
        measured = w.measured.height_m if w.measured else None
        h = measured if measured is not None else w.scanned.height_m
        if not math.isfinite(h) or h <= 0:
            continue
        heights.append(h)
        if _overlap(poly, _strip(w.start, w.end, (w.thickness_m or 0.1) / 2 + 0.15)):
            nearby.append(h)
    result = min(nearby or heights, default=DEFAULT_CEILING_M)
    for beam in room.beams or []:
        if _overlap(poly, _strip(beam.start, beam.end, beam.thickness_m / 2)):
            result = min(result, beam.bottom_m)
    return result


def _door_sectors(a, b, op):
    """도면의 경첩·열림 쪽으로 문짝이 지나가는 면. 방향이 없으면 양쪽 가능성을 확인한다."""
    if op.operation == "sliding":
        return []
    width = math.dist(a, b)
    if width <= 0:
        return []
    u = ((b[0] - a[0]) / width, (b[1] - a[1]) / width)
    normal = (-u[1], u[0])
    sides = [1] if op.swing == "left" else [-1] if op.swing == "right" else [1, -1]
    hinges = [(a, u)] if op.hinge == "start" else [(b, (-u[0], -u[1]))] if op.hinge == "end" else [(a, u), (b, (-u[0], -u[1]))]
    radius = width / 2 if op.hinge == "both" else width
    return [[point] + [(point[0] + radius * (math.cos(i * math.pi / 24) * closed[0] + math.sin(i * math.pi / 24) * side * normal[0]),
                       point[1] + radius * (math.cos(i * math.pi / 24) * closed[1] + math.sin(i * math.pi / 24) * side * normal[1]))
                      for i in range(13)] for point, closed in hinges for side in sides]


def _blocked(poly, room, height):
    walls = {w.wall_id: w for w in room.walls}
    for w in room.walls:
        if _overlap(poly, _strip(w.start, w.end, (w.thickness_m or 0.1) / 2)):
            return "도면 외곽이 벽과 겹쳐요. 붙박이장 위치와 치수를 확인해 주세요"
    for op in room.openings:
        if op.closet or op.wall_id not in walls:
            continue
        w = walls[op.wall_id]
        length = math.dist(w.start, w.end) or 1
        u = ((w.end[0] - w.start[0]) / length, (w.end[1] - w.start[1]) / length)
        a, b = [(w.start[0] + u[0] * t, w.start[1] + u[1] * t) for t in (op.offset_m, op.offset_m + op.width_m)]
        if op.type == "window":
            if height > op.sill_m + TOL_M and _overlap(poly, _strip(a, b, 0.6)):
                return "붙박이장이 창 앞을 가릴 수 있어요. 창 높이와 장 위치를 확인해 주세요"
            continue
        # 사람이 지나는 문·트임 앞 600 mm (기존 FitConfig.passage_mm 기본값과 같음).
        if _overlap(poly, _strip(a, b, max(0.6, (w.thickness_m or 0.1) / 2))):
            return "문이나 통로 앞과 겹칠 수 있어요. 붙박이장 위치를 확인해 주세요"
        if op.type == "door" and any(_overlap(poly, swept) for swept in _door_sectors(a, b, op)):
            return "문을 여는 범위와 겹칠 수 있어요. 붙박이장 위치와 문 방향을 확인해 주세요"
    from worker.rooms import _inside, find_rooms
    cells, _ = find_rooms(room.walls)
    if cells and not all(any(_inside(p, c["polygon"]) for c in cells) for p in poly):
        return "집 안쪽에서 붙박이장 외곽을 확인해 주세요"
    return None


def attach_builtins(room, plan, x0, y0, leaves):
    """신규 도면 생성만 호출한다. 저장된 집 로딩에는 호출하지 않는다."""
    from worker.plan_room import PlanBuiltinCandidate

    objects, reviews = [], []
    legacy_fronts = {}
    # 집 축척이 치수로 정해져도 장 자체 폭·깊이는 그린 외곽의 환산값이지 실측값이 아니다.
    inferred_scale = ["width", "depth", *(["position"] if plan.scale_from != "dimensions" else [])]
    wall_map = {w.wall_id: w for w in room.walls}
    for ob in room.objects:
        if ob.category != "storage" or not ob.object_id.startswith("cl"):
            objects.append(ob)
            continue
        poly, front = _corners(ob)
        mid = tuple(sum(p[a] for p in front) / 2 for a in (0, 1))
        opening = None
        for op in room.openings:
            if not op.closet or op.wall_id not in wall_map:
                continue
            w = wall_map[op.wall_id]
            length = math.dist(w.start, w.end) or 1
            t = op.offset_m + op.width_m / 2
            at = tuple(w.start[a] + (w.end[a] - w.start[a]) * t / length for a in (0, 1))
            if math.dist(mid, at) <= (w.thickness_m or 0.1) / 2 + 0.02:
                opening = op
                break
        n = leaves.get(opening.opening_id) if opening else None
        source_id = _key(poly, front)
        height = _local_ceiling(poly, room)
        metadata = PlanBuiltinMetadata(source_id=source_id, door_count=max(1, n or 1),
            evidence=["door_symbol", "outline", "frontline", "wall_faces"],
            estimated_fields=[*inferred_scale, "height", *([] if n else ["door_count"])])
        objects.append(ob.model_copy(update={"object_id": "cl_" + source_id[3:], "plan_builtin": metadata,
            "bbox_m": ob.bbox_m.model_copy(update={"h": round(height, 3)}),
            "position": (ob.position[0], round(height / 2, 4), ob.position[2])}))
        if opening:
            legacy_fronts[source_id] = opening.opening_id

    def review(source_id, message):
        if not any(r.source_id == source_id for r in reviews):
            reviews.append(PlanBuiltinReview(source_id=source_id, message=message))

    for symbol in plan.symbols:
        if symbol.kind != "closet":
            continue
        at = ((symbol.x1 + symbol.x2 - 2 * x0) / 2000, (symbol.y1 + symbol.y2 - 2 * y0) / 2000)
        if not any(o.plan_builtin and _inside(at, o) for o in objects):
            points = [((x - x0) / 1000, (y - y0) / 1000)
                      for x, y in ((symbol.x1, symbol.y1), (symbol.x2, symbol.y1),
                                   (symbol.x2, symbol.y2), (symbol.x1, symbol.y2))]
            review(_key(points), "붙박이장 기호의 문 전면선을 확인할 수 없어요. 위치와 치수를 확인해 주세요")

    candidates = list(plan.builtins)
    for sp in plan.spaces:
        if any(is_builtin_label(n) for n in sp.names):
            candidates.append(PlanBuiltinCandidate(anchor_mm=(sp.x_mm, sp.y_mm)))
    for c in candidates:
        if not is_builtin_label(c.label):
            continue
        local = lambda p: ((p[0] - x0) / 1000, (p[1] - y0) / 1000)
        points, front = [local(p) for p in c.outline_mm], [local(p) for p in c.frontline_mm]
        anchors = points or front
        anchor = local(c.anchor_mm) if c.anchor_mm else tuple(sum(p[a] for p in anchors) / len(anchors) for a in (0, 1)) if anchors else None
        finite = [p for p in points if all(math.isfinite(v) for v in p)]
        source_id = _key(finite or ([anchor] if anchor and all(math.isfinite(v) for v in anchor) else []),
                         [p for p in front if all(math.isfinite(v) for v in p)])
        existing = next((o for o in objects if o.plan_builtin and anchor and _inside(anchor, o)), None)
        if existing is not None:
            ep, ef = _corners(existing)
            points, front = points or ep, front or ef  # 이미 확인한 기호 외곽·전면선을 글자 근거와 연결
        geometry = _rectangle(points, front)
        if geometry is None:
            review(source_id, "붙박이장 글자는 있지만 외곽과 문 전면선을 확정할 수 없어요. 위치와 치수를 확인해 주세요")
            continue
        poly, front, (cx, cy), width, depth, yaw = geometry
        source_id = _key(poly, front)
        keep_height = existing is not None and c.height_mm is None and not c.low and "height" not in existing.plan_builtin.estimated_fields
        height = existing.bbox_m.h if keep_height else _height(c, _local_ceiling(poly, room))
        if height is None or (c.door_count is not None and not 1 <= c.door_count <= 64):
            review(source_id, "붙박이장 높이 또는 문짝 수가 다른 근거와 맞지 않아요. 확인해 주세요")
            continue
        if existing is not None:
            ep, ef = _corners(existing)
            same = all(min(math.dist(p, q) for q in ep) <= 0.05 for p in poly)
            same = same and all(min(math.dist(p, q) for q in ef) <= 0.05 for p in front)
            if not same:
                review(source_id, "붙박이장 외곽·전면선 근거가 서로 달라요. 확인해 주세요")
                continue
            source_id = existing.plan_builtin.source_id
            if c.door_count is not None and "door_count" not in existing.plan_builtin.estimated_fields and c.door_count != existing.plan_builtin.door_count:
                review(source_id, "붙박이장 문짝 수 근거가 서로 달라요. 도면을 확인해 주세요")
                continue
        if existing is None:
            if message := _blocked(poly, room, height):
                review(source_id, message)
                continue
            if any(_overlap(poly, _corners(o)[0]) for o in objects):
                review(source_id, "다른 가구나 붙박이장과 겹쳐요. 도면의 외곽을 확인해 주세요")
                continue
        n = c.door_count or (existing.plan_builtin.door_count if existing else 1)
        estimated = [*inferred_scale, *(["height"] if c.height_mm is None and not keep_height else []),
                     *(["door_count"] if c.door_count is None and (existing is None or "door_count" in existing.plan_builtin.estimated_fields) else [])]
        evidence = sorted({"text", "outline", "frontline", "scaled_outline", *c.evidence, *(["height_dimension"] if c.height_mm is not None else []),
                           *(["low_cabinet_text"] if c.low else []), *(existing.plan_builtin.evidence if existing else [])})
        meta = PlanBuiltinMetadata(source_id=source_id, door_count=n, evidence=evidence, estimated_fields=estimated)
        ob = RoomObject(object_id="cl_" + source_id[3:], category="storage", bbox_m=BBox(w=round(width, 3), h=round(height, 3), d=round(depth, 3)),
                        position=(round(cx, 3), round(height / 2, 4), round(cy, 3)), yaw_rad=round(yaw, 4), plan_builtin=meta)
        if existing is None:
            objects.append(ob)
        else:
            objects[objects.index(existing)] = ob
    # 기존 픽셀 기호가 만든 가상 장 전면만 맞춘다. 실제 벽·일반 문·창은 건드리지 않는다.
    front_heights = {legacy_fronts[o.plan_builtin.source_id]: o.bbox_m.h for o in objects
                     if o.plan_builtin and o.plan_builtin.source_id in legacy_fronts}
    openings = [o.model_copy(update={"height_m": front_heights[o.opening_id]})
                if o.closet and o.opening_id in front_heights else o for o in room.openings]
    return room.model_copy(update={"objects": objects, "openings": openings, "plan_builtin_reviews": reviews})
