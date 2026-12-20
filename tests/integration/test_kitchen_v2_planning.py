"""인원 추천→식사 공간 예약→미리보기→최신 조건 적용의 실제 API 계약."""
import copy
import pytest
from fastapi.testclient import TestClient
from api import main
from core.models import Room
from core.service import Service


@pytest.fixture
def kitchen(tmp_path):
    svc = Service(storage=tmp_path / "storage")
    sample = main.config.ROOT / "data/samples/synthetic_room.usdz"
    pid = svc.create_project_from_usdz(sample.read_bytes(), "sample.usdz")["project_id"]
    room = Room.model_validate({"walls": [{"wall_id": "w1", "start": [0, 0], "end": [8, 0],
        "scanned": {"length_m": 8, "height_m": 2.4}}], "floor": [[0, 0], [8, 0], [8, 7], [0, 7]]})
    svc._save_room(pid, room)
    main.app.dependency_overrides[main.get_service] = lambda: svc
    with TestClient(main.app) as c:
        zid = c.post(f"/api/projects/{pid}/zones", json={"purpose": "kitchen", "polygon_m": room.floor}).json()["zone_id"]
        yield c, svc, pid, zid
    main.app.dependency_overrides.clear()


def test_purifier_with_fridge_survives_preview_and_apply(kitchen):
    from recommender.pose import can_sit
    c, svc, pid, zid = kitchen
    sku = next(p.sku for p in svc.catalog.products if p.category == "water_purifier" and can_sit(p))
    url = f"/api/projects/{pid}/assembly"
    original = svc.get_project(pid)["scene_state"]
    result = c.post(url+"/plans", json={"scope":"kitchen", "zone_id":zid,
                    "skus":["G646MEE021", sku], "island_functions":[]}).json()
    assert result["candidates"], result.get("note", result)
    first = result["candidates"][0]
    body = {"spec":first["spec"], "apps":first["apps"]}
    assert body["apps"]["extra"][0]["sku"] == sku
    preview = c.post(url+"/candidates/preview", json=body).json()
    assert preview["ok"], preview.get("issues")
    assert svc.get_project(pid)["scene_state"] == original
    assert c.post(url+"/candidates/apply", json=body).json()["assembly_result"]["ok"]
    placed = svc.get_project(pid)["scene_state"]["placements"]
    unit, = [x for x in placed if x["sku"] == sku]
    assert unit["on"] in {x["placement_id"] for x in placed if x.get("cab")}
    assert not unit["on"].startswith("new")


@pytest.mark.parametrize("skus", [
    ["M616GBB0M1"], ["Z484GBB172"], ["G646GBB341"], ["M616GBB0M1", "Z484GBB172", "DEE6BGE"],
])
def test_hauni_fridge_bay_clears_editor_installation_gaps(kitchen, skus):
    c, svc, pid, zid = kitchen
    url = f"/api/projects/{pid}"
    scene = svc.get_project(pid)["scene_state"]
    result = c.post(url + "/assembly/plans", json={
        "scope": "kitchen", "zone_id": zid, "skus": skus, "island_functions": []
    }).json()
    first = result["candidates"][0]
    body = {key: first[key] for key in ("spec", "apps")}
    preview = c.post(url + "/assembly/candidates/preview", json=body).json()
    assert preview["ok"], preview.get("issues")
    assert svc.get_project(pid)["scene_state"] == scene
    pending = {x["sku"]: x for x in preview["scene_state"]["placements"] if x["sku"] in skus}
    assert set(pending) == set(skus)

    applied = c.post(url + "/assembly/candidates/apply", json=body).json()
    assert applied["assembly_result"]["ok"]
    placed = svc.get_project(pid)["scene_state"]["placements"]
    for sku in skus:
        unit, = [x for x in placed if x["sku"] == sku]
        assert unit["center_xz"] == pending[sku]["center_xz"]
        assert unit["size_m"] == pending[sku]["size_m"]
        host = next(x for x in placed if x["placement_id"] == unit["in_cab"])
        assert host["cab"]["kind"] == ("dishwasher" if sku == "DEE6BGE" else "fridge")
        if sku == "G646GBB341":
            from recommender.cabinet import interior
            assert interior(host["cab"])["w"] >= 925  # 커버까지 포함한 공식 단독 설치 기준
        check = c.post(url + "/pose-check", json={
            **{key: unit[key] for key in ("sku", "placement_id", "center_xz", "yaw_rad", "size_m")},
            "snap": False,
        }).json()
        assert not {axis: g for axis, g in check["gaps"].items() if g["ok"] is False}
        assert unit["verdict"] != "no_fit"


