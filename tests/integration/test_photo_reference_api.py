"""사진 선호를 실제 선택 영역·가전·생성 가구에 연결하는 API 계약."""
from collections import Counter
import copy

import pytest

from recommender import style_ref
from recommender.kitchen_composition import from_reference
from .test_kitchen_design_contract import kitchen, zone, FRIDGE, KIMCHI, DW, COOK

RID = "ref_softwhite_display"


def post_plans(c, pid, **body):
    result = c.post(f"/api/projects/{pid}/assembly/plans", json=body)
    assert result.status_code == 200, result.text
    return result.json()


def test_reference_list_exposes_photo_details_and_design_evidence(kitchen):
    c, _svc, _pid = kitchen
    refs = {r["id"]: r for r in c.get("/api/references").json()["references"]}
    ref = refs[RID]
    assert ref["image"] == f"/img/kitchen-references/{RID}.png"
    assert ref["details"]["upper_niche"] is True
    assert ref["summary"] and ref["evidence"]


def test_photo_plan_preserves_selected_region_models_quantity_and_range(kitchen):
    c, svc, pid = kitchen
    selected = [FRIDGE, FRIDGE, DW]
    zid = zone(c, pid, [[0, 0], [6, 0], [6, 4.5], [0, 4.5]])
    zone(c, pid, [[0, 0], [1, 0], [1, 1], [0, 1]])
    result = post_plans(c, pid, scope="kitchen", zone_id=zid, skus=selected, reference_id=RID, island_functions=[])
    assert result["candidates"], result
    ref = svc._ref(RID, None)
    for candidate in result["candidates"]:
        spec = candidate["spec"]
        assert spec["zone_id"] == zid and spec["area"] == [[[0, 0], [6, 0], [6, 4.5], [0, 4.5]]]
        assert spec["reference_id"] == RID
        assert spec["reference_revision"] == style_ref.fingerprint(ref)
        assert spec["composition"] == from_reference(ref)
        assert Counter(s for _, s in svc._app_skus(candidate["apps"])) == Counter(selected)
        assert candidate["reference"]["id"] == RID and candidate["reference"]["evidence"]
        assert candidate["furniture"] and "reference_result" in candidate
    wall = post_plans(c, pid, scope="wall", wall_id="w1", wall_range_mm=[200, 5800], skus=[FRIDGE], reference_id=RID, clear=[])
    assert wall["candidates"]
    assert all(x["spec"]["wall_range_mm"] == [200, 5800] for x in wall["candidates"])


def test_legacy_reference_explicit_skus_do_not_call_default_or_add_oven(kitchen, monkeypatch):
    c, svc, pid = kitchen
    zid = zone(c, pid, [[0, 0], [6, 0], [6, 4.5], [0, 4.5]])
    def forbidden(*_a, **_kw):
        raise AssertionError("명시 선택에 기본 가전이나 오븐을 추가했어요")
    monkeypatch.setattr(svc, "_asm_default_apps", forbidden)
    monkeypatch.setattr(svc, "_ref_oven", forbidden)
    result = c.post(f"/api/projects/{pid}/assembly/reference/preview", json={"reference_id": RID, "skus": [FRIDGE], "zone_id": zid, "clear": []})
    assert result.status_code == 200, result.text
    out = result.json()
    assert out["ok"], out
    assert [s for _, s in svc._app_skus(out["apps"])] == [FRIDGE]
    assert not any(x.get("category") in ("oven", "microwave") for x in out["scene_state"]["placements"])


def test_legacy_reference_reports_unsupported_selection_without_substitution(kitchen):
    c, _svc, pid = kitchen
    zid = zone(c, pid, [[0, 0], [6, 0], [6, 4.5], [0, 4.5]])
    out = c.post(f"/api/projects/{pid}/assembly/reference/preview", json={"reference_id": RID, "skus": [FRIDGE, "not-a-model"], "zone_id": zid})
    assert out.status_code == 200, out.text
    assert out.json()["ok"] is False
    assert out.json()["not_placed"][0]["sku"] == "not-a-model"


def test_photo_candidates_reject_changed_reference_recipe(kitchen, monkeypatch):
    c, svc, pid = kitchen
    result = post_plans(c, pid, scope="wall", wall_id="w1", skus=[FRIDGE], reference_id=RID)
    candidate = result["candidates"][0]
    original = svc._ref
    def changed(ref_id, analysis):
        return original(ref_id, analysis).model_copy(update={"title": "변경된 사진 해석"})
    monkeypatch.setattr(svc, "_ref", changed)
    before = copy.deepcopy(svc.get_project(pid)["scene_state"])
    for action in ("preview", "apply"):
        out = c.post(f"/api/projects/{pid}/assembly/candidates/{action}", json={"spec": candidate["spec"], "apps": candidate["apps"]})
        assert out.status_code == 200, out.text
        assert out.json()["ok"] is False
        assert out.json()["issues"][0]["code"] == "reference_stale"
    assert svc.get_project(pid)["scene_state"] == before


