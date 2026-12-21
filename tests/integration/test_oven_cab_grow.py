"""오븐장에 광파오븐을 넣을 때 (시연 리허설 12-21).

광파오븐 MLJ39WW는 공식 빌트인 기준이 없어 장 판정은 '판정 불가'지만, LGE.COM 설치환경(옆 100 mm)이 모자라면
가전 판정은 '안 들어가요'다. 새로 짠 장이면 장 판정만이 아니라 가전 판정이 '안 들어가요'일 때도 장을 제품 규격대로 키운다.
"""
import pytest
from core.service import Service
from worker.plan_room import PlanRead, PlanWall

OVEN = "MLJ39WW"  # 540 × 325 × 523, 옆 100·위 200·뒤 100 mm


@pytest.fixture
def home(tmp_path):
    svc = Service(storage=tmp_path / "st")
    plan = PlanRead(readable=True, scale_from="dimensions", walls=[
        PlanWall(x1=0, y1=0, x2=6000, y2=0, exterior=True),
        PlanWall(x1=6000, y1=0, x2=6000, y2=5000, exterior=True),
        PlanWall(x1=6000, y1=5000, x2=0, y2=5000, exterior=True),
        PlanWall(x1=0, y1=5000, x2=0, y2=0, exterior=True)])
    pid = svc.create_project_from_plan(b"\x89PNG\r\n\x1a\n", "s.png", reader=lambda *a: plan)["project_id"]
    svc.create_zone(pid, "kitchen", [[0, 0], [6, 0], [6, 4], [0, 4]])
    host = svc.add_cabinet(pid, "fridge", center_xz=[2, 0.4], yaw_rad=0)["placement"]
    oven = svc.add_cabinet_beside(pid, host["placement_id"], "oven_tall", side=1)["placement"]
    assert oven["cab"]["outer_mm"]["w"] == 600  # 기본 폭: 540 + 옆 여유 100 × 2가 안 들어간다
    return svc, pid, oven


def test_preview_grows_a_new_cabinet_when_the_oven_side_clearance_is_short(home):
    svc, pid, oven = home
    r = svc.pose_check(pid, OVEN, oven["center_xz"], oven["yaw_rad"], False, None, None, 0, False,
                       strict=True, cabinet_id=oven["placement_id"])
    assert r["verdict"] != "no_fit", r["reasons"]
    assert not any(x["code"].startswith("appliance_site_ventilation") for x in r["reasons"])
    # 미리보기는 저장하지 않는다
    assert svc.get_project(pid)["scene_state"]["placements"][1]["cab"]["outer_mm"]["w"] == 600


@pytest.mark.parametrize("side", [1, -1])
def test_attaching_an_oven_cabinet_grown_to_the_product_keeps_clear_of_the_host(home, side):
    """붙이기(정면도): 화면이 기본 폭 600 mm로 자리를 잡아 보내면 서버가 제품 규격대로 776 mm로 키운다.
    키운 만큼 기준 장 반대쪽으로 늘어나야 기준 장과 겹치지 않는다 (리허설: '다른 제품과 겹침', 옆 여유 0 mm)."""
    import math
    svc, pid, _ = home
    host = svc.add_cabinet(pid, "fridge", center_xz=[4.5, 0.4], yaw_rad=0)["placement"]
    ux, uz = math.cos(host["yaw_rad"] - math.pi / 2), math.sin(host["yaw_rad"] - math.pi / 2)
    step = side * (host["size_m"][0] + 0.6) / 2
    c = [host["center_xz"][0] + ux * step, host["center_xz"][1] + uz * step]
    oven = svc.add_cabinet(pid, "oven_tall", sku=OVEN, center_xz=c, yaw_rad=host["yaw_rad"],
                           outer_mm={"w": 600, "h": 2300, "d": host["cab"]["outer_mm"]["d"]}, join=host["placement_id"])["placement"]
    assert oven["cab"]["outer_mm"]["w"] == 776
    pls = {x["placement_id"]: x for x in svc.get_project(pid)["scene_state"]["placements"]}
    for pl in (pls[host["placement_id"]], pls[oven["placement_id"]]):
        assert not [r for r in pl.get("reasons") or [] if r["code"] == "overlaps_placement"], pl["reasons"]
    app = next(x for x in pls.values() if x.get("in_cab") == oven["placement_id"])
    assert app["verdict"] != "no_fit", app["reasons"]


def test_putting_in_reports_the_appliance_no_fit_so_the_screen_can_grow_the_cabinet(home):
    """화면(putInCab)은 resize 없이 넣어 본 결과에서 장 판정 또는 가전 판정이 '안 들어가요'면 키워서 다시 넣는다."""
    svc, pid, oven = home
    r = svc.set_cabinet_appliance(pid, oven["placement_id"], OVEN)
    app = next(x for x in r["scene_state"]["placements"] if x.get("in_cab") == oven["placement_id"])
    assert r["placement"]["cab_check"]["verdict"] != "no_fit" and app["verdict"] == "no_fit"
    r = svc.set_cabinet_appliance(pid, oven["placement_id"], OVEN, resize=True)
    app = next(x for x in r["scene_state"]["placements"] if x.get("in_cab") == oven["placement_id"])
    assert app["verdict"] != "no_fit", app["reasons"]
    assert r["placement"]["cab"]["outer_mm"]["w"] >= 540 + 2 * 100 + 36
    # 붙여 둔 장이 커져도 기준 장(냉장고장)과 겹치지 않는다
    for pl in r["scene_state"]["placements"]:
        assert not [x for x in pl.get("reasons") or [] if x["code"] == "overlaps_placement"], (pl["placement_id"], pl["reasons"])
