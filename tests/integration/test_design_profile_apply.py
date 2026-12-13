"""Synthetic room only: profile choice is separate from layout and one atomic undo."""
import copy
import json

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
        "apps": {"fridges": [], "dishwasher": None, "cooktop": None}}, True)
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
    assert Service(storage=svc.storage).get_project(pid)["scene_state"]["kitchen_assembly"]["design_profile_id"] == "dp_white_walnut"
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
