"""Confirm missing appliance roles before generating a full Hauni kitchen plan."""
import hashlib
import json

from .kitchen_area import near_or_in


_ROLES = (
    ("refrigerator", "냉장고", {"refrigerator"}, {"kimchi_refrigerator", "freezer"}, "refrigerator"),
    ("cooking", "주 조리기기", {"cooktop", "range", "stove"}, set(), "cooktop"),
)


def kitchen_check(pid, zone, room, scene, request, category, clear=()):
    """Return the current questions, still-valid receipts and live appliances to move."""
    def inside(xz):
        return xz is not None and near_or_in(xz, zone["polygon_m"], 0)

    # Presence alone is not a choice. Compare the confirmed SKU with the live placement.
    hidden = set(scene.get("hidden_objects") or ()) | set(clear or ())
    placements = [p for p in scene.get("placements", []) if p["placement_id"] not in hidden
                  and not p.get("cab") and inside(p.get("center_xz"))]
    picked = request["existing"]
    confirmed = [p for p in placements if picked.get(p["placement_id"], {}).get("sku") == p["sku"]]
    to_move = [p for p in confirmed if picked[p["placement_id"]]["mode"] == "move"]
    # A keep pin or a customer-confirmed item in this area counts as existing.
    # An unplaced item still needs an on-site position before checking collisions.
    owned = [o for o in (scene.get("home") or {}).get("owned", []) if o.get("keep")]
    located = [o for o in owned if inside((o.get("place") or {}).get("center_xz")) or
               not o.get("place") and o.get("confirmed_zone_id") == zone["zone_id"]]
    poses = scene.get("object_poses") or {}
    scans = [
        o for o in room.objects if o.object_id not in hidden
        and inside(poses.get(o.object_id, {}).get("center_xz", (o.position[0], o.position[2])))
    ]
    new_skus = request["new_skus"]
    missing, answers = [], {}
    for key, label, primary, substitutes, recommend in _ROLES:
        relevant = primary | substitutes
        if (any(category(sku) in primary for sku in new_skus)
                or any(category(p["sku"]) in primary for p in confirmed)
                or any(o.get("category") in primary for o in located)):
            continue
        scan_ids = sorted((o.object_id, o.category) for o in scans if o.category in relevant)
        owned_ids = sorted((o["id"], o.get("sku") or "", o["category"]) for o in owned
                           if o["category"] in relevant and (o in located or not (o.get("place") or o.get("confirmed_zone_id"))))
        # Any existing appliance removed, replaced or moved out of the zone invalidates a receipt.
        basis_data = [pid, zone["zone_id"], zone["polygon_m"], key, scan_ids, owned_ids,
                      sorted((p["placement_id"], p["sku"], p["placement_id"] in picked)
                             for p in placements if category(p["sku"]) in relevant),
                      sorted(sku for sku in new_skus if category(sku) in relevant)]
        basis = hashlib.sha256(json.dumps(basis_data, separators=(",", ":")).encode()).hexdigest()
        receipt = request["answers"].get(key)
        if receipt and receipt["basis"] == basis and (receipt["answer"] != "substitute" or substitutes):
            answers[key] = receipt
            continue
        if scan_ids or owned_ids or any(category(p["sku"]) in primary for p in placements):
            question = f"기존 {label}가 있나요?"
        elif key == "refrigerator":
            question = "이번 설계에 냉장고가 빠져 있어요. 냉장고도 넣을까요?"
        else:
            question = "이번 설계에 주 조리기기가 빠져 있어요. 인덕션·쿡탑·레인지도 넣을까요?"
        actions = [{"key": "recommend", "label": f"{label} 추천 보기"},
                   {"key": "existing", "label": f"기존 {label} 있어요"}]
        if substitutes:
            actions.append({"key": "substitute", "label": "김치냉장고·냉동고를 주 냉장고로 써요"})
        actions.append({"key": "skip", "label": "이번에는 빼고 진행"})
        missing.append({"key": key, "basis": basis, "question": question, "category": recommend, "actions": actions})
    return {"missing": missing, "answers": answers}, to_move
