"""주방 전체 영역 고르기: 쓸 벽을 켜고 끄고, 그 앞에 있는 스캔 가구를 '유지/치우기'로 고른다 (PROGRESS.md 2026-12-04 ①).

- 기본은 지금처럼 스캔 가구를 그대로 두고 계산한다. 그래서 안이 없으면, 무엇을 치우면 되는지 짚은 안(clear_plans)을 따로 준다.
- 치우기는 지우지 않고 숨기기다 ('가구 치우기'와 같은 hidden_objects). 적용할 때 카드에 적힌 것만 숨긴다.
- 쓸 벽을 고르면 그 벽들만 쓴다. 고른 벽(wall_id)은 늘 들어간다.
"""
import pytest
from api import main
from core.service import Service
from fastapi.testclient import TestClient

APT = main.config.ROOT / "data" / "samples" / "apt_living_kitchen.usdz"
SKUS = ["G646MEE021", "DUB61TBE", "BEI3HRBLE"]  # 냉장고 · 식기세척기 · 인덕션
KITCHEN_STORAGE = {"o1", "o2", "o3", "o4"}  # 예시 집 벽 1 앞 주방 수납장 (스캔)


@pytest.fixture(scope="module")
def env(tmp_path_factory):
    svc = Service(storage=tmp_path_factory.mktemp("area") / "st")
    main.app.dependency_overrides[main.get_service] = lambda: svc
    c = TestClient(main.app)
    with open(APT, "rb") as f:
        pid = c.post("/api/projects", files={"file": ("home.usdz", f)}, data={"scanned_by": "customer"}).json()["project_id"]
    yield c, pid
    main.app.dependency_overrides.clear()


def plans(c, pid, **body):
    r = c.post(f"/api/projects/{pid}/assembly/plans", json={"scope": "kitchen", "wall_id": "w1", "skus": SKUS, **body})
    assert r.status_code == 200, r.text
    return r.json()


@pytest.fixture(scope="module")
def first(env):
    c, pid = env
    return plans(c, pid)


def test_blocked_kitchen_says_what_to_clear(first):
    assert first["candidates"] == []  # 수납장을 그대로 두면 한꺼번에 놓을 자리가 없다 (예전 동작 그대로)
    cp = first["clear_plans"]
    assert len({c["layout"] for c in cp}) >= 2  # 치우면 서로 다른 형태가 2개 이상
    for c in cp:
        assert c["clears"] and set(c["spec"]["clear_objects"]) == {x["id"] for x in c["clears"]}
        assert all(x["label"] for x in c["clears"])
        assert any("치우면 되는 안이에요" in n for n in c["notes"])
        assert not any("를 치우면" in n and n.split("를 치우면")[0][-1] in "장분명" for n in c["notes"])  # 받침 있으면 '을'
    blocking = {i["id"] for i in first["items"] if i["blocks"]}
    assert blocking & KITCHEN_STORAGE  # 벽 1 앞 주방 수납장 중 실제로 걸리는 것만 짚는다 (전부가 아니어도 된다)
    # 거실장(o12)은 벽 1 끝에 있다. 장 줄이 그 앞에서 멈추면 되니 치우라고 하지 않는다 (예전엔 줄이 벽 끝까지 가서 걸렸다)
    assert "o12" not in blocking


def test_items_are_things_in_front_of_kitchen_walls(first):
    ids = {i["id"]: i for i in first["items"]}
    assert KITCHEN_STORAGE <= set(ids)
    assert ids["o1"]["label"] == "수납장" and ids["o1"]["cleared"] is False
    assert "o5" not in ids  # 방 가운데 식탁은 벽 앞도 아니고 아무 안도 막지 않는다


def test_clearing_picked_items_gives_regular_plans(env, first):
    c, pid = env
    need = sorted(first["clear_plans"][0]["spec"]["clear_objects"])
    r = plans(c, pid, clear=need)
    assert r["candidates"], r.get("note")
    for cand in r["candidates"]:
        assert sorted(cand["spec"]["clear_objects"]) == need
    assert {i["id"] for i in r["items"] if i["cleared"]} == set(need)


def test_picked_walls_limit_the_plan(env):
    c, pid = env
    r = plans(c, pid, walls=["w1", "w4"])
    assert r["walls_allowed"] == ["w1", "w4"] and r["walls_from"] == "picked"
    assert sorted(r["walls_auto"]) == ["w1", "w2", "w3", "w4"]
    for cand in r["candidates"] + r["clear_plans"]:
        assert {w["wall_id"] for w in cand["spec"]["walls"]} <= {"w1", "w4"}
    assert plans(c, pid, walls=["w4"])["walls_allowed"] == ["w4"]  # 전체 주방은 시작 벽을 강제로 포함하지 않는다


def test_unknown_object_to_clear_is_refused(env):
    c, pid = env
    r = c.post(f"/api/projects/{pid}/assembly/plans", json={"scope": "kitchen", "wall_id": "w1", "skus": SKUS, "clear": ["o999"]})
    assert r.status_code == 404


def test_applying_a_clear_plan_hides_only_its_items(env, first):
    c, pid = env
    cand = first["clear_plans"][0]
    pv = c.post(f"/api/projects/{pid}/assembly/candidates/preview", json={"spec": cand["spec"], "apps": cand["apps"]}).json()
    assert pv["ok"] and set(cand["spec"]["clear_objects"]) <= set(pv["scene_state"]["hidden_objects"])
    assert c.get(f"/api/projects/{pid}").json()["scene_state"].get("hidden_objects", []) == []  # 미리보기는 저장 안 함
    r = c.post(f"/api/projects/{pid}/assembly/candidates/apply", json={"spec": cand["spec"], "apps": cand["apps"]})
    assert r.status_code == 200, r.text
    ss = c.get(f"/api/projects/{pid}").json()["scene_state"]
    assert sorted(ss["hidden_objects"]) == sorted(cand["spec"]["clear_objects"])
    assert set(SKUS) <= {x["sku"] for x in ss["placements"]}
    # 되돌리기: 가구 치우기를 끄면 수납장이 다시 보인다 (지우지 않았다)
    c.put(f"/api/projects/{pid}/objects/hidden", json={"hidden": False, "object_ids": cand["spec"]["clear_objects"]})
    assert c.get(f"/api/projects/{pid}").json()["scene_state"]["hidden_objects"] == []
