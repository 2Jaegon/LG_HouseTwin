"""내 짐: 스캔한 가구·가전, 보유 가전, 치수로 만든 모의 가전을 계정에 모아 두고 다른 집에 다시 놓는다 (지예, 2026-12-22).

짐 목록은 집이 아니라 계정에 붙는다. 집에 놓은 짐은 꾸미기 가구처럼 놓이고, 어떤 짐인지(mine_id)와 이름(label)을 남긴다.
"""
import pytest
from api import main
from core.service import Service
from fastapi.testclient import TestClient

REAL = main.config.ROOT / "data" / "samples" / "ugscan_2026-11-18.usdz"
ME = {"email": "mine@example.com", "password": "pass-1234-word", "name": "지예", "role": "customer"}
FRIDGE = {"id": "b1", "kind": "custom", "category": "refrigerator", "label": "구매 예정 냉장고", "size_m": [0.912, 1.86, 0.93]}


@pytest.fixture
def c(tmp_path, monkeypatch):
    monkeypatch.setenv("USE_BLENDER", "0")
    svc = Service(storage=tmp_path / "st")
    main.app.dependency_overrides[main.get_service] = lambda: svc
    main.reset_login_limits()
    yield TestClient(main.app)
    main.app.dependency_overrides.clear()


@pytest.fixture
def auth(c):
    r = c.post("/api/auth/signup", json=ME)
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


@pytest.fixture
def pid(c):
    with open(REAL, "rb") as f:
        return c.post("/api/projects", files={"file": ("home.usdz", f)}, data={"scanned_by": "customer"}).json()["project_id"]


def test_new_account_has_no_belongings(c, auth):
    r = c.get("/api/me/belongings", headers=auth)
    assert r.status_code == 200, r.text
    assert r.json() == {"items": []}


def test_belongings_are_kept_on_the_account(c, auth):
    scanned = {"id": "b2", "kind": "scan", "category": "sofa", "label": "소파", "size_m": [2.1, 0.8, 0.95],
               "from": {"pid": "p1", "object_id": "o9", "home": "지금 사는 집"}}
    r = c.put("/api/me/belongings", headers=auth, json={"items": [FRIDGE, scanned]})
    assert r.status_code == 200, r.text

    got = c.get("/api/me/belongings", headers=auth).json()["items"]
    assert [i["id"] for i in got] == ["b1", "b2"]
    assert got[1]["from"]["object_id"] == "o9"


def test_guest_cannot_read_account_belongings(c):
    assert c.get("/api/me/belongings").status_code == 401


@pytest.mark.parametrize("bad", [
    {**FRIDGE, "size_m": [0, 1.8, 0.9]},          # 0 cm짜리 물건은 없다
    {**FRIDGE, "size_m": [9, 1.8, 0.9]},          # 집보다 큰 물건
    {**FRIDGE, "category": "spaceship"},          # 놓을 모양이 없는 종류
    {**FRIDGE, "label": "x" * 41},
])
def test_odd_belongings_are_refused(c, auth, bad):
    assert c.put("/api/me/belongings", headers=auth, json={"items": [bad]}).status_code == 422


def test_scanned_appliance_kinds_can_be_placed_as_belongings(c):
    skus = {i["sku"] for i in c.get("/api/decor").json()["items"]}
    for kind in ("refrigerator", "dishwasher", "oven", "stove", "washer_dryer", "television"):
        assert f"decor:{kind}" in skus


def test_placed_belonging_remembers_which_item_it_is(c, pid):
    spot = c.post(f"/api/projects/{pid}/auto-place", json={"sku": "decor:refrigerator", "size_m": FRIDGE["size_m"]}).json()["placement"]
    c.delete(f"/api/projects/{pid}/placements/{spot['placement_id']}")

    r = c.post(f"/api/projects/{pid}/placements", json={"sku": "decor:refrigerator", "center_xz": spot["center_xz"],
                                                        "yaw_rad": spot["yaw_rad"], "snap": False, "size_m": FRIDGE["size_m"],
                                                        "mine": {"id": "b1", "label": "구매 예정 냉장고"}})
    assert r.status_code == 200, r.text
    pl = r.json()["placement"]
    assert pl["mine_id"] == "b1" and pl["label"] == "구매 예정 냉장고"
    assert pl["size_m"] == pytest.approx(FRIDGE["size_m"])
    assert not pl.get("price_krw")  # 이미 가진 짐이라 살 것에 들어가지 않는다


def test_mine_is_only_for_furniture_shapes(c, pid):
    r = c.post(f"/api/projects/{pid}/placements", json={"sku": "G646GBB031", "center_xz": [0, 0], "mine": {"id": "b1", "label": "x"}})
    assert r.status_code == 422


def test_belonging_can_go_to_a_suitable_spot_too(c, pid):
    """'알맞은 자리에 놓기'로 놓아도 어떤 짐인지와 짐 크기가 그대로 남는다."""
    r = c.post(f"/api/projects/{pid}/auto-place", json={"sku": "decor:refrigerator", "size_m": FRIDGE["size_m"],
                                                         "mine": {"id": "b1", "label": "구매 예정 냉장고"}})
    assert r.status_code == 200, r.text
    pl = r.json()["placement"]
    assert pl["mine_id"] == "b1" and pl["label"] == "구매 예정 냉장고"
    assert pl["size_m"] == pytest.approx(FRIDGE["size_m"])
