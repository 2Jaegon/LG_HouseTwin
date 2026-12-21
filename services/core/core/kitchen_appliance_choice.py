"""Compare keeping one placed kitchen appliance with a verified replacement."""

from itertools import islice

from recommender.layout_score import score

from .kitchen_area import near_or_in
from .plan_eligibility import plan_eligible


def _replaceable(scene, zone, placement):
    ident = placement["placement_id"]
    protected = set(scene.get("locked") or ()) | set(scene.get("hidden_objects") or ())
    if (placement.get("cab") or placement.get("locked") or ident in protected
            or placement.get("in_cab") in protected or placement.get("on") or placement.get("stack_on") or placement.get("hung")
            or placement.get("host_of") or placement.get("planning_zone_id") not in (None, zone["zone_id"])):
        return False
    if not near_or_in(placement["center_xz"], zone["polygon_m"], 0):
        return False
    return not any(ident in (p.get("on"), p.get("stack_on"), p.get("host_of"), p.get("in_cab"))
                   for p in scene["placements"])


def prepare_replacement(service, project, spec):
    """Remove the old unit in a working copy after validating its live identity."""
    choice = spec.get("replace_appliance")
    if not choice:
        return True
    scene = project["scene_state"]
    source = next((p for p in scene["placements"] if p["placement_id"] == choice["id"]), None)
    areas = spec.get("area") or []
    sku = choice["with_sku"]
    if (source is None or source["sku"] != choice["sku"] or sku == source["sku"]
            or spec.get("scope") != "kitchen" or not spec.get("conditions_revision") or not spec.get("zone_id")
            or not areas or not _replaceable(scene, {"zone_id": spec["zone_id"], "polygon_m": areas[0]}, source)
            or source["placement_id"] in (spec.get("keep_objects") or ())
            or sku not in (spec.get("requested_skus") or ()) or not plan_eligible(sku)
            or service._cat(sku) != service._cat(source["sku"])):
        return False
    product = service._prod(sku)
    if product is None or not service._modeled_installation(product):
        return False
    from .photo_object_changes import clear_assembly_slots

    clear_assembly_slots(scene, [source])
    service._drop_placement(project, source["placement_id"])
    return True


def _alternatives(service, source):
    product = service._prod(source["sku"])
    dimensions_seen = set()
    if product is None:
        return
    for candidate in sorted((p for p in service.catalog.products if p.category == product.category
                             and p.sku != product.sku and p.install_type == product.install_type),
                            key=lambda p: (p.product_dims_mm.w or float("inf"), p.product_dims_mm.d or float("inf"),
                                           p.product_dims_mm.h or float("inf"), p.price_krw or float("inf"), p.sku)):
        if (not plan_eligible(candidate.sku) or not service._modeled_installation(candidate)
                or not service._has_kitchen_motion_evidence(candidate.sku)):
            continue
        dims = candidate.product_dims_mm
        key = (dims.w, dims.h, dims.d, candidate.clearance_mm.model_dump_json(),
               candidate.required_space_mm.model_dump_json())
        if key not in dimensions_seen:
            dimensions_seen.add(key)
            yield candidate


def compare_existing(service, room, project, zone, template, walls, skus, existing_by_wall, wall,
                     confirmation, construction, issues, reviewed_furniture, held):
    """Search only after a full layout with the existing appliance could not be found."""
    scene = project["scene_state"]
    reuse = template.get("reuse_ids") or []
    fixed = {item["id"] for item in held}
    confirmed = confirmation["existing"]
    targets = [p for p in scene["placements"] if p["placement_id"] in confirmed
               and p["sku"] == confirmed[p["placement_id"]]["sku"]
               and p["placement_id"] not in fixed and p["placement_id"] not in (template.get("keep_objects") or ())
               and plan_eligible(p["sku"]) and _replaceable(scene, zone, p)]
    if not targets or not confirmation["new_skus"]:
        return None, 0
    attempts = 0

    def find(models, allowed, *, change=None, unplaced=(), limit=4):
        nonlocal attempts
        if not 0 < len(models) <= 12:
            return None
        apps, unsupported = service._plan_apps(models)
        if unsupported:
            return None
        spec = {**template, "requested_skus": models, "reuse_ids": allowed,
                "conditions_revision": service._planning_revision(room, project, zone["zone_id"], models)}
        if change:
            spec["replace_appliance"] = change
        if unplaced:
            spec["appliance_choice_preview"] = True
        for trial in islice(service._essential_specs(room, project, spec, apps, walls), limit):
            attempts += 1
            found, _ = service._plan_try(room, project, trial, apps)
            if not found:
                continue
            candidate = service._plan_cand(room, found, apps, list(unplaced), existing_by_wall, wall)
            allowed_plans, _, _, _ = service._plan_home(room, project, [candidate], [], {}, construction)
            if allowed_plans:
                candidate["score"] = score(candidate["_m"], {"storage_l": candidate["_m"]["storage_l"]})
                if candidate.get("assessment"):
                    candidate["score"].update(total=None, ranking="installation_movement_aesthetics")
                service._review_summary(project, candidate, reviewed_furniture, held, zone)
                return service._plan_out(candidate)
        return None

    reason = next(iter(issues), "검토한 벽과 설치 공간에 선택한 가전을 모두 넣을 배치안을 찾지 못했어요")
    def keeping(source, replacement):
        ident, sku = source["placement_id"], source["sku"]
        keep, missed = None, []
        new = list(confirmation["new_skus"])
        likely = sorted(range(len(new)), key=lambda i: not any(
            new[i] in issue or service._plan_name(new[i]) in issue for issue in issues))
        tested = set()
        for i in likely:
            if new[i] in tested or len(tested) == 3:
                continue
            tested.add(new[i])
            reduced = list(skus)
            reduced.pop(i)
            missing = [{"sku": new[i], "why": reason}]
            if keep := find(reduced, reuse, unplaced=missing, limit=3):
                missed = missing
                break
        return {"existing": {"id": ident, "sku": sku, "label": service._plan_name(sku)},
                "reason": reason, "keep": {"candidate": keep, "unplaced": missed},
                "replacement": replacement}

    for source in targets[:2]:
        ident, sku = source["placement_id"], source["sku"]
        replacement = None
        models = list(skus)
        if ident in reuse:
            # Reused units are appended after newly requested units and can share their SKU.
            models.pop(len(models) - 1 - models[::-1].index(sku))
        for product in islice(_alternatives(service, source), 3):
            change = {"id": ident, "sku": sku, "with_sku": product.sku}
            candidate = find([*models, product.sku], [x for x in reuse if x != ident], change=change)
            if candidate:
                replacement = {"sku": product.sku, "label": service._plan_name(product.sku),
                               "price_krw": product.price_krw, "candidate": candidate}
                break
        if replacement:
            return keeping(source, replacement), attempts
    return keeping(targets[0], None), attempts
