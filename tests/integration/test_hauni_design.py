"""하우니 꾸미기: 한 문장 → 주방+거실 설계안 2~3개 (docs/hauni-flow/PLAN.md P0-2·2-A·2-B·2-C). 샘플 '거실과 주방이 이어진 집'.

- 주방과 거실을 말하면 두 공간이 다 들어간다. 주방은 패널과 같은 배치안 엔진, 거실은 TV 벽 맞춤장.
- 여러 뜻인 스타일 말(유럽풍)은 하위 스타일 하나씩이 안이 되고, 안마다 다른 참고 사진·반영한 점 3개·뺀 것과 까닭.
- 인원·평수가 배치를 바꾸고, 근거 한 줄을 보여 준다. 15평 이하는 아일랜드 없음.
- 미리 보기는 저장하지 않고, 적용은 되돌리기 한 번에 모두 돌아간다. 직접 놓은 장을 바꾸게 되면 먼저 묻는다.
설계안마다 배치안 엔진을 한 번씩 돌려 몇 초씩 걸리므로 느린 테스트로 둔다.
"""
import pytest
from fastapi.testclient import TestClient

from api import main
from core.service import Service

pytestmark = pytest.mark.slow
SAMPLE = main.config.ROOT / "data" / "samples" / "apt_living_kitchen.usdz"
GOAL = "화이트 톤 모던한 주방이랑 거실, 500만 원 안"
EUROPE = "유럽풍으로 꾸며줘"


@pytest.fixture(scope="module")
def svc(tmp_path_factory):
    return Service(storage=tmp_path_factory.mktemp("st"))


@pytest.fixture(scope="module")
def c(svc):
    main.app.dependency_overrides[main.get_service] = lambda: svc
    yield TestClient(main.app)
    main.app.dependency_overrides.clear()


def new(c):
    with open(SAMPLE, "rb") as f:
        r = c.post("/api/projects", files={"file": ("home.usdz", f)}, data={"scanned_by": "customer"})
    assert r.status_code in (200, 201), r.text
    return r.json()["project_id"]


def roomy_kitchen(svc):
    from tests.integration.test_spaces_builtin import rect

    return svc.create_project_from_plan(b"\x89PNG\r\n\x1a\n", "roomy.png",
                                        reader=lambda *_: rect(7000, 5500, []))["project_id"]


def onboard(c, pid, **kw):
    body = {"people": "2인", "planned": [{"category": "dishwasher"}], "owned": [{"category": "refrigerator"}],
            "spaces": {"kitchen": {"on": True}, "living": {"on": True}}, **kw}
    r = c.put(f"/api/projects/{pid}/home/profile", json=body)
    assert r.status_code == 200, r.text


@pytest.fixture(scope="module")
def home(c):
    pid = new(c)
    onboard(c, pid)
    return pid


def ask(c, pid, text):
    r = c.post(f"/api/projects/{pid}/assist", json={"prompt": text})
    assert r.status_code == 200, r.text
    return r.json()


def part(plan, space):
    return next(x for x in plan["parts"] if x["space"] == space)


def project(c, pid):
    return c.get(f"/api/projects/{pid}").json()


def test_goal_sentence_gives_kitchen_and_living_plans(c, home):
    out = ask(c, home, GOAL)
    assert out["type"] == "design"
    assert "모델명" not in out["message"]
    d = out["design"]
    assert d["request"]["spaces"] == ["kitchen", "living"]
    assert d["request"]["budget_krw"] == 5_000_000
    assert 2 <= len(d["plans"]) <= 3
    for pl in d["plans"]:
        assert {x["space"] for x in pl["parts"]} == {"kitchen", "living"}
        assert len(pl["points"]) == 3          # 안마다 반영한 점 3개
        assert isinstance(pl["left_out"], list)  # 넣지 못한 것과 까닭
        assert pl["reference"]["id"] and pl["reference"]["image"]
        k = part(pl, "kitchen")
        cats = [a["category"] for a in k["apps"]]
        assert "dishwasher" in cats            # 온보딩에서 살 가전
        assert "refrigerator" not in cats      # 가진 냉장고는 새 후보도 가격도 아니다
        assert pl["price"]["total_krw"] == sum(a["price_krw"] or 0 for a in k["apps"])
    assert "2인" in d["known"]["text"]          # 온보딩 답을 다시 묻지 않고 '이렇게 알고 있어요'


