"""하우니 '지금 것 고치기' (docs/hauni-flow/PLAN.md P0-5). 샘플 '거실과 주방이 이어진 집'.

- "디자인만 화이트 우드로 바꿔 줘": 새 조합·설계안 카드를 만들지 않고, 놓은 자리는 그대로 두고 마감만 바꾼다.
- "4인용에 맞춰 식기세척기 넣어 줘": 고칠지 새로 할지 먼저 묻고, 고치기면 바뀌는 것 목록(가족 수·식기세척기)을 먼저 보여 준다.
  식기세척기는 이웃 하부장을 줄여 자리를 만들고, 집 정보의 가족 수도 바꾼다.
- 바뀌는 것 목록에서 하나씩 고를 수 있고, 적용은 되돌리기 한 번에 모두 돌아간다 (가족 수 포함).
설계안 적용·고치기마다 배치를 다시 계산해 몇 초씩 걸리므로 느린 테스트로 둔다.
"""
import re

import pytest
from fastapi.testclient import TestClient

from api import main
from core.service import Service

pytestmark = pytest.mark.slow
SAMPLE = main.config.ROOT / "data" / "samples" / "apt_living_kitchen.usdz"


@pytest.fixture(scope="module")
def svc(tmp_path_factory):
    return Service(storage=tmp_path_factory.mktemp("st"))


@pytest.fixture(scope="module")
def c(svc):
    main.app.dependency_overrides[main.get_service] = lambda: svc
    yield TestClient(main.app)
    main.app.dependency_overrides.clear()


def designed(c, planned, said):
    """새 집 → 온보딩(2인, 냉장고는 있음) → 하우니 첫 안 적용"""
    with open(SAMPLE, "rb") as f:
        pid = c.post("/api/projects", files={"file": ("home.usdz", f)}, data={"scanned_by": "customer"}).json()["project_id"]
    r = c.put(f"/api/projects/{pid}/home/profile", json={
        "people": "2인", "planned": [{"category": x} for x in planned], "owned": [{"category": "refrigerator"}],
        "spaces": {"kitchen": {"on": True}, "living": {"on": True}}})
    assert r.status_code == 200, r.text
    pl = ask(c, pid, said)["design"]["plans"][0]
    r = c.post(f"/api/projects/{pid}/design/plans/{pl['plan_id']}/apply", json={})
    assert r.status_code == 200, r.text
    refs = {x.get("ref") for pl in project(c, pid)["scene_state"]["placements"] for x in pl.get("reasons") or []}
    assert not any(str(x).startswith(("new", "run_new")) for x in refs), refs   # 미리 보기 이름이 저장된 판정에 남지 않는다
    return pid


def ask(c, pid, text):
    r = c.post(f"/api/projects/{pid}/assist", json={"prompt": text})
    assert r.status_code == 200, r.text
    return r.json()


def project(c, pid):
    return c.get(f"/api/projects/{pid}").json()


def spots(ss):
    return {x["placement_id"]: (x["center_xz"], x["size_m"]) for x in ss["placements"]}


def cab_finish(ss):
    return {x["placement_id"]: x["cab"]["finish"] for x in ss["placements"] if x.get("cab")}


def apply_edit(c, pid, edit, ops=None):
    r = c.post(f"/api/projects/{pid}/design/edit/apply", json={"edit_id": edit["edit_id"], "ops": ops})
    assert r.status_code == 200, r.text
    return r.json()


def test_design_only_keeps_every_position_and_makes_no_new_plans(c):
    pid = designed(c, ["cooktop"], "다크 톤 주방이랑 거실")
    before = project(c, pid)["scene_state"]
    d = ask(c, pid, "지금 만든 것에서 디자인만 화이트 우드로 바꿔 줘")
    assert d["type"] == "edit", d
    assert "design" not in d and "combos" not in d     # 새 설계안·조합 카드를 만들지 않는다
    ed = d["edit"]
    kinds = {x["kind"] for x in ed["changes"]}
    assert kinds == {"finish.change"}, ed["changes"]
    assert any(x["label"].startswith("장 문") for x in ed["changes"]) and any("바닥" in x["label"] or "벽" in x["label"] for x in ed["changes"])
    assert spots(ed["scene_state"]) == spots(before)    # 미리 보기도 자리는 그대로
    assert project(c, pid)["scene_state"]["placements"] == before["placements"]  # 묻는 동안은 저장하지 않는다

    out = apply_edit(c, pid, ed)
    after = project(c, pid)["scene_state"]
    assert spots(after) == spots(before)
    assert len(after["cab_runs"]) == len(before["cab_runs"])
    assert cab_finish(after) != cab_finish(before)
    assert after["finish_ids"] != before["finish_ids"]
    assert out["edit"]["message"]

    r = c.post(f"/api/projects/{pid}/assembly/undo")   # 되돌리기 한 번
    assert r.status_code == 200, r.text
    back = project(c, pid)["scene_state"]
    assert back["placements"] == before["placements"]
    assert back.get("finish_ids") == before.get("finish_ids")


