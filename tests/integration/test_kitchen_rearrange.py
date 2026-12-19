"""하우니 주방 전체 재배치: 기존 가구·가전과 새 가전·빌트인을 한 배치안으로 함께 설계한다."""
import copy
import math
from collections import Counter

import pytest
from fastapi.testclient import TestClient

from api import main
from core.models import Room, RoomObject
from core.service import Service

FRIDGE, DW, COOK = "G646MEE021", "DUB61TBE", "BEI3HRBLE"
# 벽 1(z=0)에만 닿는 주방. 식탁이 벽 1 앞 통로를 막고 있다.
ZONE = [[0.3, 0], [5.7, 0], [5.7, 4.0], [0.3, 4.0]]
TABLE = RoomObject(object_id="table", category="table", position=(3.0, .37, .78), bbox_m={"w": 2.1, "h": .74, "d": .8})
# 주방 영역 밖 물건: 이번 설계에서 절대 움직이지 않는다
OUTSIDE = RoomObject(object_id="outside", category="storage", position=(1.0, .4, 4.25), bbox_m={"w": 1.0, "h": .8, "d": .4})


def _room(objects):
    points = [([0, 0], [6, 0]), ([6, 0], [6, 4.5]), ([6, 4.5], [0, 4.5]), ([0, 4.5], [0, 0])]
    return Room.model_validate({"walls": [{"wall_id": f"w{i+1}", "start": a, "end": b, "thickness_m": .1,
                                           "scanned": {"length_m": 6, "height_m": 2.4}}
                                          for i, (a, b) in enumerate(points)],
                                "floor": [[0, 0], [6, 0], [6, 4.5], [0, 4.5]],
                                "objects": [o.model_dump() for o in objects]})


def _home(tmp_path, objects, zone):
    service = Service(storage=tmp_path / "storage")
    sample = main.config.ROOT / "data/samples/synthetic_room.usdz"
    pid = service.create_project_from_usdz(sample.read_bytes(), "sample.usdz")["project_id"]
    service._save_room(pid, _room(objects))
    main.app.dependency_overrides[main.get_service] = lambda: service
    client = TestClient(main.app)
    zid = client.post(f"/api/projects/{pid}/zones", json={"purpose": "kitchen", "polygon_m": zone}).json()["zone_id"]
    return client, service, pid, zid


@pytest.fixture
def home(tmp_path):
    try:
        yield _home(tmp_path, [TABLE, OUTSIDE], ZONE)
    finally:
        main.app.dependency_overrides.clear()


def _fridge(service, pid, xz=(5.1, 2.2)):
    service.place_at(pid, FRIDGE, list(xz), yaw_rad=-math.pi / 2, snap=False)
    return next(p for p in service.get_project(pid)["scene_state"]["placements"] if p["sku"] == FRIDGE)


def _plans(client, pid, zid, new, existing=(), **extra):
    body = {"scope": "kitchen", "zone_id": zid, "skus": list(new), "furniture_review": True,
            "kitchen_check": {"new_skus": list(new), "answers": {},
                              "existing": {p["placement_id"]: {"sku": p["sku"], "mode": mode} for p, mode in existing}},
            **extra}
    response = client.post(f"/api/projects/{pid}/assembly/plans", json=body)
    assert response.status_code == 200, response.text
    return response.json()


def _preview(client, pid, candidate):
    return client.post(f"/api/projects/{pid}/assembly/candidates/preview",
                       json={"spec": candidate["spec"], "apps": candidate["apps"]}).json()


def _pose(service, pid, oid):
    o = next(o for o in service.get_room(pid).objects if o.object_id == oid)
    return [round(o.position[0], 3), round(o.position[2], 3)], round(o.yaw_rad, 4)


