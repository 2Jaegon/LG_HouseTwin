"""검토한 주방 가구 변경은 배치안의 일부로만 사본에 반영한다."""
from __future__ import annotations

import copy
import itertools
import json
import math

from recommender.collide import EPS_M, _corners, _object, body, penetration, sweep

from .decor import DECOR, PREFIX
from .kitchen_area import polygon_inside
from .service_area_design import inside_placement, object_placement

SCAN_FURNITURE = frozenset({"table", "chair", "sofa", "bed", "storage", "shelf", "desk", "seat",
                            "bookcase", "dresser", "cabinet", "tvstand"})
CLEARABLE_BUILT_INS = frozenset({"sink", "basecab", "island"})
FIXED_DECOR = CLEARABLE_BUILT_INS | {"hood", "islandhood"}
REVIEW_TRIES = 44
PROBE_TRIES = 12
REVIEW_OBJECT_LIMIT = 8
COMPARE_TRIES = 18
JOINT_COMPARE_TRIES = 6


def review_items(service, room, project, polygon, keep=(), *, include_built_ins=False):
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
        built_in = (o.object_id in joined or o.plan_builtin or o.scan_depth_m is not None
                    or o.lidar and (o.lidar.slot or o.lidar.counter_height_m))
        if o.object_id in locked | hidden or o.category.lower() not in SCAN_FURNITURE:
            continue
        if built_in and not include_built_ins or not built_in and o.position[1] - o.bbox_m.h / 2 > .12:
            continue
        if inside_placement(object_placement(o), polygon):
            items[o.object_id] = {"label": service._thing(room, project, o.object_id)["label"],
                                  "body": _object(o.model_dump()), "source": o, "placement": False}
    for p in placements:
        i, sku = p["placement_id"], p.get("sku") or ""
        kind = sku.removeprefix(PREFIX)
        d = DECOR.get(kind, {}) if sku.startswith(PREFIX) else {}
        built_in = bool(p.get("cab")) or kind in CLEARABLE_BUILT_INS
        movable = d.get("group") in {"furniture", "storage"} and kind not in FIXED_DECOR and not built_in
        if (i not in locked and not any(p.get(key) for key in ("on", "float", "host_of", "in_cab", "stack_on", "locked"))
                and (built_in and include_built_ins or movable and not p.get("hung") and (p.get("base_m") or 0) <= .08)
                and inside_placement(p, polygon)):
            items[i] = {"label": service._label(p) if built_in else d["label"],
                        "body": body(p), "source": p, "placement": True}
    return items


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


def _legal_destination(b, xz, obstacles, polygon):
    moved = {**b, "xz": xz}
    if not polygon_inside(_corners(moved), polygon, tol=.002) or not _unobstructed(moved, obstacles):
        return False
    # Check actual furniture-use space. Existing y-aware obstacles also include
    # surrounding walls and kept objects whose footprint is outside the zone.
    yaw = b["yaw"]
    dx, dz = math.cos(yaw), math.sin(yaw)
    depth = .60
    front = {**moved, "xz": [xz[0] + dx * (b["d"] + depth) / 2, xz[1] + dz * (b["d"] + depth) / 2],
             "d": depth, "w": max(.30, min(b["w"], .90)), "y0": 0, "y1": .9}
    return polygon_inside(_corners(front), polygon, tol=.002) and _unobstructed(front, obstacles)