def test_apply_rejects_installation_gap_introduced_by_final_cabinet_sync(kitchen, monkeypatch):
    c, svc, pid, zid = kitchen
    url = f"/api/projects/{pid}/assembly"
    sku = "M616GBB0M1"
    before = svc.get_project(pid)
    first = c.post(url + "/plans", json={
        "scope": "kitchen", "zone_id": zid, "skus": [sku], "island_functions": [],
    }).json()["candidates"][0]
    body = {key: first[key] for key in ("spec", "apps")}
    assert c.post(url + "/candidates/preview", json=body).json()["ok"]

    slot = svc._cab_slot

    def moved_slot(host, size_m, model=None, offset=0):
        center, yaw = slot(host, size_m, model, offset)
        if model == sku and not host["placement_id"].startswith("new"):
            center[1] -= 0.020
        return center, yaw

    monkeypatch.setattr(svc, "_cab_slot", moved_slot)
    apply = c.post(url + "/candidates/apply", json=body).json()
    assert apply["ok"] is False
    assert any(i["code"] == "appliance_clearance" and "뒤" in i["label"] for i in apply["issues"])
    after = svc.get_project(pid)
    assert after["version"] == before["version"]
    assert after["scene_state"] == before["scene_state"]


def test_space_plan_keeps_quantity_rechecks_conditions_and_preserves_kitchen(kitchen):
    c, svc, pid, _ = kitchen
    sku = next(p.sku for p in svc.catalog.products if p.category == "washer")
    url = f"/api/projects/{pid}"
    zone = c.post(url+"/zones", json={"purpose":"living", "polygon_m":[[1,1],[7,1],[7,6],[1,6]]}).json()
    scene = svc.get_project(pid)["scene_state"]
    result = c.post(url+"/assembly/plans", json={"scope":"space", "zone_id":zone["zone_id"], "skus":[sku,sku]}).json()
    assert result["candidates"], result.get("note", result)
    first = result["candidates"][0]
    body = {"spec":first["spec"], "apps":first["apps"]}
    damaged = copy.deepcopy(body)
    damaged["apps"]["extra"].pop()
    apply = url+"/assembly/candidates/apply"
    assert c.post(apply, json=damaged).json()["issues"][0]["code"] == "selection_mismatch"
    assert svc.get_project(pid)["scene_state"] == scene
    assert c.post(apply, json=body).json()["assembly_result"]["ok"]
    after = svc.get_project(pid)["scene_state"]
    assert sum(x["sku"] == sku for x in after["placements"]) == 2
    assert after.get("kitchen_assembly") == scene.get("kitchen_assembly")
    assert c.post(apply, json=body).json()["issues"][0]["code"] == "planning_stale"
    ids = [x["placement_id"] for x in after["placements"] if x["sku"] == sku]
    again = c.post(url+"/assembly/plans", json={"scope":"space", "zone_id":zone["zone_id"],
                   "skus":[sku], "reuse_ids":[ids[0]]}).json()["candidates"][0]
    assert c.post(apply, json={"spec":again["spec"],"apps":again["apps"]}).json()["assembly_result"]["ok"]
    assert {x["placement_id"] for x in svc.get_project(pid)["scene_state"]["placements"]
            if x["sku"] == sku} == set(ids)


