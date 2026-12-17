"""스캔 업로드가 룸스캔 정보 파일(RoomScan-housetwin.json)을 선택으로 같이 받는다 (worker/sidecar.py).
없거나 형식이 다르면 USDZ만 올린 것과 같다."""
from __future__ import annotations

import io
import json
import zipfile

import pytest
from fastapi.testclient import TestClient

from api import main
from core.service import Service
from tests.unit.test_sidecar import KITCHEN, side
from worker.fixtures import build_usdz


@pytest.fixture()
def svc(tmp_path, monkeypatch):
    monkeypatch.setenv("USE_BLENDER", "0")
    return Service(storage=tmp_path / "storage")


@pytest.fixture()
def client(svc):
    main.app.dependency_overrides[main.get_service] = lambda: svc
    yield TestClient(main.app)
    main.app.dependency_overrides.clear()


@pytest.fixture()
def usdz(tmp_path):
    return build_usdz(tmp_path / "RoomPlan.usdz", boxes=KITCHEN).read_bytes()


INFO = json.dumps(side(), ensure_ascii=False).encode()


def lidar_ids(room) -> dict:
    return {o.roomplan_id: o for o in room.objects if o.roomplan_id}


def test_service_keeps_lidar_in_saved_room(svc, usdz):
    p = svc.create_project_from_usdz(usdz, "RoomPlan.usdz", scanned_by="customer", info=INFO)
    room = svc.get_room(p["project_id"])  # room.json을 다시 읽어도 새 칸이 거부되지 않는다
    got = lidar_ids(room)
    assert got["U-F"].bbox_m.w == pytest.approx(0.92) and got["U-F"].lidar.slot.w.certainty == "range"
    assert [g.band for g in room.joined_groups] == ["lower"]
    assert p["scan"]["sidecar"].endswith("RoomScan-housetwin.json")


def test_api_takes_info_file(client, svc, usdz):
    r = client.post("/api/projects", files={"file": ("RoomPlan.usdz", usdz), "info": ("RoomScan-housetwin.json", INFO, "application/json")},
                    data={"scanned_by": "customer"})
    assert r.status_code == 201, r.text
    assert "U-O" in lidar_ids(svc.get_room(r.json()["project_id"]))


def test_without_or_bad_info_same_as_usdz_only(client, svc, usdz):
    rooms = []
    for extra in ({}, {"info": ("x.json", b"{broken", "application/json")},
                  {"info": ("x.json", json.dumps({**side(), "formatVersion": 9}).encode(), "application/json")}):
        r = client.post("/api/projects", files={"file": ("RoomPlan.usdz", usdz), **extra}, data={"scanned_by": "customer"})
        assert r.status_code == 201, r.text
        rooms.append(svc.get_room(r.json()["project_id"]))
    assert rooms[0] == rooms[1] == rooms[2]
    assert not lidar_ids(rooms[0]) and rooms[0].joined_groups == []


def test_info_too_big_refused(client, usdz):
    big = b"{" + b" " * (2 * 1024 * 1024 + 1) + b"}"
    r = client.post("/api/projects", files={"file": ("RoomPlan.usdz", usdz), "info": ("x.json", big)}, data={"scanned_by": "customer"})
    assert r.status_code == 413


def test_zip_with_info_file(svc, usdz):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("HouseTwin/RoomPlan.usdz", usdz)
        z.writestr("HouseTwin/RoomScan-housetwin.json", INFO)
    p = svc.create_project_from_usdz(buf.getvalue(), "scan.zip", scanned_by="customer")
    assert "U-F" in lidar_ids(svc.get_room(p["project_id"]))
