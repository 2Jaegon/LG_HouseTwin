"""Full-catalog design conversation: API contracts and non-mutating lookup."""
import copy
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api import main
from core.service import Catalog, Service

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def conversation(tmp_path, monkeypatch):
    from core import ai_design
    monkeypatch.setattr(ai_design, "pick_provider", lambda: None)
    catalog = Catalog([ROOT / "data/catalog/products.json"], ROOT / "data/catalog/lineup.json")
    service = Service(storage=tmp_path, catalog=catalog)
    pid = service.db.next_id("p")
    room = service.pdir(pid) / "scan/room.json"
    room.parent.mkdir(parents=True)
    shutil.copyfile(ROOT / "data/samples/apt_living_kitchen.room.json", room)
    scan = {"source": "ugscan_roomplan_usdz", "scanned_by": "customer", "room_json": str(room.relative_to(service.root))}
    service.db.put("project", pid, service._new_project(pid, "하우니 대화 회귀", scan, None))
    for zid, purpose, name in (("qa-k", "kitchen", "우리 주방"), ("qa-l", "living", "거실")):
        service.db.put("zone", zid, {"zone_id": zid, "project_id": pid, "name": name, "purpose": purpose,
                                    "polygon_m": [[0, 0], [2, 0], [2, 2], [0, 2]], "wall_ids": [], "style_tags": {}}, parent=pid)
    main.app.dependency_overrides[main.get_service] = lambda: service
    try:
        with TestClient(main.app) as client:
            yield client, service, pid
    finally:
        main.app.dependency_overrides.clear()


def draft(**changes):
    return {"area_first": True, "zone_id": "qa-k", "scope": "kitchen", "skus": ["DEE6BGE"],
            "existing": 1, "categories": ["dishwasher"], "appliance_mode": "recommend",
            "needs": {"wanted": ["dishwasher"], "owned": ["refrigerator"], "budget_krw": 800000,
                      "budget_scope": "total", "sort": "price_asc", "prefs": {}, "caps": {}}, **changes}


def assist(conversation, prompt, state=None):
    client, service, pid = conversation
    before = copy.deepcopy(service.get_project(pid))
    response = client.post(f"/api/projects/{pid}/assist", json={"prompt": prompt, "design": state or draft()})
    assert response.status_code == 200, response.text
    after = service.get_project(pid)
    assert after["scene_state"].get("placements") == before["scene_state"].get("placements")
    return response.json()


@pytest.mark.parametrize("prompt,category", [("정수기 보여줘", "water_purifier"),
                                             ("거실 TV 보여줘", "tv"), ("건조기 추천해 줘", "dryer")])
def test_full_catalog_products_are_visible_in_kitchen_without_placing(conversation, prompt, category):
    got = assist(conversation, prompt, draft(needs=None))
    assert got["catalog_result"]["recommendations"]
    assert any(row["category"] == category for row in got["catalog_result"]["recommendations"])
    assert not got["patch"].get("skus")
    assert "어떤 가전을 쓰실래요" not in got["message"]


@pytest.mark.parametrize("sku", ["WU923ACB", "X321GB3S", "DUE6BG"])
def test_exact_model_lookup_ignores_current_category_budget_and_room(conversation, sku):
    got = assist(conversation, f"{sku.lower()} 보고 싶어", draft(zone_id="qa-l", scope="space"))
    assert got["intent"] == "lookup"
    assert got["patch"] == {}
    assert got["catalog_result"]["recommendations"][0]["sku"] == sku


def test_hypothetical_budget_is_not_a_draft_or_home_update(conversation):
    client, service, pid = conversation
    before = copy.deepcopy(service.get_project(pid))
    got = assist(conversation, "300만 원이면 어떤 조합이 가능해? 비교만 하고 현재 예산은 바꾸지 마.")
    assert got["intent"] == "hypothetical"
    assert got["patch"] == {}
    assert got["candidate_needs"]["budget_krw"] == 3000000
    assert got["catalog_result"]["recommendations"]
    assert service.get_project(pid) == before


def test_chat_and_manual_conditions_share_order_prices_and_quantities(conversation):
    client, _, pid = conversation
    got = assist(conversation, "정수기만 볼게. 예산도 80만 원으로 바꿔줘.")
    needs = got["patch"]["needs"]
    response = client.post(f"/api/projects/{pid}/assembly/recommendations", json={"scope": "kitchen", "zone_id": "qa-k", "needs": needs})
    # Both the panel and chat must use the existing recommendation endpoint.
    assert response.status_code == 200, response.text
    manual = response.json()
    assert manual["groups"] == got["catalog_result"]["groups"]
    assert manual["recommendations"] == got["catalog_result"]["recommendations"]


def test_unregistered_model_is_a_lookup_miss_not_a_layout_prompt(conversation):
    got = assist(conversation, "ZZQ9876XYZ 모델 보고 싶어")
    assert got["patch"] == {}
    assert not got["catalog_result"]["recommendations"]
    assert got["catalog_result"]["empty"]["reason"] == "unregistered_model"
    assert "미등록" in got["message"]


