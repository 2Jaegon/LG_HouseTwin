"""Catalog placement is an explicit, exact-pose, one-item commit."""
import copy
import math

import pytest
from api import main
from core.models import Product, Room
from core.service import Service
from fastapi.testclient import TestClient


@pytest.fixture
def env(tmp_path, monkeypatch):
    svc = Service(storage=tmp_path / "st")
    template = svc.catalog.get("DEMO-DW-01").model_dump()
    for data in (
        {"sku": "STRICT-CT", "name": "시험 인덕션", "category": "cooktop", "product_dims_mm": {"w": 590, "h": 60, "d": 520}},
        {"sku": "STRICT-TV", "name": "시험 벽걸이 TV", "category": "tv", "install_type": "freestanding", "product_dims_mm": {"w": 800, "h": 500, "d": 50}},
        {"sku": "STRICT-MW", "name": "시험 전자레인지", "category": "microwave", "install_type": "freestanding", "install_form": None, "product_dims_mm": {"w": 400, "h": 300, "d": 300}},
    ):
        svc.catalog.products.append(Product.model_validate({**template, **data}))
    pid = "p_catalog"
    pts = [[0, 0], [6, 0], [6, 6], [0, 6]]
    room = Room.model_validate({"floor": pts, "walls": [{"wall_id": f"W{i+1}", "start": pts[i], "end": pts[(i+1)%4], "thickness_m": .15,
                    "scanned": {"length_m": 6, "height_m": 2.6}} for i in range(4)],
        "openings": [{"opening_id": "O1", "wall_id": "W1", "type": "door", "offset_m": .7, "width_m": 1, "height_m": 2.2},
                     {"opening_id": "WIN", "wall_id": "W3", "type": "window", "offset_m": 1, "width_m": 1.5, "height_m": 1.2, "sill_m": .8}]})
    directory = svc.pdir(pid) / "scan"
    directory.mkdir(parents=True)
    (directory / "room.json").write_text(room.model_dump_json(), encoding="utf8")
    svc.db.put("project", pid, svc._new_project(pid, "catalog test", {"room_json": f"projects/{pid}/scan/room.json"}, None))
    monkeypatch.setattr(svc, "_rebuild", lambda pid, **_: {"scene_state": svc.get_project(pid)["scene_state"]})
    main.app.dependency_overrides[main.get_service] = lambda: svc
    with TestClient(main.app) as client:
        yield client, svc, pid
    main.app.dependency_overrides.clear()


def payload(sku="DEMO-DW-01", **kw):
    return {"sku": sku, "center_xz": [3, 3], "yaw_rad": .1234567, "snap": False, "slot": False, "strict": True, **kw}


def request(env, body, preview=False):
    c, _, pid = env
    return c.post(f"/api/projects/{pid}/{'pose-check' if preview else 'placements'}", json=body)


def state(env):
    return env[1].get_project(env[2])


def host(env):
    p = state(env)
    item = {"placement_id": "counter", "sku": "decor:basecab", "center_xz": [3, 3], "yaw_rad": math.pi/2, "size_m": [2, .85, 1], "base_m": 0}
    p["scene_state"]["placements"].append(item)
    env[1]._save_project(p)
    return item


def test_strict_preview_and_commit_keep_exact_pose_and_only_selected_model(env):
    before = state(env)
    body = payload()
    preview = request(env, body, True)
    assert preview.status_code == 200, preview.text
    assert preview.json()["verdict"] in ("conditional", "unknown")  # no cabinet yet is a planning condition
    assert state(env)["version"] == before["version"] and state(env)["scene_state"]["placements"] == []
    result = request(env, body)
    assert result.status_code == 200, result.text
    placed = result.json()["placement"]
    assert placed["center_xz"] == body["center_xz"] and placed["yaw_rad"] == body["yaw_rad"]
    assert [(x["sku"], x["size_m"]) for x in state(env)["scene_state"]["placements"]] == [("DEMO-DW-01", [.598, .818, .55])]
    assert placed["verdict"] in ("conditional", "unknown")


@pytest.mark.parametrize("body", [payload(center_xz=[-.1, 3]), payload(center_xz=[3, .01]), payload(center_xz=[1.2, .4])])
def test_physical_rejection_does_not_mutate_project_or_slot_hosts(env, body):
    host(env)
    before = copy.deepcopy(state(env))
    preview = request(env, body, True)
    assert preview.status_code == 200 and preview.json()["verdict"] == "no_fit", preview.text
    r = request(env, body)
    assert r.status_code == 422, r.text
    assert state(env) == before


