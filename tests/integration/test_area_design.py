"""한 영역 설계: 채팅 해석, 사본 미리보기, 영역 적용과 최신 조건 검증."""
import copy
import importlib.util
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from api import main
from core.service import Service

_spec = importlib.util.spec_from_file_location("area_plan_fixture", Path(__file__).with_name("test_spaces_builtin.py"))
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)


@pytest.fixture
def env(tmp_path):
    svc = Service(storage=tmp_path / "st")
    plan = _mod.rect(8000, 4500, [{"type": "door", "wall": 3, "offset_mm": 600, "width_mm": 900}])
    pid = svc.create_project_from_plan(b"\x89PNG\r\n\x1a\n", "areas.png", reader=lambda *a: plan)["project_id"]
    # Use only the registered zones created for this scenario.
    for z in svc.list_zones(pid):
        svc.delete_zone(pid, z["zone_id"])
    kitchen = svc.create_zone(pid, "kitchen", [[0, 0], [3.7, 0], [3.7, 4.5], [0, 4.5]], name="주방")
    living = svc.create_zone(pid, "living", [[4, 0], [8, 0], [8, 4.5], [4, 4.5]], name="거실")
    main.app.dependency_overrides[main.get_service] = lambda: svc
    with TestClient(main.app) as client:
        yield svc, client, pid, kitchen, living
    main.app.dependency_overrides.clear()


def draft(c, pid, prompt, **data):
    r = c.post(f"/api/projects/{pid}/assist", json={"prompt": prompt, "design": {"area_first": True, **data}})
    assert r.status_code == 200, r.text
    return r.json()


def preview(c, pid, zid, action="finishes", **data):
    r = c.post(f"/api/projects/{pid}/design/area/preview", json={"zone_id": zid, "action": action, **data})
    assert r.status_code == 200, r.text
    return r.json()


def apply(c, pid, zid, fp, action="finishes", **data):
    return c.post(f"/api/projects/{pid}/design/area/apply", json={"zone_id": zid, "action": action, "expected_fingerprint": fp, **data})


FIN = {"wall": {"id": "w_lx_diamant_plaster", "tone": "#C08E73"}, "floor": {"id": "f_dongwha_kang_linea"}}


def test_unique_area_word_selects_registered_id_and_never_trusts_client_metadata(env):
    svc, c, pid, kitchen, living = env
    before = svc.get_project(pid)
    d = draft(c, pid, "주방을 꾸며줘", zones=[{"zone_id": "fake", "name": "주방", "purpose": "kitchen"}])
    assert d["patch"]["zone_id"] == kitchen["zone_id"]
    assert d["patch"]["zone_purpose"] == "kitchen"
    assert svc.get_project(pid) == before
    d = draft(c, pid, "좋아", zone_id=living["zone_id"], zone_purpose="kitchen", zone_name="거짓 주방")
    assert d["ask"]["key"] not in ("scope", "appliances", "construction")


def test_duplicate_names_multi_space_and_empty_zones_require_explicit_selection(env):
    svc, c, pid, kitchen, living = env
    for x in (4, 6):
        svc.create_zone(pid, "bedroom", [[x, 1], [x + 1, 1], [x + 1, 3], [x, 3]], name="방")
    d = draft(c, pid, "방을 꾸며줘")
    assert not d["patch"].get("zone_id") and d["ask"]["key"] == "zone"
    assert "고르" in d["message"] or "선택" in d["message"]
    assert not draft(c, pid, "주방 거실 꾸며줘")["patch"].get("zone_id")
    for z in svc.list_zones(pid):
        svc.delete_zone(pid, z["zone_id"])
    d = draft(c, pid, "주방 꾸며줘")
    assert not d["patch"].get("zone_id") and "영역 표시" in d["message"]


