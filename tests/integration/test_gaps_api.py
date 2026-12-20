"""남는 틈 표시와 빈틈에 맞추기: 빌트인 옆에 장을 짜 넣을 때 쓰는 API."""
import math

import pytest
from api import main
from core.models import Room
from core.service import Service
from fastapi.testclient import TestClient

REAL = main.config.ROOT / "data" / "samples" / "ugscan_2026-11-18.usdz"
FRIDGE = "G646GBB031"  # 핏 앤 맥스: 옆 4 mm, 위 9 mm (LGE.COM)


@pytest.fixture
def c(tmp_path):
    svc = Service(storage=tmp_path / "st")
    main.app.dependency_overrides[main.get_service] = lambda: svc
    yield TestClient(main.app)
    main.app.dependency_overrides.clear()


@pytest.fixture
def pid(c):
    with open(REAL, "rb") as f:
        return c.post("/api/projects", files={"file": ("home.usdz", f)}, data={"scanned_by": "customer"}).json()["project_id"]


def beside(pl, dist, w):
    """pl 오른쪽(폭 축 +)으로 틈 dist(m)를 두고 폭 w인 것을 놓을 가운데 자리."""
    ux, uz = math.cos(pl["yaw_rad"] - math.pi / 2), math.sin(pl["yaw_rad"] - math.pi / 2)
    step = pl["size_m"][0] / 2 + dist + w / 2
    return [pl["center_xz"][0] + ux * step, pl["center_xz"][1] + uz * step]


def check(c, pid, pl):
    r = c.post(f"/api/projects/{pid}/pose-check", json={"sku": pl["sku"], "center_xz": pl["center_xz"], "yaw_rad": pl["yaw_rad"],
                                                        "snap": False, "placement_id": pl["placement_id"],
                                                        **({"size_m": pl["size_m"]} if pl["sku"].startswith("decor:") else {})})
    assert r.status_code == 200, r.text
    return r.json()


def test_pose_check_reports_gaps_with_lge_clearance(c, pid):
    pl = c.post(f"/api/projects/{pid}/auto-place", json={"sku": FRIDGE}).json()["placement"]
    g = check(c, pid, pl)["gaps"]
    assert {"left", "right", "back", "top"} <= g.keys()
    assert g["left"]["need_mm"] == 4 and g["right"]["need_mm"] == 4 and g["top"]["need_mm"] == 9
    assert g["back"]["need_mm"] is None
    assert g["top"]["mm"] > 0


def test_cabinet_too_close_shows_short_gap_on_both(c, pid):
    fr = c.post(f"/api/projects/{pid}/auto-place", json={"sku": FRIDGE}).json()["placement"]
    size = [0.6, 2.0, 0.6]
    r = c.post(f"/api/projects/{pid}/placements", json={"sku": "decor:tallcab", "center_xz": beside(fr, 0.002, 0.6),
                                                         "yaw_rad": fr["yaw_rad"], "snap": False, "size_m": size})
    assert r.status_code == 200, r.text
    cab = r.json()["placement"]
    g = check(c, pid, fr)["gaps"]["right"]
    assert g["ref"] == cab["placement_id"] and g["mm"] == pytest.approx(2, abs=0.6) and g["ok"] is False
    g2 = check(c, pid, cab)["gaps"]["left"]
    assert g2["ref"] == fr["placement_id"] and g2["need_mm"] == 4 and g2["ok"] is False
    # 판정도 같이 안 들어감으로 바뀐다 (이격 부족)
    state = c.get(f"/api/projects/{pid}").json()["scene_state"]["placements"]
    assert next(x for x in state if x["placement_id"] == fr["placement_id"])["verdict"] == "no_fit"


