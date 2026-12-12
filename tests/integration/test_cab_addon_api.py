"""기존 맞춤장에 추가 부품·검사 공간 붙이기 → 저장·복원 (팀원 키트 1단계, recommender/cab_addons.py).

개발용 데모다: 서버 설정 CAB_ADDON_DEMO=1일 때만 붙일 수 있다. 치수는 표본이라 설치 가능을 말하지 않고,
검사 공간과 부품은 구매 목록·금액에 들어가지 않는다. 부품이 없는 장과 예전 프로젝트는 그대로다.
"""
import pytest
from api import main
from core.service import Service
from fastapi.testclient import TestClient

REAL = main.config.ROOT / "data" / "samples" / "ugscan_2026-11-18.usdz"


@pytest.fixture
def svc(tmp_path):
    return Service(storage=tmp_path / "st")


@pytest.fixture
def c(svc, monkeypatch):
    monkeypatch.setenv("CAB_ADDON_DEMO", "1")
    main.app.dependency_overrides[main.get_service] = lambda: svc
    yield TestClient(main.app)
    main.app.dependency_overrides.clear()


@pytest.fixture
def pid(c):
    with open(REAL, "rb") as f:
        pid = c.post("/api/projects", files={"file": ("home.usdz", f)}, data={"scanned_by": "customer"}).json()["project_id"]
    c.put(f"/api/projects/{pid}/objects/hidden", json={"hidden": True})
    return pid


def cab_of(c, pid, plid):
    return next(x for x in c.get(f"/api/projects/{pid}").json()["scene_state"]["placements"] if x["placement_id"] == plid)["cab"]


def add(c, pid, kind="drawer"):
    r = c.post(f"/api/projects/{pid}/cabinets", json={"kind": kind})
    assert r.status_code == 200, r.text
    return r.json()["placement"]["placement_id"]


def test_catalog_lists_the_twelve_parts_and_says_it_is_a_demo(c):
    r = c.get("/api/cabinet/addons").json()
    assert r["enabled"] is True and len(r["addons"]) == 12
    assert all(a["dimension_status"] == "demo" for a in r["addons"]) and "데모" in r["note"]


def test_attach_saves_and_restores_with_the_cabinet(c, pid, svc):
    plid = add(c, pid)
    before = cab_of(c, pid, plid)
    assert "addons" not in before and "addon_parts" not in before
    r = c.post(f"/api/projects/{pid}/cabinets/{plid}/addons", json={"addon": "04_drawer_box"})
    assert r.status_code == 200, r.text
    out = r.json()
    cab = out["placement"]["cab"]
    assert [a["addon"] for a in cab["addons"]] == ["04_drawer_box"] and cab["addons"][0]["host_id"] == plid
    assert cab["addon_parts"] and cab["reserved_volumes"] and cab["addon_motions"][0]["travel_mm"] == 450
    assert out["addon_review"]["status"] == "check"  # 표본 치수라 설치 가능이라고 하지 않는다
    assert {k: cab[k] for k in ("kind", "outer_mm", "parts", "finish")} == {k: before[k] for k in ("kind", "outer_mm", "parts", "finish")}
    again = Service(storage=svc.root)  # 서버를 다시 켜도 그대로
    saved = next(x for x in again.get_project(pid)["scene_state"]["placements"] if x["placement_id"] == plid)["cab"]
    assert saved["addons"] == cab["addons"] and saved["addon_parts"] == cab["addon_parts"]


def test_resizing_the_cabinet_keeps_the_part_and_moves_it_with_the_front(c, pid):
    plid = add(c, pid)
    c.post(f"/api/projects/{pid}/cabinets/{plid}/addons", json={"addon": "04_drawer_box"})
    first = cab_of(c, pid, plid)
    r = c.patch(f"/api/projects/{pid}/cabinets/{plid}", json={"outer_mm": {"d": 650}})
    assert r.status_code == 200, r.text
    cab = cab_of(c, pid, plid)
    assert cab["addons"] == first["addons"]
    z = lambda cb: next(p for p in cb["addon_parts"] if p["name"].endswith("outer_rail_left"))["box"][5]  # noqa: E731
    assert z(cab) - z(first) == 25  # 깊이가 50 mm 늘면 앞면이 25 mm 앞으로


def test_detach_removes_everything_and_leaves_the_cabinet_as_it_was(c, pid):
    plid = add(c, pid)
    before = cab_of(c, pid, plid)
    c.post(f"/api/projects/{pid}/cabinets/{plid}/addons", json={"addon": "04_drawer_box", "mirror": True})
    assert cab_of(c, pid, plid)["addons"][0]["mirror"] is True
    r = c.post(f"/api/projects/{pid}/cabinets/{plid}/addons", json={"addon": "04_drawer_box", "on": False})
    assert r.status_code == 200 and r.json()["addon_review"] == {"status": None, "checks": []}
    assert cab_of(c, pid, plid) == before


def test_wrong_host_unknown_part_and_twice_are_refused(c, pid):
    plid = add(c, pid)
    post = lambda body: c.post(f"/api/projects/{pid}/cabinets/{plid}/addons", json=body)  # noqa: E731
    assert post({"addon": "08_corner_carousel"}).status_code == 422  # 서랍장에는 못 붙인다
    assert post({"addon": "99_nope"}).status_code == 422
    assert post({"addon": "04_drawer_box", "extra": 1}).status_code == 422
    assert post({"addon": "04_drawer_box"}).status_code == 200
    assert post({"addon": "04_drawer_box"}).status_code == 422
    assert post({"addon": "09_worktop_support", "on": False}).status_code == 422  # 붙어 있지 않은 것은 못 뗀다
    assert len(cab_of(c, pid, plid)["addons"]) == 1  # 실패한 요청이 기존 기록을 지우지 않는다


def test_parts_and_spaces_are_not_bought_or_priced(c, pid):
    plid = add(c, pid)
    quote = lambda: c.get(f"/api/projects/{pid}/benefits/estimate").json()  # noqa: E731
    count = lambda: len(c.get(f"/api/projects/{pid}").json()["scene_state"]["placements"])  # noqa: E731
    q0, n0 = quote(), count()
    c.post(f"/api/projects/{pid}/cabinets/{plid}/addons", json={"addon": "04_drawer_box"})
    assert quote() == q0 and count() == n0  # 놓인 것이 늘지 않고 금액도 그대로
    assert all(v["purchasable"] is False for v in cab_of(c, pid, plid)["reserved_volumes"])


def test_off_by_default_outside_development(c, pid, monkeypatch):
    plid = add(c, pid)
    monkeypatch.delenv("CAB_ADDON_DEMO")
    assert c.get("/api/cabinet/addons").json()["enabled"] is False
    r = c.post(f"/api/projects/{pid}/cabinets/{plid}/addons", json={"addon": "04_drawer_box"})
    assert r.status_code == 422 and "개발용" in r.json()["detail"]
    assert "addons" not in cab_of(c, pid, plid)