def test_kitchen_no_appliances_and_bedroom_are_not_forced_to_kitchen_questions(env):
    svc, c, pid, kitchen, living = env
    d = draft(c, pid, "가전 없이 가구와 마감만", zone_id=kitchen["zone_id"])
    assert d["patch"]["no_appliances"] is True
    assert d["ask"]["key"] not in ("scope", "appliances", "construction")
    z = svc.create_zone(pid, "bedroom", [[4, 1], [6, 1], [6, 3], [4, 3]], name="아이 방")
    d = draft(c, pid, "좋아", zone_id=z["zone_id"])
    assert d["ask"]["key"] not in ("scope", "appliances", "construction")
    assert "싱크" not in d["message"]


@pytest.mark.parametrize("prompt", ["새 가전을 추천해 줘", "식기세척기 추천해 줘"])
def test_assist_opens_recommendations_without_changing_project(env, prompt):
    svc, c, pid, kitchen, living = env
    before = copy.deepcopy(svc.get_project(pid))
    got = draft(c, pid, prompt, zone_id=kitchen["zone_id"])
    assert got["ask"]["key"] == "appliance_selection"
    assert got["patch"]["recommend"] is True
    assert svc.get_project(pid) == before
    rec = c.post(f"/api/projects/{pid}/assembly/recommendations", json={"scope": "kitchen", "zone_id": kitchen["zone_id"]})
    assert rec.status_code == 200, rec.text
    assert rec.json()["revision"]
    assert all(r["status"] == "check" for r in rec.json()["recommendations"])
    follow = draft(c, pid, "좋아", zone_id=kitchen["zone_id"], appliance_mode="recommend", asked="appliance_selection")
    assert follow["ask"]["key"] == "appliance_selection"
    assert svc.get_project(pid) == before


def test_preview_is_read_only_apply_only_selected_finishes_and_undo(env):
    svc, c, pid, kitchen, living = env
    p = svc.get_project(pid)
    p["scene_state"]["room_finishes"] = {kitchen["zone_id"]: {"id": "before", "tone": "#FFFFFF"}}
    p["scene_state"]["materials"]["wall"] = "#AABBCC"
    svc._save_project(p)
    before = copy.deepcopy(svc.get_project(pid))
    got = preview(c, pid, living["zone_id"], finishes=FIN)
    assert got["ok"] is True and got["fingerprint"] and got["zone_id"] == living["zone_id"]
    assert svc.get_project(pid) == before
    assert got["scene_state"]["room_finishes"][kitchen["zone_id"]] == before["scene_state"]["room_finishes"][kitchen["zone_id"]]
    r = apply(c, pid, living["zone_id"], got["fingerprint"], finishes=FIN)
    assert r.status_code == 200 and r.json()["ok"], r.text
    after = svc.get_project(pid)["scene_state"]
    assert after["room_finishes"][living["zone_id"]]["tone"] == "#C08E73"
    for key in ("placements", "materials", "kitchen", "wall_colors"):
        assert after.get(key) == before["scene_state"].get(key)
    svc.assembly_undo(pid)
    undone = svc.get_project(pid)["scene_state"]
    assert undone.get("room_finishes") == before["scene_state"].get("room_finishes")
    assert undone.get("room_floors") == before["scene_state"].get("room_floors")


@pytest.mark.parametrize("change", ["zone", "deleted", "scene", "request"])
def test_stale_or_different_preview_cannot_be_applied(env, change):
    svc, c, pid, kitchen, living = env
    zid = living["zone_id"]
    got = preview(c, pid, zid, finishes=FIN)
    kwargs = {"finishes": FIN}
    if change == "zone":
        svc.update_zone(pid, zid, polygon_m=[[4.2, 0], [8, 0], [8, 4.5], [4.2, 4.5]])
    elif change == "deleted":
        svc.delete_zone(pid, zid)
    elif change == "scene":
        p = svc.get_project(pid)
        p["scene_state"]["materials"]["floor"] = "#ABCDEF"
        svc._save_project(p)
    else:
        kwargs = {"finishes": {"wall": {"id": "w_lx_diamant_plaster"}}}
    before = svc.get_project(pid)
    r = apply(c, pid, zid, got["fingerprint"], **kwargs)
    assert r.status_code in (404, 409, 422) or r.json().get("ok") is False
    assert svc.get_project(pid) == before


