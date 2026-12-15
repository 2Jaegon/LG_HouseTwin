"""Actual door routes: latest geometry wins over a browser's supplied limit."""
import math

import pytest
from api import main
from core.models import Room
from core.service import Service
from fastapi.testclient import TestClient


@pytest.fixture
def env(tmp_path, monkeypatch):
    svc = Service(storage=tmp_path / "st")
    pid = "p_doors"
    room = {"walls": [{"wall_id": "W1", "start": [0, 0], "end": [6, 0], "thickness_m": .15,
                       "scanned": {"length_m": 6, "height_m": 2.6}}],
            "openings": [{"opening_id": "O1", "type": "door", "wall_id": "W1", "offset_m": 2,
                          "width_m": .93, "height_m": 2.2}], "objects": [],
            "floor": [[0, 0], [6, 0], [6, 4], [0, 4]]}
    d = svc.pdir(pid) / "scan"
    d.mkdir(parents=True)
    (d / "room.json").write_text(Room.model_validate(room).model_dump_json(), encoding="utf-8")
    p = svc._new_project(pid, "door test", {"room_json": f"projects/{pid}/scan/room.json"}, None)
    svc.db.put("project", pid, p)
    monkeypatch.setattr(svc, "_rebuild", lambda pid, **_: {"scene_state": svc.get_project(pid)["scene_state"]})
    main.app.dependency_overrides[main.get_service] = lambda: svc
    with TestClient(main.app) as client:
        yield client, svc, pid, room
    main.app.dependency_overrides.clear()


def body(**kw):
    return {"door_id": "D01", "operation": "wall_slide", "face": "right", "open_to": "end", **kw}


def put(env, payload=None, oid="O1"):
    c, _, pid, _ = env
    return c.put(f"/api/projects/{pid}/doors/{oid}", json=payload or body())


def saved(env):
    c, _, pid, _ = env
    return c.get(f"/api/projects/{pid}").json()["scene_state"].get("doors") or []


def box(pid="block", x=3.6, z=.375):
    return {"placement_id": pid, "sku": "decor:basecab", "label": pid, "center_xz": [x, z],
            "yaw_rad": math.pi / 2, "size_m": [.6, .9, .6], "base_m": 0}


def test_catalog_is_separate_and_has_eight_unknown_hardware_maxima(env):
    r = env[0].get("/api/doors/models")
    assert r.status_code == 200
    models = r.json()["models"]
    assert [m["id"] for m in models] == [f"D0{i}" for i in range(1, 9)]
    assert all(m["hardware_max"]["travel_mm"] is None and m["hardware_max"]["angle_deg"] is None for m in models)
    assert all(m["dims_basis"]["measured"] == [] for m in models)


def test_preview_cancel_apply_reload_remove_preserves_source(env):
    c, svc, pid, _ = env
    original = svc._load_room(pid).model_dump()
    version = svc.get_project(pid)["version"]
    trial = put(env, body(dry_run=True, state={"value": 490}))
    assert trial.status_code == 200, trial.text
    assert trial.json()["applied"] is False and saved(env) == []
    assert svc.get_project(pid)["version"] == version
    r = put(env, body(state={"value": 490}))
    assert r.status_code == 200, r.text
    d = r.json()["door"]
    assert d["limit"]["value"] == 980 and d["limit"]["clear_mm"] == 930
    assert d["state"] == {"value": 490, "unit": "mm"}
    assert saved(env)[0]["state"] == d["state"]
    r2 = put(env, body(face="left", open_to="start"))
    assert r2.json()["door"]["install_id"] == d["install_id"] and len(saved(env)) == 1
    assert c.delete(f"/api/projects/{pid}/doors/{d['install_id']}").status_code == 200
    assert saved(env) == [] and svc._load_room(pid).model_dump() == original


def test_forged_client_limit_does_not_override_server_geometry(env):
    _, svc, pid, _ = env
    p = svc.get_project(pid)
    p["scene_state"]["placements"] = [box()]
    svc._save_project(p)
    forged = {"value": 980, "unit": "mm", "status": "full", "basis": "trust-me"}
    r = put(env, body(limit=forged, state={"value": 980}))
    assert r.status_code == 200, r.text
    d = r.json()["door"]
    assert d["limit"]["value"] == 320 and d["limit"]["status"] == "partial"
    assert d["state"]["value"] == 320 and d["limit"]["clear_mm"] == 270
    assert "block" in d["limit"]["blocked_by"]
    assert d.get("adjustment_reason")


