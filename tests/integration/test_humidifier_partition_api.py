"""제조사 가습기 벽 이격이 가벽 이동·삭제 뒤에도 최신 배치를 따른다."""
import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("partition_fixture", Path(__file__).with_name("test_catalog_strict.py"))
fixture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)
env = fixture.env


def place(env, sku, position, **kw):
    c, _, pid = env
    response = c.post(f"/api/projects/{pid}/placements", json={"sku": sku,
        "center_xz": position, "yaw_rad": 0, "snap": False, "slot": False, **kw})
    assert response.status_code == 200, response.text
    return response.json()["placement"]["placement_id"]


def wall_check(env, ident):
    c, _, pid = env
    response = c.get(f"/api/projects/{pid}/install-check")
    assert response.status_code == 200, response.text
    item = next(x for x in response.json()["items"] if x["placement_id"] == ident)
    assert item["feasibility"]["final_approval"] is False
    return next(x for x in item["feasibility"]["checks"] if x["type"] == "wall_distance")


@pytest.mark.parametrize("distance,status", [(375, "no_fit"), (999.9, "no_fit"), (1000, "fit"), (1100, "fit")])
def test_humidifier_partition_boundary_reaches_preview_and_install_review(env, distance, status):
    c, _, pid = env
    place(env, "decor:wall", [3+.175+.05+distance/1000, 3], size_m=[2, 2.4, .1])
    preview = c.post(f"/api/projects/{pid}/pose-check", json={"sku": "HW500DAS",
        "center_xz": [3, 3], "yaw_rad": 0, "snap": False, "slot": False})
    assert preview.status_code == 200, preview.text
    assert any(r["code"] == "appliance_site_wall_distance" for r in preview.json()["reasons"]) is (status == "no_fit")
    humidifier = place(env, "HW500DAS", [3, 3])
    check = wall_check(env, humidifier)
    assert check["status"] == status
    assert check["input"] == pytest.approx(distance)
    assert check["method"] == "derived_geometry"


def test_partition_move_rotate_delete_rechecks_existing_humidifier(env):
    c, _, pid = env
    humidifier = place(env, "HW500DAS", [3, 3])
    wall = place(env, "decor:wall", [3.6, 3], size_m=[2, 2.4, .1])
    assert wall_check(env, humidifier)["status"] == "no_fit"
    for pose, status in [({"center_xz": [4.4, 3]}, "fit"),
                         ({"yaw_rad": 1.5707963267948966}, "no_fit"),
                         ({"yaw_rad": 0}, "fit")]:
        response = c.patch(f"/api/projects/{pid}/placements/{wall}", json={**pose, "snap": False, "slot": False})
        assert response.status_code == 200, response.text
        assert wall_check(env, humidifier)["status"] == status
    response = c.patch(f"/api/projects/{pid}/placements/{wall}", json={"center_xz": [3.6, 3], "snap": False, "slot": False})
    assert response.status_code == 200, response.text
    assert wall_check(env, humidifier)["status"] == "no_fit"
    assert c.delete(f"/api/projects/{pid}/placements/{wall}").status_code == 200
    assert wall_check(env, humidifier)["status"] == "fit"


def test_saved_hidden_partition_is_excluded_without_hiding_other_walls(env):
    _, svc, pid = env
    humidifier = place(env, "HW500DAS", [3, 3])
    wall = place(env, "decor:wall", [3.6, 3], size_m=[2, 2.4, .1])
    assert wall_check(env, humidifier)["status"] == "no_fit"
    project = svc.get_project(pid)
    project["scene_state"]["hidden_objects"] = [wall]
    svc._save_project(project)
    assert wall_check(env, humidifier)["status"] == "fit"


def test_ordinary_furniture_does_not_trigger_manufacturer_wall_limit(env):
    place(env, "decor:tallcab", [3.8, 3], size_m=[.6, 2.4, .6])
    humidifier = place(env, "HW500DAS", [3, 3])
    assert wall_check(env, humidifier)["status"] == "fit"