def test_overlapping_furniture_and_window_are_rejected(env):
    host(env)
    before = state(env)
    assert request(env, payload()).status_code == 422
    assert state(env) == before
    r = request(env, payload("DEMO-RF-01", center_xz=[4.25, 5.55], yaw_rad=-math.pi/2))
    assert r.status_code == 422, r.text


def test_induction_requires_selected_existing_counter_and_never_adds_a_cabinet(env):
    assert request(env, payload("STRICT-CT")).status_code == 422
    host(env)
    body = payload("STRICT-CT", yaw_rad=math.pi/2, base_m=.85, installation_surface={"kind": "countertop", "id": "counter"})
    preview = request(env, body, True)
    assert preview.status_code == 200 and preview.json()["verdict"] != "no_fit", preview.text
    r = request(env, body)
    assert r.status_code == 200, r.text
    items = state(env)["scene_state"]["placements"]
    assert len(items) == 2 and [x["sku"] for x in items] == ["decor:basecab", "STRICT-CT"]
    assert items[-1]["on"] == "counter" and items[-1]["center_xz"] == [3, 3] and items[-1]["base_m"] == .85


def test_counter_overhang_is_rejected_instead_of_settling_or_carving(env):
    host(env)
    before = state(env)
    body = payload("STRICT-CT", center_xz=[3.9, 3], yaw_rad=math.pi/2, base_m=.85, installation_surface={"kind": "countertop", "id": "counter"})
    assert request(env, body).status_code == 422
    assert state(env) == before


def test_wall_required_item_needs_actual_selected_wall_and_exact_height(env):
    body = payload("STRICT-TV", center_xz=[3, .15], yaw_rad=math.pi/2, base_m=1)
    assert request(env, body).status_code == 422
    assert request(env, {**body, "installation_surface": {"kind": "wall", "id": "absent"}}).status_code == 422
    r = request(env, {**body, "installation_surface": {"kind": "wall", "id": "W1"}})
    assert r.status_code == 200, r.text
    before = state(env)
    assert request(env, {**body, "base_m": 5, "installation_surface": {"kind": "wall", "id": "W1"}}).status_code == 422
    assert state(env) == before


def test_existing_opening_is_required_and_blank_wall_does_not_create_one(env):
    body = payload("decor:window", center_xz=[4.25, 6], yaw_rad=-math.pi/2, base_m=.8)
    assert request(env, body).status_code == 422
    assert request(env, {**body, "installation_surface": {"kind": "opening", "id": "absent"}}).status_code == 422
    before = env[1]._load_room(env[2]).model_dump()
    r = request(env, {**body, "installation_surface": {"kind": "opening", "id": "WIN"}})
    assert r.status_code == 200, r.text
    assert env[1]._load_room(env[2]).model_dump() == before


def test_ceiling_required_model_requires_selected_available_ceiling(env):
    body = payload("decor:islandhood", center_xz=[3, 3], yaw_rad=math.pi/2, base_m=1.8)
    assert request(env, body).status_code == 422
    r = request(env, {**body, "installation_surface": {"kind": "ceiling", "id": "ceiling"}})
    assert r.status_code == 200, r.text


def test_support_removed_between_preview_and_commit_is_rejected_without_side_effects(env):
    host(env)
    body = payload("STRICT-CT", yaw_rad=math.pi/2, base_m=.85, installation_surface={"kind": "countertop", "id": "counter"})
    assert request(env, body, True).status_code == 200
    p = state(env)
    p["scene_state"]["placements"] = []
    env[1]._save_project(p)
    before = state(env)
    assert request(env, body).status_code == 422 and state(env) == before


def test_non_strict_legacy_calls_do_not_require_new_surface_contract(env):
    body = payload()
    body.pop("strict")
    result = request(env, body)
    assert result.status_code == 200, result.text


def test_flags_and_surface_contract_are_strict_and_finite(env):
    assert request(env, payload(strict="true")).status_code == 422
    assert request(env, payload(installation_surface={"kind": "ceiling", "id": "ceiling", "confirmed": True})).status_code == 422
    assert request(env, payload(center_xz=["NaN", 3])).status_code == 422


