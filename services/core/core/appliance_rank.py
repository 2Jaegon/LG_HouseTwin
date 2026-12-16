"""하우니와 설계하기 가전 추천: 요청한 품목 순서대로, 품목 안에서는 판정 가능한 필수 조건 → 실제 속성 적합도 순.

1) 필수 조건: 판매 중·실제 카탈로그(가상 제외), 확인된 치수가 선택 주방 벽 유효 구간에 들어감, 예산 상한.
   치수를 모르면 빼지 않고 '설치 확인 필요'로 뒤에 둔다. 가격을 모르면 예산을 판정할 수 없어 예산이 있을 때는 뺀다.
2) 순위: 사용 습관·선호(화구 수·인용·용량·색)를 그 품목의 실제 속성과 맞춰 보고, 가구원 수는 냉장고 용량 비교 범위로만 쓴다
   (필수 조건 아님). '저렴한 순'처럼 정렬을 말하면 그 순서.
3) 이유: 그 모델의 실제 값(용량·화구 수·인용·가격·폭)으로 적는다. 모르는 값은 '확인 필요'.
화구 수·인용·용량은 카탈로그 options나 LGE.COM 모델명 표기에서만 읽는다. 없는 값을 만들지 않는다.
"""
from __future__ import annotations

import itertools
import math
import re

CATS = ("refrigerator", "kimchi_refrigerator", "dishwasher", "cooktop")
CAT_KO = {"refrigerator": "냉장고", "kimchi_refrigerator": "김치냉장고", "dishwasher": "식기세척기", "cooktop": "인덕션"}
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
    return {"capacity_l": float(cap) if cap else None, "burners": burners, "place_settings": places, "color_text": colors}


def _band(people):
    if not people:
        return None
    return (300, 500) if people <= 2 else (500, 700) if people == 3 else (600, 900)


def _fits(p, available, side):
    """True 들어감 · False 안 들어감 · None 치수 모름 (설치 확인 필요)."""
    d = p.product_dims_mm
    if not all(_pos(getattr(d, k)) for k in "whd"):
        return None
    need, cl = p.required_space_mm, p.clearance_mm
    w = max(d.w, need.w or 0, d.w + 2 * (cl.side or 0) + (cl.side_total or 0))
    depth = max(d.d, need.d or 0) + (cl.back or 0)
    return not (available is not None and w > available or depth + 600 > side)


def _score(p, f, cat, needs, people):
    """(정렬 키, 이유, 말한 조건에 안 맞는 정도). 이유는 이 모델의 실제 값부터. 가격 순으로 볼 때도 안 맞는 모델은 뒤로."""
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


def _rank_category(products, cat, needs, people, available, side):
    budget, cap = needs.get("budget_krw"), (needs.get("caps") or {}).get(cat)
    each = budget and needs.get("budget_scope") != "total"
    pool = [p for p in products if p.category == cat and not p.demo_only and p.on_sale]
    stats = {"total": len(pool), "fit": 0, "budget": 0, "min_price": None}
    rows = []
    for p in pool:
        fit = _fits(p, available, side)
        if fit is False:
            continue
        stats["fit"] += 1
        price = p.price_krw if _pos(p.price_krw) else None
        if price is not None:
            stats["min_price"] = min(stats["min_price"] or price, price)
        if budget and (price is None or each and price > budget) or cap and (price is None or price > cap):
            continue
        stats["budget"] += 1
        f = facts(p)
        key, reasons, off_by = _score(p, f, cat, needs, people)
        if fit is None:
            reasons.append("치수 미공개 · 설치 확인 필요")
        else:
            reasons.append(f"폭 {p.product_dims_mm.w:,.0f} mm{f' · 벽 유효 구간 {available:,.0f} mm 안' if available else ''}")
        if cap and price:
            reasons.append(f"{CAT_KO[cat]} 예산 {_man(cap)} 안")
        elif each and price:
            reasons.append(f"예산 {_man(budget)} 안")
        sort = needs.get("sort")
        price_key = price if price is not None else math.inf
        head = [fit is None]
        order = ([off_by, price_key] if sort == "price_asc" else [off_by, -(price or 0)] if sort == "price_desc" else []) + key + [price_key, p.sku]
        rows.append({"sku": p.sku, "category": cat, "price_krw": price, "install": "check" if fit is None else "ok",
                     "capacity_l": f["capacity_l"], "burners": f["burners"], "place_settings": f["place_settings"],
                     "reasons": reasons, "_key": head + order, "_off": off_by})
    rows.sort(key=lambda r: r["_key"])
    if needs.get("sort") in ("price_asc", "price_desc"):
        word, mixed, i = "낮은" if needs["sort"] == "price_asc" else "높은", any(r["_off"] for r in rows), 0
        for r in rows:
            if r["_off"]:
                r["reasons"].insert(0, "말씀하신 조건과 달라 가격 순 뒤에 둠")
            elif r["price_krw"]:
                i += 1
                r["reasons"].insert(0, f"{'조건 맞는 모델 중 ' if mixed else ''}가격 {word} 순 {i}번째")
    return rows, stats


