"""하우니 포인터로 고른 벽·영역에 벽지 칠하기: '#번호 벽지 바꿔 줘' → 칠할 곳·색을 칩으로 묻고(코드가 계산) → 칠하면 되돌리기 한 번."""
import json
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api import main
from core.service import Catalog, Service

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def home(tmp_path, monkeypatch):
    """가운데 벽(x=3.9)이 두 토막(w5·w6)으로 나뉜 집. 왼쪽은 거실, 오른쪽은 침실 (이름은 서버가 '침실'로 붙인다)"""
    from core import ai_design, ai_style
    monkeypatch.setattr(ai_design, "pick_provider", lambda: None)
    monkeypatch.setattr(ai_style, "pick_provider", lambda: None)
    catalog = Catalog([ROOT / "data/catalog/products.json"], ROOT / "data/catalog/lineup.json")
    service = Service(storage=tmp_path, catalog=catalog)
    pid = service.db.next_id("p")
    room = service.pdir(pid) / "scan/room.json"
    room.parent.mkdir(parents=True)
    data = json.loads((ROOT / "data/samples/apt_living_kitchen.room.json").read_text(encoding="utf-8"))
    data["objects"] = []
    wall = lambda wid, a, b: {"wall_id": wid, "start": a, "end": b, "thickness_m": 0.1,  # noqa: E731
                              "scanned": {"length_m": abs(b[1] - a[1]), "height_m": 2.4}, "measured": None}
    data["walls"] += [wall("w5", [3.9, 0.0], [3.9, 1.5]), wall("w6", [3.9, 1.5], [3.9, 4.6])]
    room.write_text(json.dumps(data), encoding="utf-8")
    scan = {"source": "ugscan_roomplan_usdz", "scanned_by": "customer", "room_json": str(room.relative_to(service.root))}
    service.db.put("project", pid, service._new_project(pid, "벽지 칠하기", scan, None))
    service.create_zone(pid, "living", [[0, 0], [3.9, 0], [3.9, 4.6], [0, 4.6]], name="거실")
    service.create_zone(pid, "bedroom", [[3.9, 0], [7.8, 0], [7.8, 4.6], [3.9, 4.6]], name="침실")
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


def tag(service, pid, kind, eid):
    return next(f"#{e['hash']}" for e in service.elements(pid) if e["kind"] == kind and e["id"] == eid)


def zone_id(service, pid, name):
    return next(z["zone_id"] for z in service.list_zones(pid) if z["name"] == name)


def question(d, key):
    return next(q for q in d["questions"] if q["key"] == key)


def test_wall_paint_asks_which_side_and_recommends_the_named_room(home):
    """포인터는 이어진 벽의 첫 토막(w5)을 보낸다. 이어진 토막(w6)까지 세어 닿은 길이가 벽 전체여야 한다"""
    client, service, pid = home
    before = service.get_project(pid)["scene_state"]
    d = ask(client, pid, f"{tag(service, pid, 'wall', 'w5')} 거실 벽지 색 바꿔 줘")
    assert d["type"] == "agent" and d["action"] == "paint" and d["kind"] == "wall"
    place = question(d, "place")
    ids = [c["id"] for c in place["choices"]]
    assert set(ids) == {zone_id(service, pid, "거실"), zone_id(service, pid, "침실")}
    assert [c["label"] for c in place["choices"] if c.get("recommended")] == ["거실"]
    assert {c["meta"] for c in place["choices"]} == {"닿은 벽 4.6 m"}
    tone = question(d, "tone")
    assert sum(1 for c in tone["choices"] if c.get("recommended")) == 1
    assert all(c["hex"].startswith("#") and c["finish_id"].startswith("w_") for c in tone["choices"])
    assert service.get_project(pid)["scene_state"].get("room_finishes") == before.get("room_finishes")  # 묻기만 하고 안 바꾼다


def test_zone_pick_against_named_room_asks_instead_of_painting_the_wrong_room(home):
    """포인터가 침실 4(영역)를 잡았는데 '거실 벽지'라고 하면 거실을 추천으로 묻는다 (#ae70d 침실 4 사례)"""
    client, service, pid = home
    d = ask(client, pid, f"{tag(service, pid, 'zone', zone_id(service, pid, '침실'))} 거실 벽지 바꿔 줘")
    place = question(d, "place")
    assert [c["label"] for c in place["choices"]] == ["거실", "침실"]
    assert place["choices"][0]["recommended"]


