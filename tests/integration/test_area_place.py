"""'배치하기'(auto-place)는 그 물건에 어울리는 영역 안에 놓는다. 베란다·현관에는 맞는 것만 (docs/specs/areas.md)."""
import math

import pytest
from api import main
from core import config
from core.models import RoomLabel, ScannedDims, Wall
from core.service import Service
from fastapi.testclient import TestClient
from recommender.areas import _inside

APT = config.ROOT / "data" / "samples" / "apt_living_kitchen.usdz"  # 7.8 × 4.6 m 한 칸
KITCHEN = [[0, 0], [3, 0], [3, 4.6], [0, 4.6]]
VERANDA = [[5.8, 0], [7.8, 0], [7.8, 4.6], [5.8, 4.6]]


@pytest.fixture
def c(tmp_path):
    s = Service(storage=tmp_path / "st")
    main.app.dependency_overrides[main.get_service] = lambda: s
    yield TestClient(main.app), s
    main.app.dependency_overrides.clear()


@pytest.fixture
def pid(c):
    cl, _ = c
    with open(APT, "rb") as f:
        pid = cl.post("/api/projects", files={"file": ("a.usdz", f)}, data={"scanned_by": "customer"}).json()["project_id"]
    cl.put(f"/api/projects/{pid}/objects/hidden", json={"hidden": True})  # 빈 집
    return pid


def place(cl, pid, sku):
    r = cl.post(f"/api/projects/{pid}/auto-place", json={"sku": sku})
    assert r.status_code == 200, r.text
    return r.json()


def zone(cl, pid, purpose, poly, name=None):
    r = cl.post(f"/api/projects/{pid}/zones", json={"purpose": purpose, "polygon_m": poly, **({"name": name} if name else {})})
    assert r.status_code == 201, r.text


def test_fridge_goes_into_the_kitchen_zone_not_the_veranda(c, pid):
    cl, _ = c
    zone(cl, pid, "kitchen", KITCHEN)
    zone(cl, pid, "veranda", VERANDA)
    out = place(cl, pid, "DEMO-RF-01")
    assert _inside(out["placement"]["center_xz"], KITCHEN)
    assert out["area"] == {"kind": "in", "name": "주방", "missed": None}


def test_without_a_kitchen_zone_the_fridge_still_skips_the_veranda(c, pid):
    cl, _ = c
    zone(cl, pid, "veranda", VERANDA)
    out = place(cl, pid, "DEMO-RF-01")
    assert not _inside(out["placement"]["center_xz"], VERANDA)
    assert out["area"]["kind"] == "avoid"


def test_washer_may_go_on_the_veranda(c, pid):
    cl, s = c
    washer = next(p for p in s.catalog.products if p.category == "washer")
    zone(cl, pid, "kitchen", KITCHEN)
    zone(cl, pid, "veranda", VERANDA)
    out = place(cl, pid, washer.sku)
    assert _inside(out["placement"]["center_xz"], VERANDA)


def test_sofa_goes_to_the_living_zone(c, pid):
    cl, _ = c
    zone(cl, pid, "kitchen", KITCHEN)
    zone(cl, pid, "living", [[3, 0], [5.8, 0], [5.8, 4.6], [3, 4.6]])
    out = place(cl, pid, "decor:sofa")
    assert 3 <= out["placement"]["center_xz"][0] <= 5.8


def test_plan_room_named_balcony_is_avoided_even_without_drawn_zones(c, pid):
    """영역을 안 그린 예전 집도: 도면에 '발코니'라고 적힌 칸에는 냉장고를 놓지 않는다."""
    cl, s = c
    room = s.get_room(pid)
    room.walls.append(Wall(wall_id="wsplit", start=(5.8, 0.0), end=(5.8, 4.6), thickness_m=0.1,
                           scanned=ScannedDims(length_m=4.6, height_m=2.4)))
    room.labels = [RoomLabel(text="발코니", at=(6.8, 2.3)), RoomLabel(text="거실", at=(2.0, 2.3))]
    s._save_room(pid, room)
    out = place(cl, pid, "DEMO-RF-01")
    assert out["placement"]["center_xz"][0] < 5.8


def split_house(s, pid):
    room = s.get_room(pid)
    room.walls.append(Wall(wall_id="wsplit", start=(5.8, 0.0), end=(5.8, 4.6), thickness_m=0.1,
                           scanned=ScannedDims(length_m=4.6, height_m=2.4)))
    room.labels = [RoomLabel(text="발코니", at=(6.8, 2.3)), RoomLabel(text="거실·주방", at=(2.0, 2.3))]
    s._save_room(pid, room)


