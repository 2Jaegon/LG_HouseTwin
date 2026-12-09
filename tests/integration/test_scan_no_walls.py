"""벽이 없는 스캔(사진처럼 찍은 3D 메시)은 집으로 만들지 않고 까닭을 알려 준다.

UGScan에서 텍스처 메시로 내보낸 USDZ는 `/…/Geom/Obj0`, `Obj1`… 메시 조각만 들어 있고 벽·문·창이 없다.
전에는 조각마다 집 크기의 '가구' 상자가 되어 3D에 회색 상자 하나만 보였다 (지예, 2026-12-07).
"""
import pytest
from fastapi.testclient import TestClient
from pxr import Usd, UsdGeom

from api import main
from core.service import Invalid, Service

SAMPLE = main.config.ROOT / "data" / "samples" / "synthetic_room.usdz"
HOUSE = (14.0, 2.5, 8.5)  # 조각 하나가 집 전체만 하다 (m)


def mesh_only_scan(path, pieces=3):
    """텍스처 메시 내보내기처럼 벽 없이 Obj0, Obj1… 메시 조각만 든 USD 파일"""
    stage = Usd.Stage.CreateNew(str(path))
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.y)
    UsdGeom.SetStageMetersPerUnit(stage, 1.0)
    w, h, d = HOUSE
    pts = [(x, y, z) for x in (0, w) for y in (0, h) for z in (0, d)]
    for i in range(pieces):
        mesh = UsdGeom.Mesh.Define(stage, f"/Scan/Geom/Obj{i}")
        mesh.CreatePointsAttr(pts)
        mesh.CreateFaceVertexCountsAttr([4] * 6)
        mesh.CreateFaceVertexIndicesAttr([0, 1, 3, 2, 4, 6, 7, 5, 0, 4, 5, 1, 2, 3, 7, 6, 0, 2, 6, 4, 1, 5, 7, 3])
    stage.GetRootLayer().Save()
    return path


@pytest.fixture()
def svc(tmp_path, monkeypatch):
    monkeypatch.setenv("USE_BLENDER", "0")
    return Service(storage=tmp_path / "storage")


@pytest.fixture()
def client(svc):
    main.app.dependency_overrides[main.get_service] = lambda: svc
    yield TestClient(main.app)
    main.app.dependency_overrides.clear()


def test_scan_without_walls_is_refused_and_says_to_export_roomplan(svc, tmp_path):
    scan = mesh_only_scan(tmp_path / "mesh.usda")

    with pytest.raises(Invalid) as e:
        svc.create_project_from_usdz(scan.read_bytes(), "mesh.usda", scanned_by="customer")

    assert "벽" in str(e.value) and "RoomPlan" in str(e.value)


def test_refused_scan_leaves_no_home_behind(svc, tmp_path):
    scan = mesh_only_scan(tmp_path / "mesh.usda")

    with pytest.raises(Invalid):
        svc.create_project_from_usdz(scan.read_bytes(), "mesh.usda", scanned_by="customer")

    assert svc.db.list("project") == []
    assert not any((svc.root / "projects").glob("*"))


def test_upload_api_answers_422_with_the_reason(client, tmp_path):
    scan = mesh_only_scan(tmp_path / "mesh.usda")

    with open(scan, "rb") as f:
        r = client.post("/api/projects", files={"file": ("2026_11_30_18_11_49.usda", f, "application/octet-stream")},
                        data={"scanned_by": "customer"})

    assert r.status_code == 422
    assert "RoomPlan" in r.json()["detail"]


def test_scan_with_walls_still_becomes_a_home(svc):
    p = svc.create_project_from_usdz(SAMPLE.read_bytes(), "room.usdz", scanned_by="customer")

    assert len(svc.get_room(p["project_id"]).walls) == 4