def test_living_tv_storage_keeps_originals_and_is_inside_selected_area(env):
    svc, c, pid, kitchen, living = env
    before = svc.get_project(pid)
    got = preview(c, pid, living["zone_id"], "tv_storage", finishes=FIN)
    assert got["ok"], got
    assert svc.get_project(pid) == before
    old_ids = {x["placement_id"] for x in before["scene_state"]["placements"]}
    new = [x for x in got["scene_state"]["placements"] if x["placement_id"] not in old_ids]
    assert new and all(x["cab"]["preset"].startswith("tv") for x in new)
    from core.kitchen_area import polygon_inside, foot
    assert all(polygon_inside(foot(x), living["polygon_m"], tol=.02) for x in new)
    r = apply(c, pid, living["zone_id"], got["fingerprint"], "tv_storage", finishes=FIN)
    assert r.status_code == 200 and r.json()["ok"], r.text
    after = svc.get_project(pid)["scene_state"]
    assert after.get("kitchen") == before["scene_state"].get("kitchen")
    assert (after.get("hidden_objects") or []) == (before["scene_state"].get("hidden_objects") or [])
    assert after.get("materials") == before["scene_state"].get("materials")
    svc.assembly_undo(pid)
    assert svc.get_project(pid)["scene_state"]["placements"] == before["scene_state"]["placements"]


def test_no_living_auto_placement_in_bedroom_and_concave_body_is_rejected(env):
    svc, c, pid, kitchen, living = env
    z = svc.create_zone(pid, "bedroom", [[4, 1], [6, 1], [6, 3], [4, 3]], name="방")
    r = c.post(f"/api/projects/{pid}/design/area/preview", json={"zone_id": z["zone_id"], "action": "tv_storage"})
    assert r.status_code == 422 or not r.json().get("ok", True)
    from core.kitchen_area import polygon_inside
    from core.service_area_design import inside_placement
    poly = [[4, 0], [8, 0], [8, 1], [6, 1], [6, 4], [4, 4]]
    x = {"center_xz": [6, 2], "size_m": [3, .5, 1], "yaw_rad": 0}
    assert not inside_placement(x, poly)


def test_apply_requires_preview_fingerprint_and_rejects_wrong_finish_kind(env):
    svc, c, pid, kitchen, living = env
    r = c.post(f"/api/projects/{pid}/design/area/apply", json={"zone_id": living["zone_id"], "action": "finishes", "finishes": FIN})
    assert r.status_code == 422
    r = c.post(f"/api/projects/{pid}/design/area/preview", json={"zone_id": living["zone_id"], "action": "finishes", "finishes": {"wall": {"id": "f_dongwha_kang_linea"}}})
    assert r.status_code == 422 or not r.json().get("ok", True)


@pytest.mark.parametrize("field", ["clear_objects", "reuse_ids"])
def test_kitchen_cannot_hide_or_reuse_an_object_outside_its_zone(env, monkeypatch, field):
    svc, c, pid, kitchen, living = env
    from core.models import RoomObject
    room = svc.get_room(pid).model_copy(deep=True)
    room.objects.append(RoomObject(object_id="outside", category="storage", bbox_m={"w": .5, "h": 1, "d": .5}, position=(6, .5, 2)))
    p = svc.get_project(pid)
    p["scene_state"]["placements"].append({"placement_id": "outside", "sku": "decor:table", "center_xz": [6, 2], "size_m": [.5, 1, .5], "yaw_rad": 0})
    spec = {"scope": "kitchen", "zone_id": kitchen["zone_id"], "walls": [], field: ["outside"]}
    # A passing geometry engine cannot legitimize an out-of-area source object.
    monkeypatch.setattr(svc, "_try_spec", lambda *a: ({"ok": True, "blocking": [], "issues": []}, copy.deepcopy(p)))
    monkeypatch.setattr(svc, "_kitchen_install_review", lambda *a, **kw: {"status": "ok"})
    bad, *_ = svc._candidate_scene(room, p, spec, {})
    assert bad and bad[0]["code"] == "out_of_area"


