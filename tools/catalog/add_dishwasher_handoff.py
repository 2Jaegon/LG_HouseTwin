"""2026-12-03 식기세척기 21개 전달본(LG-dishwashers-21-web-20261203)에 맞춰 내놓는 모델 목록(lineup.json)의 묶음 정보만 바꾼다.

    python tools/catalog/add_dishwasher_handoff.py

모델 파일(index.json·handoff.json)은 tools/catalog/import_dishwasher_handoff.mjs가 먼저 고쳐 둔다.
21개 모두 이미 카탈로그와 목록에 있다. 제품군은 전달본의 형상 그룹(DW-01~14)대로 묶는다 (색만 다른 모델이 한 제품군)
 카탈로그 값(치수·가격·판매 상태)은 건드리지 않는다.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = "LG-dishwashers-21-web-20261203"
handoff = json.loads((ROOT / "apps/web/models/products/handoff.json").read_text(encoding="utf-8"))["models"]
lineup_path = ROOT / "data/catalog/lineup.json"
lineup = json.loads(lineup_path.read_text(encoding="utf-8"))
done = []
for sku, info in handoff.items():
    if info.get("package_id") == PACKAGE:
        assert sku in lineup["models"], f"{sku}: 목록에 없는 모델"
        lineup["models"][sku] = {**lineup["models"][sku], "family_id": f"{PACKAGE}:{info['revision'].split()[-1]}", "handoff_sku": info["handoff_sku"]}
        done.append(sku)
if "식기세척기 21개" not in lineup["_note"]:
    lineup["_note"] += f" 식기세척기 21개는 {PACKAGE} 전달본으로 바꿈"
lineup_path.write_text(json.dumps(lineup, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print("목록 묶음 정보 바꿈", len(done))
