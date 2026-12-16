"""도면 기준 구조 (지예, 2026-12-02): 도면을 맞추면 집 전체 벽·문·창·바닥은 도면으로 만들고,
스캔은 가구(오브젝트)와 3D 표현에 쓴다. 치수 없는 도면은 모양만 도면, 크기는 스캔에 맞춘다.
도면을 빼면 스캔 그대로 돌아간다."""
import math

import pytest
from fastapi.testclient import TestClient

from api import main
from core.service import Service
from worker.outline import _area, floor_outline

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from test_api_flow import PNG_1PX, SAMPLE, _reader, _whole_plan  # noqa: E402


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("USE_BLENDER", "0")
    svc = Service(storage=tmp_path)
    main.app.dependency_overrides[main.get_service] = lambda: svc
    yield TestClient(main.app)
    main.app.dependency_overrides.clear()


def _project(client):
    with open(SAMPLE, "rb") as f:
        return client.post("/api/projects", files={"file": ("room.usdz", f)}).json()["project_id"]


def _room(client, pid):
    return client.get(f"/api/projects/{pid}/room").json()


def _floor_area(room):
    from core.models import Room
    o = floor_outline(Room.model_validate(room).walls)
    return abs(_area(o)) if o else None


def test_matched_plan_builds_the_whole_house_and_keeps_scanned_furniture(client):
    from worker.plan_room import PlanOpening
    pid = _project(client)                       # 스캔: 5.2 × 3.6 방 하나 + 가구
    before = _room(client, pid)
    ops = [PlanOpening(type="window", wall=1, offset_mm=1200, width_mm=1500)]  # 스캔 밖 오른쪽 방 창
    _reader(client, _whole_plan(openings=ops))
    fp = client.post(f"/api/projects/{pid}/floorplan", files={"file": ("도면.png", PNG_1PX, "image/png")}).json()["floorplan"]
    assert fp["place"]["found"] and fp["applied"]["by"] == "plan"
    after = _room(client, pid)
    # 벽은 도면 집 전체 (바깥 4 + 가운데 칸막이 1, 칸막이가 닿는 위·아래 바깥벽은 거기서 나뉘어 7장), 바닥도 집 전체 (약 9.2 × 3.7)
    assert len(after["walls"]) == 7
    assert _floor_area(after) == pytest.approx((5.23 + 3.95 + 0.05) * 3.7, rel=0.03)
    assert _floor_area(after) > _floor_area(before) * 1.6
    # 스캔 밖 방의 창도 생긴다
    assert any(o["type"] == "window" for o in after["openings"] if o["opening_id"].startswith("f"))
    # 스캔 가구는 그대로 (자리·크기)
    assert after["objects"] == before["objects"]
    # 높이는 스캔 천장 높이
    assert {w["scanned"]["height_m"] for w in after["walls"]} == {before["walls"][0]["scanned"]["height_m"]}
    # 도면을 빼면 스캔 그대로
    client.delete(f"/api/projects/{pid}/floorplan")
    back = _room(client, pid)
    assert back["walls"] == before["walls"] and back["openings"] == before["openings"]


def test_scan_door_on_a_plan_wall_keeps_its_id_and_height(client):
    from worker.plan_room import PlanOpening
    pid = _project(client)  # 스캔 문 d1: 위 벽 x 0.6~1.5
    d1 = next(o for o in _room(client, pid)["openings"] if o["opening_id"] == "d1")
    # 도면: 같은 문이 x 0.7~1.6 (도면 벽 2번 = 위 바깥벽)
    _reader(client, _whole_plan(openings=[PlanOpening(type="door", wall=2, offset_mm=7630, width_mm=900)]))
    client.post(f"/api/projects/{pid}/floorplan", files={"file": ("도면.png", PNG_1PX, "image/png")})
    after = {o["opening_id"]: o for o in _room(client, pid)["openings"]}
    assert "d1" in after and after["d1"]["height_m"] == d1["height_m"] and after["d1"]["width_m"] == pytest.approx(0.9)
    assert not any(k.startswith("f") and v["type"] == "door" for k, v in after.items())  # 같은 문을 겹쳐 달지 않는다