def test_rejudge_keeps_catalog_floor_comparison_pose_and_condition(env):
    body = payload()
    placed = request(env, body).json()["placement"]
    p = state(env)
    env[1]._rejudge_all(env[1].get_room(env[2]), p)
    env[1]._save_project(p)
    again = state(env)["scene_state"]["placements"]
    assert len(again) == 1 and again[0]["sku"] == placed["sku"]
    assert again[0]["center_xz"] == body["center_xz"] and again[0]["yaw_rad"] == body["yaw_rad"]
    assert again[0]["base_m"] == 0 and again[0]["verdict"] in ("conditional", "unknown")


def test_selected_counter_moving_after_preview_is_rechecked_at_confirmation(env):
    host(env)
    body = payload("STRICT-CT", yaw_rad=math.pi/2, base_m=.85, installation_surface={"kind": "countertop", "id": "counter"})
    assert request(env, body, True).json()["verdict"] != "no_fit"
    p = state(env)
    p["scene_state"]["placements"][0]["center_xz"] = [4, 4]
    env[1]._save_project(p)
    before = state(env)
    assert request(env, body).status_code == 422 and state(env) == before


def test_finite_actual_beam_obstruction_cannot_be_bypassed_by_scan_ceiling(env):
    from core.models import Beam
    room = env[1]._load_room(env[2])
    room.beams = [Beam(beam_id="B", start=[2, 3], end=[4, 3], thickness_m=.3, bottom_m=1, top_m=2.6)]
    env[1]._save_room(env[2], room)
    r = request(env, payload("DEMO-RF-01"))
    assert r.status_code == 422 and state(env)["scene_state"]["placements"] == []


def test_strict_commit_does_not_fall_back_to_automatic_zone_placement(env):
    before = state(env)
    r = env[0].post(f"/api/projects/{env[2]}/placements", json={"sku": "DEMO-DW-01", "zone_id": "zone", "strict": True})
    assert r.status_code == 422 and state(env) == before


def test_custom_cabinet_keeps_generated_parts_without_adding_an_appliance(env):
    r = request(env, payload("decor:cab_drawer"))
    assert r.status_code == 200, r.text
    x = r.json()["placement"]
    assert x["cab"]["kind"] == "drawer" and x["cab"]["parts"]
    assert [x["cab"]["outer_mm"][k] for k in "whd"] == [round(v*1000) for v in x["size_m"]]
    assert len(state(env)["scene_state"]["placements"]) == 1


def test_continuous_countertop_slab_requires_existing_support(env):
    assert request(env, payload("decor:cab_counter")).status_code == 422
    host(env)
    r = request(env, payload("decor:cab_counter", yaw_rad=math.pi/2, base_m=.85,
                             installation_surface={"kind": "countertop", "id": "counter"}))
    assert r.status_code == 200, r.text
    x = r.json()["placement"]
    assert x["cab"]["kind"] == "counter" and x["cab"]["base_mm"] == 850
    assert len(state(env)["scene_state"]["placements"]) == 2


def test_rug_can_overlap_furniture_but_cannot_cross_walls_or_floor_boundary(env):
    host(env)
    r = request(env, payload("decor:rug", yaw_rad=math.pi/2, size_m=[1.2, .01, .8]))
    assert r.status_code == 200, r.text
    assert len(state(env)["scene_state"]["placements"]) == 2
    before = state(env)
    assert request(env, payload("decor:rug", center_xz=[3, .05], yaw_rad=math.pi/2, size_m=[1.2, .01, .8])).status_code == 422
    assert state(env) == before


@pytest.mark.parametrize("base", [.0005, .002])
def test_floor_display_offset_does_not_require_a_selected_support(env, base):
    body = payload(base_m=base)
    preview = request(env, body, True)
    assert preview.status_code == 200 and preview.json()["verdict"] != "no_fit", preview.text
    placed = request(env, body)
    assert placed.status_code == 200, placed.text
    assert placed.json()["placement"]["base_m"] == preview.json()["base_m"] == 0
    assert placed.json()["placement"]["center_xz"] == body["center_xz"]
    assert placed.json()["placement"]["yaw_rad"] == body["yaw_rad"]


def test_floor_height_above_display_tolerance_still_requires_support(env):
    assert request(env, payload(base_m=.00201)).status_code == 422
    assert state(env)["scene_state"]["placements"] == []


