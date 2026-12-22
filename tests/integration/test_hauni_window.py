"""하우니 포인터로 고른 벽의 창 고치기 (지예 12-22: '벽 클릭하고 창문 제거 후 하나의 통창으로 바꿔 줘'가 적용 안 됨).

서버는 지울 창과 넣을 창을 계산만 하고(core/service_window.py), 화면은 그 계획대로 창·문 모드 API를 차례로 부른다.
여기서는 화면이 하는 그 순서(지우기 → 넣기 → 되돌리기)를 API로 그대로 해 본다.
"""
import pytest
from fastapi.testclient import TestClient

from api import main
from core.service import Service
from core.service_window import read_window

APT = main.config.ROOT / "data" / "samples" / "apt_living_kitchen.usdz"  # w1: win2(1.0+1.0), w2: win1, w3: 문 d1(0.75+0.9), w4: 없음


@pytest.mark.parametrize("text, want", [
    ("#2d9ab 창문 제거하고 하나의 통창으로 바꿔 줘", "merge"),
    ("#2d9ab 창문 제거 후 하나의 통 창으로 바꿔줘", "merge"),
    ("#2d9ab 창 두 개를 하나로 합쳐 줘", "merge"),
    ("#2d9ab 통창으로 바꿔 줘", "merge"),
    ("#2d9ab 통창 넣어 줘", "add_big"),
    ("#2d9ab 여기에 창 하나 내 줘", "add"),
    ("#2d9ab 창문 지워 줘", "remove"),
    ("#2d9ab 창 없애고 벽으로 막아 줘", "remove"),
    ("#2d9ab 창문 옆에 가구장 넣어 줘", None),  # 맞춤장 말
    ("#2d9ab 창고 정리해 줘", None),
    ("#2d9ab 벽지 밝게 바꿔 줘", None),
])
def test_read_window(text, want):
    assert read_window(text) == want


@pytest.fixture
def env(tmp_path):
    svc = Service(storage=tmp_path / "st")
    main.app.dependency_overrides[main.get_service] = lambda: svc
    c = TestClient(main.app)
    with open(APT, "rb") as f:
        pid = c.post("/api/projects", files={"file": ("home.usdz", f)}, data={"scanned_by": "customer"}).json()["project_id"]
    yield svc, c, pid
    main.app.dependency_overrides.clear()


def _hash(svc, pid, kind, ident):
    return next(e["hash"] for e in svc.elements(pid) if e["kind"] == kind and e["id"] == ident)


def _ops(c, pid, wall):
    return sorted((o for o in c.get(f"/api/projects/{pid}/room").json()["openings"] if o["wall_id"] == wall), key=lambda o: o["offset_m"])


def _run(c, pid, plan):
    """화면(hauniwin.js)이 하는 대로: 창을 하나씩 지우고, 계획한 창을 창·문 모드 API로 넣는다"""
    for g in plan["remove"]:
        assert c.put(f"/api/projects/{pid}/openings/{g['opening_id']}/hidden", json={"hidden": True}).status_code == 200
    if plan["add"]:
        a = plan["add"]
        body = {k: a[k] for k in ("type", "offset_m", "width_m", "height_m", "sill_m", "style")}
        r = c.post(f"/api/projects/{pid}/walls/{plan['wall_id']}/openings", json=body)
        assert r.status_code == 200, r.text
        return r.json()["opening_id"]


def test_two_windows_become_one_picture_window_and_one_undo_brings_them_back(env):
    svc, c, pid = env
    r = c.post(f"/api/projects/{pid}/walls/w1/openings", json={"type": "window", "width_m": 1.0, "offset_m": 3.5})
    assert r.status_code == 200, r.text
    before = _ops(c, pid, "w1")
    assert [round(o["offset_m"], 2) for o in before] == [1.0, 3.5]
    h = _hash(svc, pid, "wall", "w1")
    plan = svc._target_turn(pid, f"#{h} 창문 제거하고 하나의 통창으로 바꿔 줘", {h: [3.0, 0.3]})
    assert plan["type"] == "window_edit" and plan["op"] == "merge" and plan["wall_id"] == "w1"
    assert {g["opening_id"] for g in plan["remove"]} == {o["opening_id"] for o in before}
    add = plan["add"]
    # 두 창이 차지하던 1.0 ~ 4.5 m를 통창 하나로: 고정창, 창 아래는 원래 창 중 낮은 쪽(900 mm)부터 벽 위 50 mm 아래까지
    # (바닥까지 내리면 창 앞 조리대 뒤로 들어간다. 12-22 로컬 점검)
    assert (add["offset_m"], add["width_m"], add["sill_m"], add["height_m"]) == pytest.approx((1.0, 3.5, 0.9, 1.45))
    assert add["style"] == "fixed" and len(add["ends"]) == 2
    assert "창 2개" in plan["message"] and "통창" in plan["message"]
    new = _run(c, pid, plan)
    after = _ops(c, pid, "w1")
    assert [o["opening_id"] for o in after] == [new]
    assert new not in c.get(f"/api/projects/{pid}").json()["scene_state"]["hidden_openings"]  # 넣은 통창이 지운 창 번호를 받아 숨지 않게
    assert after[0]["offset_m"] == pytest.approx(1.0, abs=1e-3) and after[0]["width_m"] == pytest.approx(3.5, abs=1e-3)
    assert [o["opening_id"] for o in _ops(c, pid, "w3")] == ["d1"]  # 다른 벽 문은 그대로
    # 되돌리기 (화면은 한 번에 묶는다): 창 넣기 되돌리기 → 지운 창 되살리기
    assert c.post(f"/api/projects/{pid}/walls/undo").status_code == 200
    for g in plan["remove"]:
        assert c.put(f"/api/projects/{pid}/openings/{g['opening_id']}/hidden", json={"hidden": False}).status_code == 200
    assert [(o["opening_id"], round(o["offset_m"], 3)) for o in _ops(c, pid, "w1")] == [(o["opening_id"], round(o["offset_m"], 3)) for o in before]
    assert c.get(f"/api/projects/{pid}").json()["scene_state"].get("hidden_openings") == []