def test_plan_without_dimensions_takes_its_size_from_the_scan(client):
    pid = _project(client)
    # 치수 없는 도면을 문 폭으로 어림했더니 실제보다 10% 크게 읽혔다 → 모양은 도면, 크기는 스캔
    big = _whole_plan(room_w=5.18)
    big = big.model_copy(update={"scale_from": "door_width", "walls": [w.model_copy(update={
        "x1": round(w.x1 * 1.1), "y1": round(w.y1 * 1.1), "x2": round(w.x2 * 1.1), "y2": round(w.y2 * 1.1)}) for w in big.walls]})
    _reader(client, big)
    fp = client.post(f"/api/projects/{pid}/floorplan", files={"file": ("도면.png", PNG_1PX, "image/png")}).json()["floorplan"]
    assert fp["place"]["found"], fp
    after = _room(client, pid)
    assert len(after["walls"]) == 7
    # 집 크기는 도면 그대로의 1.1배가 아니라 스캔 크기 (집 전체 9.2 × 3.7 m 남짓, 대각선 9.9 m)
    ends = [p for w in after["walls"] for p in (w["start"], w["end"])]
    span = max(math.dist(a, b) for a in ends for b in ends)
    assert span == pytest.approx(math.hypot(9.23, 3.7), abs=0.27)


def test_plan_and_scan_almost_the_same_asks_nothing(client):
    pid = _project(client)
    _reader(client, _whole_plan())                # 도면 왼쪽 방 안쪽 면 5.18, 스캔 5.15 → 3 cm
    fp = client.post(f"/api/projects/{pid}/floorplan", files={"file": ("도면.png", PNG_1PX, "image/png")}).json()["floorplan"]
    assert fp["diffs"] == []
    walls = _room(client, pid)["walls"]
    # 스캔한 방을 둘러싼 벽은 스캔이 봤고, 오른쪽 방 끝 벽은 도면에만 있다
    assert any(w["seen_m"] == [0.0, 0.0] for w in walls)
    assert sum(1 for w in walls if w["seen_m"] and w["seen_m"][1] - w["seen_m"][0] > 3) >= 3


def test_big_difference_keeps_the_plan_walls_and_asks_nothing(client):
    """벽의 구조·크기는 도면 (지예, 2026-12-07): 스캔과 30 cm 달라도 벽은 도면 자리 그대로, 스캔 가구는 그대로"""
    from worker.plan_room import room_from_plan
    pid = _project(client)
    before = _room(client, pid)
    plan = _whole_plan(room_w=5.45)                 # 도면은 왼쪽 방이 30 cm 더 넓다
    _reader(client, plan)
    fp = client.post(f"/api/projects/{pid}/floorplan", files={"file": ("도면.png", PNG_1PX, "image/png")}).json()["floorplan"]
    assert fp["place"]["found"], fp
    assert fp["diffs"] == []
    after = _room(client, pid)
    # 벽 길이·두께는 도면 그대로 (자리만 스캔 좌표로 옮긴 것), 스캔에만 있는 벽은 달지 않는다
    want = sorted((round(w.scanned.length_m, 2), w.thickness_m) for w in room_from_plan(plan).walls)
    assert sorted((round(w["scanned"]["length_m"], 2), w["thickness_m"]) for w in after["walls"]) == want
    assert all(w["wall_id"].startswith("f") for w in after["walls"])
    assert after["objects"] == before["objects"]
    # 고를 것이 없으니 고르기는 받지 않는다
    assert client.put(f"/api/projects/{pid}/floorplan/choice", json={"key": "f1", "pick": "plan"}).status_code == 404


