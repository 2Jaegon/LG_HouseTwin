"""새로 그린 영역이 기존 영역과 겹치면 새 영역이 그 자리를 차지하고, 기존 영역에 남은 곳은 '기타'가 된다."""
import importlib.util
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from api import main
from core.service import Service
from core.kitchen_area import in_poly, poly_area

_spec = importlib.util.spec_from_file_location("zone_overlap_fixture", Path(__file__).with_name("test_spaces_builtin.py"))
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)


def box(x0, y0, x1, y1):
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


def area(z):
    return poly_area(z["polygon_m"])


@pytest.fixture
def env(tmp_path):
    svc = Service(storage=tmp_path / "st")
    plan = _mod.rect(8000, 4500, [{"type": "door", "wall": 3, "offset_mm": 600, "width_mm": 900}])
    pid = svc.create_project_from_plan(b"\x89PNG\r\n\x1a\n", "z.png", reader=lambda *a: plan)["project_id"]
    for z in svc.list_zones(pid):
        svc.delete_zone(pid, z["zone_id"])
    return svc, pid


def no_overlap(zones):
    # 5 cm 간격 점마다 덮은 영역이 둘 이상이면 겹친 것
    for i in range(1, 160):
        for j in range(1, 90):
            p = (i * 0.05 + 0.001, j * 0.05 + 0.001)
            on = [z["name"] for z in zones if in_poly(p, z["polygon_m"])]
            assert len(on) <= 1, (p, on)


def test_living_drawn_inside_old_living_takes_its_place_and_rest_becomes_other(env):
    svc, pid = env
    old = svc.create_zone(pid, "living", box(0, 0, 8, 4.5), name="거실")
    new = svc.create_zone(pid, "living", box(2, 1, 5, 3.5), name="거실", replace_overlap=True)
    zones = svc.list_zones(pid)
    no_overlap(zones)
    livings = [z for z in zones if z["purpose"] == "living"]
    assert [z["zone_id"] for z in livings] == [new["zone_id"]]
    rest = [z for z in zones if z["zone_id"] != new["zone_id"]]
    # 둘레에 남은 곳은 이어져 있으니 기타 하나 (예전엔 가운데로 잘려 둘이었다, 12-16)
    assert len(rest) == 1 and rest[0]["purpose"] == "other" and rest[0]["name"] == "기타"
    assert rest[0]["zone_id"] == old["zone_id"]
    assert not in_poly((3.5, 2.25), rest[0]["polygon_m"]) and in_poly((1, 2), rest[0]["polygon_m"])
    assert sum(area(z) for z in rest) == pytest.approx(8 * 4.5 - 3 * 2.5, abs=0.05)


def test_mostly_covered_zone_keeps_only_its_own_part_as_other(env):
    svc, pid = env
    old = svc.create_zone(pid, "kitchen", box(0, 0, 4, 4.5), name="주방")
    svc.create_zone(pid, "living", box(1, 0, 8, 4.5), name="거실", replace_overlap=True)  # 주방 3/4을 덮는다
    z = svc.get_zone(pid, old["zone_id"])
    assert z["purpose"] == "other" and z["name"] == "기타"
    assert area(z) == pytest.approx(1 * 4.5, abs=0.02)
    no_overlap(svc.list_zones(pid))


@pytest.mark.parametrize("edge", [4.1, 5])  # 격자·벽 두께만큼 조금 걸친 것, 일부를 덮은 것
def test_room_next_door_gives_only_the_overlapped_part_and_stays_a_room(env, edge):
    svc, pid = env
    room = svc.create_zone(pid, "room", box(4, 0, 8, 4.5), name="방 1")
    svc.create_zone(pid, "living", box(0, 0, edge, 4.5), name="거실", replace_overlap=True)
    z = svc.get_zone(pid, room["zone_id"])
    assert (z["purpose"], z["name"]) == ("room", "방 1")
    assert area(z) == pytest.approx((8 - edge) * 4.5, abs=0.02)
    no_overlap(svc.list_zones(pid))