def test_europe_expands_to_three_substyles_each_with_its_own_photo(c, home):
    a = ask(c, home, EUROPE)["design"]
    assert [p["style"] for p in a["plans"]] == ["french_classic", "nordic", "mediterranean"]
    assert len({p["reference"]["id"] for p in a["plans"]}) == 3
    assert all(p["reference"]["image"] for p in a["plans"])
    assert {x["space"] for p in a["plans"] for x in p["parts"]} == {"kitchen", "living"}  # 공간을 말하지 않으면 주방+거실
    b = ask(c, home, EUROPE)["design"]           # 같은 말 두 번 → 같은 해석
    assert a["interpretation"] == b["interpretation"]
    assert [p["plan_id"] for p in a["plans"]] == [p["plan_id"] for p in b["plans"]]


def test_small_home_gets_no_island_and_an_evidence_line(c, home):
    d = ask(c, home, EUROPE)["design"]
    assert d["basis"]["pyeong"] <= 15
    assert "기준으로" in d["basis"]["line"] and "바닥 면적으로 추정" in d["basis"]["line"]
    for pl in d["plans"]:
        assert part(pl, "kitchen")["layout"] in ("straight", "galley")


def test_people_count_changes_the_plan(c):
    one, four = new(c), new(c)
    onboard(c, one, people="1인", owned=[], planned=[{"category": "refrigerator"}, {"category": "dishwasher"}])
    onboard(c, four, people="4인 이상", owned=[], planned=[{"category": "refrigerator"}, {"category": "dishwasher"}])
    a, b = ask(c, one, EUROPE)["design"], ask(c, four, EUROPE)["design"]
    assert a["plans"][0]["dining_seats"] == 2 and b["plans"][0]["dining_seats"] == 4
    assert "1인" in a["basis"]["line"] and "4인" in b["basis"]["line"]


def test_preview_saves_nothing_and_apply_undoes_in_one_step(c):
    pid = new(c)
    onboard(c, pid)
    pl = ask(c, pid, GOAL)["design"]["plans"][0]
    before = project(c, pid)["scene_state"]
    r = c.post(f"/api/projects/{pid}/design/plans/{pl['plan_id']}/preview")
    assert r.status_code == 200, r.text
    pv = r.json()
    assert pv["preview"] is True
    rooms = {run.get("room") for run in pv["scene_state"]["cab_runs"]}
    assert "living" in rooms and len(pv["scene_state"]["cab_runs"]) >= 2
    assert set(pv["scene_state"]["finish_ids"]) == {"wall", "floor"}
    assert project(c, pid)["scene_state"]["placements"] == before["placements"]  # 미리 보기는 저장하지 않는다
    r = c.post(f"/api/projects/{pid}/design/plans/{pl['plan_id']}/apply", json={})
    assert r.status_code == 200, r.text
    after = project(c, pid)
    assert {run.get("room") for run in after["scene_state"]["cab_runs"]} >= {"living"}
    assert after["scene_state"]["finish_ids"]["wall"]["id"] == pl["finishes"]["wall"]["id"]
    assert after["style"]["reference_id"] == pl["reference"]["id"]  # 하우니에서 고른 스타일을 패널도 쓴다
    assert after["style"]["style"] == pl["style"]
    r = c.post(f"/api/projects/{pid}/assembly/undo")
    assert r.status_code == 200, r.text
    back = project(c, pid)["scene_state"]
    assert back["placements"] == before["placements"]
    assert back.get("cab_runs") == before.get("cab_runs")
    assert back.get("finish_ids") == before.get("finish_ids")
    assert back.get("hidden_objects") == before.get("hidden_objects")


