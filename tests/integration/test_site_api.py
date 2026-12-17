"""가전 자리 실측 API: 벽감에 넣은 냉장고 자리를 재면 3D(room)가 그 크기로 바뀌고 판정이 실측 기준으로 돈다. 지우면 처음으로."""
import math

import pytest
from fastapi.testclient import TestClient

from api import main
from core.models import Room, ScannedDims, Wall
from core.service import Service


def W(wid, a, b):
    return Wall(wall_id=wid, start=a, end=b, thickness_m=0.1, scanned=ScannedDims(length_m=round(math.dist(a, b), 3), height_m=2.4))


NICHE = Room(walls=[W("a", (0, 0), (1, 0)), W("nl", (1, 0), (1, -0.7)), W("nb", (1, -0.7), (2, -0.7)),
                    W("nr", (2, -0.7), (2, 0)), W("b", (2, 0), (4, 0)), W("c", (4, 0), (4, 3)),
                    W("d", (4, 3), (0, 3)), W("e", (0, 3), (0, 0))],
             floor=[(0, 0), (1, 0), (1, -0.7), (2, -0.7), (2, 0), (4, 0), (4, 3), (0, 3)])


@pytest.fixture
def home(tmp_path, monkeypatch):
    svc = Service(storage=tmp_path / "st")
    monkeypatch.setattr(svc, "_rebuild", lambda pid, *a, **k: {"project_id": pid, "scene_state": svc.get_project(pid)["scene_state"]})
    sample = main.config.ROOT / "data/samples/synthetic_room.usdz"
    pid = svc.create_project_from_usdz(sample.read_bytes(), "sample.usdz")["project_id"]
    svc._save_room(pid, NICHE)
    p = svc.get_project(pid)
    p["scene_state"]["hidden_objects"] = []
    svc._save_project(p)
    main.app.dependency_overrides[main.get_service] = lambda: svc
    with TestClient(main.app) as c:
        # 912 mm 냉장고(옆 여유 5 mm씩 → 922 mm 필요)를 0.9 m 벽감에 넣는다
        r = c.post(f"/api/projects/{pid}/placements", json={"sku": "DEMO-RF-02", "center_xz": [1.5, -0.24],
                                                              "yaw_rad": math.pi / 2, "snap": False})
        assert r.status_code in (200, 201), r.text
        yield c, svc, pid, r.json()["placement"]["placement_id"]
    main.app.dependency_overrides.clear()


def verdict(c, pid, plid):
    x = next(x for x in c.get(f"/api/projects/{pid}").json()["scene_state"]["placements"] if x["placement_id"] == plid)
    return x["verdict"], x.get("reasons") or []


def test_site_shows_the_niche_size_and_which_sizes_can_be_measured(home):
    c, _, pid, plid = home
    r = c.get(f"/api/projects/{pid}/placements/{plid}/site")
    assert r.status_code == 200, r.text
    s = r.json()
    assert (s["now"]["w_mm"], s["now"]["d_mm"], s["now"]["h_mm"]) == (900, 700, 2400)
    assert s["niche"] is True and s["measured"] is None


def test_measuring_wider_reshapes_the_walls_and_the_fridge_fits_then_undo_restores(home):
    c, svc, pid, plid = home
    assert verdict(c, pid, plid)[0] == "no_fit"
    before = c.get(f"/api/projects/{pid}/room").json()
    r = c.put(f"/api/projects/{pid}/placements/{plid}/site", json={"w_mm": 940})
    assert r.status_code == 200, r.text
    assert r.json()["now"]["w_mm"] == 940 and r.json()["measured"]["w_mm"] == 940
    room = c.get(f"/api/projects/{pid}/room").json()
    walls = {w["wall_id"]: w for w in room["walls"]}
    assert walls["nr"]["start"][0] == pytest.approx(2.02) and walls["nl"]["start"][0] == pytest.approx(0.98)  # 3D가 쓰는 벽 자체가 옮겨졌다
    assert walls["d"] == next(w for w in before["walls"] if w["wall_id"] == "d")
    v, reasons = verdict(c, pid, plid)
    assert v == "fit"  # 실측 여유 5 mm 기준 (스캔 기준 30 mm였으면 조건부)
    assert any(x["code"] == "site_measured" for x in reasons)
    # 원본 room.json은 그대로 (잰 값은 따로 둔다)
    assert svc._load_room(pid).wall("nr").start == (2, -0.7)

    r = c.delete(f"/api/projects/{pid}/placements/{plid}/site")
    assert r.status_code == 200, r.text
    assert c.get(f"/api/projects/{pid}/room").json() == before
    assert verdict(c, pid, plid)[0] == "no_fit"


def test_site_values_do_not_rescale_the_whole_house(home):
    c, svc, pid, plid = home
    c.put(f"/api/projects/{pid}/placements/{plid}/site", json={"w_mm": 930, "h_mm": 2350})
    p = svc.get_project(pid)
    assert not p["scene_state"].get("house_scale")
    assert all(w.measured is None for w in svc._load_room(pid).walls)


def test_deep_niche_keeps_the_same_spot_for_the_fridge(home):
    c, _, pid, plid = home
    r = c.put(f"/api/projects/{pid}/placements/{plid}/site", json={"w_mm": 1150, "d_mm": 950})
    assert r.status_code == 200, r.text
    now = r.json()["now"]
    assert (now["back"], now["w_mm"], now["d_mm"]) == ("nb", 1150, 950)
    assert c.get(f"/api/projects/{pid}/placements/{plid}/site").json()["measured"]["d_mm"] == 950


