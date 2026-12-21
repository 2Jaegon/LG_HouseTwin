"""Scoped design work selected by the model and verified by HouseTwin."""
from __future__ import annotations

import logging
import os
import re
import secrets
import time

from recommender import furniture_style as furniture_catalog
from recommender.furniture_style import CATEGORY_KO as FURNITURE_CATEGORIES

from . import ai_design_text, hauni_scope
from .accounts import Conflict

LOG = logging.getLogger(__name__)
LEASE_S = 30 * 60
MAX_PROPOSALS = 128
QUESTIONS = {
    "target": "바꿀 대상이 여러 개예요. 어느 가구나 가전을 바꿀까요?",
    "unlock": "고정된 대상은 움직일 수 없어요. 잠금을 직접 해제할지, 그대로 둘지 정해 주세요.",
    "exclude_appliance": "지금 설계에 든 가전은 그대로 두었어요. 설계에서 뺄 가전은 가전 선택에서 직접 정해 주세요.",
    "scope": "다른 영역을 바꾸려면 먼저 그 영역을 선택해 주세요.",
    "constraint": "현재 편집기로 확인할 수 없는 조건이 있어요. 계속할 변경 범위를 정해 주세요.",
}
DRAFT_KEYS = ("scope", "construction", "priority", "finish", "preserve_finishes", "appliance_mode",
              "no_appliances", "categories", "asked")
FIXED_BLOCKERS = {"locked", "protected_target", "requires_installation_choice", "dims_unknown",
                  "invalid_target", "multiple_actions", "ambiguous_target", "existing_single",
                  "finish_conflict", "finish_missing"}
FINISH_STYLES = {"white": "white", "beige": "natural", "gray": "modern", "wood": "nordic", "dark": "dark"}


def enabled() -> bool:
    return os.getenv("HAUNI_LLM_DESIGN_DEV") == "1"


def _reply(status, zone, message, trace, **data):
    return {"type": "design_text", "status": status, "zone_id": zone, "message": message,
            "trace_id": trace, **data}


def _finish_plan(service, decision, draft, previous):
    finishes = dict(previous.get("finishes") or {})
    style = decision.finish_look or "style"
    if decision.finishes:
        ranked = service._design_finishes(FINISH_STYLES.get(style, decision.style or "natural"), [])
        finishes.update({kind: ranked[kind] for kind in decision.finishes if kind in ranked})
    return {kind: {"id": v["id"], "tone": v["tone"]}
            for kind, v in finishes.items() if kind not in draft.get("preserve_finishes", ())}


def _operations(decision, targets, previous, draft_keep):
    by_id = {row["id"]: row for row in targets}
    result = [dict(op) for op in previous.get("operations", [])]
    for op in decision.operations:
        saved = op.model_dump()
        if op.action not in ("replace", "add"):
            saved["product_id"] = None
        if op.action == "add":
            if op.target_id or not op.category:
                return [], "target"
            if saved not in result:
                result.append(saved)
            continue
        if op.target_id not in by_id:
            return [], "target"
        row = by_id[op.target_id]
        if op.category and op.category != row["category"]:
            return [], "target"
        if op.action in ("move", "replace"):
            if row["locked"]:
                return [], "unlock"
            if op.target_id in draft_keep:
                return [], "constraint"
        result = [old for old in result if old["target_id"] != op.target_id]
        if op.action != "restore":
            result.append({**saved, "category": row["category"]})
    for op in result:
        if op["action"] in ("move", "replace"):
            row = by_id.get(op["target_id"])
            if row is None:
                return [], "target"
            if row["locked"]:
                return [], "unlock"
            if row["id"] in draft_keep:
                return [], "constraint"
    return result, None


