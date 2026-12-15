"""발코니 확장: 편집기에서 벽을 옮기고(되돌리기), 벽 높이·창 종류를 바꾼다."""
import pytest
from fastapi.testclient import TestClient

from api import main
from core.service import Service

APT = main.config.ROOT / "data" / "samples" / "apt_living_kitchen.usdz"


@pytest.fixture
def svc(tmp_path):
    return Service(storage=tmp_path / "st")


@pytest.fixture
def c(svc):
    main.app.dependency_overrides[main.get_service] = lambda: svc
    yield TestClient(main.app)
    main.app.dependency_overrides.clear()


@pytest.fixture
def pid(c):
    with open(APT, "rb") as f:
        return c.post("/api/projects", files={"file": ("home.usdz", f)}, data={"scanned_by": "customer"}).json()["project_id"]


def room(c, pid):
    return c.get(f"/api/projects/{pid}/room").json()


def wall_of(c, pid, wid):
    return next(w for w in room(c, pid)["walls"] if w["wall_id"] == wid)


def test_moved_wall_takes_the_window_placed_on_it_and_undo_puts_everything_back(c, pid):
    win = c.post(f"/api/projects/{pid}/placements", json={"sku": "decor:window", "center_xz": [3.6, 0.3], "yaw_rad": 0}).json()["placement"]
    before = room(c, pid)
    from worker.wall_edit import _off
    wid = min(before["walls"], key=lambda w: _off(win["center_xz"], w["start"], w["end"])[1]
              if 0 <= _off(win["center_xz"], w["start"], w["end"])[0] <= _off(w["end"], w["start"], w["end"])[0] else 99)["wall_id"]
    r = c.post(f"/api/projects/{pid}/walls/{wid}/move", json={"distance_m": 0.5})
    assert r.status_code == 200, r.text
    dx, dz = r.json()["delta"]
    assert abs(dx) + abs(dz) == pytest.approx(0.5, abs=1e-3)
    w0 = next(w for w in before["walls"] if w["wall_id"] == wid)
    w1 = wall_of(c, pid, wid)
    assert w1["start"] == pytest.approx([w0["start"][0] + dx, w0["start"][1] + dz], abs=1e-3)
    pl = next(x for x in c.get(f"/api/projects/{pid}").json()["scene_state"]["placements"] if x["placement_id"] == win["placement_id"])
    assert pl["center_xz"] == pytest.approx([win["center_xz"][0] + dx, win["center_xz"][1] + dz], abs=1e-3)
    r = c.post(f"/api/projects/{pid}/walls/undo")
    assert r.status_code == 200, r.text
    after = room(c, pid)
    assert after["walls"] == before["walls"] and after["openings"] == before["openings"]
    pl = next(x for x in c.get(f"/api/projects/{pid}").json()["scene_state"]["placements"] if x["placement_id"] == win["placement_id"])
    assert pl["center_xz"] == pytest.approx(win["center_xz"], abs=1e-6)


def test_zone_corner_on_the_moved_wall_moves_too(c, pid):
    w = wall_of(c, pid, room(c, pid)["walls"][0]["wall_id"])
    (ax, az), (bx, bz) = w["start"], w["end"]
    r = c.post(f"/api/projects/{pid}/walls/{w['wall_id']}/move", json={"distance_m": 0.3})
    dx, dz = r.json()["delta"]
    # 영역은 옮기기 전에 만든다: 처음 집으로 되돌린 뒤 영역을 만들고 다시 옮긴다
    c.post(f"/api/projects/{pid}/walls/undo")
    mid = [(ax + bx) / 2, (az + bz) / 2]
    inner = [mid[0] - dx * 3, mid[1] - dz * 3]  # 벽에서 안쪽으로 0.9 m
    poly = [[ax, az], [bx, bz], [inner[0] + (bx - ax) * 0.1, inner[1] + (bz - az) * 0.1]]
    z = c.post(f"/api/projects/{pid}/zones", json={"purpose": "living", "name": "거실", "polygon_m": poly}).json()
    c.post(f"/api/projects/{pid}/walls/{w['wall_id']}/move", json={"distance_m": 0.3})
    got = next(x for x in c.get(f"/api/projects/{pid}/zones").json() if x["zone_id"] == z["zone_id"])["polygon_m"]
    assert got[0] == pytest.approx([ax + dx, az + dz], abs=1e-3)
    assert got[2] == pytest.approx(poly[2], abs=1e-6)


