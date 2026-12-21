"""하우니 대화로 말한 가전 조건이 왼쪽 추천 패널과 같은 상태·같은 결과로 이어지는지 (API 끝에서 끝까지)."""
import importlib.util
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from api import main
from core.service import Service

_spec = importlib.util.spec_from_file_location("needs_plan_fixture", Path(__file__).with_name("test_spaces_builtin.py"))
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)


@pytest.fixture
def env(tmp_path):
    svc = Service(storage=tmp_path / "st")
    plan = _mod.rect(8000, 4500, [{"type": "door", "wall": 3, "offset_mm": 600, "width_mm": 900}])
    pid = svc.create_project_from_plan(b"\x89PNG\r\n\x1a\n", "needs.png", reader=lambda *a: plan)["project_id"]
    for z in svc.list_zones(pid):
        svc.delete_zone(pid, z["zone_id"])
    kitchen = svc.create_zone(pid, "kitchen", [[0, 0], [3.7, 0], [3.7, 4.5], [0, 4.5]], name="주방")
    main.app.dependency_overrides[main.get_service] = lambda: svc
    with TestClient(main.app) as client:
        yield svc, client, pid, kitchen
    main.app.dependency_overrides.clear()


def say(c, pid, zone, prompt, needs=None):
    design = {"area_first": True, "zone_id": zone["zone_id"], "scope": "kitchen", "appliance_mode": "recommend"}
    if needs:
        design["needs"] = needs
    r = c.post(f"/api/projects/{pid}/assist", json={"prompt": prompt, "design": design})
    assert r.status_code == 200, r.text
    return r.json()


def panel(c, pid, zone, needs):
    r = c.post(f"/api/projects/{pid}/assembly/recommendations", json={"scope": "kitchen", "zone_id": zone["zone_id"], "needs": needs})
    assert r.status_code == 200, r.text
    return r.json()


def test_chat_sets_household_and_panel_shows_same_categories_and_models_in_order(env):
    svc, c, pid, zone = env
    d = say(c, pid, zone, "네 식구고 식기세척기랑 냉장고를 살 거야")
    assert d["patch"]["people_count"] == 4
    assert d["home"]["profile"]["people_count"] == 4
    needs = d["patch"]["needs"]
    assert needs["wanted"] == ["dishwasher", "refrigerator"]
    got = panel(c, pid, zone, needs)
    assert got["planning_context"]["household"]["people_count"] == 4
    requested = [g for g in got["groups"] if g["requested"]]
    assert [g["category"] for g in requested] == ["dishwasher", "refrigerator"]
    tops = [g["skus"][0] for g in requested]
    assert [t["sku"] for t in d["picks"]] == tops
    msg = d["message"]
    assert msg.index("식기세척기:") < msg.index("냉장고:")
    assert msg.index(tops[0]) < msg.index(tops[1])
    assert not svc.get_project(pid)["scene_state"].get("kitchen_assembly", {}).get("skus")  # 모델을 설계에 넣지 않는다

    d2 = say(c, pid, zone, "냉장고는 그냥 쓰고 인덕션부터 볼래", needs)
    assert d2["patch"]["needs"]["wanted"] == ["cooktop", "dishwasher"]
    assert "people_count" not in d2["patch"]
    assert svc.get_home(pid)["profile"]["people_count"] == 4
    assert [p["category"] for p in d2["picks"]] == ["cooktop", "dishwasher"]


def test_chat_and_manual_household_give_the_same_result(env):
    svc, c, pid, zone = env
    d = say(c, pid, zone, "저희 부부랑 아이 하나예요. 인덕션이랑 식기세척기 사려고요")
    chat = panel(c, pid, zone, d["patch"]["needs"])
    assert c.put(f"/api/projects/{pid}/home/profile", json={"people_count": 3}).status_code == 200
    manual = panel(c, pid, zone, {"wanted": ["cooktop", "dishwasher"], "prefs": {"cooktop_kind": "induction"}})
    assert [r["sku"] for r in chat["recommendations"]] == [r["sku"] for r in manual["recommendations"]]


def test_ambiguous_budget_over_several_items_is_asked_only_when_results_differ(env):
    svc, c, pid, zone = env
    d = say(c, pid, zone, "냉장고랑 식기세척기 200만 원 안으로 보여줘")
    q = d.get("ask") or {}
    if q.get("key") == "budget_scope":
        assert {ch["label"] for ch in q["choices"]} == {"합쳐서 200만 원", "품목마다 200만 원"}
    d2 = say(c, pid, zone, "합쳐서 200만 원이야", d["patch"]["needs"])
    assert d2["patch"]["needs"]["budget_scope"] == "total"
    assert sum(p["price_krw"] or 0 for p in d2["picks"]) <= 2_000_000


