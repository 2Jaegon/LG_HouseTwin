"""도면 벽 확인 API: 3D를 보기 전에 잘못 읽은 벽을 지우고 빠진 벽을 그려 room.json에 저장한다."""
import io
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from api import main
from core.service import Service

sys.path.insert(0, str(Path(__file__).parent))
from test_api_flow import PNG_1PX, SAMPLE, _reader, _whole_plan  # noqa: E402


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("USE_BLENDER", "0")
    svc = Service(storage=tmp_path)
    main.app.dependency_overrides[main.get_service] = lambda: svc
    from api import gate
    gate.reset_plan_limits()
    yield TestClient(main.app)
    main.app.dependency_overrides.clear()


def _plan_home(client, data=PNG_1PX):
    """도면만 올린 집: 두 방 (바깥벽 4 + 칸막이)"""
    _reader(client, _whole_plan())
    r = client.post("/api/projects/from-plan", files={"file": ("도면.png", data, "image/png")})
    assert r.status_code == 201, r.text
    return r.json()


def _drawing() -> bytes:
    """위 도면 집(바깥 면 3.9 × 9.43 m)을 90 px/m로 그린 그림. 집 왼쪽 위 바깥 면이 (100, 100)"""
    im = Image.new("RGB", (600, 1100), "white")
    ImageDraw.Draw(im).rectangle((100, 100, 451, 949), outline="black", width=18)
    out = io.BytesIO()
    im.save(out, "PNG")
    return out.getvalue()


def _room(client, pid):
    return client.get(f"/api/projects/{pid}/room").json()


def _check(client, pid):
    r = client.get(f"/api/projects/{pid}/walls/check")
    assert r.status_code == 200, r.text
    return r.json()


def _save(client, pid, remove=(), add=(), **kw):
    return client.put(f"/api/projects/{pid}/walls", json={"remove": list(remove), "add": [{"start": a, "end": b} for a, b in add]}, **kw)


def _inner(room):
    """칸막이 벽: 두 방 사이, 집 테두리가 아닌 곧은 벽"""
    for i in (0, 1):
        vs = [q[i] for w in room["walls"] for q in (w["start"], w["end"])]
        for w in room["walls"]:
            if abs(w["start"][i] - w["end"][i]) < 0.01 and min(vs) + 0.5 < w["start"][i] < max(vs) - 0.5:
                return w
    raise AssertionError("칸막이가 없다")


def test_plan_home_offers_the_walls_on_top_of_the_drawing(client):
    pid = _plan_home(client, _drawing())["project_id"]
    got = _check(client, pid)
    room = _room(client, pid)
    assert got["needed"] is True and got["turn_deg"] == 0
    assert [w["id"] for w in got["walls"]] == [w["wall_id"] for w in room["walls"]]
    assert got["walls"][0].keys() >= {"start", "end", "thickness_m", "height_m"}
    # 도면 그림을 집 좌표에 겹쳐 놓는 행렬: 그림 속 집 테두리 왼쪽 위가 집 왼쪽 위 바깥 면에 온다
    img = got["image"]
    a, b, c, d, e, f = img["matrix"]
    assert (img["w"], img["h"]) == (600, 1100)
    x0 = min(q[0] for w in room["walls"] for q in (w["start"], w["end"]))
    y0 = min(q[1] for w in room["walls"] for q in (w["start"], w["end"]))
    assert a * 100 + c * 100 + e == pytest.approx(x0 - 0.1, abs=0.05)
    assert b * 100 + d * 100 + f == pytest.approx(y0 - 0.1, abs=0.05)
    assert b == pytest.approx(0) and c == pytest.approx(0)


def test_plan_home_lays_the_drawing_stretched_to_the_built_walls(client):
    """지예(2026-12-15): 도면 그림은 칸마다 축척이 조금씩 다르다. 벽 확인 화면은 그림을 만든 벽 자리에 맞춰
    칸마다 늘이고 줄인 그림을 깐다 (core/plan_underlay.fit_picture). 그림 주소는 벽이 바뀌면 함께 바뀐다"""
    pid = _plan_home(client, _drawing())["project_id"]
    img = _check(client, pid)["image"]
    assert img["fit"]
    r = client.get(f"/api/projects/{pid}/files/floorplan", params={"fit": img["fit"]})
    assert r.status_code == 200 and r.headers["content-type"] == "image/png"
    assert Image.open(io.BytesIO(r.content)).size == (img["w"], img["h"])
    inner = _inner(_room(client, pid))
    assert _save(client, pid, remove=[inner["wall_id"]]).status_code == 200
    assert _check(client, pid)["image"]["fit"] != img["fit"]


