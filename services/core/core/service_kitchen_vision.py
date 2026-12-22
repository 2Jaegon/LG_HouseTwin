"""Connect Hauni's final design step to the existing candidate and install contracts."""
from __future__ import annotations

import copy
from itertools import islice
import json
import math

from recommender import cabinet, design_profile, kitchen_palette
from recommender.appliance_motion import scene_obstacles
from recommender.autofill import zones
from recommender.layout_score import score
from recommender.runs import frame

from .generated_kitchen_design import clean_design
from . import ai_kitchen_vision as vision
from .decor import is_flat
from .hauni_scope import check as scope_check
from .kitchen_design import island_program
from .kitchen_vision_geometry import (
    ISLAND_ROLES, PHOTO_FINISH_FEATURES, PHOTO_LAYOUT_FEATURES, align_fridge_door, authored_issues,
    authored_spec, increase_island_work_clearance, inset_collision_at_run_end, mixed_island_proposals,
    normalize_layout_label, reference_features, reference_match,
)
from .service_furniture_review import apply_review


def _profiles():
    return {p["profile_id"]: p for p in design_profile.profiles() if p.get("ready_for_preview") is not False}


def _profile_choices(profiles):
    return [{"profile_id": key, "label": _profile_label(p), "tags": p["tags"],
             "materials": design_profile.groups(p), "requirements": p.get("scope_constraints")}
            for key, p in profiles.items()]


def _profile_label(profile):
    return profile.get("label") or kitchen_palette.get(profile["palette_id"])["label"]


def _finish_choices():
    return {family: [{k: finish[k] for k in ("id", "label", "hex", "kind")} for finish in cabinet.palette()[family]]
            for family in ("panel", "top")}


def _observed_features(analysis):
    result = {key: analysis[key] for key in PHOTO_LAYOUT_FEATURES if analysis.get(key)}
    choices = _finish_choices()
    panel_ids = {item["id"] for item in choices["panel"]}
    top_ids = {item["id"] for item in choices["top"]}
    for key in PHOTO_FINISH_FEATURES:
        value = analysis.get(key)
        if value in (panel_ids if key.endswith("_front_id") else top_ids):
            result[key] = value
    return result


def _uploaded_photo(service, image):
    try:
        return vision.upload(image)
    except ValueError as error:
        raise service._invalid(str(error)) from None


def _photos(service, words, image):
    photos = vision.library_photos(service, set(design_profile.tags_for(words)))
    if image:
        uploaded = _uploaded_photo(service, image)
        photos = [uploaded, *(photo for photo in photos if photo.data != uploaded.data)]
    return photos


def corner_pairs(walls):
    pairs = []
    for i, wall in enumerate(walls):
        if not wall["ranges_mm"]:
            continue
        for other in walls[i+1:]:
            if not other["ranges_mm"] or abs(sum(a*b for a, b in zip(wall["inward_xz"], other["inward_xz"]))) > .3:
                continue
            points = []
            for row in (wall, other):
                spans = (row.get("free_runs_mm") or {}).get("base") or row["ranges_mm"]
                points.append([(i, side, [a + (b-a)*length/row["length_mm"]
                                          for a, b in zip(row["start_xz"], row["end_xz"])])
                               for i, span in enumerate(spans) for side, length in zip(("start", "end"), span)])
            for i, a, x in points[0]:
                for j, b, y in points[1]:
                    gap = math.dist(x, y)
                    if gap < .3:
                        pairs.append({"wall_a": wall["wall_id"], "base_run_a": i, "end_a": a,
                                      "wall_b": other["wall_id"], "base_run_b": j, "end_b": b,
                                      "gap_mm": round(gap*1000)})
    return pairs


