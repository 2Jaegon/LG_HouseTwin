"""Apply model-selected edits to a copy of the current scene before any save."""
from __future__ import annotations

import copy
import hashlib
import json

from recommender import household, kitchen_palette, style_ref
from recommender.areas import kind_of
from recommender.cabinet import KINDS, counter_height, palette as cabinet_palette
from recommender.pose import overlaps
from recommender.styles import STYLES, pick_reference

from .accounts import Conflict
from .combos import PURPOSE_KO
from .hauni_scoped_furniture import attached_ids, locked_ids, utilities_for, validate_survivors
from .kitchen_area import foot, foot_inside, in_poly
from .kitchen_context import planning_context, recommend_appliances
from .service_cabinet import SIDE_TOUCH_M
from .service_design import DW_PRESET, TABLE_H_MM, TABLE_MM, style_tags
from .service_walls import unpaint_built_walls

SURFACES = {"cabinet", "door", "wall", "floor"}
SURFACE_KO = {"wall": "벽지", "floor": "바닥"}


def _in_zone(placement, zone):
    return zone is None or foot_inside(placement, [zone["polygon_m"]])


def _finish_finish(svc, ref, kind):
    material = ref.materialPreferences
    texture = material.wall_kind if kind == "wall" else ref.detailPreferences.floor_kind
    color = getattr(material, kind)
    hit = style_ref.nearest_photo_finish(color, [
        {"id": f.id, "hex": t.hex, "kind": f.texture}
        for f in svc.finishes if f.kind == kind for t in f.tones
    ], "stone" if texture == "tile" else texture)
    return {"id": hit["id"], "tone": hit["hex"]} if hit else None


def _cabinet_finish(placement, axis, ref, copied_photo, allowed, colors):
    c = placement["cab"]
    kind = c["kind"]
    group = "island" if placement.get("island") else kitchen_palette.group_of(
        kind, (c.get("run") or {}).get("tier") or KINDS[kind].get("band"), c["outer_mm"]["h"])
    if axis == "white_wood" and not copied_photo:
        panel = "warmwhite_matte" if group == "upper" else "lightoak"
        finishes = {"front": panel, "body": panel, "side": panel, "top": "stone_white"}
    elif copied_photo:
        m = ref.materialPreferences
        color, texture = getattr(m, group), getattr(m, f"{group}_kind")
        panel = style_ref.nearest_photo_finish(color, colors["panel"], texture)
        top_color, top_kind = (m.island_counter, m.island_counter_kind) if group == "island" else (m.counter, m.counter_kind)
        top = style_ref.nearest_photo_finish(top_color, colors["top"], top_kind)
        finishes = {**({"front": panel["id"], "body": panel["id"]} if panel else {}),
                    **({"top": top["id"]} if top else {})}
    else:
        finishes = {k: v["id"] for k, v in style_ref.finishes_for(ref, colors).items() if k != "handle"} if ref else {}
    fields = ("front", "body", "side", "top") if "cabinet" in allowed else ("front",) if "door" in allowed else ()
    current = c.get("finish") or {}
    matters = {"front", "top"} if c.get("parts", {}).get("counter") else {"front"}
    unavailable = {k for k in fields if copied_photo and k in current and k in matters and k not in finishes}
    fin = {k: finishes[k] for k in fields if k in finishes and k in current and
           (current[k] != finishes[k] or k in (c.get("finish_tints") or {}))}
    return fin, unavailable