def test_tidy_leaves_a_room_next_door_a_room(env):
    svc, pid = env
    room = svc.create_zone(pid, "bedroom", box(4, 0, 8, 4.5), name="침실 1")
    svc.create_zone(pid, "living", box(0, 0, 4.1, 4.5), name="거실")  # 예전에 조금 걸친 채 저장된 거실
    svc.tidy_zone_overlaps(pid)
    z = svc.get_zone(pid, room["zone_id"])
    assert (z["purpose"], z["name"]) == ("bedroom", "침실")  # 침실이 하나뿐이라 번호 없이


def test_neighbours_sharing_an_edge_are_left_alone(env):
    svc, pid = env
    old = svc.create_zone(pid, "kitchen", box(0, 0, 4, 4.5), name="주방")
    svc.create_zone(pid, "living", box(4, 0, 8, 4.5), name="거실", replace_overlap=True)
    assert svc.get_zone(pid, old["zone_id"]) == old


def test_fully_covered_zone_goes_away_and_its_products_move_to_the_new_zone(env):
    svc, pid = env
    old = svc.create_zone(pid, "bedroom", box(1, 1, 3, 3), name="방")
    p = svc.get_project(pid)
    p["scene_state"]["placements"].append({"placement_id": "pl_test", "zone_id": old["zone_id"], "sku": "X"})
    svc._save_project(p)
    new = svc.create_zone(pid, "living", box(0, 0, 8, 4.5), name="거실", replace_overlap=True)
    assert [z["zone_id"] for z in svc.list_zones(pid)] == [new["zone_id"]]
    moved = [x for x in svc.get_project(pid)["scene_state"]["placements"] if x["placement_id"] == "pl_test"]
    assert moved and moved[0]["zone_id"] == new["zone_id"]


def test_undo_puts_every_old_zone_and_product_back(env):
    svc, pid = env
    a = svc.create_zone(pid, "living", box(0, 0, 8, 4.5), name="거실")
    b = svc.create_zone(pid, "kitchen", box(5.5, 3.5, 7.5, 4.5), name="주방")
    svc.place_product(pid, b["zone_id"], "G646MEE021")
    pl_id = svc.get_project(pid)["scene_state"]["placements"][-1]["placement_id"]
    before = sorted(svc.list_zones(pid), key=lambda z: z["zone_id"])
    new = svc.create_zone(pid, "living", box(2, 1, 7.5, 4.5), name="거실", replace_overlap=True)
    assert new["clip"]["changed"] or new["clip"]["removed"]
    svc.undo_create_zone(pid, new["zone_id"])
    assert sorted(svc.list_zones(pid), key=lambda z: z["zone_id"]) == before
    pl = [x for x in svc.get_project(pid)["scene_state"]["placements"] if x["placement_id"] == pl_id]
    assert pl and pl[0]["zone_id"] == b["zone_id"]
    assert a["zone_id"] in {z["zone_id"] for z in svc.list_zones(pid)}


def test_web_drawing_replaces_overlap_and_undo_route_restores(env):
    svc, pid = env
    main.app.dependency_overrides[main.get_service] = lambda: svc
    try:
        with TestClient(main.app) as c:
            old = c.post(f"/api/projects/{pid}/zones", json={"purpose": "living", "polygon_m": box(0, 0, 8, 4.5), "name": "거실"}).json()
            r = c.post(f"/api/projects/{pid}/zones", json={"purpose": "living", "polygon_m": box(2, 1, 5, 3.5), "replace_overlap": True})
            assert r.status_code == 201, r.text
            assert svc.get_zone(pid, old["zone_id"])["name"] == "기타"
            u = c.post(f"/api/projects/{pid}/zones/{r.json()['zone_id']}/undo-create")
            assert u.status_code == 200, u.text
            assert [z["zone_id"] for z in svc.list_zones(pid)] == [old["zone_id"]]
            assert svc.get_zone(pid, old["zone_id"])["name"] == "거실"
    finally:
        main.app.dependency_overrides.clear()