def _scan_plan_home(client, data):
    """스캔에 도면을 붙여 도면 구조로 맞춘 집"""
    with open(SAMPLE, "rb") as f:
        pid = client.post("/api/projects", files={"file": ("room.usdz", f)}).json()["project_id"]
    _reader(client, _whole_plan())
    fp = client.post(f"/api/projects/{pid}/floorplan", files={"file": ("도면.png", data, "image/png")}).json()["floorplan"]
    assert fp["applied"]["by"] == "plan" and fp["image"]["x"]
    return pid


def test_scan_plus_plan_home_lays_the_same_stretched_drawing(client):
    """지예(2026-12-16): 도면만 올린 집은 벽이 그림에 맞는데 스캔 + 도면 집은 그림 벽과 만든 벽이 어긋났다.
    같은 도면이면 벽 확인 화면에 같은 늘인 그림(도면 좌표)을 깔고, '도면에 맞추기' 화면도 그 그림을 쓴다"""
    pid = _scan_plan_home(client, _drawing())
    img = _check(client, pid)["image"]
    assert img["fit"]
    r = client.get(f"/api/projects/{pid}/files/floorplan", params={"fit": img["fit"]})
    assert r.status_code == 200 and r.headers["content-type"] == "image/png"
    assert Image.open(io.BytesIO(r.content)).size == (img["w"], img["h"])
    plan_only = _plan_home(client, _drawing())["project_id"]
    same = client.get(f"/api/projects/{plan_only}/files/floorplan", params={"fit": _check(client, plan_only)["image"]["fit"]})
    assert r.content == same.content  # 벽을 안 고쳤으면 두 집 밑그림이 같다
    view = client.get(f"/api/projects/{pid}/floorplan/place").json()
    assert view["image"]["fit"] == img["fit"]


def test_scan_only_home_skips_the_check(client):
    with open(SAMPLE, "rb") as f:
        pid = client.post("/api/projects", files={"file": ("room.usdz", f)}).json()["project_id"]
    got = _check(client, pid)
    assert got["needed"] is False and got["walls"] == []
    assert _save(client, pid, remove=["w1"]).status_code == 422  # 스캔이 잰 벽은 여기서 지우지 않는다


def test_saving_removes_and_adds_walls_in_room_json_and_rebuilds_3d(client):
    pid = _plan_home(client)["project_id"]
    before = _room(client, pid)
    gone = _inner(before)
    version = client.get(f"/api/projects/{pid}/version").json()["version"]
    built = client.get(f"/api/projects/{pid}/files/scene.glb").content
    r = _save(client, pid, remove=[gone["wall_id"]], add=[([1.0, 0.0], [1.0, 2.0])])
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["removed"] == [gone["wall_id"]] and len(out["added"]) == 1 and out["version"] > version
    assert "share_token" not in out
    after = _room(client, pid)
    ids = {w["wall_id"] for w in after["walls"]}
    assert gone["wall_id"] not in ids and out["added"][0] in ids
    assert not any(o["wall_id"] == gone["wall_id"] for o in after["openings"])
    assert client.get(f"/api/projects/{pid}/files/scene.glb").content != built


def test_nothing_changed_saves_nothing(client):
    pid = _plan_home(client)["project_id"]
    version = client.get(f"/api/projects/{pid}/version").json()["version"]
    r = _save(client, pid)
    assert r.status_code == 200 and r.json()["version"] == version


def test_removed_wall_is_forgotten_everywhere(client):
    pid = _plan_home(client)["project_id"]
    gone = _inner(_room(client, pid))["wall_id"]
    svc = main.app.dependency_overrides[main.get_service]()
    p = svc.get_project(pid)
    p["scene_state"].update(hidden_walls=[gone], wall_colors={gone: "#FFFFFF", "w1": "#000000"}, wall_materials={gone: "glass"})
    svc._save_project(p)
    assert _save(client, pid, remove=[gone]).status_code == 200
    st = client.get(f"/api/projects/{pid}").json()["scene_state"]
    assert st["hidden_walls"] == [] and st["wall_colors"] == {"w1": "#000000"} and st["wall_materials"] == {}


