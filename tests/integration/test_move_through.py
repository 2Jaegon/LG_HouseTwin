"""끌어서 벽 너머·문 자리에 놓은 가구는 화면에서 본 자리 그대로 저장된다 (docs/specs/collide.md).

화면은 벽 너머로 넘기고(moveThrough) check="end"로 보낸다. 서버는 도착 자리만 다시 본다.
"""
import math

import pytest
from fastapi.testclient import TestClient

from api import main
from core.service import Service
from worker.fixtures import BoxSpec, build_usdz

H, T, UP = 2.4, 0.1, math.pi / 2
# 6 × 4 m 집을 x = 3 칸막이가 둘로 나눈다. 칸막이에 1 m 문 (z 1.5 ~ 2.5)
HOUSE = [BoxSpec("Architecture/Walls/Wall0", (3.0, H / 2, 0.0), (6.0, H, T), 0),
         BoxSpec("Architecture/Walls/Wall1", (6.0, H / 2, 2.0), (4.0, H, T), 90),
         BoxSpec("Architecture/Walls/Wall2", (3.0, H / 2, 4.0), (6.0, H, T), 180),
         BoxSpec("Architecture/Walls/Wall3", (0.0, H / 2, 2.0), (4.0, H, T), 270),
         BoxSpec("Architecture/Walls/Wall4", (3.0, H / 2, 2.0), (4.0, H, T), 90),
         BoxSpec("Architecture/Doors/Door0", (3.0, 1.05, 2.0), (1.0, 2.1, T), 90)]


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("USE_BLENDER", "0")
    svc = Service(storage=tmp_path / "st")
    main.app.dependency_overrides[main.get_service] = lambda: svc
    c = TestClient(main.app)
    with open(build_usdz(tmp_path / "room.usdz", boxes=HOUSE), "rb") as f:
        pid = c.post("/api/projects", files={"file": ("home.usdz", f)}, data={"scanned_by": "customer"}).json()["project_id"]
    r = c.post(f"/api/projects/{pid}/placements", json={"sku": "decor:basecab", "center_xz": [1.0, 2.0], "yaw_rad": UP,
                                                       "snap": False, "slot": False, "size_m": [0.6, 0.85, 0.6]})
    assert r.status_code == 200, r.text
    i = r.json()["placement"]["placement_id"]

    def move(x, z):
        r = c.patch(f"/api/projects/{pid}/placements/{i}", json={"center_xz": [x, z], "snap": False, "slot": False, "check": "end"})
        assert r.status_code == 200, r.text
        return r.json()

    yield move
    main.app.dependency_overrides.clear()


def test_spot_across_the_wall_is_saved_as_dragged(home):
    out = home(4.5, 0.8)
    assert "blocked" not in out and out["placement"]["center_xz"] == pytest.approx([4.5, 0.8])


def test_spot_in_the_doorway_is_saved_as_dragged(home):
    out = home(3.0, 2.0)
    assert "blocked" not in out and out["placement"]["center_xz"] == pytest.approx([3.0, 2.0])


def test_spot_inside_the_wall_is_still_blocked(home):
    out = home(3.0, 0.8)
    assert out["blocked"]["kind"] == "wall"
    assert out["placement"]["center_xz"][0] == pytest.approx(3.0 - T / 2 - 0.3, abs=1e-3)
