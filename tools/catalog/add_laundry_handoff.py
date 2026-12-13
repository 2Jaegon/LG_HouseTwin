"""2026-12-03 세탁기·건조기 전달본(HouseTwin-LG-laundry R2 + R3)에 맞춰 목록(lineup.json)과 FG24EN 카탈로그 값을 고친다.

    python tools/catalog/add_laundry_handoff.py

모델 파일(index.json·handoff.json)은 tools/catalog/import_laundry_handoff.mjs가 먼저 고쳐 둔다.
- 제품군은 전달본의 형상 그룹대로 묶는다 (FX25GAR·FX25EAR는 LW-FX25 하나, 색만 다르다)
- FX25GAR·FX25EAR·RD20ENER는 이미 목록에 있다. 카탈로그 값(치수·가격·판매 상태)은 건드리지 않는다
  (가격은 할인 시트에 맞춘 기준이라 그대로 둔다. RD20ENER는 2026-12-03 페이지 표시가 1,590,000원이라 docs/catalog-sources.md에 적어 둠)
- FG24EN은 카탈로그에만 있고 모델이 없어 목록에 없었다. 2026-12-03에 LGE.COM 제품 페이지를 직접 다시 열어 본 값
  (FG24EN.AKOR2, 판매중, 표시 판매가 1,900,000원, 700x990x830)으로 확인 날짜를 고치고 목록에 올린다
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = "HouseTwin-LG-laundry-web-20261203"
CHECKED = "2026-12-03"
FG24EN = {"source_url": "https://www.lge.co.kr/product/washing-machines/fg24en-akor2", "sale_status": "ACTIVE",
          "price_krw": 1900000, "product_dims_mm": {"w": 700, "h": 990, "d": 830}}

handoff = json.loads((ROOT / "apps/web/models/products/handoff.json").read_text(encoding="utf-8"))["models"]
lineup_path = ROOT / "data/catalog/lineup.json"
lineup = json.loads(lineup_path.read_text(encoding="utf-8"))
catalog_path = ROOT / "data/catalog/products.json"
catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
by_sku = {p["sku"]: p for p in catalog["products"]}

p = by_sku["FG24EN"]
for k, v in FG24EN.items():
    assert p[k] == v, f"FG24EN {k}: 카탈로그 {p[k]} / 제품 페이지 {v}"
p["source_checked_at"] = p["sale_checked_at"] = p["price_checked_at"] = CHECKED
catalog_path.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

done = []
for sku, info in handoff.items():
    if info.get("package_id") != PACKAGE:
        continue
    assert by_sku[sku]["sale_status"] == "ACTIVE", f"{sku}: 판매 중이 아니다"
    row = lineup["models"].get(sku, {"note": None})
    lineup["models"][sku] = {**row, "family_id": f"{PACKAGE}:{info['revision'].split()[-1]}", "handoff_sku": info["handoff_sku"]}
    done.append(sku)
if "세탁기·건조기 4개" not in lineup["_note"]:
    lineup["_note"] += f" 세탁기·건조기 4개는 {PACKAGE} 전달본으로 바꿈 (FG24EN 새로 올림)"
lineup_path.write_text(json.dumps(lineup, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print("목록 묶음 정보 바꿈", done)