def test_plan_wall_across_the_scanned_room_stays_but_is_open_where_the_scan_is_open(client):
    """스캔에서 뚫려 있는 곳은 도면 벽이 막지 못한다: 벽은 두고 그 구간을 트인 곳으로 낸다"""
    from worker.plan_room import PlanWall
    pid = _project(client)
    f = lambda x, y: (round((10 - y) * 1000), round(x * 1000))
    a, b = f(2.5, -0.05), f(2.5, 3.65)               # 스캔한 방 한가운데를 가로지르는 도면 칸막이
    plan = _whole_plan()
    plan = plan.model_copy(update={"walls": plan.walls + [PlanWall(x1=a[0], y1=a[1], x2=b[0], y2=b[1], exterior=False)]})
    _reader(client, plan)
    fp = client.post(f"/api/projects/{pid}/floorplan", files={"file": ("도면.png", PNG_1PX, "image/png")}).json()["floorplan"]
    assert fp["place"]["found"], fp
    after = _room(client, pid)
    cross = [w for w in after["walls"] if abs(w["start"][0] - 2.5) < 0.05 and abs(w["end"][0] - 2.5) < 0.05]
    assert len(cross) == 1                            # 벽은 도면 그대로 있다
    [gap] = [o for o in after["openings"] if o["wall_id"] == cross[0]["wall_id"]]
    assert gap["type"] == "opening" and gap["width_m"] == pytest.approx(3.4, abs=0.15) and gap["sill_m"] == 0


def test_plan_room_names_carry_into_the_merged_house(client):
    """도면 방 이름(1단계)이 스캔과 합친 집에도 이어진다. 스캔 방(왼쪽)은 도면이 거실이라 한 칸"""
    from worker.plan_room import PlanSpace
    pid = _project(client)
    plan = _whole_plan().model_copy(update={"spaces": [PlanSpace(names=["거실"], x_mm=8200, y_mm=2600),
                                                       PlanSpace(names=["침실"], x_mm=8200, y_mm=7230)]})
    _reader(client, plan)
    client.post(f"/api/projects/{pid}/floorplan", files={"file": ("도면.png", PNG_1PX, "image/png")})
    rooms = client.get(f"/api/projects/{pid}/rooms").json()["rooms"]
    assert sorted(r["name"] for r in rooms) == ["거실", "침실"]
    sofa = next(o for o in _room(client, pid)["objects"] if o["category"] == "sofa")
    from worker.rooms import _inside
    living = next(r for r in rooms if r["name"] == "거실")
    assert _inside((sofa["position"][0], sofa["position"][2]), living["polygon"])
    # 도면을 빼면 스캔 그대로 (스캔에는 이름이 없다)
    client.delete(f"/api/projects/{pid}/floorplan")
    assert _room(client, pid)["labels"] == []


def test_plan_door_swing_carries_onto_the_matching_scan_door(client):
    from worker.plan_room import PlanOpening
    pid = _project(client)
    door = PlanOpening(type="door", wall=2, offset_mm=7630, width_mm=900, hinge="end", swing="left")
    _reader(client, _whole_plan(openings=[door]))
    client.post(f"/api/projects/{pid}/floorplan", files={"file": ("도면.png", PNG_1PX, "image/png")})
    d1 = next(o for o in _room(client, pid)["openings"] if o["opening_id"] == "d1")
    assert (d1["hinge"], d1["swing"]) == ("end", "left")


def test_plan_fixtures_outside_the_scan_are_added_once_and_leave_with_the_plan(client):
    """스캔 안 한 욕실의 변기·세면대는 도면 것을 놓는다. 다시 맞춰도 겹쳐 쌓이지 않고, 도면을 빼면 같이 빠진다"""
    from worker.plan_room import PlanSpace
    pid = _project(client)
    before = _room(client, pid)
    plan = _whole_plan().model_copy(update={"spaces": [PlanSpace(names=["욕실"], x_mm=8200, y_mm=7200)]})  # 스캔 밖 오른쪽 방
    _reader(client, plan)
    client.post(f"/api/projects/{pid}/floorplan", files={"file": ("도면.png", PNG_1PX, "image/png")})
    after = _room(client, pid)
    extra = [o for o in after["objects"] if o not in before["objects"]]
    assert {o["category"] for o in extra} >= {"toilet", "sink"} and all(o["object_id"].startswith("f") for o in extra)
    assert all(o["position"][0] > 5.2 for o in extra)                 # 오른쪽 방 안
    assert [o for o in after["objects"] if o in before["objects"]] == before["objects"]   # 스캔 가구는 그대로
    again = client.put(f"/api/projects/{pid}/floorplan/place", json={"auto": True})
    assert again.status_code == 200, again.text
    assert _room(client, pid)["objects"] == after["objects"]
    client.delete(f"/api/projects/{pid}/floorplan")
    assert _room(client, pid)["objects"] == before["objects"]


