"""검토한 주방 가구 변경은 배치안의 일부로만 사본에 반영한다."""
from __future__ import annotations

import copy
import itertools
import math

from recommender.collide import EPS_M, _corners, _object, body, penetration, sweep

from .decor import DECOR, PREFIX
from .kitchen_area import polygon_inside
from .service_area_design import inside_placement, object_placement

SCAN_FURNITURE = frozenset({"table", "chair", "sofa", "bed", "storage", "shelf", "desk", "seat",
                            "bookcase", "dresser", "cabinet", "tvstand"})
FIXED_DECOR = frozenset({"sink", "basecab", "island", "hood", "islandhood"})
REVIEW_TRIES = 36
PROBE_TRIES = 12
REVIEW_OBJECT_LIMIT = 8
# 같은 방향을 먼저 본다: 90° 돌린 자리는 이만큼 더 멀리 옮긴 것으로 친다.
TURN_COST_M = .75
TABLE_KINDS = frozenset({"table", "desk"})


def _turns(b):
    return (0.,) if abs(b["w"] - b["d"]) < .05 else (0., math.pi / 2)


def _turn_of(source_yaw, yaw):
    """요청한 방향이 원래 방향에서 몇 도 돌린 것인지. 0·90·180°만 허용한다 (그 밖은 None)."""
    turn = math.remainder(yaw - source_yaw, 2 * math.pi)
    if abs(abs(turn) - math.pi) < 1e-6:
        return math.pi
    return next((t for t in (0., math.pi / 2, -math.pi / 2) if abs(turn - t) < 1e-6), None)


def _source_yaw(item):
    return item["source"]["yaw_rad"] if item["placement"] else item["source"].yaw_rad


def _both_sides(item):
    """식탁·책상은 양쪽 긴 면에 앉을 자리가 있어야 한다 (벽에 붙여 몰아넣지 않는다)."""
    if item["placement"]:
        return any(k in (item["source"].get("sku") or "") for k in TABLE_KINDS)
    return item["source"].category.lower() in TABLE_KINDS


def review_items(service, room, project, polygon, keep=()):
    scene = project["scene_state"]
    locked = set(scene.get("locked") or ()) | set(keep)
    hidden = set(scene.get("hidden_objects") or ())
    owned = (scene.get("home") or {}).get("owned") or []
    for entry in owned:
        if entry.get("keep") or entry.get("locked"):
            locked.update(entry[k] for k in ("object_id", "placement_id") if entry.get(k))
    placements = scene["placements"]
    attached = {p[key] for p in placements for key in ("in_cab", "on", "host_of", "stack_on")
                if isinstance(p.get(key), str)}
    locked.update(attached)
    joined = {i for group in room.joined_groups for i in group.object_ids}
    items = {}
    for o in room.objects:
        if (o.object_id in locked | hidden | joined or o.category.lower() not in SCAN_FURNITURE
                or o.plan_builtin or o.scan_depth_m is not None or o.lidar and (o.lidar.slot or o.lidar.counter_height_m)
                or o.position[1] - o.bbox_m.h / 2 > .12):
            continue
        if inside_placement(object_placement(o), polygon):
            items[o.object_id] = {"label": service._thing(room, project, o.object_id)["label"],
                                  "body": _object(o.model_dump()), "source": o, "placement": False}
    for p in placements:
        i, sku = p["placement_id"], p.get("sku") or ""
        kind = sku.removeprefix(PREFIX)
        d = DECOR.get(kind, {}) if sku.startswith(PREFIX) else {}
        if (i not in locked and d.get("group") in {"furniture", "storage"} and kind not in FIXED_DECOR
                and not any(p.get(key) for key in ("cab", "on", "hung", "float", "host_of", "in_cab", "stack_on", "zone_id"))
                and (p.get("base_m") or 0) <= .08 and inside_placement(p, polygon)):
            items[i] = {"label": d["label"], "body": body(p), "source": p, "placement": True}
    return items


def furniture_items(service, room, project, polygon, keep=()):
    """이번 주방 재배치에서 옮길 수 있는 일반 가구와 '현재 자리 유지' 여부 (화면의 가구별 선택)."""
    keep = set(keep)
    return [{"id": i, "label": item["label"], "keep": i in keep}
            for i, item in sorted(review_items(service, room, project, polygon).items())]