def test_state_patch_rechecks_current_obstacles_and_cannot_cross_limit(env):
    c, svc, pid, _ = env
    d = put(env, body(state={"value": 980})).json()["door"]
    p = svc.get_project(pid)
    p["scene_state"]["placements"] = [box()]
    svc._save_project(p)
    d2 = saved(env)[0]
    assert d2["state"]["value"] == d2["limit"]["value"] == 320
    assert d2.get("adjustment_reason") and d2["limit"]["basis"] != d["limit"]["basis"]
    r = c.patch(f"/api/projects/{pid}/doors/{d['install_id']}/state", json={"value": 900, "limit": {"value": 980, "unit": "mm", "status": "full"}})
    assert r.status_code == 200 and r.json()["door"]["state"]["value"] == 320


def test_same_opening_id_move_resize_revalidates_and_does_not_change_id(env):
    c, svc, pid, _ = env
    d = put(env, body(state={"value": 980})).json()["door"]
    r = c.put(f"/api/projects/{pid}/openings/O1/size", json={"width_m": 1.0, "offset_m": 4.0})
    assert r.status_code == 200, r.text
    after = saved(env)[0]
    assert after["install_id"] == d["install_id"] and after["opening_id"] == "O1"
    assert after["leaf_mm"]["w"] == 1100 and after["limit"]["value"] < 980
    assert after["state"]["value"] <= after["limit"]["value"] and after.get("adjustment_reason")


def test_hidden_or_orphaned_opening_keeps_record_without_rebinding(env):
    _, svc, pid, _ = env
    d = put(env).json()["door"]
    p = svc.get_project(pid)
    p["scene_state"]["hidden_openings"] = ["O1"]
    svc._save_project(p)
    assert saved(env)[0]["status"] == "hidden"
    p = svc.get_project(pid)
    p["scene_state"]["hidden_openings"] = []
    svc._save_project(p)
    assert saved(env)[0]["status"] == "installed"
    room = svc._load_room(pid)
    room.openings[0].type = "window"
    svc._save_room(pid, room)
    assert saved(env)[0]["status"] == "orphaned"
    assert saved(env)[0]["install_id"] == d["install_id"] and saved(env)[0]["opening_id"] == "O1"
    room.openings = []
    svc._save_room(pid, room)
    assert saved(env)[0]["status"] == "orphaned"


def test_invalid_hosts_and_unknown_inputs_are_rejected(env):
    _, svc, pid, _ = env
    assert put(env, oid="missing").status_code == 404
    assert put(env, body(operation="swing", hinge="start")).status_code == 422
    assert put(env, body(unknown=True)).status_code == 422
    assert put(env, body(face="ceiling")).status_code == 422
    room = svc._load_room(pid)
    room.openings[0].type = "window"
    svc._save_room(pid, room)
    assert put(env).status_code == 422 and saved(env) == []


def test_pocket_unknown_opens_and_uses_records_once_they_exist(env):
    _, svc, pid, _ = env
    room = svc._load_room(pid)
    room.openings[0].width_m = .95
    room.openings[0].height_m = 2.28
    svc._save_room(pid, room)
    payload = body(door_id="D02", operation="pocket")
    r = put(env, payload)
    assert r.status_code == 200, r.text
    d = r.json()["door"]
    assert d["status"] == "installed" and any("포켓 공간 현장 확인 필요" in n for n in d["notes"])  # 지예 12-15: 확인 전에도 열어 본다
    pk = {"length_mm": 1200, "depth_mm": 60, "structure_ok": True, "services_ok": True, "by": "technician"}
    r2 = put(env, {**payload, "operation_evidence": "시공자 포켓 도면 확인", "pocket": pk})
    assert not r2.json()["door"]["pocket"]["confirmed"]  # numeric dimensions alone are not an inspection record
    r3 = put(env, {**payload, "operation_evidence": "시공자 포켓 도면 확인", "pocket": {**pk, "evidence": "2026-12-11 현장 내부 구조·배선 및 배관 검사"}})
    assert r3.status_code == 200, r3.text
    assert r3.json()["door"]["status"] == "installed" and r3.json()["door"]["pocket"]["confirmed"]