def apply_review(service, room, project, spec):
    """Apply review changes to an already isolated project copy, or report an invalid change."""
    areas = spec.get("area") or []
    if not areas:
        return room, "가구를 검토할 주방 영역을 다시 선택해 주세요"
    poly = areas[0]
    scene = project["scene_state"]
    keep = spec.get("keep_objects") or ()
    movable = review_items(service, room, project, poly, keep)
    selected = list(spec.get("clear_objects") or ())
    extra = list(spec.get("furniture_hide") or ())
    clears = selected + extra
    moves = spec.get("furniture_moves") or []
    ids = clears + [m["object_id"] for m in moves]
    if not ids:
        return room, None
    items = review_items(service, room, project, poly, keep, include_built_ins=True) if selected else movable
    if (len(set(ids)) != len(ids) or any(i not in items for i in selected)
            or any(i not in movable for i in extra) or any(m["object_id"] not in movable for m in moves)):
        return room, "현재 주방에서 이동하거나 치울 가구를 다시 선택해 주세요"
    scan_hide = [i for i in clears if not items[i]["placement"]]
    placed_hide = {i for i in clears if items[i]["placement"]}
    if scan_hide:
        service._hidden(project).extend(scan_hide)
    if placed_hide:
        detached = [p for p in scene["placements"]
                    if p["placement_id"] in placed_hide and (p.get("cab") or {}).get("run")]
        for placement in detached:
            service._run_detach(project, placement)
        scene["placements"] = [p for p in scene["placements"] if p["placement_id"] not in placed_hide]
        if detached:
            scene["cab_runs"] = [run for run in service._runs(project) if any(run["rows"].values())]
            service._asm_refresh(room, project)
    if not moves:
        return room, None
    entries = list(_entry_areas(room, scene))
    for m in moves:
        i, xz = m["object_id"], m["center_xz"]
        item = items[i]
        b = item["body"]
        offset = 0 if item["placement"] else math.pi / 2
        pose_yaw = m.get("yaw_rad")
        yaw = b["yaw"] if pose_yaw is None else pose_yaw + offset
        target = {**b, "yaw": yaw}
        obstacles = [o for o in service._obstacles(room, project, [i]) if o["id"] != i]
        if not _legal_destination(target, xz, obstacles, poly) or not _unobstructed({**target, "xz": xz}, entries):
            return room, f"{item['label']}: 주방 영역·통로·사용 공간을 확보할 수 없는 자리예요"
        delta = [xz[j] - b["xz"][j] for j in range(2)]
        turned = abs(math.remainder(yaw - b["yaw"], math.tau)) >= .001
        # A turned object's full swept area depends on the order of translating
        # and turning. Require an unobstructed center corridor and verify the
        # full final footprint. The plan flags turning space for a site check.
        width = min(b["w"], b["d"])
        moving_body = {**b, "w": width, "d": width} if turned else b
        if sweep([moving_body], delta, obstacles, floors=[poly])["hit"]:
            return room, f"{item['label']}: 옮기는 길에 벽이나 다른 가구가 있어요"
        if item["placement"]:
            item["source"].update(center_xz=list(xz), yaw_rad=yaw, wall_id=None)
        else:
            poses = scene.setdefault("object_poses", {})
            poses[i] = {**(poses.get(i) or {}), "center_xz": list(xz), "yaw_rad": yaw - offset}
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
        if not _legal_destination(item["body"], move["center_xz"], obstacles, poly):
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


def _placements_for(body, polygon, obstacles, access, entries):
    for yaw in (body["yaw"], math.remainder(body["yaw"] + math.pi / 2, math.tau),
                math.remainder(body["yaw"] - math.pi / 2, math.tau)):
        rotated = {**body, "yaw": yaw}
        for center in _destinations(rotated, polygon):
            placed = {**rotated, "xz": center}
            if _legal_destination(rotated, center, obstacles, polygon) and _unobstructed(placed, access + entries):
                yield (center, yaw)


def _candidate_access(service, room, candidate):
    obstacles = service._obstacles(room, candidate["q"], [])
    access = []
    for p in service._candidate_placements(candidate["q"], candidate["spec"]):
        if not p.get("size_m") or (p.get("base_m") or 0) >= 1.4:
            continue
        b = body(p)
        if b["d"] < .25:
            continue
        x, z = b["xz"]
        step = b["d"] / 2 + .52
        access.append({**b, "xz": [x + math.cos(b["yaw"]) * step, z + math.sin(b["yaw"]) * step],
                       "d": 1.04, "y0": 0, "y1": 1.9})
    return obstacles, access


def _spaced_destinations(positions, polygon):
    # Sample distinct parts of the zone before spending the budget on adjacent grid cells.
    lower = [min(p[i] for p in polygon) for i in (0, 1)]
    spans = [max(p[i] for p in polygon) - lower[i] for i in (0, 1)]
    groups = {}
    for center, yaw in positions:
        cell = tuple(min(2, int(3 * (center[i] - lower[i]) / max(spans[i], .01))) for i in (0, 1))
        groups.setdefault((cell, yaw), (center, yaw))
    return list(groups.values())


