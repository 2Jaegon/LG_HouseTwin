"""Selecting any segment uses one full wall without changing the original room."""
import copy

import pytest
from fastapi.testclient import TestClient

from api import main
from core.models import Room
from core.service import Service


@pytest.fixture
def home(tmp_path):
    svc = Service(storage=tmp_path / "storage")
    sample = main.config.ROOT / "data/samples/ugscan_2026-11-18.usdz"
    pid = svc.create_project_from_usdz(sample.read_bytes(), "sample.usdz")["project_id"]
    points = [([0, 0], [2, 0]), ([2, 0], [5, 0]), ([5, 0], [5, 3]), ([5, 3], [0, 3]), ([0, 3], [0, 0])]
    room = Room.model_validate({"walls": [{"wall_id": f"w{i}", "start": a, "end": b, "thickness_m": .1,
                                         "scanned": {"length_m": 3, "height_m": 2.4}} for i, (a, b) in enumerate(points)],
                                "floor": [[0, 0], [5, 0], [5, 3], [0, 3]]})
    svc._save_room(pid, room)
    main.app.dependency_overrides[main.get_service] = lambda: svc
    try:
        yield TestClient(main.app), svc, pid
    finally:
        main.app.dependency_overrides.clear()


def test_both_segments_preview_save_and_reload_the_same_full_wall(home):
    c, _svc, pid = home
    original = c.get(f"/api/projects/{pid}/room").json()
    spec = {"wall_id": "w1", "absolute": True, "rows": {"base": [{"preset": "base_door", "s_mm": 2200}], "wall": []}}
    r = c.post(f"/api/projects/{pid}/runs/preview", json=spec)
    assert r.status_code == 200, r.text
    preview = r.json()
    assert preview["wall"]["wall_id"] == "w0"
    assert preview["wall"]["length_mm"] == 4860
    assert not any(i["code"] == "past_wall" for i in preview["issues"])
    r = c.post(f"/api/projects/{pid}/runs", json=spec)
    assert r.status_code == 200, r.text
    run = r.json()["run"]["run"]
    assert run["wall_ids"] == ["w0", "w1"]
    report = c.get(f"/api/projects/{pid}/runs/{run['run_id']}").json()
    assert report["wall"]["length_mm"] == preview["wall"]["length_mm"]
    assert report["modules"][0]["s0"] == preview["modules"][0]["s0"]
    assert c.get(f"/api/projects/{pid}/room").json() == original


def test_legacy_saved_run_is_not_repositioned_when_loaded(home):
    c, svc, pid = home
    project = copy.deepcopy(svc.get_project(pid))
    project["scene_state"]["cab_runs"] = [{"run_id": "legacy", "wall_id": "w1", "rows": {"base": [], "wall": []}, "start_mm": {}}]
    svc._save_project(project)
    report = c.get(f"/api/projects/{pid}/runs/legacy").json()
    assert report["wall"]["wall_id"] == "w1"
    assert report["wall"]["length_mm"] < 3000


def test_autofill_from_second_segment_keeps_one_wall_id_when_refitted(home):
    c, svc, pid = home
    filled = c.post(f"/api/projects/{pid}/assembly/autofill", json={"wall_id": "w1", "apps": {}})
    assert filled.status_code == 200, filled.text
    saved = copy.deepcopy(svc.get_project(pid)["scene_state"])
    assert len(saved["cab_runs"]) == len(saved["kitchen_assembly"]["runs"]) == 1
    run = saved["cab_runs"][0]
    assert run["wall_id"] == saved["kitchen_assembly"]["runs"][0]["wall_id"] == "w0"
    assert run["wall_ids"] == ["w0", "w1"]

    refit = c.post(f"/api/projects/{pid}/assembly/refit/preview")
    assert refit.status_code == 200, refit.text
    assert refit.json()["kept"] == []
    assert [r["run_id"] for r in refit.json()["scene_state"]["cab_runs"]] == [run["run_id"]]
    assert svc.get_project(pid)["scene_state"] == saved
