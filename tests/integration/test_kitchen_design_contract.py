"""실제 전체/한 면 설계 API의 영역·수량·조건 재검증 계약."""
from collections import Counter
import copy

import pytest
from fastapi.testclient import TestClient

from api import main
from core.models import Room
from core.service import Service

FRIDGE, KIMCHI, DW, COOK = "G646GBB341", "Z330MEEF11", "DUB61TBE", "BEI3HRBLE"


@pytest.fixture
def kitchen(tmp_path):
    service = Service(storage=tmp_path / "storage")
    sample = main.config.ROOT / "data/samples/synthetic_room.usdz"
    pid = service.create_project_from_usdz(sample.read_bytes(), "sample.usdz")["project_id"]
    points = [([0, 0], [6, 0]), ([6, 0], [6, 4.5]), ([6, 4.5], [0, 4.5]), ([0, 4.5], [0, 0])]
    room = Room.model_validate({"walls": [{"wall_id": f"w{i+1}", "start": a, "end": b, "thickness_m": .1,
                                         "scanned": {"length_m": 6, "height_m": 2.4}} for i, (a, b) in enumerate(points)],
                                "floor": [[0, 0], [6, 0], [6, 4.5], [0, 4.5]]})
    service._save_room(pid, room)
    main.app.dependency_overrides[main.get_service] = lambda: service
    try:
        yield TestClient(main.app), service, pid
    finally:
        main.app.dependency_overrides.clear()


def zone(client, pid, polygon):
    result = client.post(f"/api/projects/{pid}/zones", json={"purpose": "kitchen", "polygon_m": polygon})
    assert result.status_code == 201, result.text
    return result.json()["zone_id"]


def request(client, pid, **body):
    result = client.post(f"/api/projects/{pid}/assembly/plans", json=body)
    assert result.status_code == 200, result.text
    return result.json()


def test_whole_kitchen_context_starts_from_one_zone_without_a_wall(kitchen):
    c, _service, pid = kitchen
    zid = zone(c, pid, [[0, 0], [6, 0], [6, 4.5], [0, 4.5]])
    result = request(c, pid, scope="kitchen", zone_id=zid, skus=[])
    assert result["selected_zone"]["zone_id"] == zid
    assert result["selected_zone"]["width_mm"] == 6000
    assert result["selected_zone"]["depth_mm"] == 4500
    assert result["wall_options"] and "items" in result
    assert result["candidates"] == []


def test_multiple_zones_are_not_implicitly_unioned(kitchen):
    c, _service, pid = kitchen
    zone(c, pid, [[0, 0], [2, 0], [2, 2], [0, 2]])
    zid = zone(c, pid, [[4, 2.5], [6, 2.5], [6, 4.5], [4, 4.5]])
    result = request(c, pid, scope="kitchen", zone_id=zid, skus=[])
    assert set(result["walls_allowed"]) == {"w2", "w3"}
    assert result["selected_zone"]["zone_id"] == zid
    ambiguous = c.post(f"/api/projects/{pid}/assembly/plans", json={"scope": "kitchen", "wall_id": "w1", "skus": []})
    assert ambiguous.status_code == 422


def test_an_outside_start_wall_is_not_forced_into_the_selected_zone(kitchen):
    c, _service, pid = kitchen
    zid = zone(c, pid, [[0, 0], [3, 0], [3, 2], [0, 2]])
    result = request(c, pid, scope="kitchen", zone_id=zid, wall_id="w3", skus=[])
    assert set(result["walls_allowed"]) == {"w1", "w4"}


def test_duplicate_fridge_models_preserve_quantity(kitchen):
    _c, service, _pid = kitchen
    selected = [FRIDGE, FRIDGE, KIMCHI, DW, COOK]
    apps, unplaced = service._plan_apps(selected)
    assert not unplaced
    assert Counter(sku for _slot, sku in service._app_skus(apps)) == Counter(selected)


def test_wall_range_cannot_silently_apply_only_some_selected_models(kitchen):
    c, _service, pid = kitchen
    result = request(c, pid, scope="wall", wall_id="w1", wall_range_mm=[0, 1500], skus=[FRIDGE, KIMCHI, DW, COOK])
    assert result["candidates"] == []
    assert result["note"]
    assert all(not item.get("can_apply", True) for item in result["partial"])
    assert all(item.get("why") for item in result["not_placed"])


def test_preview_and_apply_reject_stale_selected_zone_without_saving(kitchen):
    c, service, pid = kitchen
    zid = zone(c, pid, [[0, 0], [6, 0], [6, 4.5], [0, 4.5]])
    result = request(c, pid, scope="kitchen", zone_id=zid, skus=[FRIDGE, DW, COOK])
    assert result["candidates"], result
    candidate = result["candidates"][0]
    assert candidate["spec"]["zone_id"] == zid
    assert candidate["spec"]["conditions_revision"]
    changed = c.patch(f"/api/projects/{pid}/zones/{zid}", json={"polygon_m": [[0, 0], [1, 0], [1, 1], [0, 1]]})
    assert changed.status_code == 200
    before = copy.deepcopy(service.get_project(pid)["scene_state"])
    for action in ("preview", "apply"):
        response = c.post(f"/api/projects/{pid}/assembly/candidates/{action}", json={"spec": candidate["spec"], "apps": candidate["apps"]})
        assert response.status_code == 200, response.text
        assert response.json()["ok"] is False
        assert any(issue["code"] == "planning_stale" for issue in response.json()["issues"])
        assert service.get_project(pid)["scene_state"] == before