def test_move_refusals_are_plain_sentences(c, pid):
    wid = room(c, pid)["walls"][0]["wall_id"]
    assert c.post(f"/api/projects/{pid}/walls/nope/move", json={"distance_m": 0.5}).status_code == 404
    r = c.post(f"/api/projects/{pid}/walls/{wid}/move", json={"distance_m": 30})
    assert r.status_code == 422
    r = c.post(f"/api/projects/{pid}/walls/undo")
    assert r.status_code in (400, 422) and "되돌릴" in r.text


def test_wall_height_can_be_lowered_and_undone(c, pid):
    wid = next(o for o in room(c, pid)["openings"] if o["opening_id"] == "win1")["wall_id"]
    r = c.put(f"/api/projects/{pid}/walls/{wid}/height", json={"height_m": 1.0})
    assert r.status_code == 200, r.text
    assert wall_of(c, pid, wid)["scanned"]["height_m"] == 1.0
    assert "win1" in r.json()["openings_removed"] or all(
        o["sill_m"] + o["height_m"] <= 0.95 + 1e-6 for o in room(c, pid)["openings"] if o["wall_id"] == wid)
    c.post(f"/api/projects/{pid}/walls/undo")
    assert wall_of(c, pid, wid)["scanned"]["height_m"] > 2
    assert any(o["opening_id"] == "win1" for o in room(c, pid)["openings"])


def test_window_style_and_sill_can_be_chosen(c, pid, svc):
    from worker.glb import boxes_for_room
    r = c.put(f"/api/projects/{pid}/openings/win1/size", json={"sill_m": 0.0, "height_m": 2.0, "style": "fixed"})
    assert r.status_code == 200, r.text
    win = next(o for o in room(c, pid)["openings"] if o["opening_id"] == "win1")
    assert (win["sill_m"], win["height_m"], win["style"]) == (0.0, 2.0, "fixed")
    box = next(b for b in boxes_for_room(svc.get_room(pid)) if b["name"] == "win1")
    assert box["extras"]["style"] == "fixed"
    r = c.put(f"/api/projects/{pid}/openings/win1/size", json={"sill_m": 1.5, "height_m": 2.0})
    assert r.status_code in (400, 422) and "천장" in r.text


def test_window_can_be_put_on_a_wall_from_the_editor(c, pid):
    wid = room(c, pid)["walls"][0]["wall_id"]
    r = c.post(f"/api/projects/{pid}/walls/{wid}/openings", json={"type": "window", "width_m": 1.2, "sill_m": 0.9, "height_m": 1.2,
                                                                  "style": "sliding2"})
    assert r.status_code == 200, r.text
    oid = r.json()["opening_id"]
    o = next(o for o in room(c, pid)["openings"] if o["opening_id"] == oid)
    assert (o["wall_id"], o["sill_m"], o["height_m"], o["style"]) == (wid, 0.9, 1.2, "sliding2")
    c.post(f"/api/projects/{pid}/walls/undo")
    assert not any(o["opening_id"] == oid for o in room(c, pid)["openings"])


def test_pushing_past_the_sash_carries_it_out_in_one_undo(c, pid, svc):
    # 지예: 벽을 끌 수 있는 길이가 딱 새시까지였다. 새시를 지나 밀면 새시와 합친 뒤 새시째 바깥으로, 되돌리기는 한 번에
    from core.models import Room, ScannedDims, Wall
    W = lambda i, a, b: Wall(wall_id=i, start=a, end=b, thickness_m=0.2, scanned=ScannedDims(length_m=1.0, height_m=2.4))  # noqa: E731
    svc._save_room(pid, Room(source="floorplan_image", walls=[
        W("w1", (0, 0), (4, 0)), W("w2", (4, 0), (4, 3)), W("w3", (4, 3), (0, 3)), W("w4", (0, 3), (0, 0)),
        W("w5", (0, 3), (0, 4.5)), W("w6", (4, 3), (4, 4.5)), W("w7", (0, 4.5), (4, 4.5))]))
    before = room(c, pid)
    r = c.post(f"/api/projects/{pid}/walls/w3/move", json={"distance_m": 2.0})
    assert r.status_code == 200, r.text
    assert r.json()["carried"] == "w7" and r.json()["merged"] and "legs" not in r.json()
    assert wall_of(c, pid, "w7")["start"][1] == pytest.approx(5.0)
    assert c.post(f"/api/projects/{pid}/walls/undo").status_code == 200
    assert room(c, pid)["walls"] == before["walls"]


