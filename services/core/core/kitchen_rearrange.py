"""하우니 주방 전체 재배치: 옮길 수 있는 기존 가전을 가르고, 배치안마다 무엇이 바뀌는지 네 묶음으로 정리한다.

판정은 하지 않는다. 배치·설치 판정은 service_plans·service_layouts가 계산한 결과를 그대로 옮겨 적는다.
"""
from __future__ import annotations

from .decor import DECOR, PREFIX
from .kitchen_area import near_or_in
from .service_furniture_review import FIXED_DECOR
from recommender.kitchen_install import CONFIRMED

# 새 자리의 연결을 확인해야 옮길 수 있는 가전. 값: (확인할 현장 항목들, 보류 까닭)
CONNECTED = {
    "dishwasher": (("dishwasher_connections",),
                   "급배수·전원 연결 가전이라 새 자리의 급배수 연결을 확인하기 전에는 현재 자리에 둬요"),
    "cooktop": (("cooktop_power",),
                "전용 전원 연결 가전이라 새 자리의 전원 용량·배선을 확인하기 전에는 현재 자리에 둬요"),
    "water_purifier": (("sink_supply", "sink_drain"),
                       "급배수 연결 가전이라 새 자리의 급수·배수 연결을 확인하기 전에는 현재 자리에 둬요"),
}
BUILT_IN = "기존 장에 설치된 빌트인 가전이라 분리·이동 가능 여부를 확인하기 전에는 현재 자리에 둬요"


def hold_reason(category: str | None, placement: dict, site_checks: dict) -> str | None:
    """'설계 안에서 이동 허용'을 골라도 지금은 옮기지 않을 까닭. 옮겨도 되면 None."""
    if placement.get("in_cab"):
        return BUILT_IN
    rule = CONNECTED.get(category or "")
    # 설치 판정(kitchen_install._site)과 같은 기준: 실측·현장 확인값만 확인으로 본다 (스캔 짐작은 아님)
    if rule and not all((site_checks.get(key) or {}).get("state") == "ok"
                        and (site_checks.get(key) or {}).get("origin") in CONFIRMED for key in rule[0]):
        return rule[1]
    return None


def _inside(xz, polygon):
    return xz is not None and near_or_in(xz, polygon, 0)


def summary(service, project, polygon, candidate, *, reused, held, keep, furniture, new_skus):
    """옮긴 기존 물건 / 제자리에 둔 물건 / 새로 넣은 가전·빌트인 / 확인 필요.

    reused: 새 장으로 옮긴 기존 가전 id. held: {id: 보류 까닭}. keep: '현재 자리 유지'로 고른 id.
    furniture: 옮길 수 있는 일반 가구 {id: 이름}. new_skus: 이번에 새로 넣는 모델 (한 대마다 한 줄)."""
    from .service_home import CAT_KO

    placements = project["scene_state"].get("placements") or []
    changes = candidate.get("furniture_changes") or {}
    moved_ids = {m["object_id"] for m in changes.get("moves") or []}
    hidden_ids = {h["object_id"] for h in changes.get("hide") or []}

    def appliance(p):
        return f"기존 {CAT_KO.get(service._cat(p['sku']), '가전')} ({service._plan_name(p['sku'])})"

    moved = [{"id": m["object_id"], "kind": "furniture", "label": m["label"], "center_xz": m["center_xz"],
              "yaw_rad": m["yaw_rad"], "distance_m": m["distance_m"], "turned": bool(m.get("turned"))}
             for m in changes.get("moves") or []]
    kept, checks = [], []
    for p in placements:
        sku = p.get("sku") or ""
        if p.get("cab") or sku.startswith(PREFIX) or not service._cat(sku) or not _inside(p.get("center_xz"), polygon):
            continue
        if p["placement_id"] in reused:
            moved.append({"id": p["placement_id"], "kind": "appliance", "sku": sku, "label": appliance(p)})
            continue
        reason = held.get(p["placement_id"]) or ("현재 자리 유지로 고른 가전이에요" if p["placement_id"] in keep
                                                  else "이번 설계에서 옮기지 않는 기존 가전이에요")
        kept.append({"id": p["placement_id"], "kind": "appliance", "sku": sku, "label": appliance(p), "reason": reason})
        if p["placement_id"] in held:
            checks.append(f"{appliance(p)}: {reason}")
    for i, label in furniture.items():
        if i not in moved_ids and i not in hidden_ids:
            kept.append({"id": i, "kind": "furniture", "label": label,
                         "reason": "현재 자리 유지로 고른 가구예요" if i in keep else "옮기지 않아도 배치할 수 있어요"})
    for p in placements:
        kind = (p.get("sku") or "").removeprefix(PREFIX)
        if (p.get("sku") or "").startswith(PREFIX) and kind in FIXED_DECOR and _inside(p.get("center_xz"), polygon):
            kept.append({"id": p["placement_id"], "kind": "fixed", "label": DECOR[kind]["label"],
                         "reason": "고정 설비라 이번 작업에서 옮기지 않아요"})
    cabinets = [p for p in placements if p.get("cab") and _inside(p.get("center_xz"), polygon)]
    if cabinets:
        kept.append({"id": "existing_cabinets", "kind": "fixed", "label": f"기존 맞춤장 {len(cabinets)}개",
                     "reason": "기존 붙박이장은 이번 작업에서 옮기지 않아요"})
    added = [{"kind": "appliance", "sku": sku, "label": service._plan_name(sku)} for sku in new_skus]
    made = ", ".join(f"{f['label']} {f['count']}개" for f in candidate.get("furniture") or [])
    if made:
        added.append({"kind": "built_in", "label": f"새 맞춤장: {made}"})
    checks += list(candidate.get("site_checks") or [])
    if moved_ids:
        checks.append("옮긴 가구 자리의 바닥·콘센트·조명 위치는 현장에서 확인해 주세요")
    return {"moved": moved, "kept": kept, "added": added,
            "removed": [{"id": h["object_id"], "label": h["label"]} for h in changes.get("hide") or []],
            "checks": list(dict.fromkeys(checks))}


def with_moves_rank(candidate) -> None:
    """'옮길 기존 물건 수'를 표시한다. plan_select.order_key가 설치·통로·동선·수납이 비슷한 안끼리만 덜 옮기는 안을 앞에 둔다.
    rank_key는 바꾸지 않는다: 일부·공사안과 같은 길이로 비교되기 때문이다."""
    if candidate.get("_rearrange"):
        return
    candidate["_rearrange"] = True
    candidate["_moved"] = len((candidate.get("furniture_changes") or {}).get("moves") or [])
