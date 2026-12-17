"""Existing application files and project databases are read-only in this probe.

Synthetic project and SQLite may be changed in a temporary directory and are discarded.
Evidence is written only beside this script.
No real provider call, production connection, or existing project write.
"""
from __future__ import annotations

import argparse
import collections
import copy
import json
import hashlib
import os
from pathlib import Path
import shutil
import sys
import subprocess
import tempfile

parser = argparse.ArgumentParser()
parser.add_argument("repo", type=Path)
args = parser.parse_args()
root = args.repo.resolve()
for package in ("core", "recommender", "blender-worker", "sim", "api", "mcp-server"):
    sys.path.insert(0, str(root / "services" / package))

# Config may load a local .env into this process; never print values and override
# all external-service settings before constructing Service or making requests.
from core import config
for key in tuple(os.environ):
    if any(name in key for name in ("GEMINI", "OPENAI", "ANTHROPIC", "GOOGLE")) and ("KEY" in key or "TOKEN" in key):
        os.environ.pop(key, None)
os.environ.update(STYLE_AI_PROVIDER="rules", DATABASE_URL="", SHARE_GATE="0", USE_BLENDER="0")
os.environ.pop("CATALOG_INCLUDE_DEMO", None)
os.environ.pop("CATALOG_LINEUP", None)

from core.service import Catalog, Service
from core.hauni_draft import read_design_turn
from core import ai_design
from api import main
from fastapi.testclient import TestClient
ai_design.pick_provider = lambda: None  # Rules-only probe, including machines with provider configuration.

catalog = Catalog([root / "data/catalog/products.json"], root / "data/catalog/lineup.json")
all_products = [p for p in catalog.products if not p.demo_only]
public = [p for p in all_products if p.listed and p.on_sale]
public_skus = {p.sku for p in public}
failures = []
for product in all_products:
    rows = catalog.search(query=product.sku)
    if not rows or rows[0].sku != product.sku:
        failures.append({"sku": product.sku, "first": rows[0].sku if rows else None,
                         "public": product.sku in public_skus})
inventory = {
    "population": "LG appliance Product records only; no furniture/decor/finishes; not restricted to owned models",
    "all_skus": len(all_products), "all_categories": len({p.category for p in all_products}),
    "unique_all_skus": len({p.sku for p in all_products}),
    "unique_public_skus": len(public_skus),
    "public_filter": "Product.listed and Product.on_sale after loading lineup.json; non-demo only",
    "snapshot": {"head": subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip(),
                 "file_sha256": {name: hashlib.sha256((root / name).read_bytes()).hexdigest()
                                 for name in ("data/catalog/products.json", "data/catalog/lineup.json")}},
    "public_skus": len(public), "public_categories": len({p.category for p in public}),
    "public_by_category": dict(sorted(collections.Counter(p.category for p in public).items())),
    "all_by_category": dict(sorted(collections.Counter(p.category for p in all_products).items())),
    "exact_first_failures": len(failures), "public_exact_first_failures": sum(r["public"] for r in failures),
    "failure_scope": "Catalog.search(query=sku) only; not an end-to-end design assistant audit",
    "exact_first_failure_rows": failures,
    "models": [{"sku": sku, "category": catalog.get(sku).category, "public": sku in public_skus,
                "direct_search": [p.sku for p in catalog.search(query=sku)]}
               for sku in ("WU923ACB", "X321GB3S", "DEE6BGE")],
}
prompts = [
    "300만 원이면 어떤 조합이 가능해? 비교만 하고 현재 예산은 바꾸지 마.",
    "정수기 보여줘", "WU923ACB 보고 싶어",
    "식기세척기는 빼고 정수기만 볼게. 예산도 80만 원으로 바꿔줘.",
    "부부랑 아이 둘이 살고 인덕션과 식기세척기만 살 거야. 냉장고는 그대로 쓸게.",
    "인덕션은 80만 원, 식기세척기는 120만 원 이하로 각각",
    "폭 35cm 이하 인덕션 추천해줘",
    "워시타워랑 건조기 비교하고 싶어",
]
draft = {"area_first": True, "zone_id": "z_001", "scope": "kitchen", "skus": [], "existing": 0,
         "categories": ["cooktop", "dishwasher"], "budget_krw": 800000,
         "zones": [{"zone_id": "z_001", "name": "주방", "purpose": "kitchen"}]}