def test_kitchen_excludes_cabinet_appliance_that_penetrates_wall(kitchen, monkeypatch):
    c, service, pid = kitchen
    zid = zone(c, pid, [[0, 0], [6, 0], [6, 4.5], [0, 4.5]])
    options = {"scope": "kitchen", "zone_id": zid, "walls": ["w1"], "skus": [DW],
               "island_functions": [], "island_shapes": []}
    clean = request(c, pid, **options)
    candidate = next(x for x in clean["candidates"] if x["layout"] == "straight")
    body = {"spec": candidate["spec"], "apps": candidate["apps"]}
    before = service.get_project(pid)["scene_state"]
    original = service._cab_slot
    intrusion_m = 0.

    def against_wall(cab, size_m, sku=None, off_mm=0):
        center, yaw = original(cab, size_m, sku, off_mm)
        if sku == DW:
            # w1 is 100 mm thick. 50 mm is its inner face in this room.
            center[1] = .05 + size_m[2] / 2 - intrusion_m
        return center, yaw

    monkeypatch.setattr(service, "_cab_slot", against_wall)
    url = f"/api/projects/{pid}/assembly/candidates"
    contact = c.post(f"{url}/preview", json=body).json()
    assert contact["ok"], contact
    intrusion_m = .001
    for action in ("preview", "apply"):
        blocked = c.post(f"{url}/{action}", json=body).json()
        assert not blocked["ok"], blocked
        assert any("3D 외곽이 벽과 겹쳐요" in i["label"] for i in blocked["issues"]), blocked
    assert not request(c, pid, **options)["candidates"]
    assert service.get_project(pid)["scene_state"] == before


def test_run_spec_preserves_explicit_unknown_ceiling():
    body = main.RunIn(wall_id="w1", kitchen={"ceiling_mm": None})
    assert "ceiling_mm" in main._run_spec(body)["kitchen"]
    assert main._run_spec(body)["kitchen"]["ceiling_mm"] is None


def test_open_region_generates_all_island_functions_with_exact_appliances(kitchen):
    c,service,pid=kitchen
    room=service.get_room(pid)
    # 넓은 바닥이지만 실제 벽은 뒤 한 면뿐이다. 열린 경계를 벽으로 만들 수 없다.
    room=room.model_copy(update={"walls":[room.walls[0]]})
    service._save_room(pid,room)
    zid=zone(c,pid,[[0,0],[6,0],[6,4.5],[0,4.5]])
    selected=[FRIDGE,DW,COOK]
    result=request(c,pid,scope="kitchen",zone_id=zid,skus=selected)
    islands=[x for x in result["candidates"] if x["layout"]=="island"]
    assert {x["spec"]["island_function"] for x in islands}=={"storage","sink","cooktop","mixed"}
    assert all({w["wall_id"] for w in x["walls"]}=={"w1"} for x in islands)
    for candidate in islands:
        out=c.post(f"/api/projects/{pid}/assembly/candidates/preview",json={"spec":candidate["spec"],"apps":candidate["apps"]}).json()
        assert out["ok"],out
        products=[p for p in out["scene_state"]["placements"] if p.get("sku") in selected]
        assert Counter(p["sku"] for p in products)==Counter(selected)
        moved=candidate["spec"]["island_function"]
        dw=next(p for p in products if p["sku"]==DW)
        cook=next(p for p in products if p["sku"]==COOK)
        assert bool(dw.get("island"))==(moved in {"sink","mixed"})
        assert bool(cook.get("island"))==(moved in {"cooktop","mixed"})
        assert all(p["size_m"]==[getattr(service.catalog.get(p["sku"]).product_dims_mm,k)/1000 for k in "whd"] for p in products)
        assert candidate["assessment"]["installation"]["status"]=="check"


def test_impossible_hood_excludes_cooking_islands_but_reviews_wall_alternative(kitchen):
    c,_service,pid=kitchen
    zid=zone(c,pid,[[0,0],[6,0],[6,4.5],[0,4.5]])
    r=c.patch(f"/api/projects/{pid}/assembly/context",json={"site_checks":{"hood_support":{"state":"bad","origin":"measured"}}})
    assert r.status_code==200,r.text
    result=request(c,pid,scope="kitchen",zone_id=zid,skus=[FRIDGE,DW,COOK])
    assert not any(x["spec"].get("island_function") in {"cooktop","mixed"} for x in result["candidates"])
    rejected=[x for x in result["rejected"] if x["spec"].get("island_function") in {"cooktop","mixed"}]
    assert rejected and all(x["assessment"]["installation"]["status"]=="blocked" for x in rejected)
    assert any(x["spec"].get("island_function") in {None,"storage","sink"} for x in result["candidates"])


def test_preview_matches_applied_geometry_and_rechecks_installation(kitchen):
    c,service,pid=kitchen
    zid=zone(c,pid,[[0,0],[6,0],[6,4.5],[0,4.5]])
    result=request(c,pid,scope="kitchen",zone_id=zid,skus=[FRIDGE,DW,COOK],island_functions=["sink"])
    candidate=next(x for x in result["candidates"] if x["spec"].get("island_function")=="sink")
    body={"spec":candidate["spec"],"apps":candidate["apps"]}
    preview=c.post(f"/api/projects/{pid}/assembly/candidates/preview",json=body).json()
    assert preview["ok"],preview
    def geometry(state):
        return sorted((p["sku"],tuple(p["center_xz"]),tuple(p["size_m"]),p.get("base_m"),p.get("yaw_rad")) for p in state["placements"])
    saved=c.post(f"/api/projects/{pid}/assembly/candidates/apply",json=body).json()
    assert saved["assembly_result"]["ok"],saved
    assert geometry(preview["scene_state"])==geometry(service.get_project(pid)["scene_state"])
    assert service.get_project(pid)["scene_state"]["kitchen_assembly"]["zone_id"]==zid


def test_wall_preparation_role_is_preserved_in_movement_review(kitchen):
    c,_service,pid=kitchen
    result=request(c,pid,scope="kitchen",wall_id="w1",skus=[FRIDGE,DW,COOK])
    # 앞 3개는 역할(주 추천·설비 유지안·수납 우선안)로 고르므로 순서가 아니라 손질 작업대가 있는 안을 직접 고른다
    candidate=next(x for x in result["candidates"] if x["layout"] in ("straight","l","u","galley")
                   and any(m["role"]=="prep" for w in x["walls"] for m in w["modules"]))
    assert any("prep" in r["label"] for r in candidate["assessment"]["movement"]["work_routes"])


