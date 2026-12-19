"""선택한 모델로 배치와 설치 조건을 검사할 수 있는지 정한다."""
import json
from functools import lru_cache

from recommender.appliance_site import load_site_conditions
from recommender.tv_installation import load_tv_installation

from . import config


CABINET_CATEGORIES = frozenset({"refrigerator", "kimchi_refrigerator", "freezer", "dishwasher", "cooktop"})

BUILT_IN_CABINET = {
    "refrigerator": "fridge", "kimchi_refrigerator": "fridge", "freezer": "fridge",
    "dishwasher": "dishwasher", "cooktop": "cooktop_base", "oven": "oven_tall",
}


def required_cabinet(product) -> str | None:
    """카탈로그에서 빌트인으로 확인한 제품의 전용 장. 천장 등 다른 설치면은 여기서 다루지 않는다."""
    if product is not None and product.install_type == "built_in":
        return BUILT_IN_CABINET.get(product.category)
    return None


@lru_cache(maxsize=1)
def _eligible_skus():
    """정확한 모델 자료와 기존 주방 모듈을 쓴다. 공통 현장 질문은 모델 자료가 아니다."""
    site = load_site_conditions()["models"]
    tv = load_tv_installation()["models"]
    eligible = set()
    for path in config.catalog_paths():
        data = json.loads(path.read_text(encoding="utf-8"))
        for product in data["products"] if isinstance(data, dict) else data:
            sku = product["sku"]
            if product["category"] in CABINET_CATEGORIES:
                eligible.add(sku)
                continue
            dimensions = product.get("product_dims_mm") or {}
            if not all((dimensions.get(axis) or 0) > 0 for axis in "whd"):
                continue
            if product["category"] == "oven" and product.get("install_type") == "built_in":
                eligible.add(sku)
                continue
            # 설치 MM·이격·타공·문 열림 값은 카탈로그에 등록된 해당 SKU의 값이다.
            has_dimensions = any(
                value is not None for field in ("install_mm", "clearance_mm", "cutout_mm", "required_space_mm")
                for value in (product.get(field) or {}).values()
            )
            if sku in site or sku in tv or product.get("install_form") or has_dimensions or product.get("door_swing_mm"):
                eligible.add(sku)
    return frozenset(eligible)


def plan_eligible(sku: str) -> bool:
    """자동 배치 검토 대상 여부. 실제 설치 결과는 위치와 현장 조건으로 판단한다."""
    return sku in _eligible_skus()
