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
FRIDGE = "G646GBB341"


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
    # Catalog exploration no longer needs a wall/scope first; it still does not
    # expand a saved wall draft or change the home.
    assert d["ask"]["key"] == "appliance_selection" and d["message"]
    assert d["catalog_result"]["recommendations"]
    assert "scope" not in d["patch"]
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


DISHWASHER = "DUB61TBE"


def built_in_fridge(c, home, space="mid"):
    """설계안을 한 번 적용해 냉장고가 설계 장 안에 들어간 집 (장과 함께 만든 가전)."""
    pid = home(space)
    cand = first_plan(c, pid, [FRIDGE], reuse_ids=None)
    r = c.post(f"/api/projects/{pid}/assembly/candidates/apply", json={"spec": cand["spec"], "apps": cand["apps"]})
    assert r.status_code == 200, r.text
    mine = next(x for x in placements(c, pid) if x["sku"] == FRIDGE)
    assert mine.get("in_cab")
    return pid, cand["spec"]["walls"][0]["wall_id"], mine


def plan_on(c, pid, wall, skus, reuse_ids):
    r = c.post(f"/api/projects/{pid}/assembly/plans", json={"scope": "wall", "wall_id": wall, "skus": skus, "reuse_ids": reuse_ids})
    assert r.status_code == 200, r.text
    assert r.json()["candidates"], r.json()
    return r.json()["candidates"][0]


def test_a_kept_appliance_inside_a_replaced_cabinet_is_not_deleted(env):
    c, home = env
    pid, wall, mine = built_in_fridge(c, home, "wide")
    cand = plan_on(c, pid, wall, [DISHWASHER], reuse_ids=[])
    fr = [x for x in preview(c, pid, cand) if x["sku"] == FRIDGE]
    assert [x["placement_id"] for x in fr] == [mine["placement_id"]]  # 장을 새로 짜도 고객 냉장고는 지우지 않는다
    assert fr[0]["center_xz"] == mine["center_xz"] and not fr[0].get("in_cab")  # 현재 자리 그대로, 장애물로


def test_an_appliance_inside_a_replaced_cabinet_moves_once_when_allowed(env):
    c, home = env
    pid, wall, mine = built_in_fridge(c, home)
    cand = plan_on(c, pid, wall, [FRIDGE], reuse_ids=[mine["placement_id"]])
    fr = [x for x in preview(c, pid, cand) if x["sku"] == FRIDGE]
    assert [x["placement_id"] for x in fr] == [mine["placement_id"]]  # 같은 모델을 새로 하나 더 만들지 않는다
    assert fr[0].get("in_cab")


OTHER_FRIDGE = "M616GBB0M1"


def kitchen_home(c, home):
    """주방 영역 하나에 '주방 전체' 설계안을 적용한 집. 냉장고는 그 설계 장 안에 있다."""
    pid = home("mid")
    xs, ys = zip(*[pt for w in c.get(f"/api/projects/{pid}/room").json()["walls"] for pt in (w["start"], w["end"])], strict=True)
    poly = [[min(xs), min(ys)], [max(xs), min(ys)], [max(xs), max(ys)], [min(xs), max(ys)]]
    z = c.post(f"/api/projects/{pid}/zones", json={"purpose": "kitchen", "polygon_m": poly})
    assert z.status_code in (200, 201), z.text
    zid = z.json()["zone_id"]
    apply(c, pid, plan_kitchen(c, pid, zid, [FRIDGE], None))
    mine = next(x for x in placements(c, pid) if x["sku"] == FRIDGE)
    assert mine.get("in_cab")
    return pid, zid, mine


def plan_kitchen(c, pid, zid, skus, reuse_ids):
    r = c.post(f"/api/projects/{pid}/assembly/plans", json={"scope": "kitchen", "zone_id": zid, "skus": skus, "reuse_ids": reuse_ids})
    assert r.status_code == 200, r.text
    good = [x for x in r.json()["candidates"] if x.get("can_apply") is not False]
    assert good, r.json()
    return good[0]


def apply(c, pid, cand):
    r = c.post(f"/api/projects/{pid}/assembly/candidates/apply", json={"spec": cand["spec"], "apps": cand["apps"]})
    assert r.status_code == 200 and r.json().get("ok") is not False, r.text


def test_redesigning_the_whole_kitchen_keeps_the_kept_fridge(env):
    c, home = env
    pid, zid, mine = kitchen_home(c, home)
    cand = plan_kitchen(c, pid, zid, [DISHWASHER], reuse_ids=[])
    fr = [x for x in preview(c, pid, cand) if x["sku"] == FRIDGE]
    assert [x["placement_id"] for x in fr] == [mine["placement_id"]]
    assert fr[0]["center_xz"] == mine["center_xz"] and not fr[0].get("in_cab")


def test_redesigning_the_whole_kitchen_moves_the_allowed_fridge_once(env):
    c, home = env
    pid, zid, mine = kitchen_home(c, home)
    cand = plan_kitchen(c, pid, zid, [FRIDGE], reuse_ids=[mine["placement_id"]])
    fr = [x for x in preview(c, pid, cand) if x["sku"] == FRIDGE]
    assert [x["placement_id"] for x in fr] == [mine["placement_id"]] and fr[0].get("in_cab")


def test_swapping_a_model_after_applying_does_not_leave_the_old_one_behind(env):
    """reuse_ids는 그 설계안을 만들 때만 쓴다. 적용한 뒤 모델을 바꾸면 옛 모델이 장 밖에 남으면 안 된다."""
    c, home = env
    pid = home("mid")
    apply(c, pid, first_plan(c, pid, [FRIDGE], reuse_ids=[]))
    run = c.get(f"/api/projects/{pid}").json()["scene_state"]["kitchen_assembly"]["runs"][0]
    slot = next(s["slot_id"] for s in run["slots"] if s["module_id"].startswith("fridge"))
    r = c.post(f"/api/projects/{pid}/assembly/swap", json={"run_id": run["run_id"], "slot_id": slot, "sku": OTHER_FRIDGE})
    assert r.status_code == 200 and r.json().get("ok") is not False, r.text[:600]
    assert [x["sku"] for x in placements(c, pid) if x["sku"] in (FRIDGE, OTHER_FRIDGE)] == [OTHER_FRIDGE]
