"""Synthetic room only: profile choice is separate from layout and one atomic undo."""
import copy
import math

import pytest
from api import main
from core.service import Service
from fastapi.testclient import TestClient
from recommender import design_profile
from worker.plan_room import PlanRead, PlanWall


@pytest.fixture
def env(tmp_path):
    svc = Service(storage=tmp_path / "st")
    plan = PlanRead(readable=True, scale_from="dimensions", walls=[
        PlanWall(x1=0, y1=0, x2=6000, y2=0, exterior=True),
        PlanWall(x1=6000, y1=0, x2=6000, y2=5000, exterior=True),
        PlanWall(x1=6000, y1=5000, x2=0, y2=5000, exterior=True),
        PlanWall(x1=0, y1=5000, x2=0, y2=0, exterior=True)])
    pid = svc.create_project_from_plan(b"\x89PNG\r\n\x1a\n", "synthetic.png", reader=lambda *a: plan)["project_id"]
    room = svc.get_room(pid)
    zone = svc.create_zone(pid, "kitchen", [[0, 0], [6, 0], [6, 4], [0, 4]])
    result = svc.assembly_autofill(pid, {"wall_id": room.walls[0].wall_id,
        "apps": {"fridges": [{"sku": "G646GBB031"}], "dishwasher": None, "cooktop": None}}, True)
    assert result["assembly_result"]["ok"]
    # An actual island is needed by the white/walnut profile, not a UI-only shape.
    island = svc.add_cabinet(pid, "island_storage", center_xz=[3, 2.2], yaw_rad=0,
        outer_mm={"w": 1800, "h": 900, "d": 800})["placement"]
    outside = svc.add_cabinet(pid, "base", center_xz=[3, 4.55], yaw_rad=0,
        outer_mm={"w": 600, "h": 900, "d": 600})["placement"]
    p = svc.get_project(pid)
    asm = p["scene_state"]["kitchen_assembly"]
    asm.update(zone_id=zone["zone_id"], zone_polygon_m=zone["polygon_m"],
        island={"placement_id": island["placement_id"]})
    # An unrelated assembly member must stay unchanged even when physically outside.
    svc._save_project(p)
    main.app.dependency_overrides[main.get_service] = lambda: svc
    yield svc, TestClient(main.app), pid, zone["zone_id"], outside["placement_id"]
    main.app.dependency_overrides.clear()


def geometry(p):
    return {x["placement_id"]: {k: copy.deepcopy(x.get(k)) for k in
        ("sku", "center_xz", "yaw_rad", "size_m", "in_cab")} | {
            "outer": copy.deepcopy(x.get("cab", {}).get("outer_mm")),
            "parts": copy.deepcopy(x.get("cab", {}).get("parts"))}
        for x in p["scene_state"]["placements"]}


def request(c, pid, zid, **extra):
    return c.post(f"/api/projects/{pid}/assembly/palette", json={
        "profile_id": "dp_white_walnut", "zone_id": zid, **extra})


def test_groups_only_profile_saved_and_one_undo(env):
    svc, c, pid, zid, outside = env
    before = svc.get_project(pid)
    r = request(c, pid, zid, expected_version=before["version"])
    assert r.status_code == 200, r.text
    after = r.json()
    asm = after["scene_state"]["kitchen_assembly"]
    assert asm["design_profile_id"] == "dp_white_walnut"
    assert not asm.get("palette_id")
    assert geometry(after) == geometry(before)
    assert next(x for x in after["scene_state"]["placements"] if x["placement_id"] == outside) == next(
        x for x in before["scene_state"]["placements"] if x["placement_id"] == outside)
    assert Service(storage=svc.root).get_project(pid)["scene_state"]["kitchen_assembly"]["design_profile_id"] == "dp_white_walnut"
    restored = c.post(f"/api/projects/{pid}/assembly/undo").json()
    assert restored["scene_state"]["kitchen_assembly"].get("design_profile_id") is None
    assert {x["placement_id"]: x["cab"]["finish"] for x in restored["scene_state"]["placements"] if x.get("cab")} == {
        x["placement_id"]: x["cab"]["finish"] for x in before["scene_state"]["placements"] if x.get("cab")}