def test_item_budget_goes_through_the_api_and_keeps_other_items(env):
    svc, c, pid, zone = env
    d = say(c, pid, zone, "인덕션이랑 식기세척기 볼래")
    d2 = say(c, pid, zone, "식기세척기는 10만 원 안에서 보여줘", d["patch"]["needs"])
    needs = d2["patch"]["needs"]
    assert needs["caps"] == {"dishwasher": 100_000} and needs["wanted"] == ["cooktop", "dishwasher"]
    got = panel(c, pid, zone, needs)
    cook, dish = [g for g in got["groups"] if g["requested"]]
    assert cook["skus"] and dish["skus"] == [] and "식기세척기 예산 10만 원" in dish["empty"]["why"]
    assert "식기세척기 예산 10만 원" in d2["message"]
def test_guided_kitchen_waits_only_for_remaining_conditions(env):
    svc, c, pid, zone = env
    url = f"/api/projects/{pid}/assist"
    draft = {"area_first": True, "guided_kitchen": True, "guide_survey": True,
             "zone_id": zone["zone_id"], "zone_purpose": "kitchen", "scope": "kitchen", "appliance_mode": "recommend"}

    def answer(prompt):
        res = c.post(url, json={"prompt": prompt, "design": draft})
        assert res.status_code == 200, res.text
        got = res.json()
        draft.update({k: v for k, v in got["patch"].items() if k in {
            "needs", "people_count", "guide_budget_done", "guide_fit", "guide_fit_done",
        }})
        return got

    first = answer("네 식구고 냉장고랑 식기세척기를 살 거야. 냉장고는 기존 장에 넣을 거야")
    assert first["patch"]["people_count"] == 4
    assert first["patch"]["guide_fit"] == "cabinet"
    assert first.get("catalog_result") is None
    budget = answer("500,0000")
    assert budget["patch"]["needs"]["budget_krw"] == 5_000_000
    assert budget["patch"]["needs"]["budget_scope"] == "total"
    assert budget.get("catalog_result") is None
    done = answer("실측 필요")
    assert done["patch"]["guide_fit_done"] is True
    assert [g["category"] for g in done["catalog_result"]["groups"] if g["requested"]] == ["refrigerator", "dishwasher"]
    assert answer("모던하게 바꿔 줘")["patch"]["finish_only"] is True


def test_guided_owned_dimensions_do_not_invent_a_placement(env):
    svc, c, pid, zone = env
    res = c.post(f"/api/projects/{pid}/owned", json={
        "category": "refrigerator", "zone_id": zone["zone_id"], "dimensions_mm": [780, 1830, 700],
    })
    assert res.status_code == 201, res.text
    item = res.json()["owned"][-1]
    assert item["size_m"] == [0.78, 1.83, 0.7]
    assert item["confirmed_zone_id"] == zone["zone_id"]
    assert item["keep"] is True and item["place"] is None
    assert svc.get_home(pid)["owned"][-1] == item


@pytest.mark.parametrize("money", ["500,0000", "5000000", "500,0000원", "5,000,000원", "500만 원"])
def test_guided_budget_answer_and_induction_are_preserved_across_chat_and_panel(env, money):
    svc, client, pid, zone = env
    url = f"/api/projects/{pid}/assist"
    draft = {"area_first": True, "guided_kitchen": True, "guide_survey": True, "people_count": 3,
             "zone_id": zone["zone_id"], "scope": "kitchen", "appliance_mode": "recommend"}
    scene_before = svc.get_project(pid)["scene_state"]
    products = client.post(url, json={"prompt": "냉장고랑 식기세척기랑 인덕션 살거야", "design": draft})
    assert products.status_code == 200
    draft["needs"] = products.json()["patch"]["needs"]
    answer = client.post(url, json={"prompt": money, "design": draft})
    assert answer.status_code == 200
    out = answer.json()
    needs = out["patch"]["needs"]
    assert (needs["budget_krw"], needs["budget_scope"]) == (5_000_000, "total")
    assert needs["wanted"] == ["refrigerator", "dishwasher", "cooktop"]
    assert needs["prefs"]["cooktop_kind"] == "induction"
    assert out["ask"]["key"] == "appliance_selection"
    assert "인덕션:" in out["message"] and "전기레인지" not in out["message"]
    for results in (out["catalog_result"], panel(client, pid, zone, needs)):
        rows = [row for row in results["recommendations"] if row["category"] == "cooktop"]
        assert rows and all("인덕션" in row["kind"] and "하이브리드" not in row["kind"] for row in rows)
    assert svc.get_project(pid)["scene_state"] == scene_before