def test_zones_are_prefilled_from_plan_room_names(c, pid):
    """도면에 적힌 방 이름으로 영역을 미리 만든다. 이름이 여러 용도면 앞의 것을 용도로, 이름은 그대로."""
    cl, s = c
    split_house(s, pid)
    r = cl.post(f"/api/projects/{pid}/zones/from-rooms")
    assert r.status_code == 200, r.text
    got = {z["name"]: z["purpose"] for z in r.json()["zones"]}
    assert got == {"발코니": "veranda", "거실·주방": "living"}
    assert len(cl.get(f"/api/projects/{pid}/zones").json()) == 2


def test_open_plan_room_with_kitchen_and_living_names_gets_both_zones(c, pid):
    """벽 없이 이어진 주방·거실 (집도면의 '주방 및 식당' + '거실'): 한 칸이라도 이름마다 영역을 나눈다.
    전에는 거실 하나만 만들어 하우니가 주방을 못 골랐다 (12-15)."""
    cl, s = c
    room = s.get_room(pid)
    room.walls.append(Wall(wall_id="wsplit", start=(5.8, 0.0), end=(5.8, 4.6), thickness_m=0.1,
                           scanned=ScannedDims(length_m=4.6, height_m=2.4)))
    room.labels = [RoomLabel(text="발코니", at=(6.8, 2.3)), RoomLabel(text="주방 및 식당", at=(1.2, 2.3)),
                   RoomLabel(text="거실", at=(4.4, 2.3))]
    s._save_room(pid, room)
    zs = {z["name"]: z for z in cl.post(f"/api/projects/{pid}/zones/from-rooms").json()["zones"]}
    assert {n: z["purpose"] for n, z in zs.items()} == {"발코니": "veranda", "주방 및 식당": "kitchen", "거실": "living"}
    assert _inside((1.0, 2.3), zs["주방 및 식당"]["polygon_m"]) and _inside((5.0, 2.3), zs["거실"]["polygon_m"])
    assert not _inside((5.0, 2.3), zs["주방 및 식당"]["polygon_m"])


def test_prefill_does_nothing_when_zones_exist(c, pid):
    cl, s = c
    split_house(s, pid)
    zone(cl, pid, "kitchen", KITCHEN)
    r = cl.post(f"/api/projects/{pid}/zones/from-rooms")
    assert r.status_code == 200 and r.json()["zones"] == []
    assert len(cl.get(f"/api/projects/{pid}/zones").json()) == 1


def test_full_kitchen_zone_is_reported_as_missed(c, pid):
    """주방 영역이 벽에서 떨어진 작은 칸이라 냉장고가 안 들어가면 다른 곳에 놓고 '주방에 자리가 없었다'고 알려 준다."""
    cl, _ = c
    zone(cl, pid, "kitchen", [[3, 1.5], [3.6, 1.5], [3.6, 2.1], [3, 2.1]])  # 벽에서 떨어진 작은 칸
    out = place(cl, pid, "DEMO-RF-01")
    assert out["area"]["kind"] != "in"
    assert out["area"]["missed"] == "주방"


def test_deleted_zone_comes_back_with_the_products_placed_in_it(c, pid):
    """영역을 지우면 그 안에 놓은 제품도 빠진다. 되돌리기(restore)는 같은 번호로 영역과 그 제품을 함께 살린다."""
    cl, _ = c
    zone(cl, pid, "kitchen", KITCHEN, name="우리 주방")
    zid = cl.get(f"/api/projects/{pid}/zones").json()[0]["zone_id"]
    r = cl.post(f"/api/projects/{pid}/placements", json={"sku": "DEMO-RF-01", "zone_id": zid})
    assert r.status_code == 200, r.text
    placed = [x["placement_id"] for x in cl.get(f"/api/projects/{pid}").json()["scene_state"]["placements"] if x.get("zone_id") == zid]
    assert placed
    assert cl.delete(f"/api/projects/{pid}/zones/{zid}").status_code == 204
    assert not [x for x in cl.get(f"/api/projects/{pid}").json()["scene_state"]["placements"] if x["placement_id"] in placed]
    r = cl.post(f"/api/projects/{pid}/zones/{zid}/restore")
    assert r.status_code == 200, r.text
    assert r.json()["zone_id"] == zid and r.json()["name"] == "우리 주방"
    back = [x["placement_id"] for x in cl.get(f"/api/projects/{pid}").json()["scene_state"]["placements"]]
    assert set(placed) <= set(back)
    assert cl.post(f"/api/projects/{pid}/zones/{zid}/restore").status_code == 404  # 한 번만 살린다


