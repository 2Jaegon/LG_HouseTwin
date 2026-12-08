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
    candidate = next(x for x in r.json()["candidates"] if x["layout"] == "island")
    assert candidate["dining_reservation"]["mode"] == "separate"
    payload = {"spec": candidate["spec"], "apps": candidate["apps"]}
    preview = c.post(f"/api/projects/{pid}/assembly/candidates/preview", json=payload)
    assert preview.status_code == 200 and preview.json()["ok"], preview.text
    scene = preview.json()["scene_state"]
    assert scene["kitchen_assembly"]["dining_reservation"] == candidate["dining_reservation"]
    assert not any(x.get("sku") in {"decor:table", "decor:chair"} for x in scene["placements"])
    applied = c.post(f"/api/projects/{pid}/assembly/candidates/apply", json=payload)
    assert applied.status_code == 200 and applied.json()["ok"], applied.text
    assert svc.get_project(pid)["scene_state"]["kitchen_assembly"]["dining_reservation"] == scene["kitchen_assembly"]["dining_reservation"]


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
