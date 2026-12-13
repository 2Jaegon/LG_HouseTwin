"""배치안 엔진 개편 (docs/hauni-flow/LAYOUT_PLAN.md 1~4단계): POST /assembly/plans.

- 고른 조건(공사 범위·우선)이 결과에 반영된다.
- 처음에 보이는 것은 최대 3개이고 역할 이름이 붙는다. 나머지는 지우지 않고 뒤에 둔다.
- 설계에 넣지 않고 그 자리에 둔 냉장고도 동선의 작업 지점이다.
- 식기세척기를 싱크 반대쪽에 둔 안, 김치냉장고를 다른 벽으로 나눈 안이 후보에 있다.
- 안마다 계산값(사실)과 바뀌는 것 네 가지를 적고, 안이 없으면 함께 만족할 수 없는 조건을 알려 준다.
"""
import importlib.util
from pathlib import Path

import pytest
from api import main
from core.service import Service
from fastapi.testclient import TestClient

_spec = importlib.util.spec_from_file_location("layout_eval", Path(__file__).parents[2] / "scripts" / "layout_eval.py")
ev = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ev)
F, K, DW, COOK = ev.F, ev.K, ev.DW, ev.COOK


@pytest.fixture(scope="module")
def env(tmp_path_factory):
    svc = Service(storage=tmp_path_factory.mktemp("st") / "st")
    main.app.dependency_overrides[main.get_service] = lambda: svc
    c = TestClient(main.app)
    plans, cache = ev.homes(), {}

    def home(name, setup=None):
        pid = svc.create_project_from_plan(b"\x89PNG\r\n\x1a\n", f"{name}.png", name=name, reader=lambda *a, plan=plans[name]: plan)["project_id"]
        if setup:
            setup(c, pid)
        room = c.get(f"/api/projects/{pid}/room").json()
        xs = [v for w in room["walls"] for v in (w["start"][0], w["end"][0])]
        zs = [v for w in room["walls"] for v in (w["start"][1], w["end"][1])]
        zone = c.post(f"/api/projects/{pid}/zones", json={"purpose": "kitchen", "polygon_m": [
            [min(xs), min(zs)], [max(xs), min(zs)], [max(xs), max(zs)], [min(xs), max(zs)]]}).json()
        return pid, zone["zone_id"]

    def plans_of(name, skus, setup=None, **more):
        """같은 집·같은 요청은 한 번만 계산한다 (읽기만 하는 요청)."""
        key = (name, tuple(skus), getattr(setup, "__name__", None), tuple(sorted(more.items())))
        if key not in cache:
            pid, zid = home(name, setup)
            r = c.post(f"/api/projects/{pid}/assembly/plans", json={"scope": "kitchen", "zone_id": zid, "skus": skus, "reuse_ids": [], **more})
            assert r.status_code == 200, r.text
            cache[key] = (pid, r.json())
        return cache[key]
    yield c, home, plans_of
    main.app.dependency_overrides.clear()


def top(r):
    return r["candidates"][:r["top_count"]]


def base_order(c, wall_id):
    w = next(w for w in c["walls"] if w["wall_id"] == wall_id)
    return [m["role"] for m in w["modules"] if m["tier"] == "base" and m["role"] in ("tall", "sink", "dishwasher", "cooktop")]


def test_first_shown_are_at_most_three_named_and_different(env):
    _, _, plans_of = env
    _, r = plans_of("mid", [F, DW, COOK])
    t = top(r)
    assert 1 <= len(t) <= 3 < len(r["candidates"])
    assert t[0]["pick"]["role"] == "main" and t[0]["pick"]["role_ko"] == "주 추천"
    assert all(c["pick"]["why"] for c in t) and all(c.get("pick") is None for c in r["candidates"][len(t):])
    assert len({ev.arrangement(c) for c in t}) == len(t)


def test_every_plan_lists_facts_and_what_changes(env):
    _, _, plans_of = env
    _, r = plans_of("mid", [F, DW, COOK])
    for c in r["candidates"]:
        f = c["facts"]
        assert {"walk_m", "prep_mm", "storage_l", "narrow", "unreachable", "checks", "work"} <= set(f)
        assert all(isinstance(v["text"], str) and v["text"] for v in f.values())
        assert set(c["changes"]) >= {"moved", "new", "furniture", "utilities"}
    first = r["candidates"][0]
    assert len(first["changes"]["new"]) == 3 and not first["changes"]["moved"]  # 고른 가전 3대 모두 새로 사는 것
    assert first["changes"]["furniture"]


def test_priority_and_construction_are_read_and_change_the_order(env):
    _, _, plans_of = env
    _, flow = plans_of("mid", [F, DW, COOK], priority="flow")
    _, storage = plans_of("mid", [F, DW, COOK], priority="storage")
    assert flow["conditions"]["priority"] == "flow" and storage["conditions"]["priority"] == "storage"
    a, b = flow["candidates"][0], storage["candidates"][0]
    assert a["facts"]["walk_m"]["value"] <= b["facts"]["walk_m"]["value"]
    assert b["facts"]["storage_l"]["value"] >= a["facts"]["storage_l"]["value"]
    assert [c["id"] for c in flow["candidates"]] != [c["id"] for c in storage["candidates"]]


