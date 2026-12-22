"""창문: 스캔한 창은 없앨 수 있고, 창문·베란다 유리문은 벽에 새로 달 수 있다."""
import pytest
from fastapi.testclient import TestClient

from api import main
from core.service import Service

APT = main.config.ROOT / "data" / "samples" / "apt_living_kitchen.usdz"


@pytest.fixture
def c(tmp_path):
    svc = Service(storage=tmp_path / "st")
    main.app.dependency_overrides[main.get_service] = lambda: svc
    yield TestClient(main.app)
    main.app.dependency_overrides.clear()


@pytest.fixture
def pid(c):
    with open(APT, "rb") as f:
        return c.post("/api/projects", files={"file": ("home.usdz", f)}, data={"scanned_by": "customer"}).json()["project_id"]


def state(c, pid):
    return c.get(f"/api/projects/{pid}").json()["scene_state"]


def test_scanned_window_can_be_removed_and_put_back(c, pid):
    r = c.put(f"/api/projects/{pid}/openings/win1/hidden", json={"hidden": True})
    assert r.status_code == 200, r.text
    assert state(c, pid)["hidden_openings"] == ["win1"]
    r = c.put(f"/api/projects/{pid}/openings/win1/hidden", json={"hidden": False})
    assert r.status_code == 200 and state(c, pid)["hidden_openings"] == []


def test_removed_window_is_left_out_of_the_3d_room(c, pid):
    from worker.glb import boxes_for_room
    svc = main.app.dependency_overrides[main.get_service]()
    c.put(f"/api/projects/{pid}/openings/win1/hidden", json={"hidden": True})
    room = svc._standing(svc.get_room(pid), svc.get_project(pid))
    names = [b["name"] for b in boxes_for_room(room)]
    assert "win1" not in names and "win2" in names and "d1" in names


def test_misread_door_can_be_removed_and_put_back(c, pid):
    """도면·스캔이 잘못 읽은 문도 벽으로 메우고, 되돌리면 다시 생긴다."""
    from worker.glb import boxes_for_room
    svc = main.app.dependency_overrides[main.get_service]()
    r = c.put(f"/api/projects/{pid}/openings/d1/hidden", json={"hidden": True})
    assert r.status_code == 200, r.text
    assert state(c, pid)["hidden_openings"] == ["d1"]
    room = svc._standing(svc.get_room(pid), svc.get_project(pid))
    assert "d1" not in [b["name"] for b in boxes_for_room(room)]
    c.put(f"/api/projects/{pid}/openings/d1/hidden", json={"hidden": False})
    assert state(c, pid)["hidden_openings"] == []


def test_unknown_opening_cannot_be_removed(c, pid):
    assert c.put(f"/api/projects/{pid}/openings/nope/hidden", json={"hidden": True}).status_code == 404


@pytest.mark.parametrize("sku,sill", [("decor:window", 0.9), ("decor:glassdoor", 0.0)])
def test_new_window_snaps_onto_the_wall_at_its_height(c, pid, sku, sill):
    # 아래쪽 벽(w3 근처가 아닌 긴 벽 z=0) 안쪽을 누른다
    r = c.post(f"/api/projects/{pid}/placements", json={"sku": sku, "center_xz": [3.6, 0.3], "yaw_rad": 0})
    assert r.status_code == 200, r.text
    x = r.json()["placement"]
    assert x["center_xz"][1] == pytest.approx(0.0, abs=0.01)
    assert x["base_m"] == pytest.approx(sill, abs=0.001)
    assert x["verdict"] != "no_fit", x["reasons"]


def test_window_away_from_any_wall_is_not_installable(c, pid):
    x = c.post(f"/api/projects/{pid}/placements", json={"sku": "decor:window", "center_xz": [4.0, 2.4], "yaw_rad": 0}).json()["placement"]
    assert x["verdict"] == "no_fit"
    assert [z["label"] for z in x["reasons"] if z["code"] == "not_on_wall"] == ["창은 벽이나 가벽에 달아 주세요"]


def test_furniture_can_stand_under_a_new_window(c, pid):
    win = c.post(f"/api/projects/{pid}/placements", json={"sku": "decor:window", "center_xz": [5.0, 0.3], "yaw_rad": 0}).json()["placement"]
    r = c.post(f"/api/projects/{pid}/placements", json={"sku": "decor:dresser", "center_xz": [5.0, 0.4], "yaw_rad": 1.5708})
    x = r.json()["placement"]
    assert not any(z.get("ref") == win["placement_id"] for z in x["reasons"]), x["reasons"]


