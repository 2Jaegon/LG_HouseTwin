"""Translate a model-authored kitchen program into the normal install-checked geometry."""
from __future__ import annotations

from collections import Counter
import copy
import math


WALL_COUNTS = {"straight": 1, "island": 1, "galley": 2, "l": 2, "u": 3}
ISLAND_ROLES = {
    "storage": (),
    "cooktop": ("cooktop",),
    "sink": ("sink", "dishwasher"),
    "mixed": ("sink", "dishwasher", "cooktop"),
}
ISLAND_SHAPES = {"rectangle", "waterfall", "l_return"}
ISLAND_ALIGNMENTS = {"parallel", "perpendicular"}
PHOTO_LAYOUT_FEATURES = {"shape": 4, "sink": 2, "cooktop": 2, "wall_order": 1, "island_order": 1, "island_direction": 1}
PHOTO_FINISH_FEATURES = {"base_front_id": 1, "base_top_id": 1, "island_front_id": 1, "island_top_id": 1}
ISLAND_ORDERS = {"sink_then_cooktop", "cooktop_then_sink"}


def reference_features(spec):
    island = spec.get("island_function")
    island_roles = ISLAND_ROLES.get(island, ())
    wall_roles = {role for w in spec["walls"] for role in w["roles"]}
    order = next((w["base_order"] for w in spec["walls"]
                  if {"sink", "cooktop"} <= set(w.get("base_order") or ())), None)
    return {
        "shape": spec["layout"],
        **{role: "island" if role in island_roles else "wall" if role in wall_roles else None
           for role in ("sink", "cooktop")},
        "wall_order": ("sink_then_cooktop" if order.index("sink") < order.index("cooktop") else "cooktop_then_sink")
        if order else None,
        "island_direction": spec.get("island_alignment"),
        "island_order": (spec.get("island_order") or "sink_then_cooktop") if island == "mixed" else None,
        **{key: spec.get(key) for key in PHOTO_FINISH_FEATURES
           if island or not key.startswith("island_")},
    }


def reference_match(target, spec):
    actual = reference_features(spec)
    weights = PHOTO_LAYOUT_FEATURES | PHOTO_FINISH_FEATURES
    keys = weights.keys() & target.keys()
    matches = [key for key in weights if key in keys and target[key] == actual.get(key)]
    weight = sum(weights[key] for key in keys)
    return {"source": "kitchen_vision", "matched": len(matches), "observed": len(keys), "fields": matches,
            "score": round(sum(weights[key] for key in matches) / weight, 4) if weight else 0}


def mixed_island_proposals(walls, polygon, center, *, program, wall_width_mm, wall_roles,
                           profile_id, order, direction, shape):
    """Fit the photo's island program to measured wall runs and the room outline."""
    from recommender.pose import rect
    from .kitchen_area import polygon_inside

    width, depth = program["w"], program["d"]
    if max(width, depth) > 4200:
        return
    runs = []
    for wall in walls:
        length = math.dist(wall["start_xz"], wall["end_xz"])
        if not length:
            continue
        along = [(b - a) / length for a, b in zip(wall["start_xz"], wall["end_xz"])]
        # Keep an anchor wall even when all working roles are on the island.
        usable = wall["free_runs_mm"]["tall"] if wall_roles else wall["ranges_mm"]
        for index, (start, end) in enumerate(wall["ranges_mm"]):
            for lo, hi in usable:
                lo, hi = max(lo, start), min(hi, end)
                if hi - lo >= max(300, wall_width_mm):
                    runs.append((wall, along, index, start, end, lo, hi))
    runs.sort(key=lambda run: run[6] - run[5], reverse=True)
    alignments = ("perpendicular", "parallel") if direction == "perpendicular" else ("parallel", "perpendicular")
    # Start centered, then move toward available floor on either side of either axis.
    for along_m, inward_m, end_first in (
        (0, 0, False), (0, 0, True), (0, .35, False), (0, -.35, False),
        (.35, 0, False), (-.35, 0, False), (.35, 0, True), (-.35, 0, True),
        (0, .7, False), (0, -.7, False),
    ):
        for alignment in alignments:
            for wall, along, index, start, end, lo, hi in runs:
                inward = wall["inward_xz"]
                at = [round(c + along_m * r + inward_m * v, 4) for c, r, v in zip(center, along, inward)]
                axis = along if alignment == "parallel" else inward
                yaw = math.atan2(axis[0], -axis[1])
                if not polygon_inside(rect(at, yaw, width / 1000, depth / 1000), polygon):
                    continue
                margin = min(150, (hi - lo - wall_width_mm) / 3)
                first = max(lo + margin, hi - margin - wall_width_mm) if end_first and wall_roles else lo + margin
                yield {"layout": "island", "profile_id": profile_id, "island_function": "mixed",
                       "island_shape": shape, "island_order": order, "island_alignment": alignment,
                       "island_size_mm": [width, depth], "island_center_m": at,
                       "walls": [{"wall_id": wall["wall_id"], "range_index": index, "roles": wall_roles,
                                  "inset_start_mm": round(first - start, 1),
                                  "inset_end_mm": round(end - hi + margin, 1)}]}