@pytest.mark.parametrize("body", [
    {"remove": ["w999"], "add": []},
    {"remove": [], "add": [{"start": [0, 0], "end": [0.05, 0]}]},   # 너무 짧다
    {"remove": [], "add": [{"start": [0, 0], "end": [500, 0]}]},     # 집 밖
    {"remove": [], "add": [{"start": [0, 0]}]},
    {"remove": [], "add": [], "extra": 1},
])
def test_bad_edits_are_refused(client, body):
    pid = _plan_home(client)["project_id"]
    before = _room(client, pid)
    r = client.put(f"/api/projects/{pid}/walls", json=body)
    assert r.status_code in (404, 422), r.text
    assert _room(client, pid) == before


def test_a_house_cannot_lose_all_its_walls(client):
    pid = _plan_home(client)["project_id"]
    ids = [w["wall_id"] for w in _room(client, pid)["walls"]]
    assert _save(client, pid, remove=ids[2:]).status_code == 422


def test_only_the_link_holder_can_save(client, monkeypatch):
    monkeypatch.setenv("SHARE_GATE", "1")
    home = _plan_home(client)
    pid = home["project_id"]
    gone = _inner(_room(client, pid))["wall_id"]
    assert _save(client, pid, remove=[gone]).status_code == 403
    assert _save(client, pid, remove=[gone], headers={"x-share-token": home["share_token"]}).status_code == 200


def _put_door(client, pid, wall_id="w1"):
    r = client.put(f"/api/projects/{pid}/walls", json={"openings": [{"wall_id": wall_id, "type": "door", "offset_m": 0.5, "width_m": 0.9}]})
    assert r.status_code == 200, r.text
    return r.json()["openings_added"][0]


def test_check_gives_each_opening_its_id(client):
    pid = _plan_home(client)["project_id"]
    oid = _put_door(client, pid)
    got = _check(client, pid)["openings"]
    assert [o["id"] for o in got] == [oid]
    assert {o["id"] for o in got} == {o["opening_id"] for o in _room(client, pid)["openings"]}


def test_doors_and_windows_go_on_a_new_wall_and_an_old_one(client):
    pid = _plan_home(client)["project_id"]
    before = _room(client, pid)
    outer = max(before["walls"], key=lambda w: ((w["end"][0] - w["start"][0]) ** 2 + (w["end"][1] - w["start"][1]) ** 2))
    body = {"add": [{"start": [0.5, 1.0], "end": [3.0, 1.0], "openings": [{"type": "door", "offset_m": 0.8, "width_m": 0.9}]}],
            "openings": [{"wall_id": outer["wall_id"], "type": "window", "offset_m": 2.0, "width_m": 1.2}]}
    r = client.put(f"/api/projects/{pid}/walls", json=body)
    assert r.status_code == 200, r.text
    out = r.json()
    assert len(out["openings_added"]) == 2
    after = {o["opening_id"]: o for o in _room(client, pid)["openings"]}
    d, w = (after[i] for i in out["openings_added"])
    assert (d["type"], d["wall_id"], d["width_m"]) == ("door", out["added"][0], 0.9)
    assert (w["type"], w["wall_id"], w["sill_m"]) == ("window", outer["wall_id"], 0.9)


def test_a_wrongly_read_door_can_be_taken_out(client):
    pid = _plan_home(client)["project_id"]
    gone = _put_door(client, pid)
    r = client.put(f"/api/projects/{pid}/walls", json={"remove_openings": [gone]})
    assert r.status_code == 200, r.text
    assert gone not in {o["opening_id"] for o in _room(client, pid)["openings"]}


@pytest.mark.parametrize("body", [
    {"openings": [{"wall_id": "w999", "type": "door", "offset_m": 0, "width_m": 0.9}]},
    {"openings": [{"wall_id": "w1", "type": "gate", "offset_m": 0, "width_m": 0.9}]},
    {"openings": [{"wall_id": "w1", "type": "door", "offset_m": 0, "width_m": 0.1}]},
    {"remove_openings": ["nope"]},
    {"add": [{"start": [0.5, 1.0], "end": [0.9, 1.0], "openings": [{"type": "door", "offset_m": 0, "width_m": 0.9}]}]},  # 벽보다 넓다
])
def test_bad_openings_are_refused(client, body):
    pid = _plan_home(client)["project_id"]
    before = _room(client, pid)
    r = client.put(f"/api/projects/{pid}/walls", json=body)
    assert r.status_code in (404, 422), r.text
    assert _room(client, pid) == before