def test_fit_gap_stretches_cabinet_and_keeps_required_clearance(c, pid):
    fr = c.post(f"/api/projects/{pid}/auto-place", json={"sku": FRIDGE}).json()["placement"]
    cab = c.post(f"/api/projects/{pid}/placements", json={"sku": "decor:tallcab", "center_xz": beside(fr, 0.15, 0.4),
                                                           "yaw_rad": fr["yaw_rad"], "snap": False, "size_m": [0.4, 2.0, 0.6]}).json()["placement"]
    before = check(c, pid, cab)["gaps"]
    r = c.post(f"/api/projects/{pid}/placements/{cab['placement_id']}/fit-gap")
    assert r.status_code == 200, r.text
    after_pl = r.json()["placement"]
    assert after_pl["size_m"][0] == pytest.approx(0.4 + (before["left"]["mm"] - 4 + before["right"]["mm"] - (before["right"]["need_mm"] or 0)) / 1000, abs=2e-3)
    g = check(c, pid, after_pl)["gaps"]
    assert g["left"]["mm"] == pytest.approx(4, abs=0.6) and g["left"]["ok"] is True
    assert g["right"]["mm"] == pytest.approx(g["right"]["need_mm"] or 0, abs=0.6)
    state = c.get(f"/api/projects/{pid}").json()["scene_state"]["placements"]
    assert next(x for x in state if x["placement_id"] == fr["placement_id"])["verdict"] != "no_fit"


def test_fit_gap_only_for_furniture(c, pid):
    fr = c.post(f"/api/projects/{pid}/auto-place", json={"sku": FRIDGE}).json()["placement"]
    assert c.post(f"/api/projects/{pid}/placements/{fr['placement_id']}/fit-gap").status_code == 422


def test_preview_uses_requested_model_at_the_same_pose_without_saving(c, pid):
    url = f"/api/projects/{pid}"
    before = c.get(url).json()["scene_state"]["placements"]
    pose = {"center_xz": [1.0, 1.0], "yaw_rad": math.pi / 2, "snap": False, "slot": False}
    for sku, top, side in ((FRIDGE, 9, 4), ("T873MEE111", 20, 50), ("X323MEF", None, None)):
        for strict in (False, True):
            response = c.post(f"{url}/pose-check", json={**pose, "sku": sku, "strict": strict})
            assert response.status_code == 200, response.text
            gaps = response.json()["gaps"]
            assert gaps["top"]["need_mm"] == top
            assert gaps["right"]["need_mm"] == gaps["left"]["need_mm"] == side
    assert c.get(url).json()["scene_state"]["placements"] == before


@pytest.fixture
def model_room(c):
    svc = main.app.dependency_overrides[main.get_service]()
    scan = (main.config.ROOT / "data" / "samples" / "synthetic_room.usdz").read_bytes()
    project = svc.create_project_from_usdz(scan, "gaps.usdz")
    pid = project["project_id"]
    corners = [[0, 0], [4, 0], [4, 4], [0, 4]]
    walls = [
        {"wall_id": f"test-wall-{i}", "start": a, "end": b, "thickness_m": 0.1,
         "scanned": {"length_m": math.dist(a, b), "height_m": 2.6}}
        for i, (a, b) in enumerate(zip(corners, corners[1:] + corners[:1]))
    ]
    svc._save_room(pid, Room.model_validate({"walls": walls, "floor": corners}))
    return f"/api/projects/{pid}"


@pytest.mark.parametrize("sku,depth,need", [
    ("F24WDLPR", 0.830, 580), ("DUE6BGE", 0.567, 590), ("DEE6BGE", 0.567, 590),
])
@pytest.mark.parametrize("strict", [False, True])
def test_visible_front_clearance_tracks_exact_pose(c, model_room, sku, depth, need, strict):
    required = {"sku": sku, "yaw_rad": math.pi / 2, "snap": False, "slot": False, "strict": strict}
    for gap in (350, 150, 800):
        response = c.post(f"{model_room}/pose-check", json={
            **required, "center_xz": [2, 3.95 - depth / 2 - gap / 1000],
        })
        assert response.status_code == 200, response.text
        result = response.json()
        front = result["gaps"]["front"]
        assert front["mm"] == pytest.approx(gap)
        assert front["need_mm"] == need
        assert front["ref"] == "test-wall-2"
        assert front["ok"] is (gap >= need)
        assert result["gaps"]["passage"]["need_mm"] == 600
        reasons = {reason["code"] for reason in result["reasons"]}
        assert ("front_blocked" in reasons) is (gap < need)
    assert c.get(model_room).json()["scene_state"]["placements"] == []