def _move_spec(ident, center, collision_yaw, items):
    offset = 0 if items[ident]["placement"] else math.pi / 2
    return {"object_id": ident, "center_xz": list(center),
            "yaw_rad": math.remainder(collision_yaw - offset, math.tau)}


def compare_rearrangements(service, room, project, bases, items, try_candidate):
    """Compare independently validated fixed and moved layouts, without hiding furniture."""
    if not items:
        return None
    entries = list(_entry_areas(room, project["scene_state"]))
    queues = []
    joint_queues = []
    review_bases = bases[:3]
    if len(review_bases) == 3:
        from recommender.kitchen_layout_patterns import uses_cooktop_first

        # 한 작업 순서의 변형이 검토 자리를 모두 차지해도 다른 순서를 한 번 비교한다.
        first_order = uses_cooktop_first(review_bases[0]["spec"])
        if all(uses_cooktop_first(base["spec"]) == first_order for base in review_bases[1:]):
            alternate = next((base for base in bases[3:] if uses_cooktop_first(base["spec"]) != first_order), None)
            if alternate is not None:
                review_bases[-1] = alternate
    for index, base in enumerate(review_bases):
        spec = base["spec"]
        polygon = spec["area"][0]
        preview = try_candidate(spec)
        if not preview:
            continue
        obstacles, access = _candidate_access(service, room, preview)
        eligible = [ident for ident in items if ident not in (spec.get("clear_objects") or ())]
        eligible = eligible[:REVIEW_OBJECT_LIMIT]
        independent = []
        for ident in eligible:
            item = items[ident]
            options = _placements_for(item["body"], polygon, [o for o in obstacles if o["id"] != ident], access, entries)
            # Try finishing at a wall-side or far-side position as well as short moves.
            destinations = _spaced_destinations(options, polygon)
            if destinations:
                independent.append(ident)
                queues.append(iter([(ident, spec, center, yaw) for center, yaw in destinations]))
        if index == 0 and len(eligible) > 1:
            groups = [eligible]
            if len(eligible) > 2 and len(independent) > 1:
                # A large group may include furniture that has no viable new spot.
                largest = sorted(independent, key=lambda ident: items[ident]["body"]["w"] * items[ident]["body"]["d"],
                                 reverse=True)
                groups.append(largest[:2])
            for group in groups:
                options = {}
                _queue_moves(service, room, project, items, polygon, spec, preview, group, options)
                joint_queues.append(iter(sorted(options.values(), key=lambda entry: entry[0])))
    best = None
    best_rank = min(c["assessment"]["rank_key"] for c in bases)
    singles = ({**spec, "furniture_moves": [_move_spec(ident, center, yaw, items)]}
               for row in itertools.zip_longest(*queues) for ident, spec, center, yaw in filter(None, row))
    joint = (spec for row in itertools.zip_longest(*joint_queues) for _, spec in filter(None, row))
    for spec in itertools.chain(itertools.islice(singles, COMPARE_TRIES), itertools.islice(joint, JOINT_COMPARE_TRIES)):
        result = try_candidate(spec)
        if result and result["res"]["assessment"]["rank_key"] < best_rank:
            best = result
            best_rank = result["res"]["assessment"]["rank_key"]
    return best


