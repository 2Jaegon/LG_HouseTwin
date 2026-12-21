"""'배치하기'를 누르면 미리 보기를 띄울 자리 (auto-spot): auto-place와 같은 자리를 저장 없이 돌려준다."""
import pytest
from api import main
from core import config
from core.service import Service
from fastapi.testclient import TestClient

APT = config.ROOT / "data" / "samples" / "apt_living_kitchen.usdz"
KITCHEN = [[0, 0], [3, 0], [3, 4.6], [0, 4.6]]


@pytest.fixture
def c(tmp_path):
    s = Service(storage=tmp_path / "st")
    main.app.dependency_overrides[main.get_service] = lambda: s
    yield TestClient(main.app), s
    main.app.dependency_overrides.clear()


@pytest.fixture
def pid(c):
    cl, _ = c
    with open(APT, "rb") as f:
        return cl.post("/api/projects", files={"file": ("a.usdz", f)}, data={"scanned_by": "customer"}).json()["project_id"]


def spot(cl, pid, sku, **kw):
    r = cl.post(f"/api/projects/{pid}/auto-spot", json={"sku": sku, **kw})
    assert r.status_code == 200, r.text
    return r.json()


@pytest.mark.parametrize("sku", ["Y321GB3S", "DEE6BGE", "OLED65C5ENA", "65QNED65BBA"])
def test_spot_is_where_auto_place_puts_it_and_saves_nothing(c, pid, sku):
    cl, _ = c
    before = cl.get(f"/api/projects/{pid}").json()["scene_state"]["placements"]
    s = spot(cl, pid, sku)
    assert s["found"] and not s["direct"]
    assert cl.get(f"/api/projects/{pid}").json()["scene_state"]["placements"] == before
    placed = cl.post(f"/api/projects/{pid}/auto-place", json={"sku": sku}).json()["placement"]
    assert s["pose"]["center_xz"] == pytest.approx(placed["center_xz"], abs=1e-6)
    assert s["pose"]["yaw_rad"] == pytest.approx(placed["yaw_rad"], abs=1e-6)
    assert s["pose"]["wall_id"] == placed["wall_id"]
    assert s["verdict"] in ("fit", "conditional") and s["size_m"] == pytest.approx(placed["size_m"])


def test_wall_tv_spot_hangs_on_a_wall_at_eye_height(c, pid):
    cl, _ = c
    s = spot(cl, pid, "OLED65C5ENA")  # 벽걸이형
    assert s["found"]
    assert s["surface"] == {"kind": "wall", "id": s["pose"]["wall_id"]}
    assert s["base_m"] > 0.5 and s["how"] == "hang"


def test_floor_product_has_no_surface(c, pid):
    cl, _ = c
    s = spot(cl, pid, "DEE6BGE")
    assert s["found"] and s["surface"] is None and s["base_m"] == 0
    assert s["how"] in ("wall", "bay")


def test_spot_names_the_matching_area(c, pid):
    cl, _ = c
    r = cl.post(f"/api/projects/{pid}/zones", json={"purpose": "kitchen", "polygon_m": KITCHEN})
    assert r.status_code == 201, r.text
    s = spot(cl, pid, "Y321GB3S")
    assert s["area"]["kind"] == "in" and s["area"]["name"] == "주방"


def test_unknown_sku_is_404(c, pid):
    cl, _ = c
    assert cl.post(f"/api/projects/{pid}/auto-spot", json={"sku": "NOPE"}).status_code == 404


@pytest.mark.slow
@pytest.mark.parametrize("sku", ["27LX6TPGA", "32LX6BPGA"])
def test_stand_tv_goes_to_the_open_floor_when_the_walls_are_full(tmp_path, sku):
    """벽을 따라 빈 데가 없어도 방 가운데가 비면 스탠바이미는 거기 놓는다 (12-21 지예: 손으로는 놓이는데 '알맞은 자리에 놓기'는 못 찾았다고 함)."""
    from core import config as cfg
    s = Service(storage=tmp_path / "st")
    pid = s.create_project_from_usdz((cfg.ROOT / "data" / "samples" / "synthetic_room.usdz").read_bytes(), "a.usdz", None, "customer")["project_id"]
    prod = s._item(sku, None)
    for _ in range(40):  # 벽 쪽 자리를 같은 제품으로 다 채운다
        r = s._spot(s.get_room(pid), s.get_project(pid), prod)
        if r is None:
            break
        s.place_at(pid, sku, list(r.pose.center_xz), r.pose.yaw_rad, snap=False, wall_id=r.pose.wall_id)
    else:
        pytest.fail("벽 쪽 자리가 끝나지 않았다")
    assert s.auto_spot(pid, sku)["found"]
    placed = s.auto_place(pid, sku)["placement"]
    assert placed["verdict"] != "no_fit" and placed["wall_id"] is None