def test_tidy_cleans_overlaps_saved_before_the_fix_newest_wins(env):
    svc, pid = env
    old = svc.create_zone(pid, "living", box(0, 0, 5, 4.5), name="거실")  # 도면 방 이름으로 미리 채운 거실
    kitchen = svc.create_zone(pid, "kitchen", box(5, 0, 8, 4.5), name="주방")
    mine = svc.create_zone(pid, "living", box(1, 1, 6, 3), name="거실")  # 예전에 겹친 채 저장된, 나중에 그린 거실
    r = svc.tidy_zone_overlaps(pid)
    assert r["changed"]
    zones = svc.list_zones(pid)
    no_overlap(zones)
    assert [z["zone_id"] for z in zones if z["purpose"] == "living"] == [mine["zone_id"]]
    assert svc.get_zone(pid, old["zone_id"])["name"] == "기타"  # 같은 거실은 남은 곳이 기타
    assert svc.get_zone(pid, kitchen["zone_id"])["name"] == "주방"  # 조금 덮인 옆 주방은 겹친 곳만 내주고 주방 그대로
    assert area(svc.get_zone(pid, kitchen["zone_id"])) == pytest.approx(3 * 4.5 - 1 * 2, abs=0.02)
    v = svc.get_project(pid)["version"]
    assert not svc.tidy_zone_overlaps(pid)["changed"]
    assert svc.get_project(pid)["version"] == v  # 정리할 게 없으면 집을 바꾸지 않는다


def test_dragging_a_corner_into_a_neighbour_takes_that_part_and_undo_gives_it_back(env):
    svc, pid = env
    kitchen = svc.create_zone(pid, "kitchen", box(5, 0, 8, 4.5), name="주방")
    living = svc.create_zone(pid, "living", box(0, 0, 5, 4.5), name="거실")
    z = svc.update_zone(pid, living["zone_id"], polygon_m=box(0, 0, 6, 4.5), replace_overlap=True)
    assert svc.get_zone(pid, kitchen["zone_id"])["name"] == "주방"
    assert area(svc.get_zone(pid, kitchen["zone_id"])) == pytest.approx(2 * 4.5, abs=0.02)
    no_overlap(svc.list_zones(pid))
    svc.update_zone(pid, living["zone_id"], polygon_m=box(0, 0, 5, 4.5))
    svc.undo_zone_clip(pid, z["clip"]["id"])
    assert svc.get_zone(pid, kitchen["zone_id"]) == kitchen


def test_tidy_and_undo_clip_routes(env):
    svc, pid = env
    main.app.dependency_overrides[main.get_service] = lambda: svc
    try:
        with TestClient(main.app) as c:
            svc.create_zone(pid, "living", box(0, 0, 8, 4.5), name="거실")
            svc.create_zone(pid, "living", box(2, 1, 5, 3.5), name="거실")
            r = c.post(f"/api/projects/{pid}/zones/tidy")
            assert r.status_code == 200 and r.json()["changed"], r.text
            no_overlap(svc.list_zones(pid))
            k = svc.create_zone(pid, "kitchen", box(6, 0, 8, 1), name="주방")
            p = c.patch(f"/api/projects/{pid}/zones/{k['zone_id']}", json={"polygon_m": box(6, 0, 8, 1), "replace_overlap": True})
            assert p.status_code == 200, p.text
    finally:
        main.app.dependency_overrides.clear()


def test_tidy_reads_the_zones_once_not_once_per_pair(env):
    # 영역·설비 창을 열 때마다 부른다. 영역마다 앞 영역을 다시 하나씩 읽어 운영 DB(원격)에서 2초씩 걸렸다
    svc, pid = env
    for i in range(8):
        svc.create_zone(pid, "room", box(i, 0, i + 1, 1), name=f"방 {i}")
    real, n = svc.db.get, []
    svc.db.get = lambda kind, *a, **k: (n.append(kind) if kind == "zone" else None) or real(kind, *a, **k)
    svc.tidy_zone_overlaps(pid)
    assert n.count("zone") <= 2