def test_a_value_that_cannot_be_this_spot_is_refused(home):
    c, _, pid, plid = home
    r = c.put(f"/api/projects/{pid}/placements/{plid}/site", json={"w_mm": 2500})
    assert r.status_code == 422
    r = c.put(f"/api/projects/{pid}/placements/{plid}/site", json={})
    assert r.status_code == 422


def test_spot_without_a_wall_behind_answers_plainly_instead_of_an_error(home):
    # 방 한가운데 놓은 가전: 잴 자리가 없다. 고를 때마다 조회하니 오류(422)가 아니라 '없음'으로 답한다
    c, _, pid, _ = home
    r = c.post(f"/api/projects/{pid}/placements", json={"sku": "DEMO-RF-02", "center_xz": [2.5, 1.5], "yaw_rad": 0.785, "snap": False})
    plid = r.json()["placement"]["placement_id"]
    r = c.get(f"/api/projects/{pid}/placements/{plid}/site")
    assert r.status_code == 200, r.text
    assert r.json() == {"placement_id": plid, "available": False}
    assert c.put(f"/api/projects/{pid}/placements/{plid}/site", json={"w_mm": 900}).status_code == 422


def test_an_empty_niche_can_be_measured_from_its_back_wall(home):
    c, svc, pid, plid = home
    c.delete(f"/api/projects/{pid}/placements/{plid}")
    r = c.get(f"/api/projects/{pid}/walls/nb/site", params={"x": 1.5, "y": -0.3})
    assert r.status_code == 200, r.text
    s = r.json()
    assert s["wall_id"] == "nb" and s["niche"] is True and (s["now"]["w_mm"], s["now"]["d_mm"]) == (900, 700)
    r = c.put(f"/api/projects/{pid}/walls/nb/site", json={"at": [1.5, -0.3], "w_mm": 950})
    assert r.status_code == 200, r.text
    assert r.json()["now"]["w_mm"] == 950
    walls = {w["wall_id"]: w for w in c.get(f"/api/projects/{pid}/room").json()["walls"]}
    assert walls["nr"]["start"][0] == pytest.approx(2.025)
    r = c.delete(f"/api/projects/{pid}/walls/nb/site", params={"x": 1.5, "y": -0.3})
    assert r.status_code == 200 and r.json()["measured"] is None
    assert not svc.get_project(pid)["scene_state"].get("site_measures")


def test_a_wall_point_without_a_spot_is_refused(home):
    c, _, pid, _ = home
    r = c.get(f"/api/projects/{pid}/walls/zz/site", params={"x": 1.5, "y": 1.0})
    assert r.status_code == 404 and r.json()["detail"] != "Not Found"  # 라우트가 없는 404가 아니라 벽이 없다는 404


def test_widening_the_niche_moves_the_fridge_to_its_middle(home):
    c, svc, pid, plid = home
    p = svc.get_project(pid)
    svc._find_placement(p, plid)["center_xz"] = [1.47, -0.24]  # 벽감 가운데에서 3 cm 비켜 놓였다
    svc._save_project(p)
    c.put(f"/api/projects/{pid}/placements/{plid}/site", json={"w_mm": 940})
    x = next(x for x in svc.get_project(pid)["scene_state"]["placements"] if x["placement_id"] == plid)
    assert x["center_xz"] == [pytest.approx(1.5), pytest.approx(-0.24)]
    assert verdict(c, pid, plid)[0] == "fit"


# ---- 설치 판정 흐름 (recommender/install_flow.py): 빌트인 룩 냉장고 = 실측 대상 ----
def flow(c, pid, plid):
    x = next(x for x in c.get(f"/api/projects/{pid}").json()["scene_state"]["placements"] if x["placement_id"] == plid)
    return x.get("measure")


def test_niche_fridge_is_a_measure_target_held_until_measured(home):
    c, _, pid, plid = home
    m = flow(c, pid, plid)
    assert m == {"need": "built_in", "done": False, "stage": "hold"}  # 1차 판정(모델 치수)이 안 맞아 배치 보류


def test_measuring_gives_the_final_verdict(home):
    c, _, pid, plid = home
    c.put(f"/api/projects/{pid}/placements/{plid}/site", json={"w_mm": 940})
    assert flow(c, pid, plid) == {"need": "built_in", "done": True, "stage": "ready"}  # 최종 적합 → 구매 검토
    c.put(f"/api/projects/{pid}/placements/{plid}/site", json={"w_mm": 905})
    assert flow(c, pid, plid)["stage"] == "final_hold"  # 잰 자리에도 안 맞음 → 구매 보류
    c.delete(f"/api/projects/{pid}/placements/{plid}/site")
    assert flow(c, pid, plid)["done"] is False


def test_open_floor_fridge_goes_straight_to_review(home):
    c, _, pid, _ = home
    r = c.post(f"/api/projects/{pid}/placements", json={"sku": "DEMO-RF-02", "center_xz": [3.0, 1.5],
                                                          "yaw_rad": 0, "snap": False})
    m = flow(c, pid, r.json()["placement"]["placement_id"])
    assert m["need"] is None and m["done"] is False  # 벽에서 떨어져 잴 자리가 없다: 1차 판정이 그대로 단계


def test_site_info_shows_where_to_measure(home):
    c, _, pid, plid = home
    s = c.get(f"/api/projects/{pid}/placements/{plid}/site").json()
    keys = [g["key"] for g in s["guide"]]
    assert keys == ["w_mm", "h_mm", "d_mm"]  # 벽감이라 셋 다
    w = s["guide"][0]
    assert 1.0 < w["xz"][0] < 2.0 and -0.7 < w["xz"][1] < 0  # 벽감 안 폭 자리
