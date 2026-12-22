"""Ground model-selected main chat actions in the live editor."""
from __future__ import annotations

import hashlib
import json
import logging
import re
import secrets
import time

from recommender.areas import kind_of
from recommender.furniture_style import STYLE_KO

from . import ai_main_hauni, hauni_main_scene as scene, hauni_scope
from .accounts import Conflict
from .combos import parse_photo
from .objhash import tokens

LOG = logging.getLogger(__name__)
POINT_ACTIONS = {"remove", "move", "rotate"}
EDIT_ACTIONS = POINT_ACTIONS | {"bulk_remove", "undo"}
CURRENT_ACTIONS = {"current_style", "add_dishwasher", "resize_dining"}
TOKEN_AGE_S = 20 * 60
MAX_TURNS = 128
PHOTO_FINISH_KIND = "main_photo_finish"


def reply(status, message, trace, **kwargs):
    return {"type": "main_hauni", "status": status, "message": message, "trace_id": trace, **kwargs}


def guided_appliance_clear_request(prompt):
    """Send likely scene removal to the model without intercepting appliance selection answers."""
    return (not tokens(prompt)
            and bool(re.search(r"가전|전자\s*제품|appliances?", prompt, re.I))
            and bool(re.search(r"치우|치워|제거|삭제|없애|비워|빼|remove|clear", prompt, re.I))
            and not re.search(r"목록|후보|추천(?:한|받은)?\s*가전|담은\s*가전|고른\s*가전|선택한\s*가전", prompt))


def _photo_finish_key(pid, prompt, photo):
    image_hash = hashlib.sha256(photo[1].encode("ascii")).hexdigest()
    return hashlib.sha256(json.dumps([pid, prompt, photo[0], image_hash]).encode()).hexdigest()


def _photo_finish_recipe(payload):
    recipe = {**{k: payload[k] for k in ("style", "surfaces")}, "zone_id": payload.get("zone_id") or None}
    if ref := payload.get("reference_analysis"):
        # Keep only the observations used by the finishes tool.
        recipe["reference_analysis"] = {
            "referenceId": "photo", "title": "참고 사진",
            "materialPreferences": ref.get("materialPreferences") or {},
            "detailPreferences": {"floor_kind": (ref.get("detailPreferences") or {}).get("floor_kind", "unknown")},
        }
    return recipe


def current_stage(zone, draft):
    if not zone:
        return "area"
    if kind_of(zone["purpose"]) != "kitchen" or draft.get("no_appliances"):
        return "finish"
    if not draft.get("appliances_confirmed"):
        return "appliances"
    if not draft.get("furniture_review_started"):
        return "furniture"
    review = draft.get("furniture_review_step")
    if review in ("furniture", "construction"):
        return review
    if not draft.get("construction"):
        return "construction"
    return "preview" if draft.get("finish") else "finish"


def design_handoff(decision, zone, draft, trace):
    requested = decision.design
    stage = current_stage(zone, draft)
    patch = {}
    if requested:
        if requested.style:
            patch["finish"] = [STYLE_KO[requested.style]]
        for key in ("construction", "priority"):
            if getattr(requested, key):
                patch[key] = getattr(requested, key)
        # The model can advance a stage it just completed in this turn.
        # Prerequisites without a new answer stay in their current stage.
        allowed = {stage, current_stage(zone, {**draft, **patch})}
        if zone and kind_of(zone["purpose"]) != "kitchen":
            allowed.add("furniture")
        if requested.stage in allowed:
            stage = requested.stage
    if not zone:
        return reply("design_handoff", "하우니와 설계하기에서 어느 영역을 바꿀지 먼저 골라 주세요.",
                     trace, zone_id=None, stage="area", patch=patch, select_new_area=True)
    messages = {
        "appliances": "하우니와 설계하기로 이어서 이 영역에 쓸 가전을 고를게요.",
        "furniture": "가전 선택을 이어받고 기존 가구 검토부터 진행할게요.",
        "construction": "이미 고른 가전을 이어받고 공사 범위를 확인할게요.",
        "finish": "지금까지 정한 조건을 이어받고 스타일과 마감 단계로 갈게요.",
        "preview": "지금까지 고른 조건으로 설계 미리보기 단계로 갈게요.",
    }
    return reply("design_handoff", messages[stage], trace, zone_id=zone["zone_id"], stage=stage, patch=patch)