def test_optional_house_area_survives_legacy_profile_save_and_can_be_cleared(kitchen):
    c, svc, pid, zid = kitchen
    url = f"/api/projects/{pid}/home/profile"
    r = c.put(url, json={"people": "3인", "area_m2": 84})
    assert r.status_code == 200, r.text
    assert r.json()["profile"]["area_m2"] == 84
    assert c.put(url, json={"people": "2인"}).json()["profile"]["area_m2"] == 84
    assert c.put(url, json={"people": "2인", "area_m2": None}).json()["profile"].get("area_m2") is None
    for bad in (True, -1, 0, 5000):
        assert c.put(url, json={"area_m2": bad}).status_code == 422


def test_optional_area_clear_does_not_change_legacy_owned_null_semantics(kitchen):
    c,svc,pid,zid=kitchen
    svc.put_home_profile(pid,{"owned":[{"category":"refrigerator"}]})
    assert len(svc.get_home(pid)["owned"])==1
    result=c.put(f"/api/projects/{pid}/home/profile",json={"owned":None,"area_m2":None})
    assert result.status_code==200,result.text
    assert len(result.json()["owned"])==1


def test_recommendations_use_selected_zone_and_household_without_saving(kitchen):
    c, svc, pid, zid = kitchen
    c.put(f"/api/projects/{pid}/home/profile", json={"people": "4인 이상", "area_m2": 84})
    before = copy.deepcopy(svc.get_project(pid))
    r = c.post(f"/api/projects/{pid}/assembly/recommendations", json={"scope": "kitchen", "zone_id": zid})
    assert r.status_code == 200, r.text
    result = r.json()
    assert result["planning_context"]["house"]["area_m2"] == 84
    assert result["planning_context"]["kitchen"]["area_m2"] == 56
    assert result["planning_context"]["household"]["minimum_people"] == 4
    assert result["recommendations"] and result["revision"]
    assert svc.get_project(pid) == before


def test_dining_hint_is_not_a_table_placement_and_survives_preview_apply(kitchen):
    c, svc, pid, zid = kitchen
    body = {"scope": "kitchen", "zone_id": zid, "skus": ["G646MEE021", "DUB61TBE", "BEI3HRBLE"],
            "dining_mode": "separate", "dining_seats": 4, "island_shapes": ["rectangle", "waterfall"],
            "display_tall": "prefer", "hood_style": "hidden"}
    r = c.post(f"/api/projects/{pid}/assembly/plans", json=body)
    assert r.status_code == 200, r.text
    assert r.json()["candidates"], r.json()
    islands=[x for x in r.json()["candidates"] if x["layout"]=="island"]
    assert {x["spec"]["island_shape"] for x in islands}=={"rectangle","waterfall"}
    assert len({tuple(x["island"]["actual_size_mm"]) for x in islands})>1
    assert any(x["island"]["actual_size_mm"][0]>=3000 for x in islands)
    candidate = next(x for x in r.json()["candidates"] if x["layout"] == "island")
    assert candidate["dining_reservation"]["mode"] == "separate"
    payload = {"spec": candidate["spec"], "apps": candidate["apps"]}
    preview = c.post(f"/api/projects/{pid}/assembly/candidates/preview", json=payload)
    assert preview.status_code == 200 and preview.json()["ok"], preview.text
    scene = preview.json()["scene_state"]
    assert scene["kitchen_assembly"]["dining_reservation"] == candidate["dining_reservation"]
    assert scene["kitchen_assembly"]["plan_options"]["island_shapes"] == body["island_shapes"]
    assert not any(x.get("sku") in {"decor:table", "decor:chair"} for x in scene["placements"])
    applied = c.post(f"/api/projects/{pid}/assembly/candidates/apply", json=payload)
    assert applied.status_code == 200 and applied.json()["assembly_result"]["ok"], applied.text
    assert svc.get_project(pid)["scene_state"]["kitchen_assembly"]["dining_reservation"] == scene["kitchen_assembly"]["dining_reservation"]


