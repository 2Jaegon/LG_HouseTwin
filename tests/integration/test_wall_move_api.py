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
    r = c.post(f"/api/projects/{pid}/walls/{wid}/move", json={"distance_m": -0.5})  # 바깥벽이라 안쪽으로 (밖은 집 테두리 너머)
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


def test_zone_corner_on_the_moved_wall_moves_too(c, pid, svc):
    svc._save_room(pid, balcony_room())
    w = wall_of(c, pid, "w3")  # 거실·발코니 사이 벽: 바깥(발코니) 쪽으로 옮긴다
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


def balcony_room():
    """4 × 3 m 거실 위로 1.5 m 발코니. w3이 거실·발코니 사이 벽, w7이 새시"""
    from core.models import Room, ScannedDims, Wall
    W = lambda i, a, b: Wall(wall_id=i, start=a, end=b, thickness_m=0.2, scanned=ScannedDims(length_m=1.0, height_m=2.4))  # noqa: E731
    return Room(source="floorplan_image", walls=[
        W("w1", (0, 0), (4, 0)), W("w2", (4, 0), (4, 3)), W("w3", (4, 3), (0, 3)), W("w4", (0, 3), (0, 0)),
        W("w5", (0, 3), (0, 4.5)), W("w6", (4, 3), (4, 4.5)), W("w7", (0, 4.5), (4, 4.5))])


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


def test_wall_stops_at_the_first_outline_even_after_the_sash_moved_in(c, pid, svc):
    # 지예 (12-16): 확장은 집의 원래 바깥 벽 너머로 넘어가지 않게. 새시째 밖으로 미는 것(12-11)은 뺐다
    svc._save_room(pid, balcony_room())
    r = c.post(f"/api/projects/{pid}/walls/w3/move", json={"distance_m": 2.0})
    assert r.status_code == 422 and "원래 바깥 벽" in r.json()["detail"]
    assert c.post(f"/api/projects/{pid}/walls/w7/move", json={"distance_m": 0.3}).status_code == 422  # 바깥벽은 밖으로 안 간다
    assert c.post(f"/api/projects/{pid}/walls/w7/move", json={"distance_m": -0.5}).status_code == 200
    assert max(q[1] for q in room(c, pid)["outline"]) == pytest.approx(4.5)  # 새시를 들여도 처음 테두리를 적어 둔다
    assert c.post(f"/api/projects/{pid}/walls/w7/move", json={"distance_m": 0.7}).status_code == 422
    r = c.post(f"/api/projects/{pid}/walls/w7/move", json={"distance_m": 0.5})  # 처음 자리까지는 다시 나간다
    assert r.status_code == 200, r.text
    assert wall_of(c, pid, "w7")["start"][1] == pytest.approx(4.5)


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


def test_door_dropped_on_the_outer_sash_is_not_written_back_into_the_drawing_log(tmp_path, monkeypatch):
    # 지예 (12-17): 바깥 테두리에 온 문은 없앤다. 도면을 다시 맞춰도 돌아오지 않게 기록에도 안 남긴다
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
            openings=[Opening(opening_id="v1", type="window", wall_id="w3", offset_m=1.0, width_m=1.5, height_m=1.2, sill_m=0.9),
                      Opening(opening_id="d1", type="door", wall_id="w3", offset_m=2.8, width_m=0.9, height_m=2.1)]))
        monkeypatch.setattr(svc, "wall_outline", lambda *_: [(0, 0), (4, 0), (4, 4.5), (0, 4.5)])  # 이 시험 집의 도면 테두리
        r = client.post(f"/api/projects/{pid}/walls/w3/move", json={"distance_m": 1.5})
        assert r.status_code == 200, r.text
        assert r.json()["merged_into"] == "w7" and r.json()["dropped_doors"] == ["d1"]
        v = next(o for o in client.get(f"/api/projects/{pid}/room").json()["openings"] if o["opening_id"] == "v1")
        assert v["wall_id"] == "w7"
        log = client.get(f"/api/projects/{pid}").json()["floorplan"]["wall_edits"]
        assert any(kind == "window" and abs(a[1] - 4.5) < 0.01 and abs(b[1] - 4.5) < 0.01 for a, b, kind in log["doors"])
        assert not any(kind == "door" for a, b, kind in log["doors"])
    finally:
        main.app.dependency_overrides.clear()


@pytest.fixture
def home(svc, pid):
    """우리 집 도면(tests/web/fixtures/house-plan.json)과 도면 방 이름으로 미리 만든 영역"""
    import json
    from core.models import Room
    fx = main.config.ROOT / "tests" / "web" / "fixtures" / "house-plan.json"
    svc._save_room(pid, Room.model_validate(json.loads(fx.read_text(encoding="utf-8"))))
    for z in svc.list_zones(pid):
        svc.delete_zone(pid, z["zone_id"])
    svc.zones_from_rooms(pid)
    return pid


def zone_at(svc, pid, pt):
    from core.kitchen_area import in_poly
    return [z["name"] for z in svc.list_zones(pid) if in_poly(pt, z["polygon_m"])]