def _style(svc, room, after, payload, zone):
    from .service import Invalid

    axis = payload.get("style")
    observed = payload.get("reference_analysis")
    if axis not in STYLES and axis != "white_wood" and not (axis is None and observed):
        raise Invalid("등록된 스타일을 먼저 골라 주세요")
    raw_surfaces = payload.get("surfaces")
    allowed = SURFACES if raw_surfaces is None else set(raw_surfaces)
    if not allowed or allowed - SURFACES:
        raise Invalid("장, 문, 벽지, 바닥 중 바꿀 마감만 골라 주세요")
    short_axis = "white" if axis == "white_wood" else axis
    modifiers = ["natural"] if axis == "white_wood" else []
    ref_id = pick_reference(short_axis, modifiers, style_tags(), set()) if short_axis and not observed else None
    ref = svc._ref(ref_id, observed) if observed or ref_id else None
    colors, state = cabinet_palette(), after["scene_state"]
    locked = locked_ids(state)
    changes, unknowns = [], []
    touched = 0
    unobserved_cabinet = set()
    for p in state["placements"]:
        if not p.get("cab") or p["placement_id"] in locked or not _in_zone(p, zone):
            continue
        fin, unavailable = _cabinet_finish(p, axis, ref, bool(observed), allowed, colors)
        unobserved_cabinet.update(unavailable)
        if fin:
            touched += svc._cab_set_finish(after, {p["placement_id"]}, fin)
    if touched:
        changes.append({"kind": "finish.change", "label": f"장 문·마감 {touched}개"})
    if unobserved_cabinet:
        faces = "·".join(label for key, label in (("front", "장 앞면"), ("top", "상판")) if key in unobserved_cabinet)
        unknowns.append(f"참고 사진에서 확인하지 못한 {faces} 마감은 그대로 뒀어요.")

    ranked = svc._design_finishes(short_axis, modifiers) if short_axis and not observed else {}
    for kind in ("wall", "floor"):
        if kind not in allowed:
            continue
        selected = _finish_finish(svc, ref, kind) if observed else ranked.get(kind)
        if not selected:
            unknowns.append(f"참고 사진에서 확인할 수 없는 {SURFACE_KO[kind]}는 그대로 뒀어요.")
            continue
        f = svc.get_finish(selected["id"])
        req = {"id": f.id, "tone": f.tone(selected["tone"]).hex}
        if zone is not None:
            before_fin = copy.deepcopy(state.get("room_finishes" if kind == "wall" else "room_floors", {}))
            try:
                svc._area_design_finishes(after, zone, {kind: req}, room)
            except Invalid as exc:
                unknowns.append(str(exc))
                continue
            if state.get("room_finishes" if kind == "wall" else "room_floors") == before_fin:
                continue
            if kind == "wall":
                unpaint_built_walls(state, zone["polygon_m"])
        else:
            if (state.get("finish_ids") or {}).get(kind) == req and not (
                state.get("room_finishes" if kind == "wall" else "room_floors") or
                kind == "wall" and state.get("wall_colors")
            ):
                continue
            svc._edit_op(room, after, {"op": {"finish": {kind: req}}})
        changes.append({"kind": "finish.change", "label": f"{SURFACE_KO[kind]} · {f.name}"})

    if "door" in allowed:
        door = _door_color(axis, ref, colors, bool(observed))
        opening_ids = {d["opening_id"] for d in state.get("doors") or []}
        hidden = set(state.get("hidden_openings") or ())
        hidden_walls = set(state.get("hidden_walls") or ())
        openings = [o for o in room.openings if o.type == "door" and o.opening_id not in hidden and o.wall_id not in hidden_walls]
        plain = any(o.opening_id not in opening_ids for o in openings)
        placed = [p for p in state["placements"] if p["sku"] == "decor:door" and
                  p["placement_id"] not in locked and _in_zone(p, zone)]
        if door:
            door_changed = plain and zone is None and state.setdefault("materials", {}).get("door") != door
            if door_changed:
                state["materials"]["door"] = door
            for p in placed:
                if p.get("hex") != door:
                    p["hex"] = door
                    door_changed = True
            if door_changed:
                changes.append({"kind": "finish.change", "label": "기존 방문 색"})
            if opening_ids or (plain and zone is not None):
                unknowns.append("시공 모델로 설치한 문과 벽 양쪽에 걸친 문은 기존 마감을 유지했어요.")
        elif observed and (placed or (openings and zone is None)):
            unknowns.append("참고 사진에서 방문 마감은 확인하지 못해 기존 색을 유지했어요.")

    label = "참고 사진 분위기" if observed else "화이트 우드" if axis == "white_wood" else STYLES[axis]["label"]
    scope = "집 전체"
    if zone:
        purpose = zone["purpose"]
        scope = zone.get("name") or purpose
        if scope == purpose:
            scope = PURPOSE_KO.get(kind_of(purpose), "선택한 영역")
    message = (f"{scope}에 {label} 마감을 미리 입혔어요. 3D에서 확인해 주세요."
               if changes else "선택한 마감에서 바꿀 수 있는 곳이 없어요.")
    return changes, unknowns, message


def _door_color(axis, ref, colors, observed):
    if not observed and axis == "white_wood":
        return next(f["hex"] for f in colors["panel"] if f["id"] == "lightoak")
    if observed:
        return None  # 사진에서 방문 마감을 확인하는 항목은 아직 없다.
    if ref:
        finish = style_ref.finishes_for(ref, colors).get("front")
        if finish:
            return finish["hex"]
    return STYLES[axis]["palette"][1].upper()