def test_seating_has_real_rear_worktop_parts_and_preserves_appliance_bodies(kitchen):
    c,service,pid=kitchen
    zid=zone(c,pid,[[0,0],[6,0],[6,4.5],[0,4.5]])
    result=request(c,pid,scope="kitchen",zone_id=zid,skus=[FRIDGE,DW,COOK],island_functions=["storage"],island_seating=2)
    candidate=next(x for x in result["candidates"] if x["layout"]=="island")
    preview=c.post(f"/api/projects/{pid}/assembly/candidates/preview",json={"spec":candidate["spec"],"apps":candidate["apps"]}).json()
    assert preview["ok"],preview
    island=[x for x in preview["scene_state"]["placements"] if x.get("island") and x.get("cab")]
    assert island and all(x["cab"].get("worktop_extension_parts") for x in island)
    for x in island:
        box=x["cab"]["worktop_extension_parts"][0]["box"]
        assert box[5]-box[2]==300
        assert box[5]==-x["size_m"][2]*500


def test_removing_conditions_token_cannot_bypass_confirmed_hood_failure(kitchen):
    c,_service,pid=kitchen
    zid=zone(c,pid,[[0,0],[6,0],[6,4.5],[0,4.5]])
    result=request(c,pid,scope="kitchen",zone_id=zid,skus=[FRIDGE,DW,COOK])
    candidate=next(x for x in result["candidates"] if x["spec"].get("island_function")=="cooktop")
    c.patch(f"/api/projects/{pid}/assembly/context",json={"site_checks":{"exhaust_exit":{"state":"bad","origin":"reported"}}})
    candidate["spec"].pop("conditions_revision")
    for route in ("preview","apply"):
        out=c.post(f"/api/projects/{pid}/assembly/candidates/{route}",json={"spec":candidate["spec"],"apps":candidate["apps"]}).json()
        assert out["ok"] is False
        assert any(i["code"] in ("blocked","installation_blocked") for i in out["issues"])


def test_peninsula_uses_a_real_wall_connection_and_leaves_a_walkway(kitchen):
    c,_service,pid=kitchen
    zid=zone(c,pid,[[0,0],[6,0],[6,4.5],[0,4.5]])
    result=request(c,pid,scope="kitchen",zone_id=zid,skus=[DW,COOK],walls=["w1"],island_functions=["storage"])
    pen=next((x for x in result["candidates"] if x["layout"]=="peninsula"),None)
    assert pen is not None,result["excluded"]
    assert pen["island"]["aisle_mm"]>=900


def test_legacy_recommendation_also_uses_installation_then_actual_routes(kitchen):
    c,_service,pid=kitchen
    out=c.post(f"/api/projects/{pid}/assembly/candidates",json={"apps":{"fridges":[{"sku":FRIDGE}],"dishwasher":{"sku":DW},"cooktop":{"sku":COOK}}}).json()
    assert out["candidates"]
    assessments=[x["assessment"] for x in out["candidates"]]
    assert [a["rank_key"] for a in assessments]==sorted(a["rank_key"] for a in assessments)
    assert all(x["score"]["total"] is None for x in out["candidates"])


def test_real_dishwasher_island_keeps_adjusted_worktop_level(kitchen):
    c,_service,pid=kitchen
    zid=zone(c,pid,[[0,0],[6,0],[6,4.5],[0,4.5]])
    result=request(c,pid,scope="kitchen",zone_id=zid,skus=[FRIDGE,"DUE6BGE",COOK],island_functions=["sink"])
    candidate=next(x for x in result["candidates"] if x["spec"].get("island_function")=="sink")
    preview=c.post(f"/api/projects/{pid}/assembly/candidates/preview",json={"spec":candidate["spec"],"apps":candidate["apps"]}).json()
    assert preview["ok"],preview
    heights=[p["cab"]["outer_mm"]["h"] for p in preview["scene_state"]["placements"] if p.get("island") and p.get("cab")]
    assert max(heights)-min(heights)<=2


def test_wall_range_does_not_require_a_zone_even_with_multiple_kitchens(kitchen):
    c,_service,pid=kitchen
    zone(c,pid,[[0,0],[1,0],[1,1.5],[0,1.5]])
    zone(c,pid,[[3,0],[6,0],[6,3],[3,3]])
    result=request(c,pid,scope="wall",wall_id="w1",wall_range_mm=[0,1500],skus=[FRIDGE,FRIDGE])
    assert result["candidates"]==[] and result["note"]
    roomy=request(c,pid,scope="wall",wall_id="w1",wall_range_mm=[0,5800],skus=[FRIDGE])
    assert roomy["candidates"]
    candidate=roomy["candidates"][0]
    out=c.post(f"/api/projects/{pid}/assembly/candidates/preview",json={"spec":candidate["spec"],"apps":candidate["apps"]}).json()
    assert out["ok"],out


def test_replacing_a_whole_kitchen_on_another_wall_does_not_duplicate_appliances(kitchen):
    c,service,pid=kitchen
    zid=zone(c,pid,[[0,0],[6,0],[6,4.5],[0,4.5]])
    selected=[FRIDGE,DW,COOK]
    for wall in ("w1","w3"):
        result=request(c,pid,scope="kitchen",zone_id=zid,skus=selected,walls=[wall],island_functions=[])
        candidate=next(x for x in result["candidates"] if x["layout"]=="straight")
        saved=c.post(f"/api/projects/{pid}/assembly/candidates/apply",json={"spec":candidate["spec"],"apps":candidate["apps"]}).json()
        assert saved["assembly_result"]["ok"],saved
        products=[p["sku"] for p in service.get_project(pid)["scene_state"]["placements"] if p.get("sku") in selected]
        assert Counter(products)==Counter(selected)


def test_one_wall_edit_preserves_the_existing_functional_island(kitchen):
    c,service,pid=kitchen
    zid=zone(c,pid,[[0,0],[6,0],[6,4.5],[0,4.5]])
    result=request(c,pid,scope="kitchen",zone_id=zid,skus=[FRIDGE,DW,COOK],walls=["w1"],island_functions=["sink"])
    candidate=next(x for x in result["candidates"] if x["layout"]=="island")
    c.post(f"/api/projects/{pid}/assembly/candidates/apply",json={"spec":candidate["spec"],"apps":candidate["apps"]})
    def retained(state):
        return {p["placement_id"]:{k:p.get(k) for k in ("sku","center_xz","size_m","base_m","yaw_rad","in_cab","color","hex")}
                | {"finish":(p.get("cab") or {}).get("finish")} for p in state["placements"] if p.get("island")}
    before=retained(service.get_project(pid)["scene_state"])
    result=request(c,pid,scope="wall",wall_id="w3",wall_range_mm=[3600,5700],skus=[FRIDGE])
    assert result["candidates"],result
    candidate=result["candidates"][0]
    preview=c.post(f"/api/projects/{pid}/assembly/candidates/preview",json={"spec":candidate["spec"],"apps":candidate["apps"]}).json()
    assert preview["ok"],preview
    assert retained(preview["scene_state"])==before