def test_one_window_becomes_a_wider_picture_window(env):
    svc, c, pid = env
    h = _hash(svc, pid, "wall", "w1")
    plan = svc._target_turn(pid, f"#{h} 통창으로 바꿔 줘", {})
    assert plan["op"] == "merge" and [g["opening_id"] for g in plan["remove"]] == ["win2"]
    assert plan["add"]["width_m"] == pytest.approx(2.4) and plan["add"]["offset_m"] == pytest.approx(1.5 - 1.2)
    assert (plan["add"]["sill_m"], plan["add"]["height_m"]) == pytest.approx((1.1, 1.25))
    _run(c, pid, plan)
    assert [round(o["width_m"], 3) for o in _ops(c, pid, "w1")] == [2.4]


def test_a_picture_window_never_swallows_a_door(env):
    # 창·문 모드는 겹친 원래 문·창을 새 것으로 바꾼다. 하우니는 창 사이 문까지 빼지 않고 까닭을 말한다
    svc, c, pid = env
    for off, w in ((0.1, 0.5), (3.0, 1.0)):
        assert c.post(f"/api/projects/{pid}/walls/w3/openings", json={"type": "window", "width_m": w, "offset_m": off}).status_code == 200
    h = _hash(svc, pid, "wall", "w3")
    plan = svc._target_turn(pid, f"#{h} 창 하나로 합쳐 줘", {})
    assert plan["type"] == "target_edit" and plan["changed"] is False and "문" in plan["message"]
    assert "d1" in [o["opening_id"] for o in _ops(c, pid, "w3")]


def test_remove_windows_on_the_picked_wall(env):
    svc, c, pid = env
    h = _hash(svc, pid, "wall", "w2")
    plan = svc._target_turn(pid, f"#{h} 창문 지워 줘", {})
    assert plan["type"] == "window_edit" and [g["opening_id"] for g in plan["remove"]] == ["win1"] and plan["add"] is None
    _run(c, pid, plan)
    assert c.get(f"/api/projects/{pid}").json()["scene_state"]["hidden_openings"] == ["win1"]


def test_picture_window_goes_where_the_wall_was_clicked(env):
    svc, c, pid = env
    room = svc.get_room(pid)
    w = room.wall("w4")
    pt = [w.start[0] + (w.end[0] - w.start[0]) * 0.7, w.start[1] + (w.end[1] - w.start[1]) * 0.7]
    h = _hash(svc, pid, "wall", "w4")
    plan = svc._target_turn(pid, f"#{h} 통창 넣어 줘", {h: pt})
    assert plan["op"] == "add_big" and plan["remove"] == []
    a = plan["add"]
    assert a["width_m"] == pytest.approx(2.4) and a["sill_m"] == 0 and a["style"] == "fixed"
    assert a["offset_m"] + a["width_m"] / 2 == pytest.approx(min(4.6 * 0.7, 4.6 - 0.1 - 1.2), abs=0.01)
    new = _run(c, pid, plan)
    assert [o["opening_id"] for o in _ops(c, pid, "w4")] == [new]


def test_cabinet_words_on_a_wall_still_go_to_the_cabinet_designer(env):
    svc, c, pid = env
    h = _hash(svc, pid, "wall", "w1")
    out = svc._target_turn(pid, f"#{h} 창문 옆에 가구장 넣어 줘", {})
    assert out.get("type") != "window_edit"
