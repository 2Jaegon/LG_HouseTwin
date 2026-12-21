"""전체 가전 조회와 추천: 명시 필수 조건 → 사용자 정렬 → 실제 속성 선호.

실제 등록 제품은 판매·사진·3D·현재 방과 무관하게 조회한다. 구매/자동 배치 지원은 별도 정보다.
본체·설치 공간·타공 제한과 수량을 곱한 예산은 코드로 판정하고, 미확인 설치는 적합으로 올리지 않는다.
가격과 사양은 카탈로그 및 공식 제품명에서만 읽는다. 선택 목록이나 프로젝트는 변경하지 않는다.
"""
from __future__ import annotations

import math
import re

from recommender.fit import required_space

from .ai_products import CATEGORY_KO
from .plan_eligibility import plan_eligible
from .appliance_needs import COOKTOP_LABELS
from .catalog_query import category_metadata, model_matches_in_text, normalize_query, query_products

CAT_KO = CATEGORY_KO  # 공용 카탈로그 표시 이름. 하우니 전용 품목 목록을 두지 않는다.
INSTALL_KO = {"built_in": "빌트인", "built_in_look": "빌트인 핏", "freestanding": "일반 설치"}
TOP_N = 6
CLOSING = "전원·급배수·방열·모델별 설치는 배치안에서 다시 검증해요"