def test_kitchen_cannot_replace_a_run_in_another_area_and_legacy_wall_stays_available(env, monkeypatch):
    svc, c, pid, kitchen, living = env
    p = svc.get_project(pid)
    x = {"placement_id": "kept", "sku": "decor:table", "center_xz": [6, 2], "size_m": [1, 1, 1], "yaw_rad": 0}
    p["scene_state"]["placements"].append(x)
    q = copy.deepcopy(p)
    q["scene_state"]["placements"] = []
    monkeypatch.setattr(svc, "_try_spec", lambda *a: ({"ok": True, "blocking": [], "issues": []}, q))
    monkeypatch.setattr(svc, "_kitchen_install_review", lambda *a, **kw: {"status": "ok"})
    room = svc.get_room(pid)
    bad, *_ = svc._candidate_scene(room, p, {"scope": "kitchen", "zone_id": kitchen["zone_id"], "walls": []}, {})
    assert bad and bad[0]["code"] == "out_of_area"
    bad, *_ = svc._candidate_scene(room, p, {"scope": "wall", "walls": []}, {})
    assert bad is None


def test_space_summary_and_explicit_wall_request_share_the_selected_area(env):
    svc, c, pid, kitchen, living = env
    d = draft(c, pid, "좋아", scope="space", zone_id=living["zone_id"])
    assert d["ask"]["key"] == "interests"
    d = draft(c, pid, "이 벽에 냉장고장을 놓아줘", zone_id=kitchen["zone_id"])
    assert d["patch"]["needs_wall"] is True
    assert d["patch"].get("scope") != "wall"
    assert "needs_wall" not in draft(c, pid, "화이트 벽지를 보고 싶어", zone_id=living["zone_id"])["patch"]
    r = c.post(f"/api/projects/{pid}/assist", json={"prompt": "좋아", "design": {"scope": "space"}})
    assert r.status_code == 422


def test_area_questions_can_be_skipped_without_repeating_them(env):
    svc, c, pid, kitchen, living = env
    d = draft(c, pid, "나중에 확인할게요", zone_id=living["zone_id"], interests=["tv_storage"], asked="priority")
    assert d["patch"]["skipped"] == ["priority"] and d["ask"]["key"] == "finish"
    d = draft(c, pid, "나중에 확인할게요", zone_id=living["zone_id"], interests=["tv_storage"], skipped=["priority"], asked="finish")
    assert d["ask"] is None


def test_living_does_not_hide_a_blocking_existing_cabinet(env):
    svc, c, pid, kitchen, living = env
    from core.models import RoomObject
    room = svc._load_room(pid).model_copy(deep=True)
    room.objects.append(RoomObject(object_id="keep_storage", category="storage", bbox_m={"w": 4, "h": 2.4, "d": 4.5}, position=(6, 1.2, 2.25)))
    svc._save_room(pid, room)
    before = svc.get_project(pid)
    got = preview(c, pid, living["zone_id"], "tv_storage")
    assert got["ok"] is False and got["installation_status"] == "blocked"
    assert got["issues"] and svc.get_project(pid) == before


def test_living_never_changes_kitchen_objects_or_finishes(env):
    svc, c, pid, kitchen, living = env
    p = svc.get_project(pid)
    p["scene_state"]["placements"].append({"placement_id": "kitchen_table", "sku": "decor:table", "center_xz": [2, 2],
        "size_m": [1, .75, 1], "yaw_rad": 0, "zone_id": kitchen["zone_id"]})
    p["scene_state"]["room_floors"] = {kitchen["zone_id"]: {"id": "keep", "tone": "#FFFFFF"}}
    svc._save_project(p)
    before = svc.get_project(pid)
    got = preview(c, pid, living["zone_id"], "tv_storage", finishes=FIN)
    assert got["ok"], got
    assert next(x for x in got["scene_state"]["placements"] if x["placement_id"] == "kitchen_table")["center_xz"] == [2, 2]
    assert got["scene_state"]["room_floors"][kitchen["zone_id"]] == before["scene_state"]["room_floors"][kitchen["zone_id"]]
    assert got["installation_status"] == "check"


