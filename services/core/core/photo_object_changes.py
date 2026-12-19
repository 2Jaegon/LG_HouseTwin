"""Resolve spoken photo edits against one live region and a single draft."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
from itertools import combinations
from math import comb
import secrets
from dataclasses import dataclass

from .ai_photo_intent import photo_item_source
from .catalog_query import category_mentions, category_metadata, model_matches_in_text, normalize_query
from .decor import DECOR, PREFIX, is_decor
from .service_area_design import inside_placement, object_placement
from .service_groups import OBJECT_KO

# The API uses one server process. A restart invalidates in-flight previews.
_TOKEN_KEY = secrets.token_bytes(32)
_FURNITURE = {
    "table": ("식탁", "탁자", "테이블"), "dining_table": ("식탁", "테이블"),
    "coffee_table": ("테이블", "커피 테이블"), "cabinet": ("수납장", "선반", "장식장"),
    "storage": ("수납장", "선반", "장식장"), "cupboard": ("수납장", "장식장"),
    "chair": ("의자",), "armchair": ("안락의자", "의자"), "sofa": ("소파",),
    "tv_console": ("TV장", "거실장"), "stove": ("가스레인지", "조리기기", "레인지"),
    "television": ("TV", "텔레비전"),
}
_KEEP_OTHERS = re.compile(r"나머지|다른|그\s*외|기타")
_QUANTITY = {"두": 2, "둘": 2, "세": 3, "셋": 3, "네": 4, "넷": 4, "다섯": 5}
_COUNT = re.compile(r"(\d{1,2}|두|둘|세|셋|네|넷|다섯)\s*(?:대|개)(?!당|용|로|형)")


@dataclass(frozen=True)
class PhotoTarget:
    key: str
    source: str
    label: str
    detail: str
    category: str = ""
    sku: str = ""
    can_remove: bool = True


def seal_photo_token(kind, **claims):
    raw = json.dumps({"kind": kind, **claims}, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    signature = hmac.digest(_TOKEN_KEY, raw, "sha256")
    return base64.urlsafe_b64encode(signature + raw).decode("ascii").rstrip("=")


def open_photo_token(token, kind):
    try:
        packed = base64.b64decode(token + "=" * (-len(token) % 4), altchars=b"-_", validate=True)
        tag, raw = packed[:32], packed[32:]
        if hmac.compare_digest(tag, hmac.digest(_TOKEN_KEY, raw, "sha256")):
            claims = json.loads(raw)
            if claims.get("kind") == kind:
                return claims
    except (ValueError, UnicodeError):
        pass
    return None


def photo_turn_binding(scene, prompt, photo, skus):
    return hashlib.sha256(json.dumps([scene, prompt, hashlib.sha256(photo[1].encode("ascii")).hexdigest(), skus],
                                     ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()


def _existing_targets(service, room, project, zone, labels):
    state = project["scene_state"]
    places = state["placements"]
    hidden = set(state.get("hidden_objects") or [])
    locked = set(state.get("locked") or [])
    supports = {item.get(key) for item in places for key in ("on", "in_cab", "host_of", "stack_on")}
    joined = {i for group in room.joined_groups for i in group.object_ids}
    island = (state.get("kitchen_assembly") or {}).get("island") or {}
    assembled = set(island.get("placement_ids") or ()) | {island.get("placement_id")}
    origin = min(p[0] for p in zone["polygon_m"]), min(p[1] for p in zone["polygon_m"])

    def position(x, z):
        return f"도면 기준 가로 {round((x-origin[0])*100):,} cm·세로 {round((z-origin[1])*100):,} cm"

    for item in places:
        key = item["placement_id"]
        if key in hidden or not inside_placement(item, zone["polygon_m"]):
            continue
        sku = item["sku"]
        appliance = not is_decor(sku)
        decor = DECOR.get(sku[len(PREFIX):], {}) if not appliance else {}
        category = service._cat(sku) if appliance else (decor.get("v2_category") or decor.get("model") or "")
        detail = service._thing(room, project, key)["label"]
        label = labels.get(category) or detail
        fixed = (key in locked or key in supports or key in assembled or sku in service.FLOOR_STRUCTURES
                 or decor.get("group") == "structure" or item.get("run")
                 or (item.get("cab") or {}).get("run") or item.get("host_of")
                 or item.get("planning_zone_id") not in (None, zone["zone_id"]))
        display = f"{detail} ({sku})" if appliance else detail
        yield PhotoTarget(key, "placement", label, f"{display} · 배치됨 · {position(*item['center_xz'])}",
                          category or "", sku if appliance else "", not fixed)
    for obj in room.objects:
        key, category = obj.object_id, obj.category
        if key in hidden or not inside_placement(object_placement(obj), zone["polygon_m"]):
            continue
        label = "붙박이장" if obj.plan_builtin else labels.get(category) or OBJECT_KO.get(category, "기존 가구")
        fixed = (key in locked or key in supports or key in joined or obj.plan_builtin
                 or obj.scan_depth_m is not None or obj.lidar and (obj.lidar.slot or obj.lidar.counter_height_m)
                 or category in {"sink", "toilet", "bathtub", "stairs", "fireplace"})
        yield PhotoTarget(key, "object", label,
                          f"{label} · 기존 스캔 · {position(obj.position[0], obj.position[2])}", category, can_remove=not fixed)


def _targets(service, room, project, zone, skus):
    products = {p.sku: p for p in service.catalog.products}
    labels = {row["id"]: row["label"] for row in category_metadata(products.values())}
    existing = list(_existing_targets(service, room, project, zone, labels))
    pending = [PhotoTarget(f"draft:{i}", "draft", labels[p.category], f"{p.name} ({sku}) · 설계에 담은 {i+1}번",
                           p.category, sku) for i, sku in enumerate(skus) if (p := products.get(sku))]
    return existing + pending, products


def _matches(term, targets, products):
    source = photo_item_source(term)
    if source:
        targets = [target for target in targets if (target.source == "draft") == (source == "draft")]
    name = normalize_query(term)
    if explicit := re.search(r"#([a-z0-9_:-]+)", name):
        return [target for target in targets if normalize_query(target.key) == explicit[1]]
    exact = [target for target in targets if normalize_query(target.key) == name]
    if exact:
        return exact
    model = {p.sku for p in model_matches_in_text(term, products.values())}
    if model:
        return [target for target in targets if target.sku in model]
    # A furniture name such as "냉장고장" must never be treated as its appliance.
    mentions = category_mentions(term)
    categories = {cat for _, end, cat in mentions if not re.match(r"\s*(?:장|선반)", term[end:])}
    def furniture_rank(target):
        if target.sku or target.label in {"가구", "기존 가구"}:
            return 0
        words = map(normalize_query, (target.label, *_FURNITURE.get(target.category, ())))
        return max((len(word) for word in words if word in name), default=0)
    ranked = [(target, furniture_rank(target)) for target in targets]
    best_furniture_name = max((rank for _, rank in ranked), default=0)
    return [target for target, rank in ranked if target.category in categories or (rank and rank == best_furniture_name)]


def _requested_count(term, total):
    if re.search(r"모두|전부", term):
        return total
    m = _COUNT.search(term)
    return (int(m[1]) if m[1].isdigit() else _QUANTITY[m[1]]) if m else 1


def _unique(values):
    return list(dict.fromkeys(values))


def resolve_photo_targets(service, room, project, zone, skus, intent, turn_binding, confirmation=None):
    targets, products = _targets(service, room, project, zone, skus)
    decisions = {}
    if confirmation:
        claims = open_photo_token(confirmation["token"], "clarify")
        if not claims or claims["turn"] != turn_binding or confirmation["target_id"] not in claims["choices"]:
            return {"status": "stale", "message": "영역·가전 선택이 바뀌었어요. 현재 설계에서 사진 요청을 다시 보내 주세요."}
        intent = claims["intent"]
        decisions = {**claims["decisions"], claims["item"]: claims["choices"][confirmation["target_id"]]}

    keep_labels, removed, missing, unavailable, keep_keys = [], {}, [], [], set()
    keep_groups = set()
    appliance_types = {p.category for p in products.values()}
    for term in intent["keep"]:
        if _KEEP_OTHERS.search(term) or normalize_query(term) in {
                    "기존가구", "모든가구", "전체가구", "가구", "기존가전", "모든가전", "전체가전", "가전"}:
            appliance = "가전" in term
            keep_labels.append("기존 가전" if appliance else "기존 가구")
            keep_groups.add(appliance)
        else:
            matching = _matches(term, targets, products)
            keep_keys.update(t.key for t in matching)
            keep_labels.extend(t.label for t in matching)

    for term in _unique(intent["remove"]):
        matches = _matches(term, targets, products)
        fixed = [target for target in matches if not target.can_remove]
        choose = [target for target in matches if target.can_remove]
        if not choose:
            if fixed:
                unavailable.extend(t.label for t in fixed)
            else:
                missing.append(term)
            continue
        count = _requested_count(term, len(matches))
        conflict = any(t.key in keep_keys for t in choose)
        decision = decisions.get(term)
        if decision == []:
            keep_labels.extend(t.label for t in choose)
            continue
        if count < 1 or count > len(choose):
            if fixed:
                unavailable.extend(t.label for t in fixed)
            else:
                missing.append(term)
            continue
        if decision:
            choose = [target for target in choose if target.key in decision]
        elif len(matches) > count or conflict:
            main_label = choose[0].label
            what = f"{count}개 조합" if count > 1 else "항목"
            explanation = (f"{main_label}의 유지·제외 요청을 함께 받았어요. 어느 쪽으로 할까요?" if conflict
                           else f"{main_label} 중에서 제외할 {what}을 골라 주세요.")
            options, choices = [], {}
            if comb(len(choose), count) <= 24:
                for i, group in enumerate(combinations(choose, count)):
                    key = f"remove:{i}"
                    options.append({"label": " + ".join(t.detail for t in group) + (" 제외" if conflict else ""),
                                    "target_id": key})
                    choices[key] = [t.key for t in group]
            else:
                explanation = f"제외할 {main_label} {count}대의 모델명이나 도면 위치를 같이 적어 주세요."
            if conflict or not options:
                options.append({"label": f"{main_label} 유지", "target_id": "keep"})
                choices["keep"] = []
            token = seal_photo_token("clarify", turn=turn_binding, intent=intent, decisions=decisions,
                                     item=term, choices=choices)
            return {"status": "needs_confirmation", "message": explanation, "clarification_token": token, "choices": options}
        for target in choose:
            removed[target.key] = target

    # Explicit clarification can remove a target formerly named in the conflicting keep clause.
    removed_labels = _unique(t.label for t in removed.values())
    keep_labels = [name for name in _unique(keep_labels) if name not in removed_labels
                   or any(t.label == name and t.key in keep_keys and t.key not in removed for t in targets)]
    changes = {"remove_ids": [t.key for t in removed.values() if t.source != "draft"],
               "remove_skus": [t.sku for t in removed.values() if t.source == "draft"],
               "keep_labels": keep_labels, "remove_labels": removed_labels}
    spatial = [t for t in targets if t.source != "draft"]
    kept_ids = [t.key for t in spatial if t.key not in removed and (
        t.key in keep_keys or bool(t.sku or t.category in appliance_types) in keep_groups)]
    return {"status": "resolved", "intent": intent, "changes": changes, "missing": _unique(missing),
            "unavailable": _unique(unavailable), "preserve_scene": bool(kept_ids),
            "has_scene": bool(spatial), "kept_ids": kept_ids}


def _clear_photo_assembly_slots(state, removed):
    hosts = {item["in_cab"]: item["sku"] for item in removed if item.get("in_cab")}
    if not hosts:
        return
    for run in (state.get("kitchen_assembly") or {}).get("runs", ()):
        apps = run.get("apps") or {}
        for slot in run.get("slots", ()):
            sku = hosts.get(slot.get("placement_id"))
            if not sku:
                continue
            slot.update(sku=None, recommended=False, status="check")
            module = slot["module_id"]
            if fridge := re.fullmatch(r"fridge([1-9]\d*)", module):
                index = int(fridge[1]) - 1
                fridges = apps.get("fridges") or []
                if index < len(fridges) and (fridges[index] or {}).get("sku") == sku:
                    fridges[index] = None
            elif module in {"dishwasher", "cooktop"} and (apps.get(module) or {}).get("sku") == sku:
                apps[module] = None


def apply_photo_removals(service, room, project, zone, ids):
    targets = {target.key: target for target in _existing_targets(service, room, project, zone, {})}
    if any(key not in targets or not targets[key].can_remove for key in ids):
        return False
    state = project["scene_state"]
    gone = set(ids)
    placed = {key for key in gone if targets[key].source == "placement"}
    scan = [key for key in ids if targets[key].source == "object"]
    if placed:
        removed = [item for item in state["placements"] if item["placement_id"] in placed]
        state["placements"] = [item for item in state["placements"] if item["placement_id"] not in placed]
        _clear_photo_assembly_slots(state, removed)
        service._tidy_groups(project)
    if scan:
        service._hidden(project).extend(scan)
    return True