def test_search_options_survive_candidate_validation_without_replacing_actual_shape():
    options={"island_shapes":["rectangle","waterfall"],"dining_mode":"separate","dining_seats":4,
             "display_tall":"prefer","hood_style":"hidden","island_functions":["storage"],"island_seating":0}
    spec=main.CandSpecIn.model_validate({"layout":"island","walls":[{"wall_id":"w1","roles":["sink"]}],
        "island_shape":"waterfall","island_variant":"generous","island_size_mm":[3600,1200],"planning_options":options})
    assert spec.model_dump(exclude_none=True)["planning_options"]==options
    assert spec.island_shape=="waterfall"


def test_changed_family_invalidates_preview_instead_of_reusing_dining_assumptions(kitchen):
    c, svc, pid, zid = kitchen
    r = c.post(f"/api/projects/{pid}/assembly/plans", json={"scope": "kitchen", "zone_id": zid,
        "skus": ["G646MEE021"], "dining_mode": "separate", "dining_seats": 2})
    assert r.status_code == 200, r.text
    candidate = r.json()["candidates"][0]
    c.put(f"/api/projects/{pid}/home/profile", json={"people": "4인 이상", "area_m2": 84})
    before = copy.deepcopy(svc.get_project(pid)["scene_state"])
    for action in ("preview", "apply"):
        r = c.post(f"/api/projects/{pid}/assembly/candidates/{action}", json={"spec": candidate["spec"], "apps": candidate["apps"]})
        assert r.status_code == 200 and not r.json()["ok"], r.text
        assert any(x["code"] == "planning_stale" for x in r.json()["issues"])
        assert svc.get_project(pid)["scene_state"] == before


def test_island_dining_keeps_requested_seats_without_separate_table(kitchen):
    c, svc, pid, zid = kitchen
    r = c.post(f"/api/projects/{pid}/assembly/plans", json={"scope":"kitchen", "zone_id":zid,
        "skus":["G646MEE021"],"island_functions":["storage"],"island_shapes":["dining_recess"],
        "dining_mode":"island","dining_seats":3})
    assert r.status_code == 200 and r.json()["candidates"], r.text
    candidate = r.json()["candidates"][0]
    assert candidate["island"]["seating"] == 3
    assert candidate["dining_reservation"]["mode"] == "island"
    assert not candidate["dining_reservation"]["table_polygon_m"]
    assert candidate["spec"]["island_shape"] == "dining_recess"
    result = c.post(f"/api/projects/{pid}/assembly/candidates/preview",json={"spec":candidate["spec"],"apps":candidate["apps"]})
    assert result.status_code==200 and result.json()["ok"],result.text


def test_shaped_cooking_island_cannot_override_impossible_required_hood(kitchen):
    c, svc, pid, zid = kitchen
    c.patch(f"/api/projects/{pid}/assembly/context",json={"site_checks":{"hood_support":{"state":"bad","origin":"measured"}}})
    r = c.post(f"/api/projects/{pid}/assembly/plans",json={"scope":"kitchen","zone_id":zid,
        "skus":["G646MEE021","BEI3HRBLE"],"island_functions":["cooktop","mixed"],
        "island_shapes":["waterfall"],"dining_mode":"none"})
    assert r.status_code==200,r.text
    assert all(x["spec"].get("island_function") not in {"cooktop","mixed"} for x in r.json()["candidates"])
    assert any(x["assessment"]["installation"]["status"]=="blocked" for x in r.json()["rejected"])
    assert any(x["layout"]=="straight" for x in r.json()["candidates"])


def test_table_hint_is_server_recomputed_and_forged_hint_cannot_apply(kitchen):
    c,svc,pid,zid=kitchen
    r=c.post(f"/api/projects/{pid}/assembly/plans",json={"scope":"kitchen","zone_id":zid,"skus":["G646MEE021"],
        "dining_mode":"separate","dining_seats":2,"island_shapes":[]})
    assert r.status_code==200 and r.json()["candidates"],r.text
    candidate=r.json()["candidates"][0]
    spec={**candidate["spec"],"dining_hint_id":"fabricated"}
    before=copy.deepcopy(svc.get_project(pid)["scene_state"])
    out=c.post(f"/api/projects/{pid}/assembly/candidates/apply",json={"spec":spec,"apps":candidate["apps"]})
    assert out.status_code==200 and not out.json()["ok"],out.text
    assert out.json()["issues"][0]["code"]=="dining_space"
    assert svc.get_project(pid)["scene_state"]==before