class DesignTextMixin:
    def _text_previous(self, token, pid, zone_id, version):
        with self._design_proposals_lock:
            item = self._design_proposals.get(token) if token else None
            if (item and item["expires"] > time.monotonic() and item["pid"] == pid
                    and item["zone_id"] == zone_id and item["version"] == version):
                return item
        return {}

    def design_text_turn(self, pid: str, prompt: str, draft: dict, text_state: dict) -> dict:
        from .service import Invalid

        trace = secrets.token_hex(8)
        prompt = prompt.strip()
        if not prompt:
            raise Invalid("원하는 것을 적어 주세요")
        project = self.get_project(pid)
        if blocked := hauni_scope.check(prompt):
            return blocked
        zone_id = draft.get("zone_id")
        if not zone_id:
            return _reply("needs_zone", None, "설계할 영역을 먼저 골라 주세요.", trace)
        zone = self.get_zone(pid, zone_id)
        version = project["version"]
        token = text_state.get("previous_turn")
        previous = self._text_previous(token, pid, zone_id, version)
        if token and not previous:
            return _reply("stale", zone_id, "설계 조건이 바뀌었어요. 이어서 바꿀 내용을 다시 말씀해 주세요.", trace)
        targets = self.design_furniture_targets(pid, zone_id)
        existing = {i["id"]: i["mode"] for i in text_state.get("existing", [])}
        if existing.keys() - {row["id"] for row in targets if row["kind"] == "appliance"}:
            raise Invalid("선택한 영역의 기존 가전을 다시 확인해 주세요")
        draft_keep = {i for i, mode in existing.items() if mode == "keep"}
        catalog = self.catalog.products
        catalog_categories = {p.category for p in catalog if p.listed and not p.withdrawn}
        skus = {p.sku for p in catalog if not p.withdrawn}
        context = {
            "request": prompt, "zone": {"id": zone_id, "purpose": zone["purpose"]},
            "draft": {**{k: draft[k] for k in DRAFT_KEYS if k in draft},
                      "selected_product_ids": [s for s in draft.get("skus", []) if s in skus],
                      "needs": draft.get("needs"), "existing": existing},
            "targets": targets,
            "previous": {k: previous[k] for k in ("operations", "style", "finishes", "priority") if k in previous},
            "categories": sorted(catalog_categories | set(FURNITURE_CATEGORIES) | {"light"}),
        }
        try:
            decision = ai_design_text.decide(context, trace)
        except ai_design_text.ModelFailed:
            return _reply("retry", zone_id, "하우니가 설계 요청을 읽지 못했어요. 다시 시도해 주세요.", trace)
        LOG.info("design_text task trace=%s work=%s actions=%s finishes=%s", trace, decision.next,
                 ",".join(op.action for op in decision.operations), ",".join(decision.finishes))
        if decision.next == "confirm":
            return _reply("confirmation", zone_id, QUESTIONS[decision.confirm or "constraint"], trace)
        if decision.next == "done":
            return _reply("done", zone_id, "지금 설계를 유지할게요.", trace)
        if decision.next == "catalog":
            if not decision.finishes and not any(op.action != "keep" for op in decision.operations):
                return self._text_catalog(zone_id, prompt, decision, catalog_categories, trace)
            # A catalog step with model-selected edits means selecting assets
            # for a proposal. Generation still performs scope and fit checks.
            LOG.info("design_text task trace=%s work=catalog_then_plan", trace)
        return self._text_plan(pid, zone_id, version, prompt, draft, draft_keep, previous, targets,
                               catalog_categories, context, decision, trace)

    def _text_catalog(self, zone_id, prompt, decision, categories, trace):
        category, query = decision.catalog_category, decision.catalog_query
        if ((category and category not in categories) or (query and query.casefold() not in prompt.casefold())
                or not (category or query)):
            return _reply("confirmation", zone_id, "찾을 가전 종류나 모델명을 말씀해 주세요.", trace)
        found = self.catalog.search(category=category, query=query, global_model_query=bool(query))
        products = [{"sku": p.sku, "name": p.name, "price_krw": p.price_krw}
                    for p in found if p.listed and not p.withdrawn][:5]
        LOG.info("design_text outcome trace=%s work=catalog count=%d", trace, len(products))
        if not products:
            return _reply("blocked", zone_id, "등록된 카탈로그에 그 조건을 충족하는 모델이 없어요.", trace)
        lines = [f"{p['name']} ({p['sku']})" for p in products]
        return _reply("done", zone_id, "카탈로그에서 찾은 가전이에요.\n" + "\n".join(lines), trace,
                      products=products)

    def _text_product_id(self, category, sku):
        if category == "light":
            ids = (m["key"] for m in self.light_models()["models"])
        elif category in FURNITURE_CATEGORIES:
            traits = furniture_catalog.load()
            ids = (size["sku"] for key, variant in traits["variants"].items()
                   if variant["category"] == category for size in furniture_catalog.sizes(traits, key))
        else:
            ids = (p.sku for p in self.catalog.search(category=category, query=sku, global_model_query=True)
                   if p.category == category and p.listed and not p.withdrawn)
        return next((known for known in ids if known.casefold() == sku.casefold()), None)

    def _text_plan(self, pid, zone_id, version, prompt, draft, draft_keep, previous, targets, categories,
                   context, decision, trace):
        source = previous if decision.continue_previous else {}
        if decision.continue_previous and not source:
            return _reply("stale", zone_id, "이 편집기에 이어서 바꿀 안이 없어요. 변경할 내용을 다시 말씀해 주세요.", trace)
        operations, confirmation = _operations(decision, targets, source, draft_keep)
        if confirmation:
            return _reply("confirmation", zone_id, QUESTIONS[confirmation], trace)
        purchases = [op for op in operations if op["action"] in ("replace", "add") and op["category"] in categories]
        needs = draft.get("needs") or {}
        if purchases and (draft.get("no_appliances") or draft.get("appliance_mode") == "none"
                          or any(op["category"] in needs.get("excluded", []) for op in purchases)):
            return _reply("confirmation", zone_id, "기존 초안에서 제외한 가전이에요. 설계 조건에서 포함할 가전을 골라 주세요.", trace)

        # Product IDs are literal user text (or a still-valid prior choice) and must be in the matching catalog category.
        inherited = {op["product_id"] for op in source.get("operations", [])}
        for op in operations:
            category, sku = op["category"], op["product_id"]
            if op["action"] == "add" and category not in categories | set(FURNITURE_CATEGORIES) | {"light"}:
                return _reply("confirmation", zone_id, QUESTIONS["target"], trace)
            if sku and (sku not in inherited and not re.search(
                    rf"(?<![\w.-]){re.escape(sku)}(?![\w.-])", prompt, re.IGNORECASE)):
                return _reply("confirmation", zone_id, "요청에 적힌 모델명을 확인해 주세요.", trace)
            if sku:
                canonical = self._text_product_id(category, sku)
                if canonical is None:
                    return _reply("blocked", zone_id, "카탈로그에서 해당 제품을 확인할 수 없어요.", trace)
                op["product_id"] = canonical

        # Apply the same catalog filters as the design panel to already-confirmed appliance conditions.
        # The retry receives the same candidate set, even when the first placement fails.
        confirmed = {k: v for k, v in needs.items() if v}
        confirmed["prefs"] = {k: v for k, v in (needs.get("prefs") or {}).items() if v}
        has_filters = any(confirmed.get(k) for k in ("budget_krw", "dimensions", "unit_caps", "caps", "query", "prefs"))
        prices = {}
        if purchases and has_filters:
            wanted = list(dict.fromkeys(op["category"] for op in purchases))
            recommendations = self.assembly_recommendations(
                pid, scope=draft.get("scope") or "space", zone_id=zone_id, needs={**confirmed, "wanted": wanted},
            )
            if recommendations.get("budget_question"):
                return _reply("confirmation", zone_id, "저장된 예산이 전체 금액인지 가전 한 대당 금액인지 정해 주세요.", trace)
            rows = recommendations["recommendations"]
            prices = {row["sku"]: row.get("price_krw") for row in rows}
            for op in purchases:
                allowed = [row["sku"] for row in rows if row.get("category") == op["category"]]
                if not allowed or op["product_id"] and op["product_id"] not in allowed:
                    group = next((item for item in recommendations.get("groups", [])
                                  if item["category"] == op["category"]), {})
                    message = (group.get("empty") or {}).get("why") or "선택하신 모델이 초안의 가전 조건과 맞지 않아요."
                    return _reply("blocked", zone_id, message, trace)
                op["candidate_product_ids"] = allowed
        style = decision.style or source.get("style")
        priority = decision.priority or source.get("priority") or draft.get("priority")
        finishes = _finish_plan(self, decision, draft, source)
        edited = [op for op in operations if op["action"] != "keep"]
        if not edited and not finishes:
            return _reply("done", zone_id, "요청하신 대상은 원래 설계에 그대로 있어요.", trace)

        result = self.design_furniture_plan(pid, zone_id, edited, style, finishes=finishes,
                                            alternative=priority == "compact")
        if not result["proposals"]:
            # The retry can broaden only positions/sizes of the same allowed operations.
            blockers = result.get("blockers", [])
            if blockers and not any(b["code"] in FIXED_BLOCKERS for b in blockers) and priority != "compact":
                try:
                    retry = ai_design_text.decide({
                        **context, "decision": decision.model_dump(), "blockers": blockers,
                    }, trace, retry=True)
                except ai_design_text.ModelFailed:
                    return _reply("retry", zone_id, "다른 안을 검토하지 못했어요. 다시 시도해 주세요.", trace)
                if retry.try_alternative:
                    result = self.design_furniture_plan(pid, zone_id, edited, style, finishes=finishes,
                                                        alternative=True)
        proposals = result["proposals"]
        blockers = result.get("blockers", [])
        LOG.info("design_text outcome trace=%s work=plan count=%d blockers=%s", trace, len(proposals),
                 ",".join(sorted({b["code"] for b in blockers})))
        unknowns = list(dict.fromkeys(r["message"] for r in result.get("unknowns", [])))
        if not proposals:
            message = "\n".join(dict.fromkeys(b["message"] for b in blockers))
            return _reply("blocked", zone_id, message or "선택한 조건에서 가능한 안이 없어요.", trace, unknowns=unknowns)
        if self.get_project(pid)["version"] != version:
            return _reply("retry", zone_id, "그 사이 집이 바뀌었어요. 새 상태에서 다시 시도해 주세요.", trace)
        proposed = proposals[0]
        if purchases and needs.get("budget_krw") and needs.get("budget_scope") == "total":
            costs = [prices.get(op["sku"]) for op in proposed["ops"] if op["op"] == "appliance" and not op.get("move")]
            if any(cost is None for cost in costs):
                return _reply("blocked", zone_id, "가격이 미확인인 모델이 있어 합산 예산을 검증할 수 없어요.", trace)
            if sum(costs) > needs["budget_krw"]:
                return _reply("blocked", zone_id, "검증한 배치의 가전 합계가 초안의 합산 예산을 넘어요.", trace)
        token = secrets.token_urlsafe(24)
        with self._design_proposals_lock:
            cache = self._design_proposals
            cache[token] = {"pid": pid, "zone_id": zone_id, "version": version,
                            "expires": time.monotonic() + LEASE_S, "trace": trace,
                            "operations": [{k: v for k, v in op.items() if k != "candidate_product_ids"} for op in operations],
                            "style": style, "priority": priority, "finishes": finishes,
                            "ops": proposed["ops"]}
            while len(cache) > MAX_PROPOSALS:
                cache.popitem(last=False)
        return _reply("ready", zone_id, "선택하신 조건으로 설계안을 준비했어요.", trace, turn_token=token,
                      unknowns=unknowns, proposals=[{"title": proposed.get("title") or "하우니 설계안",
                                                    "summary": proposed.get("summary") or "", "token": token}])

    def design_text_proposal(self, pid: str, token: str, *, apply: bool) -> dict:
        from .service import NotFound

        if not enabled():
            raise NotFound("개발용 설계 기능이 꺼져 있어요")
        with self._design_proposals_lock:
            p = self.get_project(pid)
            item = self._design_proposals.get(token)
            if not item or not self._text_previous(token, pid, item["zone_id"], p["version"]):
                raise Conflict("설계안이 만료되었거나 집이 바뀌었어요. 다시 요청해 주세요")
            action = "apply" if apply else "preview"
            execute = self.furniture_style_apply if apply else self.furniture_style_preview
            try:
                result = execute(pid, item["zone_id"], item["ops"], verified=True,
                                 expected_version=item["version"])
            except (ValueError, Conflict):
                LOG.info("design_text outcome trace=%s work=%s result=rejected", item["trace"], action)
                raise
            LOG.info("design_text outcome trace=%s work=%s result=ok", item["trace"], action)
            if apply:
                self._design_proposals.pop(token, None)
            return result