class KitchenVisionMixin:
    def kitchen_vision_style(self, pid, zone_id, prompt, image, *, generate_design=False):
        project = self.get_project(pid)
        if (blocked := scope_check(prompt)) is not None:  # 하우니 범위 밖 말은 AI에 보내지 않는다 (core/hauni_scope.py)
            return {**blocked, "status": "out_of_scope"}
        zone = self._selected_kitchen_zone(project, zone_id)
        if zone is None:
            raise self._invalid("마감을 고를 주방 영역을 선택해 주세요")
        if not prompt.strip() and not image:
            raise self._invalid("원하는 주방 마감을 적거나 사진을 올려 주세요")
        profiles = _profiles()
        photos = [_uploaded_photo(self, image)] if image else _photos(self, [prompt], None)
        members = self._profile_members(project, zone)
        intent_context = {"request": prompt, "has_customer_photo": bool(image),
                          "existing_kitchen": {"built_ins": any(members.values()), "island": bool(members["island"])},
                          "generate_design": generate_design}
        for _ in range(2):
            try:
                intent = vision.complete(vision.IntentAnswer, vision.INTENT_PROMPT + ("\ngenerate_design=true는 새 주방 설계 단계다. 배치 유지·마감만 변경을 명시하지 않은 스타일 요청은 layout이다. 응답은 design_intent 하나만 반환한다." if generate_design else ""), intent_context, []).design_intent
                break
            except vision.VisionUnavailable:
                continue
        else:
            return {"status": "retry", "message": "배치를 유지할지 판단하지 못했어요. 원하는 변경 범위를 다시 알려 주세요."}
        if intent == "finish_only" and any(members.values()):
            profiles = {key: row for key, row in profiles.items() if self._profile_scope(row, members)}
        context = {**intent_context, "design_intent": intent, "profiles": _profile_choices(profiles),
                   "finish_choices": _finish_choices()}
        if generate_design:
            context.pop("profiles", None)
        for images in (photos, photos[:2]):
            try:
                choice = vision.complete(vision.FinishAnswer, vision.FINISH_PROMPT + (vision.GENERATED_DESIGN_PROMPT if generate_design else ""), context, images)
                if generate_design:
                    try:
                        if choice.generated_design is None:
                            raise ValueError("generated_design is required")
                        generated = clean_design(choice.generated_design.model_dump(exclude_none=True))
                    except ValueError:
                        context["validation_feedback"] = "새 디자인을 생성해 주세요. finish_choices의 실제 재질 ID와 지원되는 도어·손잡이 조합만 사용하고 generated_design을 반환해 주세요."
                        continue
                break
            except vision.VisionUnavailable:
                continue
        else:
            return {"status": "retry", "message": "새 디자인 조합을 만들지 못했어요. 원하는 분위기를 다시 적어 주세요." if generate_design else "마감을 읽지 못했어요. 다시 요청하거나 추천 스타일에서 골라 주세요."}
        analysis = _observed_features(choice.model_dump())
        samples = vision.cabinet_samples(photos[0], choice.surface_points, choice.skip_photo_surfaces) if image else []
        if generate_design:
            if not image:
                analysis = {key: value for key, value in analysis.items() if key in PHOTO_FINISH_FEATURES}
            elif samples:
                analysis["photo_finish_samples"] = samples
            return {"status": "ready", "profile_id": None, "generated_design": generated,
                    "label": generated["label"], "design_intent": intent,
                    "words": [w.strip()[:40] for w in choice.words if w.strip()],
                    "reference_analysis": {"summary": choice.summary, "design_intent": intent, **analysis}}
        profile_id = choice.profile_id
        if profile_id not in profiles and (samples or any(key in analysis for key in PHOTO_FINISH_FEATURES)):
            assembly = self._asm(project) or {}
            current = assembly.get("design_profiles_by_zone", {}).get(zone_id)
            if intent == "finish_only" and current in profiles:
                profile_id = current
            else:
                profile_id = next((r["profile_id"] for r in design_profile.rank(choice.words, limit=len(design_profile.profiles()))
                                   if r["profile_id"] in profiles), None)
        profile = profiles.get(profile_id)
        if profile is None:
            return {"status": "retry", "message": "사진이나 설명에서 적용할 마감을 고르기 어려웠어요. 원하는 색이나 재질을 알려 주세요."}
        if not image:
            analysis = {key: value for key, value in analysis.items() if key in PHOTO_FINISH_FEATURES}
        elif samples:
            analysis["photo_finish_samples"] = samples
        return {"status": "ready", "profile_id": profile_id, "label": _profile_label(profile),
                "design_intent": intent,
                "words": [w.strip()[:40] for w in choice.words if w.strip()],
                "reference_analysis": {"summary": choice.summary, "design_intent": intent, **analysis}}

    def _kitchen_vision_plans(self, room, project, *, context, options, base_spec, apps, existing, start_wall,
                              skus, not_placed, construction, priority, allowed_islands, allowed_shapes):
        analysis = options.get("reference_analysis") or {}
        if analysis.get("design_intent") == "finish_only":
            raise self._invalid("현재 배치를 유지하도록 선택했어요. 배치를 바꾸려면 하우니에게 배치 변경을 요청해 주세요")
        reference = _observed_features(analysis)
        preserved = set(base_spec.get("preserve_finishes") or ())
        reference = {key: value for key, value in reference.items()
                     if not (key.endswith("_front_id") and "cabinet" in preserved
                             or key.endswith("_top_id") and "countertop" in preserved)}
        required = self._roles(apps, sink=True)
        reviewed = copy.deepcopy(project)
        review_room, invalid = apply_review(self, room, reviewed, base_spec)
        if invalid:
            raise self._invalid(invalid["label"] if isinstance(invalid, dict) else str(invalid))
        walls = []
        for option in context["wall_options"]:
            fr = frame(self._wall_info(room, option["wall_id"], project))
            start = [fr["origin"][i] + fr["face"] * fr["v"][i] for i in range(2)]
            end = [start[i] + fr["L"] * fr["r"][i] for i in range(2)]
            wall_context, _ = self._asm_ctx(review_room, reviewed, option["wall_id"], {}, None, set(),
                                            spec={"roles": [], "reuse_ids": base_spec["reuse_ids"]})
            free = zones(wall_context)
            free_in_zone = {k: [[round(max(lo, a), 1), round(min(hi, b), 1)]
                                for lo, hi in free[k] for a, b in option["ranges_mm"] if max(lo, a) < min(hi, b)]
                            for k in ("base", "tall")}
            longest = max((hi - lo for lo, hi in free_in_zone["base"]), default=0)
            walls.append({**option, "start_xz": start, "end_xz": end, "inward_xz": fr["v"],
                          "free_runs_mm": free_in_zone, "longest_base_run_mm": round(longest, 1)})
        walls.sort(key=lambda wall: -wall["longest_base_run_mm"])
        result = {**context, "scope": "kitchen", "wall_id": start_wall, "apps": apps,
                  "candidates": [], "work_plans": [], "clear_plans": [], "partial": [],
                  "furniture_search_limited": False,
                  "not_placed": not_placed, "excluded": [], "top_count": 0, "tried": 0,
                  "conditions": {"construction": construction, "priority": priority}}
        if not_placed or not required or not walls:
            result["ai_error"] = "현재 주방에서 선택한 가전의 설치 조건과 벽 구간을 먼저 확인해 주세요."
            return result

        generated_style = clean_design(options["generated_design"]) if options.get("generated_design") else None
        profiles = _profiles()
        selected_profile = options.get("profile_id")
        if generated_style and selected_profile:
            raise self._invalid("생성 디자인과 수동 프로필 중 하나만 사용해 주세요")
        if selected_profile:
            self._design_profile(selected_profile)
        request_words = list(options.get("words") or ())
        ranked = design_profile.rank(request_words, limit=8)
        visible_profiles = ({selected_profile: profiles[selected_profile]} if selected_profile
                            else {row["profile_id"]: profiles[row["profile_id"]] for row in ranked} or profiles)
        photos = _photos(self, request_words, options.get("image"))
        if not photos and not generated_style:
            result["ai_error"] = "비교할 주방 사진이 부족해요. 주방 레퍼런스를 등록한 뒤 다시 시도해 주세요."
            return result

        state = reviewed["scene_state"]
        hidden = set(self._hidden(reviewed)) | set(base_spec["reuse_ids"])
        obstacles = scene_obstacles(review_room, state, self._thing_label, self._cat, hidden=hidden,
                                    flat={p["sku"] for p in state["placements"] if is_flat(p["sku"])},
                                    owned=self._owned_obstacles(reviewed))
        polygon = base_spec["area"][0]
        x0, x1 = min(pt[0] for pt in polygon), max(pt[0] for pt in polygon)
        z0, z1 = min(pt[1] for pt in polygon), max(pt[1] for pt in polygon)

        def near_kitchen(point):
            return x0 - .3 <= point[0] <= x1 + .3 and z0 - .3 <= point[1] <= z1 + .3

        features = [{"kind": o.get("kind"), "outline_m": [[round(x, 3), round(z, 3)] for x, z in o["poly"]]}
                    for o in obstacles if o.get("poly")
                    and any(near_kitchen(point) for point in o["poly"])]
        utilities = [{key: pin.get(key) for key in ("kind", "xz", "height_m", "status", "conn_checked")}
                     for pin in self._home(reviewed)["pins"] if pin.get("xz") and near_kitchen(pin["xz"])]
        payload = {"room_polygon_m": polygon, "room_bounds_midpoint_m": [(x0 + x1) / 2, (z0 + z1) / 2],
                   "walls": walls, "corner_pairs": corner_pairs(walls), "obstacles": features[:90],
                   "required_roles": required, "construction": construction, "utilities": utilities,
                   "profiles": _profile_choices(visible_profiles), "selected_profile_id": selected_profile,
                   "request": options.get("prompt"), "words": request_words,
                   "photo_brief": analysis.get("summary"), "reference_target": reference,
                   "allowed_island_functions": sorted(allowed_islands), "allowed_island_shapes": sorted(allowed_shapes),
                   "appliances": [self._vision_appliance(sku) for sku in skus],
                   **({"generated_design": generated_style} if generated_style else {})}
        if generated_style:
            payload["profiles"] = []
        found, work, checked, failures = {}, {}, set(), []
        blocked = 0
        model_failed = False
        photo_mixed = (options.get("image") and "mixed" in allowed_islands and "cooktop" in required
                       and reference.get("shape") == "island"
                       and reference.get("sink") == reference.get("cooktop") == "island")

        def validate(proposal, *, repair_geometry=True):
            nonlocal blocked
            fingerprint = json.dumps(proposal, sort_keys=True, ensure_ascii=False)
            if fingerprint in checked:
                return
            checked.add(fingerprint)
            try:
                if proposal["layout"] == "island" and (proposal["island_function"] not in allowed_islands
                                                      or proposal["island_shape"] not in allowed_shapes):
                    raise ValueError("고른 아일랜드 기능과 모양을 지켜 주세요")
                profile_id = selected_profile or proposal.get("profile_id")
                if not generated_style and profile_id not in visible_profiles:
                    raise ValueError("적용 가능한 마감 ID를 선택해 주세요")
                finishes = {key: reference[key] for key in PHOTO_FINISH_FEATURES if key in reference
                            and (proposal["layout"] == "island" or not key.startswith("island_"))}
                finished_spec = {**base_spec, **finishes}
                if generated_style:
                    finished_spec.update(generated_design=generated_style, composition=generated_style["composition"])
                else:
                    finished_spec["design_profile_id"] = profile_id
                if analysis.get("photo_finish_samples"):
                    finished_spec["photo_finish_samples"] = analysis["photo_finish_samples"]
                spec = authored_spec(proposal, required_roles=required, wall_options=walls, base_spec=finished_spec)
            except ValueError as error:
                failures.append({"proposal": proposal, "issues": [str(error)]})
                return
            bad, generated, scene, actual = authored_issues(self, room, project, spec, apps)
            adjustments = []
            for _ in range(2 if repair_geometry else 0):
                if not bad:
                    break
                adjusted = (align_fridge_door(proposal, bad, apps)
                            or inset_collision_at_run_end(proposal, spec, generated)
                            or increase_island_work_clearance(proposal, bad, generated, walls, apps))
                if adjusted is None:
                    break
                try:
                    adjusted_spec = authored_spec(adjusted, required_roles=required, wall_options=walls, base_spec=finished_spec)
                except ValueError:
                    break
                adjustments.append("아일랜드" if adjusted.get("island_center_m") != proposal.get("island_center_m") else "벽면 장")
                proposal, spec = adjusted, adjusted_spec
                bad, generated, scene, actual = authored_issues(self, room, project, spec, apps)
            if bad:
                reasons = [{key: b[key] for key in ("code", "sku", "direction", "obstacle_kind", "short_mm", "need_mm")
                            if b.get(key) is not None} for b in bad[:5]]
                failures.append({"proposal": proposal, "issues": [b["label"] for b in bad[:5]], "details": reasons})
                return
            plan = self._plan_cand(room, {"spec": actual, "q": scene, "res": generated}, apps, [], existing, start_wall)
            if adjustments:
                plan["notes"].append("가전 문이 열리고 사용할 공간을 확보하도록 " + "·".join(dict.fromkeys(adjustments)) + " 간격을 조정했어요.")
            self._review_summary(project, plan, context["furniture_items"], context["held_existing"], context["selected_zone"])
            if plan["id"] in found or plan["id"] in work:
                return
            if reference:
                plan["_photo_match"] = reference_match(reference, actual)
            if photo_mixed and actual.get("island_function") == "mixed":
                plan["_photo_island_first"] = True
            keep, _, needs_work, rejected = self._plan_home(room, project, [plan], [], {}, construction)
            blocked += rejected
            found.update((c["id"], c) for c in keep)
            work.update((c["id"], c) for c in needs_work)

        def found_photo_island():
            return any(c.get("_photo_island_first") and c["assessment"]["installation"]["status"] != "blocked"
                       for c in found.values())

        for attempt in range(3):
            accepted = sorted(found.values(), key=lambda c: -(c.get("_photo_match") or {}).get("score", 0))
            repair = ("통과한 안은 유지한다. 사진에 가까운 안만 추가하고, 막힌 문이나 앞 작업 공간은 위치를 바꾸어 해결한다."
                      if accepted else "설치 가능성이 높은 기본안도 포함해 주세요." if attempt else None)
            proposals = ()
            try:
                validated = [{**reference_features(c["spec"]), "match": c.get("_photo_match")} for c in accepted[:4]]
                feedback = {"repair": repair, "validation_feedback": failures[-6:], "validated_candidates": validated}
                if attempt == 1 and reference and not accepted:
                    basics = {k: payload[k] for k in ("required_roles", "appliances", "selected_profile_id", "profiles")}
                    answer = vision.complete(vision.LayoutAnswers, vision.BASIC_LAYOUT_PROMPT,
                                             {**basics, **feedback, "walls": walls[:4]}, [])
                else:
                    evidence = [] if attempt == 2 and model_failed and reference.get("shape") else photos[:3]
                    answer = vision.complete(vision.LayoutAnswers, vision.LAYOUT_PROMPT,
                                             {**payload, **feedback},
                                             evidence)
                proposals = answer.proposals
            except vision.VisionUnavailable:
                model_failed = True
                if attempt < 2 and not (photo_mixed and attempt == 0):
                    continue
                if attempt == 2 and not found and not work and not failures:
                    result["ai_error"] = "하우니가 배치안을 만들지 못했어요. 미리보기를 다시 눌러 주세요."
                    return result
            for candidate in proposals:
                validate(normalize_layout_label(candidate.model_dump()))
            if photo_mixed and attempt == 0 and not found_photo_island():
                shape = next((s for s in ("rectangle", "waterfall", "l_return") if s in allowed_shapes), None)
                if shape:
                    items = {"sink": self._asm_item("sink", "sink_800", None, False)}
                    for role in ("dishwasher", "cooktop"):
                        if apps.get(role):
                            items[role] = self._asm_item(role, f"bay_{role}", apps[role]["sku"], False)
                    wall_roles = [role for role in required if role not in ISLAND_ROLES["mixed"]]
                    tall = [self._asm_item("fridge", "bay_fridge", app["sku"], False)
                            for app in apps.get("fridges") or ()]
                    wall_width = sum(item["w"] + sum(item.get("wall_filler_mm", {}).values()) for item in tall)
                    order = reference.get("island_order")
                    program = island_program("mixed", items, shape=shape, role_order=order)
                    fits = mixed_island_proposals(walls, polygon, payload["room_bounds_midpoint_m"], program=program,
                                                  wall_width_mm=max(300, wall_width), wall_roles=wall_roles,
                                                  profile_id=selected_profile or next(iter(visible_profiles)),
                                                  order=order, direction=reference.get("island_direction"), shape=shape)
                    for proposal in islice(fits, 32):
                        validate(proposal, repair_geometry=False)
                        if found_photo_island():
                            break
            if found_photo_island():
                break
            if found and (not reference or any(c["_photo_match"]["score"] == 1 for c in found.values())):
                break
            if not proposals and not reference:
                break
        result.update(tried=len(checked), attempts=len(checked))
        valid, work = list(found.values()), list(work.values())
        max_storage = max((c["_m"]["storage_l"] for c in valid + work), default=0)
        for plan in valid + work:
            plan["score"] = {**score(plan["_m"], {"storage_l": max_storage}), "total": None,
                             "ranking": "installation_movement_photo" if reference else "installation_movement_aesthetics"}
        chosen, top_count = self._plan_top(valid, self._plan_pick(valid), priority, construction)
        result.update(candidates=[self._plan_out(c) for c in chosen], top_count=top_count, blocked_by_owned=blocked,
                      work_plans=[self._plan_out(c) for c in self._plan_pick(work)[:2]])
        if not (chosen or work):
            issues = list(dict.fromkeys(issue for failure in failures for issue in failure["issues"]))
            result.update(ai_error="설치 조건과 문 열림을 충족하는 3D 배치안을 찾지 못했어요.",
                          excluded=[{"layout_ko": "확인한 조건", "why": issue} for issue in issues[:6]])
        return result

    def _vision_appliance(self, sku):
        product = self._prod(sku)
        from recommender.door_clearance import door_front_requirement

        rule = self.cab_rules.get(sku)
        bay = (rule or {}).get("product") or {}
        swing = bay.get("door") or {}
        return {"sku": sku, "category": product.category, "install_type": product.install_type,
                "body_mm": product.product_dims_mm.model_dump(),
                "door": door_front_requirement(product, rule),
                "door_swing": {k: swing[k] for k in ("open_deg", "side_clear_mm") if k in swing},
                "cabinet_inner_mm": {k: v.get("propose") for k, v in ((rule or {}).get("inner") or {}).items()
                                     if isinstance(v, dict) and v.get("propose")},
                "installation": self._installation_doc(product)}
