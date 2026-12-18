"""함께 보는 기준본: 집 한 판(기준본)에서 역할마다 맡을 항목을 만들고, 무엇이 바뀌었는지 센다.

판정은 하지 않는다. 항목마다 sig(그 항목이 기대는 숫자만 모은 해시)를 붙여서, 확인한 뒤 그 숫자가 바뀌면
그 확인만 '다시 확인'이 되게 한다. 상태를 바꾸는 일은 service_handover.py가 한다.
"""
from __future__ import annotations

import hashlib
import json
import math

ROLES = {"designer": "설계·시공", "electric": "전기 공사", "plumbing": "설비 공사", "furniture": "가구",
         "store": "LG 매장", "installer": "설치기사", "mover": "이사업체", "office": "관리사무소"}
_MOVE = ["store", "furniture", "installer", "mover", "office"]
JOURNEYS = {"remodel": ["designer", "electric", "plumbing", "furniture", "store", "installer", "office"],
            "move_new": _MOVE, "move_existing": _MOVE}

ELECTRIC = {"outlet_capacity", "power"}
PLUMBING = {"water", "drain", "water_pressure"}
FURNITURE = {"cutout", "installation_kit", "faucet_hole_diameter"}
INSTALLER = ELECTRIC | PLUMBING | FURNITURE | {"floor_level", "ventilation", "wall_anchor", "top_clearance"}
AXES = ("w_mm", "h_mm", "d_mm")  # 자리 실측 축 (site_info can 키와 같음)
PIN_FOR = {t: ("power",) for t in ELECTRIC} | {t: ("water", "drain") for t in PLUMBING}

# 집 항목: 어떤 역할이 보고, 집 정보의 어느 칸에 기대는지
HOUSE = {"schedule": (("office", "mover", "designer"), ("journey", "move_date", "work_from", "work_to"), "일정"),
         "access": (("office", "mover", "installer"), ("access",), "반입 경로·승강기"),
         "cabinet": (("furniture", "installer"), ("cabinet", "drain_h_mm"), "기존 장 상태")}


def _cm(v) -> int:
    return round(float(v) * 100)


def _sig(value) -> str:
    return hashlib.sha1(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:10]


def snapshot(room: dict, placements: list[dict], ic_items: list[dict], pins: list[dict], profile: dict, catalog_get,
             sites: dict | None = None) -> dict:
    """기준본 몸통. room은 room.json 꼴(m), 결과는 cm·도로 반올림해 작은 흔들림에 다시 확인이 뜨지 않게 한다.
    sites: 제품별 자리 실측 조회(site_info) 결과. 잴 수 없는 자리(뒤에 벽 없음·장 안)는 잰 값 항목을 만들지 않는다."""
    walls = {w["wall_id"]: _cm(math.dist(w["start"], w["end"])) for w in room.get("walls") or []}
    by_id = {x["placement_id"]: x for x in placements}
    products = []
    for it in ic_items:
        x = by_id.get(it["placement_id"])
        if x is None:
            continue
        prod = catalog_get(it["sku"])
        site = (sites or {}).get(it["placement_id"]) or {}
        products.append({
            "placement_id": it["placement_id"], "sku": it["sku"], "name": it.get("name") or it["sku"],
            "center_cm": [_cm(v) for v in x.get("center_xz") or (0, 0)], "yaw_deg": round(math.degrees(x.get("yaw_rad") or 0)) % 360,
            "size_m": x.get("size_m"), "in_cab": bool(x.get("in_cab")), "builtin": getattr(prod, "install_type", None) == "built_in",
            "verdict": x.get("verdict"), "wall_id": it.get("wall_id"), "wall_len_cm": walls.get(it.get("wall_id")),
            "site": site.get("measured"), "measurable": site.get("available", True) and not x.get("in_cab"),
            "axes": [k for k in AXES if (site.get("can") or {}).get(k, True)],
            "checks": [{"type": c["type"], "label": str(c.get("note") or c["type"]).split(" · ")[0], "status": c["status"]}
                       for c in (it.get("feasibility") or {}).get("checks") or []]})
    return {"products": products,
            "pins": [{"pin_id": p["pin_id"], "kind": p["kind"], "at_cm": [_cm(v) for v in p["xz"]] if p.get("xz") else None}
                     for p in pins or []],
            "walls": [{"wall_id": k, "len_cm": v} for k, v in walls.items()],
            "profile": profile or {}}