def test_candidate_ownership_excludes_unlinked_furniture_in_other_regions(kitchen):
    _c,service,_pid=kitchen
    q={"scene_state":{"placements":[{"placement_id":"kept-other-region","sku":"decor:cab_base","cab":{"kind":"base"}}],"cab_runs":[]}}
    assert service._candidate_placements(q,{"walls":[{"wall_id":"w1"}]})==[]


def test_automatic_plans_use_real_mixed_furniture_and_report_the_composition(kitchen):
    c,_service,pid=kitchen
    zid=zone(c,pid,[[0,0],[6,0],[6,4.5],[0,4.5]])
    result=request(c,pid,scope="kitchen",zone_id=zid,skus=[FRIDGE,DW,COOK],walls=["w1"],island_functions=[])
    assert result["candidates"]
    assert all(x["spec"].get("composition") for x in result["candidates"])
    assert len({str(x["spec"]["composition"]) for x in result["candidates"]})>=2
    assert any(any(f["kind"]=="glass_wall" for f in x["furniture"]) for x in result["candidates"])


def test_composition_survives_preview_and_apply_as_actual_glass_and_pantry(kitchen):
    c,_service,pid=kitchen
    zid=zone(c,pid,[[0,0],[6,0],[6,4.5],[0,4.5]])
    result=request(c,pid,scope="kitchen",zone_id=zid,skus=[FRIDGE,DW,COOK],walls=["w1"],island_functions=[])
    candidate=next(x for x in result["candidates"] if x["layout"]=="straight" and any(f["kind"]=="glass_wall" for f in x["furniture"]))
    spec={**candidate["spec"],"composition":{"lower":"mixed","upper":"glass_mixed","pantry":"prefer"}}
    preview=c.post(f"/api/projects/{pid}/assembly/candidates/preview",json={"spec":spec,"apps":candidate["apps"]})
    assert preview.status_code==200,preview.text
    out=preview.json(); assert out["ok"],out
    placements=out["scene_state"]["placements"]
    configs=[p["cab"] for p in placements if p.get("cab")]
    assert any(cfg["kind"]=="glass_wall" and cfg.get("glass") for cfg in configs)
    assert any(cfg["kind"] in ("tall","pantry") and not cfg.get("app") for cfg in configs)
    assert Counter(p["sku"] for p in placements if p.get("in_cab"))==Counter([FRIDGE,DW,COOK])
    saved=c.post(f"/api/projects/{pid}/assembly/candidates/apply",json={"spec":spec,"apps":candidate["apps"]}).json()
    assert saved["assembly_result"]["ok"],saved
    def bodies(ps):return sorted((p["sku"],str(p["center_xz"]),str(p["size_m"]),str(p.get("cab",{}).get("parts"))) for p in ps)
    assert bodies(saved["scene_state"]["placements"])==bodies(placements)


def test_sink_island_preserves_work_aisle_facing_and_checks_dishwasher_workflow(kitchen):
    import math
    from recommender.runs import frame
    c,service,pid=kitchen
    zid=zone(c,pid,[[0,0],[6,0],[6,4.5],[0,4.5]])
    result=request(c,pid,scope="kitchen",zone_id=zid,skus=[FRIDGE,DW,COOK],walls=["w1"],island_functions=["sink"])
    candidate=next(x for x in result["candidates"] if x["spec"].get("island_function")=="sink")
    out=c.post(f"/api/projects/{pid}/assembly/candidates/preview",json={"spec":candidate["spec"],"apps":candidate["apps"]}).json()
    assert out["ok"],out
    hosts=[p for p in out["scene_state"]["placements"] if p.get("island") and p.get("cab")]
    fr=frame(service._wall_info(service.get_room(pid),"w1",service.get_project(pid)))
    for host in hosts:
        if host.get("planning_role") in ("sink","dishwasher"):
            assert math.cos(host["yaw_rad"])*fr["v"][0]+math.sin(host["yaw_rad"])*fr["v"][1]<-.99
        assert host["cab"].get("rear_finish",{}).get("parts"),"가전 뒤·싱크장 내부를 바깥으로 노출하지 않는다"
    movement=candidate["assessment"]["movement"]
    assert any(r["label"]=="sink → dishwasher" for r in movement["work_routes"])
    assert movement["operating_status"] in ("pass","check")



def test_appliance_first_recovers_when_default_dining_does_not_fit(kitchen):
    c, service, pid = kitchen
    room = Room.model_validate({"walls": [{"wall_id": "w1", "start": [0, 0], "end": [4.35, 0],
        "thickness_m": .1, "scanned": {"length_m": 4.35, "height_m": 2.4}}],
        "floor": [[0, 0], [4.35, 0], [4.35, 2.15], [0, 2.15]]})
    service._save_room(pid, room)
    zid = zone(c, pid, room.floor)
    selected = [FRIDGE, DW, COOK]
    base = {"scope": "kitchen", "zone_id": zid, "skus": selected, "island_functions": [],
            "island_shapes": [], "dining_mode": "separate", "dining_seats": 6}
    original = service.get_project(pid)["scene_state"]
    result = request(c, pid, **base, dining_required=False)
    assert result["candidates"], result
    first = result["candidates"][0]
    assert first["spec"]["dining_mode"] == "none"
    assert first["unplaced"] == [] and "식사" in " ".join(first["notes"])
    assert first["assessment"]["installation"]["status"] != "blocked"
    assert first["assessment"]["movement"]["unreachable"] == 0
    payload = {"spec": first["spec"], "apps": first["apps"]}
    url = f"/api/projects/{pid}/assembly/candidates"
    preview = c.post(url + "/preview", json=payload).json()
    assert preview["ok"], preview
    assert service.get_project(pid)["scene_state"] == original
    kept = request(c, pid, **base, dining_required=True)
    assert not kept["candidates"]
    assert kept["dining_alternatives"] and "식사" in " ".join(kept["dining_alternatives"][0]["notes"])
    after = c.post(url + "/apply", json=payload).json()
    assert after["assembly_result"]["ok"]
    def appliances(out):
        return sorted((p["sku"], p["center_xz"], p["yaw_rad"], p["size_m"])
                      for p in out["scene_state"]["placements"] if p["sku"] in selected)
    assert appliances(preview) == appliances(after)
    assert Counter(sku for sku, *_ in appliances(after)) == Counter(selected)