def test_tidy_joins_other_pieces_split_before_the_fix(env):
    # 12-16 전에는 거실 가운데에 그리면 둘레가 가운데로 잘려 '기타' 둘로 저장됐다. 창을 열 때 이어진 기타는 하나로 합친다
    svc, pid = env
    a = svc.create_zone(pid, "other", [[0, 0], [3.5, 0], [3.5, 1], [2, 1], [2, 3.5], [3.5, 3.5], [3.5, 4.5], [0, 4.5]], name="기타")
    b = svc.create_zone(pid, "other", [[3.5, 0], [8, 0], [8, 4.5], [3.5, 4.5], [3.5, 3.5], [5, 3.5], [5, 1], [3.5, 1]], name="기타")
    mine = svc.create_zone(pid, "living", box(2, 1, 5, 3.5), name="거실")
    far = svc.create_zone(pid, "other", box(10, 0, 11, 1), name="기타")  # 떨어진 기타는 그대로
    placed = svc.get_project(pid)
    placed["scene_state"]["placements"].append({"placement_id": "pl_x", "sku": "decor:x", "zone_id": b["zone_id"], "center_xz": [7, 2]})
    svc._save_project(placed)
    r = svc.tidy_zone_overlaps(pid)
    assert r["changed"]
    zones = svc.list_zones(pid)
    no_overlap(zones)
    others = sorted((z for z in zones if z["name"] == "기타"), key=lambda z: z["zone_id"])
    assert [z["zone_id"] for z in others] == [a["zone_id"], far["zone_id"]]
    joined = others[0]["polygon_m"]
    assert poly_area(joined) == pytest.approx(36 - 7.5, abs=0.05)
    assert in_poly((1, 2), joined) and in_poly((7, 2), joined) and not in_poly((3.5, 2.25), joined)
    assert svc.get_zone(pid, mine["zone_id"])["name"] == "거실"
    pl = next(x for x in svc.get_project(pid)["scene_state"]["placements"] if x["placement_id"] == "pl_x")
    assert pl["zone_id"] == a["zone_id"]  # 지운 조각에 놓인 제품은 합친 영역으로
    v = svc.get_project(pid)["version"]
    assert not svc.tidy_zone_overlaps(pid)["changed"] and svc.get_project(pid)["version"] == v


def test_saved_other_with_hairline_around_kitchen_is_cleaned_when_zones_are_read(env):
    # 12-21 전에 잘린 '기타'는 옆 주방 테두리를 따라 1~2 cm 실오라기가 붙은 채 저장됐다.
    # 그래서 기타를 고르면(영역·설비 창, 하우니 공간 고르기) 주방 테두리까지 같이 골라져 보였다. 읽을 때 떼어 낸다
    svc, pid = env
    kitchen = svc.create_zone(pid, "kitchen", box(3, 0, 8, 4.5), name="주방")
    hall = svc.create_zone(pid, "other", box(0, 0, 3, 4.5), name="기타")
    broken = [[0, 0], [7.99, 0], [8.0, 2.0], [8.01, 0.01], [3, 0.012], [3, 4.5], [0, 4.5]]
    svc.db.put("zone", hall["zone_id"], {**svc.get_zone(pid, hall["zone_id"]), "polygon_m": broken}, parent=pid)
    zones = {z["zone_id"]: z for z in svc.list_zones(pid)}
    poly = zones[hall["zone_id"]]["polygon_m"]
    assert max(p[0] for p in poly) <= 3.01  # 주방 쪽으로 뻗은 꼭짓점이 없다
    assert poly_area(poly) == pytest.approx(3 * 4.5, abs=0.05)
    assert zones[kitchen["zone_id"]]["polygon_m"] == svc.get_zone(pid, kitchen["zone_id"])["polygon_m"]
    v = svc.get_project(pid)["version"]
    svc.__dict__.pop("_tidy_seen", None)
    svc.list_zones(pid)
    assert svc.get_project(pid)["version"] == v  # 정리할 게 없으면 집을 바꾸지 않는다
