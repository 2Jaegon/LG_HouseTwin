"""2026-12-03 광파오븐 전달본(LG-ovens-20-web-20261203-r2)에 카탈로그와 내놓는 모델 목록(lineup.json)을 맞춘다.

    python tools/catalog/add_oven_handoff.py

모델 파일(index.json·handoff.json)은 tools/catalog/import_oven_handoff.mjs가 먼저 고쳐 둔다.
- 판매 중인 14개만 다룬다. 묶음의 빌트인 6개는 LGE.COM에서 팔지 않아(비매품·B2B·SKS 전용) 카탈로그에 넣지 않는다
- 카탈로그에 없던 MLJ32PWSO는 2026-12-03 제품 페이지 값(이름·가격·치수·용량·도어 색·도어 형태)만 넣는다
  (tools/catalog/lgecom_ovens_20261203.json, fetch_lgecom_pages.mjs로 받음). 종류·설치 방식은 같은 계열 MLJ32EWSO를 따르고 설치 공간·이격은 null
- 이미 목록에 있던 13개는 묶음 정보(family_id·handoff_sku)만 바꾼다. 가격은 할인 시트 맞춤 기준이라 그대로 둔다
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DAY = "2026-12-03"
PACKAGE = "LG-ovens-20-web-20261203-r2"
pages = json.loads((ROOT / "tools/catalog/lgecom_ovens_20261203.json").read_text(encoding="utf-8"))["models"]
handoff = json.loads((ROOT / "apps/web/models/products/handoff.json").read_text(encoding="utf-8"))["models"]
cat_path, lineup_path = ROOT / "data/catalog/products.json", ROOT / "data/catalog/lineup.json"
raw = json.loads(cat_path.read_text(encoding="utf-8"))
lineup = json.loads(lineup_path.read_text(encoding="utf-8"))
by_sku = {p["sku"]: p for p in raw["products"]}
hex_of = {c["color"]: c["hex_approx"] for p in raw["products"] for c in p["cmf_options"] if c.get("color") and c.get("hex_approx")}


def new_row(sku: str, page: dict, rel: dict) -> dict:
    s = page["specs"]
    w, h, d = (int(x) for x in re.findall(r"\d+", s["제품 크기 (WXHXD,mm)"])[:3])
    cap = re.match(r"(\d+)", s.get("용량 (가용용량)(L)", ""))
    color = s.get("도어 색상")
    return {
        "sku": sku, "name": page["name"], "category": rel["category"], "zone_fit": rel["zone_fit"], "install_type": rel["install_type"],
        "product_dims_mm": {"w": w, "h": h, "d": d},
        "required_space_mm": {"w": None, "h": None, "d": None}, "clearance_mm": {"side": None, "top": None, "back": None},
        "door_swing_mm": None, "cutout_mm": {"w": None, "h": None, "d": None},
        "spec_notes": [f"제품 크기 (WXHXD,mm) {s['제품 크기 (WXHXD,mm)']}: 제품 페이지 스펙 표", "설치 공간·이격은 이 모델 자료에서 확인하지 못해 null"],
        "options": {k: v for k, v in {"kind": rel["options"].get("kind"), "door_type": s.get("도어형태"), "capacity_l": int(cap.group(1)) if cap else None}.items() if v is not None},
        "cmf_options": [{"color": color, "material": None, "finish": None, "hex_approx": hex_of.get(color)}],
        "source_url": page["source_url"], "source_checked_at": DAY, "sale_status": page["model_status"], "sale_checked_at": DAY,
        "price_krw": page["price_krw"], "price_checked_at": DAY,
        "energy_grade": None, "energy_parts": {}, "energy_checked_at": DAY, "model_3d": None, "demo_only": False,
    }


added = []
for sku, info in handoff.items():
    if info.get("package_id") != PACKAGE:
        continue
    if sku not in by_sku:
        page = pages[f"{sku}.CKOR"]
        assert page["model_status"] == "ACTIVE" and page["price_krw"], sku
        rel = by_sku["MLJ32EWSO"]
        row = new_row(sku, page, rel)
        raw["products"].insert(raw["products"].index(rel) + 1, row)
        by_sku[sku] = row
        added.append(sku)
    lineup["models"][sku] = {"family_id": f"{PACKAGE}:{sku}", "handoff_sku": info["handoff_sku"], "note": lineup["models"].get(sku, {}).get("note")}
if "광파오븐 14개" not in lineup["_note"]:
    lineup["_note"] += f" 광파오븐 14개는 {PACKAGE} 전달본으로 바꿈 (MLJ32PWSO는 그날 LGE.COM에서 판매 중 확인 후 추가)"
cat_path.write_text(json.dumps(raw, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
lineup_path.write_text(json.dumps(lineup, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print("카탈로그에 넣음", added, "목록", len(lineup["models"]))
