"""Convert validated design decisions to existing scene operations without saving."""
from __future__ import annotations

import copy
import math
from collections import Counter

from recommender import furniture_style as fs
from recommender import utility
from recommender.pose import can_sit, overlaps, product_size

from .accounts import Conflict
from .decor import is_decor
from .kitchen_area import foot, in_poly, polygon_inside
from .service_area_design import object_placement
from .service_furniture_review import _destinations, apply_review, posed_review_room
from .service_furniture_style import CATEGORY_KO, DINING_PENDANTS, ORDER, SINGLE
from .service_home import CAT_KO, SCAN_TO_CAT

APPLIANCE_OBJECTS = {"refrigerator", "washer", "dryer", "oven", "stove", "dishwasher", "microwave", "television"}
DEPENDENT = ("in_cab", "stack_on", "host_of", "on", "table_id", "support_id")
BLOCK_LABELS = {
    "no_candidate": "요청 조건에 맞는 등록 모델을 찾지 못했어요",
    "area_boundary": "제품의 바닥 면적이 선택 영역을 벗어나요",
    "walkway": "지정된 통로와 겹쳐요",
    "use_space": "가구 사용 공간이나 문·서랍 개폐 공간이 막혀요",
    "seat_space": "식탁 주변에 의자를 사용할 공간이 없어요",
    "dims_unknown": "공식 제품 치수가 등록돼 있지 않아요",
}


def issue(code, message, target_id=None):
    return {"code": code, "message": message, **({"target_id": target_id} if target_id else {})}


def locked_ids(state, *, keep_owned=True):
    locked = set(state.get("locked") or ())
    for owned in (state.get("home") or {}).get("owned") or []:
        if owned.get("locked") or (keep_owned and owned.get("keep")):
            locked.update(owned[k] for k in ("id", "object_id", "placement_id") if owned.get(k))
    locked.update(x["placement_id"] for x in state["placements"] if x.get("locked"))
    return locked


def attached_ids(state):
    return {x[k] for x in [*state["placements"], *(state.get("ceiling_lights") or ())]
            for k in DEPENDENT if isinstance(x.get(k), str)} | {
        row["place"]["host_id"] for row in (state.get("home") or {}).get("owned") or ()
        if (row.get("place") or {}).get("host_id")}


def appliance_candidate(svc, product):
    return (product and not is_decor(product.sku) and product.install_type == "freestanding"
            and svc._catalog_surface_kind(product) is None)


def listed(product):
    return product and product.listed and not product.withdrawn and not product.demo_only


def targets(svc, room, project, zone):
    state, poly = project["scene_state"], zone["polygon_m"]
    locked, attached = locked_ids(state), attached_ids(state)
    available = {t["id"]: t for t in svc._fs_targets(room, project, poly, zone.get("purpose"))[0]}
    rows = []
    for obj in room.objects:
        if obj.object_id in (state.get("hidden_objects") or ()) or not in_poly(tuple(object_placement(obj)["center_xz"]), poly):
            continue
        ident, category = obj.object_id, svc._fs_scan_cat(obj) or obj.category
        kind = "appliance" if obj.category.lower() in APPLIANCE_OBJECTS | SCAN_TO_CAT.keys() else "object"
        category = SCAN_TO_CAT.get(category, category)
        can_edit = kind == "object" and ident in available and ident not in locked | attached
        rows.append({**svc._thing(room, project, ident), "kind": kind, "category": category, "product_id": None,
                     "locked": ident in locked, "editable": bool(can_edit)})
    for placement in state["placements"]:
        if not placement.get("center_xz") or not in_poly(tuple(placement["center_xz"]), poly):
            continue
        ident, sku = placement["placement_id"], placement.get("sku")
        product = svc._catalog_or_none(sku) if sku and not is_decor(sku) else None
        category = product.category if product else svc._fs_placement_cat(placement)
        kind = "appliance" if product else "placement"
        can_edit = ident in available if kind == "placement" else (
            appliance_candidate(svc, product) and not any(placement.get(k) for k in DEPENDENT) and
            not placement.get("zone_id") and not placement.get("installation_surface"))
        rows.append({**svc._thing(room, project, ident), "kind": kind, "category": category,
                     "product_id": sku, "locked": ident in locked,
                     "editable": bool(can_edit and ident not in locked | attached)})
    for light in state.get("ceiling_lights") or []:
        if in_poly(tuple(light["center_xz"]), poly):
            ident = light["light_id"]
            rows.append({"id": ident, "kind": "light", "category": "light", "product_id": light["model"],
                         "label": svc._light_model(light["model"])["name"], "locked": ident in locked,
                         "editable": ident not in locked and light["place"] in {"floor", "pendant"}})
    for owned in (state.get("home") or {}).get("owned") or []:
        place = owned.get("place") or {}
        if owned.get("object_id") or owned.get("placement_id"):
            continue
        if place.get("center_xz") and not in_poly(tuple(place["center_xz"]), poly):
            continue
        if not place.get("center_xz") and owned.get("confirmed_zone_id") != zone["zone_id"]:
            continue
        rows.append({"id": owned["id"], "kind": "appliance", "category": owned["category"], "product_id": owned.get("sku"),
                     "label": CAT_KO.get(owned["category"], "보유 가전"), "locked": owned["id"] in locked,
                     "editable": False})
    return rows


