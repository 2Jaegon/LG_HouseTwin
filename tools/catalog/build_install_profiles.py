"""Build the installation-question index from the existing product catalog.

Profiles are questions to verify on site, never manufacturer requirements.
Only the hand-reviewed `conditions` array holds numeric LG criteria.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / "data/catalog/products.json"
TARGET = ROOT / "data/catalog/install_conditions.json"

QUESTIONS = {
    "air_conditioner": ("outlet_capacity", "wall_anchor", "ventilation", "installation_kit"),
    "air_purifier": ("outlet_capacity", "ventilation"),
    "cooktop": ("outlet_capacity", "cutout", "installation_kit"),
    "dehumidifier": ("outlet_capacity", "drain"),
    "dishwasher": ("outlet_capacity", "water", "drain", "water_pressure", "cutout"),
    "dryer": ("outlet_capacity", "floor_level", "ventilation", "installation_kit"),
    "freezer": ("outlet_capacity", "floor_level", "ventilation"),
    "humidifier": ("outlet_capacity", "water"),
    "kimchi_refrigerator": ("outlet_capacity", "floor_level", "ventilation"),
    "massage_chair": ("outlet_capacity", "floor_level"),
    "microwave": ("outlet_capacity", "ventilation"),
    "oven": ("outlet_capacity", "ventilation", "cutout"),
    "plant_grower": ("outlet_capacity", "ventilation"),
    "portable_tv": ("outlet_capacity",),
    "refrigerator": ("outlet_capacity", "floor_level", "ventilation"),
    "shoe_care": ("outlet_capacity", "ventilation", "floor_level"),
    "styler": ("outlet_capacity", "floor_level", "wall_anchor"),
    "tv": ("outlet_capacity", "wall_anchor", "installation_kit"),
    "vacuum": ("outlet_capacity", "wall_anchor"),
    "wash_tower": ("outlet_capacity", "water", "drain", "water_pressure", "floor_level", "installation_kit"),
    "washer": ("outlet_capacity", "water", "drain", "water_pressure", "floor_level"),
    "washer_dryer": ("outlet_capacity", "water", "drain", "water_pressure", "floor_level", "ventilation"),
    "water_purifier": ("outlet_capacity", "water", "drain", "water_pressure", "cutout"),
    "wine_cellar": ("outlet_capacity", "floor_level", "ventilation"),
}
LABELS = {
    "outlet_capacity": "콘센트 위치·전기 용량", "wall_anchor": "벽체 고정 가능 여부 (벽걸이 방식일 때)",
    "ventilation": "환기·주변 환경", "installation_kit": "설치 키트 필요 여부",
    "cutout": "타공·가구장 가공 가능 여부", "water": "급수 연결", "drain": "배수 연결",
    "water_pressure": "현장 수압", "floor_level": "바닥 수평·하중",
}


def build() -> dict:
    products = json.loads(CATALOG.read_text(encoding="utf-8"))["products"]
    existing = json.loads(TARGET.read_text(encoding="utf-8"))
    missing = {p["category"] for p in products} - QUESTIONS.keys()
    if missing:
        raise ValueError(f"Missing category profile: {sorted(missing)}")
    profiles = {category: [{"type": code, "label": LABELS[code], "required": None,
                            "value": None, "unit": None, "method": "site_question",
                            "source_url": None, "source_checked_at": None,
                            "install_types": ["built_in", "built_in_look", "freestanding"],
                            "exception": "설치 방식과 모델별 필요 여부를 기사에게 확인"}
                           for code in codes] for category, codes in sorted(QUESTIONS.items())}
    return {"schema_version": 2, "scope": "Questions are prompts, not LG installation criteria",
            "sku_profiles": {p["sku"]: p["category"] for p in sorted(products, key=lambda x: x["sku"])},
            "profiles": profiles, "conditions": existing["conditions"]}


if __name__ == "__main__":
    TARGET.write_text(json.dumps(build(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
