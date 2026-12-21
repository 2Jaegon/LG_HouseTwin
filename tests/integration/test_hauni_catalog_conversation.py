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


def test_scanned_appliance_clear_and_model_recommendation_keep_placed_product(conversation):
    client, service, pid = conversation
    room = service._load_room(pid)
    template = room.objects[0]
    room.objects.extend([template.model_copy(update={"object_id": "scan-fridge", "category": "refrigerator"}),
                         template.model_copy(update={"object_id": "scan-tv", "category": "television"})])
    service._save_room(pid, room)
    recommendation = service.assembly_recommendations(pid, needs={"wanted": ["dishwasher"]}, modeled_only=True)
    group = recommendation["groups"][0]["skus"]
    assert len(group) >= 2
    sku = group[-1]
    placed = service.place_at(pid, sku, [1.25, 1.2], 0.0, snap=False)["placement"]
    response = client.post(f"/api/projects/{pid}/objects/scanned-appliances/clear")
    assert response.status_code == 200
    state = response.json()["scene_state"]
    assert response.json()["removed"] == 2
    assert set(state["hidden_objects"]) == {"scan-fridge", "scan-tv"}
    assert [x["placement_id"] for x in state["placements"]] == [placed["placement_id"]]
    retry = client.post(f"/api/projects/{pid}/objects/scanned-appliances/clear").json()
    assert retry["removed"] == 0 and retry["version"] == response.json()["version"]
    result = service.assembly_recommendations(pid, needs={"wanted": ["dishwasher"]}, modeled_only=True)
    assert sku in result["groups"][0]["skus"]
    assert "이 집에 이미 배치한 모델" in next(r for r in result["recommendations"] if r["sku"] == sku)["reasons"]
    assert all(service._modeled_installation(service.catalog.get(x)) for x in result["groups"][0]["skus"])
    service.assembly_undo(pid)
    state = service.get_project(pid)["scene_state"]
    assert not state["hidden_objects"]
    assert [x["placement_id"] for x in state["placements"]] == [placed["placement_id"]]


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
    products = [p for p in service.catalog.products if not p.demo_only and not p.withdrawn]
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


def check(env, skus=(), *, existing=None, answers=None, zone="qa-k"):
    client, _, pid = env
    r = client.post(f"/api/projects/{pid}/assembly/plans", json={
        "scope": "kitchen", "zone_id": zone, "skus": list(skus), "walls": [],
        "kitchen_check": {"new_skus": list(skus), "existing": existing or {}, "answers": answers or {}},
    })
    assert r.status_code == 200, r.text
    return r.json()


def choices(result):
    return {item["key"]: item for item in result["kitchen_check"]["missing"]}


def answer(result, key, action):
    return {"answer": action, "basis": choices(result)[key]["basis"]}


def test_checks_at_generation_and_asks_for_both_at_once(conversation):
    _, service, pid = conversation
    before = copy.deepcopy(service.get_project(pid))
    result = check(conversation, ["DEE6BGE"])
    assert list(choices(result)) == ["refrigerator", "cooking"]
    assert "candidates" not in result
    assert list(choices(check(conversation, ["DEE6BGE", "BEI3QKBLOE"]))) == ["refrigerator"]
    assert service.get_project(pid) == before


def test_same_answers_reused_but_cannot_cross_area_or_project(conversation):
    _, service, pid = conversation
    result = check(conversation, ["DEE6BGE"])
    answers = {"refrigerator": answer(result, "refrigerator", "skip"),
               "cooking": answer(result, "cooking", "existing")}
    again = check(conversation, ["DEE6BGE"], answers=answers)
    assert not choices(again) and again["kitchen_check"]["answers"] == answers
    z = {**service.list_zones(pid)[0], "zone_id": "qa-second", "purpose": "kitchen"}
    service.db.put("zone", z["zone_id"], z, parent=pid)
    assert list(choices(check(conversation, ["DEE6BGE"], answers=answers, zone="qa-second"))) == ["refrigerator", "cooking"]


