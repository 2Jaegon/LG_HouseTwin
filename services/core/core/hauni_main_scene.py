"""Server-owned inventory and editor operations for main Hauni chat."""
from __future__ import annotations

import copy
import math

from recommender.collide import _corners, _object, body, penetration
from recommender.pose import overlaps

from .accounts import Conflict
from .decor import DECOR, PREFIX, is_decor
from .hauni_scoped_furniture import APPLIANCE_OBJECTS, DEPENDENT, attached_ids, locked_ids, validate_survivors
from .kitchen_area import in_poly
from .objhash import fnv1a, resolve, tokens
from .service_furniture_review import FIXED_DECOR, SCAN_FURNITURE, _entry_areas
from .service_home import SCAN_TO_CAT

LABELS = {"move": "이동", "rotate": "회전", "remove": "치우기"}


def _key(row):
    return row["kind"], row["id"]


def _zone(zones, center, declared=None):
    if declared:
        known = next((z for z in zones if z["zone_id"] == declared), None)
        if known:
            return known
    for zone in zones:
        if center and in_poly(tuple(center), zone["polygon_m"]):
            return zone
    return {}


def inventory(svc, pid, *, room=None, project=None):
    room = room if room is not None else svc.get_room(pid)
    project = project if project is not None else svc.get_project(pid)
    state = project["scene_state"]
    locked, attached = locked_ids(state), attached_ids(state)
    hidden = {"object": set(state.get("hidden_objects") or ()), "wall": set(state.get("hidden_walls") or ()),
              "opening": set(state.get("hidden_openings") or ())}
    hidden["opening"].update(o.opening_id for o in room.openings if o.wall_id in hidden["wall"])
    zones = svc.list_zones(pid)
    placements = {x["placement_id"]: x for x in state["placements"]}
    objects = {o.object_id: o for o in room.objects}
    owned = {o["id"]: o for o in svc._home(project)["owned"]}
    lights = {x["light_id"]: x for x in state.get("ceiling_lights") or ()}
    joined = {ident for group in room.joined_groups for ident in group.object_ids}
    groups = {g["group_id"]: g["ids"] for g in state.get("groups") or ()}
    group_members = {i for ids in groups.values() for i in ids}
    rows = []
    for raw in svc.elements(pid):
        kind, ident = _key(raw)
        placement, obj = placements.get(ident) if kind == "placement" else None, objects.get(ident) if kind == "object" else None
        visible = ident not in hidden.get(kind, ())
        editable = furniture = appliance = False
        center = declared = None
        category = kind
        if placement:
            sku = placement.get("sku") or ""
            center, declared = placement.get("center_xz"), placement.get("zone_id")
            item = DECOR.get(sku.removeprefix(PREFIX), {}) if is_decor(sku) else {}
            prod = svc._catalog_or_none(sku) if sku and not is_decor(sku) else None
            category = prod.category if prod else svc._fs_placement_cat(placement) or sku.removeprefix(PREFIX)
            appliance = prod is not None
            furniture = item.get("group") in {"furniture", "storage"}
            independent = not any(placement.get(k) for k in DEPENDENT) and not placement.get("installation_surface")
            stand_alone = prod is None or (prod.install_type == "freestanding" and svc._catalog_surface_kind(prod) is None)
            editable = bool((furniture or appliance) and stand_alone and independent and placement.get("size_m")
                            and sku.removeprefix(PREFIX) not in FIXED_DECOR and not placement.get("cab")
                            and not svc._sel_refuse(project, placement, {ident}))
        if obj is not None:
            center = obj.position[0], obj.position[2]
            appliance = obj.category in APPLIANCE_OBJECTS | SCAN_TO_CAT.keys()
            category = svc._fs_scan_cat(obj) or SCAN_TO_CAT.get(obj.category, obj.category)
            furniture = obj.category in SCAN_FURNITURE and not appliance
            editable = (furniture and not obj.plan_builtin and obj.scan_depth_m is None and
                        not (obj.lidar and (obj.lidar.slot or obj.lidar.counter_height_m)) and
                        obj.position[1] - obj.bbox_m.h / 2 <= .12 and ident not in joined)
        if kind == "owned" and (row := owned.get(ident)):
            appliance, category = True, row["category"]
            center = (row.get("place") or {}).get("center_xz")
            declared = row.get("confirmed_zone_id")
        if kind == "light" and (row := lights.get(ident)):
            center = row["center_xz"]
        if kind == "zone":
            declared = ident
            category = next((z["purpose"] for z in zones if z["zone_id"] == ident), kind)
        protected = ident in attached
        editable = bool(editable and visible and ident not in locked and not protected)
        zone = _zone(zones, center, declared)
        rows.append({**raw, "ref": f"{kind}:{ident}", "category": category,
                     "zone_id": zone.get("zone_id"), "zone_name": zone.get("name") or zone.get("purpose"),
                     "locked": ident in locked, "visible": visible, "appliance": appliance, "furniture": furniture,
                     "editable": editable, "bulk_removable": editable and furniture and ident not in group_members})
    by_key = {_key(row): row for row in rows}
    for row in rows:
        if row["kind"] == "group":
            members = [by_key.get(("placement", i), {}) for i in groups.get(row["id"], ())]
            row["locked"] = any(m.get("locked") for m in members)
            row["editable"] = bool(members and all(m.get("editable") for m in members))
    return rows