def _dishwasher_products(svc, room, before, zone, req):
    sku, budget = req.get("sku"), req.get("budget_krw")
    eligible = {p.sku: p for p in svc.catalog.search(category="dishwasher", install_type="built_in")
                if p.on_sale and not p.demo_only and (rule := svc.cab_rules.get(p.sku)) and rule.get("source_url") and
                (budget is None or p.price_krw is not None and p.price_krw <= budget)}
    if sku:
        return [eligible[sku]] if sku in eligible else []
    ranked = recommend_appliances(list(eligible.values()), planning_context(room, before, zone), [])
    order = list(dict.fromkeys([r["sku"] for r in ranked] + list(eligible)))
    return [eligible[i] for i in order if i in eligible][:12]


def _run_dishwasher(svc, room, before, spec, removed, *, commit=False):
    from .service import Invalid

    trial = copy.deepcopy(before)
    try:
        report = svc._run_apply(room, trial, copy.deepcopy(spec), commit=commit, temporary_app_ids=True)
        problem = next((r["label"] for r in report["issues"] if r["level"] == "no" or
                        (r["id"] == removed and r["code"] in svc.DOOR_CODES)), None)
        if problem:
            return None, None, problem
        validate_survivors(before, trial, [{"op": "remove", "placement_id": removed}])
    except (Conflict, Invalid) as exc:
        return None, None, str(exc)
    item = next((x for x in trial["scene_state"]["placements"] if x.get("in_cab") == removed), None)
    cabinet = next(x for x in trial["scene_state"]["placements"] if x["placement_id"] == removed)
    check = cabinet.get("cab_check") or {}
    if item is None or svc.space_verdict(item) == "no_fit" or check.get("verdict") in {None, "unknown", "no_fit"}:
        return None, None, check.get("summary") or "식기세척기 설치 규격을 확인할 수 없어요."
    if any(overlaps(foot(cabinet), lane) for lane in trial["scene_state"].get("walkway_polygons_m") or []):
        return None, None, "식기세척기 칸이 지정한 통로와 겹쳐요."
    product = svc.catalog.get(item["sku"])
    utils = utilities_for(svc, trial, product, item)
    unmet = next((i["why"] for i in utils["items"] if i["status"] == "unmet"), None)
    if unmet:
        return None, None, unmet
    site = svc._appliance_site_review(room, trial, item)
    failed = next((c["note"] for c in site.get("checks") or [] if c["status"] == "no_fit"), None)
    if failed:
        return None, None, failed
    warnings = [i["why"] for i in utils["items"] if i["status"] not in {"met", "na"}]
    warnings += [c["detail"] for c in check.get("checks") or [] if c["status"] in {"site", "check"} and c.get("detail")]
    warnings += [c["note"] for c in site.get("checks") or [] if c["status"] in {"pending", "conditional", "unknown"}]
    warnings += [r["label"] for r in item.get("reasons") or [] if r["verdict"] in {"conditional", "unknown"}]
    warnings.append("구매나 공사 전에 실제 설치 설명서와 현장 급수·배수·전원을 확인해 주세요.")
    return trial, list(dict.fromkeys(warnings)), None


def _dishwasher_parts(svc, before, place, product):
    """Try the existing side panels first, then existing directly attached cabinet sides."""
    rule = svc.cab_rules.get(product.sku)
    toe = (rule.get("toe_kick_mm") or {}).get("nominal")
    parts = {"toe_kick": toe} if toe is not None else {}
    options = [{"preset": DW_PRESET, "app": {"sku": product.sku}, "parts": parts}]
    cabinet_width = place["cab"]["outer_mm"]["w"]
    shared = {}
    for side, neighbour in svc._cab_beside(before, place).items():
        near_panel = "side_r" if side == "l" else "side_l"
        lateral, _ = svc._local(place, neighbour["center_xz"])
        gap = abs(lateral) / 1000 - (place["size_m"][0] + neighbour["size_m"][0]) / 2
        if abs(gap) <= SIDE_TOUCH_M and neighbour["cab"]["parts"].get(near_panel, 0) > 0:
            shared[f"side_{side}"] = 0
    if shared:
        options.append({**options[0], "parts": {**parts, **shared}})
    for option in options:
        cfg = svc._run_cfg(option, None)
        dimensions = cfg["outer_mm"]
        if dimensions["w"] <= cabinet_width + .5 and dimensions["d"] <= place["cab"]["outer_mm"]["d"] + .5:
            top = counter_height(cfg, rule, place["cab"]["outer_mm"]["h"])
            return {**option, "outer_mm": {**dimensions, **({"h": top} if top else {})}}
    return None


