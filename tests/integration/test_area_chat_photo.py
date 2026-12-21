"""Area chat photographs use the selected draft and existing preview endpoints."""
from collections import Counter

import pytest

from recommender.style_ref import ReferenceAnalysis
from .test_design_profile_apply import env, geometry
from .test_kitchen_design_contract import COOK, DW, FRIDGE, kitchen, zone

IMAGE = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+XnXcAAAAASUVORK5CYII="
SKUS = [FRIDGE, DW, COOK]


@pytest.fixture
def vision(monkeypatch):
    calls = []
    def analyze(data, mime, ref_id, *, request=None):
        calls.append((data, mime))
        return ReferenceAnalysis.model_validate({
            "referenceId": ref_id, "title": "오크 장과 석재 상판",
            "layoutPreferences": {"primary": "island"},
            "functionalZonePreferences": {"island_role": "prep"},
            "materialPreferences": {"lower": "#b68b63", "lower_kind": "wood", "counter": "#dddddd",
                                    "counter_kind": "stone", "floor": "#a78e70"},
            "confidence": .9,
        })
    monkeypatch.setattr("core.ai_reference.analyze", analyze)
    monkeypatch.setattr("core.ai_reference.analyze_pins", analyze)
    return calls


def assist(client, pid, zid, prompt, **draft):
    r = client.post(f"/api/projects/{pid}/assist", json={
        "prompt": prompt, "image": IMAGE,
        "design": {"area_first": True, "scope": "kitchen", "zone_id": zid, "skus": SKUS, **draft},
    })
    assert r.status_code == 200, r.text
    return r.json()


def test_photo_cabinet_only_never_generates_a_layout_even_with_appliances_picked(kitchen, vision):
    c, svc, pid = kitchen
    zid = zone(c, pid, [[0, 0], [6, 0], [6, 4.5], [0, 4.5]])
    before = svc.get_project(pid)
    turn = assist(c, pid, zid, "상부장과 하부장, 아일랜드는 위치랑 치수를 그대로 두고 도어와 상판, 측판의 색이랑 재질만 입혀줘.")
    assert (turn["status"], turn["preview"], turn["area_action"]) == ("ready", "finishes", "cabinet_finishes")
    res = c.post(f"/api/projects/{pid}/design/area/preview", json={
        "zone_id": zid, "action": turn["area_action"], "photo_materials": turn["reference"]["materialPreferences"],
    })
    assert res.status_code == 200, res.text
    preview = res.json()
    assert preview["ok"] and not preview["can_apply"]
    assert any("하부장" in text for text in preview["notes"])
    assert preview["scene_state"] == before["scene_state"]
    assert svc.get_project(pid) == before


def test_same_photo_on_empty_draft_uses_layout_or_only_materials(kitchen, vision):
    c, svc, pid = kitchen
    zid = zone(c, pid, [[0, 0], [6, 0], [6, 4.5], [0, 4.5]])
    before = svc.get_project(pid)
    plan_body = {"scope": "kitchen", "zone_id": zid, "skus": SKUS, "reuse_ids": [],
                 "construction": "keep", "dining_mode": "none", "dining_required": False}
    plain = c.post(f"/api/projects/{pid}/assembly/plans", json=plan_body).json()["candidates"]
    for prompt, mode in (("내가 고른 가전으로 사진처럼 배치해 줘", "layout"),
                         ("사진처럼 배치해도 색만, 배치는 그대로", "finish")):
        turn = assist(c, pid, zid, prompt)
        assert turn["type"] == "design_photo" and turn["status"] == "ready"
        assert (turn["zone_id"], turn["mode"], turn["preview"]) == (zid, mode, "plans")
        response = c.post(f"/api/projects/{pid}/assembly/plans", json={
            **plan_body, "photo_mode": mode, "reference_analysis": turn["reference"],
        })
        assert response.status_code == 200, response.text
        plans = response.json()["candidates"]
        assert plans, response.json().get("note")
        for candidate in plans:
            assert Counter(s for _, s in svc._app_skus(candidate["apps"])) == Counter(SKUS)
            assert candidate["spec"]["zone_id"] == zid
            if mode == "finish":
                assert "reference_id" not in candidate["spec"]
        if mode == "finish":
            # The same engine, ordering and cabinet choices, with only materials added.
            def layout(rows):
                return [(r["layout"], r["spec"]["walls"], r["spec"].get("composition")) for r in rows]
            assert layout(plans) == layout(plain)
        candidate = plans[0]
        preview = c.post(f"/api/projects/{pid}/assembly/candidates/preview", json={
            "spec": candidate["spec"], "apps": candidate["apps"],
        })
        assert preview.status_code == 200 and preview.json()["ok"], preview.text
        assert Counter(p["sku"] for p in preview.json()["scene_state"]["placements"] if not p.get("cab")) == Counter(SKUS)
        assert svc.get_project(pid) == before
    assert len(vision) == 2 and vision[0] == vision[1]