def test_table_moves_and_existing_fridge_keeps_identity_with_new_built_ins(home):
    client, service, pid, zid = home
    fridge = _fridge(service, pid)
    before = copy.deepcopy(service.get_project(pid)["scene_state"])
    result = _plans(client, pid, zid, [DW, COOK], [(fridge, "move")])
    assert result["candidates"], (result["note"], result.get("appliance_problems"))
    top = result["candidates"][0]
    summary = top["rearrangement"]
    moved = {x["id"]: x for x in summary["moved"]}
    assert moved["table"]["kind"] == "furniture" and moved["table"]["distance_m"] > 0
    assert moved[fridge["placement_id"]]["kind"] == "appliance" and moved[fridge["placement_id"]]["sku"] == FRIDGE
    assert Counter(x["sku"] for x in summary["added"] if x.get("sku")) == Counter([DW, COOK])
    assert any(x["kind"] == "built_in" for x in summary["added"])
    assert all(x["id"] != "outside" for x in summary["kept"])  # 영역 밖 물건은 이번 설계 대상이 아니다
    assert result["furniture_items"] == [{"id": "table", "label": "탁자", "keep": False}]

    preview = _preview(client, pid, top)
    assert preview["ok"], preview
    scene = preview["scene_state"]
    units = Counter(p["sku"] for p in scene["placements"] if not p.get("cab") and p["sku"] in {FRIDGE, DW, COOK})
    assert units == Counter([FRIDGE, DW, COOK])
    kept_fridge = next(p for p in scene["placements"] if p["placement_id"] == fridge["placement_id"])
    assert kept_fridge["sku"] == FRIDGE and kept_fridge.get("in_cab")
    assert scene["object_poses"]["table"]["center_xz"] == moved["table"]["center_xz"]
    assert "outside" not in scene.get("object_poses", {})
    assert service.get_project(pid)["scene_state"] == before


@pytest.mark.slow
def test_useful_rearrangement_beats_a_valid_layout_with_the_table_in_place(tmp_path):
    table = TABLE.model_copy(update={"position": (3.0, .37, 2.45)})
    try:
        client, service, pid, zid = _home(tmp_path, [table, OUTSIDE], ZONE)
        fridge = _fridge(service, pid)
        before = copy.deepcopy(service.get_project(pid)["scene_state"])
        locked = _plans(client, pid, zid, [DW, COOK], [(fridge, "move")], keep_objects=["table"])["candidates"]
        unlocked = _plans(client, pid, zid, [DW, COOK], [(fridge, "move")])["candidates"]
        assert locked and unlocked
        top = unlocked[0]
        assert top["assessment"]["rank_key"] < locked[0]["assessment"]["rank_key"]
        assert all(not (c.get("furniture_changes") or {}).get("moves") for c in locked)
        assert [x["object_id"] for x in top["furniture_changes"]["moves"]] == ["table"]
        assert not top["furniture_changes"]["hide"]
        assert any(not (c.get("furniture_changes") or {}).get("moves") for c in unlocked[1:])
        preview = _preview(client, pid, top)
        assert preview["ok"]
        scene = preview["scene_state"]
        assert set(scene["object_poses"]) == {"table"}
        units = [p for p in scene["placements"] if not p.get("cab")]
        assert Counter(p["sku"] for p in units) == Counter([FRIDGE, DW, COOK])
        assert any(p["placement_id"] == fridge["placement_id"] for p in units)
        assert service.get_project(pid)["scene_state"] == before
    finally:
        main.app.dependency_overrides.clear()


@pytest.mark.slow
def test_kept_table_never_moves_and_reports_why(home):
    client, service, pid, zid = home
    fridge = _fridge(service, pid)
    original = _pose(service, pid, "table")
    result = _plans(client, pid, zid, [DW, COOK], [(fridge, "move")], keep_objects=["table"])
    assert result["furniture_items"] == [{"id": "table", "label": "탁자", "keep": True}]
    for candidate in result["candidates"] + result["clear_plans"]:
        assert not (candidate.get("furniture_changes") or {}).get("moves")
        assert not (candidate.get("furniture_changes") or {}).get("hide")
    assert not result["candidates"] and not result["clear_plans"]
    assert result["note"] and (result["appliance_problems"] or result["adjustments"])
    assert _pose(service, pid, "table") == original