def _dishwasher(svc, room, before, payload, zone):
    from .service import Invalid

    ss = before["scene_state"]
    products = _dishwasher_products(svc, room, before, zone, payload)
    if not products:
        return None, None, None, [], "요청 조건으로 공식 설치 기준과 판매 상태를 확인한 식기세척기가 없어요."
    by = {x["placement_id"]: x for x in ss["placements"]}
    for p in by.values():
        prod = svc._catalog_or_none(p["sku"])
        if prod and prod.category == "dishwasher" and _in_zone(p, zone):
            return None, None, None, [], "이곳에는 이미 식기세척기가 들어가 있어요."
    owned = svc._home(before).get("owned") or []
    if any(o["category"] == "dishwasher" and o.get("keep") and (
           zone is None or o.get("confirmed_zone_id") == zone["zone_id"] or
           ((o.get("place") or {}).get("center_xz") and in_poly(tuple(o["place"]["center_xz"]), zone["polygon_m"]))
    ) for o in owned):
        return None, None, None, [], "유지하기로 한 식기세척기가 있어요. 새 제품을 더 두려는 곳을 먼저 정해 주세요."
    protected = locked_ids(ss) | attached_ids(ss)
    if router := (ss.get("router") or {}).get("center_xz"):
        _, support = svc._surface_under(before, tuple(router))
        if support:
            protected.add(support)
    target, blockage = payload.get("target_id"), None
    for run in (r for r in ss.get("cab_runs") or [] if r.get("room") != "living"):
        rows = [r for r in run["rows"]["base"] if r["id"] in by and r.get("s_mm") is not None]
        sink_positions = [r["s_mm"] for r in rows if by[r["id"]]["cab"]["kind"] == "sink"]
        rows.sort(key=lambda r: min((abs(r["s_mm"] - s) for s in sink_positions), default=0))
        for row in rows:
            ident = row["id"]
            place = by[ident]
            c = place.get("cab") or {}
            if ((target and target != ident) or ident in protected or not _in_zone(place, zone)
                    or c.get("kind") not in {"base", "drawer"} or c.get("mode") == "existing"):
                continue
            for product in products:
                try:
                    option = _dishwasher_parts(svc, before, place, product)
                except Invalid as exc:
                    blockage = str(exc)
                    continue
                if option is None:
                    blockage = "기존 하부장 한 칸의 폭 또는 깊이가 공식 설치 여유보다 작아요."
                    continue
                spec = svc._run_spec(run, by)
                original = next(m for m in spec["rows"]["base"] if m["id"] == ident)
                spec_row = {**original, **option,
                            "s_mm": round(row["s_mm"] + (c["outer_mm"]["w"] - option["outer_mm"]["w"]) / 2, 1)}
                spec["rows"]["base"] = [spec_row if m["id"] == ident else m for m in spec["rows"]["base"]]
                candidate, warnings, failure = _run_dishwasher(svc, room, before, spec, ident)
                if candidate is not None:
                    return candidate, spec, ident, warnings, product.name
                blockage = failure or blockage
    return None, None, None, [], blockage or "잠금과 설치 연결을 유지하면서 바꿀 수 있는 하부장 한 칸을 찾지 못했어요."