def test_fridge_in_front_of_a_removed_window_is_not_told_it_covers_one(c, pid):
    def covers():
        x = c.post(f"/api/projects/{pid}/placements", json={"sku": "G646GBB031", "center_xz": [7.3, 2.3], "yaw_rad": 3.1416}).json()["placement"]
        c.delete(f"/api/projects/{pid}/placements/{x['placement_id']}")
        return any(z["code"] == "covers_window" for z in x["reasons"])
    assert covers()
    c.put(f"/api/projects/{pid}/openings/win1/hidden", json={"hidden": True})
    assert not covers()


def test_scanned_door_and_window_width_can_be_typed_in(c, pid):
    room = c.get(f"/api/projects/{pid}/room").json()
    win = next(o for o in room["openings"] if o["opening_id"] == "win1")
    mid = win["offset_m"] + win["width_m"] / 2
    r = c.put(f"/api/projects/{pid}/openings/win1/size", json={"width_m": round(win["width_m"] - 0.3, 3)})
    assert r.status_code == 200, r.text
    after = next(o for o in c.get(f"/api/projects/{pid}/room").json()["openings"] if o["opening_id"] == "win1")
    assert after["width_m"] == pytest.approx(win["width_m"] - 0.3, abs=1e-3)
    assert after["offset_m"] + after["width_m"] / 2 == pytest.approx(mid, abs=2e-3)
    r = c.put(f"/api/projects/{pid}/openings/d1/size", json={"width_m": 1.0})
    assert r.status_code == 200, r.text


def test_opening_size_that_cannot_fit_is_refused_with_a_plain_sentence(c, pid):
    r = c.put(f"/api/projects/{pid}/openings/win1/size", json={"width_m": 0.1})
    assert r.status_code in (400, 422) and "mm" in r.text
    r = c.put(f"/api/projects/{pid}/openings/win1/size", json={"width_m": 6.0})
    assert r.status_code in (400, 422) and "자리" in r.text
    assert c.put(f"/api/projects/{pid}/openings/nope/size", json={"width_m": 1.0}).status_code == 404


def test_placed_window_and_door_keep_working_after_a_new_width(c, pid):
    for sku, w in (("decor:window", 1.8), ("decor:door", 0.8)):
        pl = c.post(f"/api/projects/{pid}/auto-place", json={"sku": sku}).json()["placement"]
        assert pl["verdict"] != "no_fit", (sku, pl["reasons"])
        size = [w, *pl["size_m"][1:]]
        r = c.patch(f"/api/projects/{pid}/placements/{pl['placement_id']}", json={"size_m": size, "snap": False})
        assert r.status_code == 200, r.text
        after = r.json()["placement"]
        assert after["size_m"][0] == pytest.approx(w) and after["verdict"] != "no_fit", (sku, after["reasons"])
        c.delete(f"/api/projects/{pid}/placements/{pl['placement_id']}")


def test_furniture_in_front_of_a_scanned_door_is_refused(c, pid):
    room = c.get(f"/api/projects/{pid}/room").json()
    d = next(o for o in room["openings"] if o["type"] == "door")
    w = next(x for x in room["walls"] if x["wall_id"] == d["wall_id"])
    length = ((w["end"][0] - w["start"][0]) ** 2 + (w["end"][1] - w["start"][1]) ** 2) ** 0.5
    u = (d["offset_m"] + d["width_m"] / 2) / length
    at = [w["start"][0] + (w["end"][0] - w["start"][0]) * u, w["start"][1] + (w["end"][1] - w["start"][1]) * u]
    mid = [sum(x["start"][0] for x in room["walls"]) / len(room["walls"]), sum(x["start"][1] for x in room["walls"]) / len(room["walls"])]
    n = ((mid[0] - at[0]) ** 2 + (mid[1] - at[1]) ** 2) ** 0.5
    front = [at[0] + (mid[0] - at[0]) / n * 0.5, at[1] + (mid[1] - at[1]) / n * 0.5]
    r = c.post(f"/api/projects/{pid}/pose-check", json={"sku": "decor:chair", "center_xz": front, "yaw_rad": 0, "snap": False}).json()
    why = [x for x in r["reasons"] if x["code"] == "door_blocked"]
    assert r["verdict"] == "no_fit" and why and why[0]["label"] == "여기 두면 문을 열 수 없어요"


