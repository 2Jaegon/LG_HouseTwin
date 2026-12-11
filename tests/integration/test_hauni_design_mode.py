"""하우니와 설계하기 (빌트인 설계 모드): 채팅 ↔ 왼쪽 설계 패널이 같은 초안 하나를 고친다.

- 설계 모드에서 하우니에게 한 말은 초안 조건(patch)과 다음 질문 하나로 돌아온다. 집은 바뀌지 않는다.
- 일반 하우니에서 "빌트인 주방 설계해줘"라고 하면 같은 설계 모드를 연다.
- 이미 놓은 가전은 고객이 '설계 안에서 이동 허용'을 고른 것만 장에 넣는다 (reuse_ids). 나머지는 그 자리 그대로.
  reuse_ids를 보내지 않는 예전 진입은 같은 모델을 자동으로 다시 쓴다 (test_hauni_design 참고).
"""
import importlib.util
from pathlib import Path

import pytest
from api import main
from core.service import Service
from fastapi.testclient import TestClient

_spec = importlib.util.spec_from_file_location("spaces_builtin", Path(__file__).with_name("test_spaces_builtin.py"))
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
SPACES = _mod.SPACES
FRIDGE = "G646MEE021"


@pytest.fixture
def env(tmp_path):
    svc = Service(storage=tmp_path / "st")
    main.app.dependency_overrides[main.get_service] = lambda: svc
    c = TestClient(main.app)

    def home(name):
        return svc.create_project_from_plan(b"\x89PNG\r\n\x1a\n", f"{name}.png", name=name, reader=lambda *a, plan=SPACES[name]: plan)["project_id"]
    yield c, home
    main.app.dependency_overrides.clear()


def placements(c, pid):
    return c.get(f"/api/projects/{pid}").json()["scene_state"]["placements"]


def first_plan(c, pid, skus, reuse_ids):
    """벽 한 면씩 시도해 배치안이 나오는 첫 벽의 첫 안."""
    for wall in ("w1", "w2", "w3", "w4"):
        r = c.post(f"/api/projects/{pid}/assembly/plans", json={"scope": "wall", "wall_id": wall, "skus": skus, "reuse_ids": reuse_ids})
        assert r.status_code == 200, r.text
        if r.json()["candidates"]:
            return r.json()["candidates"][0]
    pytest.fail("배치안이 나오는 벽이 없어요")


def preview(c, pid, cand):
    r = c.post(f"/api/projects/{pid}/assembly/candidates/preview", json={"spec": cand["spec"], "apps": cand["apps"]})
    assert r.status_code == 200, r.text
    return r.json()["scene_state"]["placements"]


def test_a_kept_appliance_stays_where_it_is(env):
    c, home = env
    pid = home("mid")
    assert c.post(f"/api/projects/{pid}/auto-place", json={"sku": FRIDGE}).status_code == 200
    mine = next(x for x in placements(c, pid) if x["sku"] == FRIDGE)

    cand = first_plan(c, pid, [FRIDGE], reuse_ids=[])
    assert cand["spec"]["reuse_ids"] == []
    fr = [x for x in preview(c, pid, cand) if x["sku"] == FRIDGE]
    kept = next(x for x in fr if x["placement_id"] == mine["placement_id"])
    assert kept["center_xz"] == mine["center_xz"] and not kept.get("in_cab")  # 고르지 않은 가전은 옮기지 않는다
    assert len(fr) == 2  # 설계안에는 새로 살 한 대가 따로 들어간다


def test_an_appliance_you_let_move_goes_into_the_plan_once(env):
    c, home = env
    pid = home("mid")
    assert c.post(f"/api/projects/{pid}/auto-place", json={"sku": FRIDGE}).status_code == 200
    mine = next(x for x in placements(c, pid) if x["sku"] == FRIDGE)

    cand = first_plan(c, pid, [FRIDGE], reuse_ids=[mine["placement_id"]])
    fr = [x for x in preview(c, pid, cand) if x["sku"] == FRIDGE]
    assert [x["placement_id"] for x in fr] == [mine["placement_id"]]  # 두 대가 되지 않는다
    assert fr[0].get("in_cab")
    assert [x["placement_id"] for x in placements(c, pid) if x["sku"] == FRIDGE] == [mine["placement_id"]]  # 미리보기는 저장하지 않는다


def test_hauni_in_design_mode_returns_a_draft_patch_without_changing_the_home(env):
    c, home = env
    pid = home("mid")
    before = c.get(f"/api/projects/{pid}").json()["scene_state"]
    r = c.post(f"/api/projects/{pid}/assist", json={"prompt": "식기세척기랑 냉장고 넣고 싶어",
                                                     "design": {"skus": [], "existing": 0, "categories": []}})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["type"] == "design_draft"
    assert d["patch"]["categories"] == ["dishwasher", "refrigerator"]
    assert d["ask"]["key"] == "scope" and d["message"]
    assert c.get(f"/api/projects/{pid}").json()["scene_state"] == before

    r = c.post(f"/api/projects/{pid}/assist", json={"prompt": "냉장고 추천해 줘", "design": {"scope": "kitchen"}})
    assert r.json()["type"] == "design_draft"  # 설계 모드에서는 제품 카드가 아니라 왼쪽 목록에 올린다
    assert r.json()["patch"]["recommend"] is True


def test_saying_builtin_kitchen_design_opens_the_same_mode(env):
    c, home = env
    pid = home("mid")
    d = c.post(f"/api/projects/{pid}/assist", json={"prompt": "빌트인 주방 설계해줘"}).json()
    assert d["type"] == "design_mode"
    assert "patch" in d and d["message"]
    other = c.post(f"/api/projects/{pid}/assist", json={"prompt": "냉장고 추천해 줘"}).json()
    assert other["type"] != "design_mode"  # 일반 질문은 그대로 동작한다