def test_door_on_a_wall_removed_in_the_same_save_is_refused(client):
    pid = _plan_home(client)["project_id"]
    gone = _inner(_room(client, pid))["wall_id"]
    r = client.put(f"/api/projects/{pid}/walls", json={"remove": [gone], "openings": [{"wall_id": gone, "type": "door", "offset_m": 0.2, "width_m": 0.9}]})
    assert r.status_code == 422


def test_edits_survive_fitting_the_drawing_to_the_scan_again(client):
    with open(SAMPLE, "rb") as f:
        pid = client.post("/api/projects", files={"file": ("room.usdz", f)}).json()["project_id"]
    _reader(client, _whole_plan())
    fp = client.post(f"/api/projects/{pid}/floorplan", files={"file": ("도면.png", PNG_1PX, "image/png")}).json()["floorplan"]
    assert fp["applied"]["by"] == "plan"
    assert _check(client, pid)["needed"] is True
    before = _room(client, pid)
    gone = _inner(before)
    x = gone["start"][0]
    assert abs(gone["end"][0] - x) < 0.01  # 이 도면의 칸막이는 스캔 좌표에서 세로
    out = _save(client, pid, remove=[gone["wall_id"]], add=[([1.0, 0.0], [1.0, 2.0])]).json()
    new = next(w for w in _room(client, pid)["walls"] if w["wall_id"] == out["added"][0])
    assert new["seen_m"] == [0, 0]  # 스캔이 본 적 없는 벽
    r = client.put(f"/api/projects/{pid}/walls", json={"openings": [{"wall_id": new["wall_id"], "type": "door", "offset_m": 0.5, "width_m": 0.9}]})
    assert r.status_code == 200, r.text
    place = {k: fp["place"][k] for k in ("rot_deg", "scale", "tx", "ty")}
    r = client.put(f"/api/projects/{pid}/floorplan/place", json=place)  # '도면에 맞추기'에서 저장
    assert r.status_code == 200, r.text
    after = _room(client, pid)
    walls = after["walls"]
    assert not any(abs(w["start"][0] - x) < 0.1 and abs(w["end"][0] - x) < 0.1 for w in walls)
    drawn = [w for w in walls if abs(w["start"][0] - 1.0) < 0.1 and abs(w["end"][0] - 1.0) < 0.1]
    assert drawn
    assert any(o["type"] == "door" and o["wall_id"] == drawn[0]["wall_id"] and abs(o["width_m"] - 0.9) < 0.01 for o in after["openings"])
    # 도면을 빼면 고친 것도 같이 없어지고 스캔 그대로
    client.delete(f"/api/projects/{pid}/floorplan")
    assert _check(client, pid)["needed"] is False


def _hang(client, pid, oid, hinge, swing):
    return client.put(f"/api/projects/{pid}/openings/{oid}/hang", json={"hinge": hinge, "swing": swing})


def test_a_door_can_be_turned_to_open_the_other_way(client):
    pid = _plan_home(client)["project_id"]
    oid = _put_door(client, pid)
    version = client.get(f"/api/projects/{pid}/version").json()["version"]
    r = _hang(client, pid, oid, "end", "right")
    assert r.status_code == 200, r.text
    door = next(o for o in _room(client, pid)["openings"] if o["opening_id"] == oid)
    assert (door["hinge"], door["swing"]) == ("end", "right")
    assert client.get(f"/api/projects/{pid}/version").json()["version"] > version


@pytest.mark.parametrize("body", [{"hinge": "middle", "swing": "left"}, {"hinge": "start", "swing": "up"},
                                  {"hinge": "start"}, {"hinge": "start", "swing": "left", "extra": 1}])
def test_bad_hangs_are_refused(client, body):
    pid = _plan_home(client)["project_id"]
    oid = _put_door(client, pid)
    assert client.put(f"/api/projects/{pid}/openings/{oid}/hang", json=body).status_code == 422
    assert _hang(client, pid, "nope", "start", "left").status_code == 404