def choose_target(operation, rows):
    action, category, ident = (operation.get(k) for k in ("action", "category", "target_id"))
    if action == "add" and not ident:
        return None, None
    candidates = [t for t in rows if (not ident or t["id"] == ident) and (not category or t["category"] == category)]
    if not candidates and action == "replace" and category == "light" and not ident:
        return None, None
    if len(candidates) != 1:
        if not candidates:
            return None, issue("invalid_target", "현재 영역에서 지정한 대상을 찾을 수 없어요", ident)
        return None, issue("ambiguous_target", "이 영역에서 바꿀 대상 하나를 선택해 주세요", ident)
    target = candidates[0]
    if action in {"keep", "restore"}:
        return target, None
    if target["locked"]:
        return None, issue("locked", f'{target["label"]}: 먼저 고정을 풀지 선택해 주세요', target["id"])
    if not target["editable"]:
        return None, issue("requires_installation_choice" if target["kind"] == "appliance" else "protected_target",
                           f'{target["label"]}: 설치면·접합 상태 또는 기존 설비를 유지해야 해요', target["id"])
    return target, None


def furniture_op(svc, room, scene, zone, action, target, category, sku, style, alternative, failures):
    poly = zone["polygon_m"]
    movables = svc._fs_targets(room, scene, poly, zone.get("purpose"))[0]
    item = next((t for t in movables if target and t["id"] == target["id"]), None)
    if action == "move" and item:
        source = svc._fs_movable(room, scene, poly)[item["id"]]
        for center in _destinations(source["body"], poly)[:24 if alternative else 12]:
            op = {"op": "move", "object_id": item["id"], "center_xz": list(center),
                  "label": item["label"], "category": item["category"], "replaces": item["id"]}
            _, problem = apply_review(svc, room, copy.deepcopy(scene), {"area": [poly], "furniture_moves": [op]})
            if problem is None:
                return [op], [f'{item["label"]} 이동']
            failures["use_space"] += 1
        return [], []
    if category not in ORDER or (target and (not item or item["no_model"])):
        failures["no_candidate"] += 1
        return [], []
    if action == "add" and category in SINGLE and category in svc._fs_present(room, scene, poly):
        failures["existing_single"] += 1
        return [], []
    slot = {"mode": action, "cat": category, "product_id": sku}
    if item:
        slot.update(target=item, group=[item])
    ask = {"rearrange": False, "scoped": True, "failures": failures, "alternative": alternative}
    look = {"style": style, "title": "", "alt": 0}
    result = svc._fs_compose(room, scene, poly, [slot], movables, look, None, fs.load(), ask)
    title = next((op["label"] for op in result["ops"] if op["op"] == "add"), CATEGORY_KO[category])
    return result["ops"], [f'{title} {"교체" if item else "추가"}']