def test_duplicate_room_chat_choice_resolves_its_id_and_unrelated_words_do_not_switch(env):
    svc, c, pid, kitchen, living = env
    for x in (4, 6):
        svc.create_zone(pid, "bedroom", [[x, 1], [x + 1, 1], [x + 1, 3], [x, 3]], name="방")
    choices = draft(c, pid, "방 꾸미기")["ask"]["choices"]
    target = next(x for x in choices if x["label"].startswith("방 ·"))
    got = draft(c, pid, target["say"])
    assert got["patch"].get("zone_id") == target["zone_id"]
    assert "zone_id" not in draft(c, pid, "방향은 그대로", zone_id=living["zone_id"])["patch"]


def test_stale_tv_preview_is_rejected_after_a_neighbor_moves(env):
    svc, c, pid, kitchen, living = env
    got = preview(c, pid, living["zone_id"], "tv_storage")
    assert got["ok"]
    p = svc.get_project(pid)
    p["scene_state"]["object_poses"] = {"neighbor": {"center_xz": [4, 2], "yaw_rad": 0}}
    svc._save_project(p)
    r = apply(c, pid, living["zone_id"], got["fingerprint"], "tv_storage")
    assert r.status_code == 409


@pytest.mark.parametrize("action", ["finishes", "tv_storage"])
def test_area_apply_preserves_existing_kitchen_assembly_identity(env, action):
    svc, c, pid, kitchen, living = env
    from recommender.assembly import new_assembly
    p = svc.get_project(pid)
    p["scene_state"]["kitchen_assembly"] = new_assembly("keep_kitchen_assembly")
    svc._save_project(p)
    before = copy.deepcopy(svc.get_project(pid)["scene_state"]["kitchen_assembly"])
    got = preview(c, pid, living["zone_id"], action, finishes=FIN)
    assert got["ok"]
    r = apply(c, pid, living["zone_id"], got["fingerprint"], action, finishes=FIN)
    assert r.status_code == 200 and r.json()["ok"], r.text
    assert svc.get_project(pid)["scene_state"]["kitchen_assembly"] == before


def test_living_apply_preserves_an_actual_installed_kitchen(env):
    svc, c, pid, kitchen, living = env
    plans = svc.assembly_plans(pid, "kitchen", None, ["G646MEE021"], zone_id=kitchen["zone_id"], reuse_ids=[])
    assert plans["candidates"], plans
    cand = plans["candidates"][0]
    result = svc.assembly_apply_candidate(pid, cand["spec"], cand["apps"], True)
    assert result.get("ok", True), result
    before = copy.deepcopy(svc.get_project(pid)["scene_state"])
    got = preview(c, pid, living["zone_id"], "tv_storage", finishes=FIN)
    assert got["ok"], got
    r = apply(c, pid, living["zone_id"], got["fingerprint"], "tv_storage", finishes=FIN)
    assert r.status_code == 200 and r.json()["ok"], r.text
    after = svc.get_project(pid)["scene_state"]
    for key in ("kitchen", "kitchen_assembly", "materials"):
        assert after.get(key) == before.get(key)
    by = {x["placement_id"]: x for x in after["placements"]}
    for old in before["placements"]:
        for key in ("sku", "center_xz", "yaw_rad", "size_m", "cab", "in_cab"):
            assert by[old["placement_id"]].get(key) == old.get(key)


def test_raw_dining_remains_generic_in_actual_assist_and_cannot_get_tv_auto(env):
    svc, c, pid, kitchen, living = env
    z = svc.create_zone(pid, "dining", [[4, 1], [6, 1], [6, 3], [4, 3]], name="식사 자리")
    before = copy.deepcopy(svc.get_zone(pid, z["zone_id"]))
    out = draft(c, pid, "식사 자리를 꾸며줘")
    assert out["patch"]["zone_id"] == z["zone_id"]
    assert out["patch"]["zone_purpose"] == "dining"
    assert out["ask"]["key"] == "interests" and "침대" not in str(out["ask"])
    r = c.post(f"/api/projects/{pid}/design/area/preview", json={"zone_id": z["zone_id"], "action": "tv_storage"})
    assert r.status_code == 422
    assert svc.get_zone(pid, z["zone_id"]) == before