def test_profile_preserves_shaker_handle_and_updates_other_handles(env):
    svc, c, pid, zid, _ = env
    p = svc.get_project(pid)
    cabinets = [x for x in p["scene_state"]["placements"] if x.get("cab") and x["cab"]["kind"] == "base"]
    shaker = cabinets[0]
    shaker["cab"] = svc._cab_cfg({**shaker["cab"], "parts": {**shaker["cab"]["parts"], "door_profile": "shaker"},
        "finish": {**shaker["cab"]["finish"], "handle": "brass"}})
    svc._save_project(p)
    r = request(c, pid, zid)
    assert r.status_code == 200, r.text
    changed = {x["placement_id"]: x for x in r.json()["scene_state"]["placements"]}
    assert changed[shaker["placement_id"]]["cab"]["finish"]["handle"] == "brass"
    assert changed[shaker["placement_id"]]["cab"]["parts"]["door_profile"] == "shaker"
    assert any(x["cab"]["finish"]["handle"] == "groove_bronze" for x in changed.values()
        if x.get("cab") and x["placement_id"] != shaker["placement_id"])


def test_scope_unready_stale_and_injected_groups_are_rejected(env):
    svc, c, pid, zid, _ = env
    before = svc.get_project(pid)
    assert request(c, pid, zid, expected_version=before["version"] - 1).status_code == 422
    assert request(c, pid, zid, profile_id="dp_navy_white").status_code == 422
    assert request(c, pid, zid, groups={"lower": {"front": "black_matte"}}).status_code == 422
    p = svc.get_project(pid)
    p["scene_state"]["kitchen_assembly"].pop("island")
    svc._save_project(p)
    assert request(c, pid, zid).status_code == 422
    assert svc.get_project(pid)["scene_state"].get("asm_history") == p["scene_state"].get("asm_history")


def test_rank_api_reuses_rank_and_does_not_expose_private_evidence(env, monkeypatch):
    svc, c, pid, zid, _ = env
    ps = copy.deepcopy(design_profile.profiles())
    for p in ps:
        p.update(source_url="https://private.invalid/photo", photos=["private-photo-id"], private_id="private-photo-id")
    monkeypatch.setattr(design_profile, "_cache", ps)
    expected = design_profile.rank(["화이트 우드"], limit=3)
    r = c.post(f"/api/projects/{pid}/design-profiles", json={"zone_id": zid, "words": ["화이트 우드"]})
    assert r.status_code == 200, r.text
    result = r.json()
    assert result["zone_id"] == zid
    assert [p["profile_id"] for p in result["profiles"]] == [p["profile_id"] for p in expected]
    assert "private-photo-id" not in r.text and "private.invalid" not in r.text


def test_profile_handle_env_rejudged_and_new_block_is_atomic(env, monkeypatch):
    svc, c, pid, zid, _ = env
    ps = copy.deepcopy(design_profile.profiles())
    profile = next(p for p in ps if p["profile_id"] == "dp_white_walnut")
    profile["groups"]["lower"]["handle"] = "brass"
    monkeypatch.setattr(design_profile, "_cache", ps)
    before = svc.get_project(pid)
    real = svc._rejudge_all
    seen = []

    def rejudge(room, p):
        real(room, p)
        for x in p["scene_state"]["placements"]:
            if x.get("cab", {}).get("finish", {}).get("handle") == "brass":
                seen.append(copy.deepcopy(x.get("env_m")))
                x.update(verdict="no_fit", reasons=[{"code": "door_blocked", "label": "문 중간 경로 손잡이 충돌"}])
    monkeypatch.setattr(svc, "_rejudge_all", rejudge)
    r = request(c, pid, zid)
    assert r.status_code == 422, r.text
    assert seen and any((x or {}).get("front", 0) > 0 for x in seen)
    assert svc.get_project(pid) == before


def test_legacy_palette_contract(env):
    _, c, pid, _, _ = env
    r = c.post(f"/api/projects/{pid}/assembly/palette", json={"palette_id": "pal_k01_marble_oak"})
    assert r.status_code == 200, r.text
    assert r.json()["scene_state"]["kitchen_assembly"]["palette_id"] == "pal_k01_marble_oak"