def light_op(svc, room, scene, zone, action, target, sku, style, alternative, failures):
    state, poly = scene["scene_state"], zone["polygon_m"]
    existing = next((x for x in state.get("ceiling_lights") or [] if target and x["light_id"] == target["id"]), None)
    models = svc.light_models()["models"]
    supported = {m["key"]: m for m in models if m["place"] in {"floor", "pendant"}}
    if action == "move" and existing:
        keys = [existing["model"]]
    elif sku:
        keys = [sku] if sku in supported else []
    elif existing and existing["place"] == "pendant":
        keys = list(dict.fromkeys([DINING_PENDANTS.get(style, "dome1"),
                                   *(key for key, model in supported.items() if model["place"] == "pendant")]))
    else:
        keys = ["floor1"]
    if existing:
        keys = [k for k in keys if supported[k]["place"] == existing["place"] and
                (action == "move" or k != existing["model"])]
    if not keys:
        failures["no_candidate"] += 1
    for key in keys:
        model = supported[key]
        poses = []
        if existing and action != "move":
            poses.append((existing["center_xz"], existing.get("row_rad") or 0))
        if not existing or action == "move":
            if model["place"] == "floor":
                w, _, d = (v / 1000 for v in model["bbox_glb_mm"]["size"])
                poses.extend(svc._fs_wall_poses(room, scene, poly, w, d, margin=.10))
            else:
                poses.extend(svc._fs_middle_poses(poly))
        if existing and action == "move":
            poses = [p for p in poses if math.dist(p[0], existing["center_xz"]) > .10]
        for center, yaw in poses[:None if alternative else 24]:
            op = {"op": "light", "model": key, "category": "light", "center_xz": list(center), "yaw_rad": yaw,
                  "label": model["name"], "thumb": model["thumb"], "glb": model["glb"]}
            if existing:
                op["light_id"] = existing["light_id"]
            trial = copy.deepcopy(scene)
            try:
                apply_light(svc, room, trial, zone, op, [], "hauni-light-probe", failures)
            except Conflict:
                continue
            return [op], [f'{model["name"]} {"이동" if action == "move" else "교체" if existing else "추가"}']
    return [], []


def apply_light(svc, room, scene, zone, op, reserved, new_id, failures=None):
    state, poly = scene["scene_state"], zone["polygon_m"]
    lights = state.setdefault("ceiling_lights", [])
    ident = op.get("light_id")
    if ident:
        old = next((x for x in lights if x["light_id"] == ident), None)
        model = svc._light_model(op["model"])
        if (not old or ident in locked_ids(state) or not in_poly(tuple(old["center_xz"]), poly)
                or old["place"] != model["place"] or old.get("support_id") or old.get("wall_id")):
            raise Conflict("선택 영역이나 조명 설치면이 바뀌었어요. 제안을 다시 만들어 주세요")
        lights.remove(old)
    elif len(lights) >= 40:
        raise Conflict("조명은 40개까지 배치할 수 있어요")
    light = svc._fs_light_at(room, scene, poly, op, reserved, ident or new_id, verified=True, failures=failures)
    if light is None:
        raise Conflict("조명이 가구, 개폐 공간 또는 통로와 겹치거나 설치 조건을 맞추지 못했어요")
    lights.append(light)


def appliance_op(svc, room, scene, zone, action, target, category, sku, alternative, failures, allowed=None):
    current = target and target.get("product_id")
    if sku:
        products = [svc._catalog_or_none(sku)] if allowed is None or sku in allowed or action == "move" else []
    elif category:
        products = [p for p in svc.catalog.search(category=category) if p.sku != current and
                    (allowed is None or p.sku in allowed)]
    else:
        products = []
    products = [p for p in products if p and p.category == category and (action == "move" or listed(p))]
    if not products:
        failures["no_candidate"] += 1
        return [], []
    products = [p for p in products if appliance_candidate(svc, p)]
    if not products:
        failures["requires_installation_choice"] += 1
        return [], []
    if alternative:
        products.sort(key=lambda p: math.prod(product_size(p) or (math.inf,)))
    for product in products[:8 if alternative else 3]:
        placed, lines = search_appliance_pose(svc, room, scene, zone, action, target, product, alternative, failures)
        if placed:
            return placed, lines
    return [], []