def test_plans_preview_and_apply_never_recommend_a_table_through_real_walls(kitchen):
    from core.kitchen_dining import overlap
    c,svc,pid,zid=kitchen
    raw=svc.get_room(pid).model_dump()
    raw["walls"].append({"wall_id":"partition","start":[.65,1.5],"end":[.65,7],"thickness_m":.4,
                          "scanned":{"length_m":5.5,"height_m":2.4}})
    svc._save_room(pid,Room.model_validate(raw))
    wall=[[.45,1.5],[.85,1.5],[.85,7],[.45,7]]
    result=c.post(f"/api/projects/{pid}/assembly/plans",json={"scope":"kitchen","zone_id":zid,
        "skus":["G646MEE021"],"island_shapes":[],"dining_mode":"separate","dining_seats":4})
    assert result.status_code==200 and result.json()["candidates"],result.text
    for candidate in result.json()["candidates"]:
        hint=candidate["dining_reservation"]
        assert all(not overlap(poly,wall) for poly in [hint["table_polygon_m"],*hint["clearance_polygons_m"]])
    candidate=result.json()["candidates"][0]
    payload={"spec":candidate["spec"],"apps":candidate["apps"]}
    preview=c.post(f"/api/projects/{pid}/assembly/candidates/preview",json=payload).json()
    assert preview["ok"],preview
    expected=preview["scene_state"]["kitchen_assembly"]["dining_reservation"]
    applied=c.post(f"/api/projects/{pid}/assembly/candidates/apply",json=payload)
    assert applied.status_code==200 and applied.json()["assembly_result"]["ok"],applied.text
    assert svc.get_project(pid)["scene_state"]["kitchen_assembly"]["dining_reservation"]==expected


def test_old_table_hint_is_rechecked_against_current_walls_before_preview_or_apply(kitchen):
    c,svc,pid,zid=kitchen
    result=c.post(f"/api/projects/{pid}/assembly/plans",json={"scope":"kitchen","zone_id":zid,
        "skus":["G646MEE021"],"island_shapes":[],"dining_mode":"separate","dining_seats":4}).json()
    candidate=result["candidates"][0]
    raw=svc.get_room(pid).model_dump()
    table=candidate["dining_reservation"]["table_polygon_m"]
    x,z=[sum(p[i] for p in table)/len(table) for i in (0,1)]
    raw["walls"].append({"wall_id":"new-pier","start":[x-.1,z],"end":[x+.1,z],"thickness_m":.1,
        "scanned":{"length_m":.2,"height_m":2.4}})
    svc._save_room(pid,Room.model_validate(raw))
    # Even a legacy request without a revision must recheck the hint's geometry.
    spec={k:v for k,v in candidate["spec"].items() if k!="conditions_revision"}
    before=copy.deepcopy(svc.get_project(pid)["scene_state"])
    for action in ("preview","apply"):
        out=c.post(f"/api/projects/{pid}/assembly/candidates/{action}",json={"spec":spec,"apps":candidate["apps"]})
        assert out.status_code==200 and not out.json()["ok"],out.text
        assert any(issue["code"]=="dining_space" for issue in out.json()["issues"])
        assert svc.get_project(pid)["scene_state"]==before