draft["needs"] = {"wanted": ["cooktop", "dishwasher"], "owned": [], "budget_krw": 800000, "budget_scope": "total", "sort": "price_asc", "prefs": {}, "caps": {}}
rule_results = [{"prompt": text, "result": read_design_turn(text, copy.deepcopy(draft)),
                 "layer": "Draft parser only; final needs are merged by assist. Use api_results for user-visible outcomes."}
                for text in prompts]
api_results = []
schema_checks = []
with tempfile.TemporaryDirectory(prefix="hauni-catalog-readonly-") as directory:
    service = Service(storage=Path(directory), catalog=catalog)
    pid = service.db.next_id("p")
    room = service.pdir(pid) / "scan" / "room.json"
    room.parent.mkdir(parents=True)
    shutil.copyfile(root / "data/samples/apt_living_kitchen.room.json", room)
    scan = {"source": "ugscan_roomplan_usdz", "scanned_by": "customer",
            "room_json": str(room.relative_to(service.root))}
    service.db.put("project", pid, service._new_project(pid, "하우니 격리 검증", scan, None))
    service.db.put("zone", "z_001", {"zone_id": "z_001", "project_id": pid, "name": "주방",
                                    "purpose": "kitchen", "polygon_m": [[0, 0], [2, 0], [2, 2], [0, 2]],
                                    "wall_ids": [], "style_tags": {}}, parent=pid)
    main.app.dependency_overrides[main.get_service] = lambda: service
    try:
        with TestClient(main.app) as client:
            without_legacy_budget = {k: v for k, v in draft.items() if k != "budget_krw"}
            for context in (draft, {**without_legacy_budget, "categories": ["water_purifier"]}):
                response = client.post(f"/api/projects/{pid}/assist", json={"prompt": "정수기 추천해 줘", "design": context})
                schema_checks.append({"status": response.status_code, "response": response.json()})
            # PR 250 sends the current budget inside needs. Remove the legacy
            # top-level budget_krw because DesignDraftIn rejects that field.
            api_draft = without_legacy_budget
            for text in prompts:
                before_request = copy.deepcopy(service.get_project(pid))
                response = client.post(f"/api/projects/{pid}/assist", json={"prompt": text, "design": api_draft})
                after_request = service.get_project(pid)
                a, b = before_request["scene_state"], after_request["scene_state"]
                ap, bp = (a.get("home") or {}).get("profile", {}), (b.get("home") or {}).get("profile", {})
                api_results.append({"prompt": text, "status": response.status_code, "response": response.json(),
                                    "project_unchanged": service.get_project(pid) == before_request, "placements_unchanged": a.get("placements") == b.get("placements"), "scene_changed_keys": [k for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k)], "home_profile_changed_keys": [k for k in sorted(set(ap) | set(bp)) if ap.get(k) != bp.get(k)], "non_home_scene_unchanged": {k:v for k,v in a.items() if k != "home"} == {k:v for k,v in b.items() if k != "home"}})
    finally:
        main.app.dependency_overrides.clear()

report = {"inventory": inventory, "rule_results": rule_results, "api_results": api_results, "schema_checks": schema_checks,
          "boundary": "No frontend persistence replay. API returned patches are observed, not applied by a frontend. Actual placements and non-home scene state remain unchanged. The explicit family-information request updates home.profile only in the disposable synthetic project."}
destination = Path(__file__).with_name("backend-baseline.json")
destination.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps({"evidence": str(destination), "public_skus": len(public), "all_skus": len(all_products),
                  "exact_first_failures": len(failures), "public_exact_first_failures": inventory["public_exact_first_failures"],
                  "api_statuses": [r["status"] for r in api_results],
                  "all_placements_unchanged": all(r["placements_unchanged"] for r in api_results),
                  "all_non_home_scene_unchanged": all(r["non_home_scene_unchanged"] for r in api_results)}, ensure_ascii=False))