def test_kitchen_expanded_to_the_sash_takes_the_balcony_name_and_zone_and_leaves_neighbours_alone(c, svc, home):
    # 지예 (12-15): 주방을 확장해 발코니를 없앴는데 발코니 이름이 남고, 옆 영역이 집 밖까지 사다리꼴로 늘어났다
    before = {z["zone_id"]: z["polygon_m"] for z in svc.list_zones(home)}
    labels = [(x["text"], x["at"]) for x in room(c, home)["labels"]]
    assert zone_at(svc, home, (6.0, 1.5)) == ["발코니 2"]
    r = c.post(f"/api/projects/{home}/walls/w3/move", json={"distance_m": 2.174})
    assert r.status_code == 200, r.text
    assert ("발코니", [6.119, 1.496]) not in [(x["text"], x["at"]) for x in room(c, home)["labels"]]
    # 확장한 자리는 안쪽 영역이 차지하고 발코니 영역은 없어진다. 주방·거실이 한 칸이어도 영역은 따로라 주방이 차지한다
    assert zone_at(svc, home, (6.0, 1.5)) == ["주방 및 식당"]
    assert not any(z["purpose"] == "veranda" and z["polygon_m"][0][1] < 2.6 and 5 <= z["polygon_m"][0][0] < 10.4
                   for z in svc.list_zones(home))
    after = {z["zone_id"]: z["polygon_m"] for z in svc.list_zones(home)}
    for zid in ("z_004", "z_006", "z_005", "z_001"):  # 벽 끝에 모서리만 닿은 옆 침실·발코니는 그대로
        assert after[zid] == before[zid], zid
    assert c.post(f"/api/projects/{home}/walls/undo").status_code == 200
    assert {z["zone_id"]: z["polygon_m"] for z in svc.list_zones(home)} == before
    assert [(x["text"], x["at"]) for x in room(c, home)["labels"]] == labels


def test_balcony_door_pushed_onto_the_outer_sash_goes_away_and_undo_brings_it_back(c, pid, svc):
    # 지예 (12-17): 확장했을 때 도면 최외곽 벽에는 현관 말고 문이 있을 수 없다. 문은 없애고 창은 새시로
    from core.models import Opening
    r0 = balcony_room()
    svc._save_room(pid, r0.model_copy(update={"openings": [
        Opening(opening_id="d1", type="door", wall_id="w3", offset_m=1.0, width_m=0.9, height_m=2.1),
        Opening(opening_id="v1", type="window", wall_id="w3", offset_m=2.5, width_m=1.0, height_m=1.2, sill_m=0.9)]}))
    r = c.post(f"/api/projects/{pid}/walls/w3/move", json={"distance_m": 1.5})
    assert r.status_code == 200, r.text
    assert r.json()["dropped_doors"] == ["d1"]
    assert {o["opening_id"]: o["wall_id"] for o in room(c, pid)["openings"]} == {"v1": "w7"}
    assert c.post(f"/api/projects/{pid}/walls/undo").status_code == 200
    assert {o["opening_id"] for o in room(c, pid)["openings"]} == {"d1", "v1"}


def test_pasted_door_keeps_its_size_and_how_it_opens(c, pid, svc):
    # 지예 (12-17): 창·문을 복사해 다른 벽에 똑같이 붙여넣기. 문 높이·여는 방식·경첩·여는 쪽까지 같게
    svc._save_room(pid, balcony_room())
    r = c.post(f"/api/projects/{pid}/walls/w1/openings", json={"type": "door", "width_m": 1.2, "height_m": 2.0, "offset_m": 1.0,
                                                               "operation": "sliding", "hinge": "both", "swing": "left"})
    assert r.status_code == 200, r.text
    o = next(o for o in room(c, pid)["openings"] if o["opening_id"] == r.json()["opening_id"])
    assert (o["wall_id"], o["offset_m"], o["width_m"], o["height_m"]) == ("w1", 1.0, 1.2, 2.0)
    assert (o["operation"], o["hinge"], o["swing"]) == ("sliding", "both", "left")


def test_drawn_wall_is_a_real_wall_at_the_house_height_and_undo_takes_it_away(c, pid):
    # 3D '새 벽 그리기': 도면 없는 스캔 집에서도 진짜 벽(room.walls)으로 세워 평면도·벽 고치기에서 보이고 골라진다
    for w in room(c, pid)["walls"]:
        assert c.put(f"/api/projects/{pid}/walls/{w['wall_id']}/height", json={"height_m": 2.7}).status_code == 200
    xs = [q[0] for w in room(c, pid)["walls"] for q in (w["start"], w["end"])]
    ys = [q[1] for w in room(c, pid)["walls"] for q in (w["start"], w["end"])]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    r = c.post(f"/api/projects/{pid}/walls/add", json={"start": [cx - 0.4, cy], "end": [cx + 0.4, cy]})
    assert r.status_code == 200, r.text
    wid = r.json()["wall_id"]
    assert wall_of(c, pid, wid)["scanned"]["height_m"] == 2.7
    c.post(f"/api/projects/{pid}/walls/undo")
    assert all(w["wall_id"] != wid for w in room(c, pid)["walls"])


def test_drawn_wall_must_be_long_enough(c, pid):
    r = c.post(f"/api/projects/{pid}/walls/add", json={"start": [1.0, 1.0], "end": [1.05, 1.0]})
    assert r.status_code == 422 and "cm" in r.text
