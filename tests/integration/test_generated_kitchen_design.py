"""Generated design survives chat, candidate, preview and apply without a theme profile."""
from collections import Counter
import copy
from tests.integration.test_kitchen_design_contract import kitchen, zone, request
from tests.unit.test_generated_kitchen_design import design


def test_chat_generated_design_without_profile_or_reference_photos_round_trips(kitchen, monkeypatch):
    from core import ai_kitchen_vision as vision
    client, service, pid=kitchen
    zid=zone(client,pid,[[0,0],[6,0],[6,4.5],[0,4.5]])
    skus=["G646GBB341","BEI3ANBLE","DEE6BGE"]
    original=copy.deepcopy(service.get_project(pid))
    desired=design()
    desired["lighting"]["under_cabinet"]=True
    def model(schema,system,context,images):
        if schema is vision.IntentAnswer:
            assert "generated_design에" not in system
            assert "새 주방 설계 단계" in system
            return schema(design_intent="layout")
        if schema is vision.FinishAnswer:
            assert context["generate_design"] is True
            assert "profiles" not in context
            return schema(profile_id=None,words=["유럽풍","올리브"],summary="새 셰이커 조합",generated_design=desired)
        assert context["generated_design"]["groups"]["lower"]["finish_tints"]["front"]["hex"]=="#637653"
        return schema.model_validate({"proposals":[{"layout":"straight","profile_id":None,
            "walls":[{"wall_id":"w1","roles":["tall","sink","dishwasher","cooktop"],"inset_start_mm":250,"inset_end_mm":250}]}]})
    monkeypatch.setattr(vision,"complete",model)
    style=client.post(f"/api/projects/{pid}/assembly/ai-style",json={"zone_id":zid,"prompt":"유럽풍 올리브 주방으로","generate_design":True})
    assert style.status_code==200,style.text
    style=style.json()
    assert style["status"]=="ready" and not style.get("profile_id")
    out=request(client,pid,scope="kitchen",zone_id=zid,skus=skus,construction="utilities",furniture_review=True,
                ai_kitchen={"generated_design":style["generated_design"],"prompt":"유럽풍 올리브 주방으로"})
    assert out["candidates"],out
    candidate=out["candidates"][0]
    assert candidate["spec"]["generated_design"]["label"]==design()["label"]
    preview_response=client.post(f"/api/projects/{pid}/assembly/candidates/preview",json={"spec":candidate["spec"],"apps":candidate["apps"]})
    assert preview_response.status_code==200,preview_response.text
    preview=preview_response.json()
    assert preview["ok"],preview
    scene=preview["scene_state"]
    assert Counter(p["sku"] for p in scene["placements"] if p["sku"] in skus)==Counter(skus)
    cabs=[p["cab"] for p in scene["placements"] if p.get("cab")]
    assert any(c["parts"].get("door_profile")=="shaker" and c["finish"]["handle"]=="brass" for c in cabs)
    assert any(c.get("finish_tints",{}).get("front",{}).get("hex")=="#637653" for c in cabs)
    assert service.get_project(pid)==original

    lights=scene.get("ceiling_lights") or []
    assert lights, candidate
    assert all(light["installation_verified"] is False for light in lights)
    assert candidate["generated_design_report"]["checks"]
    expected_checks = [{"code": check["code"], "label": check["label"], "status": "check"}
                       for check in candidate["generated_design_report"]["checks"]]
    assert preview["installation"]["status"] == "check"
    assert all(check in preview["installation"]["checks"] for check in expected_checks)
    body={"spec":candidate["spec"],"apps":candidate["apps"]}
    applied=client.post(f"/api/projects/{pid}/assembly/candidates/apply",json=body)
    assert applied.status_code==200,applied.text
    assert applied.json().get("assembly_result",{}).get("ok"),applied.json()
    assert applied.json()["assembly_result"]["installation"]["status"] == "check"
    assert all(check in applied.json()["assembly_result"]["installation"]["checks"] for check in expected_checks)
    saved=service.get_project(pid)
    ids={p["placement_id"] for p in saved["scene_state"]["placements"]}
    assert all(light["support_id"] in ids for light in saved["scene_state"]["ceiling_lights"])
    changed=copy.deepcopy(desired)
    changed["groups"]["lower"]["finish_tints"]["front"]["hex"]="#35482A"
    changed["groups"]["lower"]["parts"]["door_profile"]="flat"
    changed["lighting"]["under_cabinet"]=False
    finish_request={"zone_id":zid,"action":"finishes","generated_design":changed}
    finish=client.post(f"/api/projects/{pid}/design/area/preview",json=finish_request)
    assert finish.status_code==200,finish.text
    finish=finish.json()
    assert finish["ok"],finish
    assert not finish["scene_state"].get("ceiling_lights")
    before={p["placement_id"]:(p["sku"],p["center_xz"],p["size_m"]) for p in saved["scene_state"]["placements"]}
    after={p["placement_id"]:(p["sku"],p["center_xz"],p["size_m"]) for p in finish["scene_state"]["placements"]}
    assert before==after
    assert service.get_project(pid)==saved
    commit=client.post(f"/api/projects/{pid}/design/area/apply",json={**finish_request,"expected_fingerprint":finish["fingerprint"]})
    assert commit.status_code==200,commit.text
    assert not service.get_project(pid)["scene_state"].get("ceiling_lights")
    service.assembly_undo(pid)
    restored=service.get_project(pid)["scene_state"]
    assert restored["ceiling_lights"]==saved["scene_state"]["ceiling_lights"]


