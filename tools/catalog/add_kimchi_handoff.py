"""2026-12-03 김치냉장고 20개 전달본(LG-fridges-and-kimchi-47-handoff-20261203)에 카탈로그와 내놓는 모델 목록(lineup.json)을 맞춘다.

    python tools/catalog/add_kimchi_handoff.py

모델 파일(index.json·handoff.json)은 tools/catalog/import_kimchi_handoff.mjs가 먼저 고쳐 둔다.
- 20개 모두 카탈로그에 이미 있다. 목록에 없던 6개(K135LW123, K220S111, K225MB131, Z135MEE123, Z225MEE151, Z490MPSF11)는
  2026-12-03 LGE.COM 제품 페이지에서 판매 중(ACTIVE)이었다 (tools/catalog/lgecom_kimchi_20261203.json, fetch_lgecom_pages.mjs로 받음).
  그날 판매 상태·가격으로 고쳐 목록에 올린다. 이미 목록에 있던 14개의 가격은 할인 시트 맞춤 기준이라 그대로 둔다
- 목록의 묶음 정보(family_id·handoff_sku)를 새 전달본으로 바꾼다. 냉장고 전달본처럼 모델마다 파일 하나라 제품군도 하나씩
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DAY = "2026-12-03"
PACKAGE = "LG-fridges-and-kimchi-47-handoff-20261203"
pages = json.loads((ROOT / "tools/catalog/lgecom_kimchi_20261203.json").read_text(encoding="utf-8"))["models"]
handoff = json.loads((ROOT / "apps/web/models/products/handoff.json").read_text(encoding="utf-8"))["models"]
cat_path, lineup_path = ROOT / "data/catalog/products.json", ROOT / "data/catalog/lineup.json"
raw = json.loads(cat_path.read_text(encoding="utf-8"))
lineup = json.loads(lineup_path.read_text(encoding="utf-8"))
by_sku = {p["sku"]: p for p in raw["products"]}

relisted = []
for sku, info in handoff.items():
    if info.get("package_id") != PACKAGE:
        continue
    assert sku in by_sku, f"{sku}: 카탈로그에 없다"
    if sku not in lineup["models"]:
        page = pages[info["handoff_sku"]]
        assert page["model_status"] == "ACTIVE" and page["price_krw"], sku
        p = by_sku[sku]
        p["sale_status"], p["sale_checked_at"], p["price_krw"], p["price_checked_at"] = page["model_status"], DAY, page["price_krw"], DAY
        relisted.append(sku)
    lineup["models"][sku] = {"family_id": f"{PACKAGE}:{sku}-interactive", "handoff_sku": info["handoff_sku"],
                             "note": lineup["models"].get(sku, {}).get("note")}
if "김치냉장고 20개" not in lineup["_note"]:
    lineup["_note"] += f" 김치냉장고 20개는 {PACKAGE} 전달본으로 바꿈 (목록에 없던 6개는 그날 LGE.COM에서 판매 중 확인)"
cat_path.write_text(json.dumps(raw, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
lineup_path.write_text(json.dumps(lineup, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print("목록에 올림", relisted)
print("목록", len(lineup["models"]))