def test_kitchen_candidate_finishes_share_its_preview_apply_and_undo(env):
    svc, c, pid, kitchen, living = env
    p = svc.get_project(pid)
    p["scene_state"]["room_finishes"] = {living["zone_id"]: {"id": "w_lx_diamant_plaster", "tone": "#C08E73"}}
    p["scene_state"]["room_floors"] = {living["zone_id"]: {"id": "f_dongwha_kang_linea", "tone": "#E2CDB0"}}
    p["scene_state"]["materials"] = {"wall": "#ABCDEF", "floor": "#FEDCBA"}
    svc._save_project(p)
    plans = svc.assembly_plans(pid, "kitchen", None, ["G646MEE021"], zone_id=kitchen["zone_id"], reuse_ids=[])
    assert plans["candidates"], plans
    cand = copy.deepcopy(plans["candidates"][0])
    cand["spec"]["area_finishes"] = FIN
    before = copy.deepcopy(svc.get_project(pid)["scene_state"])
    body = {"spec": cand["spec"], "apps": cand["apps"]}
    r = c.post(f"/api/projects/{pid}/assembly/candidates/preview", json=body)
    assert r.status_code == 200 and r.json()["ok"], r.text
    shown = r.json()["scene_state"]
    assert shown["room_finishes"][kitchen["zone_id"]] == {"id": "w_lx_diamant_plaster", "tone": "#C08E73"}
    assert shown["room_floors"][kitchen["zone_id"]]["id"] == "f_dongwha_kang_linea"
    for key in ("room_finishes", "room_floors"):
        assert shown[key][living["zone_id"]] == before[key][living["zone_id"]]
    assert svc.get_project(pid)["scene_state"] == before
    r = c.post(f"/api/projects/{pid}/assembly/candidates/apply", json=body)
    assert r.status_code == 200 and r.json().get("ok", True), r.text
    after = svc.get_project(pid)["scene_state"]
    for key in ("room_finishes", "room_floors"):
        assert after[key] == shown[key]
    assert after["materials"] == before["materials"]
    svc.assembly_undo(pid)
    undone = svc.get_project(pid)["scene_state"]
    for key in ("placements", "room_finishes", "room_floors", "materials", "kitchen_assembly"):
        assert undone.get(key) == before.get(key)


@pytest.mark.parametrize("scope,has_zone", [("wall", False), ("wall", True), ("kitchen", False)])
def test_candidate_finishes_without_a_selected_kitchen_are_rejected(env, monkeypatch, scope, has_zone):
    svc, c, pid, kitchen, living = env
    spec = {"scope": scope, "walls": [], "area_finishes": FIN}
    if has_zone:
        spec["zone_id"] = kitchen["zone_id"]
    p = svc.get_project(pid)
    monkeypatch.setattr(svc, "_try_spec", lambda *a: ({"ok": True, "blocking": [], "issues": []}, copy.deepcopy(p)))
    monkeypatch.setattr(svc, "_kitchen_install_review", lambda *a, **kw: {"status": "ok"})
    from core.service import Invalid
    try:
        bad, *_ = svc._candidate_scene(svc.get_room(pid), p, spec, {})
    except Invalid:
        pass
    else:
        assert bad and bad[0]["code"] == "out_of_area"
    assert svc.get_project(pid) == p


