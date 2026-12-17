"""새 모델 조건이 미리보기/실제 배치/설치 확인에서 같은 실측을 쓰는지 검사한다."""
import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("all_site_fixture", Path(__file__).with_name("test_catalog_strict.py"))
fixture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)
env = fixture.env


@pytest.mark.parametrize("height,expected", [(.75, "no_fit"), (.85, "fit")])
def test_microwave_support_matches_saved_pose_and_install_check(env, height, expected):
    c, svc, pid = env
    table = c.post(f"/api/projects/{pid}/placements", json={"sku": "decor:table", "center_xz": [3, 3], "yaw_rad": 0, "snap": False, "slot": False, "size_m": [2, height, 1]})
    assert table.status_code == 200, table.text
    body = {"sku": "MW23FDI", "center_xz": [3, 3], "yaw_rad": 0, "snap": False, "slot": False}
    preview = c.post(f"/api/projects/{pid}/pose-check", json=body)
    assert preview.status_code == 200, preview.text
    placed = c.post(f"/api/projects/{pid}/placements", json=body)
    assert placed.status_code == 200, placed.text
    pl = placed.json()["placement"]
    assert pl["base_m"] == pytest.approx(height)
    report = c.get(f"/api/projects/{pid}/install-check").json()
    item = next(x for x in report["items"] if x["placement_id"] == pl["placement_id"])
    support = next(x for x in item["feasibility"]["checks"] if x["type"] == "support_height")
    assert support["status"] == expected
    assert item["feasibility"]["final_approval"] is False
    if expected == "no_fit":
        assert pl["verdict"] == "no_fit"
        assert item["feasibility"]["verdict"] == "부적격"
    assert svc.get_project(pid)["scene_state"]["placements"][-1]["base_m"] == pytest.approx(height)


@pytest.mark.parametrize("position,expected", [([.5, 3], "no_fit"), ([3, 3], "fit")])
def test_humidifier_real_wall_distance_reaches_saved_install_review(env, position, expected):
    c, svc, pid = env
    body = {"sku": "HW500DAS", "center_xz": position, "yaw_rad": .3, "snap": False, "slot": False}
    placed = c.post(f"/api/projects/{pid}/placements", json=body)
    assert placed.status_code == 200, placed.text
    ident = placed.json()["placement"]["placement_id"]
    report = c.get(f"/api/projects/{pid}/install-check").json()
    item = next(x for x in report["items"] if x["placement_id"] == ident)
    wall = next(x for x in item["feasibility"]["checks"] if x["type"] == "wall_distance")
    assert wall["status"] == expected
    assert wall["method"] == "derived_geometry"