def test_finish_photo_in_applied_kitchen_preserves_every_position(env, vision):
    svc, c, pid, zid, outside = env
    before = svc.get_project(pid)
    from core.reference_interior import _floor
    asm = before["scene_state"]["kitchen_assembly"]
    old_floor = _floor([[0, 0], [1, 0], [1, 1], [0, 1]], "tile", "#113377")
    other_floor = _floor([[4, 4.1], [5, 4.1], [5, 4.8], [4, 4.8]], "tile", "#881133")
    asm["reference_designs"] = {"zone:" + zid: {"zone_id": zid, "parts": old_floor},
                                "zone:other": {"zone_id": "other", "parts": other_floor}}
    asm["reference_design"] = {"zone_id": zid, "parts": [*old_floor, *other_floor]}
    svc._save_project(before)
    before = svc.get_project(pid)
    turn = assist(c, pid, zid, "사진 같은 분위기로 바꿔 줘")
    assert (turn["zone_id"], turn["mode"], turn["preview"]) == (zid, "finish", "finishes")
    both = assist(c, pid, zid, "사진 같은 분위기로 하고 배치도 바꿔 줘")
    assert (both["mode"], both["preview"]) == ("layout", "plans")
    body = {"action": "finishes", "zone_id": zid, "photo_materials": turn["reference"]["materialPreferences"]}
    preview = c.post(f"/api/projects/{pid}/design/area/preview", json=body)
    assert preview.status_code == 200 and preview.json()["ok"], preview.text
    state = preview.json()["scene_state"]
    assert geometry({"scene_state": state}) == geometry(before)
    assert state["placements"] != before["scene_state"]["placements"]
    assert state["room_floors"][zid]
    assert state["kitchen_assembly"]["reference_design"]["parts"] == other_floor
    assert next(x for x in state["placements"] if x["placement_id"] == outside) == next(
        x for x in before["scene_state"]["placements"] if x["placement_id"] == outside)
    assert svc.get_project(pid) == before
    apply = c.post(f"/api/projects/{pid}/design/area/apply",
                   json={**body, "expected_fingerprint": preview.json()["fingerprint"]})
    assert apply.status_code == 200, apply.text
    saved = svc.get_project(pid)["scene_state"]
    assert {k: v for k, v in saved.items() if k != "asm_history"} == {k: v for k, v in state.items() if k != "asm_history"}
    undone = c.post(f"/api/projects/{pid}/assembly/undo")
    assert undone.status_code == 200, undone.text
    restored = svc.get_project(pid)["scene_state"]
    assert restored["placements"] == before["scene_state"]["placements"]
    assert restored.get("room_floors") == before["scene_state"].get("room_floors")


def test_photo_arrangement_gives_way_to_complete_valid_appliance_plan(kitchen, vision, monkeypatch):
    c, svc, pid = kitchen
    zid = zone(c, pid, [[0, 0], [6, 0], [6, 4.5], [0, 4.5]])
    turn = assist(c, pid, zid, "사진처럼 배치해 줘")
    check = svc._plan_try

    def layout_does_not_fit(room, p, recipe, apps, rejected=None):
        if recipe.get("reference"):
            return None, "사진의 장 구성과 개폐 공간이 겹쳐요"
        return check(room, p, recipe, apps, rejected)
    monkeypatch.setattr(svc, "_plan_try", layout_does_not_fit)
    response = c.post(f"/api/projects/{pid}/assembly/plans", json={
        "scope": "kitchen", "zone_id": zid, "skus": SKUS, "reuse_ids": [],
        "construction": "keep", "dining_mode": "none", "photo_mode": "layout", "reference_analysis": turn["reference"],
    })
    assert response.status_code == 200, response.text
    candidate = response.json()["candidates"][0]
    assert candidate["spec"]["appliance_first"] and candidate["spec"]["photo_materials"]["lower"] == "#b68b63"
    assert Counter(s for _, s in svc._app_skus(candidate["apps"])) == Counter(SKUS)
    assert any("아일랜드" in text and "생략" in text for text in candidate["notes"])


def test_waits_for_zone_and_keeps_draft_on_unreadable_photo(kitchen, vision, monkeypatch):
    c, svc, pid = kitchen
    zid = zone(c, pid, [[0, 0], [6, 0], [6, 4.5], [0, 4.5]])
    before = svc.get_project(pid)
    assert assist(c, pid, None, "사진처럼")["status"] == "needs_zone"
    assert not vision
    monkeypatch.setattr(svc, "_read_photo", lambda _photo, **_opts: None)
    assert assist(c, pid, zid, "사진처럼")["status"] == "unreadable"
    assert svc.get_project(pid) == before