@pytest.mark.parametrize("did", ["D03", "D04"])
def test_undecided_operation_requires_explicit_choice_not_evidence(env, did):
    c, svc, pid, _ = env
    model = next(m for m in c.get("/api/doors/models").json()["models"] if m["id"] == did)
    room = svc._load_room(pid)
    room.openings[0].width_m = model["nominal"]["op_w"] / 1000
    room.openings[0].height_m = model["nominal"]["op_h"] / 1000
    svc._save_room(pid, room)
    assert put(env, {"door_id": did, "face": "right", "open_to": "end"}).status_code == 422
    r0 = put(env, body(door_id=did))  # 지예 12-15: 근거 없이도 열어 보고, 형식 확인 필요는 안내로
    assert r0.status_code == 200, r0.text
    assert r0.json()["door"]["status"] == "installed" and any("형식" in n for n in r0.json()["door"]["notes"])
    r = put(env, body(door_id=did, operation_evidence="실제 벽면 노출 레일을 사용자 확인"))
    assert r.status_code == 200, r.text
    assert r.json()["door"]["operation_source"] == "user_selected"
    assert r.json()["door"]["operation_evidence"]


def test_doors_are_not_furniture_group_members(env):
    c, _, pid, _ = env
    d = put(env).json()["door"]
    r = c.post(f"/api/projects/{pid}/groups", json={"ids": [d["install_id"], "O1"]})
    assert r.status_code in (404, 422) and len(saved(env)) == 1


def test_route_uses_existing_share_gate(env, monkeypatch):
    c, svc, pid, _ = env
    monkeypatch.setenv("SHARE_GATE", "1")
    assert put(env).status_code == 403
    token = svc.get_project(pid)["share_token"]
    r = c.put(f"/api/projects/{pid}/doors/O1", headers={"X-Share-Token": token}, json=body())
    assert r.status_code == 200, r.text


def test_nonfinite_numbers_and_non_boolean_pocket_checks_are_rejected(env):
    assert put(env, body(state={"value": "NaN"})).status_code == 422
    assert put(env, body(pocket={"structure_ok": "false"})).status_code == 422


def test_group_move_route_and_object_pose_save_recompute_door_limits(env):
    c, svc, pid, _ = env
    p = svc.get_project(pid)
    p["scene_state"]["placements"] = [box(), box("other", x=5, z=2)]
    svc._save_project(p)
    d = put(env).json()["door"]
    group = c.post(f"/api/projects/{pid}/groups", json={"ids": ["block", "other"]})
    assert group.status_code == 200, group.text
    gid = group.json()["group"]["group_id"]
    moved = c.post(f"/api/projects/{pid}/groups/{gid}/move", json={"delta_xz": [.2, 0]})
    assert moved.status_code == 200, moved.text
    assert saved(env)[0]["limit"]["value"] == 520
    assert saved(env)[0]["limit"]["basis"] != d["limit"]["basis"]
    room = svc._load_room(pid)
    from core.models import RoomObject
    room.objects.append(RoomObject(object_id="scan", category="storage", bbox_m={"w": .6, "h": .9, "d": .6}, position=[1, .45, 2]))
    svc._save_room(pid, room)
    p = svc.get_project(pid)
    p["scene_state"]["object_poses"] = {"scan": {"center_xz": [3.4, .375], "yaw_rad": 0}}
    svc._save_project(p)
    assert saved(env)[0]["limit"]["value"] == 120 and saved(env)[0]["limit"]["hit"]["id"] == "scan"


def test_unchecked_pocket_can_open_and_missing_door_delete_fails(env):
    c, svc, pid, _ = env
    room = svc._load_room(pid)
    room.openings[0].width_m, room.openings[0].height_m = .95, 2.28
    svc._save_room(pid, room)
    d = put(env, body(door_id="D02", operation="pocket")).json()["door"]
    r = c.patch(f"/api/projects/{pid}/doors/{d['install_id']}/state", json={"value": 10})
    assert r.status_code == 200, r.text
    assert c.delete(f"/api/projects/{pid}/doors/absent").status_code == 404