def l_counter_gap(scene, walls):
    """Nearest distance between rendered worktops on the two perpendicular runs."""
    from recommender.geometry import distance_to_boundary
    from recommender.pose import overlaps
    from .kitchen_area import foot

    groups = {}
    for run in (scene.get("kitchen_assembly") or {}).get("runs", ()):
        wid = run["wall_id"]
        if wid in walls:
            groups.setdefault(wid, []).extend(c["box"] for c in (run.get("finishes") or {}).get("countertops", ())
                                          if c.get("box"))
    if groups.keys() != walls or len(groups) != 2:
        return None
    first, second = groups.values()
    gaps = []
    for a in first:
        for b in second:
            if abs(math.cos(a.get("yaw_rad", 0) - b.get("yaw_rad", 0))) > .3:
                continue
            ap, bp = foot(a), foot(b)
            if overlaps(ap, bp):
                return 0.
            gaps.append(min(*(distance_to_boundary(p, bp) for p in ap),
                            *(distance_to_boundary(p, ap) for p in bp)))
    return min(gaps, default=None)


def normalize_layout_label(proposal):
    """Use authored geometry when its layout label contradicts the number of wall runs."""
    if len(proposal["walls"]) != 1 or proposal["layout"] == "island":
        return proposal
    island = all(proposal.get(key) is not None for key in (
        "island_function", "island_center_m", "island_size_mm", "island_shape", "island_alignment"
    ))
    return {**proposal, "layout": "island" if island else "straight"}


def _pair(value, *, minimum=None, maximum=None):
    return isinstance(value, (list, tuple)) and len(value) == 2 and all(
        isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
        and (minimum is None or v >= minimum) and (maximum is None or v <= maximum)
        for v in value
    )


def _missing_roles(layout, walls, function, required_roles):
    required = Counter(required_roles)
    active = Counter(role for w in walls for role in w["roles"])
    if layout == "island":
        if function not in ISLAND_ROLES or function in ("cooktop", "mixed") and "cooktop" not in required:
            return True
        active.update(role for role in ISLAND_ROLES[function] if role in required)
    return active != required