def test_merged_plan_uses_whole_house_floor_and_restores_scan_floor_on_delete(client):
    """스캔 바닥이 일부만 덮더라도 도면을 합치면 부분 바닥을 비워 집 전체 바닥을 쓰고, 도면을 빼면 스캔 바닥으로 돌아간다"""
    pid = _project(client)
    before_floor = _room(client, pid)["floor"]
    _reader(client, _whole_plan())
    client.post(f"/api/projects/{pid}/floorplan", files={"file": ("도면.png", PNG_1PX, "image/png")})
    after = _room(client, pid)
    assert after["floor"] is None and after["floors"] is None
    client.delete(f"/api/projects/{pid}/floorplan")
    back = _room(client, pid)
    assert back["floor"] == before_floor


def test_cabinet_deepened_to_an_unseen_wall_keeps_its_scanned_front_when_the_plan_moves_that_wall(client, tmp_path):
    """천장까지 닿는 장(스캔 깊이 0.6)은 스캔만으로는 스캔 벽 면까지 깊어져 있다. 도면에서 그 벽 안쪽 면이 0.2 m 더 안쪽이면
    합친 집에서 장 등은 도면 벽 면에 닿고, 스캔이 잰 앞면은 제자리라 아일랜드까지 통로 1.16 m가 그대로다. 통째로 0.2 m 밀리지 않는다"""
    sys.path.insert(0, str(Path(__file__).parents[1] / "unit"))
    from test_scan_truth import _roomplan_like
    from worker.orient import _gap_behind, front_of
    from worker.plan_room import PlanRead, PlanWall

    _roomplan_like(tmp_path, [("Storage0", 1.543, 2.312, 0.6, 2.0, 0.941, 0.0),               # 앞면 z = 1.241, 등 틈 0.641
                              ("Storage1", 2.4, 0.908, 1.0, 2.0, 1.241 + 1.16 + 0.5, 180.0)])  # 아일랜드
    with open(tmp_path / "rp.usdz", "rb") as f:
        pid = client.post("/api/projects", data={"name": "장 줄"}, files={"file": ("rp.usdz", f, "model/vnd.usdz+zip")}).json()["project_id"]

    def gaps(room):
        from core.models import Room
        objs = sorted(Room.model_validate(room).objects, key=lambda o: o.bbox_m.h)
        island, row = objs[0], objs[-1]
        f = front_of(row.yaw_rad)
        front = tuple(row.position[i] + f[k] * row.bbox_m.d / 2 for k, i in enumerate((0, 2)))
        edge = tuple(island.position[i] - f[k] * island.bbox_m.d / 2 for k, i in enumerate((0, 2)))
        return row, _gap_behind(row, Room.model_validate(room).walls), (edge[0] - front[0]) * f[0] + (edge[1] - front[1]) * f[1]

    row, back, aisle = gaps(_room(client, pid))
    assert abs(back) < 0.002 and aisle == pytest.approx(1.16, abs=0.002) and row.bbox_m.d == pytest.approx(1.241, abs=0.002)

    # 도면: 안쪽 면 x 0 ~ 4, z 0.2 ~ 4 (장 뒤 벽 면이 스캔과 다른 자리), 오른쪽에 방 하나 더. 벽 두께 0.2
    mm = lambda v: round(v * 1000)
    lines = [((-0.1, 0.1), (7.1, 0.1), True), ((7.1, 0.1), (7.1, 4.1), True), ((7.1, 4.1), (-0.1, 4.1), True),
             ((-0.1, 4.1), (-0.1, 0.1), True), ((4.1, 0.1), (4.1, 4.1), False)]
    plan = PlanRead(readable=True, scale_from="dimensions",
                    walls=[PlanWall(x1=mm(a[0]), y1=mm(a[1]), x2=mm(b[0]), y2=mm(b[1]), exterior=e) for a, b, e in lines], openings=[])
    _reader(client, plan)
    r = client.post(f"/api/projects/{pid}/floorplan", files={"file": ("도면.png", PNG_1PX, "image/png")})
    assert r.status_code == 201 and r.json()["floorplan"]["applied"]["by"] == "plan", r.text

    row, back, aisle = gaps(_room(client, pid))
    assert abs(back) < 0.005, back                     # 등은 도면 벽 면
    assert aisle == pytest.approx(1.16, abs=0.005)     # 잰 앞면은 제자리
    assert row.bbox_m.d > 0.9 and row.scan_depth_m == pytest.approx(0.6, abs=0.002)  # 옮기지 않고 깊이로 메웠다


