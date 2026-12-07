"""2026-12-02 냉장고 27개·인덕션 10개 모델 전달본을 카탈로그와 내놓는 모델 목록(lineup.json)에 맞춘다.

    python tools/catalog/add_fridge_induction_handoff.py

모델 파일(index.json·handoff.json)은 tools/catalog/import_fridge_induction_handoff.mjs가 먼저 고쳐 둔다.
- 냉장고 27개 모두 2026-12-03 LGE.COM 제품 페이지에서 판매 중(ACTIVE)이었다 (tools/catalog/lgecom_fridges_20261203.json, fetch_lgecom_pages.mjs로 받음)
- 목록에 없던 모델은 그날 페이지 값으로 판매 상태·가격을 고쳐 넣고 목록에 올린다. 이미 목록에 있던 모델의 가격은 건드리지 않는다 (할인 시트 맞춤 기준)
- 카탈로그에 없던 3개(P606GBB092, A202W, T876MQQ1H1)는 제품 페이지 값(이름·가격·치수·용량·색·도어·에너지 등급)만 넣는다.
  종류·설치 방식은 같은 계열 모델(D646GBB041, A202S, T876MEE1H1)과 같게, 설치 공간·이격처럼 확인하지 않은 값은 null
- 인덕션 17개 SKU는 목록의 묶음 정보(handoff_sku·family_id)만 새 전달본으로 바꾼다
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DAY = "2026-12-03"
FRIDGE_PACKAGE = "LG-fridges-all-handoff-20261202"
INDUCTION_PACKAGE = "HouseTwin-LG-Induction-v01"
RELATIVE = {"P606GBB092": "D646GBB041", "A202W": "A202S", "T876MQQ1H1": "T876MEE1H1"}

pages = json.loads((ROOT / "tools/catalog/lgecom_fridges_20261203.json").read_text(encoding="utf-8"))["models"]
handoff = json.loads((ROOT / "apps/web/models/products/handoff.json").read_text(encoding="utf-8"))["models"]
cat_path, lineup_path = ROOT / "data/catalog/products.json", ROOT / "data/catalog/lineup.json"
raw = json.loads(cat_path.read_text(encoding="utf-8"))
lineup = json.loads(lineup_path.read_text(encoding="utf-8"))
by_sku = {p["sku"]: p for p in raw["products"]}
hex_of = {c["color"]: c["hex_approx"] for p in raw["products"] for c in p["cmf_options"] if c.get("color") and c.get("hex_approx")}


def whd(text: str) -> dict:
    w, h, d = (int(x.replace(",", "")) for x in re.findall(r"[\d,]+", text)[:3])
    return {"w": w, "h": h, "d": d}


def new_row(sku: str, page: dict) -> dict:
    rel, s = by_sku[RELATIVE[sku]], page["specs"]
    size_label = next(k for k in s if k.startswith("제품 크기") and "미포함" not in k)
    grade = re.match(r"(\d)등급", s.get("에너지 소비효율등급", ""))
    color = s.get("색상")
    options = {"kind": s.get("타입") or rel["options"].get("kind"), "doors": s.get("도어 개수"), "door_material": s.get("도어스타일/재질"),
               "capacity_l": int(s["전체 용량 (L)"]) if s.get("전체 용량 (L)") else None}
    return {
        "sku": sku, "name": page["name"], "category": rel["category"], "zone_fit": rel["zone_fit"], "install_type": rel["install_type"],
        "product_dims_mm": whd(s[size_label]),
        "required_space_mm": {"w": None, "h": None, "d": None}, "clearance_mm": {"side": None, "top": None, "back": None},
        "door_swing_mm": None, "cutout_mm": {"w": None, "h": None, "d": None},
        "spec_notes": [f"{size_label} {s[size_label]}: 제품 페이지 스펙 표", "설치 공간·이격은 이 모델 자료에서 확인하지 못해 null"],
        "options": {k: v for k, v in options.items() if v is not None},
        "cmf_options": [{"color": color, "material": s.get("도어스타일/재질"), "finish": None, "hex_approx": hex_of.get(color)}],
        "source_url": page["source_url"], "source_checked_at": DAY, "sale_status": page["model_status"], "sale_checked_at": DAY,
        "price_krw": page["price_krw"], "price_checked_at": DAY,
        "energy_grade": int(grade.group(1)) if grade else None, "energy_parts": {}, "energy_checked_at": DAY,
        "model_3d": None, "demo_only": False,
    }


added, relisted = [], []
for sku, info in handoff.items():
    if info.get("package_id") == FRIDGE_PACKAGE:
        page = pages[info["handoff_sku"]]
        assert page["model_status"] == "ACTIVE" and page["price_krw"], sku
        if sku not in by_sku:
            row = new_row(sku, page)
            at = raw["products"].index(by_sku[RELATIVE[sku]]) + 1
            raw["products"].insert(at, row)
            by_sku[sku] = row
            added.append(sku)
        elif sku not in lineup["models"]:
            p = by_sku[sku]
            p["sale_status"], p["sale_checked_at"], p["price_krw"], p["price_checked_at"] = page["model_status"], DAY, page["price_krw"], DAY
            relisted.append(sku)
        lineup["models"][sku] = {"family_id": f"{FRIDGE_PACKAGE}:{sku}-interactive", "handoff_sku": info["handoff_sku"], "note": None}
    elif info.get("package_id") == INDUCTION_PACKAGE:
        lineup["models"][sku] = {**lineup["models"][sku], "family_id": f"{INDUCTION_PACKAGE}:{info['family_id']}", "handoff_sku": info["handoff_sku"]}

lineup["_note"] = lineup["_note"].split(" 2026-12-03:")[0] + (
    f" 2026-12-03: 냉장고 27개는 {FRIDGE_PACKAGE}, 인덕션 17개는 {INDUCTION_PACKAGE} 전달본으로 바꿈 (그날 LGE.COM에서 판매 중 확인)")
cat_path.write_text(json.dumps(raw, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
lineup_path.write_text(json.dumps(lineup, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print("카탈로그에 넣음", added)
print("목록에 올림", relisted)
print("목록", len(lineup["models"]))
