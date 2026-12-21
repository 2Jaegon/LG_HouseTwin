"""범위 → 벽 → 가전 여러 개 → 배치안 → 적용 (벽면 맞춤가구 흐름, docs/builtin-layout/PROGRESS.md 2026-12-03).

- 주방 전체: 고른 벽을 꼭 쓰고, 같은 주방(그린 주방 영역, 없으면 이어진 벽)의 다른 벽도 쓴다.
- 벽 한 면: 고른 벽만. 다른 벽의 장·물건은 적용 전후 그대로. 싱크대를 억지로 넣지 않는다.
- 고른 가전은 모든 배치안에 다 들어간다. 못 넣으면 어느 모델이 왜 안 되는지 알려 주고, 일부만 넣은 안은 따로 둔다.
- 식기세척기·인덕션 두 번째 모델은 목록에 남기되 '한 주방에 1대만'으로 배치하지 않는다.
- 다른 벽에 이미 장이 있으면 그 벽을 안 쓰는 안과 바꾸는 안을 둘 다 보여 준다 (바꾸는 안은 무엇을 바꾸는지 적는다).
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

FRIDGE, KIMCHI, DW, DW2, COOK = "G646GBB341", "Z330MEEF11", "DUB61TBE", "DUE1BGLE", "BEI3HRBLE"


@pytest.fixture
def env(tmp_path):
    svc = Service(storage=tmp_path / "st")
    main.app.dependency_overrides[main.get_service] = lambda: svc
    c = TestClient(main.app)

    def home(name):
        return svc.create_project_from_plan(b"\x89PNG\r\n\x1a\n", f"{name}.png", name=name, reader=lambda *a, plan=SPACES[name]: plan)["project_id"]
    yield c, home
    main.app.dependency_overrides.clear()


def plans(c, pid, scope, wall, skus):
    r = c.post(f"/api/projects/{pid}/assembly/plans", json={"scope": scope, "wall_id": wall, "skus": skus})
    assert r.status_code == 200, r.text
    return r.json()


def skus_of(apps):
    return sorted([f["sku"] for f in apps.get("fridges") or []] + [apps[k]["sku"] for k in ("dishwasher", "cooktop") if apps.get(k)])


def apply(c, pid, cand):
    r = c.post(f"/api/projects/{pid}/assembly/candidates/apply", json={"spec": cand["spec"], "apps": cand["apps"]})
    assert r.status_code == 200, r.text
    return r.json()


def by_wall(c, pid):
    ss = c.get(f"/api/projects/{pid}").json()["scene_state"]
    return {r["wall_id"]: r for r in ss.get("cab_runs") or []}, ss


def test_kitchen_scope_uses_every_picked_sku_and_the_picked_wall(env):
    c, home = env
    pid = home("mid")
    r = plans(c, pid, "kitchen", "w1", [FRIDGE, DW, COOK])
    assert r["candidates"], r
    for cand in r["candidates"]:
        assert skus_of(cand["apps"]) == sorted([FRIDGE, DW, COOK])  # 고른 세 모델이 다 들어간다
        assert "w1" in [w["wall_id"] for w in cand["walls"]]  # 고른 벽이 시작점
        assert not cand["unplaced"]
    assert {len(x["walls"]) for x in r["candidates"]} - {1}, "주방 전체에서는 다른 벽도 쓰는 안이 있어야 한다"


def test_wall_scope_stays_on_the_wall_and_keeps_other_walls(env):
    c, home = env
    pid = home("mid")
    first = plans(c, pid, "wall", "w3", [FRIDGE])  # 다른 벽에 먼저 냉장고장을 만들어 둔다
    apply(c, pid, first["candidates"][0])
    before, _ = by_wall(c, pid)

    r = plans(c, pid, "wall", "w1", [FRIDGE, DW, COOK])
    assert r["candidates"], r
    for cand in r["candidates"]:
        assert [w["wall_id"] for w in cand["walls"]] == ["w1"]
        assert all("sink" not in w["roles"] for w in cand["walls"])  # 이 벽에 싱크대를 억지로 넣지 않는다
        assert skus_of(cand["apps"]) == sorted([FRIDGE, DW, COOK])
    pv = c.post(f"/api/projects/{pid}/assembly/candidates/preview", json={"spec": r["candidates"][0]["spec"], "apps": r["candidates"][0]["apps"]}).json()
    assert pv["ok"]
    assert by_wall(c, pid)[0] == before  # 미리보기는 저장하지 않는다
    apply(c, pid, r["candidates"][0])
    after, ss = by_wall(c, pid)
    assert after["w3"] == before["w3"]  # 고르지 않은 벽의 세트는 그대로
    assert ss["kitchen"]["scope"] == "wall"
    got = {a["sku"] for run in ss["kitchen_assembly"]["runs"] if run["wall_id"] == "w1"
           for a in ([*run["apps"]["fridges"], run["apps"]["dishwasher"], run["apps"]["cooktop"]]) if a}
    assert got == {FRIDGE, DW, COOK}  # 저장된 설계안에도 세 모델 그대로
    st = c.get(f"/api/projects/{pid}/runs/{after['w1']['run_id']}").json()
    assert not any(i["id"] == "sink" for i in st["required"]["missing"])  # 벽 한 면에서는 '필수 싱크대'를 묻지 않는다


def test_wall_too_short_names_the_model_and_does_not_move_it(env):
    c, home = env
    pid = home("tiny")
    r = plans(c, pid, "wall", "w2", [FRIDGE, KIMCHI, DW, COOK])  # 1.8 m 벽에 넷은 안 들어간다
    assert r["candidates"] == []
    assert r["note"]
    for cand in r["partial"]:
        assert [w["wall_id"] for w in cand["walls"]] == ["w2"]  # 다른 벽으로 몰래 옮기지 않는다
        assert cand["unplaced"] and all(u["sku"] and u["why"] for u in cand["unplaced"])
        placed = set(skus_of(cand["apps"]))
        assert placed | {u["sku"] for u in cand["unplaced"]} == {FRIDGE, KIMCHI, DW, COOK}  # 빠진 것은 빠졌다고 적는다


def test_second_dishwasher_is_listed_not_placed(env):
    c, home = env
    pid = home("mid")
    r = plans(c, pid, "kitchen", "w1", [FRIDGE, DW, DW2, COOK])
    assert [x["sku"] for x in r["not_placed"]] == [DW2]
    assert "1대" in r["not_placed"][0]["why"]
    assert all(skus_of(x["apps"]) == sorted([FRIDGE, DW, COOK]) for x in r["candidates"])


def test_kitchen_zone_limits_walls(env):
    c, home = env
    pid = home("mid")
    # 주방 영역: 아래 벽(w1)과 오른쪽 벽(w2)에만 닿는 모서리 쪽
    z = c.post(f"/api/projects/{pid}/zones", json={"purpose": "kitchen", "polygon_m": [[1.0, 0.0], [3.8, 0.0], [3.8, 2.0], [1.0, 2.0]]})
    assert z.status_code in (200, 201), z.text
    r = plans(c, pid, "kitchen", "w1", [FRIDGE, DW, COOK])
    assert set(r["walls_allowed"]) == {"w1", "w2"}
    assert r["candidates"]
    assert all({w["wall_id"] for w in x["walls"]} <= {"w1", "w2"} for x in r["candidates"])


def test_existing_run_on_other_wall_gives_keep_and_replace_options(env):
    c, home = env
    pid = home("mid")
    # 마주 보는 벽(w3)의 기존 세트: 그 벽을 안 쓰는 안과 바꾸는 안이 둘 다 나온다
    apply(c, pid, plans(c, pid, "wall", "w3", [FRIDGE])["candidates"][0])
    r = plans(c, pid, "kitchen", "w1", [DW, COOK])
    keeps = [x for x in r["candidates"] if not x["replaces"]]
    repl = [x for x in r["candidates"] if x["replaces"]]
    assert keeps and repl, [(x["layout"], [w["wall_id"] for w in x["walls"]], x["replaces"]) for x in r["candidates"]]
    assert all("w3" not in [w["wall_id"] for w in x["walls"]] for x in keeps)
    assert all(x["replaces"][0]["wall_id"] == "w3" and x["replaces"][0]["label"] for x in repl)
    before, _ = by_wall(c, pid)
    apply(c, pid, keeps[0])
    after, _ = by_wall(c, pid)
    assert after["w3"] == before["w3"]  # 안 쓰는 안을 적용하면 기존 벽 세트는 그대로


def test_keep_plan_does_not_block_the_tall_cabinet_in_the_corner(env, monkeypatch):
    """순위와 무관하게 실제 코너에 기존 장을 두고, 유지안이 손잡이 외곽까지 피하는지 검사한다."""
    from recommender.collide import body, penetration, EPS_M
    c, home = env
    monkeypatch.setitem(SPACES, "with_kept_corner", _mod.rect(5500, 3800, []))
    pid = home("with_kept_corner")
    corner = next(x for x in plans(c, pid, "wall", "w2", [FRIDGE])["candidates"]
                  if x["spec"]["walls"][0]["tall_side"] == "l")
    apply(c, pid, corner)
    before, state = by_wall(c, pid)
    old_app = next(p for p in state["placements"] if p["sku"] == FRIDGE)
    old_host = next(p for p in state["placements"] if p["placement_id"] == old_app["in_cab"])
    assert old_app["center_xz"][1] < 1, "첫 추천 순서가 바뀌어도 실제 아래 코너에 두어야 한다"
    assert old_host["env_m"]["front"] >= .03, "냉장고장 손잡이 30 mm도 검사한다"
    old_ids = {p["placement_id"] for p in state["placements"]}
    r = plans(c, pid, "kitchen", "w1", [DW, COOK])
    assert r["candidates"] and any(x["replaces"] and x["replaces"][0]["wall_id"] == "w2" for x in r["candidates"])
    keeps = [x for x in r["candidates"] if not x["replaces"]]
    assert keeps, "실제 코너를 피해 끝내는 유효 유지안도 검토한다"
    for cand in keeps:
        pv = c.post(f"/api/projects/{pid}/assembly/candidates/preview", json={"spec": cand["spec"], "apps": cand["apps"]}).json()
        assert pv["ok"], pv
        ps = pv["scene_state"]["placements"]
        kept_app = next(p for p in ps if p["placement_id"] == old_app["placement_id"])
        kept_host = next(p for p in ps if p["placement_id"] == old_host["placement_id"])
        for key in ("sku", "center_xz", "size_m", "yaw_rad", "in_cab"):
            assert kept_app.get(key) == old_app.get(key)
        for p in ps:
            if p["placement_id"] not in old_ids and not p.get("in_cab"):
                assert penetration(body(kept_host), body(p))[0] <= EPS_M, (cand["layout"], p)
        assert kept_app["verdict"] != "no_fit" and kept_host["verdict"] != "no_fit"
    saved = apply(c, pid, keeps[0])
    assert saved["assembly_result"]["ok"]
    assert by_wall(c, pid)[0]["w2"] == before["w2"]


def test_empty_template_search_still_tries_the_selected_wall(env, monkeypatch):
    c, home = env
    pid = home("wide")
    svc = main.app.dependency_overrides[main.get_service]()
    monkeypatch.setattr(svc, "_layout_specs", lambda *args, **kwargs: [])
    r = plans(c, pid, "kitchen", "w1", [FRIDGE])
    assert r["candidates"], r
    assert all(x["walls"][0]["wall_id"] == "w1" for x in r["candidates"])


def test_impossible_single_appliance_gets_an_explicit_adjustment_without_saving(env, monkeypatch):
    c, home = env
    room = _mod.rect(2800, 1800, [])
    room.walls[0] = _mod.PlanWall(x1=0, y1=0, x2=500, y2=0, exterior=True)
    # A genuine gap keeps this 500 mm wall separate; a source-only seam now joins.
    room.walls.insert(1, _mod.PlanWall(x1=650, y1=0, x2=2800, y2=0, exterior=True))
    monkeypatch.setitem(SPACES, "closet", room)
    pid = home("closet")
    before = c.get(f"/api/projects/{pid}").json()["scene_state"]
    r = plans(c, pid, "wall", "w1", [FRIDGE])
    assert not r["candidates"] and not r["partial"]
    assert r["adjustments"]
    draft = r["adjustments"][0]
    assert draft["requested_skus"] == [FRIDGE]
    assert draft["blocking"] and draft["actions"]
    assert draft["can_apply"] is False and draft["can_preview"] is False
    assert draft["spec"] is None
    assert c.get(f"/api/projects/{pid}").json()["scene_state"] == before


def test_short_source_segments_form_one_usable_wall_face(env, monkeypatch):
    c, home = env
    room = _mod.rect(2800, 2400, [])
    room.walls[0] = _mod.PlanWall(x1=0, y1=0, x2=500, y2=0, exterior=True)
    room.walls.insert(1, _mod.PlanWall(x1=500, y1=0, x2=2800, y2=0, exterior=True))
    monkeypatch.setitem(SPACES, "split", room)
    pid = home("split")
    before = c.get(f"/api/projects/{pid}").json()["scene_state"]
    result = plans(c, pid, "wall", "w2", [FRIDGE])
    assert result["wall_id"] == "w1"
    assert result["candidates"], result
    assert all(p["walls"][0]["wall_id"] == "w1" for p in result["candidates"])
    assert c.get(f"/api/projects/{pid}").json()["scene_state"] == before


def test_unknown_product_is_retained_in_the_adjustment(env):
    c, home = env
    pid = home("mid")
    r = plans(c, pid, "wall", "w1", ["NOT-A-CATALOG-SKU"])
    assert not r["candidates"] and not r["partial"]
    assert r["not_placed"][0]["sku"] == "NOT-A-CATALOG-SKU"
    assert r["adjustments"][0]["requested_skus"] == ["NOT-A-CATALOG-SKU"]


def test_slanted_kitchen_keeps_all_appliances_inside_when_the_wall_ends_narrow(env, monkeypatch):
    c, home = env
    monkeypatch.setitem(SPACES, "slanted", _mod.rect(6600, 5500, []))
    pid = home("slanted")
    area = [[0.6, 0], [6, 0], [5.7, 5], [0.9, 5]]
    zone = c.post(f"/api/projects/{pid}/zones", json={"purpose": "kitchen", "polygon_m": area}).json()
    skus = [FRIDGE, DW, COOK]
    payload = {"scope": "kitchen", "zone_id": zone["zone_id"], "walls": ["w1"], "skus": skus,
               "island_shapes": [], "island_functions": [], "dining_mode": "separate", "dining_seats": 4}
    result = c.post(f"/api/projects/{pid}/assembly/plans", json=payload).json()
    assert result["candidates"], result.get("excluded")
    candidate = result["candidates"][0]
    assert candidate["dining_reservation"]["seats"] == 4
    assert candidate["can_apply"] and skus_of(candidate["apps"]) == sorted(skus)
    assert [w["wall_id"] for w in candidate["walls"]] == ["w1"]
    body = {"spec": candidate["spec"], "apps": candidate["apps"]}
    assert c.post(f"/api/projects/{pid}/assembly/candidates/preview", json=body).json()["ok"]
    assert apply(c, pid, candidate)["assembly_result"]["ok"]


def test_search_budget_counts_real_trials_and_always_returns_a_result(env, monkeypatch):
    c, home = env
    pid = home("wide")
    svc = main.app.dependency_overrides[main.get_service]()
    original, calls = svc._plan_try, []
    def counted(*args):
        calls.append(1)
        return original(*args)
    monkeypatch.setattr(svc, "_plan_try", counted)
    monkeypatch.setattr("core.service_plans.MAX_PLAN_ATTEMPTS", 2)
    r = plans(c, pid, "kitchen", "w1", [FRIDGE, DW, COOK])
    assert r["attempts"] == len(calls) <= 2
    assert r["search_limited"] is True
    assert r["candidates"] or r["partial"] or r["work_plans"] or r["adjustments"]


def test_galley_recovery_swaps_walls_and_keeps_washing_pair():
    from core.service_plans import PlanMixin
    walls = [{"wall_id": "w1", "roles": ["tall", "sink", "dishwasher"]},
             {"wall_id": "w3", "roles": ["cooktop"], "lead": True}]
    spec = {"layout": "galley", "walls": walls}
    swapped, = PlanMixin._recovery_specs([(spec, "공간 부족")], [])
    assert swapped["walls"] == [{**walls[0], "wall_id": "w3"}, {**walls[1], "wall_id": "w1"}]
    assert walls[0]["wall_id"] == "w1"