def test_kind_confirmed_keep_counts_and_removing_it_checks_again(conversation):
    _, service, pid = conversation
    project = service.get_project(pid)
    project["scene_state"]["placements"].append({
        "placement_id": "fr-existing", "sku": "G646SVV031", "center_xz": [1., 1.],
        "size_m": [.9, 1.8, .7], "yaw_rad": 0.,
    })
    service._save_project(project)
    kept = {"fr-existing": {"sku": "G646SVV031", "mode": "keep"}}
    assert not choices(check(conversation, ["BEI3QKBLOE"], existing=kept))
    unconfirmed = check(conversation, ["BEI3QKBLOE"])
    assert list(choices(unconfirmed)) == ["refrigerator"]
    receipt = {"refrigerator": answer(unconfirmed, "refrigerator", "existing")}
    assert not choices(check(conversation, ["BEI3QKBLOE"], answers=receipt))
    project = service.get_project(pid)
    project["scene_state"]["placements"] = []
    service._save_project(project)
    assert list(choices(check(conversation, ["BEI3QKBLOE"], existing=kept, answers=receipt))) == ["refrigerator"]


def test_substitute_requires_explicit_confirmation(conversation):
    models = ["K135LW123", "BEI3QKBLOE"]
    r = check(conversation, models)
    assert list(choices(r)) == ["refrigerator"]
    assert not choices(check(conversation, models, answers={"refrigerator": answer(r, "refrigerator", "substitute")}))


def test_removing_new_fridge_asks_again_without_repeating_cooking_answer(conversation):
    first = check(conversation, ["DEE6BGE", "G646SVV031"])
    receipts = {"cooking": answer(first, "cooking", "skip")}
    assert not choices(check(conversation, ["DEE6BGE", "G646SVV031"], answers=receipts))
    final = check(conversation, ["DEE6BGE"], answers=receipts)
    assert list(choices(final)) == ["refrigerator"]
    assert final["kitchen_check"]["answers"] == receipts


def test_scan_guesses_ask_and_located_user_owned_keep_is_confirmed(conversation):
    _, service, pid = conversation
    room = service.get_room(pid)
    from core.models import RoomObject
    item = RoomObject(object_id="fr-check-scan", category="refrigerator",
                      bbox_m={"w": .8, "h": 1.7, "d": .7}, position=(1., .85, 1.))
    room.objects.append(item)
    (service.pdir(pid) / "scan/room.json").write_text(room.model_dump_json(), encoding="utf-8")
    result = check(conversation, ["BEI3QKBLOE"])
    assert choices(result)["refrigerator"]["question"] == "기존 냉장고가 있나요?"
    kept = {"id": "fr-user-kept", "category": "refrigerator", "sku": None,
            "place": {"center_xz": [1., 1.], "yaw_rad": 0.}, "keep": True, "size_m": [.8, 1.7, .7]}
    p = service.get_project(pid)
    p["scene_state"].setdefault("home", {})["owned"] = [kept]
    service._save_project(p)
    assert not choices(check(conversation, ["BEI3QKBLOE"]))


def test_wall_and_furniture_only_requests_bypass(conversation):
    client, service, pid = conversation
    wall = service.get_room(pid).walls[0].wall_id
    for plan in (
        {"scope": "wall", "wall_id": wall, "skus": [], "kitchen_check": {"new_skus": []}},
        {"scope": "kitchen", "zone_id": "qa-k", "skus": [], "walls": []},
    ):
        r = client.post(f"/api/projects/{pid}/assembly/plans", json=plan)
        assert r.status_code == 200, r.text
        assert "kitchen_check" not in r.json()


@pytest.mark.parametrize("prompt", ["G646GBB031 보고 싶어", "G646GBB031 담아줘", "냉장고 추천해 줘", "워시타워 보여줘"])
def test_withdrawn_models_never_appear_or_get_picked_in_conversation(conversation, prompt):
    """감사에서 뺀 모델(lineup.json의 withdrawn)은 모델명을 정확히 말해도 조회·선택되지 않는다."""
    _, service, _ = conversation
    withdrawn = {p.sku for p in service.catalog.products if p.withdrawn}
    assert len(withdrawn) == 29
    got = assist(conversation, prompt, draft(needs=None))
    shown = {row["sku"] for row in (got.get("catalog_result") or {}).get("recommendations", [])}
    assert not withdrawn & (shown | set((got.get("patch") or {}).get("skus") or []) | set(got.get("reference_candidates") or []))
