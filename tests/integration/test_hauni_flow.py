"""하우니 주방·거실 흐름 (docs/hauni-flow/PLAN.md): 샘플 집 '거실과 주방이 이어진 집'.

P0-1 이미 고른 가전을 다시 말해도 '모델명을 말해 주세요'로 되묻지 않는다.
P0-3 온보딩에서 답한 인원·가진 가전·살 가전을 다시 묻지 않고 기본값으로 쓴다. 가진 가전은 새로 살 후보가 아니다.
P0-4 기존 주방장은 치우고(숨기고) 계산하는 것이 기본이라 1순위 후보로 만든 안이 '기존 가구와 겹침'으로 막히지 않는다.
"""
import pytest
from fastapi.testclient import TestClient

from api import main
from core.service import Service

SAMPLE = main.config.ROOT / "data" / "samples" / "apt_living_kitchen.usdz"


@pytest.fixture(scope="module")
def svc(tmp_path_factory):
    return Service(storage=tmp_path_factory.mktemp("st"))


@pytest.fixture(scope="module")
def c(svc):
    main.app.dependency_overrides[main.get_service] = lambda: svc
    yield TestClient(main.app)
    main.app.dependency_overrides.clear()


@pytest.fixture
def pid(c):
    with open(SAMPLE, "rb") as f:
        r = c.post("/api/projects", files={"file": ("home.usdz", f)}, data={"scanned_by": "customer"})
    assert r.status_code in (200, 201), r.text
    return r.json()["project_id"]


def onboard(c, pid, **kw):
    body = {"people": "2인", "planned": [{"category": "dishwasher"}], "owned": [{"category": "refrigerator"}],
            "spaces": {"kitchen": {"on": True}, "living": {"on": True}}, **kw}
    r = c.put(f"/api/projects/{pid}/home/profile", json=body)
    assert r.status_code == 200, r.text


def kit(c, pid):
    r = c.get(f"/api/projects/{pid}/kitchen")
    assert r.status_code == 200, r.text
    return r.json()


def test_onboarding_answers_are_used_not_asked_again(c, pid):
    onboard(c, pid)
    k = kit(c, pid)
    assert k["questions"] == []                       # '새로 들일 가전을 골라 주세요'를 다시 묻지 않는다
    assert k["brief"]["need"] == ["dishwasher"]       # 온보딩에서 살 가전
    assert [s["slot"] for s in k["candidates"]] == ["dishwasher"]  # 가진 냉장고는 새로 살 후보가 아니다
    known = k["known"]
    assert known["source"] == "profile"
    assert "2인" in known["text"] and "식기세척기" in known["text"] and "냉장고" in known["text"]


def test_without_onboarding_still_asks(c, pid):
    k = kit(c, pid)
    assert [q["id"] for q in k["questions"]] == ["need"]
    assert k["known"] is None


def test_saying_an_already_chosen_appliance_is_acknowledged(c, pid):
    onboard(c, pid)
    out = c.post(f"/api/projects/{pid}/kitchen/say", json={"text": "식기세척기"}).json()
    assert "모델명이나 품목" not in out["reply"]
    assert "식기세척기" in out["reply"]


def test_saying_two_appliances_adds_both(c, pid):
    out = c.post(f"/api/projects/{pid}/kitchen/say", json={"text": "냉장고랑 식기세척기"}).json()
    assert out["state"]["brief"]["need"] == ["refrigerator", "dishwasher"]
    again = c.post(f"/api/projects/{pid}/kitchen/say", json={"text": "냉장고랑 식기세척기"}).json()
    assert "모델명이나 품목" not in again["reply"]


def test_existing_kitchen_cabinets_are_cleared_by_default(c, pid):
    k = kit(c, pid)
    assert k["clear"]["mode"] == "clear"               # 기본은 기존 주방장 철거하고 계산
    assert k["clear"]["objects"]                       # 샘플 집 주방 수납장
    r = c.put(f"/api/projects/{pid}/kitchen/brief", json={"need": ["refrigerator"], "keep_existing": True})
    assert r.status_code == 200, r.text
    assert r.json()["clear"]["mode"] == "keep"
    assert r.json()["clear"]["objects"] == []


@pytest.mark.slow
def test_first_candidates_make_a_case_that_is_not_blocked_by_old_furniture(c, pid):
    k = c.put(f"/api/projects/{pid}/kitchen/brief", json={"need": ["refrigerator", "dishwasher", "cooktop"]}).json()
    for s in k["candidates"]:
        c.put(f"/api/projects/{pid}/kitchen/picks", json={"slot": s["slot"], "skus": [s["items"][0]["sku"]]})
    k = c.post(f"/api/projects/{pid}/kitchen/cases").json()
    case = k["cases"][0]
    assert case["check"]["tier"] != "blocked", case["check"]["reasons"]
    assert not any("기존 가구와 겹침" in r for r in case["check"]["reasons"])
    lay = case["layouts"][0]
    assert lay["spec"]["clear_objects"]               # 철거하고 계산했다
    pv = c.post(f"/api/projects/{pid}/kitchen/cases/{case['case_id']}/preview", json={"layout": 0}).json()
    hidden = set(pv["scene_state"].get("hidden_objects") or [])
    assert set(lay["spec"]["clear_objects"]) <= hidden  # 미리 보기에서도 치운 장은 숨긴다 (겹쳐 그려지지 않게)


@pytest.mark.slow
def test_applying_a_case_is_undone_in_one_step(c, pid):
    """P0-5·2-C: 하우니 안 적용은 되돌리기 한 번에 적용 전 집으로 (철거한 기존 장도 다시 보인다)."""
    k = c.put(f"/api/projects/{pid}/kitchen/brief", json={"need": ["refrigerator", "cooktop"]}).json()
    for s in k["candidates"]:
        c.put(f"/api/projects/{pid}/kitchen/picks", json={"slot": s["slot"], "skus": [s["items"][0]["sku"]]})
    case = c.post(f"/api/projects/{pid}/kitchen/cases").json()["cases"][0]
    before = c.get(f"/api/projects/{pid}").json()["scene_state"]
    r = c.post(f"/api/projects/{pid}/kitchen/cases/{case['case_id']}/apply", json={"layout": 0})
    assert r.status_code == 200, r.text
    after = r.json()["scene_state"]
    assert set(case["layouts"][0]["spec"]["clear_objects"]) <= set(after.get("hidden_objects") or [])
    back = c.post(f"/api/projects/{pid}/assembly/undo").json()["scene_state"]
    assert sorted(back.get("hidden_objects") or []) == sorted(before.get("hidden_objects") or [])
    assert len(back["placements"]) == len(before["placements"])