def explicit_targets(prompt, rows):
    by_key = {_key(row): row for row in rows}
    hit, miss = resolve(tokens(prompt), {k: fnv1a(f"{k[0]}:{k[1]}") for k in by_key})
    found = []
    for match in hit:
        row = by_key[match["key"]]
        if row["visible"]:
            found.append(row)
        else:
            miss[match["token"]] = "unknown"
    return found, miss


def bulk_targets(rows, zone_id=None):
    return [_key(r) for r in rows if r["bulk_removable"] and (zone_id is None or zone_id == r["zone_id"])]


def _units(svc, room, project, rows, action):
    from .service import Invalid

    groups = {g["group_id"]: g["ids"] for g in project["scene_state"].get("groups") or []}
    ids, objects = [], []
    for row in rows:
        kind, ident = _key(row)
        if row["locked"]:
            raise Invalid(f'{row["label"]}의 잠금을 먼저 확인해 주세요')
        if not row["editable"]:
            raise Invalid(f'{row["label"]}은(는) 고정 구조물이거나 다른 가구·가전과 연결돼 있어요')
        if kind == "object":
            objects.append(ident)
        elif kind == "group":
            if action == "rotate":
                raise Invalid("세트는 통째로 돌릴 수 없어요")
            ids.extend(groups[ident])
        elif kind == "placement":
            ids.append(ident)
    return svc._sel_units(room, project, list(dict.fromkeys(ids)), objects)


def _movement(svc, room, before, after, ids, objects, action, right_cm, forward_cm, turn_deg):
    from .service import Invalid

    params = (right_cm, forward_cm, turn_deg)
    if any(not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v) for v in params):
        raise Invalid("이동 거리와 회전 각도를 확인해 주세요")
    together, objs, bodies = svc._sel_members(room, before, ids, objects)
    moved = {x["placement_id"] for x in together}
    if moved != set(ids):
        raise Invalid("같이 움직이는 연결 가구나 가전이 있어 직접 편집에서 확인해 주세요")
    delta, angle = None, None
    if action == "move":
        if not 0 < math.hypot(right_cm, forward_cm) <= 1000:
            raise Invalid("대상 기준 방향과 이동 거리(최대 10m)를 확인해 주세요")
        yaw = next(x["yaw_rad"] for x in together if x["placement_id"] == ids[0]) if ids else objs[0].yaw_rad + math.pi / 2
        fx, fz = math.cos(yaw), math.sin(yaw)
        delta = ((fx * forward_cm + fz * right_cm) / 100, (fz * forward_cm - fx * right_cm) / 100)
    elif 0 < abs(turn_deg) < 360:
        angle = math.radians(turn_deg)
    else:
        raise Invalid("360도 미만의 회전 각도를 확인해 주세요")
    pivot = svc._sel_pivot(bodies)
    blocked = svc._sel_blocked(room, before, together, objs, bodies, delta=delta, angle=angle, pivot=pivot)
    if blocked:
        return blocked, []
    svc._sel_apply(after, moved, objs, delta, angle, pivot)
    poses = after["scene_state"].get("object_poses") or {}
    posed = room.model_copy(update={"objects": [o.posed(poses[o.object_id]) if o.object_id in objects else o
                                               for o in room.objects]})
    entries = list(_entry_areas(room, after))
    old = {o.object_id: _object(o.model_dump()) for o in objs}
    walkway = before["scene_state"].get("walkway_polygons_m") or ()
    for obj in posed.objects:
        if obj.object_id in old:
            new = _object(obj.model_dump())
            if any(penetration(new, entry)[0] > .002 > penetration(old[obj.object_id], entry)[0] for entry in entries):
                blocked.append({**svc._thing(room, after, obj.object_id), "reason": "여기 두면 문·창 앞 통행이 막혀요"})
            if any(overlaps(_corners(new), lane) and not overlaps(_corners(old[obj.object_id]), lane) for lane in walkway):
                blocked.append({**svc._thing(room, after, obj.object_id), "reason": "지정한 통로가 막혀요"})
    svc._rejudge_all(posed, after)
    more, warnings = svc._sel_door_and_warn(room, before, after, moved)
    old_placements = {x["placement_id"]: x for x in together}
    for item in after["scene_state"]["placements"]:
        ident = item["placement_id"]
        if ident not in moved:
            continue
        prior = old_placements[ident]
        before_shape, after_shape = (_corners(body(x)) for x in (prior, item))
        if any(overlaps(after_shape, lane) and not overlaps(before_shape, lane) for lane in walkway):
            blocked.append({**svc._thing(room, after, ident), "reason": "지정한 통로가 막혀요"})
        if not is_decor(item["sku"]):
            old_failures = {(r["code"], r.get("ref")) for r in prior.get("reasons") or [] if r["verdict"] == "no_fit"}
            blocked.extend({**svc._thing(room, after, ident), "reason": r["label"]}
                           for r in item.get("reasons") or [] if r["verdict"] == "no_fit" and
                           (r["code"], r.get("ref")) not in old_failures and r["code"] != "door_blocked")
            warnings.extend({**svc._thing(room, after, ident), "reason": note} for note in item.get("utility_warn") or [])
    return blocked + more, warnings