def test_old_auto_zones_are_fixed_once_when_listed(c, pid):
    """예전 규칙으로 미리 만든 영역: 붙박이장 칸 '방'은 지우고, 여러 도면 이름을 이어 붙인 이름은 하나로. 고칠 게 없으면 저장하지 않는다."""
    cl, s = c
    room = s.get_room(pid)
    room.walls += [Wall(wall_id="wc1", start=(0.0, 0.6), end=(2.4, 0.6), thickness_m=0.1, scanned=ScannedDims(length_m=2.4, height_m=2.4)),
                   Wall(wall_id="wc2", start=(2.4, 0.0), end=(2.4, 0.6), thickness_m=0.1, scanned=ScannedDims(length_m=0.6, height_m=2.4))]
    room.labels = [RoomLabel(text="발코니", at=(6.8, 2.3)), RoomLabel(text="주방 및 식당", at=(2.0, 2.3)), RoomLabel(text="거실", at=(5.0, 3.0))]
    s._save_room(pid, room)
    from worker.rooms import find_rooms
    cells = sorted(find_rooms(s._standing(s.get_room(pid), s.get_project(pid)).walls)[0], key=lambda r: r["area_m2"])
    closet, big = cells[0], cells[-1]
    s.db.put("zone", "z_old1", {"zone_id": "z_old1", "project_id": pid, "purpose": "room", "name": "방", "polygon_m": closet["polygon"],
                                "wall_ids": [], "style_tags": {"palette": [], "materials": []}}, parent=pid)
    s.db.put("zone", "z_old2", {"zone_id": "z_old2", "project_id": pid, "purpose": "veranda", "name": "발코니·주방 및 식당·거실",
                                "polygon_m": big["polygon"], "wall_ids": [], "style_tags": {"palette": [], "materials": []}}, parent=pid)
    got = {z["zone_id"]: (z["purpose"], z["name"]) for z in cl.get(f"/api/projects/{pid}/zones").json()}
    assert got == {"z_old2": ("living", "거실")}
    v = s.get_project(pid)["version"]
    cl.get(f"/api/projects/{pid}/zones")
    assert s.get_project(pid)["version"] == v  # 고칠 게 없으면 읽기만 한다


def test_open_scan_with_kitchen_and_living_names_places_by_name(c, pid):
    """벽이 다 닫히지 않은 스캔(방이 하나로만 잡힘)에도 주방·거실 이름이 있으면 이름 자리 쪽으로 나눠 찾는다.
    12-15 실제 사이트: 영역이 없어 냉장고가 거실에, 벽걸이 TV가 주방 벽에 놓였다."""
    cl, s = c
    room = s.get_room(pid)
    room.labels = [RoomLabel(text="주방", at=(1.0, 2.3)), RoomLabel(text="거실", at=(6.5, 2.3))]
    s._save_room(pid, room)
    fridge = place(cl, pid, "DEMO-RF-01")
    assert fridge["placement"]["center_xz"][0] < 3.75
    assert fridge["area"]["kind"] == "in" and fridge["area"]["name"] == "주방"
    tv = place(cl, pid, "OLED65C5ENA")
    assert tv["placement"]["center_xz"][0] > 3.75
    assert tv["area"]["kind"] == "in" and tv["area"]["name"] == "거실"


def test_open_living_beside_a_closed_kitchen_keeps_the_fridge_behind_the_kitchen_wall(c, pid):
    """주방만 벽으로 닫히고 거실은 한쪽이 트인 스캔: 이름 사이 가운데 선이 주방 벽을 넘어 거실 쪽을 주방으로 치지 않는다."""
    cl, s = c
    from core.models import Room
    W = lambda i, a, b: Wall(wall_id=i, start=a, end=b, thickness_m=0.1, scanned=ScannedDims(length_m=1.0, height_m=2.4))  # noqa: E731
    s._save_room(pid, Room(source="roomplan_usdz", walls=[
        W("k1", (0, 0), (3, 0)), W("k2", (3, 0), (3, 4.6)), W("k3", (3, 4.6), (0, 4.6)), W("k4", (0, 4.6), (0, 0)),
        W("l1", (3, 0), (8, 0)), W("l2", (8, 0), (8, 4.6))], floor=[(0, 0), (8, 0), (8, 4.6), (0, 4.6)],
        labels=[RoomLabel(text="주방", at=(1.5, 2.3)), RoomLabel(text="거실", at=(6.0, 2.3))]))
    living = [a for a in s._areas(s.get_room(pid), s.get_project(pid)) if "living" in a.purposes]
    assert living and not any(a.has((1.5, 2.3)) for a in living)  # 닫힌 주방 칸은 거실이 아니다
    fridge = place(cl, pid, "DEMO-RF-01")
    assert fridge["placement"]["center_xz"][0] < 3.0
    tv = place(cl, pid, "OLED65C5ENA")
    assert tv["placement"]["center_xz"][0] > 3.0