def authored_spec(proposal, *, required_roles, wall_options, base_spec):
    """Reduce untrusted model output to wall assignments and bounded 3D design intent."""
    layout = proposal["layout"]
    runs = proposal["walls"]
    if layout not in WALL_COUNTS or len(runs) != WALL_COUNTS[layout]:
        raise ValueError("배치 형태에 맞는 벽 개수를 정해 주세요")
    if len({w["wall_id"] for w in runs}) != len(runs):
        raise ValueError("한 벽은 한 번만 사용해 주세요")
    island_function = proposal.get("island_function")
    if _missing_roles(layout, runs, island_function, required_roles):
        raise ValueError("싱크와 선택한 가전의 각 기능을 정확히 한 번씩 벽 또는 아일랜드에 배치해 주세요")

    options = {w["wall_id"]: w for w in wall_options}
    walls = []
    for run in runs:
        wall_id = run["wall_id"]
        option = options.get(wall_id)
        if option is None or not option["ranges_mm"]:
            raise ValueError(f"{wall_id} 벽은 선택한 주방의 사용 구간에 없어요")
        roles = list(run["roles"])
        if "tall" in roles[1:-1]:
            raise ValueError(f"{wall_id} 벽의 냉장고 키큰장은 작업 줄의 한쪽 끝에 배치해 주세요")
        ranges = option["ranges_mm"]
        index = run.get("base_run_index")
        if index is not None:
            ranges = option.get("free_runs_mm", {}).get("base", ())
        else:
            index = run.get("range_index")
        if index is not None and (type(index) is not int or not 0 <= index < len(ranges)):
            raise ValueError(f"{wall_id} 벽에서 선택한 구간이 없어요")
        start, end = max(ranges, key=lambda span: span[1] - span[0]) if index is None else ranges[index]
        insets = [run.get("inset_start_mm") or 0, run.get("inset_end_mm") or 0]
        if not _pair(insets, minimum=0, maximum=end - start) or sum(insets) >= end - start:
            raise ValueError(f"{wall_id} 벽의 양쪽 여백을 실제 사용 구간 안에서 정해 주세요")
        span = [round(start + insets[0], 1), round(end - insets[1], 1)]
        if span[0] >= span[1]:
            raise ValueError(f"{wall_id} 벽에 실제 장을 놓을 구간이 필요해요")
        walls.append({"wall_id": wall_id, "roles": roles, "span_mm": span,
                      "reserve": {"l": span[0], "r": round(option["length_mm"] - span[1], 1)},
                      "tall_side": "r" if roles and roles[-1] == "tall" and len(roles) > 1 else "l",
                      "base_order": [role for role in roles if role != "tall"]})

    spec = {**base_spec, "layout": layout, "walls": walls, "movement_priority": "advisory",
            "composition": {"lower": "mixed", "upper": "glass_mixed", "pantry": "off",
                            "display_tall": "off", "hood_style": "hidden",
                            **(base_spec.get("composition") or {})}}
    if layout == "island":
        shape = proposal.get("island_shape")
        alignment = proposal.get("island_alignment")
        center = proposal.get("island_center_m")
        size = proposal.get("island_size_mm")
        if shape not in ISLAND_SHAPES or alignment not in ISLAND_ALIGNMENTS or not _pair(center):
            raise ValueError("아일랜드 형태와 방향, 실제 주방 바닥 XZ 좌표의 중심을 정해 주세요")
        if not _pair(size, minimum=600, maximum=4200):
            raise ValueError("아일랜드 너비와 깊이를 600~4200 mm 안에서 정해 주세요")
        spec.update(island=True, island_function=island_function, island_shape=shape, island_alignment=alignment,
                    island_center_m=list(center), island_size_mm=list(size))
        if island_function == "mixed" and proposal.get("island_order") in ISLAND_ORDERS:
            spec["island_order"] = proposal["island_order"]
    return spec


def authored_problem(service, room, project, spec, apps):
    """Revalidate model-specific fields on both first preview and later replay."""
    walls = spec["walls"]
    if not (spec.get("movement_priority") or spec.get("island_center_m") is not None
            or spec.get("island_alignment") or spec.get("island_order")
            or any(w.get("base_order") is not None for w in walls)):
        return None
    layout = spec["layout"]
    selected = service._selected_kitchen_zone(project, spec.get("zone_id")) if spec.get("zone_id") else None
    valid = (
        spec.get("movement_priority") == "advisory" and spec.get("scope") == "kitchen" and spec.get("furniture_review")
        and selected and spec.get("conditions_revision") and WALL_COUNTS.get(layout) == len(walls)
        and len({w["wall_id"] for w in walls}) == len(walls)
        and not any(spec.get(key) for key in ("appliance_first", "appliance_only", "peninsula", "island_seating"))
        and spec.get("dining_mode") in (None, "none")
        and not _missing_roles(layout, walls, spec.get("island_function"), service._roles(apps, sink=True))
    )
    if valid:
        options = {row["wall_id"]: row for row in service._planning_wall_options(room, project, selected)}
        for wall in walls:
            span = wall.get("span_mm")
            roles = wall["roles"]
            option = options.get(wall["wall_id"])
            reserve = wall.get("reserve") or {}
            tall_side = "r" if roles and roles[-1] == "tall" and len(roles) > 1 else "l"
            if ("tall" in roles[1:-1] or wall.get("tall_side") != tall_side
                    or wall.get("base_order") != [role for role in roles if role != "tall"]
                    or not option or not _pair(span, minimum=0) or not any(
                        lo - .2 <= span[0] < span[1] <= hi + .2 for lo, hi in option["ranges_mm"]
                    ) or reserve != {"l": span[0], "r": round(option["length_mm"] - span[1], 1)}):
                valid = False
                break
    if valid and layout == "island":
        island_order = spec.get("island_order")
        valid = (spec.get("island") and spec.get("island_shape") in ISLAND_SHAPES
                 and spec.get("island_alignment") in ISLAND_ALIGNMENTS and _pair(spec.get("island_center_m"))
                 and _pair(spec.get("island_size_mm"), minimum=600, maximum=4200)
                 and (island_order is None or spec.get("island_function") == "mixed" and island_order in ISLAND_ORDERS))
    elif valid:
        valid = not (spec.get("island") or spec.get("island_center_m") is not None
                     or spec.get("island_alignment") or spec.get("island_order"))
    if not valid:
        return {"code": "authored_geometry", "level": "no", "label": "AI 배치의 벽·가전 기능·아일랜드 위치를 다시 확인해 주세요"}
    return None