def test_unknown_condition_values_are_rejected(env):
    c, home, _ = env
    pid, zid = home("tiny")
    for bad in ({"priority": "pretty"}, {"construction": "everything"}):
        assert c.post(f"/api/projects/{pid}/assembly/plans", json={"scope": "kitchen", "zone_id": zid, "skus": [DW], **bad}).status_code == 422


def test_fridge_left_in_place_is_a_work_point(env):
    _, _, plans_of = env
    _, r = plans_of("mid", [DW, COOK], ev.keep_fridge)
    mv = r["candidates"][0]["assessment"]["movement"]
    assert "fridge" in mv["work_points"]
    assert any(x["role"] == "fridge" and x["source"] == "placement" for x in mv["fixed_points"])
    assert any(route["label"].startswith("fridge →") for route in mv["work_routes"])


def test_keeping_utilities_folds_work_plans_and_review_brings_them_back(env):
    _, _, plans_of = env
    _, keep = plans_of("mid", [DW], ev.pins_on_w1, construction="keep")
    _, review = plans_of("mid", [DW], ev.pins_on_w1, construction="utilities")
    is_work = lambda c: any(n.startswith("별도 공사 검토안") for n in c["notes"])  # noqa: E731
    assert keep["candidates"] and not any(is_work(c) for c in keep["candidates"]) and keep["work_plans"]
    assert any(is_work(c) for c in review["candidates"]) and not review["work_plans"]
    worked = next(c for c in review["candidates"] if is_work(c))
    assert worked["changes"]["utilities"] and worked["facts"]["work"]["value"]
    assert all(not c["changes"]["utilities"] for c in top(keep))


def test_dishwasher_is_tried_on_both_sides_of_the_sink(env):
    c, _, plans_of = env
    pid, r = plans_of("mid", [F, DW, COOK])
    flipped = [x for x in r["candidates"] if any(w.get("dw_first") for w in x["spec"]["walls"])]
    assert flipped
    x = flipped[0]
    wall = next(w for w in x["spec"]["walls"] if w.get("dw_first"))
    order = base_order(x, wall["wall_id"])
    if wall.get("tall_side") == "r":
        order.reverse()
    assert order.index("dishwasher") < order.index("sink")  # 키큰장 쪽에서 볼 때 식세기가 싱크보다 먼저
    pv = c.post(f"/api/projects/{pid}/assembly/candidates/preview", json={"spec": x["spec"], "apps": x["apps"]})
    assert pv.status_code == 200, pv.text
    placed = [p["sku"] for p in pv.json()["scene_state"]["placements"] if not p.get("cab") and p.get("sku")]
    assert sorted(placed) == sorted([F, DW, COOK])


def test_second_tall_appliance_can_go_to_another_wall(env):
    c, _, plans_of = env
    pid, r = plans_of("square", [F, K, DW, COOK])
    split = [x for x in r["candidates"] if x["spec"].get("storage_split")]
    assert split, r.get("note")
    x = split[0]
    talls = {w["wall_id"]: [m["sku"] for m in w["modules"] if m["role"] == "tall" and m.get("sku")] for w in x["walls"]}
    assert sorted(s for v in talls.values() for s in v) == sorted([F, K]) and sum(bool(v) for v in talls.values()) == 2
    assert "보관 구역 분리" in x["layout_ko"]
    ap = c.post(f"/api/projects/{pid}/assembly/candidates/preview", json={"spec": x["spec"], "apps": x["apps"]})
    assert ap.status_code == 200, ap.text
    placed = [p["sku"] for p in ap.json()["scene_state"]["placements"] if not p.get("cab") and p.get("sku")]
    assert sorted(placed) == sorted([F, K, DW, COOK])


def test_no_plan_names_the_conditions_that_clash(env):
    _, _, plans_of = env
    _, r = plans_of("narrow", [F, DW, COOK])
    assert not r["candidates"] and r["top_count"] == 0
    k = r["conflicts"]
    assert len(k["conditions"]) >= 2 and k["relax"] and "함께" in k["message"]
    assert any("mm" in x for x in k["conditions"])  # 모자란 길이를 숫자로
    _, ok = plans_of("mid", [F, DW, COOK])
    assert ok.get("conflicts") is None


def test_moving_an_existing_fridge_is_listed_as_moved_not_new(env):
    c, home, _ = env
    pid, zid = home("mid", ev.keep_fridge)
    mine = next(p for p in c.get(f"/api/projects/{pid}").json()["scene_state"]["placements"] if p["sku"] == F)
    r = c.post(f"/api/projects/{pid}/assembly/plans", json={"scope": "kitchen", "zone_id": zid, "skus": [F, DW], "reuse_ids": [mine["placement_id"]]})
    assert r.status_code == 200, r.text
    ch = r.json()["candidates"][0]["changes"]
    assert len(ch["moved"]) == 1 and "냉장고" in ch["moved"][0] and len(ch["new"]) == 1
