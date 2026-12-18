"""하우니 한 영역 설계. 기존 장 배치·판정을 재사용하고 사본만 검토한다."""
from __future__ import annotations

import copy
import hashlib
import json
import math
import re

from recommender import style_ref
from recommender.runs import frame, preset_cfg, presets, to_s
from .kitchen_area import check_zone, foot, in_poly, poly_area, polygon_inside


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
        from .ai_photo_intent import read_photo_intent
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
        finish_only = re.search(
            r"(?:분위기|색(?:상)?|마감|재질)\s*만|(?:배치|위치)(?:는|를|도)?\s*(?:그대로|유지|바꾸지|건드리지)",
            prompt)
        mood = re.search(r"(?:사진|이\s*느낌)\s*(?:같은|과\s*같은|의)?\s*분위기", prompt)
        asks_for_layout = re.search(r"(?:배치|위치)(?:도|를|는)?\s*(?:다시|바꿔|변경|옮겨|해\s*줘)", prompt)
        intent = {} if confirmation else read_photo_intent(prompt)
        skus = list(draft.get("skus") or [])
        changes = {"remove_ids": [], "remove_skus": [], "keep_labels": [], "remove_labels": []}
        token, report = None, []
        preserve_scene = False
        if confirmation or intent.get("keep") or intent.get("remove"):
            room = self.get_room(pid)
            fingerprint = self._area_design_fingerprint(room, p, selected, {})
            binding = photo_turn_binding(fingerprint, prompt, photo, skus)
            edit = resolve_photo_targets(self, room, p, selected, skus, intent, binding, confirmation)
            if edit["status"] != "resolved":
                return {**result, **edit}
            intent, changes = edit["intent"], edit["changes"]
            preserve_scene = edit["has_scene"] and bool(edit["preserve_scene"] or changes["remove_ids"] or
                changes["remove_skus"] or edit["missing"] or edit["unavailable"])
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
        mode = intent.get("mode") or ("finish" if finish_only or (mood and not asks_for_layout) else "layout")
        layout = kitchen and mode == "layout" and not preserve_scene
        pending_empty = bool(changes.get("remove_skus") and not skus and not draft.get("existing"))
        scope = "plans" if not preserve_scene and not pending_empty and (layout or (
            kitchen and not draft.get("no_appliances") and (skus or draft.get("existing"))
            and not any(self._profile_members(p, selected).values()))) else "finishes"
        if scope == "finishes" and token:
            layout = False
        data = self._read_photo(photo)
        if data:
            ref = style_ref.validate(data)
            materials = ref.materialPreferences
            has_finishes = any(getattr(materials, part) for part in ("lower", "upper", "tall", "island", "counter", "floor"))
            has_layout = (ref.layoutPreferences.primary != "unknown" or ref.layoutPreferences.alternatives
                          or ref.tallUnitPreferences.block or ref.functionalZonePreferences.island_role not in ("unknown", "none"))
            if has_finishes or (layout and (has_layout or materials.backsplash)):
                applied = "배치 구성과 색·마감" if layout else "색·마감"
                note = f"사진에서 읽은 {applied}을 미리보기에서 확인해 보세요."
                if not kitchen and not finish_only:
                    note = "이 공간에서는 사진의 마감만 미리 볼 수 있어요."
                if report:
                    note = " / ".join([*report, f"사진의 {applied} 반영"])
                return {**result, "status": "ready", "mode": "layout" if layout else "finish",
                        "preview": scope, "reference": ref.model_dump(mode="json"), "message": note,
                        "object_changes": changes,
                        **({"photo_changes_token": token} if token else {})}
        return {**result, "status": "unreadable",
                "message": "사진에서 적용할 특징을 읽지 못했어요. 사진을 다시 첨부하거나 원하는 색·마감을 글로 알려 주세요."}

    def _photo_finish_cabinets(self, p, material, members, preserve=()):
        from recommender.cabinet import palette
        pal = palette()
        top = style_ref.nearest_finish(material.counter, pal["top"], material.counter_kind)
        used, labels = set(), []
        group_names = {"upper": "상부장", "lower": "하부장", "tall": "키큰장", "island": "아일랜드"}
        for group, ids in members.items():
            if not ids:
                continue
            panel = style_ref.nearest_finish(getattr(material, group), pal["panel"], getattr(material, group + "_kind"))
            finish = {}
            if panel and "cabinet" not in preserve:
                finish.update(front=panel["id"], body=panel["id"])
                labels.append(f"{group_names[group]} · {panel['label']}")
            if top and group in ("lower", "island") and "countertop" not in preserve:
                finish["top"] = top["id"]
                labels.append(f"{'아일랜드 상판' if group == 'island' else '상판'} · {top['label']}")
            if finish:
                self._cab_set_finish(p, ids, finish)
                used.update(ids)
        return used, labels

    def _photo_floor(self, material, kind=None):
        choice = style_ref.nearest_finish(material.floor, [
            {"id": f.id, "hex": t.hex, "kind": f.texture} for f in self.finishes
            if f.kind == "floor" for t in f.tones
        ], kind)
        return {"id": choice["id"], "tone": choice["hex"]} if choice else None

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
        if wanted.get("wall"):
            from worker.rooms import area_sides
            standing = self._standing(room or self.get_room(q["project_id"]), q)
            areas = [{"id": z["zone_id"], "polygon": z["polygon_m"]} for z in zones if len(z.get("polygon_m") or []) >= 3]
            sides = area_sides(standing.walls, areas)
            if not any(segment[2] == selected["zone_id"] for wall in sides.values() for segments in wall.values() for segment in segments):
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
            if not finishes.get("floor") and "floor" not in preserve and (floor := self._photo_floor(material, request.get("photo_floor_kind"))):
                finishes["floor"] = floor
            if not profile_id and selected["purpose"] == "kitchen":
                photo_ids, photo_labels = self._photo_finish_cabinets(q, material, self._profile_members(q, selected), preserve)
                if photo_ids:
                    assessment = self._profile_rejudge(room, before_finish, q, selected, photo_ids)
                    if assessment["installation"]["status"] == "check":
                        issues.append({"code": "installation_check", "level": "check", "label": "바꾼 장의 설치와 문 열림은 현장에서 확인해 주세요"})
        count = self._area_design_finishes(q, selected, finishes, room=room)
        if material and finishes.get("floor") and (assembly := self._asm(q)):
            from .reference_state import clear_reference_floor
            clear_reference_floor(assembly, selected["zone_id"])
        if profile_id:
            _, ids = self._asm_apply_profile(q, profile_id, selected,
                preserve_finishes=request.get("preserve_finishes"), preview=True)
            assessment = self._profile_rejudge(room, before_finish, q, selected, ids)
            if assessment["installation"]["status"] == "check":
                issues.append({"code": "installation_check", "level": "check", "label": "바꾼 장의 설치와 문 열림은 현장에서 확인해 주세요"})
        if removal and removal["remove_ids"] and not (profile_id or photo_ids):
            self._profile_rejudge(room, before_finish, q, selected, ())
        if action == "finishes" and not (count or profile_id or photo_ids or removal):
            raise Invalid("사진에서 이 영역에 적용할 수 있는 마감을 찾지 못했어요" if material else "영역에 적용할 벽지·바닥 마감을 골라 주세요")
        bad = zone_scene_issues(room, p, q, selected["polygon_m"])
        if bad:
            return {"ok": False, "zone_id": selected["zone_id"], "fingerprint": fingerprint, "issues": bad, "installation_status": "blocked"}
        out = {"ok": True, "preview": not commit, "zone_id": selected["zone_id"], "fingerprint": fingerprint,
               "issues": issues, "installation_status": "check" if issues else "ok", "preset": preset,
               "notes": ["기존 가구는 유지해요. 새 TV장만 영역 안에 추가해요."] if preset else []}
        if profile_id:
            out["notes"].append("장 마감과 부위별 선택을 함께 확인해요." if count else "선택한 영역의 장 마감이에요.")
        if removal:
            out["notes"].append("·".join(removal["remove_labels"]) + " 제외")
        if material and (count or photo_ids or profile_id):
            out["notes"].extend(["유지한 가전·가구의 위치와 치수는 그대로예요.", *photo_labels])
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
            if profile_id and not self._asm(p):
                q["scene_state"]["kitchen_assembly"]["assembly_id"] = self.db.next_id("asm")
        self._asm_remember(p, q, finishes=True)
        p["scene_state"] = q["scene_state"]
        self._save_project(p)
        result = self._rebuild(pid)
        return {**result, **out, "scene_state": p["scene_state"]}
