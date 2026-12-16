"""집·선택 주방 실면적과 인원 기반 제품 정렬. 설치 적합 판정을 대신하지 않는다."""
from __future__ import annotations

import math
import re

from recommender.areas import kind_of
from .kitchen_area import poly_area, polygon_inside

M2_PER_PYEONG = 3.305785124
GUIDES = ["https://bestshop.lge.co.kr/story/insight/benefit/IN10025001",
          "https://bestshop.lge.co.kr/story/insight/product/IN10037000"]


def _positive(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and value > 0


def planning_context(room, project, selected):
    profile = ((project.get("scene_state") or {}).get("home") or {}).get("profile") or {}
    label = profile.get("people") or "unknown"
    exact = {"1인": 1, "2인": 2, "3인": 3}.get(label)
    entered = profile.get("people_count")
    if type(entered) is int and 1 <= entered <= 12:
        exact, label = entered, f"{entered}인"
    minimum = 4 if label == "4인 이상" else exact
    manual = profile.get("area_m2")
    # A scanned room may cover only part of the home. Keep its provenance and
    # never turn the enclosing wall rectangle into a measured house area.
    floor = getattr(room, "floor", None) or []
    floors = getattr(room, "floors", None) or []
    inferred = poly_area(floor) if len(floor) >= 3 else sum(poly_area(f) for f in floors if len(f) >= 3) or None
    house_area = float(manual) if _positive(manual) else inferred
    polygon = (selected or {}).get("polygon_m") or []
    area = poly_area(polygon) if len(polygon) >= 3 else None
    context = {
        "house": {"area_m2": round(house_area, 3) if house_area else None,
                  "pyeong": round(house_area / M2_PER_PYEONG, 2) if house_area else None,
                  "source": "user" if _positive(manual) else "room_floor" if inferred else "unknown",
                  "confirmed": bool(_positive(manual)),
                  "note": None if _positive(manual) else "스캔·도면에 포함된 바닥 면적이며 집 전체 전용면적 확인 필요"},
        "kitchen": {"area_m2": round(area, 3) if area else None,
                    "pyeong": round(area / M2_PER_PYEONG, 2) if area else None,
                    "width_mm": round((max(p[0] for p in polygon)-min(p[0] for p in polygon))*1000) if polygon else None,
                    "depth_mm": round((max(p[1] for p in polygon)-min(p[1] for p in polygon))*1000) if polygon else None,
                    "zone_id": (selected or {}).get("zone_id")},
        "household": {"label": label, "people_count": exact, "minimum_people": minimum,
                      "confirmed_count": exact is not None, "source": "profile" if minimum else "unknown"},
        "warnings": ["집 면적보다 주방 영역이 커요. 집 면적과 선택 범위를 확인해 주세요"] if area and house_area and area > house_area else [],
    }
    context["selected_space"] = {**context["kitchen"], "purpose": (selected or {}).get("purpose") or "kitchen",
                                 "polygon_m": polygon}
    return context


def _capacity(product):
    value = product.options.get("capacity_l")
    if _positive(value):
        return float(value)
    match = re.search(r"(?<!\d)(\d{2,4}(?:\.\d+)?)\s*[Llℓ리터]", product.name)
    return float(match[1]) if match else None


def recommend_appliances(products, context, walls):
    """공식 카탈로그 치수로 불가능한 폭 제외→인원 용량→공간 여유. 선택/저장 안 함."""
    widths = [b-a for w in walls for a,b in w.get("ranges_mm", [])]
    available = max(widths, default=None)
    kitchen = context["kitchen"]
    side = min(kitchen.get("width_mm") or math.inf, kitchen.get("depth_mm") or math.inf)
    people = context["household"].get("minimum_people")
    # Capacity bands are product-selection guidance, not a manufacturer limit.
    lo, hi = (300, 500) if people and people <= 2 else (500, 700) if people == 3 else (600, 900) if people else (None, None)
    out = []
    for product in products:
        if product.demo_only or not product.on_sale or product.category not in {"refrigerator", "kimchi_refrigerator", "freezer", "dishwasher", "cooktop"}:
            continue
        d = product.product_dims_mm
        if not all(_positive(getattr(d, k)) for k in "whd"):
            continue
        need = product.required_space_mm
        gap = product.clearance_mm
        lateral_space = max((gap.lateral("left") or 0) + (gap.lateral("right") or 0), gap.side_total or 0)
        required_w = max(d.w, need.w or 0, d.w + lateral_space)
        required_d = max(d.d, need.d or 0) + (product.clearance_mm.back or 0)
        if available is not None and required_w > available or required_d + 600 > side:
            continue
        capacity = _capacity(product)
        reasons = []
        penalty = 0
        if people:
            reasons.append(f"가구원 {context['household']['label']} 기준 비교")
        if capacity and product.category == "refrigerator" and people:
            penalty = max(lo-capacity, 0, capacity-hi) / 100
            reasons.append(f"공식 표기 용량 {capacity:g} L · 인원별 비교 범위 {lo}–{hi} L")
        elif product.category == "refrigerator" and people:
            penalty = 10
            reasons.append("공식 용량 미확인 · 모델별 확인 필요")
        elif product.category == "dishwasher":
            reasons.append("식기 적재량·사용 빈도 추가 확인 필요 (제품 인용을 가구원 수로 환산하지 않아요)")
        if kitchen.get("area_m2"):
            reasons.append(f"선택 주방 {kitchen['pyeong']:g}평 · 실제 벽 유효 구간과 제품 원치수 비교")
        house = context["house"]
        if house.get("area_m2"):
            reasons.append(f"집 {house['pyeong']:g}평 ({'입력 전용면적' if house['confirmed'] else '스캔·도면 범위, 확인 필요'})")
        # Small homes/kitchens favor a smaller body only within the same family
        # capacity band. Neither can compensate for physical non-fit above.
        compact = bool((kitchen.get("area_m2") or math.inf) < 12 or house["confirmed"] and (house.get("area_m2") or math.inf) < 60)
        footprint = d.w*d.d / 1e6
        out.append({"sku": product.sku, "category": product.category, "label": "인원수 기반 추천" if people else "공간 기준 추천",
                    "reasons": reasons + ["전원·급배수·방열·모델별 설치는 배치안에서 다시 검증해요"],
                    "capacity_l": capacity, "status": "check", "source_urls": GUIDES if people else [],
                    "_key": (penalty, footprint if compact else abs((capacity or (lo or 0))-(lo or 0))/10000, footprint, product.sku)})
    out.sort(key=lambda x: (x["_key"], x["category"]))
    counts = {}
    for item in out:
        item.pop("_key")
        cat = item["category"]
        counts[cat] = counts.get(cat, 0) + 1
        item["rank"] = counts[cat]
    return out


SPACE_CATEGORIES = {
    "utility": {"washer", "dryer", "wash_tower", "washer_dryer", "styler"},
    "living": {"tv", "portable_tv", "air_purifier", "air_conditioner", "dehumidifier", "humidifier"},
    "bedroom": {"portable_tv", "air_purifier", "air_conditioner", "styler", "dehumidifier", "humidifier"},
}


def _comparison_fits(product, polygon):
    """Compare catalog envelopes to one polygon; this is not an installation approval."""
    if len(polygon) < 3:
        return False
    d, need, clear = product.product_dims_mm, product.required_space_mm, product.clearance_mm
    w = max(d.w, need.w or 0, d.w + 2*(clear.side or 0) + (clear.side_total or 0))/1000
    depth = (max(d.d, need.d or 0) + (clear.back or 0))/1000
    x0, x1 = min(p[0] for p in polygon), max(p[0] for p in polygon)
    z0, z1 = min(p[1] for p in polygon), max(p[1] for p in polygon)
    for a,b in ((w,depth),(depth,w)):
        if a > x1-x0 or b > z1-z0:
            continue
        # Checking complete edges rejects concave gaps even when every corner fits.
        for i in range(5):
            for j in range(5):
                x = x0+(x1-x0-a)*i/4
                z = z0+(z1-z0-b)*j/4
                if polygon_inside([(x,z),(x+a,z),(x+a,z+b),(x,z+b)],polygon,tol=1e-8):
                    return True
    return False


def recommend_space_appliances(products, context):
    """Relative catalog capacity ordering, with unknown site conditions kept unknown.

    Capacity percentiles are comparison preferences, never people-to-kg installation
    limits or manufacturer recommendations. No model, quantity or scene is changed.
    """
    selected = context.get("selected_space") or {}
    allowed = SPACE_CATEGORIES.get(kind_of(selected.get("purpose")))
    household = context["household"]
    people = household.get("minimum_people")
    candidates = []
    for product in products:
        if product.demo_only or not product.on_sale or allowed is not None and product.category not in allowed:
            continue
        if not all(_positive(getattr(product.product_dims_mm,k)) for k in "whd"):
            continue
        if not _comparison_fits(product,selected.get("polygon_m") or []):
            continue
        key = "dry_kg" if product.category == "dryer" else "wash_kg"
        capacity = product.options.get(key) if product.category in {"washer","dryer","wash_tower","washer_dryer"} else None
        candidates.append((product,float(capacity) if _positive(capacity) else None))
    capacities = {}
    for product,capacity in candidates:
        if capacity is not None:
            capacities.setdefault(product.category,set()).add(capacity)
    capacities = {cat:sorted(values) for cat,values in capacities.items()}
    target = .2 if people and people <= 2 else .5 if people == 3 else .8 if people else .5
    out = []
    for product,capacity in candidates:
        values = capacities.get(product.category,[])
        percentile = values.index(capacity)/(len(values)-1) if capacity is not None and len(values)>1 else .5
        based_on_people = bool(people and capacity is not None)
        label = "인원수 기반 참고 추천" if based_on_people else "선택 공간 비교"
        if based_on_people and not household.get("confirmed_count") and people >= 4:
            label = "4명 이상 가구 참고 추천"
        d = product.product_dims_mm
        out.append({"sku":product.sku,"category":product.category,"label":label,"status":"check",
                    "capacity_kg":capacity,"basis":"catalog_capacity_comparison" if based_on_people else "space_dimensions",
                    "source_urls":[product.source_url] if product.source_url else [],"reasons":[],
                    "_key":(product.category,abs(percentile-target) if based_on_people else 0,d.w*d.d,product.sku)})
    out.sort(key=lambda row:row["_key"])
    counts = {}
    for row in out:
        row.pop("_key")
        counts[row["category"]] = counts.get(row["category"],0)+1
        row["rank"] = counts[row["category"]]
    return out
