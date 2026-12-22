"""하우니 한 영역 설계. 기존 장 배치·판정을 재사용하고 사본만 검토한다."""
from __future__ import annotations

import copy
import hashlib
import json
import math

from recommender import style_ref
from recommender.runs import frame, preset_cfg, presets, to_s
from .kitchen_area import check_zone, foot, in_poly, poly_area, polygon_inside
from .service_asm_edit import PROFILE_FINISH_SLOTS


def inside_placement(placement, polygon):
    return bool(placement.get("center_xz") and placement.get("size_m")) and polygon_inside(foot(placement), polygon, tol=.02)


def object_placement(obj):
    return {"center_xz": [obj.position[0], obj.position[2]], "size_m": [obj.bbox_m.w, obj.bbox_m.h, obj.bbox_m.d],
            "yaw_rad": obj.yaw_rad + math.pi / 2}


def covered_for_paint(selected, zones):
    """areas.js covered와 같은 20 cm 격자. 작은 영역이 절반을 덮으면 렌더 대상에서 빠진다."""
    polygon = selected["polygon_m"]
    area = poly_area(polygon)
    others = [z["polygon_m"] for z in zones if z["zone_id"] != selected["zone_id"]
              and len(z.get("polygon_m") or []) >= 3 and poly_area(z["polygon_m"]) < area]
    if not others:
        return False
    xs, ys = [p[0] for p in polygon], [p[1] for p in polygon]
    n = hit = 0
    x = min(xs) + .1
    while x < max(xs):
        y = min(ys) + .1
        while y < max(ys):
            if in_poly((x, y), polygon):
                n += 1
                hit += any(in_poly((x, y), other) for other in others)
            y += .2
        x += .2
    return bool(n and hit / n >= .5)


def zone_source_issues(room, p, spec, polygon):
    """영역 밖 물건을 숨기거나 이동할 권한을 후보에 주지 않는다."""
    by = {x["placement_id"]: x for x in p["scene_state"]["placements"]}
    by.update({o.object_id: object_placement(o) for o in room.objects})
    for key in ("clear_objects", "reuse_ids"):
        for ident in spec.get(key) or []:
            if ident not in by or not inside_placement(by[ident], polygon):
                return [{"code": "out_of_area", "level": "no", "label": "선택 영역 밖 물건은 치우거나 설계 안으로 옮길 수 없어요", "id": ident}]
    return []


def zone_scene_issues(room, before, after, polygon):
    """생성뿐 아니라 기존 run 교체·삭제·이동도 본체 전체를 기준으로 검사한다."""
    b, a = before["scene_state"], after["scene_state"]
    old = {x["placement_id"]: x for x in b["placements"]}
    new = {x["placement_id"]: x for x in a["placements"]}
    geometry = ("sku", "center_xz", "yaw_rad", "size_m", "base_m", "drop_m", "env_m", "cab", "in_cab")
    for ident in old.keys() | new.keys():
        x, y = old.get(ident), new.get(ident)
        changed = x is None or y is None or any(x.get(k) != y.get(k) for k in geometry)
        if changed and ((x is not None and not inside_placement(x, polygon)) or (y is not None and not inside_placement(y, polygon))):
            return [{"code": "out_of_area", "level": "no", "label": "이 배치가 선택 영역 밖 가구를 바꿔요. 영역 안에서만 다시 설계해 주세요", "id": ident}]
    by = {o.object_id: object_placement(o) for o in room.objects}
    for ident in set(b.get("hidden_objects") or []) ^ set(a.get("hidden_objects") or []):
        if ident not in by or not inside_placement(by[ident], polygon):
            return [{"code": "out_of_area", "level": "no", "label": "선택 영역 밖 기존 가구는 그대로 유지해야 해요", "id": ident}]
    for key in ("hidden_walls", "hidden_openings", "wall_poses", "wall_heights", "opening_sizes", "sites"):
        if a.get(key) != b.get(key):
            return [{"code": "out_of_area", "level": "no", "label": "영역 설계에서 기존 벽·개구부·설비를 바꿀 수 없어요"}]
    return []


