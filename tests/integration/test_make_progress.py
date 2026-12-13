"""3D로 만드는 동안 화면이 실제 진행에 맞춰 게이지를 채울 수 있게, 서버가 지금 어느 단계인지 알려 준다."""
import importlib.util
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api import main
from core.service import Service

SAMPLE = main.config.ROOT / "data" / "samples" / "synthetic_room.usdz"
_spec = importlib.util.spec_from_file_location("spaces_builtin", Path(__file__).with_name("test_spaces_builtin.py"))
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
PLAN = next(iter(_mod.SPACES.values()))


@pytest.fixture()
def svc(tmp_path, monkeypatch):
    monkeypatch.setenv("USE_BLENDER", "0")
    return Service(storage=tmp_path)


@pytest.fixture()
def client(svc):
    main.app.dependency_overrides[main.get_service] = lambda: svc
    yield TestClient(main.app)
    main.app.dependency_overrides.clear()


def test_scan_steps_are_reported_in_order(svc):
    seen = []
    svc.create_project_from_usdz(SAMPLE.read_bytes(), "room.usdz", scanned_by="customer", on_stage=seen.append)
    assert seen == ["convert", "scene"]


def test_plan_steps_are_reported_in_order(svc):
    seen = []
    svc.create_project_from_plan(b"\x89PNG\r\n\x1a\n", "plan.png", reader=lambda *a: PLAN, on_stage=seen.append)
    assert seen == ["read", "scene"]


def test_progress_endpoint_follows_the_job(client):
    job = "mk_test_0123456789"
    assert client.get(f"/api/progress/{job}").json() == {"stage": None}  # 아직 올리는 중이면 모른다
    with open(SAMPLE, "rb") as f:
        r = client.post("/api/projects", files={"file": ("room.usdz", f, "model/vnd.usdz+zip")},
                        data={"scanned_by": "customer", "job": job})
    assert r.status_code == 201, r.text
    got = client.get(f"/api/progress/{job}").json()
    assert got == {"stage": "done"}  # 집 링크는 만든 사람 응답에만 있다


def test_failed_conversion_says_error(client):
    job = "mk_test_broken_0001"
    r = client.post("/api/projects", files={"file": ("room.usdz", b"not a usdz", "model/vnd.usdz+zip")},
                    data={"scanned_by": "customer", "job": job})
    assert r.status_code >= 400
    assert client.get(f"/api/progress/{job}").json()["stage"] == "error"


@pytest.mark.parametrize("bad", ["short", "has space here!", "x" * 80, "..%2Fetc%2Fpasswd00"])
def test_bad_job_ids_are_refused(client, bad):
    assert client.get(f"/api/progress/{bad}").status_code in (404, 422)


def test_bad_job_id_on_upload_is_ignored(client):
    with open(SAMPLE, "rb") as f:
        r = client.post("/api/projects", files={"file": ("room.usdz", f, "model/vnd.usdz+zip")},
                        data={"scanned_by": "customer", "job": "bad id!"})
    assert r.status_code == 201


def test_old_jobs_are_forgotten(svc):
    limit = svc.progress.LIMIT
    for i in range(limit + 50):
        svc.progress.set(f"mk_job_{i:08d}", "convert")
    assert len(svc.progress) <= limit
    assert svc.progress.get(f"mk_job_{limit + 49:08d}") == {"stage": "convert"}
    assert svc.progress.get("mk_job_00000000") == {"stage": None}


def test_home_template_lets_the_survey_start_before_the_home_exists(client):
    """3D로 만드는 동안 설문을 먼저 띄우려면, 집이 없어도 빈 답안과 질문에 쓰는 표가 있어야 한다."""
    t = client.get("/api/home/template").json()
    assert t["pending"] is True and t["owned"] == [] and t["pins"] == []
    assert t["profile"]["people"] == "unknown"
    assert "refrigerator" in t["space_cats"]["kitchen"]
    assert t["utility_needs"]["dishwasher"]