def test_candidate_profile_preview_is_unsaved_and_apply_matches(env):
    svc, c, pid, zid, _ = env
    before = svc.get_project(pid)
    wid = before["scene_state"]["kitchen_assembly"]["runs"][0]["wall_id"]
    body = {"spec": {"layout": "straight", "scope": "kitchen", "zone_id": zid,
        "walls": [{"wall_id": wid, "roles": ["tall", "sink"]}], "design_profile_id": "dp_white_lightoak",
        "requested_skus": ["G646GBB341"]},
        "apps": {"fridges": [{"sku": "G646GBB341"}], "dishwasher": None, "cooktop": None}}
    r = c.post(f"/api/projects/{pid}/assembly/candidates/preview", json=body)
    assert r.status_code == 200 and r.json()["ok"], r.text
    preview = r.json()
    assert svc.get_project(pid) == before
    assert preview["scene_state"]["kitchen_assembly"]["design_profile_id"] == "dp_white_lightoak"
    applied = c.post(f"/api/projects/{pid}/assembly/candidates/apply", json=body)
    assert applied.status_code == 200 and applied.json()["assembly_result"]["ok"], applied.text
    assert applied.json()["scene_state"]["kitchen_assembly"]["design_profile_id"] == "dp_white_lightoak"
    def physical(rows):
        return sorted((x["sku"], x["center_xz"], x["yaw_rad"], x["size_m"],
            (x.get("cab") or {}).get("finish")) for x in rows)
    assert physical(preview["scene_state"]["placements"]) == physical(applied.json()["scene_state"]["placements"])
    assert preview["assessment"]["installation"]["status"] == "check"
    restored = c.post(f"/api/projects/{pid}/assembly/undo").json()
    assert geometry(restored) == geometry(before)


def test_candidate_cannot_apply_profile_requiring_absent_group(env):
    svc, c, pid, zid, _ = env
    before = svc.get_project(pid)
    wid = before["scene_state"]["kitchen_assembly"]["runs"][0]["wall_id"]
    body = {"spec": {"layout": "straight", "scope": "kitchen", "zone_id": zid,
        "walls": [{"wall_id": wid, "roles": ["sink"]}], "design_profile_id": "dp_sage_oak"},
        "apps": {"fridges": [], "dishwasher": None, "cooktop": None}}
    for action in ("preview", "apply"):
        r = c.post(f"/api/projects/{pid}/assembly/candidates/{action}", json=body)
        assert r.status_code == 200 and not r.json()["ok"], r.text
        assert any(i["code"] == "design_profile_blocked" for i in r.json()["issues"])
    assert svc.get_project(pid) == before


def test_rank_filters_missing_scope_without_filling_and_unknown_words(env):
    svc, c, pid, zid, _ = env
    p = svc.get_project(pid)
    p["scene_state"]["kitchen_assembly"].pop("island")
    svc._save_project(p)
    response = c.post(f"/api/projects/{pid}/design-profiles", json={"zone_id": zid, "words": ["세이지"]})
    assert response.status_code == 200
    assert response.json()["profiles"] == []
    assert c.post(f"/api/projects/{pid}/design-profiles", json={"zone_id": zid, "words": ["모르는색"]}).json()["profiles"] == []


def test_changed_zone_during_judgement_does_not_commit(env, monkeypatch):
    svc, c, pid, zid, _ = env
    before = svc.get_project(pid)
    real = svc._profile_rejudge
    def change_zone(*args):
        result = real(*args)
        zone = svc.get_zone(pid, zid)
        zone["polygon_m"] = [[0, 0], [5, 0], [5, 4], [0, 4]]
        svc.db.put("zone", zid, zone, parent=pid)
        return result
    monkeypatch.setattr(svc, "_profile_rejudge", change_zone)
    r = request(c, pid, zid)
    assert r.status_code == 422, r.text
    assert svc.get_project(pid) == before


