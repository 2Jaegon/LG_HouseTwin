"""실제 API에서 DU 식세기 전면 검사와 host-child 방향·크기 보존."""
import math
import pytest
from fastapi.testclient import TestClient
from api import main
from core.service import Service
from core.models import Room


@pytest.fixture
def kitchen(tmp_path):
    svc = Service(storage=tmp_path / "st")
    pid = svc.create_project_from_usdz((main.config.ROOT / "data/samples/synthetic_room.usdz").read_bytes(), "sample.usdz")["project_id"]
    corners = [(0, 0), (6, 0), (6, 6), (0, 6)]
    svc._save_room(pid, Room.model_validate({"walls": [
        {"wall_id": f"w{i}", "start": a, "end": corners[(i+1)%4], "thickness_m": .1,
         "scanned": {"length_m": 6, "height_m": 2.4}} for i, a in enumerate(corners)], "floor": corners}))
    main.app.dependency_overrides[main.get_service] = lambda: svc
    try:
        yield TestClient(main.app), pid
    finally:
        main.app.dependency_overrides.clear()


def placements(c, pid):
    return c.get(f"/api/projects/{pid}").json()["scene_state"]["placements"]


def test_du_front_obstacle_is_blocked_and_turning_host_rechecks_child_without_scaling(kitchen):
    c, pid = kitchen
    created = c.post(f"/api/projects/{pid}/cabinets", json={"kind": "dishwasher", "sku": "DUE5BGL2E", "center_xz": [2, 2], "yaw_rad": 0})
    assert created.status_code == 200, created.text
    host = created.json()["placement"]
    app = next(x for x in placements(c, pid) if x.get("in_cab") == host["placement_id"])
    yaw = app["yaw_rad"]; distance = .567/2 + .1 + .3
    obstacle = c.post(f"/api/projects/{pid}/placements", json={"sku": "decor:basecab", "center_xz": [app["center_xz"][0]+math.cos(yaw)*distance, app["center_xz"][1]+math.sin(yaw)*distance], "yaw_rad": yaw, "snap": False})
    assert obstacle.status_code == 200, obstacle.text
    current = next(x for x in placements(c, pid) if x["placement_id"] == host["placement_id"])
    check = next(x for x in current["cab_check"]["checks"] if x["code"] == "door_front")
    assert check["status"] == "blocked" and check["need_mm"] == 590
    assert check["have_mm"] == pytest.approx(100, abs=2)
    moved = c.patch(f"/api/projects/{pid}/placements/{host['placement_id']}", json={"yaw_rad": yaw+math.pi, "snap": False})
    assert moved.status_code == 200, moved.text
    latest = placements(c, pid)
    host_now = next(x for x in latest if x["placement_id"] == host["placement_id"])
    children = [x for x in latest if x.get("in_cab") == host["placement_id"]]
    assert len(children) == 1 and children[0]["sku"] == "DUE5BGL2E"
    assert children[0]["size_m"] == pytest.approx([.598, .815, .567])
    assert children[0]["yaw_rad"] == pytest.approx(host_now["yaw_rad"])
    assert next(x for x in host_now["cab_check"]["checks"] if x["code"] == "door_front")["status"] == "ok"