@pytest.mark.parametrize("request_text", ["이 벽 색 따뜻하게 바꿔줘", "거실 쪽에 있는 이 벽만 포근한 색으로 해줘"])
def test_guided_wall_number_uses_the_model_to_paint_only_that_wall(home, monkeypatch, request_text):
    from core.ai_target import TargetEdit
    from core.service_paint import wants_paint

    client, service, pid = home
    wall = tag(service, pid, "wall", "w5")
    prompt = f"{wall} {request_text}"
    assert not wants_paint(prompt)

    def decide(text, targets):
        assert text == prompt and [row["id"] for row in targets] == ["w5"]
        return TargetEdit(action="paint", finish_kind="wall", finish_scope="wall", finish_temperature="warm"), "gemini"

    monkeypatch.setattr(service, "target_reader", decide)
    bedroom = zone_id(service, pid, "침실")
    service.apply_material(pid, "wall", "#334455", wall_id="w6")
    service.apply_finish(pid, "w_lx_bestti_fabric", "#AEB9C2", room_id=bedroom)
    before = service.get_project(pid)
    result = client.post(f"/api/projects/{pid}/assist", json={
        "prompt": prompt, "design": {"area_first": True, "scope": "space", "zone_id": bedroom},
    })
    assert result.status_code == 200, result.text
    paint = result.json()
    assert (paint["type"], paint["action"], paint["kind"], paint["engine"]) == ("agent", "paint", "wall", "gemini")
    assert paint["wall_id"] == "w5"
    assert [q["key"] for q in paint["questions"]] == ["tone"]
    assert all(any(tone in c["label"] for tone in ("크림", "아이보리", "베이지", "샌드"))
               for c in question(paint, "tone")["choices"])
    assert service.get_project(pid) == before
    tone = next(c for c in question(paint, "tone")["choices"] if c["recommended"])
    finish_endpoint = f"/api/projects/{pid}/finishes"
    body = {"finish_id": tone["finish_id"], "tone": tone["hex"], "wall_id": "w5", "remember": True}
    for bad in [{"wall_id": "missing"}, {"room_id": bedroom}, {"tone": "#123456"}]:
        assert client.post(finish_endpoint, json={**body, **bad}).status_code in (400, 404, 422)
    assert service.get_project(pid) == before
    applied = client.post(finish_endpoint, json=body)
    assert applied.status_code == 200, applied.text
    assert applied.json()["version"] == service.get_project(pid)["version"]

    def surfaces(s):
        return {key: s.get(key) for key in ("wall_colors", "room_finishes", "finish_ids", "materials", "room_floors")}

    previous = surfaces(before["scene_state"])
    assert surfaces(applied.json()["scene_state"]) == {**previous, "wall_colors": {"w5": tone["hex"], "w6": "#334455"}}
    undone = client.post(f"/api/projects/{pid}/assembly/undo", json={})
    assert undone.status_code == 200, undone.text
    assert surfaces(undone.json()["scene_state"]) == previous
    redone = client.post(f"/api/projects/{pid}/assembly/redo", json={})
    assert redone.status_code == 200, redone.text
    assert surfaces(redone.json()["scene_state"]) == surfaces(applied.json()["scene_state"])


def test_zone_pick_alone_needs_no_place_question(home):
    client, service, pid = home
    d = ask(client, pid, f"{tag(service, pid, 'zone', zone_id(service, pid, '침실'))} 벽지 바꿔 줘")
    place = question(d, "place")
    assert [c["label"] for c in place["choices"]] == ["침실"]


def test_color_word_picks_matching_tones(home):
    client, service, pid = home
    d = ask(client, pid, f"{tag(service, pid, 'zone', zone_id(service, pid, '거실'))} 벽 그레이로 칠해 줘")
    assert all("그레이" in c["label"] for c in question(d, "tone")["choices"])


def test_floor_word_offers_floor_finishes(home):
    client, service, pid = home
    d = ask(client, pid, f"{tag(service, pid, 'zone', zone_id(service, pid, '거실'))} 바닥 바꿔 줘")
    assert d["kind"] == "floor"
    assert all(c["finish_id"].startswith("f_") for c in question(d, "tone")["choices"])


def test_paint_with_remember_undoes_in_one_step(home):
    client, service, pid = home
    living = zone_id(service, pid, "거실")
    r = client.post(f"/api/projects/{pid}/finishes", json={"finish_id": "w_lx_bestti_fabric", "tone": "#AEB9C2", "room_id": living, "remember": True})
    assert r.status_code == 200, r.text
    assert service.get_project(pid)["scene_state"]["room_finishes"][living]["tone"] == "#AEB9C2"
    assert client.post(f"/api/projects/{pid}/assembly/undo", json={}).status_code == 200
    assert living not in (service.get_project(pid)["scene_state"].get("room_finishes") or {})


def test_other_targets_keep_old_paths(home):
    """문·창 색이나 '맞춤장'은 칠하기로 새지 않는다"""
    client, service, pid = home
    d = ask(client, pid, f"{tag(service, pid, 'wall', 'w5')} 맞춤장 설계해 줘")
    assert d.get("action") != "paint"


def test_tone_chips_without_style_are_visibly_different(home):
    """집 스타일도 색 말도 없으면 비슷한 흰색만 넷이 아니라 서로 다른 색 넷"""
    from recommender.cmf import delta_e2000, hex_to_lab
    client, service, pid = home
    d = ask(client, pid, f"{tag(service, pid, 'zone', zone_id(service, pid, '거실'))} 벽지 바꿔 줘")
    hexes = [c["hex"] for c in question(d, "tone")["choices"]]
    assert len(hexes) == 4
    assert all(delta_e2000(hex_to_lab(a), hex_to_lab(b)) >= 10 for i, a in enumerate(hexes) for b in hexes[i + 1:])