def _pos(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v > 0


def _won(n: int) -> str:
    return f"{n:,}원"


def _man(n: int) -> str:
    return f"{n // 10_000:,}만 원" if n % 10_000 == 0 else _won(n)


def facts(p) -> dict:
    """모델의 확인된 값. 출처: 카탈로그 options, 없으면 LGE.COM 모델명 표기 ('3구', '14인용', '650L')."""
    cap = p.options.get("capacity_l")
    if not _pos(cap):
        m = re.search(r"(?<!\d)(\d{2,4}(?:\.\d+)?)\s*[Llℓ](?![a-zA-Z])", p.name)
        cap = float(m[1]) if m else None
    burners = None
    if p.category == "cooktop":
        m = re.search(r"(\d)\s*구", p.name)
        burners = int(m[1]) if m else None
    places = None
    if p.category == "dishwasher":
        m = re.search(r"(\d{1,2})\s*인용", str(p.options.get("capacity") or "")) or re.search(r"(\d{1,2})\s*인용", p.name)
        places = int(m[1]) if m else None
    colors = " ".join([p.name, *[str(v) for v in p.options.values()], *[c.color or "" for c in p.cmf_options]])
    specific = {key: float(p.options[key]) if _pos(p.options.get(key)) else None
                for key in ("wash_kg", "dry_kg", "screen_cm")}
    kind = p.options.get("kind")
    return {"capacity_l": float(cap) if cap else None, "burners": burners, "place_settings": places, "color_text": colors,
            **specific, "kind": kind.strip() if isinstance(kind, str) and kind.strip() else None}


def _band(people):
    if not people:
        return None
    return (300, 500) if people <= 2 else (500, 700) if people == 3 else (600, 900)


def _fits(p, available, side):
    """True 들어감 · False 안 들어감 · None 치수 모름 (설치 확인 필요)."""
    d = p.product_dims_mm
    if not all(_pos(getattr(d, k)) for k in "whd"):
        return None
    envelope, _ = required_space(p)
    w, depth = envelope["width"], envelope["depth"]
    return not (available is not None and w > available or depth + 600 > side)


def _score(p, f, cat, needs, people):
    """(정렬 키, 이유, 말한 선호와 다른 정도). 필수 조건과 명시 정렬은 호출자가 먼저 적용한다."""
    prefs = needs.get("prefs") or {}
    reasons, key, off_by = [], [], 0
    cap, burners, places = f["capacity_l"], f["burners"], f["place_settings"]
    if cat == "cooktop":
        want = prefs.get("burners_min")
        exact = prefs.get("burners")
        if burners:
            line = f"{burners}구 (모델명 표기)"
            if want:
                line += f" · 냄비 {want}개 동시 사용 {'가능' if burners >= want else '어려움'}"
            reasons.append(line)
        else:
            reasons.append("화구 수 확인 필요")
        miss = (0 if burners and burners >= want else 2 if burners else 1) if want else 0
        target = exact or (2 if people == 1 else 3)
        key += [miss, abs((burners or 0) - exact) if exact else 0, p.install_type != "built_in", abs((burners or 1) - target)]
        off_by = miss + (exact is not None and burners != exact)
    elif cat == "dishwasher":
        want = prefs.get("place_settings")
        reasons.append(f"{places}인용 (공식 표기)" if places else "식기 수용량 확인 필요")
        key += [abs((places or 0) - want) if want else 0, p.install_type != "built_in"]
        off_by = bool(want and places != want)
    elif cat in ("washer", "dryer", "wash_tower", "washer_dryer", "tv", "portable_tv"):
        if f["kind"]:
            reasons.append(f"제품 종류: {f['kind']} (공식 표기)")
        if cat in ("washer", "wash_tower", "washer_dryer"):
            reasons.append(f"세탁 {f['wash_kg']:g} kg (공식 표기)" if f["wash_kg"] else "세탁 용량 확인 필요")
        if cat in ("dryer", "wash_tower", "washer_dryer"):
            reasons.append(f"건조 {f['dry_kg']:g} kg (공식 표기)" if f["dry_kg"] else "건조 용량 확인 필요")
        if cat in ("tv", "portable_tv"):
            reasons.append(f"화면 {f['screen_cm']:g} cm (공식 표기)" if f["screen_cm"] else "화면 크기 확인 필요")
        primary = f["screen_cm"] if cat in ("tv", "portable_tv") else f["dry_kg"] if cat == "dryer" else f["wash_kg"]
        size = prefs.get("capacity")
        key += [-(primary or 0) if size == "large" else primary or math.inf if size == "small" else 0]
    else:
        size = prefs.get("capacity")
        band = _band(people) if cat == "refrigerator" else None
        if cap:
            line = f"용량 {cap:g} L (공식 표기)"
            if band:
                lo, hi = band
                line += f" · {people}인 가구 비교 범위 {lo}–{hi} L {'안' if lo <= cap <= hi else '밖'}"
            reasons.append(line)
        else:
            reasons.append("용량 확인 필요")
        off = (max(band[0] - cap, 0, cap - band[1]) / 100 if cap else 10) if band else 0
        order = -(cap or 0) if size == "large" else (cap or 9999) if size == "small" else 0
        key += [order, off, p.install_type == "freestanding"]
        off_by = bool(off)
    color = prefs.get("color")
    if color:
        hit = color in f["color_text"]
        reasons.append(f"{color} 색상" if hit else f"{color} 색상 아님")
        key.append(not hit)
        off_by += not hit
    reasons.append(INSTALL_KO.get(p.install_type, "설치 방식 확인 필요"))
    return key, reasons, off_by


def _quantity(needs, cat):
    value = (needs.get("quantities") or {}).get(cat, 1)
    return value if type(value) is int and 1 <= value <= 50 else 1


def _dimension_review(p, limits):
    """본체·필요 설치 공간·타공은 서로 대체하지 않는다. 모르는 설치 치수는 미확인으로 남긴다."""
    checks, body_fit = [], True
    for limit in limits:
        kind, axis, cap = limit.get("kind"), limit.get("axis"), limit.get("max_mm")
        if axis not in ("w", "h", "d") or not _pos(cap):
            continue
        source = p.product_dims_mm if kind == "body" else p.cutout_mm if kind == "cutout" else p.required_space_mm
        measured = getattr(source, axis, None)
        body = getattr(p.product_dims_mm, axis, None)
        # 본체 자체가 설치 공간보다 크면 요구 설치자료가 없어도 불가능하다.
        if kind != "cutout" and _pos(body) and body > cap:
            return False, checks, False
        if _pos(measured) and measured > cap:
            return False, checks, body_fit
        if not _pos(measured):
            checks.append(f"{'타공' if kind == 'cutout' else '설치 공간' if kind == 'space' else '본체'} {axis} 치수 확인 필요")
            if kind == "body":
                body_fit = None
    return True, checks, body_fit


def _installation_checks(p):
    checks = ["전원·고정·방열과 현장 설치면 확인 필요"]
    if p.category in ("refrigerator", "kimchi_refrigerator", "freezer", "wine_cellar"):
        checks.append("문·서랍 열림과 측판·상부 여유 확인 필요")
    if p.category in ("dishwasher", "water_purifier", "washer", "washer_dryer", "wash_tower"):
        checks.append("급수 연결과 필요한 배수·호스 경로 확인 필요")
    if p.category == "cooktop" and p.install_type == "built_in":
        checks.append("상판 타공·하부 이격·전원과 호환 후드 확인 필요")
    return checks


def _rank_category(products, cat, needs, people, available, side, installation_doc, eligibility, preferred_skus,
                   premium_when_unbudgeted=False, compact=False):
    budget, cap = needs.get("budget_krw"), (needs.get("caps") or {}).get(cat)
    unit_cap, qty = (needs.get("unit_caps") or {}).get(cat), _quantity(needs, cat)
    premium = premium_when_unbudgeted and not (budget or cap or unit_cap or needs.get("sort") or needs.get("query"))
    each = budget and needs.get("budget_scope") != "total"
    pool = [p for p in products if p.category == cat and not p.demo_only]
    stats = {"total": len(pool), "modeled": 0, "fit": 0, "budget": 0, "min_price": None, "dimensions": 0, "specs": 0, "unknown_price": 0}
    rows = []
    prefs = needs.get("prefs") or {}
    cooktop_kind = prefs.get("cooktop_kind") if cat == "cooktop" else None
    heat_type = COOKTOP_LABELS[cooktop_kind] if cooktop_kind in ("induction", "radiant") else None
    for p in pool:
        modeled = eligibility(p) if eligibility else None
        if eligibility and not modeled:
            continue
        stats["modeled"] += 1
        fit = _fits(p, available, side) if available is not None or math.isfinite(side) else None
        if fit is False:
            continue
        limits = [*(needs.get("dimensions") or {}).get("*", []), *(needs.get("dimensions") or {}).get(cat, [])]
        okay, dim_checks, body_fit = _dimension_review(p, limits)
        if not okay:
            stats["dimensions"] += 1
            continue
        f = facts(p)
        heating = f["kind"] or p.name
        if heat_type and (heat_type not in heating or "하이브리드" in heating or "하이브리드" in p.name):
            stats["specs"] += 1
            continue
        strict = prefs.get("strict") or []
        failed = any(key in strict and prefs.get(key) is not None and (
            (prefs[key] not in f["color_text"] if key == "color" else
             f.get(key) is None or (f[key] < prefs[key] if key == "burners_min" else f[key] != prefs[key])))
            for key in ("burners", "burners_min", "place_settings", "color")
            if (key not in ("burners", "burners_min") or cat == "cooktop") and (key != "place_settings" or cat == "dishwasher"))
        if failed:
            stats["specs"] += 1
            continue
        stats["fit"] += 1
        price = p.price_krw if _pos(p.price_krw) else None
        line = price * qty if price is not None else None
        if price is not None:
            stats["min_price"] = min(stats["min_price"] or line, line)
        else:
            stats["unknown_price"] += 1
        if (budget and (price is None or each and line > budget)
                or cap and (line is None or line > cap) or unit_cap and (price is None or price > unit_cap)):
            continue
        stats["budget"] += 1
        key, reasons, off_by = _score(p, f, cat, needs, people)
        if not all(_pos(getattr(p.product_dims_mm, axis)) for axis in "whd"):
            body_fit = None
            reasons.append("치수 미공개 · 설치 확인 필요")
        else:
            reasons.append(f"본체 {p.product_dims_mm.w:g} × {p.product_dims_mm.h:g} × {p.product_dims_mm.d:g} mm")
        reasons.extend(dim_checks)
        if cap and line:
            reasons.append(f"{CAT_KO.get(cat,cat)} 예산 {_man(cap)} 안")
        elif each and line:
            reasons.append(f"예산 {_man(budget)} 안")
        sort = needs.get("sort")
        evidence = installation_doc(p) if installation_doc else None
        if evidence:
            reasons.insert(0, evidence)
        if modeled:
            reasons.insert(0, modeled)
        if p.sku in preferred_skus:
            reasons.insert(0, "이 집에 이미 배치한 모델")
        if preferred_skus and not sort and not premium:
            key = [p.sku not in preferred_skus, *key]
        if installation_doc and not sort and not premium:
            key = [not evidence, *key]
        if premium:
            footprint = p.product_dims_mm.w * p.product_dims_mm.d if body_fit is not None else math.inf
            key = [body_fit is not True, *key, not bool(evidence) if installation_doc else False,
                   footprint // 100_000 if compact and math.isfinite(footprint) else 0]
            if price is not None:
                reasons.insert(0, "예산 미정 · 공간과 사양이 비슷한 모델 중 높은 가격대 우선")
        price_key = (-price if premium else price) if price is not None else math.inf
        volume = math.prod(getattr(p.product_dims_mm, axis) for axis in "whd") if body_fit is not None else None
        order = ([price_key] if sort == "price_asc" else [-(price or 0)] if sort == "price_desc" else
                 [volume if volume is not None else math.inf] if sort == "size_asc" else
                 [-(volume or 0)] if sort == "size_desc" else []) + key + [price_key, p.sku]
        price_kind = str(p.options.get("price_kind") or "public") if price is not None else "unknown"
        condition = p.options.get("price_condition") or p.options.get("discount_condition")
        if condition:
            reasons.append(f"가격 조건: {condition}")
        rows.append({"sku": p.sku, "category": cat, "price_krw": price, "quantity": qty, "line_total_krw": line,
                     "price_kind": price_kind, "price_condition": condition, "body_fit": body_fit, "install": "check",
                     "installation_checks": _installation_checks(p),
                     "capabilities": {"lookup": True, "model_3d": bool(p.model_3d), "purchase": p.on_sale,
                         "auto_layout": plan_eligible(p.sku)},
                     "capacity_l": f["capacity_l"], "burners": f["burners"], "place_settings": f["place_settings"],
                     "wash_kg": f["wash_kg"], "dry_kg": f["dry_kg"], "screen_cm": f["screen_cm"], "kind": f["kind"],
                     "reasons": reasons, "_key": order + [not p.on_sale] if sort in ("price_asc", "price_desc", "size_asc", "size_desc") else [not p.on_sale] + order, "_off": off_by})
    rows.sort(key=lambda r: r["_key"])
    if needs.get("sort") in ("price_asc", "price_desc"):
        word = "낮은" if needs["sort"] == "price_asc" else "높은"
        for i, row in enumerate(rows, 1):
            if row["price_krw"]:
                row["reasons"].insert(0, f"가격 {word} 순 {i}번째")
    return rows, stats


def _empty(cat, stats, needs, available, label=None):
    name = label or CAT_KO.get(cat, cat)
    if not stats["total"]:
        return {"code": "unregistered", "why": f"등록된 {name} 모델이 없어요", "adjust": ["모델번호를 확인하거나 다른 품목을 골라 주세요"]}
    if not stats["modeled"]:
        return {"code": "model_installation_missing", "why": f"3D 모델과 설치 기준을 모두 확인한 {name} 모델이 없어요", "adjust": []}
    if not stats["fit"]:
        code = "dimensions" if stats["dimensions"] else "specs" if stats["specs"] else "space"
        return {"code": code, "why": f"말씀하신 {'치수' if code == 'dimensions' else '사양' if code == 'specs' else '공간'} 안의 {name} 모델이 없어요",
                "adjust": ["치수·사양 조건을 조정하거나 모델을 직접 비교해 주세요"]}
    low, cap = stats["min_price"], (needs.get("caps") or {}).get(cat)
    budget = cap or needs.get("budget_krw") or (needs.get("unit_caps") or {}).get(cat)
    if low is None:
        return {"code": "price_unknown", "why": f"{name} 가격이 미확인이라 예산을 확인할 수 없어요", "adjust": ["가격을 확인하거나 예산 제한을 풀어 제품 정보를 보세요"]}
    tail = f" (가장 낮은 모델 {_won(low)})"
    return {"code": "budget", "why": f"{name} 예산 {_man(budget)} 안의 모델이 없어요{tail}" if budget else f"조건에 맞는 {name} 모델이 없어요",
            "adjust": [f"{name} 예산을 {_man(low)} 이상으로 검토해 주세요"],
            "deficit_krw": max(0, low - budget) if budget else None}


def _combo(lists, budget):
    """품목별 수량을 곱한 합산 예산. 각 순위 합에서 최소비용만 남기는 정확한 동적 계산."""
    states = {0: (0, [])}
    for rows in lists:
        next_states = {}
        for rank_sum, (cost, picked) in states.items():
            for i, row in enumerate(rows):
                price = row.get("line_total_krw")
                if price is None or cost + price > budget:
                    continue
                rank = rank_sum + i
                if rank not in next_states or cost + price < next_states[rank][0]:
                    next_states[rank] = (cost + price, [*picked, row])
        states = next_states
        if not states:
            return None
    return states[min(states)][1] if states else None


def rank_appliances(products, context, walls, needs=None, *, installation_doc=None, eligibility=None, preferred_skus=(),
                    premium_when_unbudgeted=False) -> dict:
    """전체 카탈로그 조회·추천. 설치 적합 판정이나 저장·선택을 하지 않는다."""
    products, needs = list(products), dict(needs or {})
    metadata = category_metadata(products)
    ids = [m["id"] for m in metadata]
    labels = {m["id"]: m["label"] for m in metadata}
    if cooktop_label := COOKTOP_LABELS.get((needs.get("prefs") or {}).get("cooktop_kind")):
        labels["cooktop"] = cooktop_label
    wanted = list(dict.fromkeys(needs.get("wanted") or []))
    if query := needs.get("query"):
        products = query_products(products, query=query, global_model_query=True) or model_matches_in_text(query, products)
        wanted = list(dict.fromkeys(p.category for p in products)) or wanted
    exact_query = {p.sku for p in products if normalize_query(p.sku) == normalize_query(needs.get("query"))} if needs.get("query") else set()
    excluded = needs.get("excluded") or []
    wanted = [c for c in wanted if c not in excluded]
    owned = [c for c in needs.get("owned") or [] if c not in wanted]
    cats = list(dict.fromkeys([*wanted, *[c for c in ids if c not in wanted]]))
    widths = [b - a for w in walls for a, b in w.get("ranges_mm", [])]
    available = max(widths, default=None)
    kitchen = context.get("kitchen") or {}
    # The shorter bounding-box side is not the operating depth at each wall.
    # Guided recommendations use real wall spans; the planner checks depth per pose.
    side = min(kitchen.get("width_mm") or math.inf, kitchen.get("depth_mm") or math.inf) if walls and not premium_when_unbudgeted else math.inf
    house = context.get("house") or {}
    compact = bool((kitchen.get("area_m2") or math.inf) < 12
                   or house.get("confirmed") and (house.get("area_m2") or math.inf) < 60)
    people = (context.get("household") or {}).get("minimum_people")
    preferred_skus = set(preferred_skus)
    ranked = {c: _rank_category(products, c, needs if c in wanted or not wanted else {}, people, available, side,
                                installation_doc, eligibility, preferred_skus,
                                premium_when_unbudgeted and c in wanted, compact) for c in cats}
    if exact_query:
        for rows, _ in ranked.values():
            rows.sort(key=lambda row: row["sku"] not in exact_query)  # 정확 SKU만 우선, 나머지 사용자 정렬은 유지
    budget, scope = needs.get("budget_krw"), needs.get("budget_scope")
    question, combination = None, None
    requested_lists = [ranked[c][0] for c in wanted]
    combo = _combo(requested_lists, budget) if budget and requested_lists else None
    if budget and wanted and scope == "total":
        if combo:
            total = sum(r["line_total_krw"] for r in combo)
            for c, pick in zip(wanted, combo):
                other_min = sum(min((r["line_total_krw"] for r in ranked[other][0] if r["line_total_krw"] is not None), default=math.inf)
                                for other in wanted if other != c)
                eligible = [r for r in ranked[c][0] if r["line_total_krw"] is not None and r["line_total_krw"] + other_min <= budget]
                rows = [pick, *[r for r in eligible if r["sku"] != pick["sku"]]]
                pick["reasons"].insert(0, f"합계 {_won(total)} · 합산 예산 {_man(budget)} 안 조합")
                ranked[c] = (rows, ranked[c][1])
        else:
            known = [ranked[c][1]["min_price"] for c in wanted]
            minimum = sum(known) if all(p is not None for p in known) else None
            combination = {"items": [], "total_krw": None, "remaining_krw": None,
                           "deficit_krw": max(0, minimum - budget) if minimum is not None else None,
                           "minimum_total_krw": minimum, "price_complete": minimum is not None}
            for c in wanted:
                rows, stats = ranked[c]
                # In guided selection, a missing category or over-budget combination can
                # still leave individually affordable verified models to compare.
                individual = [r for r in rows if r["line_total_krw"] is not None and r["line_total_krw"] <= budget] if eligibility else []
                ranked[c] = (individual, {**stats, "budget": len(individual)})
    elif budget and len(wanted) > 1 and scope is None:
        total_tops = [r["sku"] for r in combo] if combo else [None] * len(wanted)
        each_tops = [ranked[c][0][0]["sku"] if ranked[c][0] else None for c in wanted]
        if each_tops != total_tops:
            question = {"budget_krw": budget, "each": each_tops, "total": total_tops}
    if combination is None:
        top_rows = [ranked[c][0][0] for c in wanted if ranked[c][0]]
        complete = bool(wanted) and len(top_rows) == len(wanted) and all(r["line_total_krw"] is not None for r in top_rows)
        total = sum(r["line_total_krw"] for r in top_rows) if complete else None
        combination = {"items": [{k: r[k] for k in ("sku", "category", "quantity", "price_krw", "line_total_krw", "price_kind", "price_condition")} for r in top_rows],
                       "total_krw": total, "remaining_krw": budget - total if total is not None and budget and scope == "total" else None,
                       "deficit_krw": None, "price_complete": complete}
    rows, groups = {}, []
    for c in cats:
        found, stats = ranked[c]
        found = found[:TOP_N]
        for i, r in enumerate(found, 1):
            r = {k: v for k, v in r.items() if k not in ("_key", "_off")}
            r["rank"] = i
            r["reasons"] = [*r["reasons"], CLOSING]
            rows[r["sku"]] = r
        groups.append({"category": c, "label": labels.get(c, CAT_KO.get(c, c)), "requested": c in wanted, "owned": c in owned,
                       "skus": [r["sku"] for r in found],
                       "empty": None if found else _empty(c, stats, needs, available, labels.get(c))})
    if budget and scope == "total" and combination.get("minimum_total_krw") is not None:
        for group in groups:
            if group["requested"] and not group["skus"]:
                minimum = combination["minimum_total_krw"]
                group["empty"] = {"code": "total_budget", "why": f"합산 예산 {_man(budget)} 안의 조합이 없어요 (최소 합계 {_won(minimum)})",
                    "adjust": [f"총 예산을 {_man(minimum)} 이상으로 검토하거나 수량·품목을 조정해 주세요"],
                    "deficit_krw": combination["deficit_krw"]}
    return {"groups": groups, "rows": rows, "budget_question": question, "combination": combination,
            "query_status": ("found" if products else "unregistered") if needs.get("query") else None}