def search_appliance_pose(svc, room, scene, zone, action, target, product, alternative, failures):
    size = product_size(product)
    if size is None:
        failures["dims_unknown"] += 1
        return [], []
    source = next((p for p in scene["scene_state"]["placements"] if target and p["placement_id"] == target["id"]), None)
    def in_area(point):
        return in_poly(tuple(point), zone["polygon_m"])

    trial = copy.deepcopy(scene)
    if source:
        trial["scene_state"]["placements"] = [p for p in trial["scene_state"]["placements"]
                                                if p["placement_id"] != source["placement_id"]]
    spot = svc._spot(room, trial, product, step_m=.15 if alternative else .3, where=in_area)
    poses = []
    if source and action != "move":
        poses.append((source["center_xz"], source["yaw_rad"]))
    if spot is not None:
        poses.append((spot.pose.center_xz, spot.pose.yaw_rad))
    margin = (product.clearance_mm.back or 0) / 1000 + svc.fit_cfg.margin_scanned_mm / 1000
    poses.extend(svc._fs_wall_poses(room, trial, zone["polygon_m"], size[0], size[2], margin=margin,
                                   step=.20 if alternative else .40))
    if action == "move":
        poses = [p for p in poses if math.dist(source["center_xz"], p[0]) > .10]
    for center, yaw in poses[:24 if alternative else 10]:
        op = {"op": "appliance", "sku": product.sku, "category": product.category, "label": product.name,
              "center_xz": list(center), "yaw_rad": yaw, "replaces": source["placement_id"] if source else None}
        if action == "move":
            op["move"] = True
        try:
            apply_appliance(svc, room, copy.deepcopy(scene), zone, op, "hauni-appliance-probe", failures)
        except Conflict:
            continue
        return [op], [f'{product.name} {"이동" if action == "move" else "교체" if source else "추가"}']
    return [], []


def apply_appliance(svc, room, scene, zone, op, new_id, failures=None):
    state, poly = scene["scene_state"], zone["polygon_m"]
    product = svc._catalog_or_none(op["sku"])
    if not appliance_candidate(svc, product) or (not op.get("move") and not listed(product)):
        raise Conflict("이 모델은 설치면과 기존 장·설비를 확인해야 해요")
    source_id = op.get("replaces")
    source = next((p for p in state["placements"] if p["placement_id"] == source_id), None)
    if source_id:
        allowed = next((t for t in targets(svc, room, scene, zone) if t["id"] == source_id), None)
        if not source or not allowed or not allowed["editable"] or allowed["category"] != product.category:
            raise Conflict("바꿀 가전이나 잠금·연결 상태가 바뀌었어요")
        if op.get("move"):
            if product.sku != source["sku"]:
                raise Conflict("이동할 가전 모델이 바뀌었어요")
            _, obstruction = svc._sweep_move(room, scene, source, op["center_xz"], op["yaw_rad"])
            if obstruction:
                if failures is not None:
                    failures["walkway"] += 1
                raise Conflict("가전을 옮기는 경로가 막혀 있어요")
        state["placements"].remove(source)
    result = svc._catalog_pose_result(room, scene, product, op["center_xz"], op["yaw_rad"])
    checks = svc._placement_checks(room, scene, product, result)
    blocked = [c for c in checks if c["status"] == "blocked"]
    if result.verdict.value not in {"fit", "conditional"} or not result.size_m or blocked:
        if failures is not None:
            failures.update((r["code"], r["label"]) for r in result.reasons if r["verdict"] in {"no_fit", "unknown"})
        raise Conflict(next((r["label"] for r in result.reasons if r["verdict"] in {"no_fit", "unknown"}),
                            "공식 설치 조건을 맞추지 못했어요"))
    placement = {"placement_id": source_id if op.get("move") else new_id, "sku": product.sku, "zone_id": None,
                 "center_xz": list(result.pose.center_xz), "yaw_rad": result.pose.yaw_rad,
                 "size_m": list(result.size_m), "wall_id": result.pose.wall_id, "base_m": result.base_m,
                 "color": source.get("color") if op.get("move") else None, "hex": source.get("hex") if op.get("move") else None,
                 "verdict": result.verdict.value, "reasons": result.reasons, "on": result.on,
                 "catalog_strict": True, "installation_surface": None, "tabletop": can_sit(product)}
    shape = foot(placement)
    if not polygon_inside(shape, poly) or any(overlaps(shape, lane) for lane in state.get("walkway_polygons_m") or []):
        if failures is not None:
            failures["area_boundary" if not polygon_inside(shape, poly) else "walkway"] += 1
        raise Conflict("가전이 선택 영역을 벗어나거나 지정 통로와 겹쳐요")
    utilities = utilities_for(svc, scene, product, placement)
    unmet = [q for q in utilities["items"] if q["status"] == "unmet"]
    if unmet:
        if failures is not None:
            failures.update((q["code"], q["why"]) for q in unmet)
        raise Conflict(unmet[0]["why"])
    state["placements"].append(placement)


