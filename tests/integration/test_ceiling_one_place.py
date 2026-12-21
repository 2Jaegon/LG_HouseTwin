"""천장 높이는 한 곳(PUT /ceiling, 벽 고치기)에서만 고친다. 그 값이 조명·커튼뿐 아니라 맞춤장 천장 마감과 후드에도 그대로 쓰여야 한다."""
import pytest
from fastapi.testclient import TestClient

from api import main
from core.models import Room
from core.service import Service


@pytest.fixture
def home(tmp_path):
    svc = Service(storage=tmp_path / "storage")
    pid = "ceil_one"
    svc.db.put("project", pid, svc._new_project(pid, "천장 한 곳", {"source": "synthetic", "room_json": "room.json"}, None))
    points = [(0, 0), (8, 0), (8, 6), (0, 6)]
    room = Room.model_validate({"walls": [{"wall_id": f"w{i}", "start": a, "end": b, "thickness_m": .1,
                                         "scanned": {"length_m": 8 if i % 2 == 0 else 6, "height_m": 2.6}}
                                        for i, (a, b) in enumerate(zip(points, points[1:] + points[:1]))], "floor": points})
    svc._save_room(pid, room)
    main.app.dependency_overrides[main.get_service] = lambda: svc
    try:
        yield TestClient(main.app), svc, pid
    finally:
        main.app.dependency_overrides.clear()


def ceilings(ss):
    return [x["cab"]["ceiling_finish"]["ceiling"] for x in ss["placements"] if x.get("cab") and x["cab"].get("ceiling_finish")]


def test_house_ceiling_drives_cabinet_finish_and_clears_back_to_scan(home):
    c, svc, pid = home
    spec = {"wall_id": "w0", "absolute": True, "rows": {"base": [{"preset": "tall_pantry", "s_mm": 500}]}}
    r = c.post(f"/api/projects/{pid}/runs", json=spec)
    assert r.status_code == 200, r.text
    assert {x["mm"] for x in ceilings(r.json()["scene_state"])} == {2600}

    r = c.put(f"/api/projects/{pid}/ceiling", json={"base_mm": 2450, "base_source": "measured", "base_confirmed": True})
    assert r.status_code == 200, r.text
    got = ceilings(r.json()["scene_state"])
    assert got and all(x["mm"] == 2450 and x["confirmed"] for x in got)

    r = c.put(f"/api/projects/{pid}/ceiling", json={"base_mm": None})
    assert r.status_code == 200, r.text
    assert {x["mm"] for x in ceilings(r.json()["scene_state"])} == {2600}


def test_old_kitchen_ceiling_shows_as_house_ceiling(home):
    c, svc, pid = home
    p = svc.get_project(pid)
    p["scene_state"]["kitchen"] = {"ceiling_mm": 2380}
    svc.db.put("project", pid, p)
    base = c.get(f"/api/projects/{pid}/ceiling").json()["base"]
    assert base["mm"] == 2380 and base["confirmed"] is True


def test_run_save_with_kitchen_ceiling_moves_house_ceiling(home):
    c, svc, pid = home
    spec = {"wall_id": "w0", "absolute": True, "kitchen": {"ceiling_mm": 2420}, "rows": {"base": [{"preset": "tall_pantry", "s_mm": 500}]}}
    assert c.post(f"/api/projects/{pid}/runs", json=spec).status_code == 200
    base = c.get(f"/api/projects/{pid}/ceiling").json()["base"]
    assert base["mm"] == 2420 and base["confirmed"] is True