def review_search(service, room, project, template, apps, walls, failed, try_candidate):
    """Find a complete plan first on an unobstructed copy, then verify targeted moves/hides."""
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
    islands = sorted((sp for sp, _ in failed if sp.get("island")),
                     key=lambda sp: (sum(len(w["roles"]) for w in sp["walls"]),
                                     sp.get("island_shape") != "rectangle",
                                     math.prod(sp.get("island_size_mm") or (0, 0))))
    island_groups = {}
    for sp in islands:
        key = tuple(w["wall_id"] for w in sp["walls"]), sp.get("island_function")
        island_groups.setdefault(key, []).append({**sp, "furniture_hide": eligible})
    # Try different functions and walls before another size or an identical wall-only run.
    island_probes = (sp for row in itertools.zip_longest(*island_groups.values()) for sp in row if sp is not None)
    wall_probes = itertools.chain(service._essential_specs(room, project, hidden_template, apps, walls),
                                  ({**sp, "furniture_hide": eligible} for sp, _ in failed if not sp.get("island")))
    probes = (sp for row in itertools.zip_longest(island_probes, wall_probes) for sp in row if sp is not None)
    attempts = 0
    best_hide = None
    reached_limit = capped
    move_options = {}
    seen = set()
    for probe_no, probe in enumerate(probes):
        if probe_no == PROBE_TRIES or attempts >= REVIEW_TRIES // 2:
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
        base = {k: v for k, v in probe.items() if k != "furniture_hide"}
        layout_key = json.dumps(base, sort_keys=True)
        removed, hide = eligible, vacant
        # Restore furniture outside the planned work space first. The already
        # validated full layout remains available if a smaller set cannot fit.
        for ident in sorted(eligible, key=lambda i: not _unobstructed(all_items[i]["body"], spaces)):
            group = tuple(i for i in removed if i != ident)
            key = layout_key, group
            if key in seen:
                continue
            if attempts >= REVIEW_TRIES // 2:
                reached_limit = True
                break
            seen.add(key)
            attempts += 1
            narrower, _ = try_candidate({**base, "furniture_hide": list(group)})
            if narrower:
                removed, hide = group, narrower
        if not removed:
            return hide, best_hide, reached_limit
        if not best_hide or len(removed) < len(best_hide["spec"]["furniture_hide"]):
            best_hide = hide
        _queue_moves(service, room, project, all_items, poly, base, hide, removed, move_options)

    # Try distinct furniture destinations before repeating the same position in
    # nearly identical cabinet runs. Keep both translated and rotated options.
    destinations = {}
    for rank, spec in sorted(move_options.values(), key=lambda row: row[0]):
        destinations.setdefault(rank[2], []).append(spec)
    straight, turned = [], []
    for pairing, specs in destinations.items():
        bucket = turned if any(yaw != all_items[i]["body"]["yaw"] for i, _, yaw in pairing) else straight
        bucket.append(iter(specs[:2]))
    order = [probe for row in itertools.zip_longest(straight, turned) for probe in row if probe is not None]
    probes = (spec for row in itertools.zip_longest(*order) for spec in row if spec is not None)
    for spec in probes:
        if attempts >= REVIEW_TRIES:
            reached_limit = True
            break
        attempts += 1
        got, _ = try_candidate(spec)
        if got:
            return got, best_hide, reached_limit
    return None, best_hide, reached_limit


def _queue_moves(service, room, project, items, polygon, base, hide, group, queue):
    # Use the verified layout and sample destinations with this group removed.
    # The complete candidate still rechecks every move, including its path and final clearance.
    obstacles, access = _candidate_access(service, room, hide)
    obstacles = [body for body in obstacles if body["id"] not in group]
    entries = list(_entry_areas(room, project["scene_state"]))
    options = []
    for i in group:
        b = items[i]["body"]
        possibilities = list(_placements_for(b, polygon, obstacles, access, entries))
        straight = [p for p in possibilities if p[1] == b["yaw"]][:10]
        turns = _spaced_destinations((p for p in possibilities if p[1] != b["yaw"]), polygon)[:8]
        options.append(straight + turns)
    beam = [(0., ())]
    for i, positions in zip(group, options):
        current = items[i]["body"]
        beam = sorted(
            (distance + math.dist(current["xz"], p) + (yaw != current["yaw"]) * .20,
             (*pairing, (i, p, yaw)))
            for distance, pairing in beam
            for p, yaw in positions
            if _unobstructed({**current, "xz": p, "yaw": yaw}, [{**items[j]["body"], "xz": q, "yaw": angle}
                                                                     for j, q, angle in pairing])
        )[:18]
    layout_key = json.dumps(base, sort_keys=True)
    for distance, pairing in beam:
        rank = len(group), distance, pairing
        moves = [_move_spec(i, p, yaw, items) for i, p, yaw in pairing]
        queue[layout_key, pairing] = (rank, {**base, "furniture_moves": moves})