def test_floating_area_has_no_paintable_wall_but_its_floor_is_supported(env):
    svc, c, pid, kitchen, living = env
    zone = svc.create_zone(pid, "other", [[4.5, 1], [5.5, 1], [5.5, 2], [4.5, 2]], name="열린 공간")
    before = copy.deepcopy(svc.get_project(pid))
    r = c.post(f"/api/projects/{pid}/design/area/preview", json={"zone_id": zone["zone_id"], "action": "finishes", "finishes": {"wall": FIN["wall"]}})
    assert r.status_code == 422 and "벽" in r.json()["detail"], r.text
    assert svc.get_project(pid) == before
    got = preview(c, pid, zone["zone_id"], finishes={"floor": FIN["floor"]})
    assert got["ok"] and got["scene_state"]["room_floors"][zone["zone_id"]]["id"] == FIN["floor"]["id"]
    assert svc.get_project(pid) == before


@pytest.mark.parametrize("kind", ["wall", "floor"])
def test_covered_large_area_finishes_are_explicitly_unsupported(env, kind):
    svc, c, pid, kitchen, living = env
    zone = svc.create_zone(pid, "other", [[0, 0], [8, 0], [8, 4.5], [0, 4.5]], name="큰 영역")
    before = copy.deepcopy(svc.get_project(pid))
    r = c.post(f"/api/projects/{pid}/design/area/preview", json={"zone_id": zone["zone_id"], "action": "finishes", "finishes": {kind: FIN[kind]}})
    assert r.status_code == 422 and "하위 영역" in r.json()["detail"], r.text
    assert svc.get_project(pid) == before


def test_kitchen_candidate_cannot_claim_finishes_for_a_covered_large_area(env):
    svc, c, pid, kitchen, living = env
    zone = svc.create_zone(pid, "kitchen", [[0, 0], [8, 0], [8, 4.5], [0, 4.5]], name="큰 주방")
    plans = svc.assembly_plans(pid, "kitchen", None, ["G646MEE021"], zone_id=zone["zone_id"], reuse_ids=[])
    assert plans["candidates"], plans
    cand = plans["candidates"][0]
    cand["spec"]["area_finishes"] = {"floor": FIN["floor"]}
    before = copy.deepcopy(svc.get_project(pid))
    r = c.post(f"/api/projects/{pid}/assembly/candidates/preview", json={"spec": cand["spec"], "apps": cand["apps"]})
    assert r.status_code == 422 and "하위 영역" in r.json()["detail"], r.text
    assert svc.get_project(pid) == before


@pytest.mark.parametrize("finishes", [None, {}])
def test_tv_without_finish_selection_does_not_require_paint_support(env, finishes):
    svc, c, pid, kitchen, living = env
    zone = svc.create_zone(pid, "living", [[0, 0], [8, 0], [8, 4.5], [0, 4.5]], name="큰 거실")
    got = preview(c, pid, zone["zone_id"], "tv_storage", **({"finishes": finishes} if finishes is not None else {}))
    assert got["ok"], got["issues"]
    assert not got["scene_state"].get("room_finishes") and not got["scene_state"].get("room_floors")


def test_kitchen_plans_read_zones_once_per_request(env, monkeypatch):
    """미리보기 만들기 한 번에 배치안을 백 번 넘게 따져 보는데, 그때마다 영역을 DB에서 다시 읽어
    운영(원격 DB)에서 5~11초 걸렸다. 한 요청 안에서는 영역을 한 번만 읽고 결과는 그대로여야 한다."""
    svc, c, pid, kitchen, living = env
    before = svc.assembly_plans(pid, "kitchen", None, ["G646MEE021"], zone_id=kitchen["zone_id"], reuse_ids=[])
    calls = []
    real = svc.list_zones
    monkeypatch.setattr(svc, "list_zones", lambda p: calls.append(p) or real(p))
    after = svc.assembly_plans(pid, "kitchen", None, ["G646MEE021"], zone_id=kitchen["zone_id"], reuse_ids=[])
    assert len(calls) <= 2, len(calls)
    assert after == before
    # 요청이 끝나면 다시 최신 영역을 읽는다 (영역을 고친 뒤 미리보기가 옛 영역을 쓰면 안 된다)
    svc.assembly_plans(pid, "kitchen", None, ["G646MEE021"], zone_id=kitchen["zone_id"], reuse_ids=[])
    assert len(calls) >= 2