def _empty(cat, stats, needs, available):
    name = CAT_KO[cat]
    if not stats["total"]:
        return {"why": f"지금 판매 중인 {name} 모델이 카탈로그에 없어요", "adjust": ["다른 품목을 먼저 살펴보세요"]}
    if not stats["fit"]:
        wall = f" (벽 유효 구간 {available:,.0f} mm)" if available else ""
        return {"why": f"선택한 주방{wall}에 들어가는 {name} 모델이 없어요",
                "adjust": ["다른 벽 구간이나 영역을 골라 보세요", "벽 치수를 실측해 다시 확인해 보세요"]}
    low, cap = stats["min_price"], (needs.get("caps") or {}).get(cat)
    raise_ = f"예산을 {_man(-(-low // 10_000) * 10_000)} 이상으로 올려 보세요" if low else "예산을 올려 보세요"
    tail = f" (가장 낮은 모델 {_won(low)})" if low else ""
    if cap and (low is None or low > cap):
        return {"why": f"{name} 예산 {_man(cap)} 안의 모델이 없어요{tail}", "adjust": [raise_.replace("예산을", f"{name} 예산을")]}
    return {"why": f"예산 {_man(needs.get('budget_krw'))} 안의 {name} 모델이 없어요{tail}",
            "adjust": [raise_, "합산 예산이면 '합쳐서'라고 말해 주세요"]}


def _combo(lists, budget):
    """합산 예산 안에서 품목별 순위 합이 가장 작은 조합 (같으면 싼 쪽). 없으면 None."""
    best = None
    for combo in itertools.product(*[list(enumerate(rows[:TOP_N])) for rows in lists]):
        total = sum(r["price_krw"] or 0 for _, r in combo)
        if total > budget:
            continue
        key = (sum(i for i, _ in combo), total)
        if best is None or key < best[0]:
            best = (key, [r for _, r in combo])
    return best[1] if best else None


def rank_appliances(products, context, walls, needs=None) -> dict:
    """→ {groups: [{category, requested, owned, skus, empty}], rows: {sku: row}, budget_question}. 저장·선택은 하지 않는다."""
    needs = dict(needs or {})
    wanted = [c for c in needs.get("wanted") or [] if c in CATS]
    owned = [c for c in needs.get("owned") or [] if c in CATS and c not in wanted]
    widths = [b - a for w in walls for a, b in w.get("ranges_mm", [])]
    available = max(widths, default=None)
    kitchen = context.get("kitchen") or {}
    side = min(kitchen.get("width_mm") or math.inf, kitchen.get("depth_mm") or math.inf)
    people = (context.get("household") or {}).get("minimum_people")
    ranked = {c: _rank_category(products, c, needs, people, available, side) for c in CATS}
    budget, scope = needs.get("budget_krw"), needs.get("budget_scope")
    question = None
    if budget and len(wanted) > 1:
        loose = {c: _rank_category(products, c, {**needs, "budget_scope": "total"}, people, available, side)[0] for c in wanted}
        combo = _combo([loose[c] for c in wanted], budget)
        if scope == "total":
            for c, pick in zip(wanted, combo or []):
                rows = [pick, *[r for r in loose[c] if r["sku"] != pick["sku"]]]
                pick["reasons"].insert(0, f"합계 {_won(sum(r['price_krw'] or 0 for r in combo))} · 합산 예산 {_man(budget)} 안 조합")
                ranked[c] = (rows, ranked[c][1])
            if combo is None:
                for c in wanted:
                    ranked[c] = ([], {**ranked[c][1], "budget": 0})
        elif scope is None:
            each_tops = [ranked[c][0][0]["sku"] if ranked[c][0] else None for c in wanted]
            total_tops = [r["sku"] for r in combo] if combo else [None] * len(wanted)
            if each_tops != total_tops:
                question = {"budget_krw": budget, "each": each_tops, "total": total_tops}
    rows, groups = {}, []
    for c in [*wanted, *[c for c in CATS if c not in wanted]]:
        found, stats = ranked[c]
        found = found[:TOP_N]
        for i, r in enumerate(found, 1):
            r = {k: v for k, v in r.items() if k not in ("_key", "_off")}
            r["rank"] = i
            r["reasons"] = [*r["reasons"], CLOSING]
            rows[r["sku"]] = r
        groups.append({"category": c, "label": CAT_KO[c], "requested": c in wanted, "owned": c in owned,
                       "skus": [r["sku"] for r in found],
                       "empty": None if found else _empty(c, stats, needs, available)})
    return {"groups": groups, "rows": rows, "budget_question": question}