def test_opening_slides_along_its_wall(c, pid):
    win = next(o for o in c.get(f"/api/projects/{pid}/room").json()["openings"] if o["opening_id"] == "win1")
    target = round(win["offset_m"] - 0.2, 3)
    r = c.put(f"/api/projects/{pid}/openings/win1/size", json={"offset_m": target})
    assert r.status_code == 200, r.text
    after = next(o for o in c.get(f"/api/projects/{pid}/room").json()["openings"] if o["opening_id"] == "win1")
    assert after["offset_m"] == pytest.approx(target, abs=1e-3) and after["width_m"] == pytest.approx(win["width_m"], abs=1e-3)
    assert c.put(f"/api/projects/{pid}/openings/win1/size", json={"offset_m": -1}).status_code == 422


def _ops(c, pid):
    return {o["opening_id"]: o for o in c.get(f"/api/projects/{pid}/room").json()["openings"]}


@pytest.mark.parametrize("kind", ["window", "door"])
def test_new_opening_goes_right_where_a_removed_window_was(c, pid, kind):
    # 지예 12-22: 지운 창 자리에 다른 창이 안 놓였다. 지운 창은 벽으로 메운 자리라 비어 있는 것으로 본다
    win = _ops(c, pid)["win1"]
    c.put(f"/api/projects/{pid}/openings/win1/hidden", json={"hidden": True})
    at = round(win["offset_m"] + win["width_m"] - 0.6 - 0.02, 3)  # 지운 창 오른쪽 끝에 붙여 좁게 (겹침이 커서 바뀌는 길이 아니어도)
    for off in (win["offset_m"], at):
        r = c.post(f"/api/projects/{pid}/walls/{win['wall_id']}/openings", json={"type": kind, "width_m": 0.9 if kind == "door" else 0.6, "offset_m": off})
        assert r.status_code == 200, r.text
        assert _ops(c, pid)[r.json()["opening_id"]]["offset_m"] == pytest.approx(off, abs=1e-3)
        c.post(f"/api/projects/{pid}/walls/undo")


def test_new_window_beside_a_removed_window_is_not_pushed_away(c, pid):
    win = _ops(c, pid)["win1"]
    c.put(f"/api/projects/{pid}/openings/win1/hidden", json={"hidden": True})
    at = round(win["offset_m"] + win["width_m"] - 0.03, 3)  # 지운 창과 3 cm만 겹친다
    r = c.post(f"/api/projects/{pid}/walls/{win['wall_id']}/openings", json={"type": "window", "width_m": 0.6, "offset_m": at})
    assert r.status_code == 200, r.text
    assert _ops(c, pid)[r.json()["opening_id"]]["offset_m"] == pytest.approx(at, abs=1e-3)


def test_window_can_be_moved_and_widened_into_a_removed_windows_place(c, pid):
    win = _ops(c, pid)["win1"]
    r = c.post(f"/api/projects/{pid}/walls/{win['wall_id']}/openings", json={"type": "window", "width_m": 0.6, "offset_m": 0.1})
    assert r.status_code == 200, r.text
    new = r.json()["opening_id"]
    c.put(f"/api/projects/{pid}/openings/win1/hidden", json={"hidden": True})
    r = c.put(f"/api/projects/{pid}/openings/{new}/size", json={"offset_m": win["offset_m"] + 0.5})
    assert r.status_code == 200, r.text
    assert _ops(c, pid)[new]["offset_m"] == pytest.approx(win["offset_m"] + 0.5, abs=1e-3)
    r = c.put(f"/api/projects/{pid}/openings/{new}/size", json={"width_m": 2.0})
    assert r.status_code == 200, r.text
    assert _ops(c, pid)[new]["width_m"] == pytest.approx(2.0, abs=1e-3)
    # 지운 창 자리를 새 창이 차지해 지운 창은 빠졌다. '지운 것 되돌리기'는 오류 없이 목록에서만 뺀다
    assert "win1" not in _ops(c, pid)
    assert c.put(f"/api/projects/{pid}/openings/win1/hidden", json={"hidden": False}).status_code == 200
    assert state(c, pid)["hidden_openings"] == [] and "win1" not in _ops(c, pid)