def utilities_for(svc, scene, product, placement):
    context = {"sku": product.sku, "category": product.category, "name": product.name,
               "needs_drain": product.needs_drain}
    return utility.judge(context, placement, svc._home(scene)["pins"])


def validate_survivors(before, after, ops):
    """Keep unrelated placements and never worsen an existing hard installation decision."""
    changed = {op.get("placement_id") for op in ops if op["op"] == "remove"}
    changed |= {op.get("object_id") for op in ops if op["op"] == "move"}
    changed |= {op.get("replaces") for op in ops if op["op"] == "appliance"}
    current = {x["placement_id"]: x for x in after["scene_state"]["placements"]}
    for old in before["scene_state"]["placements"]:
        if old["placement_id"] in changed:
            continue
        new = current.get(old["placement_id"])
        if not new or any(old.get(k) != new.get(k) for k in ("center_xz", "yaw_rad", "sku", "size_m", "base_m", "on")):
            raise Conflict("그대로 두기로 한 가구나 가전의 자리가 달라져요")
        if (new.get("space_verdict") or new.get("verdict")) == "no_fit" and (old.get("space_verdict") or old.get("verdict")) != "no_fit":
            why = next((r["label"] for r in new["reasons"] if r["verdict"] == "no_fit"), "설치 공간이 막혀요")
            raise Conflict(f"기존 제품을 그대로 사용하려면 확인이 필요해요. {why}")


def unknowns_for(svc, room, before, after, ops):
    a, b = before["scene_state"], after["scene_state"]
    old_lights = {x["light_id"]: x for x in a.get("ceiling_lights") or []}
    notes = []
    for light in b.get("ceiling_lights") or []:
        if light != old_lights.get(light["light_id"]):
            notes.extend(issue(r["code"], r["label"]) for r in light.get("issues") or [] if r["level"] != "no")
            if not light.get("installation_verified"):
                notes.append(issue("light_installation_unknown", "조명의 전원과 설치 조건은 현장에서 확인해 주세요"))
    old_ids = {x["placement_id"] for x in a["placements"]}
    moved = {op.get("replaces") for op in ops if op["op"] == "appliance" and op.get("move")}
    for item in b["placements"]:
        if item["placement_id"] in old_ids - moved:
            continue
        notes.extend(issue(r["code"], r["label"]) for r in item.get("reasons") or []
                     if r.get("verdict") in {"conditional", "unknown"})
        if not is_decor(item.get("sku")):
            review = svc._appliance_site_review(room, after, item)
            notes.extend(issue(c["type"], c["note"]) for c in review.get("checks") or []
                         if c.get("status") in {"pending", "conditional", "unknown"})
            product = svc._catalog_or_none(item.get("sku"))
            if product:
                notes.extend(issue(c["code"], c["why"]) for c in utilities_for(svc, after, product, item)["items"]
                             if c["status"] not in {"met", "na"})
            notes.append(issue("installation_unknown", "전원·급배수와 최종 설치 가능 여부는 현장 확인이 필요해요"))
    return list({(n["code"], n["message"]): n for n in notes}.values())


