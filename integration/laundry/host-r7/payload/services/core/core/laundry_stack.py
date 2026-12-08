"""정확한 LG 세탁기·건조기·키트 조합만 허용한다. 표시 치수는 설치 승인이 아니다."""
from __future__ import annotations

import copy
import json
import math
from pathlib import Path
from urllib.parse import urlparse

from .config import ROOT

RULES = ROOT / "data/catalog/laundry_r6.json"
GUIDE = "https://www.lge.co.kr/story/setup-guide/washer-installation-guide"


def _positive(value):
    return isinstance(value, (float, int)) and not isinstance(value, bool) and math.isfinite(value) and value > 0


def _source(row):
    source = row.get("source") or {}
    url = source.get("url") or ""
    return source if (row.get("live_verified") is True and source.get("checked_at")
                      and urlparse(url).scheme == "https" and urlparse(url).hostname == "www.lge.co.kr") else None


def read_rules():
    return json.loads(Path(RULES).read_text(encoding="utf-8")) if Path(RULES).is_file() else {"pairs": []}


def review_pair(lower_product, upper_product, kit_sku=None, *, rules=None):
    """호환 pair + 정확한 키트만 계획 가능. 장착/전원/급배수/바닥 조건은 계속 확인한다."""
    lower, upper = lower_product, upper_product
    out = {"status": "check", "compatibility": "unknown", "can_stack": False,
           "kit_sku": kit_sku, "recommended_kit": None, "bluetooth":"unverified", "kit_procurement_confirmed":False, "field_installation_approved":False, "checks": [], "source_urls": [],
           "mounting": {"offset_m": None, "installed_height_mm": None, "front_alignment_mm": None},
           "preview": {"gap_mm": 15, "confirmed": False}}

    def check(code, label, status="check", source=None):
        out["checks"].append({"code": code, "label": label, "status": status, "source": source})
        if source and source.get("url") not in out["source_urls"]:
            out["source_urls"].append(source["url"])

    if lower.category != "washer" or upper.category != "dryer" or lower.sku.startswith("F22"):
        out.update(status="blocked", compatibility="incompatible")
        check("laundry_stack_order", "개별 세탁기 아래·건조기 위만 검토해요. 워시타워·워시콤보와 F22 제외 모델은 별도 적층하지 않아요", "blocked", {"url": GUIDE})
        return out
    rows = (read_rules() if rules is None else rules).get("pairs") or []
    pair = next((row for row in rows if row.get("lower") == lower.sku and row.get("upper") == upper.sku), None)
    source = _source(pair) if pair else None
    if not pair or pair.get("compatibility") != "confirmed" or not source:
        check("laundry_pair_unknown", "이 두 모델의 정확한 공식 적층 조합을 확인해야 해요")
        return out
    out["compatibility"], out["recommended_kit"] = "confirmed", pair.get("recommended_kit")
    out["bluetooth"] = pair.get("bluetooth","unverified")
    check("laundry_pair", "공식 자료의 정확한 세탁기·건조기 조합이에요", "pass", copy.deepcopy(source))
    if not kit_sku or not pair.get("recommended_kit") or kit_sku != pair["recommended_kit"]:
        check("laundry_kit_unknown", "이 조합에 문서화된 전용 키트를 명시해서 선택해야 해요. 다른 키트의 적합성은 미확인이에요", source=copy.deepcopy(source))
        return out
    if not all(_positive(getattr(product.product_dims_mm, axis)) for product in (lower, upper) for axis in "whd"):
        check("laundry_size_unknown", "두 제품의 실제 본체 치수를 확인해야 해요")
        return out
    out["can_stack"] = True
    check("laundry_mounting_unknown", "표시용 키트 간격 15 mm는 추정치예요. 실제 장착 높이·정렬·체결 치수는 확인이 필요해요")
    check("laundry_site_unknown", "전문 설치 기사의 바닥 지지·수평, 전원, 급수·배수, 문·필터·정비 공간 확인이 필요해요", source={"url": GUIDE})
    return out


def stack_geometry(lower_placement, upper_product, review):
    """검토된 조합의 시각화 자세 사본. 실제 가전 크기나 수량은 바꾸지 않는다."""
    if review.get("can_stack") is not True:
        raise ValueError("확인된 정확한 조합과 전용 키트가 필요해요")
    size = lower_placement.get("size_m") or []
    center = lower_placement.get("center_xz") or []
    yaw = lower_placement.get("yaw_rad", 0.)
    base = lower_placement.get("base_m", 0.)
    if (len(size) != 3 or not all(_positive(value) for value in size) or len(center) != 2
            or not all(isinstance(value, (int, float)) and math.isfinite(value) for value in [*center, yaw, base])
            or not lower_placement.get("placement_id") or lower_placement.get("stack_on")):
        raise ValueError("아래 세탁기의 위치·치수·지지 상태를 확인해 주세요")
    dims = upper_product.product_dims_mm
    if not all(_positive(getattr(dims, axis)) for axis in "whd"):
        raise ValueError("위 건조기의 실제 본체 치수를 확인해 주세요")
    return {"center_xz": list(center), "yaw_rad": yaw, "base_m": round(base+size[1]+review["preview"]["gap_mm"]/1000, 6),
            "size_m": [dims.w/1000, dims.h/1000, dims.d/1000], "stack_on": lower_placement["placement_id"],
            "on": lower_placement["placement_id"], "stack_kit": review["kit_sku"], "stack_review": copy.deepcopy(review)}