def _entry_areas(room, scene):
    walls = {w.wall_id: w for w in room.walls}
    for o in room.openings:
        if (o.opening_id in (scene.get("hidden_openings") or []) or
                (o.type == "window" and getattr(o, "sill_m", 1) > .1) or o.wall_id not in walls):
            continue
        wall = walls[o.wall_id]
        dx, dz = (wall.end[j] - wall.start[j] for j in range(2))
        length = math.hypot(dx, dz)
        if length < .01:
            continue
        t = (o.offset_m + o.width_m / 2) / length
        mid = wall.start[0] + t * dx, wall.start[1] + t * dz
        # Both faces are protected for inward routes and leaf travel.
        yield {"xz": mid, "yaw": math.atan2(dz, dx) + math.pi / 2, "w": o.width_m + .10,
               "d": 2 * max(.90, o.width_m), "y0": 0, "y1": 2.2}


def _unobstructed(box, obstacles):
    return all(penetration(box, other)[0] <= EPS_M for other in obstacles)


def _legal_destination(b, xz, obstacles, polygon, both_sides=False):
    moved = {**b, "xz": xz}
    if not polygon_inside(_corners(moved), polygon, tol=.002) or not _unobstructed(moved, obstacles):
        return False
    # Check actual furniture-use space. Existing y-aware obstacles also include
    # surrounding walls and kept objects whose footprint is outside the zone.
    yaw = b["yaw"]
    dx, dz = math.cos(yaw), math.sin(yaw)
    depth = .60
    for side in ((1, -1) if both_sides else (1,)):
        front = {**moved, "xz": [xz[0] + side * dx * (b["d"] + depth) / 2, xz[1] + side * dz * (b["d"] + depth) / 2],
                 "d": depth, "w": max(.30, min(b["w"], .90)), "y0": 0, "y1": .9}
        if not (polygon_inside(_corners(front), polygon, tol=.002) and _unobstructed(front, obstacles)):
            return False
    return True


def _path_clear(b, turned, xz, obstacles, polygon):
    """원래 방향으로 돌릴 자리까지 밀고, 그 자리에서 돌린 뒤, 돌린 채로 새 자리까지 민다.
    돌릴 자리는 출발점·도착점·중간점과 두 꺾임점 중 벽·가구에 닿지 않는 첫 곳. 돌리지 않으면 한 번에 민다."""
    x0, z0 = b["xz"]
    if turned["yaw"] == b["yaw"]:
        return not sweep([b], [xz[0] - x0, xz[1] - z0], obstacles, floors=[polygon])["hit"]
    for p in ((x0, z0), ((x0 + xz[0]) / 2, (z0 + xz[1]) / 2), (x0, xz[1]), (xz[0], z0), tuple(xz)):
        if sweep([b], [p[0] - x0, p[1] - z0], obstacles, floors=[polygon])["hit"]:
            continue
        here = {**turned, "xz": list(p)}
        if not polygon_inside(_corners(here), polygon, tol=.002) or not _unobstructed(here, obstacles):
            continue
        if not sweep([here], [xz[0] - p[0], xz[1] - p[1]], obstacles, floors=[polygon])["hit"]:
            return True
    return False


def apply_review(service, room, project, spec):
    """Apply review changes to an already isolated project copy, or report an invalid change."""
    areas = spec.get("area") or []
    if not areas:
        return room, "가구를 검토할 주방 영역을 다시 선택해 주세요"
    poly = areas[0]
    scene = project["scene_state"]
    items = review_items(service, room, project, poly, spec.get("keep_objects") or ())
    clears = list(spec.get("clear_objects") or ()) + list(spec.get("furniture_hide") or ())
    moves = spec.get("furniture_moves") or []
    ids = clears + [m["object_id"] for m in moves]
    if len(set(ids)) != len(ids) or any(i not in items for i in ids):
        return room, "현재 영역에서 이동하거나 치울 수 있는 일반 가구를 다시 선택해 주세요"
    if not ids:
        return room, None
    scan_hide = [i for i in clears if not items[i]["placement"]]
    placed_hide = {i for i in clears if items[i]["placement"]}
    if scan_hide:
        service._hidden(project).extend(scan_hide)
    if placed_hide:
        scene["placements"] = [p for p in scene["placements"] if p["placement_id"] not in placed_hide]
    if not moves:
        return room, None
    entries = list(_entry_areas(room, scene))
    for m in moves:
        i, xz = m["object_id"], m["center_xz"]
        item = items[i]
        b = item["body"]
        yaw = m.get("yaw_rad")
        yaw = _source_yaw(item) if yaw is None else yaw
        turn = _turn_of(_source_yaw(item), yaw)
        if turn is None:
            return room, f"{item['label']}: 가구 방향은 원래 방향이나 90°씩 돌린 방향만 쓸 수 있어요"
        turned = {**b, "yaw": b["yaw"] + turn}
        obstacles = [o for o in service._obstacles(room, project, [i]) if o["id"] != i]
        if (not _legal_destination(turned, xz, obstacles, poly, _both_sides(item))
                or not _unobstructed({**turned, "xz": xz}, entries)):
            return room, f"{item['label']}: 주방 영역·통로·사용 공간을 확보할 수 없는 자리예요"
        if not _path_clear(b, turned, xz, obstacles, poly):
            return room, f"{item['label']}: 옮기는 길에 벽이나 다른 가구가 있어요"
        if item["placement"]:
            item["source"].update(center_xz=list(xz), yaw_rad=yaw, wall_id=None)
        else:
            poses = scene.setdefault("object_poses", {})
            poses[i] = {**(poses.get(i) or {}), "center_xz": list(xz), "yaw_rad": yaw}
            room = room.model_copy(update={"objects": [
                o.posed(poses[i]) if o.object_id == i else o for o in room.objects]})
    return room, None


