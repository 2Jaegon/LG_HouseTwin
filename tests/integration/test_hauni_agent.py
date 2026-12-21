"""하우니가 직접 놓기: '냉장고 넣어 줘' → 고려 사항 질문(코드가 계산) → 자리 후보."""
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api import main
from core.service import Catalog, Service

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def home(tmp_path, monkeypatch):
    from core import ai_design, ai_style
    monkeypatch.setattr(ai_design, "pick_provider", lambda: None)
    monkeypatch.setattr(ai_style, "pick_provider", lambda: None)
    catalog = Catalog([ROOT / "data/catalog/products.json"], ROOT / "data/catalog/lineup.json")
    service = Service(storage=tmp_path, catalog=catalog)
    pid = service.db.next_id("p")
    room = service.pdir(pid) / "scan/room.json"
    room.parent.mkdir(parents=True)
    shutil.copyfile(ROOT / "data/samples/apt_living_kitchen.room.json", room)
    scan = {"source": "ugscan_roomplan_usdz", "scanned_by": "customer", "room_json": str(room.relative_to(service.root))}
    service.db.put("project", pid, service._new_project(pid, "하우니 에이전트", scan, None))
    main.app.dependency_overrides[main.get_service] = lambda: service
    try:
        with TestClient(main.app) as client:
            yield client, service, pid
    finally:
        main.app.dependency_overrides.clear()


def ask(client, pid, prompt):
    r = client.post(f"/api/projects/{pid}/assist", json={"prompt": prompt})
    assert r.status_code == 200, r.text
    return r.json()


def test_put_request_asks_model_first_with_one_recommendation(home):
    client, service, pid = home
    before = service.get_project(pid)["scene_state"]["placements"]
    d = ask(client, pid, "식기세척기 넣어 줘")
    assert d["type"] == "agent"
    assert d["category"] == "dishwasher"
    q = d["questions"]
    assert [x["key"] for x in q] == ["sku"]  # 같은 가전이 없으면 바꿀지 묻지 않는다
    picks = q[0]["choices"]
    assert 1 <= len(picks) <= 3
    assert [c["recommended"] for c in picks].count(True) == 1 and picks[0]["recommended"]
    assert all(service.catalog.get(c["sku"]).category == "dishwasher" for c in picks)
    assert service.get_project(pid)["scene_state"]["placements"] == before  # 묻기만 하고 놓지 않는다


def test_same_category_already_placed_asks_replace_or_add(home):
    client, service, pid = home
    first = ask(client, pid, "식기세척기 넣어 줘")["questions"][0]["choices"][0]["sku"]
    spot = service.auto_spot(pid, first)
    placed = service.place_at(pid, first, spot["pose"]["center_xz"], spot["pose"]["yaw_rad"], snap=False)["placement"]
    d = ask(client, pid, "식기세척기 하나 놓아 줘")
    keep = d["questions"][0]
    assert keep["key"] == "replace"
    assert keep["targets"] == [placed["placement_id"]]
    assert [c["id"] for c in keep["choices"]] == ["replace", "add"]
    assert keep["choices"][0]["recommended"]


def test_plain_question_is_not_an_action(home):
    client, _, pid = home
    assert ask(client, pid, "식기세척기 추천해 줘")["type"] != "agent"


def test_spots_are_placeable_and_one_is_recommended(home):
    client, service, pid = home
    sku = ask(client, pid, "식기세척기 넣어 줘")["questions"][0]["choices"][0]["sku"]
    r = client.post(f"/api/projects/{pid}/agent-spots", json={"sku": sku})
    assert r.status_code == 200, r.text
    spots = r.json()["spots"]
    assert 1 <= len(spots) <= 3
    assert [s["recommended"] for s in spots].count(True) == 1
    best = next(s for s in spots if s["recommended"])
    placed = client.post(f"/api/projects/{pid}/placements", json={
        "sku": sku, "center_xz": best["pose"]["center_xz"], "yaw_rad": best["pose"]["yaw_rad"], "snap": False,
        "base_m": best["base_m"]})
    assert placed.status_code == 200, placed.text
    assert placed.json()["placement"]["verdict"] != "no_fit"


def test_replacing_offers_the_old_spot_first(home):
    client, service, pid = home
    sku = ask(client, pid, "식기세척기 넣어 줘")["questions"][0]["choices"][0]["sku"]
    spot = service.auto_spot(pid, sku)
    old = service.place_at(pid, sku, spot["pose"]["center_xz"], spot["pose"]["yaw_rad"], snap=False)["placement"]
    r = client.post(f"/api/projects/{pid}/agent-spots", json={"sku": sku, "replace": [old["placement_id"]]}).json()
    first = r["spots"][0]
    assert first["label"] == "원래 자리" and first["recommended"]
    assert abs(first["pose"]["center_xz"][0] - old["center_xz"][0]) < 0.05


@pytest.mark.parametrize("prompt", ["화이트 우드 주방, 식기세척기 넣어서 500만 원 안", "주방 꾸며 줘 식기세척기 넣어서"])
def test_decorating_with_an_appliance_stays_a_design_request(home, prompt):
    client, _, pid = home
    assert ask(client, pid, prompt)["type"] != "agent"
