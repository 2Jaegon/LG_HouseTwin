"""Ground model-selected main chat actions in the live editor."""
from __future__ import annotations

import logging
import math
import secrets
import time

from recommender.areas import kind_of
from recommender.cabinet import palette
from recommender.furniture_style import STYLE_KO

from . import ai_main_hauni, hauni_main_scene as scene
from .accounts import Conflict
from .ai_life import to_life
from .ai_products import ProductIntent

LOG = logging.getLogger(__name__)
EDIT_ACTIONS = {"remove", "move", "rotate", "clear_scene", "undo"}
TOKEN_AGE_S = 20 * 60
MAX_TURNS = 128


def reply(status, message, trace, **kwargs):
    return {"type": "main_hauni", "status": status, "message": message, "trace_id": trace, **kwargs}


def current_stage(zone, draft):
    if not zone:
        return "area"
    if kind_of(zone["purpose"]) != "kitchen":
        return "finish" if not draft.get("finish") else "preview"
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
    if not zone:
        return reply("design_handoff", "하우니와 설계하기에서 어느 영역을 바꿀지 먼저 골라 주세요.",
                     trace, zone_id=None, stage="area", patch={}, select_new_area=True)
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
        if requested.stage in {stage, current_stage(zone, {**draft, **patch})}:
            stage = requested.stage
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

    def _main_remember(self, pid, version, trace, decision, result, command):
        token = secrets.token_urlsafe(24)
        context = {"action": decision.action, "targets": decision.targets, "zone_id": result.get("zone_id"),
                   "stage": result.get("stage"), "catalog_category": decision.catalog.category if decision.catalog else None}
        with self._main_chat_lock:
            turns = self._main_chat_turns
            turns[token] = {"pid": pid, "version": version, "trace": trace, "context": context,
                            "expires": time.monotonic() + TOKEN_AGE_S, "command": command}
            while len(turns) > MAX_TURNS:
                turns.popitem(last=False)
        return {**result, "turn_token": token}

    def main_chat_turn(self, pid, prompt, chat, *, aim_at=None, cab=None):
        from .service import Invalid

        if not (prompt := prompt.strip()):
            raise Invalid("하우니에게 요청할 내용을 적어 주세요")
        trace = secrets.token_hex(8)
        project = self.get_project(pid)
        version = project["version"]
        zones = {z["zone_id"]: {"zone_id": z["zone_id"], "purpose": z["purpose"],
                                "name": z.get("name") or z["purpose"]} for z in self.list_zones(pid)}
        targets = scene.inventory(self, pid, project=project)
        by_ref = {t["ref"]: t for t in targets}
        explicit, missing = scene.explicit_targets(prompt, targets)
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
            "cabinet": {"wall_id": cab["wall_id"], "answers": cab["answers"]} if cab else None,
            "cabinet_finishes": [f["id"] for f in palette()["panel"]],
            "combo_count": chat.get("current_combo_count", 0),
            "can_undo": bool((project["scene_state"].get("asm_history") or {}).get("past")),
        }
        try:
            decision = ai_main_hauni.decide(context, trace)
        except ai_main_hauni.ModelFailed:
            return reply("retry", "하우니가 요청을 읽지 못했어요. 현재 화면에서 다시 시도해 주세요.", trace)
        LOG.info("main_hauni task trace=%s action=%s targets=%d stage=%s", trace, decision.action,
                 len(decision.targets), decision.design.stage if decision.design else "-")
        if self.get_project(pid)["version"] != version:
            return reply("retry", "그 사이 집 상태가 바뀌었어요. 현재 화면에서 다시 시도해 주세요.", trace)
        if decision.zone_id and decision.zone_id not in zones:
            return reply("clarify", "이 집에 등록된 영역 중에서 어디를 바꿀지 골라 주세요.", trace)
        zone = zones.get(decision.zone_id)
        action = decision.action
        command = None
        if action == "design":
            draft = drafts.get(decision.zone_id, {})
            if zone is None and (not decision.design or decision.design.stage != "area"):
                active = [d for d in drafts.values() if d.get("active")]
                if len(active) == 1:
                    draft = active[0]
                    zone = zones[draft["zone_id"]]
            result = design_handoff(decision, zone, draft, trace)
        elif action in EDIT_ACTIONS | {"details"}:
            result, command = self._main_edit(pid, version, trace, decision, targets, by_ref, explicit, missing, context)
        elif action in {"catalog", "place", "life"}:
            result = self._main_products(pid, prompt, trace, decision, targets)
        elif action == "cabinet":
            result = self._main_cabinet(pid, prompt, trace, decision, by_ref, explicit, aim_at, cab)
        elif action == "combo" and decision.combo and decision.combo <= context["combo_count"]:
            result = reply("combo_selection", "이 조합을 확인해 주세요.", trace, combo=decision.combo)
        else:
            choices = [{"label": by_ref[ref]["label"], "target": ref} for ref in decision.targets if ref in by_ref]
            result = reply("clarify" if action == "clarify" else "reply",
                           decision.message or "어떻게 도와드릴까요?", trace, choices=choices)
        LOG.info("main_hauni outcome trace=%s action=%s result=%s", trace, action, result.get("status") or result["type"])
        return self._main_remember(pid, version, trace, decision, result, command)

    def _main_edit(self, pid, version, trace, decision, targets, by_ref, explicit, missing, context):
        from .service import Invalid

        action, zone = decision.action, decision.zone_id
        if action == "undo":
            if not context["can_undo"]:
                return reply("reply", "되돌릴 설계 작업이 없어요.", trace), None
            return reply("edit_confirmation", "최근 설계 작업을 되돌릴까요?", trace, targets=[], edit_action=action), {"action": action}
        if action == "clear_scene":
            result = self._clear_scene(pid)
            if result["type"] != "scene_clear":
                return reply("blocked", result["message"], trace), None
            return reply("edit_confirmation", result["message"], trace, targets=[], edit_action=action), {"action": action}
        if missing or any(ref not in by_ref for ref in decision.targets):
            return reply("clarify", "현재 장면에서 대상을 찾지 못했어요. 가구 이름이나 영역을 다시 말씀해 주세요.", trace), None
        refs = list(dict.fromkeys(decision.targets))
        if explicit and not set(refs) <= {t["ref"] for t in explicit}:
            return reply("clarify", "화면에서 가리킨 대상을 다시 확인해 주세요.", trace), None
        if action == "remove" and decision.furniture in ("zone", "all") and not explicit:
            if decision.furniture == "zone" and not zone:
                return reply("clarify", "어느 영역의 가구를 모두 치울까요?", trace), None
            picks = scene.bulk_targets(targets, zone if decision.furniture == "zone" else None)
        else:
            picks = [(by_ref[ref]["kind"], by_ref[ref]["id"]) for ref in refs if not zone or by_ref[ref]["zone_id"] == zone]
            if len(picks) != len(refs):
                return reply("clarify", "선택한 영역 안에 있는 대상을 말씀해 주세요.", trace), None
        if not picks:
            return reply("clarify", "어느 물건인지 이름이나 위치를 말씀해 주세요.", trace), None
        if ((action == "move" and not (decision.right_cm or decision.forward_cm))
                or (action == "rotate" and not decision.turn_deg)):
            message = "어느 방향으로 몇 cm 옮길까요?" if action == "move" else "어느 방향으로 몇 도 돌릴까요?"
            return reply("clarify", message, trace), None
        command = {"action": action, "target_ids": picks, "right_cm": decision.right_cm or 0,
                   "forward_cm": decision.forward_cm or 0, "turn_deg": decision.turn_deg or 0}
        try:
            preview = scene.operate(self, pid, version=version, **command)
        except (Invalid, Conflict) as error:
            return reply("blocked", str(error), trace), None
        if action == "details" or not preview["ok"]:
            return reply("reply" if preview["ok"] else "blocked", preview["message"], trace, targets=preview["targets"]), None
        return reply("edit_confirmation", preview["message"], trace, targets=preview["targets"],
                     warnings=preview["warnings"], edit_action=action), command

    def _main_products(self, pid, prompt, trace, decision, targets):
        intent = decision.catalog or ProductIntent(wants_products=True, also_style=False)
        intent.engine = "llm"
        category = intent.category
        if decision.action == "life":
            if decision.life:
                return self.life_recommend(pid, to_life(decision.life), [category] if category else [],
                                           intent.price_max)
            return reply("clarify", "가구원 수나 생활 조건을 알려 주시면 맞는 가전을 찾아볼게요.", trace)
        if query := decision.query:
            # Product IDs are either copied literally from this request or absent.
            if query.casefold() not in prompt.casefold():
                return reply("clarify", "조회할 제품의 모델명을 알려 주세요.", trace)
            products = [p for p in self.catalog.search(category=category, query=query, global_model_query=True)
                        if p.sku.casefold() == query.casefold() and p.listed and not p.withdrawn]
            if not products:
                return reply("blocked", "판매 중인 카탈로그에서 해당 모델을 확인하지 못했어요.", trace)
            prod = products[0]
            if decision.action == "place":
                return self._main_place_product(pid, trace, decision, targets, prod.category, intent, sku=prod.sku)
            item = {"product": prod.model_dump(), "family_name": prod.name}
            return {"type": "products", "items": [item], "message": "카탈로그에서 확인한 모델이에요."}
        if not category:
            return reply("clarify", "어떤 종류의 가전을 찾아볼까요?", trace)
        if decision.action == "place":
            return self._main_place_product(pid, trace, decision, targets, category, intent)
        return {"type": "products", **self._chat_products(pid, decision.zone_id, intent)}

    def _main_place_product(self, pid, trace, decision, targets, category, intent, *, sku=None):
        existing = [t for t in targets if t["kind"] == "placement" and t["appliance"] and t["category"] == category
                    and (not decision.zone_id or t["zone_id"] == decision.zone_id)
                    and (not decision.targets or t["ref"] in decision.targets)]
        if decision.placement == "replace" and len(existing) != 1 or decision.placement is None and len(existing) > 1:
            choices = [{"label": t["label"], "target": t["ref"]} for t in existing]
            return reply("clarify", "바꿀 기존 가전 하나를 골라 주세요.", trace, choices=choices)
        if decision.placement != "add" and existing and not all(t["editable"] for t in existing):
            return reply("blocked", "기존 가전은 잠금이나 설치 연결을 확인한 뒤 바꿀 수 있어요.", trace)
        return self.agent_plan(pid, category, intent, mode=decision.placement, sku=sku,
                               targets=[t["id"] for t in existing])

    def _main_cabinet(self, pid, prompt, trace, decision, by_ref, explicit, aim_at, cab):
        if not decision.cabinet:
            return reply("clarify", "맞춤장을 어느 벽에 두거나 무엇을 바꿀지 알려 주세요.", trace)
        intent = {**decision.cabinet.model_dump(), "spaces": []}
        if decision.zone_id:
            intent["spaces"] = [kind_of(self.get_zone(pid, decision.zone_id)["purpose"])]
        if intent["finish"] and intent["finish"] not in {f["id"] for f in palette()["panel"]}:
            return reply("clarify", "현재 맞춤장 화면에서 제공하는 문 색을 골라 주세요.", trace)
        if cab and not decision.targets:
            result = self._cab_followup(pid, prompt, cab, intent=intent)
            return result or reply("clarify", "열어 둔 맞춤장에서 바꿀 내용을 말씀해 주세요.", trace)
        rows = [by_ref[r] for r in decision.targets if r in by_ref and by_ref[r]["kind"] == "wall"]
        if len(rows) != 1 or explicit and rows[0] not in explicit:
            return reply("clarify", "맞춤장을 짤 벽 하나를 화면에서 골라 주세요.", trace)
        wall = rows[0]
        toward = (aim_at or {}).get(wall["hash"])
        toward = toward if toward and all(math.isfinite(v) for v in toward) else None
        return self._cab_agent(pid, wall["id"], prompt, toward, wall["label"], intent=intent)

    def main_chat_apply(self, pid, token):
        with self._main_chat_lock:
            version = self.get_project(pid)["version"]
            pending = self._main_read(token, pid, version)
            if not pending or not pending["command"]:
                raise Conflict("요청이 만료되었거나 장면이 바뀌었어요. 현재 화면에서 다시 요청해 주세요")
            command = pending["command"]
            if command["action"] == "clear_scene":
                result = self._clear_scene(pid, version, checked_version=True)
            elif command["action"] == "undo":
                self.assembly_undo(pid, expected_version=version)
                result = {"type": "target_edit", "changed": True, "undo": False,
                          "message": "최근 설계 작업을 되돌렸어요."}
            else:
                result = scene.operate(self, pid, version=version, commit=True, **command)
            if not result.get("changed"):
                raise Conflict(result["message"])
            self._main_chat_turns.pop(token, None)
            LOG.info("main_hauni outcome trace=%s action=%s result=applied", pending["trace"], command["action"])
            return result