def _store_scan_heights(pid, heights):
    """천장 맞추기 전에 만든 집: room.json에 벽마다 잰 높이가 그대로 남아 있다"""
    svc = main.app.dependency_overrides[main.get_service]()
    room = svc._load_room(pid)
    for w, h in zip(room.walls, heights):
        w.scanned.height_m = h
    svc._save_room(pid, room)


@pytest.mark.parametrize("scanned, ceiling", [((2.30, 2.45, 2.31, 2.30), 2.45), ((2.30, 3.50, 2.31, 2.30), 2.4)])
def test_merged_walls_stand_at_the_tallest_scanned_wall_unless_it_is_an_outlier(client, scanned, ceiling):
    pid = _project(client)
    _store_scan_heights(pid, scanned)
    _reader(client, _whole_plan())
    client.post(f"/api/projects/{pid}/floorplan", files={"file": ("도면.png", PNG_1PX, "image/png")})
    assert {w["scanned"]["height_m"] for w in _room(client, pid)["walls"]} == {ceiling}


def test_closet_cell_on_a_plan_only_home_is_not_a_room(client):
    """도면만으로 만든 집: 침실 옆 붙박이장 칸(벽 사이 0.95 m)은 방·영역 목록에 나오지 않는다 (지예 2026-12-14).
    좁은 칸 기준(0.9 m)을 조금 넘어도 도면 읽기가 붙박이장으로 찾은 칸이면 수납장이다."""
    from worker.plan_room import PlanRead, PlanSymbol, PlanWall
    lines = [((0, 0), (5000, 0)), ((5000, 0), (5000, 4000)), ((5000, 4000), (0, 4000)), ((0, 4000), (0, 0)),
             ((4000, 0), (4000, 4000))]
    plan = PlanRead(readable=True, scale_from="dimensions",
                    walls=[PlanWall(x1=a[0], y1=a[1], x2=b[0], y2=b[1], exterior=i < 4) for i, (a, b) in enumerate(lines)],
                    symbols=[PlanSymbol(kind="closet", x1=4100, y1=100, x2=4900, y2=3900)])
    _reader(client, plan)
    r = client.post("/api/projects/from-plan", files={"file": ("우리집.png", PNG_1PX, "image/png")})
    assert r.status_code == 201, r.text
    pid = r.json()["project_id"]
    room = _room(client, pid)
    assert any(lb["text"] == "붙박이장" for lb in room["labels"])
    rooms = client.get(f"/api/projects/{pid}/rooms").json()["rooms"]
    assert [round(r["area_m2"]) for r in rooms] == [16]
    assert all("붙박이장" not in r["name"] for r in rooms)