def test_appliance_first_reports_exact_shortfall_instead_of_approving(kitchen):
    c, service, pid = kitchen
    room = Room.model_validate({"walls": [{"wall_id": "w1", "start": [0, 0], "end": [1.8, 0],
        "scanned": {"length_m": 1.8, "height_m": 2.4}}], "floor": [[0, 0], [1.8, 0], [1.8, 2.4], [0, 2.4]]})
    service._save_room(pid, room)
    zid = zone(c, pid, room.floor)
    result = request(c, pid, scope="kitchen", zone_id=zid, skus=[FRIDGE, DW, COOK],
                     dining_required=False, dining_mode="none", island_functions=[], island_shapes=[])
    assert not result["candidates"]
    first = result["appliance_problems"][0]
    assert first["walls"] == ["w1"] and Counter(first["skus"]) == Counter([FRIDGE, DW, COOK])
    assert "mm가 더 필요" in first["reason"]
    assert not result["appliance_search_limited"]


def test_hauni_new_layout_keeps_manual_cabinet_and_uses_another_wall(kitchen):
    c, service, pid = kitchen
    zid = zone(c, pid, service.get_room(pid).floor)
    service.confirm_run(pid, {"wall_id": "w1", "absolute": True, "rows": {
        "base": [{"s_mm": 5000, "preset": "base_door"}], "wall": []}})
    manual, = service.get_project(pid)["scene_state"]["placements"]
    options = dict(scope="kitchen", zone_id=zid, reuse_ids=[], skus=[FRIDGE, DW, COOK],
                   dining_mode="none", dining_required=False, island_functions=[], island_shapes=[])
    blocked = request(c, pid, walls=["w1"], **options)
    assert not blocked["candidates"]
    assert any("기존 맞춤가구" in row["why"] for row in blocked["excluded"])
    result = request(c, pid, walls=["w1", "w3"], **options)
    first = result["candidates"][0]
    assert first["replaces"] == []
    payload = {"spec": first["spec"], "apps": first["apps"]}
    url = f"/api/projects/{pid}/assembly/candidates"
    for action in ("preview", "apply"):
        got = c.post(f"{url}/{action}", json=payload).json()
        assert (got.get("assembly_result") or got)["ok"], got
        after = next(p for p in got["scene_state"]["placements"] if p["placement_id"] == manual["placement_id"])
        for key in ("sku", "center_xz", "yaw_rad", "size_m"):
            assert after[key] == manual[key]
        assert after["cab"]["outer_mm"] == manual["cab"]["outer_mm"]


def test_appliance_first_compares_split_real_walls(kitchen):
    c, service, pid = kitchen
    room = Room.model_validate({"walls": [
        {"wall_id": "w1", "start": [0, 0], "end": [3.1, 0], "thickness_m": .1,
         "scanned": {"length_m": 3.1, "height_m": 2.4}},
        {"wall_id": "w2", "start": [3.1, 0], "end": [3.1, 2.8], "thickness_m": .1,
         "scanned": {"length_m": 2.8, "height_m": 2.4}}],
        "floor": [[0, 0], [3.1, 0], [3.1, 2.8], [0, 2.8]]})
    service._save_room(pid, room)
    zid = zone(c, pid, room.floor)
    chosen = [FRIDGE, DW, COOK]
    result = request(c, pid, scope="kitchen", zone_id=zid, skus=chosen, dining_mode="separate",
                     dining_seats=6, dining_required=False, island_functions=[], island_shapes=[])
    first = result["candidates"][0]
    assert first["spec"]["appliance_first"]
    assert {w["wall_id"] for w in first["spec"]["walls"]} == {"w1", "w2"}
    assert first["spec"]["requested_skus"] == chosen
    assert first["assessment"]["movement"]["unreachable"] == 0


def test_appliance_first_rejects_a_wall_with_blocked_front_clearance(kitchen):
    c, service, pid = kitchen
    room = Room.model_validate({"walls": [
        {"wall_id": "w1", "start": [0, 0], "end": [4.35, 0], "thickness_m": .1,
         "scanned": {"length_m": 4.35, "height_m": 2.4}},
        {"wall_id": "w2", "start": [4.35, 1.22], "end": [0, 1.22], "thickness_m": .1,
         "scanned": {"length_m": 4.35, "height_m": 2.4}}],
        "floor": [[0, 0], [4.35, 0], [4.35, 1.22], [0, 1.22]]})
    service._save_room(pid, room)
    zid = zone(c, pid, room.floor)
    result = request(c, pid, scope="kitchen", zone_id=zid, walls=["w1"], skus=[FRIDGE, "DEE6BGE", COOK],
                     dining_required=False, dining_mode="none", island_functions=[], island_shapes=[])
    assert not result["candidates"]
    assert any(any(word in p["reason"] for word in ("문", "이격", "통로", "앞"))
               for p in result["appliance_problems"]), result["appliance_problems"]

def test_guided_furniture_review_drops_dining_requirement(kitchen):
    client, service, pid = kitchen
    zid = zone(client, pid, [[0, 0], [6, 0], [6, 4.5], [0, 4.5]])
    before = copy.deepcopy(service.get_project(pid)["scene_state"])
    result = request(client, pid, scope="kitchen", zone_id=zid, skus=[FRIDGE, DW, COOK],
                     furniture_review=True, dining_mode="island", dining_required=True, island_seating=6)
    assert result["candidates"], result
    assert result["partial"] == result["dining_alternatives"] == []
    assert all(c["spec"]["dining_mode"] == "none" and not c["dining_reservation"] for c in result["candidates"])
    assert service.get_project(pid)["scene_state"] == before


