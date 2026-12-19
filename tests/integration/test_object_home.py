"""꺼낸 붙박이장 다시 넣기 (지예 2026-12-19: 붙박이장을 꺼내면 다시 넣기가 어렵다).

붙박이장은 칸에 꼭 맞게 서 있어 mm 반올림만으로도 옆벽에 걸린다. 나올 때는 '처음부터 겹친 것' 규칙으로 나오지만
다시 넣을 때는 1 mm도 못 겹쳐 들어가지 못했다. 원래 자리는 언제나 되는 자리로 보고, 화면이 길을 검사해 온 자리는 그대로 저장한다.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from test_closet_front import home  # noqa: E402, F401


def _closet(c, pid):
    return next(o for o in c.get(f"/api/projects/{pid}/room").json()["objects"] if o["category"] == "storage")


def _xz(o):
    return [o["position"][0], o["position"][2]]


def _put(c, pid, oid, xz, yaw, **kw):
    return c.put(f"/api/projects/{pid}/objects/{oid}/pose", json={"center_xz": xz, "yaw_rad": yaw, **kw})


def _poses(svc, pid):
    return svc.get_project(pid)["scene_state"].get("object_poses") or {}


def _tighten(svc, pid, mm=1.0):
    """실제 도면 집처럼 장이 옆벽에 mm 반올림만큼 걸치게 (운영 집 p_499에서 잰 겹침 0.3 ~ 0.9 mm)"""
    room = svc._load_room(pid)
    front = next(o for o in room.openings if o.closet)
    o = next(q for q in room.objects if q.category == "storage")
    o.bbox_m.w = front.width_m + 2 * mm / 1000
    svc._save_room(pid, room)


def test_room_tells_the_screen_where_closet_fronts_and_first_spots_are(home):
    c, svc, pid = home
    room = c.get(f"/api/projects/{pid}/room").json()
    assert [o["closet"] for o in room["closet_fronts"]] == [True]  # 문 목록에는 없지만 가구가 드나드는 구멍
    assert not any(o["closet"] for o in room["openings"])
    o = _closet(c, pid)
    at = _xz(o)
    assert _put(c, pid, o["object_id"], [at[0] - 2.0, at[1]], o["yaw_rad"], check="end").status_code == 200
    assert c.get(f"/api/projects/{pid}/room").json()["object_homes"][o["object_id"]] == {"center_xz": at, "yaw_rad": o["yaw_rad"]}


def test_spot_the_screen_already_checked_is_saved_as_is(home):
    c, svc, pid = home
    _tighten(svc, pid)
    o = _closet(c, pid)
    to = [o["position"][0] - 2.0, o["position"][2]]
    r = _put(c, pid, o["object_id"], to, o["yaw_rad"], check="end")
    assert r.status_code == 200 and "blocked" not in r.json(), r.text
    assert _xz(_closet(c, pid)) == pytest.approx(to)


def test_pulled_out_closet_goes_back_to_its_first_spot(home):
    c, svc, pid = home
    _tighten(svc, pid)
    o = _closet(c, pid)
    at = _xz(o)
    _put(c, pid, o["object_id"], [at[0] - 2.0, at[1] + 0.06], o["yaw_rad"], check="end")
    r = _put(c, pid, o["object_id"], at, o["yaw_rad"], check="end")
    assert r.status_code == 200 and "blocked" not in r.json(), r.text
    assert _xz(_closet(c, pid)) == pytest.approx(at)
    assert o["object_id"] not in _poses(svc, pid)  # '옮김' 표시도 사라진다


def test_first_spot_taken_by_another_piece_is_not_forced(home):
    c, svc, pid = home
    o = _closet(c, pid)
    at = _xz(o)
    _put(c, pid, o["object_id"], [at[0] - 2.0, at[1]], o["yaw_rad"], check="end")
    r = c.post(f"/api/projects/{pid}/placements", json={"sku": "decor:wardrobe", "center_xz": at, "yaw_rad": o["yaw_rad"], "snap": False, "size_m": [0.8, 2.0, 0.6]})
    assert r.status_code in (200, 201), r.text
    r = _put(c, pid, o["object_id"], at, o["yaw_rad"], check="end")
    assert r.json()["blocked"]["id"], r.text
    assert _xz(_closet(c, pid)) != pytest.approx(at, abs=0.05)


def test_resized_closet_keeps_its_size_when_it_goes_back(home):
    c, svc, pid = home
    o = _closet(c, pid)
    at, b = _xz(o), o["bbox_m"]
    size = [round(b["w"] - 0.2, 3), b["h"], b["d"]]
    assert _put(c, pid, o["object_id"], at, o["yaw_rad"], size_m=size).status_code == 200
    _put(c, pid, o["object_id"], [at[0] - 2.0, at[1]], o["yaw_rad"], check="end")
    _put(c, pid, o["object_id"], at, o["yaw_rad"], check="end")
    now = _closet(c, pid)
    assert _xz(now) == pytest.approx(at) and now["bbox_m"]["w"] == pytest.approx(size[0])


def test_redo_pulls_it_out_again_the_way_the_screen_sends_it(home):
    c, svc, pid = home
    _tighten(svc, pid)
    o = _closet(c, pid)
    at, b = _xz(o), o["bbox_m"]
    out = [at[0] - 2.0, at[1] + 0.05]
    r = _put(c, pid, o["object_id"], out, o["yaw_rad"], size_m=[b["w"], b["h"], b["d"]])  # 되돌리기는 크기까지 같이 보낸다 (objNow)
    assert r.status_code == 200 and "blocked" not in r.json(), r.text
    assert _xz(_closet(c, pid)) == pytest.approx(out)


def test_chat_move_without_check_still_stops_at_the_wall(home):
    c, svc, pid = home
    o = _closet(c, pid)
    at = _xz(o)
    r = _put(c, pid, o["object_id"], [at[0], at[1] + 1.0], o["yaw_rad"])
    assert r.status_code == 422 or r.json().get("blocked")


def test_first_spot_is_no_longer_home_after_the_wall_moved_into_it(home):
    c, svc, pid = home
    o = _closet(c, pid)
    at = _xz(o)
    _put(c, pid, o["object_id"], [at[0] - 2.0, at[1]], o["yaw_rad"], check="end")
    room = svc._load_room(pid)
    far = max(max(w.start[0], w.end[0]) for w in room.walls)
    for w in room.walls:  # 장 뒤 바깥벽을 50 cm 안으로
        w.start = (w.start[0] - 0.5 if w.start[0] == far else w.start[0], w.start[1])
        w.end = (w.end[0] - 0.5 if w.end[0] == far else w.end[0], w.end[1])
    svc._save_room(pid, room)
    assert o["object_id"] not in c.get(f"/api/projects/{pid}/room").json()["object_homes"]
    r = _put(c, pid, o["object_id"], at, o["yaw_rad"], check="end")
    assert r.status_code == 422 or r.json().get("blocked"), r.text


def test_rug_on_the_first_spot_does_not_take_it(home):
    c, svc, pid = home
    o = _closet(c, pid)
    at = _xz(o)
    _put(c, pid, o["object_id"], [at[0] - 2.0, at[1]], o["yaw_rad"], check="end")
    r = c.post(f"/api/projects/{pid}/placements", json={"sku": "decor:rug", "center_xz": at, "yaw_rad": o["yaw_rad"], "snap": False, "size_m": [0.6, 0.01, 0.6]})
    assert r.status_code in (200, 201), r.text
    assert "blocked" not in _put(c, pid, o["object_id"], at, o["yaw_rad"], check="end").json()
    assert _xz(_closet(c, pid)) == pytest.approx(at)