def test_full_needs_schema_round_trips_without_four_category_limit(conversation):
    client, _, pid = conversation
    needs = {"wanted": ["water_purifier", "dryer", "tv", "washer", "air_purifier"],
             "owned": [], "excluded": ["kimchi_refrigerator"], "query": None,
             "quantities": {"water_purifier": 2}, "unit_caps": {"water_purifier": 700000},
             "dimensions": {"water_purifier": [{"kind": "body", "axis": "w", "max_mm": 350}]},
             "prefs": {"strict": []}, "sort": "size_asc", "caps": {}}
    got = client.post(f"/api/projects/{pid}/assist", json={"prompt": "싼 순으로 보여줘", "design": draft(needs=needs, categories=needs["wanted"])})
    assert got.status_code == 200, got.text
    assert got.json()["patch"]["needs"]["quantities"] == {"water_purifier": 2}


def test_catalog_metadata_labels_are_shared_with_design(conversation):
    client, _, _ = conversation
    response = client.get("/api/catalog?q=WU923ACB")
    assert response.status_code == 200
    assert response.json()[0]["sku"] == "WU923ACB"
    assert response.json()[0]["category_label"] == "정수기"


def test_registered_query_filtered_by_budget_is_not_reported_as_unregistered(conversation):
    state = draft(needs={"wanted": ["dishwasher"], "query": "DEE6BGE", "prefs": {}, "caps": {}})
    got = assist(conversation, "예산을 1만 원으로 바꿔줘", state)
    assert not got["catalog_result"]["recommendations"]
    assert got["catalog_result"]["empty"]["reason"] != "unregistered_model"
    assert "미등록" not in got["message"]
    assert "가격이 확인되지 않은 모델" not in got["message"]


@pytest.mark.slow
@pytest.mark.parametrize("batch", range(16))
def test_every_actual_catalog_sku_through_design_api(conversation, batch):
    client, service, pid = conversation
    failures = []
    products = [p for p in service.catalog.products if not p.demo_only]
    # Independent projects per batch let xdist share the real HTTP checks without
    # concurrent mutations or omitting any catalog SKU.
    for product in products[batch::16]:
        response = client.post(f"/api/projects/{pid}/assist", json={"prompt": product.sku + " 보여줘", "design": draft()})
        data = response.json()
        rows = (data.get("catalog_result") or {}).get("recommendations") or []
        if response.status_code != 200 or not rows or rows[0]["sku"] != product.sku or data.get("patch"):
            failures.append({"sku":product.sku,"status":response.status_code,"first":rows[0]["sku"] if rows else None})
    assert len(products) >= 1200
    assert failures == []


def test_every_actual_category_through_design_api(conversation):
    client, service, pid = conversation
    from core.catalog_query import category_metadata
    products = [p for p in service.catalog.products if not p.demo_only]
    failures = []
    for metadata in category_metadata(products):
        response = client.post(f"/api/projects/{pid}/assist", json={"prompt": metadata["label"] + " 보여줘", "design": draft(needs=None)})
        data = response.json()
        result = data.get("catalog_result") or {}
        rows = result.get("recommendations") or []
        requested = [group for group in result.get("groups", []) if group.get("requested")]
        requested_skus = {sku for group in requested for sku in group["skus"]}
        requested_rows = [row for row in rows if row["sku"] in requested_skus]
        # Unrequested rows intentionally power the collapsed 'other appliances'.
        if (response.status_code != 200 or data.get("patch") or data.get("catalog_error")
                or [group["category"] for group in requested] != [metadata["id"]]
                or not requested_rows or len(requested_rows) != len(requested_skus)
                or any(row["category"] != metadata["id"] for row in requested_rows)
                or not rows or rows[0]["category"] != metadata["id"]
                or result["groups"][0] != requested[0]
                or rows[0]["sku"] != requested[0]["skus"][0]
                or len({row["sku"] for row in rows}) != len(rows)):
            failures.append({"category":metadata["id"],"requested_rows":len(requested_rows)})
    assert len(category_metadata(products)) >= 24
    assert failures == []

def test_exact_catalog_lookup_crosses_wrong_tab_and_room_only_for_models(conversation):
    client, _, _ = conversation
    rows=client.get('/api/catalog?category=dishwasher&zone=bedroom&q=X321GB3S').json()
    assert rows[0]['sku']=='X321GB3S'
    assert client.get('/api/catalog?category=dishwasher&q=정수기').json()==[]


def test_hypothetical_household_is_used_without_saving_it(conversation):
    client,service,pid=conversation
    before=copy.deepcopy(service.get_project(pid))
    response=client.post(f'/api/projects/{pid}/assembly/recommendations',json={
        'zone_id':'qa-k','needs':{'wanted':['refrigerator']},'comparison_people_count':6})
    assert response.status_code==200,response.text
    assert response.json()['planning_context']['household']['people_count']==6
    assert response.json()['planning_context']['household']['source']=='hypothetical'
    assert service.get_project(pid)==before

@pytest.mark.parametrize('prompt,sku,quantity',[
    ('65NU850BENA 설계에 추가해 줘','65NU850BENA',1),
    ('DEE6BGE 두 대 설계에 담아 줘','DEE6BGE',2),
])
def test_explicit_model_selection_has_exact_color_and_requested_quantity(conversation,prompt,sku,quantity):
    got=assist(conversation,prompt)
    assert got['patch']['skus']==[sku]
    assert got['patch'].get('sku_quantities',{}).get(sku,1)==quantity


def test_family_fact_plus_product_lookup_does_not_generate_a_layout_preview(conversation):
    got=assist(conversation,'넷이 살아요. 식기세척기 보여줘')
    assert got['patch']['people_count']==4
    assert not got['patch'].get('preview')
    assert got['catalog_result']['recommendations']