def _open_plan(s, pid):
    room = s.get_room(pid)
    room.walls.append(Wall(wall_id="wsplit", start=(5.8, 0.0), end=(5.8, 4.6), thickness_m=0.1,
                           scanned=ScannedDims(length_m=4.6, height_m=2.4)))
    room.labels = [RoomLabel(text="발코니", at=(6.8, 2.3)), RoomLabel(text="주방 및 식당", at=(1.2, 1.0)),
                   RoomLabel(text="거실", at=(4.4, 3.6))]
    s._save_room(pid, room)


def _square(poly):
    import math
    return all(min(a % 90, 90 - a % 90) < 0.05 for a in
               (math.degrees(math.atan2(q[1] - p[1], q[0] - p[0])) for p, q in zip(poly, poly[1:] + poly[:1])
                if math.dist(p, q) > 1e-6))


def test_open_plan_split_line_runs_along_the_walls(c, pid):
    """이름 자리가 비스듬히 떨어져 있어도 주방·거실 경계는 벽과 나란하다 (12-17 지예: 대각선 경계)"""
    cl, s = c
    _open_plan(s, pid)
    zs = {z["name"]: z for z in cl.post(f"/api/projects/{pid}/zones/from-rooms").json()["zones"]}
    assert _square(zs["주방 및 식당"]["polygon_m"]) and _square(zs["거실"]["polygon_m"])


def test_old_diagonal_auto_zones_are_squared_when_read(c, pid):
    """예전에 대각선으로 나뉘어 저장된 자동 영역은 영역을 읽을 때 벽과 나란한 경계로 바로잡는다. 손댄 영역은 그대로"""
    from worker.rooms import bisect_by_spots
    cl, s = c
    _open_plan(s, pid)
    cell = next(r["polygon"] for r in s.rooms(pid)["rooms"] if _inside((1.2, 1.0), r["polygon"]))
    old_k, old_l = bisect_by_spots(cell, [(1.2, 1.0), (4.4, 3.6)])
    assert not _square(old_k)
    s.create_zone(pid, "kitchen", [list(p) for p in old_k], name="주방 및 식당")
    s.create_zone(pid, "living", [list(p) for p in old_l], name="거실")
    zs = {z["name"]: z for z in cl.get(f"/api/projects/{pid}/zones").json()}
    assert _square(zs["주방 및 식당"]["polygon_m"]) and _square(zs["거실"]["polygon_m"])
    assert _inside((1.2, 1.0), zs["주방 및 식당"]["polygon_m"]) and _inside((4.4, 3.6), zs["거실"]["polygon_m"])


def test_old_diagonal_zone_the_user_reshaped_is_left_alone(c, pid):
    from worker.rooms import bisect_by_spots
    cl, s = c
    _open_plan(s, pid)
    cell = next(r["polygon"] for r in s.rooms(pid)["rooms"] if _inside((1.2, 1.0), r["polygon"]))
    old_k, _ = bisect_by_spots(cell, [(1.2, 1.0), (4.4, 3.6)])
    s.create_zone(pid, "kitchen", [list(p) for p in old_k], name="주방 및 식당")
    s.create_zone(pid, "living", [[3.5, 2.5], [5.7, 2.5], [5.7, 4.5], [3.5, 4.5]], name="거실")  # 거실은 손으로 다시 그림
    got = {z["name"]: z["polygon_m"] for z in cl.get(f"/api/projects/{pid}/zones").json()}
    assert not _square(got["주방 및 식당"])


