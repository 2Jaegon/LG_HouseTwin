"""배치 미리보기의 '벽에 붙이기' (align-spot): 놓인 제품의 벽에 붙이기(auto-align)와 같은 자리를 저장 없이 돌려준다.
예전에는 화면에서 20 cm 안의 벽만 찾아서, 벽 가까이 있어도(옆면이 벽 쪽이거나 정수기·식탁처럼 끌 때 안 붙는 것) '옮긴 뒤 누르라'고만 했다."""
import math

import pytest
from api import main
from core import config
from core.service import Service
from fastapi.testclient import TestClient

APT = config.ROOT / "data" / "samples" / "apt_living_kitchen.usdz"
FRIDGE = "Y321GB3S"


@pytest.fixture
def c(tmp_path):
    s = Service(storage=tmp_path / "st")
    main.app.dependency_overrides[main.get_service] = lambda: s
    yield TestClient(main.app)
    main.app.dependency_overrides.clear()


@pytest.fixture
def pid(c):
    with open(APT, "rb") as f:
        p = c.post("/api/projects", files={"file": ("a.usdz", f)}, data={"scanned_by": "customer"}).json()["project_id"]
    c.put(f"/api/projects/{p}/objects/hidden", json={"hidden": True})
    return p


def _near_long_wall(c, pid, inward_m):
    room = c.get(f"/api/projects/{pid}/files/room.json").json()
    xs = [p[0] for w in room["walls"] for p in (w["start"], w["end"])]
    zs = [p[1] for w in room["walls"] for p in (w["start"], w["end"])]
    mid = [(min(xs) + max(xs)) / 2, (min(zs) + max(zs)) / 2]
    long = max(room["walls"], key=lambda w: math.dist(w["start"], w["end"]))
    wm = [(long["start"][0] + long["end"][0]) / 2, (long["start"][1] + long["end"][1]) / 2]
    k = inward_m / math.dist(wm, mid)
    return [wm[0] + (mid[0] - wm[0]) * k, wm[1] + (mid[1] - wm[1]) * k], long


def align(c, pid, sku, at, yaw, **kw):
    r = c.post(f"/api/projects/{pid}/align-spot", json={"sku": sku, "center_xz": at, "yaw_rad": yaw, **kw})
    assert r.status_code == 200, r.text
    return r.json()


@pytest.mark.parametrize("yaw", [0.3, math.pi / 2])
def test_align_spot_is_where_placed_align_goes_and_saves_nothing(c, pid, yaw):
    at, _ = _near_long_wall(c, pid, 0.9)  # 벽에서 90 cm: 끌 때 붙는 거리(20 cm)보다 멀다
    before = c.get(f"/api/projects/{pid}").json()["scene_state"]["placements"]
    s = align(c, pid, FRIDGE, at, yaw)
    assert s["found"]
    assert c.get(f"/api/projects/{pid}").json()["scene_state"]["placements"] == before
    pl = c.post(f"/api/projects/{pid}/placements", json={"sku": FRIDGE, "center_xz": at, "yaw_rad": yaw, "snap": False}).json()["placement"]
    moved = c.post(f"/api/projects/{pid}/placements/{pl['placement_id']}/auto-align").json()["placement"]
    assert s["pose"]["center_xz"] == pytest.approx(moved["center_xz"], abs=1e-6)
    assert s["pose"]["yaw_rad"] == pytest.approx(moved["yaw_rad"], abs=1e-6)
    assert s["pose"]["wall_id"] == moved["wall_id"]


def test_side_facing_wall_still_goes_to_that_wall(c, pid):
    at, long = _near_long_wall(c, pid, 0.5)
    s = align(c, pid, FRIDGE, at, 0.0)
    assert s["found"] and s["pose"]["wall_id"] == long["wall_id"]


def test_decor_furniture_aligns_too(c, pid):
    at, long = _near_long_wall(c, pid, 0.7)
    s = align(c, pid, "decor:table", at, 0.4, size_m=[1.4, 0.75, 0.8])
    assert s["found"] and s["pose"]["wall_id"] == long["wall_id"]


def test_unknown_sku_is_404(c, pid):
    assert c.post(f"/api/projects/{pid}/align-spot", json={"sku": "NOPE", "center_xz": [1, 1], "yaw_rad": 0}).status_code == 404