def plan(svc, pid, zone_id, operations, style, finishes, alternative):
    from .service import Invalid
    from recommender.styles import STYLES
    project, room, zone = svc.get_project(pid), svc.get_room(pid), svc.get_zone(pid, zone_id)
    rows = targets(svc, room, project, zone)
    out = {"zone_id": zone_id, "proposals": [], "kept": [], "unknowns": [], "blockers": [],
           "message": "요청한 변경을 이 영역에 배치하지 못했어요"}
    ops, labels, scene, seen = [], [], project, set()
    for decision in operations:
        target, error = choose_target(decision, rows)
        if error:
            out["blockers"].append(error)
            continue
        ident = target["id"] if target else None
        if ident and ident in seen:
            out["blockers"].append(issue("multiple_actions", "같은 대상의 변경을 하나로 정해 주세요", ident))
            continue
        seen.add(ident)
        action = decision["action"]
        if action in {"keep", "restore"}:
            out["kept"].append({"id": ident, "label": target["label"], "reason": "말씀대로 그대로 둬요"})
            continue
        category = target["category"] if target else decision.get("category")
        sku = target["product_id"] if action == "move" else decision.get("product_id")
        failures = Counter()
        posed = posed_review_room(room, scene, {"furniture_moves": [x for x in ops if x["op"] == "move"]})
        if category == "light":
            items, names = light_op(svc, posed, scene, zone, action, target, sku, style, alternative, failures)
        elif (target and target["kind"] == "appliance") or (not target and category not in ORDER):
            items, names = appliance_op(svc, posed, scene, zone, action, target, category, sku, alternative, failures,
                                         decision.get("candidate_product_ids"))
        else:
            items, names = furniture_op(svc, posed, scene, zone, action, target, category, sku, style, alternative, failures)
        if not items:
            reason = "no_fit" if not failures else failures.most_common(1)[0][0]
            code, detail = reason if isinstance(reason, tuple) else (reason, None)
            message = detail or BLOCK_LABELS.get(code, "현재 가구·가전 및 공식 설치 조건을 유지하면 놓을 자리가 없어요")
            if code == "existing_single":
                message = "같은 종류의 가구가 있어 추가하려면 기존 가구를 어떻게 할지 선택해 주세요"
            if code == "requires_installation_choice":
                message = "이 가전은 놓을 설치면 또는 고정 설비를 먼저 선택해 주세요"
            out["blockers"].append(issue(code, message, ident))
            continue
        try:
            scene = svc._fs_build(room, project, zone, ops + items, final=False, verified=True)
        except (Conflict, Invalid) as exc:
            out["blockers"].append(issue("conflict", str(exc), ident))
            continue
        ops.extend(items)
        labels.extend(names)
    if finishes:
        defaults = svc._design_finishes(style, []) if style in STYLES else {}
        requests = {kind: {k: row[k] for k in ("id", "tone") if k in row}
                    for kind, value in finishes.items() if (row := value or defaults.get(kind))}
        if len(requests) != len(finishes):
            out["blockers"].append(issue("finish_missing", "등록된 마감이나 원하는 색·스타일을 골라 주세요"))
        else:
            try:
                finish_labels = [f'{"벽" if k == "wall" else "바닥"} · {svc.get_finish(v["id"]).name}'
                                 for k, v in requests.items()]
                finish_op = {"op": "finish", "finishes": requests, "label": " / ".join(finish_labels)}
                scene = svc._fs_build(room, project, zone, ops + [finish_op], final=False, verified=True)
                ops.append(finish_op)
                labels.extend(finish_labels)
            except (Conflict, Invalid, KeyError) as exc:
                out["blockers"].append(issue("finish_conflict", str(exc)))
    if not out["blockers"] and ops:
        out["unknowns"] = unknowns_for(svc, room, project, scene, ops)
        out["proposals"] = [{"title": STYLES[style]["label"] if style in STYLES else "영역 설계안",
                             "style": style, "summary": " / ".join(labels), "ops": ops,
                             "kept": out["kept"], "left_out": [], "unknowns": out["unknowns"]}]
        out["message"] = "선택한 영역의 설계안을 만들었어요. 3D에서 확인해 보세요."
    elif not out["blockers"]:
        out["message"] = "말씀하신 조건을 유지했어요."
    return out