def test_actual_handle_protrusion_cannot_hit_nearby_panel(env, monkeypatch):
    svc, c, pid, zid, _ = env
    ps = copy.deepcopy(design_profile.profiles())
    profile = next(p for p in ps if p["profile_id"] == "dp_white_walnut")
    profile["groups"]["lower"]["handle"] = "brass"
    monkeypatch.setattr(design_profile, "_cache", ps)
    p = svc.get_project(pid)
    target = next(x for x in p["scene_state"]["placements"] if x.get("cab", {}).get("kind") == "base")
    target["cab"]["finish"]["handle"] = "push"
    target.pop("env_m", None)
    yaw = target["yaw_rad"]
    distance = target["size_m"][2] / 2 + .005 + .003
    panel = {"placement_id": "synthetic_panel", "sku": "decor:cab_end_panel", "zone_id": None,
        "center_xz": [target["center_xz"][0] + math.cos(yaw) * distance,
                      target["center_xz"][1] + math.sin(yaw) * distance],
        "yaw_rad": yaw, "base_m": 0., "size_m": [.3, .9, .01],
        "cab": svc._cab_cfg({"kind": "end_panel", "outer_mm": {"w": 300, "h": 900, "d": 10}})}
    # Check the obstacle first to expose stale envelope/order-dependent judgement.
    p["scene_state"]["placements"].insert(0, panel)
    svc._rejudge_all(svc.get_room(pid), p)
    assert panel["verdict"] != "no_fit", panel
    svc._save_project(p)
    before = svc.get_project(pid)
    r = request(c, pid, zid)
    assert r.status_code == 422, r.text
    assert "마감 적용 불가" in r.text
    assert svc.get_project(pid) == before


def test_refit_keeps_groups_only_profile_on_regenerated_cabinets(env):
    svc, c, pid, zid, _ = env
    assert request(c, pid, zid).status_code == 200
    before = svc.get_project(pid)
    preview = svc.assembly_refit(pid, commit=False)
    assert svc.get_project(pid) == before
    rebuilt = svc.assembly_refit(pid, commit=True)
    assert rebuilt["scene_state"]["kitchen_assembly"]["design_profile_id"] == "dp_white_walnut"
    for project in (preview, rebuilt):
        members = svc._profile_members({"scene_state": project["scene_state"]}, svc.get_zone(pid, zid))
        lower = set(members["lower"])
        assert lower
        assert all(x["cab"]["finish"]["handle"] == "groove_bronze"
                   for x in project["scene_state"]["placements"] if x["placement_id"] in lower)


def test_actual_d07_sweep_limit_cannot_be_reduced_by_profile_handle(env, monkeypatch):
    from core.models import Room
    svc, c, pid, zid, _ = env
    p = svc.get_project(pid)
    raw = svc.get_room(pid).model_dump(mode="json")
    raw["walls"][0].update(start=[0., 0.], end=[6., 0.], thickness_m=.15)
    raw["openings"] = [{"opening_id": "synthetic_doorway", "type": "door", "wall_id": raw["walls"][0]["wall_id"],
        "offset_m": 2., "width_m": 1.24, "height_m": 2.3}]
    (svc.root / p["scan"]["room_json"]).write_text(Room.model_validate(raw).model_dump_json(), encoding="utf-8")
    cabinet = {"placement_id": "swing_cab", "sku": "decor:cab_base", "zone_id": None,
        "center_xz": [2.45, .9], "yaw_rad": math.pi, "size_m": [.1, .9, .1], "base_m": 0.,
        "cab": svc._cab_cfg({"kind": "base", "outer_mm": {"w": 100, "h": 900, "d": 100},
            "finish": {"handle": "push"}})}
    p["scene_state"]["placements"] = [cabinet]
    p["scene_state"]["cab_runs"] = []
    p["scene_state"]["kitchen_assembly"].update(runs=[], island={"placement_id": "swing_cab"})
    svc._save_project(p)
    svc.put_door(pid, "synthetic_doorway", "D07", "right", "swing", hinge="start")
    before = svc.get_project(pid)
    door = before["scene_state"]["doors"][0]
    assert door["limit"]["value"] > 150
    ps = copy.deepcopy(design_profile.profiles())
    next(pr for pr in ps if pr["profile_id"] == "dp_white_walnut")["groups"]["island"]["handle"] = "brass"
    monkeypatch.setattr(design_profile, "_cache", ps)
    r = request(c, pid, zid)
    assert r.status_code == 422, r.text[:300]
    assert "문 열림" in r.text
    assert svc.get_project(pid) == before


