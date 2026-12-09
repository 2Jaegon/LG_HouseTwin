"""실제 서비스/API에서 미리보기 → 저장 → 높이 수정/해제 → GLB 부재 일치."""
import json
import struct

import pytest
from fastapi.testclient import TestClient

from api import main
from core.models import Room
from core.service import Service


@pytest.fixture
def home(tmp_path):
    svc = Service(storage=tmp_path / "storage")
    pid = "ceiling_home"
    project = svc._new_project(pid, "천장 마감 검증", {"source": "synthetic", "room_json": "room.json"}, None)
    svc.db.put("project", pid, project)
    points = [(0, 0), (8, 0), (8, 6), (0, 6)]
    room = Room.model_validate({"walls": [{"wall_id": f"w{i}", "start": a, "end": b, "thickness_m": .1,
                                         "scanned": {"length_m": 8 if i % 2 == 0 else 6, "height_m": 2.6}}
                                        for i, (a, b) in enumerate(zip(points, points[1:] + points[:1]))], "floor": points})
    svc._save_room(pid, room)
    main.app.dependency_overrides[main.get_service] = lambda: svc
    try:
        yield TestClient(main.app), svc, pid
    finally:
        main.app.dependency_overrides.clear()


def parts(ss):
    return {x["placement_id"]: x["cab"]["ceiling_finish"] for x in ss["placements"] if x.get("cab")}


def test_api_preview_and_apply_share_canonical_finish_and_glb(home):
    c, svc, pid = home
    spec = {"wall_id": "w0", "absolute": True, "kitchen": {"ceiling_mm": 2800},
            "rows": {"base": [{"preset": "tall_pantry", "s_mm": 500}],
                     "wall": [{"kind": "hood_cab", "outer_mm": {"w": 600, "h": 400, "d": 350}, "s_mm": 1600}]}}
    response = c.post(f"/api/projects/{pid}/runs/preview", json=spec)
    assert response.status_code == 200, response.text
    pv = response.json()
    assert svc.get_project(pid)["scene_state"]["placements"] == []
    applied = c.post(f"/api/projects/{pid}/runs", json=spec)
    assert applied.status_code == 200, applied.text
    ss = applied.json()["scene_state"]
    assert list(parts(pv["scene_state"]).values()) == list(parts(ss).values())
    assert all(p["ceiling"]["origin"] == "reported" for p in parts(ss).values())
    scene = svc.get_project(pid)["scene"]
    data = (svc.root / scene["glb"]).read_bytes()
    length = struct.unpack("<I", data[12:16])[0]
    glb = json.loads(data[20:20+length])
    nodes = [n for n in glb["nodes"] if n["name"].startswith("ceiling:")]
    assert len(nodes) == sum(len(p["parts"]) for p in parts(ss).values())
    assert all(n["extras"]["installation_verified"] is False for n in nodes)


def test_service_height_change_and_clear_rebuilds_all_parts_with_scan_provenance(home):
    c, svc, pid = home
    spec = {"wall_id": "w0", "absolute": True, "kitchen": {"ceiling_mm": 2800},
            "rows": {"base": [{"preset": "tall_pantry", "s_mm": 500}]}}
    first = c.post(f"/api/projects/{pid}/runs", json=spec)
    assert first.status_code == 200, first.text
    ss = first.json()["scene_state"]
    cab = ss["placements"][0]
    rid = ss["cab_runs"][0]["run_id"]
    edited = {"wall_id": "w0", "run_id": rid, "absolute": True, "kitchen": {"ceiling_mm": 2500},
              "rows": {"base": [{"id": cab["placement_id"], "s_mm": 500}]}}
    before = svc.get_project(pid)["scene_state"]
    pv = svc.preview_run(pid, edited)
    assert svc.get_project(pid)["scene_state"] == before
    applied = svc.confirm_run(pid, edited)
    assert parts(pv["scene_state"]) == parts(applied["scene_state"])
    assert applied["scene_state"]["placements"][0]["cab"]["top_fill_mm"] == 220
    # API의 명시 null 보존은 통합 브랜치 API 테스트에서 확인한다. 여기서는 동일 서비스 계약을 직접 검증한다.
    edited["kitchen"]["ceiling_mm"] = None
    cleared = svc.confirm_run(pid, edited)
    cf = next(iter(parts(cleared["scene_state"]).values()))
    assert cf["ceiling"]["origin"] == "scan" and cf["ceiling"]["confirmed"] is False
    assert cf["ceiling"]["mm"] == 2600 and cf["height_mm"] == 320
