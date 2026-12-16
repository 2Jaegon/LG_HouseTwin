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
    manual = panel(c, pid, zone, {"wanted": ["cooktop", "dishwasher"]})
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