def test_pick_one_change_applies_only_that_one(c):
    pid = designed(c, ["cooktop"], "다크 톤 주방이랑 거실")
    before = project(c, pid)["scene_state"]
    ed = ask(c, pid, "지금 배치 그대로 두고 디자인만 화이트 우드로 바꿔 줘")["edit"]
    floor = next(i for i, x in enumerate(ed["changes"]) if "바닥" in x["label"])
    apply_edit(c, pid, ed, ops=[floor])
    after = project(c, pid)["scene_state"]
    assert cab_finish(after) == cab_finish(before)        # 장 색은 고르지 않았다
    assert after["finish_ids"]["floor"] != before["finish_ids"]["floor"]
    assert after["finish_ids"]["wall"] == before["finish_ids"]["wall"]


def test_four_people_dishwasher_lists_changes_first_and_undoes_once(c, svc):
    pid = designed(c, ["cooktop"], "화이트 톤 모던한 주방이랑 거실")
    before_p = project(c, pid)
    before = before_p["scene_state"]
    cats = {p.sku: p.category for p in svc.catalog.products}
    cat = lambda sku: cats.get(sku)  # noqa: E731  (장·소품 sku는 카탈로그에 없다)
    assert not any(cat(x["sku"]) == "dishwasher" for x in before["placements"])

    d = ask(c, pid, "4인용에 맞춰 식기세척기 넣어 줘")
    assert d["type"] == "clarify"                         # 고칠지 새로 할지 먼저 묻는다
    d = ask(c, pid, d["choices"][0]["say"])               # '지금 배치 고치기'
    assert d["type"] == "edit", d
    ed = d["edit"]
    kinds = [x["kind"] for x in ed["changes"]]
    assert "appliance.add" in kinds and "profile.people" in kinds, ed["changes"]
    assert any("식기세척기" in x["label"] for x in ed["changes"])
    assert any("4인" in x["label"] for x in ed["changes"])
    assert project(c, pid)["scene_state"]["placements"] == before["placements"]

    out = apply_edit(c, pid, ed)
    after = project(c, pid)
    dw = [x for x in after["scene_state"]["placements"] if cat(x["sku"]) == "dishwasher"]
    assert len(dw) == 1 and dw[0].get("in_cab")            # 하부장 칸 안에 빌트인
    assert after["scene_state"]["home"]["profile"]["people"] == "4인 이상"
    assert "집 정보" in out["edit"]["message"]             # 가족 수를 바꿨다고 말한다
    runs = {r["run_id"] for r in before["cab_runs"]}
    assert {r["run_id"] for r in after["scene_state"]["cab_runs"]} == runs   # 새 줄을 만들지 않는다

    r = c.post(f"/api/projects/{pid}/assembly/undo")
    assert r.status_code == 200, r.text
    back = project(c, pid)
    assert back["scene_state"]["placements"] == before["placements"]
    assert back["scene_state"]["home"]["profile"]["people"] == "2인"


def test_dishwasher_budget_is_for_the_dishwasher_alone(c, svc, monkeypatch):
    """'식기세척기 넣어 줘, N원 안'의 예산은 식기세척기 하나에만 쓴다.
    추천 1순위 식기세척기가 예산에 맞으면, 이미 놓은 인덕션 값까지 더해 다른 모델로 내려가지 않는다."""
    pid = designed(c, ["cooktop"], "화이트 톤 모던한 주방이랑 거실")
    room, p = svc.get_room(pid), svc.get_project(pid)
    free, _ = svc._edit_dishwasher(room, p, None)
    assert free, "샘플 집에는 식기세척기 칸을 만들 하부장이 있다"
    top = next(a for a in svc._design_apps(room, p, ["dishwasher"])[0] if a["category"] == "dishwasher")
    assert top["name"] in free[0]["label"]
    monkeypatch.setattr(svc.catalog.get(top["sku"]), "price_krw", 2_000_000)  # 1순위가 2순위보다 비싼 경우
    tight, _ = svc._edit_dishwasher(room, p, 2_000_000)
    assert tight and top["name"] in tight[0]["label"], tight


def test_five_people_on_a_four_plus_profile_records_five(c, svc):
    """집 정보가 '4인 이상'(정확한 수 없음)일 때 '5인'이라고 하면 집 정보에 5명을 적는다. '4인'이면 바꿀 것이 없다."""
    with open(SAMPLE, "rb") as f:
        pid = c.post("/api/projects", files={"file": ("home.usdz", f)}, data={"scanned_by": "customer"}).json()["project_id"]
    r = c.put(f"/api/projects/{pid}/home/profile", json={"people": "4인 이상"})
    assert r.status_code == 200, r.text
    p = svc.get_project(pid)
    five = [x for x in svc._edit_people(p, 5) if x["kind"] == "profile.people"]
    assert five and five[0]["op"] == {"people": "4인 이상", "people_count": 5}
    assert not [x for x in svc._edit_people(p, 4) if x["kind"] == "profile.people"]


def test_edit_with_nothing_to_change_says_so(c):
    pid = designed(c, ["cooktop"], "화이트 톤 모던한 주방이랑 거실")
    ask(c, pid, "지금 배치에서 식기세척기 넣어 줘")
    ed = ask(c, pid, "지금 배치에서 식기세척기 넣어 줘")["edit"]
    apply_edit(c, pid, ed)
    d = ask(c, pid, "지금 배치에서 식기세척기 넣어 줘")
    assert d["type"] == "edit" and d["edit"]["changes"] == []
    assert "이미" in d["edit"]["message"]