def test_photo_finishes_in_existing_appliance_scene_uses_the_current_arrangement(kitchen, monkeypatch):
    client, service, pid = kitchen
    zid = zone(client, pid, [[0, 0], [6, 0], [6, 4.5], [0, 4.5]])
    service.place_at(pid, FRIDGE, [2.2, 1.2], snap=False, slot=False)
    before = service.get_project(pid)
    heard = []
    def read_photo(photo, *, prompt=None, pins=False):
        heard.append((prompt, pins))
        return {"referenceId": "test", "title": "색만", "materialPreferences": {"floor": "#b68b63"}}
    monkeypatch.setattr(service, "_read_photo", read_photo)
    text = "이 사진 느낌으로 하되 배치는 그대로 두고 싶어요."
    turn = assist(client, pid, zid, text)
    assert (turn["mode"], turn["preview"]) == ("finish", "finishes")
    assert heard == [(text, True)]
    response = client.post(f"/api/projects/{pid}/design/area/preview", json={
        "action": "finishes", "zone_id": zid, "photo_materials": turn["reference"]["materialPreferences"],
    })
    assert response.status_code == 200 and response.json()["ok"], response.text
    assert geometry(response.json()) == geometry(before)
    assert response.json()["scene_state"]["room_floors"][zid]
    assert service.get_project(pid) == before


def test_photo_layout_reuses_appliances_attached_to_a_retained_wall_run(kitchen, vision):
    client, service, pid = kitchen
    zid = zone(client, pid, [[0, 0], [6, 0], [6, 4.5], [0, 4.5]])
    apps = {"fridges": [{"sku": FRIDGE}], "dishwasher": {"sku": DW}, "cooktop": {"sku": COOK}}
    assert service.assembly_autofill(pid, {"wall_id": "w1", "apps": apps}, True)["assembly_result"]["ok"]
    before = service.get_project(pid)
    old_units = {p["placement_id"]: p for p in before["scene_state"]["placements"] if p.get("in_cab")}
    old_cabinets = {p["placement_id"] for p in before["scene_state"]["placements"] if p.get("cab")}
    old_run = before["scene_state"]["kitchen_assembly"]["runs"][0]["run_id"]
    turn = assist(client, pid, zid, "이 사진처럼 기존에 고른 가전을 옮겨 줘", skus=[])
    response = client.post(f"/api/projects/{pid}/assembly/plans", json={
        "scope": "kitchen", "zone_id": zid, "furniture_review": True, "dining_mode": "none",
        "skus": SKUS, "construction": "keep", "photo_mode": "layout", "reference_analysis": turn["reference"],
        "kitchen_check": {"new_skus": [], "answers": {}, "existing": {
            ident: {"sku": item["sku"], "mode": "move"} for ident, item in old_units.items()
        }},
    })
    assert response.status_code == 200 and response.json()["candidates"], response.text
    candidate = response.json()["candidates"][0]
    result = client.post(f"/api/projects/{pid}/assembly/candidates/preview", json={
        "spec": candidate["spec"], "apps": candidate["apps"],
    }).json()
    assert result["ok"], result
    scene = result["scene_state"]
    units = {p["placement_id"]: p for p in scene["placements"] if not p.get("cab")}
    assert Counter(item["sku"] for item in units.values()) == Counter(SKUS)
    assert set(units) == set(old_units)
    assert all(item["in_cab"] != old_units[ident]["in_cab"] for ident, item in units.items())
    assert old_cabinets.issubset({p["placement_id"] for p in scene["placements"] if p.get("cab")})
    assert not any(slot.get("sku") for run in scene["kitchen_assembly"]["runs"]
                   if run["run_id"] == old_run for slot in run["slots"])
    assert service.get_project(pid) == before


def test_exact_draft_candidate_accepts_new_photo_surfaces_without_reflow(kitchen):
    client, service, pid = kitchen
    zid = zone(client, pid, [[0, 0], [6, 0], [6, 4.5], [0, 4.5]])
    before = service.get_project(pid)
    response = client.post(f"/api/projects/{pid}/assembly/plans", json={
        "scope": "kitchen", "zone_id": zid, "skus": SKUS, "reuse_ids": [],
        "construction": "keep", "dining_mode": "none",
    })
    assert response.status_code == 200 and response.json()["candidates"], response.text
    candidate = response.json()["candidates"][0]
    route = f"/api/projects/{pid}/assembly/candidates/preview"
    original = client.post(route, json={"spec": candidate["spec"], "apps": candidate["apps"]}).json()
    recolored = client.post(route, json={"spec": {
        **candidate["spec"], "photo_materials": {"lower": "#cdae84", "lower_kind": "wood",
        "counter": "#d5cfc5", "counter_kind": "stone", "side": "#d5cfc5", "side_kind": "stone",
        "wall": "#d8d1cb", "floor": "#866143"},
        "photo_floor_kind": "wood",
    }, "apps": candidate["apps"]}).json()
    assert original["ok"] and recolored["ok"], recolored
    assert geometry(recolored) == geometry(original)
    assert any(p.get("cab", {}).get("finish", {}).get("side") == "stone_lightgreige"
               for p in recolored["scene_state"]["placements"])
    assert recolored["scene_state"]["room_finishes"][zid]
    assert recolored["scene_state"]["room_floors"][zid]
    assert service.get_project(pid) == before