def test_low_ceiling_stays_an_obstruction_without_replacing_source_height(env):
    _, svc, pid, _ = env
    p = svc.get_project(pid)
    p["scene_state"]["ceiling"] = {"base": {"mm": 2270, "src": "measured", "confirmed": True, "ok": True}, "zones": []}
    svc._save_project(p)
    d = put(env).json()["door"]
    assert d["limit"]["status"] == "blocked" and d["limit"]["hit"]["kind"] == "ceiling"
    assert svc.get_project(pid)["scene_state"]["ceiling"]["base"]["mm"] == 2270


@pytest.mark.parametrize("did", ["D05", "D06", "D07", "D08"])
def test_other_confirmed_models_keep_their_supported_operation(env, did):
    c, svc, pid, _ = env
    model = next(m for m in c.get("/api/doors/models").json()["models"] if m["id"] == did)
    room = svc._load_room(pid)
    room.openings[0].width_m = model["nominal"]["op_w"] / 1000
    room.openings[0].height_m = model["nominal"]["op_h"] / 1000
    svc._save_room(pid, room)
    operation = model["operations"][0]
    r = put(env, body(door_id=did, operation=operation, hinge="start"))
    assert r.status_code == 200, r.text
    d = r.json()["door"]
    assert d["status"] == "installed" and d["operation"] == operation
    assert d["limit"]["unit"] == ("deg" if operation == "swing" else "mm")


def test_restore_snapshot_uses_restored_measurements_before_clamping_saved_door(env):
    _, svc, pid, _ = env
    user = {"user_id": "audit", "role": "admin", "name": "문 검수"}
    original_zone = svc.create_zone(pid, "living", [[.2, .2], [2, .2], [2, 2], [.2, 2]], name="저장한 영역")
    installed = put(env, body(state={"value": 980})).json()["door"]
    snapshot = svc.save_snapshot(pid, user, label="높은 천장과 열린 문")
    from core.models import MeasuredDims
    room = svc._load_room(pid)
    room.walls[0].measured = MeasuredDims(height_m=2.27, by="technician")
    svc._save_room(pid, room)
    assert saved(env)[0]["state"]["value"] == 0
    svc.create_zone(pid, "living", [[3, 2], [4, 2], [4, 3], [3, 3]], name="나중 영역")
    svc.restore_save(pid, snapshot["save_id"], user)
    restored = saved(env)[0]
    assert restored["install_id"] == installed["install_id"]
    assert restored["state"]["value"] == 980  # not clamped against the pre-restore 2270mm ceiling
    assert restored["limit"]["value"] == 980
    assert svc._load_room(pid).walls[0].measured is None
    assert [z["zone_id"] for z in svc.list_zones(pid)] == [original_zone["zone_id"]]


def test_selection_move_turn_restore_remove_rechecks_same_door(env):
    c, svc, pid, _ = env
    p = svc.get_project(pid)
    p["scene_state"]["placements"] = [{**box(x=3.6, z=.385), "size_m": [.1, .9, .6]}]
    svc._save_project(p)
    installed = put(env, body(state={"value": 980})).json()["door"]
    assert installed["limit"]["value"] == 570
    path = f"/api/projects/{pid}/selection"
    move = {"op": "move", "ids": ["block"], "delta_xz": [-.2, 0]}
    before = svc.get_project(pid)
    trial = c.post(path, json={**move, "dry_run": True})
    assert trial.status_code == 200 and trial.json()["applied"] is False
    assert svc.get_project(pid) == before
    moved = c.post(path, json=move)
    assert moved.status_code == 200 and moved.json()["applied"] is True, moved.text
    original_poses = moved.json()["before"]

    def check(limit):
        doors = saved(env)
        assert len(doors) == 1 and doors[0]["install_id"] == installed["install_id"]
        assert doors[0]["opening_id"] == "O1"
        assert doors[0]["limit"]["value"] == limit
        assert doors[0]["state"]["value"] <= limit

    check(370)
    for payload, limit in [
        ({"op": "turn", "ids": ["block"], "turn_rad": math.pi / 2}, 980),
        ({"op": "restore", "poses": original_poses}, 570),
        ({"op": "remove", "ids": ["block"]}, 980),
    ]:
        r = c.post(path, json=payload)
        assert r.status_code == 200 and r.json()["applied"] is True, r.text
        check(limit)