def test_cabinet_preview_uses_current_appliance_without_writing(c, model_room):
    config = {"kind": "dishwasher", "mode": "existing", "snap": False,
              "center_xz": [2, 3.42], "yaw_rad": math.pi / 2,
              "measured_mm": {"w": 601, "h": 815, "d": 600},
              "outer_mm": {"w": 637, "h": 850, "d": 600}}
    cabinet = c.post(f"{model_room}/cabinets", json=config)
    assert cabinet.status_code == 200, cabinet.text
    cabinet_id = cabinet.json()["placement"]["placement_id"]
    before = c.get(model_room).json()["scene_state"]["placements"]
    item = {"sku": "DUE6BGE", "center_xz": config["center_xz"], "yaw_rad": math.pi / 2,
            "cabinet_id": cabinet_id, "snap": False, "slot": False, "strict": True}
    response = c.post(f"{model_room}/pose-check", json=item)
    assert response.status_code == 200, response.text
    preview = response.json()
    assert preview["cabinet_id"] == cabinet_id and preview["can_place"] is True
    assert preview["cabinet_check"]["sku"] == item["sku"]
    assert preview["gaps"]["front"]["need_mm"] == 590
    assert c.get(model_room).json()["scene_state"]["placements"] == before
    placed = c.put(f"{model_room}/cabinets/{cabinet_id}/appliance", json={"sku": item["sku"], "resize": True})
    assert placed.status_code == 200, placed.text
    assert placed.json()["placement"]["cab_check"] == preview["cabinet_check"]
    real_app = next(x for x in placed.json()["scene_state"]["placements"] if x.get("in_cab") == cabinet_id)
    assert real_app["center_xz"] == preview["pose"]["center_xz"]
    current = c.post(f"{model_room}/pose-check", json={**item, "placement_id": real_app["placement_id"]})
    assert current.status_code == 200, current.text
    assert current.json()["cabinet_check"] == preview["cabinet_check"]
    assert current.json()["gaps"]["front"] == preview["gaps"]["front"]



def test_saved_washer_rechecks_front_after_move_and_reopen(c, model_room):
    args = {"sku": "F24WDLPR", "center_xz": [2, 2.6], "yaw_rad": math.pi / 2,
            "snap": False, "strict": True, "slot": False}
    created = c.post(f"{model_room}/placements", json=args)
    assert created.status_code == 200, created.text
    placement_id = created.json()["placement"]["placement_id"]
    invalid_at = [2, 3.95 - 0.830 / 2 - 0.150]
    denied = c.post(f"{model_room}/placements", json={**args, "center_xz": invalid_at})
    assert denied.status_code == 422
    assert "430 mm" in denied.text
    moved = c.patch(f"{model_room}/placements/{placement_id}", json={
        "center_xz": invalid_at, "snap": False, "slot": False, "check": "end",
    })
    assert moved.status_code == 200, moved.text
    reopened = c.get(model_room).json()["scene_state"]["placements"]
    saved_reason = next(r for r in next(x for x in reopened if x["placement_id"] == placement_id)["reasons"]
                        if r["code"] == "front_blocked")
    assert (saved_reason["have_mm"], saved_reason["need_mm"], saved_reason["short_mm"]) == (150, 580, 430)
    again = c.post(f"{model_room}/pose-check", json={
        **args, "center_xz": invalid_at, "placement_id": placement_id,
    })
    assert again.status_code == 200, again.text
    assert again.json()["gaps"]["front"]["mm"] == 150


def test_cooktop_preview_keeps_exact_cutout_rule_and_unknown_measurement(c, model_room):
    host = c.post(f"{model_room}/placements", json={
        "sku": "decor:basecab", "center_xz": [2, 2], "size_m": [1.2, .9, .8],
        "snap": False, "slot": False, "yaw_rad": math.pi / 2,
    })
    assert host.status_code == 200, host.text
    host = host.json()["placement"]
    draft = c.post(f"{model_room}/pose-check", json={
        "sku": "BEI3ANBLE", "center_xz": host["center_xz"], "base_m": .9,
        "yaw_rad": host["yaw_rad"], "snap": False, "slot": False, "strict": True,
        "installation_surface": {"kind": "countertop", "id": host["placement_id"]},
    })
    assert draft.status_code == 200, draft.text
    checks = {row["code"]: row for row in draft.json()["placement_checks"]}
    for name, expected in (("cooktop_cutout_w", 560), ("cooktop_cutout_d", 480)):
        row = checks[name]
        assert row["need_mm"] == expected and row["have_mm"] is None
        assert row["status"] == "check" and f"{expected} mm" in row["detail"]