def authored_issues(service, room, project, spec, apps):
    """Run the same layout, installation and finish validation used when a user applies it."""
    bad, res, q, _, actual = service._candidate_scene(room, project, spec, apps)
    return bad, res, q, actual


def align_fridge_door(proposal, issues, apps):
    """Recess the authored cabinet run by a small measured sweep correction."""
    fridges = apps.get("fridges") or ()
    if len(fridges) != 1:
        return None
    runs = proposal["walls"]
    tall = next((index for index, wall in enumerate(runs) if "tall" in wall["roles"]), None)
    if tall is None:
        return None
    tall_right = len(runs[tall]["roles"]) > 1 and runs[tall]["roles"][-1] == "tall"
    side = "right" if tall_right else "left"
    hits = [issue for issue in issues if issue.get("code") == "appliance_motion_wall"
            and issue.get("sku") == fridges[0]["sku"]]
    if not hits or any(hit.get("direction") != side or not hit.get("trial_shift_mm") for hit in hits):
        return None
    shift = max(hit["trial_shift_mm"] for hit in hits) + 5
    if not 0 < shift <= 100:
        return None
    adjusted = copy.deepcopy(proposal)
    inset = "inset_end_mm" if tall_right else "inset_start_mm"
    adjusted["walls"][tall][inset] += shift
    return adjusted


def inset_collision_at_run_end(proposal, spec, result):
    """Try a small end trim only for modules flagged against a wall at the end of one run."""
    if len(spec["walls"]) != 1 or not result:
        return None
    left, right = spec["walls"][0]["span_mm"]
    wall_hits = [issue["s_mm"] for report in result.get("reports", ()) for issue in report.get("issues", ())
                 if issue.get("code") == "hits_wall" and issue.get("level") == "no" and "s_mm" in issue]
    if not wall_hits or any(min(abs(start - left), abs(start - right)) > 1200 for start in wall_hits):
        return None
    adjusted = copy.deepcopy(proposal)
    sides = {"inset_start_mm" if abs(start - left) < abs(start - right) else "inset_end_mm" for start in wall_hits}
    for side in sides:
        adjusted["walls"][0][side] = (adjusted["walls"][0].get(side) or 0) + 50
    return adjusted


def increase_island_work_clearance(proposal, issues, result, wall_options, apps):
    """Try the measured obstruction deficit with the normal door and installation checks intact."""
    if proposal["layout"] != "island" or proposal["island_alignment"] != "parallel" or not result:
        return None
    island = result.get("island") or {}
    island_ids = set(island.get("placement_ids") or [island.get("placement_id")]) - {None}
    island_dishwasher = (apps.get("dishwasher") or {}).get("sku") if island.get("function") in ("sink", "mixed") else None
    gaps = [i for i in issues if i.get("code") == "appliance_work_space" and i.get("short_mm")
            and (i.get("obstacle_id") in island_ids
                 or island_dishwasher and i.get("sku") == island_dishwasher and i.get("obstacle_kind") == "cabinet")]
    if not gaps:
        return None
    shift = max(i["short_mm"] for i in gaps) + 25
    if shift > 160:
        return None
    wall = next(w for w in wall_options if w["wall_id"] == proposal["walls"][0]["wall_id"])
    return {**proposal, "island_center_m": [
        round(x + axis * shift / 1000, 4) for x, axis in zip(proposal["island_center_m"], wall["inward_xz"])
    ]}