def test_undo_returns_style_and_applied_plan_and_keeps_what_you_hid_after(c, svc):
    """적용을 되돌리면 집 스타일·'적용한 안' 표시도 돌아간다. 적용 뒤 따로 치운 가구는 다시 나오지 않는다."""
    pid = new(c)
    onboard(c, pid)
    pl = ask(c, pid, GOAL)["design"]["plans"][0]
    before = project(c, pid)
    r = c.post(f"/api/projects/{pid}/design/plans/{pl['plan_id']}/apply", json={})
    assert r.status_code == 200, r.text
    applied = project(c, pid)
    cleared = set(applied["scene_state"].get("hidden_objects") or []) - set(before["scene_state"].get("hidden_objects") or [])
    assert cleared, "샘플 집의 주방 가구를 철거(숨김)하고 놓는다"
    other = next(o.object_id for o in svc.get_room(pid).objects if o.object_id not in cleared)
    r = c.put(f"/api/projects/{pid}/objects/{other}/hidden", json={"hidden": True})
    assert r.status_code == 200, r.text

    r = c.post(f"/api/projects/{pid}/assembly/undo")
    assert r.status_code == 200, r.text
    back = project(c, pid)
    assert back["style"] == before["style"]                                   # 하우니가 바꾼 집 스타일도 돌아간다
    assert not (back["scene_state"].get("hauni_design") or {}).get("applied")  # 적용한 안이 없으니 '지금 것 고치기'가 아니다
    hidden = set(back["scene_state"].get("hidden_objects") or [])
    assert other in hidden                                                     # 적용 뒤 따로 치운 가구는 그대로
    assert not hidden & cleared                                                # 적용이 철거한 가구만 다시 보인다

    r = c.post(f"/api/projects/{pid}/assembly/redo")
    assert r.status_code == 200, r.text
    again = project(c, pid)
    assert again["style"] == applied["style"]
    assert again["scene_state"]["hauni_design"]["applied"] == pl["plan_id"]
    assert set(again["scene_state"]["hidden_objects"]) >= cleared | {other}


def test_applying_over_cabinets_you_placed_asks_first(c):
    pid = new(c)
    onboard(c, pid)
    pl = ask(c, pid, GOAL)["design"]["plans"][0]
    wall = part(pl, "kitchen")["wall_id"]
    rows = [{"preset": "base_door"}] * 3
    r = c.post(f"/api/projects/{pid}/runs", json={"wall_id": wall, "rows": {"base": rows, "wall": []},
                                                    "start_mm": {"base": 0, "wall": 0}})
    assert r.status_code == 200, r.text
    r = c.post(f"/api/projects/{pid}/design/plans/{pl['plan_id']}/apply", json={})
    assert r.status_code == 409, r.text
    assert "직접 놓은 장 3개" in r.json()["detail"]
    r = c.post(f"/api/projects/{pid}/design/plans/{pl['plan_id']}/apply", json={"confirm": True})
    assert r.status_code == 200, r.text


def test_style_chosen_in_the_panel_is_what_hauni_uses(c):
    pid = new(c)
    onboard(c, pid)
    r = c.put(f"/api/projects/{pid}/design/style", json={"style": "nordic"})
    assert r.status_code == 200, r.text
    assert project(c, pid)["style"]["label"] == "북유럽"
    d = ask(c, pid, "주방이랑 거실 꾸며 줘")["design"]   # 스타일 말이 없으면 패널에서 고른 스타일로
    assert d["interpretation"]["axes"] == ["nordic"]


def test_photo_picked_in_the_panel_sets_the_shared_style(c):
    # 패널에서 사진만 고르면 그 사진 첫 스타일이 집 스타일이 된다: 패널 머리 '스타일: … [바꾸기]'와 하우니가 같은 것을 쓴다
    pid = new(c)
    onboard(c, pid)
    r = c.put(f"/api/projects/{pid}/design/style", json={"reference_id": "ref_k03_charcoal_wood"})
    assert r.status_code == 200, r.text
    st = project(c, pid)["style"]
    assert (st["style"], st["reference_id"], st["label"]) == ("dark", "ref_k03_charcoal_wood", r.json()["style"]["label"])
    assert c.put(f"/api/projects/{pid}/design/style", json={}).status_code == 422          # 둘 다 없으면 받지 않는다
    assert c.put(f"/api/projects/{pid}/design/style", json={"reference_id": "nope"}).status_code == 422


def test_owned_outside_kitchen_slots_is_known_and_notes_are_not_left_out(c, svc):
    """가진 정수기도 '쓰시던 걸 그대로'로 확인하고, 4인 가구는 기본 가전에 식기세척기가 들어간다.
    '넣지 못한 것'에는 실제로 빠진 것만 (가정·안내는 notes) — 브라우저 점검에서 찾은 것"""
    pid = roomy_kitchen(svc)
    onboard(c, pid, people="4인 이상", planned=[], owned=[{"category": "water_purifier"}])
    d = ask(c, pid, GOAL)["design"]
    assert "정수기는 쓰시던 걸 그대로" in d["known"]["text"]
    for pl in d["plans"]:
        cats = [a["category"] for a in part(pl, "kitchen")["apps"]]
        assert "dishwasher" in cats and "water_purifier" not in cats
        assert not any("골랐어요" in x or "참고 사진" in x for x in pl["left_out"]), pl["left_out"]
        assert any("살 주방 가전을 몰라" in x for x in pl["notes"])