def test_only_doors_that_swing_can_be_turned(client):
    pid = _plan_home(client)["project_id"]
    r = client.put(f"/api/projects/{pid}/walls", json={"openings": [{"wall_id": "w1", "type": "window", "offset_m": 0.5, "width_m": 1.2}]})
    win = r.json()["openings_added"][0]
    assert _hang(client, pid, win, "start", "left").status_code == 422


def _hung(room, o):
    """문이 실제로 어떻게 달렸나: (경첩 자리, 열리는 쪽 단위 벡터), 집 좌표"""
    w = next(w for w in room["walls"] if w["wall_id"] == o["wall_id"])
    (x0, y0), (x1, y1) = w["start"], w["end"]
    L = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
    dx, dy = (x1 - x0) / L, (y1 - y0) / L
    t = o["offset_m"] + (o["width_m"] if o["hinge"] == "end" else 0)
    side = 1 if o["swing"] == "left" else -1
    return (x0 + dx * t, y0 + dy * t), (-dy * side, dx * side)


def test_the_turned_door_stays_turned_after_fitting_the_drawing_again(client):
    with open(SAMPLE, "rb") as f:
        pid = client.post("/api/projects", files={"file": ("room.usdz", f)}).json()["project_id"]
    _reader(client, _whole_plan())
    fp = client.post(f"/api/projects/{pid}/floorplan", files={"file": ("도면.png", PNG_1PX, "image/png")}).json()["floorplan"]
    oid = _put_door(client, pid, _inner(_room(client, pid))["wall_id"])
    assert _hang(client, pid, oid, "end", "right").status_code == 200
    before = _room(client, pid)
    (h0, n0) = _hung(before, next(o for o in before["openings"] if o["opening_id"] == oid))
    place = {k: fp["place"][k] for k in ("rot_deg", "scale", "tx", "ty")}
    assert client.put(f"/api/projects/{pid}/floorplan/place", json=place).status_code == 200
    after = _room(client, pid)
    hung = [o for o in after["openings"] if o["type"] == "door" and o.get("hinge")]
    assert len(hung) == 1, "다시 맞춘 뒤 여는 쪽을 정한 문이 하나여야 한다"
    h1, n1 = _hung(after, hung[0])
    assert h1 == pytest.approx(h0, abs=0.05) and n1 == pytest.approx(n0, abs=0.01)


def test_a_door_from_the_drawing_stays_turned_after_fitting_again(client):
    """넣은 문 없이 도면·스캔에 있던 문만 뒤집어도 (wall_edits에 hangs만 있어도) 다시 맞출 때 그대로"""
    with open(SAMPLE, "rb") as f:
        pid = client.post("/api/projects", files={"file": ("room.usdz", f)}).json()["project_id"]
    _reader(client, _whole_plan())
    fp = client.post(f"/api/projects/{pid}/floorplan", files={"file": ("도면.png", PNG_1PX, "image/png")}).json()["floorplan"]
    before = _room(client, pid)
    door = next(o for o in before["openings"] if o["type"] == "door" and o.get("operation", "swing") == "swing")
    h0, n0 = _hung(before, {**door, "hinge": door.get("hinge") or "start", "swing": door.get("swing") or "left"})
    turned = {"hinge": "end" if door.get("hinge") != "end" else "start", "swing": "right" if door.get("swing") != "right" else "left"}
    assert _hang(client, pid, door["opening_id"], **turned).status_code == 200
    log = client.get(f"/api/projects/{pid}").json()["floorplan"]["wall_edits"]
    assert set(log) == {"hangs"}
    h0, n0 = _hung(_room(client, pid), {**door, **turned})
    place = {k: fp["place"][k] for k in ("rot_deg", "scale", "tx", "ty")}
    assert client.put(f"/api/projects/{pid}/floorplan/place", json=place).status_code == 200
    after = _room(client, pid)
    hits = [o for o in after["openings"] if o["type"] == "door" and o.get("hinge")
            and _hung(after, o)[0] == pytest.approx(h0, abs=0.05)]
    assert hits and _hung(after, hits[0])[1] == pytest.approx(n0, abs=0.01)