@pytest.mark.parametrize("kind", ["island_storage", "base", "cooktop_base"])
def test_actual_worktop_cabinet_supports_selected_real_lg_induction(env, kind):
    from recommender.cabinet import KINDS
    top_m = KINDS[kind]["outer"][1] / 1000
    cabinet = request(env, payload("decor:cab_"+kind, yaw_rad=math.pi/2, base_m=.0005))
    assert cabinet.status_code == 200, cabinet.text
    cabinet = cabinet.json()["placement"]
    body = payload("BEI3QKBLOE", yaw_rad=math.pi/2, base_m=top_m,
                   installation_surface={"kind": "countertop", "id": cabinet["placement_id"]})
    checked = request(env, body, True)
    assert checked.status_code == 200 and checked.json()["verdict"] != "no_fit", checked.text
    assert checked.json()["on"] == cabinet["placement_id"] and checked.json()["base_m"] == top_m
    r = request(env, body)
    assert r.status_code == 200, r.text
    added = r.json()["placement"]
    assert added["sku"] == "BEI3QKBLOE" and added["size_m"] == [.58, .059, .52]
    assert added["on"] == cabinet["placement_id"] and added["base_m"] == top_m
    assert [x["sku"] for x in state(env)["scene_state"]["placements"]] == ["decor:cab_"+kind, "BEI3QKBLOE"]


def test_actual_worktop_surface_includes_existing_support_base_height(env):
    host(env)
    p = state(env)
    p["scene_state"]["placements"][0]["base_m"] = .1
    env[1]._save_project(p)
    r = request(env, payload("STRICT-CT", yaw_rad=math.pi/2, base_m=.95,
                             installation_surface={"kind": "countertop", "id": "counter"}), True)
    assert r.status_code == 200 and r.json()["verdict"] != "no_fit", r.text
    assert r.json()["base_m"] == pytest.approx(.95)


def test_removed_custom_worktop_is_not_accepted_as_induction_support(env):
    cabinet = request(env, payload("decor:cab_island_storage", yaw_rad=math.pi/2)).json()["placement"]
    p = state(env)
    p["scene_state"]["placements"][0]["cab"]["parts"]["counter"] = 0
    env[1]._save_project(p)
    before = state(env)
    body = payload("BEI3QKBLOE", yaw_rad=math.pi/2, base_m=.9,
                   installation_surface={"kind": "countertop", "id": cabinet["placement_id"]})
    assert request(env, body).status_code == 422 and state(env) == before


@pytest.mark.parametrize("sku", ["BEI3QKBLOE", "decor:cab_island_storage"])
def test_preview_and_saved_visual_metadata_match_without_changing_body_dimensions(env, sku):
    if sku == "BEI3QKBLOE":
        cabinet = request(env, payload("decor:cab_island_storage", yaw_rad=math.pi/2)).json()["placement"]
        body = payload(sku, yaw_rad=math.pi/2, base_m=.9,
                       installation_surface={"kind": "countertop", "id": cabinet["placement_id"]})
    else:
        body = payload(sku, yaw_rad=math.pi/2, base_m=.0005)
    checked = request(env, body, True)
    assert checked.status_code == 200 and checked.json()["verdict"] != "no_fit", checked.text
    checked = checked.json()
    placed = request(env, body)
    assert placed.status_code == 200, placed.text
    placed = placed.json()["placement"]
    assert checked["size_m"] == placed["size_m"]
    for key in ("drop_m", "env_m", "cab"):
        assert checked.get(key) == placed.get(key), (key, checked.get(key), placed.get(key))
    if sku == "BEI3QKBLOE":
        assert checked["drop_m"] > 0 and checked["size_m"] == [.58, .059, .52]
    else:
        assert checked["cab"]["kind"] == "island_storage"


def test_strict_commit_carries_utility_warning(env):
    """상판·개구부 놓기(strict)도 일반 놓기와 같은 설비 경고: 식기세척기는 콘센트·급수·배수."""
    result = request(env, payload())
    assert result.status_code == 200, result.text
    assert result.json()["placement"]["utility_warn"] == [
        "근처에 표시된 콘센트·급수·배수가 없어요. 영역·설비 창에서 찍어 두거나 현장에서 확인해 주세요"]