def test_hidden_island_cannot_satisfy_visible_group_scope(env):
    svc, c, pid, zid, _ = env
    p = svc.get_project(pid)
    island = p["scene_state"]["kitchen_assembly"]["island"]["placement_id"]
    p["scene_state"]["hidden_objects"] = [island]
    svc._save_project(p)
    assert request(c, pid, zid).status_code == 422
    rows = c.post(f"/api/projects/{pid}/design-profiles", json={"zone_id": zid, "words": ["세이지"]}).json()
    assert rows["profiles"] == []

def test_profile_keeps_requested_countertop_and_undo_restores_every_finish(env):
    svc, c, pid, zid, _ = env
    p = svc.get_project(pid)
    for item in p['scene_state']['placements']:
        if item.get('cab') and item['cab']['finish'].get('top'):
            item['cab']['finish']['top'] = 'ceramic_dark'
    svc._save_project(p)
    p = svc.get_project(pid)
    before = {x['placement_id']: copy.deepcopy(x['cab']['finish']) for x in p['scene_state']['placements'] if x.get('cab')}
    r = request(c, pid, zid, preserve_finishes=['countertop'])
    assert r.status_code == 200, r.text
    changed = {x['placement_id']: x['cab']['finish'] for x in r.json()['scene_state']['placements'] if x.get('cab')}
    assert all(changed[i].get('top') == fin.get('top') for i, fin in before.items())
    assert any(changed[i] != fin for i, fin in before.items())
    assert r.json()['scene_state']['kitchen_assembly']['preserve_finishes'] == ['countertop']
    restored = c.post(f'/api/projects/{pid}/assembly/undo').json()
    assert {x['placement_id']: x['cab']['finish'] for x in restored['scene_state']['placements'] if x.get('cab')} == before



@pytest.mark.parametrize("prompt", ["모던하게 바꿔 줘", "유럽풍으로", "화이트 우드로 보여 줘"])
def test_style_request_focuses_finishes_without_entering_layout(env, prompt):
    svc, c, pid, zid, _outside = env
    before = svc.get_project(pid)
    r = c.post(f"/api/projects/{pid}/assist", json={"prompt": prompt,
        "design": {"area_first": True, "scope": "kitchen", "zone_id": zid, "skus": ["G646GBB031"]}})
    assert r.status_code == 200, r.text
    turn = r.json()
    assert turn["patch"]["finish"] and turn["patch"]["finish_only"]
    assert not turn["patch"].get("preview") and not turn.get("catalog_result")
    assert turn["ask"]["key"] == "finish_profiles"
    assert svc.get_project(pid) == before


def test_style_with_explicit_layout_request_still_requests_layout(env):
    _svc, c, pid, zid, _outside = env
    r = c.post(f"/api/projects/{pid}/assist", json={"prompt": "화이트 우드로 배치안 만들어 줘",
        "design": {"area_first": True, "scope": "kitchen", "zone_id": zid, "skus": ["G646GBB031"]}})
    assert r.status_code == 200, r.text
    assert r.json()["patch"]["preview"]
    assert not r.json()["patch"].get("finish_only")


def test_style_with_a_fridge_move_targets_only_that_existing_category(env):
    svc, c, pid, zid, _outside = env
    before = svc.get_project(pid)
    response = c.post(f"/api/projects/{pid}/assist", json={
        "prompt": "화이트 우드로 바꾸고 냉장고 위치도 바꿔 줘",
        "design": {"area_first": True, "scope": "kitchen", "zone_id": zid, "skus": []}}).json()
    assert response["patch"]["finish"] and response["patch"]["preview"]
    assert response["patch"]["move_existing"] == ["refrigerator"]
    assert not response["patch"].get("skus") and not response.get("catalog_result")
    assert svc.get_project(pid) == before