@pytest.mark.parametrize("image, want", [
    # 축마다 따로 맞춘 자리 (core/plan_underlay.refit): 그림 px → 집 m 은 가로 1/40, 세로 1/60
    ({"w": 600, "h": 900, "px_per_m": 50.0, "ox": 0.0, "oy": 0.0, "x": [40.0, 10.0], "y": [60.0, 20.0]},
     [1 / 40, 0, 0, 1 / 60, -10 / 40, -20 / 60]),
    # 예전에 맞춰 둔 집: 한 배율만 있다
    ({"w": 600, "h": 900, "px_per_m": 50.0, "ox": 10.0, "oy": 20.0}, [1 / 50, 0, 0, 1 / 50, -10 / 50, -20 / 50]),
])
def test_underlay_uses_the_scale_of_each_axis(client, image, want):
    svc = main.app.dependency_overrides[main.get_service]()
    got = svc._underlay({"floorplan": {"image": image}, "scan": {"source": "ugscan_roomplan_usdz"}}, None, lambda q: (q[0], q[1]))
    assert (got["w"], got["h"]) == (600, 900)
    assert got["matrix"] == pytest.approx(want)


def test_check_gives_heights_and_window_kinds_for_the_expand_tool(client):
    """벽 확인 화면에서도 확장(벽 높이·창 종류)을 쓰려면 벽 높이와 창 아래·높이·종류가 필요하다 (지예, 2026-12-09)"""
    pid = _plan_home(client)["project_id"]
    room = _room(client, pid)
    wid = _inner(room)["wall_id"]
    assert client.put(f"/api/projects/{pid}/walls/{wid}/height", json={"height_m": 1.2}).status_code == 200
    win = client.post(f"/api/projects/{pid}/walls/{wid}/openings",
                      json={"type": "window", "width_m": 0.6, "height_m": 0.6, "sill_m": 0.3, "style": "fixed"})
    assert win.status_code == 200, win.text
    data = _check(client, pid)
    w = next(x for x in data["walls"] if x["id"] == wid)
    assert w["height_m"] == pytest.approx(1.2)
    o = next(x for x in data["openings"] if x["id"] == win.json()["opening_id"])
    assert (o["height_m"], o["sill_m"], o["style"]) == (pytest.approx(0.6), pytest.approx(0.3), "fixed")


def test_making_a_plan_home_readies_the_wall_check_picture(client, tmp_path):
    # 새 집에서 '벽 수정'을 처음 열면 도면 그림의 벽 줄 찾기·늘인 그림 만들기를 그때 해서 운영 서버에서 4~5초 걸렸다.
    # 3D를 만드는 동안(어차피 기다리는 화면) 미리 만들어 둔다
    pid = _plan_home(client, _drawing())["project_id"]
    assert list((tmp_path / "projects" / pid / "plan").glob("floorplan_fit_*.png"))


def test_fitting_a_drawing_to_a_scan_readies_the_wall_check_picture(client, tmp_path):
    # 도면만 올린 집처럼 스캔에 도면을 붙일 때도 늘인 그림을 미리 만들어 둔다 (처음 열 때 4~5초 기다리지 않게)
    pid = _scan_plan_home(client, _drawing())
    assert list((tmp_path / "projects" / pid / "plan").glob("floorplan_fit_*.png"))


def test_wall_drawn_in_3d_survives_fitting_the_drawing_to_the_scan_again(client):
    # 3D 벽 고치기 '새 벽 그리기'(POST /walls/add)도 도면 고친 기록에 남아 도면을 다시 맞춰도 그대로다
    with open(SAMPLE, "rb") as f:
        pid = client.post("/api/projects", files={"file": ("room.usdz", f)}).json()["project_id"]
    _reader(client, _whole_plan())
    fp = client.post(f"/api/projects/{pid}/floorplan", files={"file": ("도면.png", PNG_1PX, "image/png")}).json()["floorplan"]
    r = client.post(f"/api/projects/{pid}/walls/add", json={"start": [1.0, 0.0], "end": [1.0, 2.0]})
    assert r.status_code == 200, r.text
    place = {k: fp["place"][k] for k in ("rot_deg", "scale", "tx", "ty")}
    assert client.put(f"/api/projects/{pid}/floorplan/place", json=place).status_code == 200
    walls = _room(client, pid)["walls"]
    assert any(abs(w["start"][0] - 1.0) < 0.1 and abs(w["end"][0] - 1.0) < 0.1 for w in walls)