def _dining(svc, room, before, after, payload, zone):
    from .service import Invalid

    people = payload.get("people_count")
    if type(people) is not int or not 1 <= people <= 20:
        raise Invalid("식탁을 사용할 인원을 숫자로 알려 주세요")
    target = payload.get("target_id")
    rows = [p for p in before["scene_state"]["placements"] if p["sku"] == "decor:table" and
            p.get("hauni_design") and _in_zone(p, zone) and (not target or p["placement_id"] == target)]
    if len(rows) != 1:
        return [], "하우니가 놓은 식탁 하나를 골라 주세요." if rows else "이곳에는 하우니가 놓은 식탁이 없어요."
    old = rows[0]
    ident = old["placement_id"]
    if ident in locked_ids(before["scene_state"]):
        return [], "식탁의 잠금 상태를 먼저 확인해 주세요."
    if ident in attached_ids(before["scene_state"]):
        return [], "식탁에 연결된 가구나 조명을 유지하려면 설치 조건을 먼저 확인해 주세요."
    if router := (before["scene_state"].get("router") or {}).get("center_xz"):
        _, support = svc._surface_under(before, tuple(router))
        if support == ident:
            return [], "이 식탁 위 공유기의 설치 위치를 먼저 확인해 주세요."
    seats = household.dining_seats(people)
    w, d = TABLE_MM[min(TABLE_MM, key=lambda n: (n < seats, abs(n - seats)))]
    size = [w / 1000, TABLE_H_MM / 1000, d / 1000]
    if old["size_m"] == size:
        return [], "하우니가 놓은 식탁은 이미 그 인원에 맞는 크기예요."
    if not svc._edit_table(room, after, ident, size):
        return [], "지금 자리에서 식탁을 키우면 가구나 벽, 문 개폐 공간과 겹쳐요."
    updated = svc._find_placement(after, ident)
    if not _in_zone(updated, zone) or any(overlaps(foot(updated), lane) for lane in
                                       after["scene_state"].get("walkway_polygons_m") or []):
        return [], "지금 크기로 바꾸면 영역 경계를 벗어나거나 지정 통로와 겹쳐요."
    svc._rejudge_all(room, after)
    if svc.space_verdict(updated) == "no_fit":
        reason = next((r["label"] for r in updated.get("reasons") or [] if r["verdict"] == "no_fit"), None)
        return [], reason or "가구나 문 개폐 공간을 유지하는 크기로 바꿀 수 없어요."
    try:
        validate_survivors(before, after, [{"op": "move", "object_id": ident}])
    except Conflict as exc:
        return [], str(exc)
    return [{"kind": "dining.resize", "label": f"{seats}인 식탁 · 폭 {w:,} mm"}], f"하우니가 놓은 식탁을 {seats}인용으로 조정했어요."


def current_edit(svc, pid, action, payload, version, commit):
    from .service import Invalid

    room, before = svc.get_room(pid), svc.get_project(pid)
    if version != before["version"]:
        raise Conflict("기존 배치가 바뀌었어요. 미리보기를 다시 만들어 주세요.")
    zone = svc.get_zone(pid, payload["zone_id"]) if payload.get("zone_id") else None
    scene, changes, unknowns = copy.deepcopy(before), [], []
    spec = edited_bay = None
    if action == "current_style":
        changes, unknowns, message = _style(svc, room, scene, payload, zone)
    elif action == "add_dishwasher":
        scene, spec, edited_bay, unknowns, reason = _dishwasher(svc, room, before, payload, zone)
        message = reason
        if scene is not None:
            changes = [{"kind": "appliance.add", "label": reason}]
            message = f"하부장 한 칸에 {reason}을 놓았어요. 3D에서 확인해 주세요."
    elif action == "resize_dining":
        changes, message = _dining(svc, room, before, scene, payload, zone)
    else:
        raise Invalid("지금 배치에서 바꿀 항목을 골라 주세요.")
    if not changes:
        return {"ok": False, "can_apply": False, "changed": False, "message": message,
                "scene_state": None, "changes": [], "unknowns": unknowns,
                "warnings": [{"reason": text} for text in unknowns]}
    raw = json.dumps([action, changes, scene["scene_state"]], sort_keys=True, ensure_ascii=False)
    fingerprint = hashlib.sha256(raw.encode()).hexdigest()
    if commit and payload.get("expected_fingerprint") not in {None, fingerprint}:
        raise Conflict("확인한 미리보기와 계산 결과가 달라졌어요. 미리보기를 다시 만들어 주세요.")
    if commit:
        if zone and svc.get_zone(pid, zone["zone_id"]) != zone:
            raise Conflict("선택한 영역이 바뀌었어요. 다시 확인해 주세요.")
        if spec:
            scene, unknowns, failed = _run_dishwasher(svc, room, before, spec, edited_bay, commit=True)
            if failed:
                raise Conflict(failed)
        svc._asm_remember(before, scene, finishes=action == "current_style")
        saved = svc._save_project(scene, expected_version=version)
        svc._rebuild(pid)
        scene = saved
    return {"ok": True, "can_apply": not commit, "changed": commit, "undo": commit,
            "message": "지금 배치에 반영했어요." if commit else message,
            "scene_state": scene["scene_state"], "changes": changes, "unknowns": unknowns,
            "warnings": [{"reason": text} for text in unknowns], "fingerprint": fingerprint}