def test_window_dragged_from_another_wall_lands_on_a_removed_windows_place(c, pid):
    room = c.get(f"/api/projects/{pid}/room").json()
    win = next(o for o in room["openings"] if o["opening_id"] == "win1")
    busy = {o["wall_id"] for o in room["openings"]}
    other = max((w for w in room["walls"] if w["wall_id"] not in busy),
                key=lambda w: ((w["end"][0] - w["start"][0]) ** 2 + (w["end"][1] - w["start"][1]) ** 2))
    new = c.post(f"/api/projects/{pid}/walls/{other['wall_id']}/openings", json={"type": "window", "width_m": 1.2, "offset_m": 0.3}).json()["opening_id"]
    c.put(f"/api/projects/{pid}/openings/win1/hidden", json={"hidden": True})
    r = c.put(f"/api/projects/{pid}/openings/{new}/size", json={"wall_id": win["wall_id"], "offset_m": win["offset_m"] + 0.4})
    assert r.status_code == 200, r.text
    got = _ops(c, pid)[new]
    assert (got["wall_id"], got["offset_m"]) == (win["wall_id"], pytest.approx(win["offset_m"] + 0.4, abs=1e-3))


def test_dragged_window_can_land_on_another_wall_and_go_back(c, pid):
    # 지예 12-16: 끌다가 다른 벽에 놓으면 그 벽으로. 되돌리기는 같은 길로 원래 벽·자리를 보낸다
    room = c.get(f"/api/projects/{pid}/room").json()
    win = next(o for o in room["openings"] if o["opening_id"] == "win1")
    busy = {o["wall_id"] for o in room["openings"]}
    other = max((w for w in room["walls"] if w["wall_id"] not in busy),
                key=lambda w: ((w["end"][0] - w["start"][0]) ** 2 + (w["end"][1] - w["start"][1]) ** 2))
    r = c.put(f"/api/projects/{pid}/openings/win1/size", json={"wall_id": other["wall_id"], "offset_m": 0.3})
    assert r.status_code == 200, r.text
    after = next(o for o in c.get(f"/api/projects/{pid}/room").json()["openings"] if o["opening_id"] == "win1")
    assert after["wall_id"] == other["wall_id"] and after["width_m"] == pytest.approx(win["width_m"], abs=1e-3)
    r = c.put(f"/api/projects/{pid}/openings/win1/size", json={"wall_id": win["wall_id"], "offset_m": win["offset_m"]})
    back = next(o for o in c.get(f"/api/projects/{pid}/room").json()["openings"] if o["opening_id"] == "win1")
    assert (back["wall_id"], back["offset_m"]) == (win["wall_id"], pytest.approx(win["offset_m"], abs=1e-3))
    assert c.put(f"/api/projects/{pid}/openings/win1/size", json={"wall_id": "nope", "offset_m": 0.3}).status_code == 404
    assert c.put(f"/api/projects/{pid}/openings/win1/size", json={"wall_id": other["wall_id"]}).status_code in (400, 422)


def test_new_window_never_reuses_a_removed_windows_number(c, pid):
    # 하우니 통창 점검에서 찾음 (12-22): 지운 창은 자리를 셀 때 빼서, 새 창이 그 번호(c1)를 다시 받으면
    # 지운 목록(hidden_openings)에 있는 번호라 새 창이 넣자마자 숨었다. 지운 창이 자리를 내주고 빠진 뒤에도 번호는 비워 둔다
    r = c.post(f"/api/projects/{pid}/walls/w1/openings", json={"type": "window", "width_m": 1.0, "offset_m": 3.5})
    old = r.json()["opening_id"]
    c.put(f"/api/projects/{pid}/openings/{old}/hidden", json={"hidden": True})
    for off in (3.5, 5.5):  # 지운 창 자리에 하나, 다른 자리에 하나
        r = c.post(f"/api/projects/{pid}/walls/w1/openings", json={"type": "window", "width_m": 1.0, "offset_m": off})
        assert r.status_code == 200, r.text
        new = r.json()["opening_id"]
        assert new != old and new not in state(c, pid)["hidden_openings"] and new in _ops(c, pid)