def test_generated_kitchen_without_new_appliances_keeps_the_selection_empty(kitchen, monkeypatch):
    from core import ai_kitchen_vision as vision
    client,service,pid=kitchen
    zid=zone(client,pid,[[0,0],[6,0],[6,4.5],[0,4.5]])
    def model(schema,system,context,images):
        assert context["required_roles"]==["sink"]
        return schema.model_validate({"proposals":[{"layout":"straight","walls":[{"wall_id":"w1","roles":["sink"],"inset_start_mm":250,"inset_end_mm":250}]}]})
    monkeypatch.setattr(vision,"complete",model)
    out=request(client,pid,scope="kitchen",zone_id=zid,skus=[],construction="utilities",furniture_review=True,ai_kitchen={"generated_design":design()})
    assert out["candidates"],out
    candidate=out["candidates"][0]
    assert candidate["spec"]["requested_skus"]==[]
    scene=client.post(f"/api/projects/{pid}/assembly/candidates/preview",json={"spec":candidate["spec"],"apps":candidate["apps"]}).json()
    assert scene["ok"],scene
    assert all(p["sku"].startswith("decor:") for p in scene["scene_state"]["placements"])


def test_generated_style_repairs_invalid_parts_without_falling_back_to_a_theme(kitchen,monkeypatch):
    from core import ai_kitchen_vision as vision
    client,service,pid=kitchen
    zid=zone(client,pid,[[0,0],[6,0],[6,4.5],[0,4.5]])
    attempts=[]
    def model(schema,system,context,images):
        if schema is vision.IntentAnswer:return schema(design_intent="layout")
        attempts.append(copy.deepcopy(context))
        raw=design()
        if len(attempts)==1:raw["groups"]["lower"]["finish"]["front"]="invented_material"
        else:assert context["validation_feedback"]
        return schema(profile_id="dp_k05",words=["유럽풍"],summary="직접 구성",generated_design=raw)
    monkeypatch.setattr(vision,"complete",model)
    before=copy.deepcopy(service.get_project(pid))
    result=client.post(f"/api/projects/{pid}/assembly/ai-style",json={"zone_id":zid,"prompt":"유럽풍","generate_design":True}).json()
    assert result["status"]=="ready",result
    assert result["profile_id"] is None and result["generated_design"]["label"]==design()["label"]
    assert len(attempts)==2 and all("profiles" not in row for row in attempts)
    assert service.get_project(pid)==before