class AreaDesignMixin:
    def _area_photo_turn(self, pid, prompt, photo, draft, confirmation=None):
        from .ai_photo_intent import cabinet_finishes_only, read_photo_intent
        from .photo_object_changes import photo_turn_binding, resolve_photo_targets, seal_photo_token

        p = self.get_project(pid)
        base = {"type": "design_photo"}
        zone_id = draft.get("zone_id")
        selected = next((z for z in self.list_zones(pid) if z["zone_id"] == zone_id), None)
        if not selected:
            return {**base, "status": "needs_zone", "message": "사진을 적용할 영역을 골라 주세요."}
        result = {**base, "zone_id": zone_id, "zone_name": selected.get("name") or
                  {"kitchen": "주방", "living": "거실", "bedroom": "방"}.get(selected["purpose"], "선택 영역")}
        kitchen = selected["purpose"] == "kitchen"
        changes = {"remove_ids": [], "remove_skus": [], "keep_labels": [], "remove_labels": []}
        cabinet_only = not confirmation and cabinet_finishes_only(prompt)
        use_pins = cabinet_only or kitchen or not prompt
        pinned = self._read_photo(photo, prompt=prompt, pins=True) if use_pins else None
        if cabinet_only or (not prompt and pinned and pinned.get("photoSpace") == "kitchen"
                            and any(self._photo_cabinet_members(p, selected).values())):
            return self._cabinet_photo_turn(selected, pinned)
        intent = {} if confirmation else read_photo_intent(prompt)
        skus = list(draft.get("skus") or [])
        token, report = None, []
        preserve_scene = False
        keep_ids = []
        room = None
        if confirmation or intent.get("keep") or intent.get("remove"):
            room = self.get_room(pid)
            fingerprint = self._area_design_fingerprint(room, p, selected, {})
            binding = photo_turn_binding(fingerprint, prompt, photo, skus)
            edit = resolve_photo_targets(self, room, p, selected, skus, intent, binding, confirmation)
            if edit["status"] != "resolved":
                return {**result, **edit}
            intent, changes = edit["intent"], edit["changes"]
            preserve_scene = edit["has_scene"] and bool(intent.get("remove") and (
                changes["remove_ids"] or changes["remove_skus"] or edit["missing"] or edit["unavailable"]
                or edit["preserve_scene"]))
            keep_ids = edit["kept_ids"]
            if changes["remove_ids"] or changes["remove_skus"]:
                token = seal_photo_token("changes", scene=fingerprint, **changes)
            for sku in changes["remove_skus"]:
                skus.remove(sku)
            if changes["keep_labels"]:
                report.append("·".join(changes["keep_labels"]) + " 유지")
            if changes["remove_labels"]:
                report.append("·".join(changes["remove_labels"]) + " 제외")
            if edit["missing"]:
                report.append("현재 영역·담은 가전에서 찾지 못함 · " + "·".join(edit["missing"]))
            if edit["unavailable"]:
                report.append("고정되거나 연결된 물건 유지 · " + "·".join(edit["unavailable"]))
        mode = intent.get("mode") or "layout"
        layout = kitchen and mode == "layout" and not preserve_scene
        pending_empty = bool(changes.get("remove_skus") and not skus and not draft.get("existing"))
        needs_arrangement = False
        if not layout and not preserve_scene and kitchen and not draft.get("no_appliances") and (skus or draft.get("existing")):
            room = room or self.get_room(pid)
            needs_arrangement = not self._has_kitchen_arrangement(room, p, selected)
        scope = "plans" if not preserve_scene and not pending_empty and (layout or needs_arrangement) else "finishes"
        if scope == "finishes" and token:
            layout = False
        data = pinned if use_pins else self._read_photo(photo, prompt=prompt)
        if data:
            ref = style_ref.validate(data)
            materials = ref.materialPreferences
            has_finishes = any(getattr(materials, part) for part in (
                "lower", "upper", "tall", "island", "counter", "side", "upper_side", "lower_side", "tall_side",
                "island_counter", "island_side", "wall", "floor"))
            geometry = ref.layoutPreferences
            has_layout = (geometry.primary != "unknown" or geometry.alternatives or geometry.island_aspect_ratio
                          or geometry.island_length_share or ref.tallUnitPreferences.block
                          or ref.functionalZonePreferences.island_role not in ("unknown", "none"))
            if has_finishes or (layout and (has_layout or materials.backsplash)):
                applied = "배치 구성과 색·마감" if layout else "색·마감"
                note = f"사진에서 읽은 {applied}을 미리보기에서 확인해 보세요."
                if not kitchen and mode != "finish":
                    note = "이 공간에서는 사진의 마감만 미리 볼 수 있어요."
                if report:
                    note = " / ".join([*report, f"사진의 {applied} 반영"])
                return {**result, "status": "ready", "mode": "layout" if layout else "finish",
                        "preview": scope, "reference": ref.model_dump(mode="json"), "message": note,
                        "object_changes": changes,
                        **({"keep_ids": keep_ids} if layout and keep_ids else {}),
                        **({"photo_changes_token": token} if token else {})}
        return {**result, "status": "unreadable",
                "message": "사진에서 적용할 특징을 읽지 못했어요. 사진을 다시 첨부하거나 원하는 색·마감을 글로 알려 주세요."}

    @staticmethod
    def _cabinet_photo_turn(zone, data):
        out = {"type": "design_photo", "zone_id": zone["zone_id"],
               "zone_name": zone.get("name") or ("주방" if zone["purpose"] == "kitchen" else "선택 영역")}
        if not data or (data.get("photoSpace") and not data.get("photoPins")):
            return {**out, "status": "unreadable", "message": "사진 속 가구 마감을 읽지 못했어요. 같은 사진으로 다시 시도할 수 있어요."}
        ref = style_ref.validate(data)
        return {**out, "status": "ready", "mode": "finish", "preview": "finishes", "area_action": "cabinet_finishes",
                "reference": ref.model_dump(mode="json"),
                "object_changes": {"remove_ids": [], "remove_skus": [], "keep_labels": [], "remove_labels": []},
                "message": "사진에서 찍은 핀의 색으로 기존 장의 도어·상판·측판을 미리 보여 드려요."}

    def _has_kitchen_arrangement(self, room, project, zone):
        polygon = zone["polygon_m"]
        state = project["scene_state"]
        if any(self._profile_members(project, zone).values()) or any(
                self._cat(item["sku"]) and inside_placement(item, polygon) for item in state["placements"]):
            return True
        hidden = set(state.get("hidden_objects") or ())
        return any(obj.object_id not in hidden and
                   (obj.plan_builtin or obj.category in {"sink", "stove", "refrigerator", "dishwasher", "oven"})
                   and inside_placement(object_placement(obj), polygon) for obj in room.objects)

    def _photo_finish_cabinets(self, p, material, members, preserve=(), *, pin_colors=False):
        from recommender.cabinet import palette
        pal = palette()
        used, labels = set(), []
        by_id = {x["placement_id"]: x["cab"] for x in p["scene_state"]["placements"] if x.get("cab")} if pin_colors else {}
        group_names = {"upper": "상부장", "lower": "하부장", "tall": "키큰장", "island": "아일랜드"}

        def choose(field, palette_group):
            kind = getattr(material, field + "_kind")
            color = getattr(material, field)
            if pin_colors:
                kind = {"mirror": "gloss", "glass": "gloss", "steel": "metal"}.get(kind, kind)
                return style_ref.nearest_finish(color, pal[palette_group], kind)
            return style_ref.nearest_photo_finish(color, pal[palette_group], kind)

        for group, ids in members.items():
            if not ids:
                continue
            island = group == "island"
            finish, sampled = {}, {}
            if "cabinet" not in preserve:
                if panel := choose(group, "panel"):
                    finish.update(front=panel["id"], body=panel["id"])
                    sampled["front"] = getattr(material, group)
                    labels.append(f"{group_names[group]} 도어 · {panel['label']}")
                side_field = group + "_side" if pin_colors or island else "side"
                if side := choose(side_field, "side"):
                    finish["side"] = side["id"]
                    sampled["side"] = getattr(material, side_field)
                    labels.append(f"{group_names[group]} 측판 · {side['label']}")
            if group in ("lower", "island") and "countertop" not in preserve:
                top_field = "island_counter" if island and (pin_colors or material.island_counter) else "counter"
                if top := choose(top_field, "top"):
                    finish["top"] = top["id"]
                    sampled["top"] = getattr(material, top_field)
                    labels.append(f"{'아일랜드 상판' if island else '상판'} · {top['label']}")
            if finish:
                self._cab_set_finish(p, ids, finish)
                if pin_colors:
                    for ident in ids:
                        by_id[ident].setdefault("finish_tints", {}).update(
                            {slot: {"id": finish[slot], "hex": color.upper()} for slot, color in sampled.items()})
                used.update(ids)
        return used, labels

    def _photo_cabinet_members(self, project, zone):
        state = project["scene_state"]
        members = self._profile_members(project, zone)
        hidden = set(state.get("hidden_objects") or ())
        assigned = {ident for ids in members.values() for ident in ids}
        for x in state["placements"]:
            if ((x.get("cab") or {}).get("kind") == "island_storage" and x["placement_id"] not in hidden
                    and x.get("planning_zone_id") in (None, zone["zone_id"])
                    and x["placement_id"] not in assigned and inside_placement(x, zone["polygon_m"])):
                members["island"].append(x["placement_id"])
        return members

    def _area_cabinet_finishes(self, room, project, zone, request, commit):
        """사진의 가구 표면 세 곳만 칠한다. 배치·설치 판정·벽·바닥은 읽기 전용이다."""
        from recommender.cabinet import palette
        from worker.cabinet_parts import cabinet_layout
        from worker.glb import finish_role
        from .accounts import Conflict
        from .service import Invalid

        data = request.get("photo_materials")
        if not data or request.get("photo_changes_token"):
            raise Invalid("사진을 첨부해 기존 주방장의 마감만 미리 봐 주세요.")
        material = style_ref.Materials.model_validate(data)
        fingerprint = self._area_design_fingerprint(room, project, zone, request)
        if commit and request.get("expected_fingerprint") != fingerprint:
            raise Conflict("영역·가구·마감 조건이 바뀌었어요. 미리보기를 다시 만들어 주세요")

        edited = copy.deepcopy(project)
        state = edited["scene_state"]
        members = self._photo_cabinet_members(edited, zone)
        by_id = {x["placement_id"]: x["cab"] for x in state["placements"] if x.get("cab")}

        joined_tops = set()
        for run in (state.get("kitchen_assembly") or {}).get("runs", []):
            bases = [row for row in run.get("cabinets", []) if row.get("tier") == "base" and row.get("placement_id") in by_id]
            for top in (run.get("finishes") or {}).get("countertops", []):
                if top.get("box"):
                    host = next((row for row in bases if top["s0"] - .5 <= row["s0"] < top["s1"] - .5), None)
                    if host:
                        joined_tops.add(host["placement_id"])

        def visible_slots(ident):
            cab = by_id[ident]
            # Use the same part names and roles as the renderer, including waterfall panels.
            layout = cabinet_layout(cab)
            slots = set()
            if layout is None and cab["kind"] in ("island_storage", "corner"):
                # Two models are drawn as full cabinets in cabinet.js and use an export proxy.
                slots.update(("front", "side"))
                if (cab.get("parts") or {}).get("counter") and not (cab.get("asm") or {}).get("counter"):
                    slots.add("top")
            parts = (layout or {}).get("parts", []) + (cab.get("worktop_extension_parts") or [])
            sample = {**cab, "finish": {**cab["finish"], "side": "stone_white"}}
            for part in parts:
                role = part.get("role", "top")
                group, _ = finish_role(sample, role, part["name"])
                if group in ("side", "top"):
                    slots.add(group)
                elif role == "front":
                    slots.add("front")
            if ident in joined_tops:
                slots.add("top")
            return slots

        group_names = {"upper": "상부장", "lower": "하부장", "tall": "키큰장", "island": "아일랜드"}
        slot_names = {"front": "도어", "top": "상판", "side": "측판"}
        observations = {
            "upper": {"front": "upper", "side": "upper_side"},
            "lower": {"front": "lower", "top": "counter", "side": "lower_side"},
            "tall": {"front": "tall", "side": "tall_side"},
            "island": {"front": "island", "top": "island_counter", "side": "island_side"},
        }
        notes = ["가구의 위치·회전·치수와 가전 연결을 유지하고 도어·상판·측판만 바꿔요."]
        surfaces = []
        changed = False
        preserve = set(request.get("preserve_finishes") or ())
        for group, fields in observations.items():
            slots_by_id = {i: visible_slots(i) for i in members[group]}
            for slot, field in fields.items():
                color = getattr(material, field)
                if not color or ("countertop" if slot == "top" else "cabinet") in preserve:
                    continue
                targets = [i for i, slots in slots_by_id.items() if slot in slots]
                if not targets:
                    notes.append(f"{group_names[group]} {slot_names[slot]} · 이 영역에 해당 모델 부위 없음")
                    continue
                kind = getattr(material, field + "_kind")
                options = palette()["panel" if slot == "front" else slot]
                for ident in targets:
                    cab = by_id[ident]
                    current = cab["finish"].get(slot)
                    if kind == "unknown":
                        finish = next((option for option in options if option["id"] == current), None)
                        if not finish:
                            finish = style_ref.nearest_photo_finish(color, options)
                    else:
                        catalog_kind = {"tile": "stone", "steel": "metal", "mirror": "gloss", "glass": "gloss"}.get(kind, kind)
                        finish = style_ref.nearest_finish(color, options, catalog_kind)
                    if not finish:
                        continue
                    tint = {"id": finish["id"], "hex": color.upper()}
                    tints = cab.setdefault("finish_tints", {})
                    changed |= current != finish["id"] or tints.get(slot) != tint
                    cab["finish"][slot], tints[slot] = finish["id"], tint
                    surfaces.append({"group": group, "slot": slot, "id": ident, "hex": tint["hex"],
                                     "finish": finish["label"], "kind": finish["kind"]})
                if any(row["group"] == group and row["slot"] == slot for row in surfaces):
                    notes.append(f"{group_names[group]} {slot_names[slot]} · {color.upper()}")
        if not surfaces:
            notes.append("사진에서 읽은 색과 일치하는 기존 가구 표면을 찾지 못했어요.")
        out = {"ok": True, "preview": not commit, "zone_id": zone["zone_id"], "fingerprint": fingerprint,
               "notes": notes, "issues": [], "surface_finishes": surfaces, "can_apply": changed, "scene_state": state}
        if not commit or not changed:
            return out
        if (self.get_project(project["project_id"])["version"] != project["version"]
                or self.get_zone(project["project_id"], zone["zone_id"]) != zone
                or self.get_room(project["project_id"]) != room):
            raise Conflict("영역·가구 조건이 바뀌었어요. 미리보기를 다시 만들어 주세요")
        self._asm_remember(project, edited)
        self._save_project(edited)
        return {**self._rebuild(project["project_id"]), **out}

    def _photo_candidate_materials(self, q, zone, material, area_finishes, floor_kind):
        """후보에 보이는 실제 장 마감과 적용될 바닥·벽을 사진 관찰값에 대조한다."""
        from recommender.cabinet import palette
        pal = {group: {f["id"]: f for f in palette()[group]} for group in ("panel", "top", "side")}
        cabinets = {x["placement_id"]: x["cab"] for x in q["scene_state"]["placements"] if x.get("cab")}
        groups = {group: [cabinets[i] for i in ids if cabinets[i]["kind"] not in ("filler", "end_panel")]
                  for group, ids in self._profile_members(q, zone).items()}
        rows = []

        def compare(field, label, kind, rendered, weight=1):
            color = getattr(material, field)
            if not color and kind in (None, "unknown"):
                return
            width = sum(span for _, span in rendered)
            score = (sum(style_ref.photo_finish_match(color, kind, f) * span for f, span in rendered) / width
                     if width else 0.)
            rows.append({"surface": field, "label": label, "score": round(score, 3), "weight": weight,
                         "finishes": sorted({f["label"] for f, _ in rendered if f})})

        def cabinet_finishes(group, part, source):
            return [(pal[source].get(c["finish"].get(part), {}), c["outer_mm"]["w"])
                    for c in groups[group]
                    if part != "top" or c["kind"] == "counter" or c["parts"].get("counter")]

        for field, label in (("lower", "하부장"), ("upper", "상부장"), ("tall", "키큰장"), ("island", "아일랜드 전면")):
            compare(field, label, getattr(material, field + "_kind"), cabinet_finishes(field, "front", "panel"))
        for field, label, group, part in (
            ("counter", "벽면 상판", "lower", "top"), ("side", "벽면 장 측판", "lower", "side"),
            ("island_counter", "아일랜드 상판", "island", "top"), ("island_side", "아일랜드 측판", "island", "side"),
        ):
            rendered = cabinet_finishes(group, part, part)
            # 워터폴 측판은 3D에서 상판과 같은 돌로 이어진다.
            if field == "island_side" and ((q["scene_state"].get("kitchen_assembly") or {}).get("island") or {}).get("shape") == "waterfall":
                rendered = cabinet_finishes("island", "top", "top")
            compare(field, label, getattr(material, field + "_kind"), rendered, 2 if group == "island" else 1)
        for field, label, state_key, kind in (
            ("wall", "벽", "room_finishes", material.wall_kind),
            ("floor", "바닥", "room_floors", floor_kind),
        ):
            applied = area_finishes.get(field) or (q["scene_state"].get(state_key) or {}).get(zone["zone_id"])
            rendered = []
            if applied:
                finish = self.get_finish(applied["id"])
                rendered = [({"label": finish.name, "hex": applied.get("tone"), "kind": finish.texture}, 1)]
            compare(field, label, kind, rendered)
        return rows

    def _photo_area_finishes(self, room, p, selected, material, finishes=None, preserve=(), floor_kind=None):
        """Map visible tones to supported zone surfaces. Keep manual finish choices."""
        wanted = dict(finishes or {})
        zones = self.list_zones(p["project_id"])
        if covered_for_paint(selected, zones):
            return wanted
        for surface, kind in (("wall", material.wall_kind), ("floor", floor_kind)):
            color = getattr(material, surface)
            if not color or wanted.get(surface) or surface in preserve:
                continue
            if surface == "wall" and not self._zone_wall_can_paint(room, p, selected, zones):
                continue
            choice = style_ref.nearest_photo_finish(color, [
                {"id": f.id, "hex": t.hex, "kind": f.texture} for f in self.finishes
                if f.kind == surface for t in f.tones
            ], "stone" if kind == "tile" else kind)
            if choice:
                wanted[surface] = {"id": choice["id"], "tone": choice["hex"]}
        return wanted

    def _zone_wall_can_paint(self, room, p, selected, zones):
        from worker.rooms import area_sides
        areas = [{"id": z["zone_id"], "polygon": z["polygon_m"]} for z in zones if len(z.get("polygon_m") or []) >= 3]
        sides = area_sides(self._standing(room, p).walls, areas)
        return any(segment[2] == selected["zone_id"]
                   for wall in sides.values() for segments in wall.values() for segment in segments)

    def _area_design_fingerprint(self, room, p, selected, request):
        from .service_plans import REVISION_SKIP
        from recommender.design_profile import groups
        profile_id = request.get("design_profile_id")
        data = {"version": 1, "zone": selected, "room": room.model_dump(mode="json"),
                "scene": {k: v for k, v in p["scene_state"].items() if k not in REVISION_SKIP},
                "home": p.get("home"), "request": {k: v for k, v in request.items() if k != "expected_fingerprint"},
                "presets": presets()["by_id"], "finishes": [f.model_dump(mode="json") for f in self.finishes],
                "profile_groups": groups(self._design_profile(profile_id)) if profile_id else None}
        return hashlib.sha256(json.dumps(data, ensure_ascii=False, sort_keys=True, default=str).encode()).hexdigest()

    def _area_design_finishes(self, q, selected, finishes, room=None):
        from .service import Invalid
        wanted = {kind: req for kind, req in (finishes or {}).items() if req is not None}
        if not wanted:
            return 0
        zones = self.list_zones(q["project_id"])
        if covered_for_paint(selected, zones):
            raise Invalid("겹친 하위 영역 때문에 이 영역의 마감 적용은 지원하지 않아요. 마감할 영역을 명확히 선택하거나 표시해 주세요")
        if wanted.get("wall") and not self._zone_wall_can_paint(room or self.get_room(q["project_id"]), q, selected, zones):
            raise Invalid("선택 영역 안에 마감을 적용할 실제 벽면이 없어요. 바닥 마감만 고르거나 벽에 닿는 영역을 선택해 주세요")
        count = 0
        for kind, req in wanted.items():
            f = self.get_finish(req["id"])
            if f.kind != kind or kind not in ("wall", "floor"):
                raise Invalid("선택한 마감재의 벽·바닥 용도가 달라요")
            try:
                tone = f.tone(req.get("tone"))
            except ValueError as e:
                raise Invalid(str(e)) from None
            key = "room_finishes" if kind == "wall" else "room_floors"
            q["scene_state"].setdefault(key, {})[selected["zone_id"]] = {"id": f.id, "tone": tone.hex}
            count += 1
        return count

    def _area_living_scene(self, room, p, selected):
        """등록 TV장만 실제 벽 구간에서 비교. 기존 가구를 자동으로 치우지 않는다."""
        from .service_design import LIVING_PRESETS
        from .service import Invalid
        polygon = selected["polygon_m"]
        existing = {x["placement_id"] for x in p["scene_state"]["placements"]}
        choices, last = [], []
        # Reuse TV/sofa preference only after restricting the objects and walls.
        local_room = room.model_copy(update={"objects": [o for o in room.objects if inside_placement(object_placement(o), polygon)]})
        preferred, _, at = self._tv_wall(local_room, p)
        for option in self._planning_wall_options(room, p, selected):
            wid = option["wall_id"]
            info = self._wall_info(room, wid, p)
            fr = frame(info)
            for preset in LIVING_PRESETS:
                width = preset_cfg(preset)["outer_mm"]["w"]
                for lo, hi in option["ranges_mm"]:
                    if hi - lo < width:
                        continue
                    positions = [lo, hi - width, (lo + hi - width) / 2]
                    if at is not None and wid == preferred:
                        positions.insert(0, max(lo, min(hi - width, to_s(fr, at)[0] - width / 2)))
                    for start in dict.fromkeys(round(x, 1) for x in positions):
                        q = copy.deepcopy(p)
                        spec = {"wall_id": wid, "room": "living", "rows": {"base": [{"preset": preset}], "wall": []},
                                "start_mm": {"base": start, "wall": start}}
                        try:
                            rep = self._run_apply(room, q, spec, commit=False)
                        except Invalid:
                            continue
                        issues = [i for i in rep["issues"] if i["level"] == "no"]
                        fresh = [x for x in q["scene_state"]["placements"] if x["placement_id"] not in existing]
                        issues += zone_scene_issues(room, p, q, polygon)
                        if not fresh or issues:
                            last = issues or last
                            continue
                        # Hardware/TV model fixation is not verified by a visual preset.
                        checks = [i for i in rep["issues"] if i["level"] == "check"]
                        checks.append({"code": "fixing_check", "level": "check", "label": "TV·장 고정과 배선·실측 치수는 설치 확인이 필요해요"})
                        # Feasible candidates first, then passage checks, then width/alignment.
                        choices.append(((len(checks), wid != preferred, -width, wid, start, preset), q, checks, preset))
        if not choices:
            return None, last or [{"code": "no_space", "level": "no", "label": "선택 거실 영역 안에 기존 가구와 문·통로를 유지하며 놓을 TV장이 없어요. 직접 배치하거나 영역을 확인해 주세요"}], None
        _, q, issues, preset = min(choices, key=lambda c: c[0])
        if "hidden_objects" not in p["scene_state"] and not q["scene_state"].get("hidden_objects"):
            q["scene_state"].pop("hidden_objects", None)
        return q, issues, preset

    def area_design(self, pid, request, commit=False):
        from .service import Invalid
        from .accounts import Conflict
        room, p = self.get_room(pid), self.get_project(pid)
        selected = self.get_zone(pid, request["zone_id"])
        why = check_zone(room, selected["polygon_m"])
        if why:
            raise Invalid(why)
        action = request["action"]
        profile_id = request.get("design_profile_id")
        generated = request.get("generated_design")
        if generated:
            from .generated_kitchen_design import clean_design
            if profile_id or action != "finishes" or selected["purpose"] != "kitchen":
                raise Invalid("생성 디자인 마감은 선택한 주방 영역에만 적용해 주세요")
            try:
                generated = clean_design(generated)
            except ValueError:
                raise Invalid("생성한 부위별 디자인 조건을 다시 확인해 주세요") from None
        if any(request.get(k) for k in (*PROFILE_FINISH_SLOTS, "photo_finish_samples")) and (not (profile_id or generated) or action != "finishes"):
            raise Invalid("부위별 마감을 적용할 주방 디자인 프로필을 선택해 주세요")
        if action == "cabinet_finishes":
            return self._area_cabinet_finishes(room, p, selected, request, commit)
        if profile_id and (action != "finishes" or selected["purpose"] != "kitchen"):
            raise Invalid("장 마감 프로필은 주방 영역의 마감 미리보기에서만 쓸 수 있어요")
        fingerprint = self._area_design_fingerprint(room, p, selected, request)
        if commit and request.get("expected_fingerprint") != fingerprint:
            raise Conflict("영역·가구·설비 조건이나 선택이 바뀌었어요. 미리보기를 다시 만들어 주세요")
        if action == "tv_storage" and selected["purpose"] != "living":
            raise Invalid("TV장 자동 배치는 거실 영역에서만 지원해요. 이 공간은 가구를 골라 직접 배치해 주세요")
        issues, preset = [], None
        if action == "tv_storage":
            q, issues, preset = self._area_living_scene(room, p, selected)
            if q is None:
                return {"ok": False, "zone_id": selected["zone_id"], "fingerprint": fingerprint, "issues": issues, "installation_status": "blocked"}
        elif action == "finishes":
            q = copy.deepcopy(p)
        else:
            raise Invalid("지원하지 않는 영역 설계예요")
        removal = None
        if token := request.get("photo_changes_token"):
            from .photo_object_changes import apply_photo_removals, open_photo_token
            removal = open_photo_token(token, "changes")
            current = self._area_design_fingerprint(room, p, selected, {})
            if not removal or removal["scene"] != current:
                raise Conflict("영역·가구 조건이 바뀌었어요. 사진 요청부터 다시 미리 봐 주세요")
            if action != "finishes" or not request.get("photo_materials"):
                raise Invalid("사진과 함께 요청한 제외는 같은 영역의 마감 미리보기에서 적용해 주세요")
            if not apply_photo_removals(self, room, q, selected, removal["remove_ids"]):
                raise Conflict("선택한 물건을 지금 영역에서 제외할 수 없어요. 다시 미리 봐 주세요")
        before_finish = copy.deepcopy(q) if removal and removal["remove_ids"] else p
        finishes = dict(request.get("finishes") or {})
        material = request.get("photo_materials")
        preserve = request.get("preserve_finishes") or []
        photo_ids, photo_labels = set(), []
        if material:
            material = style_ref.Materials.model_validate(material)
            finishes = self._photo_area_finishes(room, q, selected, material, finishes, preserve,
                                                request.get("photo_floor_kind"))
            if not profile_id and selected["purpose"] == "kitchen":
                photo_ids, photo_labels = self._photo_finish_cabinets(q, material, self._profile_members(q, selected), preserve)
                if photo_ids:
                    assessment = self._profile_rejudge(room, before_finish, q, selected, photo_ids)
                    if assessment["installation"]["status"] == "check":
                        issues.append({"code": "installation_check", "level": "check", "label": "바꾼 장의 설치와 문 열림은 현장에서 확인해 주세요"})
        count = self._area_design_finishes(q, selected, finishes, room=room)
        if material and (assembly := self._asm(q)):
            from .reference_state import clear_reference_floor, tint_reference_backsplash
            if finishes.get("floor"):
                clear_reference_floor(assembly, selected["zone_id"])
            if (material.backsplash and "wall" not in preserve and not (request.get("finishes") or {}).get("wall")
                    and tint_reference_backsplash(assembly, selected["zone_id"], material.backsplash)):
                photo_labels.append("선택 영역의 벽 타일 마감 반영")
        if profile_id:
            _, ids = self._asm_apply_profile(q, profile_id, selected,
                preserve_finishes=request.get("preserve_finishes"), preview=True, finish_ids=request)
            assessment = self._profile_rejudge(room, before_finish, q, selected, ids)
            if assessment["installation"]["status"] == "check":
                issues.append({"code": "installation_check", "level": "check", "label": "바꾼 장의 설치와 문 열림은 현장에서 확인해 주세요"})
        if generated:
            from .generated_kitchen_design import apply_design
            from recommender.assembly import new_assembly
            ids = {i for rows in self._profile_members(q, selected).values() for i in rows}
            if not ids:
                raise Invalid("선택한 영역 안에 마감을 적용할 장이 없어요. 먼저 배치안을 만들어 주세요")
            if self._asm(q) is None:
                q["scene_state"]["kitchen_assembly"] = new_assembly("asm_new")
            report = apply_design(self, room, q, {**request, "scope": "kitchen", "generated_design": generated},
                                  placement_ids=ids, source_project=p, finish_only=True)
            assessment = self._profile_rejudge(room, before_finish, q, selected, ids, generated_visuals=True)
            issues.extend({"code": "generated_design_detail", "level": "check", "label": text} for text in report["unavailable"])
            issues.extend(report["checks"])
            if assessment["installation"]["status"] == "check":
                issues.append({"code": "installation_check", "level": "check", "label": "바꾼 장과 조명의 설치 조건은 현장에서 확인해 주세요"})
        if removal and removal["remove_ids"] and not (profile_id or photo_ids):
            self._profile_rejudge(room, before_finish, q, selected, ())
        if action == "finishes" and not (count or profile_id or generated or photo_labels or removal):
            raise Invalid("사진에서 이 영역에 적용할 수 있는 마감을 찾지 못했어요" if material else "영역에 적용할 벽지·바닥 마감을 골라 주세요")
        bad = zone_scene_issues(room, p, q, selected["polygon_m"])
        if bad:
            return {"ok": False, "zone_id": selected["zone_id"], "fingerprint": fingerprint, "issues": bad, "installation_status": "blocked"}
        out = {"ok": True, "preview": not commit, "zone_id": selected["zone_id"], "fingerprint": fingerprint,
               "issues": issues, "installation_status": "check" if issues else "ok", "preset": preset,
               "notes": ["기존 가구는 유지해요. 새 TV장만 영역 안에 추가해요."] if preset else []}
        if generated:
            out["generated_design_report"] = report
            out["notes"].extend([generated["label"], generated["rationale"], *report["unavailable"]])
        if profile_id:
            out["notes"].append("장 마감과 부위별 선택을 함께 확인해요." if count else "선택한 영역의 장 마감이에요.")
        if removal:
            out["notes"].append("·".join(removal["remove_labels"]) + " 제외")
        if material and (count or photo_labels or profile_id):
            out["notes"].extend(["유지한 가전·가구의 위치와 치수는 그대로예요.", *photo_labels])
            for part, label in (("wall", "벽"), ("floor", "바닥")):
                if finishes.get(part):
                    out["notes"].append(f"선택 영역의 {label} 마감 반영")
        elif material and removal:
            out["notes"].append("이 영역에 적용할 사진 마감이 없어 기존 마감을 유지했어요.")
        if request.get("reference_id"):
            out["notes"].append("이 공간의 레퍼런스 형상 자동 적용은 지원하지 않아요. 등록 가구와 선택 마감만 반영해요.")
        if not commit:
            return {**out, "scene_state": q["scene_state"]}
        # Generic living runs have new ids, but they do not own the existing
        # kitchen assembly. Renumber the new run without marking that kitchen
        # applied or assigning it another assembly id.
        if action == "tv_storage":
            self._renumber(q, keep_assembly=True)
        else:
            latest = self.get_project(pid)
            if (latest["version"] != p["version"] or self.get_zone(pid, selected["zone_id"]) != selected
                    or self.get_room(pid) != room):
                raise Conflict("영역·가구·설비 조건이 바뀌었어요. 미리보기를 다시 만들어 주세요")
            if (profile_id or generated) and not self._asm(p):
                q["scene_state"]["kitchen_assembly"]["assembly_id"] = self.db.next_id("asm")
        self._asm_remember(p, q, finishes=True, replace_lights=bool(generated))
        p["scene_state"] = q["scene_state"]
        self._save_project(p)
        result = self._rebuild(pid)
        return {**result, **out, "scene_state": p["scene_state"]}