def _add_guided_table(service, pid, *, locked=False):
    from core.models import RoomObject

    table = RoomObject(object_id="test-table", category="table", position=(3.0, .37, .78),
                       bbox_m={"w": 2.1, "h": .74, "d": .8})
    room = service.get_room(pid)
    service._save_room(pid, room.model_copy(update={"objects": [*room.objects, table]}))
    if locked:
        service.set_locked(pid, table.object_id)
    return table


def test_guided_review_moves_furniture_before_suggesting_removal(kitchen):
    client, service, pid = kitchen
    table = _add_guided_table(service, pid)
    zid = zone(client, pid, [[0, 0], [6, 0], [6, 4.5], [0, 4.5]])
    original = copy.deepcopy(service.get_project(pid)["scene_state"])
    result = request(client, pid, scope="kitchen", zone_id=zid, skus=[FRIDGE, DW, COOK],
                     furniture_review=True, walls=["w1"])
    candidate = next((c for c in result["candidates"] if c.get("furniture_changes", {}).get("moves")), None)
    assert candidate, (result["note"], result["appliance_problems"], result["clear_plans"])
    move, = candidate["furniture_changes"]["moves"]
    assert move["object_id"] == table.object_id
    assert candidate["furniture_changes"]["hide"] == result["clear_plans"] == []
    assert Counter(candidate["spec"]["requested_skus"]) == Counter([FRIDGE, DW, COOK])
    url = f"/api/projects/{pid}/assembly/candidates"
    body = {"spec": candidate["spec"], "apps": candidate["apps"]}
    preview = client.post(url + "/preview", json=body).json()
    assert preview["ok"], preview
    assert preview["scene_state"]["object_poses"][table.object_id]["center_xz"] == move["center_xz"]
    assert preview["scene_state"]["object_poses"][table.object_id]["yaw_rad"] == move["yaw_rad"]
    assert Counter(p["sku"] for p in preview["scene_state"]["placements"] if p["sku"] in {FRIDGE, DW, COOK}) == Counter([FRIDGE, DW, COOK])
    assert service.get_project(pid)["scene_state"] == original

    tampered = copy.deepcopy(body)
    tampered["spec"]["furniture_moves"][0]["center_xz"] = [100, 100]
    invalid = client.post(url + "/apply", json=tampered).json()
    assert not invalid["ok"] and invalid["issues"][0]["code"] == "furniture_review"
    assert service.get_project(pid)["scene_state"] == original

    applied = client.post(url + "/apply", json=body).json()
    assert applied["assembly_result"]["ok"], applied.get("issues")
    posed = next(o for o in service.get_room(pid).objects if o.object_id == table.object_id)
    assert [posed.position[0], posed.position[2]] == move["center_xz"]
    assert posed.yaw_rad == move["yaw_rad"]
    assert client.post(f"/api/projects/{pid}/assembly/undo").status_code == 200
    assert not service.get_project(pid)["scene_state"].get("object_poses")
    assert next(o for o in service.get_room(pid).objects if o.object_id == table.object_id) == table

    service.set_locked(pid, table.object_id)
    outdated = client.post(url + "/apply", json=body).json()
    assert not outdated["ok"] and outdated["issues"][0]["code"] == "planning_stale"


def test_guided_review_does_not_hide_fixed_furniture(kitchen):
    client, service, pid = kitchen
    table = _add_guided_table(service, pid, locked=True)
    zid = zone(client, pid, [[0, 0], [6, 0], [6, 4.5], [0, 4.5]])
    options = {"scope": "kitchen", "zone_id": zid, "walls": ["w1"], "skus": [FRIDGE, DW, COOK],
               "furniture_review": True}
    result = request(client, pid, **options)
    assert result["candidates"] == result["clear_plans"] == result["partial"] == []
    assert result["note"]
    attempt = client.post(f"/api/projects/{pid}/assembly/plans", json={**options, "clear": [table.object_id]})
    assert attempt.status_code == 422


def test_guided_review_only_removes_built_ins_on_explicit_selection(kitchen):
    from core.models import RoomObject
    from core.service_furniture_review import review_items

    client, service, pid = kitchen
    room = service.get_room(pid)
    cupboard = RoomObject(object_id="wall-cupboard", category="cabinet", position=(3.0, 1.5, 3.0),
                          bbox_m={"w": .8, "h": .6, "d": .4}, scan_depth_m=.4)
    service._save_room(pid, room.model_copy(update={"objects": [cupboard]}))
    service.place_at(pid, "decor:sink", [4.3, 3.2], yaw_rad=0, snap=False)
    original = service.get_project(pid)
    sink = next(p for p in original["scene_state"]["placements"] if p["sku"] == "decor:sink")
    polygon = [[0, 0], [6, 0], [6, 4.5], [0, 4.5]]
    zid = zone(client, pid, polygon)
    options = {"scope": "kitchen", "zone_id": zid, "walls": ["w1"], "skus": [FRIDGE, DW, COOK],
               "furniture_review": True}
    clear = [cupboard.object_id, sink["placement_id"]]
    assert not set(clear).intersection(review_items(service, service.get_room(pid), original, polygon))
    result = request(client, pid, **options, clear=clear)
    candidate = result["candidates"][0]
    before = service.get_project(pid)
    preview = client.post(f"/api/projects/{pid}/assembly/candidates/preview",
                          json={"spec": candidate["spec"], "apps": candidate["apps"]}).json()
    assert preview["ok"], preview
    state = preview["scene_state"]
    assert cupboard.object_id in state["hidden_objects"]
    assert all(p["placement_id"] != sink["placement_id"] for p in state["placements"])
    assert Counter(p["sku"] for p in state["placements"] if p["sku"] in {FRIDGE, DW, COOK}) == Counter([FRIDGE, DW, COOK])
    assert service.get_project(pid) == before