def test_modern_chat_recommendation_applies_only_the_selected_finish(env):
    svc, c, pid, zid, outside = env
    api = f"/api/projects/{pid}"
    before = svc.get_project(pid)
    response = c.post(api + "/assist", json={"prompt": "모던하게 바꿔 줘",
        "design": {"area_first": True, "scope": "kitchen", "zone_id": zid, "skus": ["G646GBB031"]}}).json()
    ranked = c.post(api + "/design-profiles", json={"zone_id": zid, "words": response["patch"]["finish"]}).json()
    assert ranked["profiles"] and ranked["scope_status"] == "checked"
    assert svc.get_project(pid) == before
    apply = c.post(api + "/assembly/palette", json={"zone_id": zid,
        "profile_id": ranked["profiles"][0]["profile_id"], "expected_version": before["version"]})
    assert apply.status_code == 200, apply.text
    assert geometry(apply.json()) == geometry(before)
    finishes = lambda p: {x["placement_id"]: x["cab"]["finish"] for x in p["scene_state"]["placements"] if x.get("cab")}
    assert finishes(apply.json()) != finishes(before)
    assert finishes(apply.json())[outside] == finishes(before)[outside]


def test_style_profiles_include_editable_manual_kitchen_cabinets(env):
    svc, c, pid, zid, outside = env
    manual = svc.add_cabinet(pid, "sink", center_xz=[3.5, 3.3], yaw_rad=0,
        outer_mm={"w": 900, "h": 900, "d": 600})["placement"]
    before = svc.get_project(pid)
    apply = request(c, pid, zid, expected_version=before["version"])
    assert apply.status_code == 200, apply.text
    after = {x["placement_id"]: x for x in apply.json()["scene_state"]["placements"]}
    assert after[manual["placement_id"]]["cab"]["finish"] != manual["cab"]["finish"]
    assert geometry(apply.json()) == geometry(before)
    assert after[outside] == next(x for x in before["scene_state"]["placements"] if x["placement_id"] == outside)

def test_combined_finish_preview_and_apply_preserve_geometry(env):
    svc, c, pid, zid, _ = env
    original = svc.get_project(pid)
    paper = next(f for f in svc.finishes if f.kind == "wall")
    floor = next(f for f in svc.finishes if f.kind == "floor")
    current_wall = {"id": paper.id, "tone": paper.tone(None).hex}
    original["scene_state"].setdefault("room_finishes", {})[zid] = current_wall
    cabinet = next(x for x in original["scene_state"]["placements"] if x.get("cab", {}).get("kind") == "base")
    cabinet["cab"]["finish"]["accent"] = "walnut"
    svc._save_project(original)
    before = svc.get_project(pid)
    direct_floor = {"id": floor.id, "tone": floor.tone(None).hex}
    body = {"zone_id": zid, "action": "finishes", "design_profile_id": "dp_white_walnut",
            "finishes": {"floor": direct_floor}, "preserve_finishes": ["floor"]}
    route = f"/api/projects/{pid}/design/area"
    response = c.post(f"{route}/preview", json=body)
    assert response.status_code == 200, response.text
    preview = response.json()
    scene = preview["scene_state"]
    assert scene["room_floors"][zid] == direct_floor
    assert scene["room_finishes"][zid] == current_wall
    assert scene["kitchen_assembly"]["design_profiles_by_zone"][zid] == "dp_white_walnut"
    assert geometry(preview) == geometry(before)
    assert next(x for x in scene["placements"] if x["placement_id"] == cabinet["placement_id"])["cab"]["finish"]["accent"] == "walnut"
    assert svc.get_project(pid)["scene_state"] == before["scene_state"]
    assert any(x["cab"]["finish"].get("front") == "walnut"
               for x in scene["placements"] if x.get("cab"))
    apply = c.post(f"{route}/apply", json={**body, "expected_fingerprint": preview["fingerprint"]})
    assert apply.status_code == 200, apply.text
    applied = apply.json()["scene_state"]
    assert applied["placements"] == scene["placements"]
    assert applied["room_floors"] == scene["room_floors"]
    assert applied["room_finishes"] == scene["room_finishes"]
    stale = c.post(f"{route}/apply", json={**body, "expected_fingerprint": preview["fingerprint"]})
    assert stale.status_code == 409
    undo = c.post(f"/api/projects/{pid}/assembly/undo").json()["scene_state"]
    assert undo["placements"] == before["scene_state"]["placements"]
    assert undo.get("room_floors", {}) == before["scene_state"].get("room_floors", {})
    assert undo["room_finishes"] == before["scene_state"]["room_finishes"]