def test_photo_reference_does_not_approve_known_bad_hood(kitchen):
    c, _svc, pid = kitchen
    zid = zone(c, pid, [[0, 0], [6, 0], [6, 4.5], [0, 4.5]])
    c.patch(f"/api/projects/{pid}/assembly/context", json={"hood_mount": "ceiling", "site_checks": {"hood_support": {"state": "bad", "origin": "measured"}}})
    out = post_plans(c, pid, scope="kitchen", zone_id=zid, skus=[COOK], reference_id="ref_warmivory_u", island_functions=["cooktop"])
    assert not any(x["spec"].get("island_function") == "cooktop" for x in out["candidates"])
    rejected = [x for x in out["rejected"] if x["spec"].get("island_function") == "cooktop"]
    assert rejected and all(x["assessment"]["installation"]["status"] == "blocked" for x in rejected)
    assert all(x["assessment"]["installation"]["status"] != "pass" for x in out["candidates"])


def physical_scene(scene):
    return sorted(({"sku":x.get("sku"),"size":x["size_m"],"center":x["center_xz"],"yaw":x.get("yaw_rad"),
                    "kind":(x.get("cab") or {}).get("kind"),"parts":(x.get("cab") or {}).get("parts"),
                    "finish":(x.get("cab") or {}).get("finish")} for x in scene["placements"]),key=str)


def test_photo_preview_apply_share_real_finishes_parts_and_manifest(kitchen):
    c, svc, pid = kitchen
    plans = post_plans(c,pid,scope="wall",wall_id="w1",skus=[FRIDGE,DW,COOK],reference_id=RID)
    candidate = plans["candidates"][0]
    assert candidate["reference_result"]["applied"]
    assert candidate["composition"][0]["requested"]["upper"] == "niche_mixed"
    niche=next(f for f in candidate['furniture'] if f['style']=='niche')
    assert niche['label']=='하단 오픈 니치 상부장'
    before = copy.deepcopy(svc.get_project(pid)["scene_state"])
    body = {"spec":candidate["spec"],"apps":candidate["apps"]}
    preview = c.post(f"/api/projects/{pid}/assembly/candidates/preview",json=body)
    assert preview.status_code == 200,preview.text
    assert preview.json()["ok"],preview.json()
    assert svc.get_project(pid)["scene_state"] == before
    scene = preview.json()["scene_state"]
    assert all(x["cab"]["finish"]["handle"] == "push" for x in scene["placements"] if x.get("cab"))
    assert scene["kitchen_assembly"]["reference_design"]["reference_id"] == RID
    applied = c.post(f"/api/projects/{pid}/assembly/candidates/apply",json=body)
    assert applied.status_code == 200,applied.text
    assert applied.json().get("ok",True),applied.json()
    actual = svc.get_project(pid)["scene_state"]
    assert physical_scene(actual) == physical_scene(scene)
    assert actual["kitchen_assembly"]["reference_design"] == scene["kitchen_assembly"]["reference_design"]


def test_explicit_empty_selection_never_adds_default_models(kitchen,monkeypatch):
    c,svc,pid = kitchen
    zid = zone(c,pid,[[0,0],[6,0],[6,4.5],[0,4.5]])
    def forbidden(*_a,**_kw):
        raise AssertionError("빈 명시 선택에 가전을 추가했어요")
    monkeypatch.setattr(svc,"_asm_default_apps",forbidden)
    out = c.post(f"/api/projects/{pid}/assembly/reference/preview",json={"reference_id":RID,"zone_id":zid,"skus":[]})
    assert out.status_code == 200,out.text
    assert out.json()["ok"] is False and not out.json().get("apps")


def test_returning_to_basic_candidates_removes_old_photo_parts_in_preview_and_apply(kitchen):
    c,svc,pid=kitchen
    zid=zone(c,pid,[[0,0],[6,0],[6,4.5],[0,4.5]])
    request={'scope':'kitchen','zone_id':zid,'skus':[FRIDGE],'island_functions':[]}
    photo=post_plans(c,pid,**request,reference_id=RID)['candidates'][0]
    applied=c.post(f'/api/projects/{pid}/assembly/candidates/apply',json={'spec':photo['spec'],'apps':photo['apps']})
    assert applied.status_code==200 and applied.json().get('ok',True)
    old=svc.get_project(pid)['scene_state']
    assert old['kitchen_assembly']['reference_design']['parts']
    basic_result=post_plans(c,pid,**request)
    assert basic_result['candidates'],basic_result
    basic=basic_result['candidates'][0]
    body={'spec':basic['spec'],'apps':basic['apps']}
    for action in ('preview','apply'):
        response=c.post(f'/api/projects/{pid}/assembly/candidates/{action}',json=body)
        assert response.status_code==200 and response.json().get('ok',True),response.text
        scene=response.json()['scene_state'] if action=='preview' else svc.get_project(pid)['scene_state']
        assembly=scene['kitchen_assembly']
        assert not assembly.get('reference')
        assert not (assembly.get('reference_design') or {}).get('parts')