def test_wall_redesign_preserves_existing_dining_reservation_in_preview_and_apply(kitchen):
    c,svc,pid,zid=kitchen
    url=f"/api/projects/{pid}/assembly"
    generated=c.post(url+"/plans",json={"scope":"kitchen","zone_id":zid,"skus":["G646MEE021"],
        "island_shapes":[],"dining_mode":"separate","dining_seats":2}).json()
    first=generated["candidates"][0]
    applied=c.post(url+"/candidates/apply",json={"spec":first["spec"],"apps":first["apps"]})
    assert applied.status_code==200 and applied.json()["assembly_result"]["ok"],applied.text
    reserved=copy.deepcopy(svc.get_project(pid)["scene_state"]["kitchen_assembly"]["dining_reservation"])
    result=c.post(url+"/plans",json={"scope":"wall","wall_id":"w1","skus":["G646MEE021"]})
    assert result.status_code==200 and result.json()["candidates"],result.text
    chosen=result.json()["candidates"][0]
    payload={"spec":chosen["spec"],"apps":chosen["apps"]}
    preview=c.post(url+"/candidates/preview",json=payload).json()
    assert preview["ok"] and preview["scene_state"]["kitchen_assembly"].get("dining_reservation")==reserved
    applied=c.post(url+"/candidates/apply",json=payload)
    assert applied.status_code==200 and applied.json()["assembly_result"]["ok"],applied.text
    assert svc.get_project(pid)["scene_state"]["kitchen_assembly"]["dining_reservation"]==reserved


def test_wall_redesign_cannot_silently_build_through_existing_dining_space(kitchen):
    c,svc,pid,zid=kitchen
    project=svc.get_project(pid)
    from recommender.assembly import new_assembly
    project["scene_state"]["kitchen_assembly"]={**new_assembly("existing"),"dining_reservation":{
        "mode":"separate","table_polygon_m":[[0,0],[8,0],[8,1],[0,1]],
        "clearance_polygons_m":[[[0,0],[8,0],[8,2],[0,2]]],"seats":4,"source":"planning_default","confirmed":False}}
    svc._save_project(project)
    result=c.post(f"/api/projects/{pid}/assembly/plans",json={"scope":"wall","wall_id":"w1","skus":["G646MEE021"]})
    assert result.status_code==200,result.text
    assert not result.json()["candidates"]
    assert "식탁" in result.json()["note"]


def test_explicit_storage_wall_never_repeats_appliances_from_another_wall(kitchen):
    c,svc,pid,zid=kitchen
    apps,_=svc._plan_apps(["G646MEE021","DUB61TBE"])
    ctx,_=svc._asm_ctx(svc.get_room(pid),svc.get_project(pid),"w1",apps,None,set(),spec={"roles":[]})
    assert ctx["tall"]==[] and ctx["base"]=={}
    legacy,_=svc._asm_ctx(svc.get_room(pid),svc.get_project(pid),"w1",apps,None,set())
    assert legacy["tall"] and legacy["base"]


def test_l_u_galley_storage_walls_work_without_selecting_a_cooktop(kitchen):
    from collections import Counter
    c,svc,pid,zid=kitchen
    raw=svc.get_room(pid).model_dump()
    points=[([8,0],[8,7]),([8,7],[0,7]),([0,7],[0,0])]
    raw["walls"] += [{"wall_id":f"w{i+2}","start":a,"end":b,"thickness_m":.1,
        "scanned":{"length_m":8,"height_m":2.4}} for i,(a,b) in enumerate(points)]
    svc._save_room(pid,Room.model_validate(raw))
    r=c.post(f"/api/projects/{pid}/assembly/plans",json={"scope":"kitchen","zone_id":zid,
        "skus":["G646MEE021","DUB61TBE"],"island_shapes":[],"dining_mode":"none"})
    assert r.status_code==200,r.text
    assert {x["layout"] for x in r.json()["candidates"]}>={"straight","l","u","galley"}
    candidate=next(x for x in r.json()["candidates"] if x["layout"]=="u")
    preview=c.post(f"/api/projects/{pid}/assembly/candidates/preview",json={"spec":candidate["spec"],"apps":candidate["apps"]})
    assert preview.status_code==200 and preview.json()["ok"],preview.text
    actual=Counter(p["sku"] for p in preview.json()["scene_state"]["placements"] if not p.get("cab"))
    assert actual==Counter({"G646MEE021":1,"DUB61TBE":1})