@pytest.mark.parametrize("kind", ["tall", "appliance_tall", "filler"])
def test_finish_preview_paints_hauni_tall_and_filler_cabinets(env, kind):
    # 하우니가 놓는 키큰장·가전 키큰장·틈막이판도 주방 장이다. 마감 미리보기에서 빠지면 3D가 그대로다.
    svc, c, pid, zid, _ = env
    h = 2100 if kind != "filler" else 900
    w = 600 if kind != "filler" else 60
    cab = svc.add_cabinet(pid, kind, center_xz=[5.5, 3.3], yaw_rad=0,
        outer_mm={"w": w, "h": h, "d": 600})["placement"]
    response = c.post(f"/api/projects/{pid}/design/area/preview", json={
        "zone_id": zid, "action": "finishes", "design_profile_id": "dp_white_walnut"})
    assert response.status_code == 200, response.text
    after = next(x for x in response.json()["scene_state"]["placements"] if x["placement_id"] == cab["placement_id"])
    assert after["cab"]["finish"] != cab["cab"]["finish"]


def test_area_island_finish_uses_separate_materials_and_keeps_geometry(env):
    svc, c, pid, zid, _ = env
    before = svc.get_project(pid)
    island_id = before["scene_state"]["kitchen_assembly"]["island"]["placement_id"]
    route = f"/api/projects/{pid}/design/area"
    request = {"zone_id": zid, "action": "finishes", "design_profile_id": "dp_white_walnut"}
    base = c.post(f"{route}/preview", json=request)
    assert base.status_code == 200, base.text

    request.update(island_front_id="sage_matte", island_top_id="stone_warmbeige")
    response = c.post(f"{route}/preview", json=request)
    assert response.status_code == 200, response.text
    preview = response.json()
    assert preview["ok"]
    assert geometry(preview) == geometry(before)
    assert svc.get_project(pid) == before
    expected = {x["placement_id"]: x for x in base.json()["scene_state"]["placements"]}
    actual = {x["placement_id"]: x for x in preview["scene_state"]["placements"]}
    assert {i: x for i, x in actual.items() if i != island_id} == {
        i: x for i, x in expected.items() if i != island_id}
    assert actual[island_id]["cab"]["finish"] == {
        **expected[island_id]["cab"]["finish"],
        "front": "sage_matte", "body": "sage_matte", "top": "stone_warmbeige",
    }

    stale = c.post(f"{route}/apply", json={
        **request, "island_top_id": "stone_white", "expected_fingerprint": preview["fingerprint"]})
    assert stale.status_code == 409, stale.text
    applied = c.post(f"{route}/apply", json={**request, "expected_fingerprint": preview["fingerprint"]})
    assert applied.status_code == 200, applied.text
    assert applied.json()["scene_state"]["placements"] == preview["scene_state"]["placements"]
    assert svc.get_project(pid)["scene_state"]["placements"] == preview["scene_state"]["placements"]


@pytest.mark.parametrize("overrides", [
    {"island_top_id": "sage_matte"},
    {"island_front_id": "stone_warmbeige"},
    {"base_top_id": "sage_matte"},
    {"base_front_id": "stone_warmbeige"},
])
def test_area_finish_rejects_wrong_material_slots_atomically(env, overrides):
    svc, c, pid, zid, _ = env
    before = svc.get_project(pid)
    response = c.post(f"/api/projects/{pid}/design/area/preview", json={
        "zone_id": zid, "action": "finishes", "design_profile_id": "dp_white_walnut", **overrides})
    assert response.status_code == 422, response.text
    assert "등록 마감" in response.json()["detail"]
    assert svc.get_project(pid) == before