@pytest.mark.slow
def test_same_sku_as_existing_fridge_adds_a_second_unit(home):
    client, service, pid, zid = home
    fridge = _fridge(service, pid)
    service.place_at(pid, "decor:sink", [0.6, 4.1], yaw_rad=-math.pi / 2, snap=False)
    sink = next(p for p in service.get_project(pid)["scene_state"]["placements"] if p["sku"] == "decor:sink")
    result = _plans(client, pid, zid, [FRIDGE, DW, COOK], [(fridge, "keep")])
    assert result["candidates"], result["note"]
    top = result["candidates"][0]
    kept = {x["id"]: x for x in top["rearrangement"]["kept"]}
    assert kept[fridge["placement_id"]]["kind"] == "appliance"
    assert Counter(x["sku"] for x in top["rearrangement"]["added"] if x.get("sku")) == Counter([FRIDGE, DW, COOK])
    preview = _preview(client, pid, top)
    assert preview["ok"], preview
    placements = {p["placement_id"]: p for p in preview["scene_state"]["placements"]}
    fridges = [p for p in placements.values() if p["sku"] == FRIDGE and not p.get("cab")]
    assert len(fridges) == 2 and len({p["placement_id"] for p in fridges}) == 2
    assert placements[fridge["placement_id"]]["center_xz"] == fridge["center_xz"]
    assert placements[sink["placement_id"]]["center_xz"] == sink["center_xz"]
    assert "outside" not in preview["scene_state"].get("object_poses", {})


@pytest.mark.slow
def test_preview_apply_reload_undo_and_stale_candidate(home):
    client, service, pid, zid = home
    fridge = _fridge(service, pid)
    original = copy.deepcopy(service.get_project(pid)["scene_state"])
    top = _plans(client, pid, zid, [DW, COOK], [(fridge, "move")])["candidates"][0]
    assert _preview(client, pid, top)["ok"]
    assert service.get_project(pid)["scene_state"] == original  # 미리보기·취소는 저장 장면을 바꾸지 않는다
    url = f"/api/projects/{pid}/assembly/candidates/apply"
    applied = client.post(url, json={"spec": top["spec"], "apps": top["apps"]}).json()
    assert applied["assembly_result"]["ok"], applied.get("issues")
    saved = copy.deepcopy(service.get_project(pid)["scene_state"])
    reloaded = client.get(f"/api/projects/{pid}").json()["scene_state"]
    assert reloaded["object_poses"] == saved["object_poses"]
    assert {p["placement_id"]: p["center_xz"] for p in reloaded["placements"]} == \
        {p["placement_id"]: p["center_xz"] for p in saved["placements"]}
    assert client.post(f"/api/projects/{pid}/assembly/undo").status_code == 200
    restored = service.get_project(pid)["scene_state"]
    assert not restored.get("object_poses")
    assert {p["placement_id"]: p["center_xz"] for p in restored["placements"]} == \
        {p["placement_id"]: p["center_xz"] for p in original["placements"]}
    service.set_locked(pid, "table")
    stale = client.post(url, json={"spec": top["spec"], "apps": top["apps"]}).json()
    assert not stale["ok"] and stale["issues"][0]["code"] == "planning_stale"