def test_guided_kitchen_construction_chat_uses_the_fixed_steps_even_with_design_text_enabled(kitchen, monkeypatch):
    client, service, pid = kitchen
    zid = zone(client, pid, [[0, 0], [6, 0], [6, 4.5], [0, 4.5]])
    monkeypatch.setenv("HAUNI_LLM_DESIGN_DEV", "1")

    def unexpected(*_args, **_kwargs):
        pytest.fail("The guided kitchen steps must use the regular condition parser")

    monkeypatch.setattr(service, "design_text_turn", unexpected)
    monkeypatch.setattr(service, "_furniture_turn", unexpected)
    response = client.post(f"/api/projects/{pid}/assist", json={
        "prompt": "가구 변경만 해줘",
        "design": {"area_first": True, "guided_kitchen": True, "scope": "kitchen", "zone_id": zid,
                   "furniture_review_started": True, "asked": "construction", "skus": [FRIDGE, DW, COOK]},
        "design_text": {},
    })
    assert response.status_code == 200, response.text
    assert response.json()["patch"]["construction"] == "furniture"


def test_guided_review_only_suggests_hiding_a_proven_placed_obstacle(kitchen):
    client, service, pid = kitchen
    # A 90-degree turn must not create a viable alternative in this fixture.
    # The table is longer than the full depth of the selected area below.
    service.place_at(pid, "decor:table", [3., .78], yaw_rad=1.5707963267948966,
                     size_m=[2.5, .74, .8], snap=False)
    original = copy.deepcopy(service.get_project(pid)["scene_state"])
    table = next(p for p in original["placements"] if p["sku"] == "decor:table")
    zid = zone(client, pid, [[0, 0], [6, 0], [6, 2.25], [0, 2.25]])
    options = {"scope": "kitchen", "zone_id": zid, "walls": ["w1"], "skus": [FRIDGE, DW, COOK],
               "furniture_review": True}
    result = request(client, pid, **options)
    assert result["candidates"] == result["partial"] == []
    candidate, = result["clear_plans"]
    assert candidate["furniture_changes"] == {
        "moves": [], "hide": [{"object_id": table["placement_id"], "label": "식탁"}]}
    assert candidate["can_apply"]
    assert Counter(candidate["spec"]["requested_skus"]) == Counter([FRIDGE, DW, COOK])
    url = f"/api/projects/{pid}/assembly/candidates"
    body = {"spec": candidate["spec"], "apps": candidate["apps"]}
    preview = client.post(url + "/preview", json=body).json()
    assert preview["ok"], preview
    kept = lambda scene: any(p["placement_id"] == table["placement_id"] for p in scene["placements"])
    assert not kept(preview["scene_state"])
    assert service.get_project(pid)["scene_state"] == original

    manual = request(client, pid, **options, clear=[table["placement_id"]])
    assert manual["candidates"] and not manual["clear_plans"]
    assert not any(c.get("furniture_changes") for c in manual["candidates"])
    assert kept(service.get_project(pid)["scene_state"])

    applied = client.post(url + "/apply", json=body).json()
    assert applied["assembly_result"]["ok"], applied.get("issues")
    assert not kept(service.get_project(pid)["scene_state"])
    assert client.post(f"/api/projects/{pid}/assembly/undo").status_code == 200
    assert kept(service.get_project(pid)["scene_state"])


def test_guided_review_keeps_existing_built_in_wall_run(kitchen):
    client, service, pid = kitchen
    zid = zone(client, pid, [[0, 0], [6, 0], [6, 4.5], [0, 4.5]])
    url = f"/api/projects/{pid}/assembly/candidates"
    first = request(client, pid, scope="kitchen", zone_id=zid, walls=["w1"], skus=[FRIDGE])
    initial = first["candidates"][0]
    result = client.post(url + "/apply", json={"spec": initial["spec"], "apps": initial["apps"]}).json()
    assert result["assembly_result"]["ok"], result.get("issues")
    before = {p["placement_id"]: (p["sku"], p["center_xz"], p["size_m"])
              for p in service.get_project(pid)["scene_state"]["placements"]}

    plans = request(client, pid, scope="kitchen", zone_id=zid, walls=["w3"], skus=[DW, COOK],
                    furniture_review=True)
    assert plans["candidates"], plans["note"]
    second = plans["candidates"][0]
    preview = client.post(url + "/preview", json={"spec": second["spec"], "apps": second["apps"]}).json()
    assert preview["ok"], preview
    after = {p["placement_id"]: (p["sku"], p["center_xz"], p["size_m"])
             for p in preview["scene_state"]["placements"]}
    assert all(after.get(i) == geometry for i, geometry in before.items())
    assert not second.get("furniture_changes")

def galley_room(clear_width_m):
    length_m = 4.6
    return Room.model_validate({"walls": [
        {"wall_id": "w1", "start": [0, 0], "end": [length_m, 0], "thickness_m": .1,
         "scanned": {"length_m": length_m, "height_m": 2.4}},
        {"wall_id": "w2", "start": [length_m, clear_width_m], "end": [0, clear_width_m], "thickness_m": .1,
         "scanned": {"length_m": length_m, "height_m": 2.4}},
    ], "floor": [[0, 0], [length_m, 0], [length_m, clear_width_m], [0, clear_width_m]]})


@pytest.mark.parametrize("clear_width_m", [3.2, 1.7])
def test_kitchen_galley_can_keep_cooking_and_washing_on_one_wall(kitchen, clear_width_m):
    client, service, pid = kitchen
    room = galley_room(clear_width_m)
    service._save_room(pid, room)
    zid = zone(client, pid, room.floor)
    selected = [FRIDGE, DW, COOK]
    result = request(client, pid, scope="kitchen", zone_id=zid, skus=selected,
                     island_functions=[], island_shapes=[])
    matching = [candidate for candidate in result["candidates"]
                if candidate["layout"] == "galley"
                and {frozenset(w["roles"]) for w in candidate["spec"]["walls"]}
                == {frozenset(("sink", "dishwasher", "cooktop")), frozenset(("tall",))}]
    if clear_width_m == 1.7:
        assert not matching
        return
    assert matching, [(c["layout"], c["spec"]["walls"]) for c in result["candidates"]]
    candidate = matching[0]
    assert candidate["spec"]["requested_skus"] == selected
    assert candidate["assessment"]["movement"]["unreachable"] == 0
    body = {"spec": candidate["spec"], "apps": candidate["apps"]}
    before = copy.deepcopy(service.get_project(pid)["scene_state"])
    preview = client.post(f"/api/projects/{pid}/assembly/candidates/preview", json=body)
    assert preview.status_code == 200 and preview.json()["ok"], preview.text
    assert service.get_project(pid)["scene_state"] == before
    applied = client.post(f"/api/projects/{pid}/assembly/candidates/apply", json=body)
    assert applied.status_code == 200 and applied.json()["assembly_result"]["ok"], applied.text
    after = service.get_project(pid)["scene_state"]
    assert Counter(p["sku"] for p in after["placements"] if p["sku"] in selected) == Counter(selected)