def test_gap_cut_by_the_old_rule_is_closed_when_the_house_is_opened(client):
    """예전 규칙(나란한 스캔 벽에서 30 cm)으로 도면 벽에 낸 트인 곳은 집을 열 때 한 번 다시 보고 메운다 (2026-12-16).
    지금 규칙으로도 트일 곳(스캔에서 정말 뚫린 칸막이)과 고객이 단 창은 그대로 두고, 바꾸기 전 집은 따로 남겨 되돌릴 수 있다."""
    from worker.plan_room import PlanWall
    pid = _project(client)
    f = lambda x, y: (round((10 - y) * 1000), round(x * 1000))
    a, b = f(2.5, -0.05), f(2.5, 3.65)
    plan = _whole_plan()
    plan = plan.model_copy(update={"walls": plan.walls + [PlanWall(x1=a[0], y1=a[1], x2=b[0], y2=b[1], exterior=False)]})
    _reader(client, plan)
    assert client.post(f"/api/projects/{pid}/floorplan", files={"file": ("도면.png", PNG_1PX, "image/png")}).json()["floorplan"]["place"]["found"]
    svc = main.app.dependency_overrides[main.get_service]()
    room = svc.get_room(pid)
    cross = next(w for w in room.walls if abs(w.start[0] - 2.5) < 0.05 and abs(w.end[0] - 2.5) < 0.05)
    real = next(o for o in room.openings if o.wall_id == cross.wall_id)
    seen = next(w for w in room.walls if w.seen_m and w.seen_m[1] - w.seen_m[0] > 2 and w.wall_id != cross.wall_id)
    stale = real.model_copy(update={"opening_id": f"so{seen.wall_id}_0", "wall_id": seen.wall_id, "offset_m": 0.5, "width_m": 1.2})
    mine = real.model_copy(update={"opening_id": "u1", "type": "window", "wall_id": seen.wall_id, "offset_m": 2.0, "width_m": 0.8,
                                   "height_m": 1.0, "sill_m": 0.9})
    old = room.model_copy(update={"openings": room.openings + [stale, mine]})
    svc._save_room(pid, old)                       # 예전 규칙으로 만들어 둔 집
    p = svc.get_project(pid)
    p["floorplan"].pop("gaps", None)
    svc._save_project(p)

    ids = {o["opening_id"] for o in _room(client, pid)["openings"]}
    assert stale.opening_id not in ids and {real.opening_id, "u1"} <= ids
    backup = svc.pdir(pid) / "plan" / "room_before_gaps.json"
    assert stale.opening_id in backup.read_text(encoding="utf-8")
    assert svc.get_project(pid)["floorplan"]["gaps"] == 2


def _ring_gap(a, b):
    """두 테두리 꼭짓점이 서로의 가장 가까운 꼭짓점에서 떨어진 가장 큰 거리"""
    return max(min(math.dist(p, q) for q in b) for p in a)


def test_wall_move_limit_is_the_plan_outline_even_after_older_moves_went_past_it(client):
    """지예 12-16: 벽은 가장 먼 바깥 벽까지가 아니라 도면 밖으로 안 넘어가게. 테두리는 지금 벽이 아니라 도면에서 잡는다.
    도면에 맞춘 집의 도면 테두리는 맞춘 벽 테두리와 같은 자리이고, 예전에 도면 밖으로 밀어 둔 벽은 더 못 나간다"""
    from core.models import Room
    pid = _project(client)
    _reader(client, _whole_plan())
    assert client.post(f"/api/projects/{pid}/floorplan", files={"file": ("도면.png", PNG_1PX, "image/png")}).json()["floorplan"]["place"]["found"]
    room = _room(client, pid)
    walls = Room.model_validate({k: v for k, v in room.items() if k != "outline"}).walls
    assert _ring_gap(room["outline"], floor_outline(walls)) < 0.03 and _ring_gap(floor_outline(walls), room["outline"]) < 0.03

    svc = main.app.dependency_overrides[main.get_service]()
    got = svc.get_room(pid)
    right = max(got.walls, key=lambda w: w.start[0] + w.end[0])        # 오른쪽 바깥벽
    out = 1.0 if right.start[0] == right.end[0] else 0.0
    pushed = right.model_copy(update={"start": (right.start[0] + out, right.start[1]), "end": (right.end[0] + out, right.end[1])})
    old = got.model_copy(update={"walls": [pushed if w.wall_id == right.wall_id else w for w in got.walls], "outline": None})
    svc._save_room(pid, old)                     # 예전 규칙(새시째 밖으로)으로 도면 밖 1 m에 둔 벽
    assert _ring_gap(_room(client, pid)["outline"], room["outline"]) < 1e-3   # 테두리는 밀어 둔 벽이 아니라 도면 그대로
    assert client.post(f"/api/projects/{pid}/walls/{right.wall_id}/move", json={"distance_m": 0.5}).status_code == 422
    assert client.post(f"/api/projects/{pid}/walls/{right.wall_id}/move", json={"distance_m": -0.5}).status_code == 200