def operate(svc, pid, action, target_ids, *, version=None, commit=False, right_cm=0, forward_cm=0, turn_deg=0):
    from .service import Invalid

    room, before = svc.get_room(pid), svc.get_project(pid)
    revision = before["version"]
    if (commit and version is None) or (version is not None and version != revision):
        raise Conflict("그 사이 집이 바뀌었어요. 대상을 다시 확인해 주세요")
    by_key = {_key(row): row for row in inventory(svc, pid, room=room, project=before) if row["visible"]}
    keys = list(dict.fromkeys(tuple(k) for k in target_ids))
    if not keys or any(k not in by_key for k in keys):
        raise Invalid("이 집에서 현재 선택할 수 있는 대상을 확인해 주세요")
    rows = [by_key[k] for k in keys]
    labels = ", ".join(f'#{r["hash"]} {r["label"]}' for r in rows)
    head = {"type": "target_edit", "targets": rows, "version": revision, "ok": True,
            "applied": False, "changed": False, "undo": False, "blocked": [], "warnings": []}
    if action == "details":
        return {**head, "message": f"{labels}이에요."}
    if action not in LABELS:
        raise Invalid("이 편집기에서 지원하는 작업을 선택해 주세요")
    ids, objects = _units(svc, room, before, rows, action)
    after = copy.deepcopy(before)
    if action == "remove":
        preview = svc._sel_remove(pid, room, before, ids, objects, dry_run=True)
        if preview["affected"]:
            raise Invalid("같이 바뀌는 연결 가구나 가전이 있어 직접 편집에서 확인해 주세요")
        for ident in ids:
            svc._drop_placement(after, ident)
        svc._hidden(after).extend(objects)
        svc._tidy_groups(after)
        svc._rejudge_all(room, after)
        ops = [{"op": "remove", "placement_id": i} for i in ids]
    else:
        blocked, warnings = _movement(svc, room, before, after, ids, objects, action, right_cm, forward_cm, turn_deg)
        head.update(blocked=blocked, warnings=warnings)
        if blocked:
            return {**head, "ok": False, "message": " / ".join(dict.fromkeys(row["reason"] for row in blocked))}
        ops = [{"op": "move", "object_id": i} for i in ids]
    try:
        validate_survivors(before, after, ops)
    except Conflict as exc:
        return {**head, "ok": False, "message": str(exc)}
    if not commit:
        return {**head, "message": f"{labels} · {LABELS[action]}을 확인해 주세요."}
    svc._asm_remember(before, after)
    svc._save_project(after, expected_version=revision)
    svc._rebuild(pid)
    return {**head, "applied": True, "changed": True, "undo": True,
            "message": f"{labels} · {LABELS[action]}을 반영했어요."}