def test_window_merged_into_the_sash_is_kept_in_the_drawing_log(tmp_path, monkeypatch):
    # 지예 (12-14): 창 달린 안쪽 벽을 새시까지 밀면 창이 없어졌다. 창은 새시로 가고, 도면을 다시 맞춰도 남게 기록한다
    import sys
    from pathlib import Path

    from core.models import Opening, Room, ScannedDims, Wall
    sys.path.insert(0, str(Path(__file__).parent))
    from test_wall_check_api import _plan_home

    monkeypatch.setenv("USE_BLENDER", "0")
    svc = Service(storage=tmp_path)
    main.app.dependency_overrides[main.get_service] = lambda: svc
    from api import gate
    gate.reset_plan_limits()
    try:
        client = TestClient(main.app)
        pid = _plan_home(client)["project_id"]
        W = lambda i, a, b: Wall(wall_id=i, start=a, end=b, thickness_m=0.2, scanned=ScannedDims(length_m=1.0, height_m=2.4))  # noqa: E731
        svc._save_room(pid, Room(source="floorplan_image", walls=[
            W("w1", (0, 0), (4, 0)), W("w2", (4, 0), (4, 3)), W("w3", (4, 3), (0, 3)), W("w4", (0, 3), (0, 0)),
            W("w5", (0, 3), (0, 4.5)), W("w6", (4, 3), (4, 4.5)), W("w7", (0, 4.5), (4, 4.5))],
            openings=[Opening(opening_id="v1", type="window", wall_id="w3", offset_m=1.0, width_m=1.5, height_m=1.2, sill_m=0.9)]))
        r = client.post(f"/api/projects/{pid}/walls/w3/move", json={"distance_m": 1.5})
        assert r.status_code == 200, r.text
        assert r.json()["merged_into"] == "w7"
        v = next(o for o in client.get(f"/api/projects/{pid}/room").json()["openings"] if o["opening_id"] == "v1")
        assert v["wall_id"] == "w7"
        log = client.get(f"/api/projects/{pid}").json()["floorplan"]["wall_edits"]
        assert any(kind == "window" and abs(a[1] - 4.5) < 0.01 and abs(b[1] - 4.5) < 0.01 for a, b, kind in log["doors"])
    finally:
        main.app.dependency_overrides.clear()


def test_wall_pushed_to_a_low_rail_is_saved_at_its_own_height_and_undone(c, pid):
    # 12-14: 벽을 발코니까지 확장했는데 창만 옮겨 가고 벽은 낮은 발코니 난간으로 남았다
    from core.models import Opening, Room, ScannedDims, Wall
    svc = main.app.dependency_overrides[main.get_service]()
    W = lambda i, a, b, h=2.4: Wall(wall_id=i, start=a, end=b, thickness_m=0.2, scanned=ScannedDims(length_m=1.0, height_m=h))  # noqa: E731
    svc._save_room(pid, Room(source="floorplan_image", walls=[
        W("w1", (0, 0), (4, 0)), W("w2", (4, 0), (4, 3)), W("w3", (4, 3), (0, 3)), W("w4", (0, 3), (0, 0)),
        W("w5", (0, 3), (0, 4.5)), W("w6", (4, 3), (4, 4.5)), W("w7", (0, 4.5), (4, 4.5), h=1.2)],
        openings=[Opening(opening_id="v1", type="window", wall_id="w3", offset_m=1.0, width_m=2.4, height_m=2.1, sill_m=0.0)]))
    r = c.post(f"/api/projects/{pid}/walls/w3/move", json={"distance_m": 1.5})
    assert r.status_code == 200, r.text
    assert r.json()["merged_into"] is None and r.json()["absorbed"] == ["w7"]
    after = room(c, pid)
    assert {w["wall_id"] for w in after["walls"]} == {"w1", "w2", "w3", "w4"}
    assert wall_of(c, pid, "w3")["scanned"]["height_m"] == 2.4 and after["openings"][0]["wall_id"] == "w3"
    svc.undo_wall_change(pid)
    assert wall_of(c, pid, "w7")["scanned"]["height_m"] == 1.2 and wall_of(c, pid, "w3")["start"] == [4.0, 3.0]