def test_thin_slanted_other_zone_is_removed_on_tidy(c, pid):
    """예전에 대각선 경계 위에 다시 그려 남은 세모 '기타' 띠는 영역·설비 창을 열 때 지운다. 그 위 제품은 남는다"""
    cl, s = c
    zone(cl, pid, "kitchen", [[0, 0], [3, 0], [3, 4.6], [0, 4.6]])
    zone(cl, pid, "living", [[3.4, 0], [5.8, 0], [5.8, 4.6], [3.4, 4.6]])
    zone(cl, pid, "other", [[3, 0], [3.4, 0], [3, 4.6]], name="기타")
    zone(cl, pid, "other", [[6.0, 0.5], [7.5, 0.5], [7.5, 2.0], [6.0, 2.0]], name="기타")
    r = cl.post(f"/api/projects/{pid}/zones/tidy")
    assert r.status_code == 200 and r.json()["changed"]
    others = [z for z in cl.get(f"/api/projects/{pid}/zones").json() if z["purpose"] == "other"]
    assert len(others) == 1 and _inside((6.5, 1.0), others[0]["polygon_m"])  # 넓은 기타는 그대로


def _corner_plan(s, pid):
    """주방(위) 아래 오른쪽 복도 구석은 주방으로만 트여 있고 거실과는 장 벽으로 막힌 집 (12-17 지예 캡처)"""
    cell = [(0, 0), (10, 0), (10, 4), (9, 4), (9, 6), (7, 6), (7, 4), (5, 4), (5, 10), (0, 10)]
    room = s.get_room(pid)
    room.walls = [Wall(wall_id=f"wc{k}", start=a, end=b, thickness_m=0.1, scanned=ScannedDims(length_m=math.dist(a, b), height_m=2.4))
                  for k, (a, b) in enumerate(zip(cell, cell[1:] + cell[:1]))]
    room.openings, room.objects = [], []
    room.labels = [RoomLabel(text="주방 및 식당", at=(5, 2)), RoomLabel(text="거실", at=(2.5, 7))]
    s._save_room(pid, room)
    return next(r["polygon"] for r in s.rooms(pid)["rooms"] if _inside((5, 2), r["polygon"]))


def test_blocked_corner_past_the_split_line_goes_to_the_open_side(c, pid):
    """선 아래라도 거실과 막힌 복도 구석은 주방 몫. 예전 나누기로 저장된 집도 읽을 때 바로잡는다"""
    from worker.rooms import split_by_spots
    cl, s = c
    cell = _corner_plan(s, pid)
    old_k, old_l = split_by_spots(cell, [(5, 2), (2.5, 7)], apart=False)
    assert _inside((8, 5), old_l)  # 예전엔 거실로 붙었다
    s.create_zone(pid, "kitchen", [list(p) for p in old_k], name="주방 및 식당")
    s.create_zone(pid, "living", [list(p) for p in old_l], name="거실")
    zs = {z["name"]: z["polygon_m"] for z in cl.get(f"/api/projects/{pid}/zones").json()}
    assert _inside((8, 5), zs["주방 및 식당"]) and not _inside((8, 5), zs["거실"])
    assert _inside((2.5, 7), zs["거실"])



def test_prefill_zones_talks_to_db_a_few_times_not_per_zone(c, pid):
    """운영 DB(Supabase)는 왕복마다 수십 ms라, 영역 19개를 하나씩 저장하면 15초 걸렸다 (12-17).
    영역 수와 상관없이 몇 번만 오간다. 만든 영역은 그대로 저장되고 집 버전도 오른다."""
    cl, s = c
    room = s.get_room(pid)
    room.walls.append(Wall(wall_id="wsplit", start=(5.8, 0.0), end=(5.8, 4.6), thickness_m=0.1,
                           scanned=ScannedDims(length_m=4.6, height_m=2.4)))
    room.labels = [RoomLabel(text="발코니", at=(6.8, 2.3)), RoomLabel(text="주방 및 식당", at=(1.2, 2.3)),
                   RoomLabel(text="거실", at=(4.4, 2.3))]
    s._save_room(pid, room)
    v0 = s.get_project(pid)["version"]
    n = {"calls": 0}
    for k in ("get", "put", "list", "next_id", "next_ids", "put_many", "delete"):
        f = getattr(s.db, k)
        setattr(s.db, k, lambda *a, _f=f, **kw: (n.__setitem__("calls", n["calls"] + 1), _f(*a, **kw))[1])
    made = s.zones_from_rooms(pid)
    assert len(made) == 3 and n["calls"] <= 15, n  # 예전엔 영역마다 10번 넘게 (3개에 39번)
    stored = {z["zone_id"]: z for z in s.db.list("zone", parent=pid)}
    assert [z["zone_id"] for z in made] == list(stored)
    assert {z["name"] for z in stored.values()} == {"발코니", "주방 및 식당", "거실"}
    assert all(z["auto_wall_ids"] for z in stored.values())
    assert s.get_project(pid)["version"] > v0