def items_for(snap: dict) -> list[dict]:
    """역할 전부의 항목. id = 역할:제품(또는 house):종류. 같은 점검을 두 역할이 맡으면 sig는 같고 답은 따로다."""
    out = []
    profile = snap.get("profile") or {}

    def add(roles, key, kind, label, sig_value, placement_id=None, check_type=None, **extra):
        sig = _sig(sig_value)
        for role in roles:
            out.append({"id": f"{role}:{key}", "role": role, "kind": kind, "label": label,
                        "placement_id": placement_id, "check_type": check_type, "sig": sig, **extra})

    for p in snap.get("products") or []:
        plid, base = p["placement_id"], [p["sku"], p["center_cm"], p["yaw_deg"], p["in_cab"]]
        for c in p.get("checks") or []:
            t = c["type"]
            if t == "carry":
                add(("installer", "mover"), f"{plid}:carry", "carry", c["label"], [base, profile.get("access")], plid, t)
                continue
            if t not in INSTALLER:
                continue
            roles = ["installer"]
            if t in ELECTRIC:
                roles.append("electric")
            if t in PLUMBING:
                roles.append("plumbing")
            if t in FURNITURE and (p["builtin"] or p["in_cab"]):
                roles.append("furniture")
            pins = [q["at_cm"] for q in snap.get("pins") or [] if q["kind"] in PIN_FOR.get(t, ())]
            add(roles, f"{plid}:{t}", "check", c["label"], [base, pins], plid, t)
        if p.get("measurable", not p["in_cab"]) and p.get("axes", AXES):
            add(("furniture",) if p["builtin"] else ("installer",), f"{plid}:measure", "measure", "놓을 자리 폭·높이·깊이",
                [base, p.get("wall_len_cm"), p.get("site")], plid, axes=list(p.get("axes", AXES)))
        add(("store", "designer"), f"{plid}:model", "model", f"모델 {p['sku']}", [base, p.get("verdict")], plid)
    for kind, (roles, keys, label) in HOUSE.items():
        add(roles, f"house:{kind}", kind, label, [profile.get(k) for k in keys])
    return out


def item_state(answer: dict | None, item: dict | None) -> str:
    if item is None:
        return "gone"
    if answer is None:
        return "open"
    if answer.get("sig") != item["sig"]:
        return "recheck"
    return "issue" if answer.get("status") == "issue" else "ok"


PROFILE_NAMES = {"journey": "여정", "move_date": "이사일", "work_from": "공사 시작일", "work_to": "공사 끝나는 날",
                 "access": "반입 경로", "cabinet": "기존 장", "drain_h_mm": "배수구 높이", "contact": "연락처"}
PIN_NAMES = {"power": "콘센트", "water": "급수", "drain": "배수"}


def diff(prev: dict | None, cur: dict) -> list[dict]:
    """prev 기준본에서 cur까지 바뀐 것. 처음 고정할 때(prev 없음)는 비교할 것이 없다."""
    if prev is None:
        return []
    out = []
    a = {p["placement_id"]: p for p in prev.get("products") or []}
    b = {p["placement_id"]: p for p in cur.get("products") or []}
    for k, p in b.items():
        if k not in a:
            out.append({"kind": "product_added", "label": f"{p['name']} 더함"})
            continue
        q = a[k]
        if q["sku"] != p["sku"]:
            out.append({"kind": "model_changed", "label": f"{p['name']} 모델 {q['sku']} → {p['sku']}"})
        moved = round(math.dist(q["center_cm"], p["center_cm"]))
        if moved or q["yaw_deg"] != p["yaw_deg"]:
            out.append({"kind": "product_moved", "label": f"{p['name']} 옮김" + (f" {moved} cm" if moved else " (방향)")})
        if q.get("site") != p.get("site"):
            out.append({"kind": "site_measured", "label": f"{p['name']} 잰 값 바뀜"})
        if q.get("verdict") != p.get("verdict"):
            out.append({"kind": "verdict_changed", "label": f"{p['name']} 자리 판정 바뀜"})
    out += [{"kind": "product_removed", "label": f"{q['name']} 뺌"} for k, q in a.items() if k not in b]
    wa = {w["wall_id"]: w["len_cm"] for w in prev.get("walls") or []}
    for w in cur.get("walls") or []:
        if w["wall_id"] in wa and wa[w["wall_id"]] != w["len_cm"]:
            out.append({"kind": "wall_changed", "label": f"벽 {w['wall_id']} {wa[w['wall_id']]} → {w['len_cm']} cm"})
    pa = {p["pin_id"]: p for p in prev.get("pins") or []}
    pb = {p["pin_id"]: p for p in cur.get("pins") or []}
    for k, p in pb.items():
        name = PIN_NAMES.get(p["kind"], p["kind"])
        if k not in pa:
            out.append({"kind": "pin_added", "label": f"{name} 핀 더함"})
        elif pa[k]["at_cm"] != p["at_cm"]:
            out.append({"kind": "pin_moved", "label": f"{name} 핀 옮김"})
    out += [{"kind": "pin_removed", "label": f"{PIN_NAMES.get(p['kind'], p['kind'])} 핀 뺌"} for k, p in pa.items() if k not in pb]
    fa, fb = prev.get("profile") or {}, cur.get("profile") or {}
    for k in sorted(set(fa) | set(fb)):
        if fa.get(k) != fb.get(k):
            out.append({"kind": "profile_changed", "label": f"집 정보 {PROFILE_NAMES.get(k, k)} 바뀜"})
    return out


def changes(prev: dict | None, cur: dict) -> list[dict]:
    """새 기준본을 보낼 까닭. diff 목록에 안 잡히는 것으로 항목 sig만 바뀌어도 한 줄을 남긴다
    (그래야 '다시 확인'만 뜨고 고객은 보낼 단추가 없는 일이 없다). 고정·고객 보기 둘 다 이것 하나로 판단한다."""
    out = diff(prev, cur)
    if prev is not None and not out and \
            {i["id"]: i["sig"] for i in prev.get("items") or []} != {i["id"]: i["sig"] for i in items_for(cur)}:
        out.append({"kind": "other", "label": "설치 조건 바뀜"})
    return out