def test_changing_only_owned_appliances_makes_new_plans(c):
    """같은 말이라도 가진 가전이 바뀌면 저장해 둔 안을 다시 쓰지 않는다 (owned는 profile 밖에 있다 — 브라우저 점검에서 찾은 것)"""
    pid = new(c)
    onboard(c, pid, people="4인 이상", planned=[], owned=[])
    a = ask(c, pid, GOAL)["design"]
    assert "정수기" not in a["known"]["text"]
    onboard(c, pid, people="4인 이상", planned=[], owned=[{"category": "water_purifier"}])
    b = ask(c, pid, GOAL)["design"]
    assert "정수기는 쓰시던 걸 그대로" in b["known"]["text"]


def test_saved_plans_are_rebuilt_when_the_design_code_changes(c, monkeypatch):
    """배포로 설계안 모양이 바뀌면(DESIGN_V) 예전 코드가 저장한 안을 돌려주지 않는다 (브라우저 점검에서 notes 없는 옛 안이 나왔다)"""
    import core.service_design as sd
    pid = new(c)
    onboard(c, pid)
    ask(c, pid, GOAL)
    calls = []
    build = sd.DesignMixin._design_build
    monkeypatch.setattr(sd.DesignMixin, "_design_build", lambda self, *a: calls.append(1) or build(self, *a))
    ask(c, pid, GOAL)
    assert calls == []                          # 같은 집·같은 말 → 저장한 안
    monkeypatch.setattr(sd, "DESIGN_V", sd.DESIGN_V + 1)
    ask(c, pid, GOAL)
    assert calls == [1]


FRIDGE = "G646GBB341"


def test_a_fridge_you_placed_goes_into_the_plan_instead_of_a_second_one(c, svc):
    """편집기에서 직접 놓은 냉장고와 같은 모델이 설계안에 들어가면 하나 더 만들지 않고 그 냉장고를 장 안으로 옮긴다.
    배포 사이트에서 같은 냉장고가 두 대가 되어 설계안 카드 2,680,000원이 장바구니 5,360,000원이 됐다."""
    pid = roomy_kitchen(svc)
    onboard(c, pid, area_m2=84, planned=[{"category": "refrigerator", "sku": FRIDGE}, {"category": "dishwasher"}], owned=[])
    r = c.post(f"/api/projects/{pid}/auto-place", json={"sku": FRIDGE})
    assert r.status_code == 200, r.text
    mine = next(x for x in project(c, pid)["scene_state"]["placements"] if x["sku"] == FRIDGE)
    pl = ask(c, pid, GOAL)["design"]["plans"][0]
    assert FRIDGE in [a["sku"] for a in part(pl, "kitchen")["apps"]]

    pv = c.post(f"/api/projects/{pid}/design/plans/{pl['plan_id']}/preview").json()
    assert [x["placement_id"] for x in pv["scene_state"]["placements"] if x["sku"] == FRIDGE] == [mine["placement_id"]]
    r = c.post(f"/api/projects/{pid}/design/plans/{pl['plan_id']}/apply", json={})
    assert r.status_code == 200, r.text
    after = project(c, pid)["scene_state"]["placements"]
    fr = [x for x in after if x["sku"] == FRIDGE]
    assert [x["placement_id"] for x in fr] == [mine["placement_id"]]  # 두 대가 되지 않는다
    cab = next(x for x in after if x["placement_id"] == fr[0].get("in_cab"))  # 설계안의 냉장고장 안으로 들어갔다
    assert cab["cab"]["kind"].startswith("fridge") or "fridge" in cab["sku"]
    assert fr[0]["cab_made"] is False  # 원래 놓은 가전이라 장을 지워도 남는다
    assert fr[0]["center_xz"] != mine["center_xz"]

    r = c.post(f"/api/projects/{pid}/assembly/undo")
    assert r.status_code == 200, r.text
    back = next(x for x in project(c, pid)["scene_state"]["placements"] if x["sku"] == FRIDGE)
    assert back["center_xz"] == mine["center_xz"] and not back.get("in_cab")  # 되돌리면 원래 자리로