@pytest.mark.slow
def test_connected_dishwasher_is_held_until_connections_are_confirmed(home):
    client, service, pid, zid = home
    service.place_at(pid, DW, [1.0, 3.6], yaw_rad=-math.pi / 2, snap=False)
    dw = next(p for p in service.get_project(pid)["scene_state"]["placements"] if p["sku"] == DW)
    result = _plans(client, pid, zid, [FRIDGE, COOK], [(dw, "move")])
    held, = result["held_existing"]
    assert (held["id"], held["sku"]) == (dw["placement_id"], DW) and "급배수" in held["reason"]
    assert result["candidates"], result["note"]
    top = result["candidates"][0]
    kept = {x["id"]: x for x in top["rearrangement"]["kept"]}
    assert "급배수" in kept[dw["placement_id"]]["reason"]
    assert any("급배수" in x for x in top["rearrangement"]["checks"])
    preview = _preview(client, pid, top)
    assert preview["ok"], preview
    unit = next(p for p in preview["scene_state"]["placements"] if p["placement_id"] == dw["placement_id"])
    assert unit["center_xz"] == dw["center_xz"] and not unit.get("in_cab")

    # 확인 질문 없이 reuse_ids만 바로 보내도 같은 보류 규칙을 거친다 (API 직접 호출)
    direct = client.post(f"/api/projects/{pid}/assembly/plans", json={
        "scope": "kitchen", "zone_id": zid, "skus": [FRIDGE, COOK, DW], "furniture_review": True,
        "reuse_ids": [dw["placement_id"]]}).json()
    assert [x["id"] for x in direct["held_existing"]] == [dw["placement_id"]]
    assert direct["candidates"], direct["note"]
    assert not any(x["id"] == dw["placement_id"] for x in direct["candidates"][0]["rearrangement"]["moved"])
    assert not direct["candidates"][0]["apps"].get("dishwasher")  # 보류한 식기세척기 대신 새 한 대를 넣지 않는다

    # 스캔에서 짐작한 연결은 확인이 아니다
    service.update_kitchen_planning_context(pid, {"site_checks": {"dishwasher_connections": {
        "state": "ok", "origin": "scan", "source": "스캔"}}})
    assert _plans(client, pid, zid, [FRIDGE, COOK], [(dw, "move")])["held_existing"]

    service.update_kitchen_planning_context(pid, {"site_checks": {"dishwasher_connections": {
        "state": "ok", "origin": "measured", "source": "현장 확인"}}})
    confirmed = _plans(client, pid, zid, [FRIDGE, COOK], [(dw, "move")])
    assert confirmed["held_existing"] == []
    assert any(x["id"] == dw["placement_id"] for x in confirmed["candidates"][0]["rearrangement"]["moved"])


@pytest.mark.slow
def test_furniture_turns_when_only_a_rotated_position_keeps_the_aisle(tmp_path):
    # 뒤쪽 왼편을 막는 큰 수납장(현재 자리 유지) 때문에 긴 식탁은 돌려야만 들어간다.
    wide = RoomObject(object_id="table", category="table", position=(2.1, .37, .78), bbox_m={"w": 2.4, "h": .74, "d": .8})
    block = RoomObject(object_id="block", category="storage", position=(1.15, .45, 3.3), bbox_m={"w": 1.7, "h": .9, "d": 1.9})
    try:
        client, service, pid, zid = _home(tmp_path, [wide, block], [[0.3, 0], [4.3, 0], [4.3, 4.3], [0.3, 4.3]])
        result = _plans(client, pid, zid, [FRIDGE, DW, COOK], keep_objects=["block"])
        candidate = next((c for c in result["candidates"] if (c.get("furniture_changes") or {}).get("moves")), None)
        assert candidate, (result["note"], result.get("clear_plans"))
        move, = candidate["furniture_changes"]["moves"]
        assert move["object_id"] == "table" and math.isclose(abs(move["yaw_rad"]), math.pi / 2, abs_tol=1e-6)
        assert candidate["rearrangement"]["moved"][0]["turned"] is True
        preview = _preview(client, pid, candidate)
        assert preview["ok"], preview
        assert math.isclose(preview["scene_state"]["object_poses"]["table"]["yaw_rad"], move["yaw_rad"])
    finally:
        main.app.dependency_overrides.clear()