class MainHauniMixin:
    def _main_read(self, token, pid, version):
        with self._main_chat_lock:
            turn = self._main_chat_turns.get(token) if token else None
            if turn and turn["pid"] == pid and turn["version"] == version and turn["expires"] > time.monotonic():
                return turn
        return None

    def _main_remember(self, pid, version, trace, action, result, command, *, targets=(), catalog_category=None):
        LOG.info("main_hauni outcome trace=%s action=%s result=%s items=%d warnings=%d", trace, action,
                 result.get("status") or result["type"], len(result.get("items", result.get("targets", []))),
                 len(result.get("warnings", [])))
        token = secrets.token_urlsafe(24)
        refs = [row["ref"] for row in result.get("targets", []) if "ref" in row]
        context = {"action": action, "targets": refs or list(targets), "zone_id": result.get("zone_id"),
                   "stage": result.get("stage"), "catalog_category": catalog_category}
        with self._main_chat_lock:
            turns = self._main_chat_turns
            turns[token] = {"pid": pid, "version": version, "trace": trace, "context": context,
                            "expires": time.monotonic() + TOKEN_AGE_S, "command": command}
            while len(turns) > MAX_TURNS:
                turns.popitem(last=False)
        return {**result, "turn_token": token}

    def main_chat_turn(self, pid, prompt, chat, *, image=None, guided_clear=None):
        from .service import Invalid

        prompt = prompt.strip()
        if not prompt and not image:
            raise Invalid("하우니에게 요청할 내용을 적거나 사진을 붙여 주세요")
        trace = secrets.token_hex(8)
        project = self.get_project(pid)
        if blocked := hauni_scope.check(prompt):
            return blocked
        version = project["version"]
        zones = {z["zone_id"]: {"zone_id": z["zone_id"], "purpose": z["purpose"],
                                "name": z.get("name") or z["purpose"]} for z in self.list_zones(pid)}
        if guided_clear is not None and guided_clear["zone_id"] not in zones:
            return reply("clarify", "기존 가전을 치울 영역을 먼저 골라 주세요.", trace)
        reference = photo_key = None
        if image:
            try:
                photo = parse_photo(image)
            except ValueError as error:
                raise Invalid(str(error)) from None
            if not chat.get("focus_hash"):
                photo_key = _photo_finish_key(pid, prompt, photo)
                if recipe := self.db.get(PHOTO_FINISH_KIND, photo_key):
                    return self._main_reuse_photo_finish(pid, version, trace, zones, recipe)
            reference = self._read_photo(photo, prompt=prompt)
            LOG.info("main_hauni model trace=%s phase=photo model=%s result=%s", trace,
                     ((reference or {}).get("analyzed_by") or {}).get("model", "-"),
                     "ok" if reference else "failed")
            if not reference:
                return reply("retry", "사진을 읽지 못했어요. 현재 화면에서 다시 시도해 주세요.", trace)
        targets = scene.inventory(self, pid, project=project)
        by_ref = {t["ref"]: t for t in targets}
        explicit, missing = scene.explicit_targets(prompt, targets)
        pointer = chat.get("focus_hash")
        focus = explicit[0] if len(explicit) == 1 else next(
            (t for t in targets if t["hash"] == pointer and t["visible"]), None,
        )
        previous = self._main_read(chat.get("previous_turn"), pid, version)
        valid_skus = {prod.sku for prod in self.catalog.products}
        known_existing = {t["id"]: t["zone_id"] for t in targets if t["appliance"] or t["kind"] == "owned"}
        drafts = {d["zone_id"]: {**d, "skus": [s for s in d["skus"] if s in valid_skus]}
                  for d in chat.get("drafts", []) if d["zone_id"] in zones}
        for draft in drafts.values():
            draft["existing_ids"] = [ident for ident in draft["existing_ids"]
                                     if ident in known_existing and known_existing[ident] in (None, draft["zone_id"])]
            if not (draft["skus"] or draft["existing_ids"] or draft["no_appliances"]):
                draft["appliances_confirmed"] = False
            draft["current_stage"] = current_stage(zones[draft["zone_id"]], draft)
        context = {
            "request": prompt, "zones": list(zones.values()), "drafts": list(drafts.values()),
            "targets": [{k: v for k, v in row.items() if k not in {"id", "hash"}} for row in targets if row["visible"]],
            "explicit_targets": [t["ref"] for t in explicit],
            "unresolved_pointer": bool(missing), "previous": previous["context"] if previous else None,
            "focused_target": {k: v for k, v in focus.items() if k not in {"id", "hash"}} if focus else None,
            "reference_appearance": {k: reference.get(k) for k in
                                     ("materialPreferences", "colorPalette", "finishPreferences", "confidence")}
                                    if reference else None,
            "can_undo": bool((project["scene_state"].get("asm_history") or {}).get("past")),
        }
        if guided_clear is not None:
            context["guided_clear_zone"] = zones[guided_clear["zone_id"]]
        try:
            decision = ai_main_hauni.decide(context, trace)
        except ai_main_hauni.ModelFailed:
            return reply("retry", "하우니가 요청을 읽지 못했어요. 현재 화면에서 다시 시도해 주세요.", trace)
        LOG.info("main_hauni task trace=%s action=%s targets=%d stage=%s", trace, decision.action,
                 len(decision.targets), decision.design.stage if decision.design else "-")
        if self.get_project(pid)["version"] != version:
            return reply("retry", "그 사이 집 상태가 바뀌었어요. 현재 화면에서 다시 시도해 주세요.", trace)
        if guided_clear is not None:
            zone_id = guided_clear["zone_id"]
            if decision.action != "bulk_remove" or decision.bulk_scope not in {"appliances", "both"}:
                return reply("clarify", "현재 3D에 놓인 가전을 모두 치울지 말씀해 주세요.", trace)
            if decision.zone_id not in (None, zone_id):
                return reply("clarify", "가전을 치울 영역을 3D에서 먼저 골라 주세요.", trace)
            decision = decision.model_copy(update={"zone_id": zone_id})
        if decision.zone_id and decision.zone_id not in zones:
            return reply("clarify", "이 집에 등록된 영역 중에서 어디를 바꿀지 골라 주세요.", trace)
        zone = zones.get(decision.zone_id)
        action = decision.action
        command = None
        if ((explicit or missing or decision.use_focus)
                and action not in POINT_ACTIONS | {"clarify", "unsupported"}):
            result = reply("clarify", "번호로 고른 물건은 지우기, 옮기기, 돌리기를 할 수 있어요.", trace)
        elif action == "design":
            draft = drafts.get(decision.zone_id, {})
            if zone is None and (not decision.design or decision.design.stage != "area"):
                active = [d for d in drafts.values() if d.get("active")]
                if len(active) == 1:
                    draft = active[0]
                    zone = zones[draft["zone_id"]]
            result = design_handoff(decision, zone, draft, trace)
        elif action in CURRENT_ACTIONS:
            result, command = self._main_current(pid, version, trace, decision, reference, prompt)
        elif action in EDIT_ACTIONS:
            result, command = self._main_edit(pid, version, trace, decision, targets, by_ref, explicit, missing,
                                              focus, context)
        elif action == "catalog":
            result = self._main_products(pid, prompt, trace, decision)
        elif action == "clarify":
            choices = [{"label": by_ref[ref]["label"], "target": ref}
                       for ref in decision.targets if ref in by_ref and by_ref[ref]["visible"]]
            result = reply("clarify", decision.message or "어느 대상인지 이름이나 위치를 알려 주세요.",
                           trace, choices=choices)
        else:
            result = reply("unsupported", "메인 하우니에서는 현재 배치 편집, 가구·가전 치우기, "
                           "가리킨 대상 수정, 제품 찾기를 도와드려요.", trace)
        if photo_key and action == "current_style" and command:
            recipe = _photo_finish_recipe(command["payload"])
            if not self.db.put_if_absent(PHOTO_FINISH_KIND, photo_key, recipe, parent=pid):
                # Concurrent requests must return the same first successful recipe.
                winner = self.db.get(PHOTO_FINISH_KIND, photo_key)
                if winner is None:
                    return reply("retry", "집 상태가 바뀌었어요. 다시 시도해 주세요.", trace)
                return self._main_reuse_photo_finish(pid, version, trace, zones, winner)
            if self.db.get("project", pid) is None:
                self.db.delete(PHOTO_FINISH_KIND, photo_key)
                return reply("retry", "집 상태가 바뀌었어요. 다시 시도해 주세요.", trace)
            LOG.info("main_hauni photo_finish trace=%s result=recorded", trace)
        return self._main_remember(pid, version, trace, action, result, command, targets=decision.targets,
                                   catalog_category=decision.catalog.category if decision.catalog else None)

    def _main_reuse_photo_finish(self, pid, version, trace, zones, recipe):
        if recipe["zone_id"] is not None and recipe["zone_id"] not in zones:
            return reply("clarify", "같은 마감을 적용할 영역을 다시 골라 주세요.", trace)
        LOG.info("main_hauni photo_finish trace=%s result=reused", trace)
        action = "current_style"
        result, command = self._main_current_preview(pid, version, trace, action, dict(recipe))
        return self._main_remember(pid, version, trace, action, result, command)

    def _main_current(self, pid, version, trace, decision, reference, prompt):
        action = decision.action
        edit = decision.current_edit
        payload = {"zone_id": decision.zone_id}
        if action == "current_style":
            style = edit.style if edit else None
            surfaces = edit.surfaces if edit else []
            if reference and not surfaces:
                try:
                    surfaces = ai_main_hauni.photo_finish_surfaces(prompt, trace)
                except ai_main_hauni.ModelFailed:
                    return reply("retry", "사진 마감 범위를 확인하지 못했어요. 다시 시도해 주세요.", trace), None
            if not surfaces or not (style or reference):
                return reply("clarify", "어떤 마감이나 분위기로 바꿀까요?", trace), None
            payload.update(style=style, surfaces=list(dict.fromkeys(surfaces)))
            if reference and not style:
                payload["reference_analysis"] = reference
        elif action == "add_dishwasher":
            if edit:
                if edit.sku and edit.sku.casefold() not in prompt.casefold():
                    return reply("clarify", "넣을 식기세척기의 모델명을 확인해 주세요.", trace), None
                sku = next((p.sku for p in self.catalog.products if p.sku.casefold() == edit.sku.casefold()),
                           edit.sku) if edit.sku else None
                payload.update(sku=sku, budget_krw=edit.budget_krw)
        elif not edit or not edit.people_count:
            return reply("clarify", "몇 명이 쓸 식탁으로 바꿀까요?", trace), None
        else:
            payload["people_count"] = edit.people_count
        return self._main_current_preview(pid, version, trace, action, payload)

    def _main_current_preview(self, pid, version, trace, action, payload):
        from .service import Invalid

        try:
            candidate = self._main_current_edit(pid, action, payload, version=version)
        except (Conflict, Invalid) as error:
            return reply("blocked", str(error), trace), None
        if not candidate.get("can_apply"):
            return reply("blocked", candidate["message"], trace, warnings=candidate.get("warnings", [])), None
        if candidate.get("fingerprint"):
            payload["expected_fingerprint"] = candidate["fingerprint"]
        return reply("preview", candidate["message"], trace, scene_state=candidate["scene_state"],
                     changes=candidate.get("changes", []), warnings=candidate.get("warnings", []),
                     edit_action=action), {"action": action, "payload": payload}

    def _main_edit(self, pid, version, trace, decision, targets, by_ref, explicit, missing, focus, context):
        from .service import Invalid

        action, zone = decision.action, decision.zone_id
        if action == "undo":
            if not context["can_undo"]:
                return reply("reply", "되돌릴 설계 작업이 없어요.", trace), None
            return reply("edit_confirmation", "최근 설계 작업을 되돌릴까요?", trace,
                         targets=[], edit_action=action), {"action": action}
        if missing or len(explicit) > 1:
            return reply("clarify", "현재 화면에서 바꿀 대상 하나를 짚어 주세요.", trace), None

        refs = list(dict.fromkeys(decision.targets))
        pointed = bool(explicit or decision.use_focus)
        if pointed:
            if not focus and (previous := context.get("previous")):
                candidates = previous.get("targets", [])
                if len(candidates) == 1:
                    focus = by_ref.get(candidates[0])
            if action == "bulk_remove" or not focus or not focus["visible"] or (refs and refs != [focus["ref"]]):
                return reply("clarify", "화살표로 가리킨 대상 하나를 확인해 주세요.", trace), None
            if not focus["point_editable"]:
                return reply("blocked", "번호로는 화면에 놓은 제품·장·가구를 고칠 수 있어요.", trace), None
            refs = [focus["ref"]]

        if action == "bulk_remove":
            scope = decision.bulk_scope
            if not scope:
                return reply("clarify", "가구만, 가전만, 아니면 둘 다 치울까요?", trace), None
            try:
                preview = self._clear_current_scene(pid, expected_version=version, main=True, scope=scope, zone_id=zone)
            except (Invalid, Conflict) as error:
                return reply("blocked", str(error), trace), None
            if preview["type"] != "scene_clear":
                return reply("blocked", preview["message"], trace), None
            picks = set(map(tuple, preview["target_ids"]))
            return reply("edit_confirmation", preview["message"], trace,
                         targets=[t for t in targets if (t["kind"], t["id"]) in picks],
                         edit_action=action, bulk_scope=scope), {"action": "clear_all", "scope": scope, "zone_id": zone}

        chosen = [by_ref[ref] for ref in refs if ref in by_ref and by_ref[ref]["visible"]]
        if len(chosen) != len(refs) or (zone and any(t["zone_id"] not in (zone, None) for t in chosen)):
            return reply("clarify", "선택한 영역 안에 있는 대상을 말씀해 주세요.", trace), None
        picks = [(t["kind"], t["id"]) for t in chosen]
        if not picks:
            return reply("clarify", "어느 물건인지 이름이나 위치를 말씀해 주세요.", trace), None
        if action == "move" and not (decision.right_cm or decision.forward_cm):
            return reply("clarify", "어느 방향으로 몇 cm 옮길까요?", trace), None
        if action == "rotate" and decision.turn_deg == 0:
            return reply("clarify", "어느 방향으로 몇 도 돌릴까요?", trace), None

        command = {"action": action, "target_ids": picks,
                   "right_cm": decision.right_cm or 0, "forward_cm": decision.forward_cm or 0,
                   "turn_deg": decision.turn_deg if decision.turn_deg is not None else 90,
                   "pointed": pointed}
        try:
            preview = scene.operate(self, pid, version=version, **command)
        except (Invalid, Conflict) as error:
            return reply("blocked", str(error), trace), None
        if not preview["ok"]:
            return reply("blocked", preview["message"], trace, targets=preview["targets"]), None
        return reply("edit_confirmation", preview["message"], trace, targets=preview["targets"],
                     warnings=preview["warnings"], edit_action=action), command

    def _main_products(self, pid, prompt, trace, decision):
        intent = decision.catalog
        if not intent or not intent.category:
            return reply("clarify", "어떤 종류의 가전을 찾아볼까요?", trace)
        intent.engine = "llm"
        query = decision.query
        if query is not None:
            if query.casefold() not in prompt.casefold():
                return reply("clarify", "조회할 제품의 모델명을 알려 주세요.", trace)
            exact = next((p.sku for p in self.catalog.products if p.sku.casefold() == query.casefold()), None)
            if exact is None:
                return reply("blocked", "판매 중인 카탈로그에서 해당 모델을 확인하지 못했어요.", trace)
            query = exact
        return {"type": "products", "trace_id": trace,
                **self._chat_products(pid, decision.zone_id, intent, verified_space=True, sku=query)}

    def main_chat_apply(self, pid, token):
        with self._main_chat_lock:
            version = self.get_project(pid)["version"]
            pending = self._main_read(token, pid, version)
            if not pending or not pending["command"]:
                raise Conflict("요청이 만료되었거나 장면이 바뀌었어요. 현재 화면에서 다시 요청해 주세요")
            command = pending["command"]
            if command["action"] == "undo":
                self.assembly_undo(pid, expected_version=version)
                result = {"type": "target_edit", "changed": True, "undo": False,
                          "message": "최근 설계 작업을 되돌렸어요."}
            elif command["action"] == "clear_all":
                result = self._clear_current_scene(pid, expected_version=version, confirmed_version=version, main=True,
                                                   scope=command["scope"], zone_id=command["zone_id"])
            elif command["action"] in CURRENT_ACTIONS:
                result = self._main_current_edit(pid, command["action"], command["payload"],
                                                 version=version, commit=True)
            else:
                result = scene.operate(self, pid, version=version, commit=True, **command)
            if not result.get("changed"):
                raise Conflict(result["message"])
            self._main_chat_turns.pop(token, None)
            LOG.info("main_hauni outcome trace=%s action=%s result=applied", pending["trace"], command["action"])
            return result
