"""일반 가구장 (지예 12-22): 크기가 정해진 장. 큰 가전을 넣어도 장이 커지지 않고 설치 판정을 그대로 보여 준다.

가전 맞춤장은 넣는 가전 설치 규격에 맞춰 장이 커진다. 일반 가구장은 시연에서 '이 장에는 이 가전이 안 들어가요'를
보여 주려고 만든 것이라, 어느 길(놓을 때 같이 넣기·장 위에 놓기·미리보기·크기 바꾸기)로 넣어도 크기를 지킨다.
"""
import pytest
from api import main
from core.service import Service
from fastapi.testclient import TestClient
from worker.plan_room import PlanRead, PlanWall

BIG_FRIDGE = "S834MEE111"  # 913 × 1790 × 913
WASH_TOWER = "WL21EGZU"    # 700 × 1890 × 830
SHOE_CARE = "SS4RHS60E"    # 380 × 1008 × 390


@pytest.fixture
def home(tmp_path):
    svc = Service(storage=tmp_path / "st")
    plan = PlanRead(readable=True, scale_from="dimensions", walls=[
        PlanWall(x1=0, y1=0, x2=6000, y2=0, exterior=True),
        PlanWall(x1=6000, y1=0, x2=6000, y2=5000, exterior=True),
        PlanWall(x1=6000, y1=5000, x2=0, y2=5000, exterior=True),
        PlanWall(x1=0, y1=5000, x2=0, y2=0, exterior=True)])
    pid = svc.create_project_from_plan(b"\x89PNG\r\n\x1a\n", "s.png", reader=lambda *a: plan)["project_id"]
    return svc, pid


def _inside(svc, pid, cab_id):
    return next(x for x in svc.get_project(pid)["scene_state"]["placements"] if x.get("in_cab") == cab_id)


def test_kind_is_listed_as_fixed_and_takes_big_appliances():
    from recommender.cabinet import kinds_list
    k = next(k for k in kinds_list() if k["kind"] == "furniture")
    assert k["label"] == "일반 가구장" and k["fixed"] is True
    assert {"refrigerator", "wash_tower", "washer", "styler", "kimchi_refrigerator", "shoe_care"} <= set(k["host"])
    # 가전 맞춤장 기본 종류는 그대로 (냉장고를 고르면 냉장고장이 먼저)
    assert [x["kind"] for x in kinds_list() if "refrigerator" in x["host"]][0] == "fridge"


def test_putting_a_big_fridge_in_keeps_the_size_and_says_no_fit(home):
    svc, pid = home
    cab = svc.add_cabinet(pid, "furniture", center_xz=[2, 0.4], yaw_rad=0)["placement"]
    size = dict(cab["cab"]["outer_mm"])
    assert size == {"w": 800, "h": 2100, "d": 600}
    out = svc.set_cabinet_appliance(pid, cab["placement_id"], BIG_FRIDGE, resize=True)["placement"]
    assert out["cab"]["outer_mm"] == size  # resize를 달라고 해도 안 커진다
    assert out["cab_check"]["verdict"] == "no_fit", out["cab_check"]
    assert "부족" in out["cab_check"]["summary"]
    assert _inside(svc, pid, cab["placement_id"])["verdict"] == "no_fit"


def test_placing_with_a_product_does_not_size_the_cabinet_to_it(home):
    svc, pid = home
    out = svc.add_cabinet(pid, "furniture", sku=WASH_TOWER, center_xz=[2, 0.4], yaw_rad=0)["placement"]
    assert out["cab"]["outer_mm"] == {"w": 800, "h": 2100, "d": 600}
    assert out["cab_check"]["verdict"] == "no_fit"


def test_preview_over_the_cabinet_does_not_grow_it(home):
    svc, pid = home
    cab = svc.add_cabinet(pid, "furniture", center_xz=[2, 0.4], yaw_rad=0)["placement"]
    r = svc.pose_check(pid, BIG_FRIDGE, cab["center_xz"], cab["yaw_rad"], False, None, None, 0, False,
                       strict=True, cabinet_id=cab["placement_id"])
    assert r["verdict"] == "no_fit", r["reasons"]


def test_a_small_appliance_is_not_blocked(home):
    svc, pid = home
    cab = svc.add_cabinet(pid, "furniture", center_xz=[2, 0.4], yaw_rad=0)["placement"]
    out = svc.set_cabinet_appliance(pid, cab["placement_id"], SHOE_CARE)["placement"]
    assert out["cab_check"]["verdict"] != "no_fit", out["cab_check"]
    assert "일반 가구장" in out["cab_check"]["scope"]


def test_resizing_with_an_appliance_inside_is_not_held_to_its_spec(home):
    """가전 맞춤장은 제품 규격보다 작아지지 않게 멈추지만, 일반 가구장은 고른 크기 그대로 (판정이 알린다)."""
    svc, pid = home
    cab = svc.add_cabinet(pid, "furniture", center_xz=[2, 0.4], yaw_rad=0)["placement"]
    svc.set_cabinet_appliance(pid, cab["placement_id"], SHOE_CARE)
    out = svc.set_cabinet(pid, cab["placement_id"], {"outer_mm": {"w": 400}})["placement"]
    assert out["cab"]["outer_mm"]["w"] == 400
    assert out["cab_check"]["verdict"] == "no_fit"


def test_api_accepts_the_kind(tmp_path):
    svc = Service(storage=tmp_path / "st")
    main.app.dependency_overrides[main.get_service] = lambda: svc
    try:
        c = TestClient(main.app)
        plan = PlanRead(readable=True, scale_from="dimensions", walls=[
            PlanWall(x1=0, y1=0, x2=5000, y2=0, exterior=True), PlanWall(x1=5000, y1=0, x2=5000, y2=4000, exterior=True),
            PlanWall(x1=5000, y1=4000, x2=0, y2=4000, exterior=True), PlanWall(x1=0, y1=4000, x2=0, y2=0, exterior=True)])
        pid = svc.create_project_from_plan(b"\x89PNG\r\n\x1a\n", "s.png", reader=lambda *a: plan)["project_id"]
        r = c.post(f"/api/projects/{pid}/cabinets", json={"kind": "furniture", "center_xz": [2, 0.4], "yaw_rad": 0})
        assert r.status_code == 200, r.text
        cab = r.json()["placement"]
        r = c.put(f"/api/projects/{pid}/cabinets/{cab['placement_id']}/appliance", json={"sku": BIG_FRIDGE, "resize": True})
        assert r.status_code == 200, r.text
        assert r.json()["placement"]["cab"]["outer_mm"]["w"] == 800
        assert r.json()["placement"]["cab_check"]["verdict"] == "no_fit"
    finally:
        main.app.dependency_overrides.clear()
