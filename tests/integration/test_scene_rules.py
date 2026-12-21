"""벽 상자 규칙(꼭짓점 메우기 등)이 바뀐 뒤에도 예전에 만든 집은 저장된 scene.glb를 그대로 보여 줬다 (지예 12-21:
배포 뒤에도 모서리가 파여 보임). 이제 3D 파일을 받을 때 예전 규칙으로 만든 것이면 새 규칙으로 다시 만든다."""
import pytest
from fastapi.testclient import TestClient

from api import main
from core.service import Service
from worker.glb import RULES

SAMPLE = main.config.ROOT / "data" / "samples" / "synthetic_room.usdz"


@pytest.fixture()
def made(tmp_path, monkeypatch):
    monkeypatch.setenv("USE_BLENDER", "0")
    svc = Service(storage=tmp_path)
    main.app.dependency_overrides[main.get_service] = lambda: svc
    c = TestClient(main.app)
    with open(SAMPLE, "rb") as f:
        pid = c.post("/api/projects", files={"file": ("room.usdz", f)}).json()["project_id"]
    yield c, svc, pid
    main.app.dependency_overrides.clear()


def test_new_scene_records_the_wall_rules_it_was_built_with(made):
    _c, svc, pid = made
    assert svc.get_project(pid)["scene"]["rules"] == RULES


def test_scene_built_with_old_rules_is_rebuilt_when_opened(made):
    c, svc, pid = made
    p = svc.db.get("project", pid)
    p["scene"].pop("rules")  # 규칙 표시가 없는 예전 집
    svc._save_project(p)
    glb = svc.pdir(pid) / "scene" / "scene.glb"
    glb.write_bytes(b"glTF old")

    r = c.get(f"/api/projects/{pid}/files/scene.glb")

    assert r.status_code == 200 and r.content != b"glTF old" and r.content[:4] == b"glTF"
    assert svc.get_project(pid)["scene"]["rules"] == RULES


def test_scene_with_current_rules_is_served_as_is(made):
    c, svc, pid = made
    glb = svc.pdir(pid) / "scene" / "scene.glb"
    glb.write_bytes(b"glTF same")
    assert c.get(f"/api/projects/{pid}/files/scene.glb").content == b"glTF same"