@pytest.mark.parametrize("island", [False, True])
def test_candidate_applies_island_materials_only_to_its_island(env, island):
    svc, c, pid, zid, _ = env
    before = svc.get_project(pid)
    asm = before["scene_state"]["kitchen_assembly"]
    old_island = asm.pop("island")["placement_id"]
    before["scene_state"]["placements"] = [
        x for x in before["scene_state"]["placements"] if x["placement_id"] != old_island]
    svc._save_project(before)
    before = svc.get_project(pid)
    wall = asm["runs"][0]["wall_id"]
    route = f"/api/projects/{pid}/assembly/candidates"
    body = {"spec": {
        "layout": "island" if island else "straight", "island": island,
        "scope": "kitchen", "zone_id": zid, "design_profile_id": "dp_apt_lightoak_open_island",
        "walls": [{"wall_id": wall, "roles": ["sink"]}],
    }, "apps": {"fridges": [], "dishwasher": None, "cooktop": None}}
    if island:
        body["spec"].update(island_function="storage", island_shape="rectangle",
            island_size_mm=[1600, 800], island_variant="compact")
    plain = c.post(f"{route}/preview", json=body)
    body["spec"].update(island_front_id="sage_matte", island_top_id="stone_white")
    result = c.post(f"{route}/preview", json=body)
    assert plain.status_code == 200 and plain.json()["ok"], plain.text
    assert result.status_code == 200 and result.json()["ok"], result.text
    preview = result.json()
    island_asm = preview["scene_state"]["kitchen_assembly"].get("island") or {}
    assert bool(island_asm) is island
    island_ids = set(island_asm.get("placement_ids") or [island_asm["placement_id"]]) if island else set()
    assert geometry(preview) == geometry(plain.json())
    plain_cabs = {x["placement_id"]: x["cab"]["finish"] for x in plain.json()["scene_state"]["placements"] if x.get("cab")}
    new_cabs = {x["placement_id"]: x["cab"]["finish"] for x in preview["scene_state"]["placements"] if x.get("cab")}
    assert new_cabs == {
        i: {**f, "front": "sage_matte", "body": "sage_matte", "top": "stone_white"} if i in island_ids else f
        for i, f in plain_cabs.items()
    }
    assert svc.get_project(pid) == before
    if island:
        applied = c.post(f"{route}/apply", json=body)
        assert applied.status_code == 200 and applied.json()["assembly_result"]["ok"], applied.text
        new_asm = applied.json()["scene_state"]["kitchen_assembly"]["island"]
        new_ids = set(new_asm.get("placement_ids") or [new_asm["placement_id"]])
        saved = [x["cab"]["finish"] for x in svc.get_project(pid)["scene_state"]["placements"] if x["placement_id"] in new_ids]
        assert saved and all(f["front"] == f["body"] == "sage_matte" and f["top"] == "stone_white" for f in saved)


def test_area_base_finishes_remain_scoped_to_lower_wall_run(env):
    svc, c, pid, zid, _ = env
    before = svc.get_project(pid)
    route = f"/api/projects/{pid}/design/area/preview"
    body = {"zone_id": zid, "action": "finishes", "design_profile_id": "dp_white_walnut"}
    plain = c.post(route, json=body)
    assert plain.status_code == 200, plain.text
    styled = c.post(route, json={**body, "base_front_id": "sage_matte", "base_top_id": "stone_warmbeige"})
    assert styled.status_code == 200, styled.text
    assert styled.json()["ok"]
    lower = set(svc._profile_members(before, svc.get_zone(pid, zid))["lower"])
    assert lower
    defaults = {x["placement_id"]: x["cab"]["finish"] for x in plain.json()["scene_state"]["placements"] if x.get("cab")}
    material = {x["placement_id"]: x["cab"]["finish"] for x in styled.json()["scene_state"]["placements"] if x.get("cab")}
    assert material == {
        i: {**f, "front": "sage_matte", "body": "sage_matte", "top": "stone_warmbeige"} if i in lower else f
        for i, f in defaults.items()
    }
    assert geometry(styled.json()) == geometry(before)