def posed_review_room(room, project, spec):
    poses = project["scene_state"].get("object_poses") or {}
    ids = {m["object_id"] for m in spec.get("furniture_moves") or ()}
    return room.model_copy(update={"objects": [
        o.posed(poses.get(o.object_id)) if o.object_id in ids else o for o in room.objects]})


def placed_review_issue(service, room, project, spec):
    """Cabinet fill or a finish projection cannot take the relocated furniture's usable space."""
    poly = spec["area"][0]
    items = review_items(service, room, project, poly, spec.get("keep_objects") or ())
    for move in spec["furniture_moves"]:
        i = move["object_id"]
        item = items.get(i)
        if not item:
            return "옮긴 가구의 배치 위치를 다시 확인해 주세요"
        obstacles = [o for o in service._obstacles(room, project, [i]) if o["id"] != i]
        # 적용된 사본에서는 이미 새 방향이다 (apply_review가 돌려 놓았다).
        if not _legal_destination(item["body"], move["center_xz"], obstacles, poly, _both_sides(item)):
            return f"{item['label']}: 새 장과 함께 사용할 공간을 확보할 수 없어요"
    return None


def _destinations(b, polygon):
    """Draw deterministic candidate centers, in order of displacement."""
    x, z = b["xz"]
    lo = [min(p[i] for p in polygon) for i in range(2)]
    hi = [max(p[i] for p in polygon) for i in range(2)]
    corners = _corners(b)
    margins = [max(abs(c[i] - b["xz"][i]) for c in corners) + .07 for i in range(2)]

    def axis(i, origin):
        a, c = lo[i] + margins[i], hi[i] - margins[i]
        if a > c:
            return []
        n = min(15, math.ceil((c - a) / .25))
        return sorted({round(a + (c - a) * j / max(n, 1), 3) for j in range(n + 1)} |
                      ({origin} if a <= origin <= c else set()))

    positions = itertools.product(axis(0, x), axis(1, z))
    return sorted((point for point in positions if math.dist(point, (x, z)) >= .10),
                  key=lambda point: (math.dist(point, (x, z)), point))


