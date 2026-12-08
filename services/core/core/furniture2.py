"""v2 가구 카탈로그 → 꾸미기 가구 판정용 항목 (docs/furniture-v2.md).

편집기(apps/web/js/furniture2.js)와 같은 파일(apps/web/models/furniture2/catalog.json)을 읽는다.
화면은 목록·3D·문 열기를, 서버는 치수로 벽·겹침 판정을 맡는다. sku = "decor:<v2 id>" (예: decor:sofa_slim_cream_m).
사진을 참고해 만든 일반 가구다: 치수는 기획 추정값이고 제조사 치수가 아니다 (catalog.json generic, capacityEstimated).
"""
from __future__ import annotations

import json
from pathlib import Path

from .config import ROOT

CATALOG = ROOT / "apps" / "web" / "models" / "furniture2" / "catalog.json"

# v2 분류 → 편집기 묶음 (가구 탭 / 수납 탭). 여기 없는 분류는 들이지 않는다
GROUP = {
    "sofa": "furniture", "armchair": "furniture", "chair": "furniture", "dining_table": "furniture", "coffee_table": "furniture",
    "tv_console": "storage", "storage": "storage", "cupboard": "storage", "island": "storage",
}


def load_entries(path: Path = CATALOG) -> dict[str, dict]:
    """catalog.json → {v2 id: DECOR 항목}. 파일이 없거나 형식이 다르면 빈 dict (서버는 v2 가구 없이 뜬다).

    벽에 거는 것(mounting != "floor")은 아직 뺀다: 벽걸이 높이 판정(recommender/pose.py)이 붙은 뒤에 넣는다."""
    if not path.is_file():
        return {}
    cat = json.loads(path.read_text(encoding="utf-8"))
    if cat.get("schemaVersion") != 3 or not isinstance(cat.get("assets"), list):
        return {}
    out: dict[str, dict] = {}
    for a in cat["assets"]:
        group = GROUP.get(a.get("category"))
        if not group or a.get("mounting") != "floor":
            continue
        mm = a["dimensionsMm"]
        out[a["id"]] = {
            "label": a["label"], "name": a["label"], "group": group, "model": None, "line": "v2", "v2_category": a["category"],
            "size_mm": (round(float(mm["width"]), 1), round(float(mm["height"]), 1), round(float(mm["depth"]), 1)),
            "listed": False,  # 목록은 웹이 catalog.json으로 만든다 (/api/decor에는 안 넣는다)
        }
    return out


_ENTRIES = load_entries()


def entries() -> dict[str, dict]:
    """서버가 뜰 때 읽은 v2 항목 (DECOR에 합쳐 둔 것과 같다)."""
    return _ENTRIES