def test_apartment_photo_reference_uses_layout_and_cabinet_finish(kitchen):
    from recommender.cabinet import palette
    from recommender.style_ref import finishes_for

    client, service, pid = kitchen
    reference_id = "ref_apt_daebang_white_galley"
    listed = client.get("/api/references").json()["references"]
    record = next((r for r in listed if r["id"] == reference_id), None)
    assert record and record["photo_checked"] and record["layout"] == "galley"
    assert record["image"] is None and len(record["colors"]) >= 3
    room = galley_room(3.2)
    service._save_room(pid, room)
    zid = zone(client, pid, room.floor)
    chosen = [FRIDGE, DW, COOK]
    result = request(client, pid, scope="kitchen", zone_id=zid, skus=chosen,
                     reference_id=reference_id, island_functions=[], island_shapes=[])
    candidate = next(c for c in result["candidates"] if c["layout"] == "galley")
    assert candidate["layout"] == "galley"
    assert {frozenset(w["roles"]) for w in candidate["spec"]["walls"]} == {
        frozenset(("sink", "dishwasher", "cooktop")), frozenset(("tall",)),
    }
    assert candidate["spec"]["requested_skus"] == chosen
    preview = client.post(f"/api/projects/{pid}/assembly/candidates/preview",
                          json={"spec": candidate["spec"], "apps": candidate["apps"]})
    assert preview.status_code == 200 and preview.json()["ok"], preview.text
    expected = finishes_for(service._ref(reference_id, None), palette())["front"]["id"]
    fronts = {p["cab"]["finish"]["front"] for p in preview.json()["scene_state"]["placements"]
              if p.get("cab", {}).get("kind") in {"base", "sink", "drawer"}}
    assert expected in fronts, fronts


def test_automatic_single_wall_compares_observed_work_orders_and_saves_choice(kitchen):
    client, service, pid = kitchen
    zid = zone(client, pid, [[0, 0], [6, 0], [6, 4.5], [0, 4.5]])
    selected = [FRIDGE, DW, COOK]
    result = request(client, pid, scope="kitchen", zone_id=zid, walls=["w1"], skus=selected,
                     island_functions=[], island_shapes=[])

    def order(candidate):
        modules = candidate["walls"][0]["modules"]
        return tuple(dict.fromkeys(m["role"] for m in modules
                                  if m["tier"] == "base" and m["role"] in {"tall", "sink", "cooktop"}))

    candidates = [c for c in result["candidates"] if c["layout"] == "straight"]
    assert {("tall", "sink", "cooktop"), ("tall", "cooktop", "sink")} <= {order(c) for c in candidates}
    top = candidates[:result["top_count"]]
    assert any(c.get("layout_reference") for c in top)
    assert {False, True} <= {bool(c["spec"]["walls"][0].get("cooktop_first")) for c in top}
    reversed_plan = next(c for c in candidates if order(c) == ("tall", "cooktop", "sink"))
    styles = client.post(f"/api/projects/{pid}/design-profiles", json={"zone_id": zid, "words": ["화이트"]})
    assert styles.status_code == 200, styles.text
    profile = next(p for p in styles.json()["profiles"] if p["profile_id"].startswith("dp_apt_"))
    body = {"spec": {**reversed_plan["spec"], "design_profile_id": profile["profile_id"]}, "apps": reversed_plan["apps"]}
    preview = client.post(f"/api/projects/{pid}/assembly/candidates/preview", json=body)
    assert preview.status_code == 200 and preview.json()["ok"], preview.text
    expected_front = profile["groups"]["lower"]["front"]
    assert any(p["cab"]["finish"]["front"] == expected_front
               for p in preview.json()["scene_state"]["placements"] if p.get("cab", {}).get("kind") == "sink")
    applied = client.post(f"/api/projects/{pid}/assembly/candidates/apply", json=body)
    assert applied.status_code == 200 and applied.json()["assembly_result"]["ok"], applied.text
    scene = Service(storage=service.root).get_project(pid)["scene_state"]
    assert scene["kitchen_assembly"]["design_profile_id"] == profile["profile_id"]
    run = next(run for run in scene["kitchen_assembly"]["runs"] if run["wall_id"] == "w1")
    assert run["fill_spec"]["cooktop_first"]
    preview_points = {p["sku"]: p["center_xz"] for p in preview.json()["scene_state"]["placements"] if p["sku"] in selected}
    assert {p["sku"]: p["center_xz"] for p in scene["placements"] if p["sku"] in selected} == preview_points
    assert Counter(x["sku"] for x in scene["placements"] if x["sku"] in selected) == Counter(selected)


def test_style_finish_panel_recommends_new_photo_designs_by_style_tag(kitchen):
    client, service, pid = kitchen
    zid = zone(client, pid, service.get_room(pid).floor)
    response = client.post(f"/api/projects/{pid}/design-profiles", json={"zone_id": zid, "words": ["유럽", "우드"]})
    assert response.status_code == 200, response.text
    cards = response.json()["profiles"]
    assert len(cards) <= 3
    curated = [p for p in cards if p["profile_id"].startswith("dp_apt_")]
    assert curated and any(p["style_tags"] for p in curated)
    assert all(p["groups"] for p in curated)
    assert all("reference_id" not in p and "source" not in p for p in curated)