def review_search(service, room, project, template, apps, walls, failed, try_candidate, tries=REVIEW_TRIES):
    """Find a complete plan first on an unobstructed copy, then verify targeted moves/hides.
    tries: 시도 한도. 이미 완성안이 있을 때 더 나은 배치를 찾는 탐색은 더 적게 쓴다."""
    areas = template["area"]
    poly = areas[0]
    all_items = review_items(service, room, project, poly, template.get("keep_objects") or ())
    selected = set(template.get("clear_objects") or ())
    eligible = sorted(set(all_items) - selected)
    if not eligible:
        return None, None, False
    # Objects close to usable walls are more likely to block the base units;
    # an independent cap keeps the fallback responsive in crowded kitchens.
    segments = [w for w in room.walls if w.wall_id in walls]

    def wall_distance(i):
        x, z = all_items[i]["body"]["xz"]
        distances = []
        for w in segments:
            a, b = w.start, w.end
            dx, dz = b[0] - a[0], b[1] - a[1]
            t = min(1, max(0, ((x - a[0]) * dx + (z - a[1]) * dz) / max(dx * dx + dz * dz, .0001)))
            distances.append(math.dist((x, z), (a[0] + t * dx, a[1] + t * dz)))
        return min(distances, default=0), i

    eligible = sorted(eligible, key=wall_distance)
    capped = len(eligible) > REVIEW_OBJECT_LIMIT
    eligible = eligible[:REVIEW_OBJECT_LIMIT]
    hidden_template = {**template, "furniture_hide": eligible}
    probes = itertools.chain(service._essential_specs(room, project, hidden_template, apps, walls),
                             ({**sp, "furniture_hide": eligible} for sp, _ in failed))
    attempts = 0
    best_hide = None
    reached_limit = capped
    move_options = {}
    seen = set()
    for probe_no, probe in enumerate(probes):
        if probe_no == PROBE_TRIES or attempts >= tries // 2:
            reached_limit = True
            break
        attempts += 1
        vacant, _ = try_candidate(probe)
        if not vacant:
            continue
        placed = service._candidate_placements(vacant["q"], vacant["spec"])
        spaces = []
        for p in placed:
            if (p.get("base_m") or 0) < 1.4 and p.get("size_m"):
                cab = body(p)
                spaces.append({**cab, "w": cab["w"] + .5, "d": cab["d"] + 1.8})
        blocked = [i for i in eligible if not _unobstructed(all_items[i]["body"], spaces)] or eligible
        base = {k: v for k, v in probe.items() if k != "furniture_hide"}
        groups = itertools.chain(((i,) for i in blocked), itertools.combinations(blocked, 2), (tuple(blocked),))
        for group in groups:
            key = repr(base["walls"]), group
            if key in seen:
                continue
            if attempts >= tries // 2:
                reached_limit = True
                break
            seen.add(key)
            attempts += 1
            hide, _ = try_candidate({**base, "furniture_hide": list(group)})
            if not hide:
                continue
            if not best_hide or len(group) < len(best_hide["spec"]["furniture_hide"]):
                best_hide = hide
            _queue_moves(service, room, project, all_items, poly, base, hide, group, move_options)
            break

    # A one-item move always precedes two-item moves. Within the same count
    # use the shortest total displacement across the shortlisted layouts.
    for _rank, spec in sorted(move_options.values(), key=lambda row: row[0]):
        if attempts >= tries:
            reached_limit = True
            break
        attempts += 1
        got, _ = try_candidate(spec)
        if got:
            return got, best_hide, reached_limit
    return None, best_hide, reached_limit


def _queue_moves(service, room, project, items, polygon, base, hide, group, queue):
    # Use the verified hide candidate's geometry for inexpensive pruning,
    # including the working aisle on the run-facing side of each new unit.
    obstacles = service._obstacles(room, hide["q"], [])
    access = []
    for p in service._candidate_placements(hide["q"], hide["spec"]):
        if not p.get("size_m") or (p.get("base_m") or 0) >= 1.4:
            continue
        b = body(p)
        if b["d"] < .25:
            continue
        x, z = b["xz"]
        step = b["d"] / 2 + .52
        access.append({**b, "xz": [x + math.cos(b["yaw"]) * step, z + math.sin(b["yaw"]) * step],
                       "d": 1.04, "y0": 0, "y1": 1.9})
    entries = list(_entry_areas(room, project["scene_state"]))
    options = []
    for i in group:
        b = items[i]["body"]
        possibilities = []
        for turn in _turns(b):
            turned = {**b, "yaw": b["yaw"] + turn}
            possibilities += [(p, turn) for p in _destinations(turned, polygon)
                              if _legal_destination(turned, p, obstacles, polygon, _both_sides(items[i]))
                              and _unobstructed({**turned, "xz": p}, access + entries)][:10]
        possibilities.sort(key=lambda row: (math.dist(b["xz"], row[0]) + TURN_COST_M * bool(row[1]), row))
        options.append(possibilities[:10])

    def placed(j, q, turn):
        return {**items[j]["body"], "xz": q, "yaw": items[j]["body"]["yaw"] + turn}

    beam = [(0., ())]
    for i, positions in zip(group, options):
        current = items[i]["body"]
        beam = sorted(
            (distance + math.dist(current["xz"], p) + TURN_COST_M * bool(turn), (*pairing, (i, p, turn)))
            for distance, pairing in beam
            for p, turn in positions
            if _unobstructed(placed(i, p, turn), [placed(j, q, t) for j, q, t in pairing])
        )[:18]
    for distance, pairing in beam:
        rank = len(group), distance, pairing
        moves = [{"object_id": i, "center_xz": list(p),
                  **({"yaw_rad": round(math.remainder(_source_yaw(items[i]) + turn, 2 * math.pi), 6)} if turn else {})}
                 for i, p, turn in pairing]
        queue[repr(base["walls"]), pairing] = (rank, {**base, "furniture_moves": moves})
