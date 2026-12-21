"""하우니 스타일·사진 → 상세 가구 조합·교체 (docs/hauni-furniture-style/PLAN.md).

6 x 4.5 m 거실: 뒤 벽(z = 4.5)에 스캔 소파, 앞 벽(z = 0)에 스캔 거실장. 사진 읽기는 core.ai_furniture.observe를 바꿔 끼운다.
- 클래식 유럽풍과 북유럽풍은 다른 모델 id를 고른다. 유럽풍은 하위 스타일마다 다른 안.
- 사진 + '가구까지' → 기존 소파를 숨기고 비슷한 상세 소파 하나. '색만'은 이 흐름으로 오지 않는다.
- 고정한 소파, 비슷한 모델이 없는 소파는 그대로 두고 까닭을 말한다. 가전은 더하거나 바꾸지 않는다.
- 미리 보기는 저장하지 않고, 적용은 최신 장면으로 다시 확인한 뒤 저장, 되돌리기 한 번에 모두 돌아간다.
"""
import copy

import pytest
from fastapi.testclient import TestClient

from api import main
from core.models import Room
from core.service import Service
from recommender import furniture_style as fs

IMAGE = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+XnXcAAAAASUVORK5CYII="
TRAITS = fs.load()
CANDIDATE_SKUS = {s["sku"] for v in TRAITS["variants"].values() for s in v["sizes"]}
FRIDGE = "G646MEE021"


def _room(w=6.0, d=4.5, objects=()):
    pts = [([0, 0], [w, 0]), ([w, 0], [w, d]), ([w, d], [0, d]), ([0, d], [0, 0])]
    return Room.model_validate({
        "walls": [{"wall_id": f"w{i + 1}", "start": a, "end": b, "thickness_m": .1,
                   "scanned": {"length_m": abs(b[0] - a[0]) + abs(b[1] - a[1]), "height_m": 2.4}}
                  for i, (a, b) in enumerate(pts)],
        "floor": [[0, 0], [w, 0], [w, d], [0, d]], "objects": list(objects)})


SOFA = {"object_id": "sofa1", "category": "sofa", "bbox_m": {"w": 2.2, "h": .85, "d": .95},
        "position": (3.0, .425, 4.5 - .05 - .475 - .02), "yaw_rad": -3.14159265}  # 앞쪽 -z (방 가운데)
TVSTAND = {"object_id": "tv1", "category": "storage", "bbox_m": {"w": 1.6, "h": .45, "d": .4},
           "position": (3.0, .225, .05 + .2 + .02), "yaw_rad": 0.0}


@pytest.fixture
def living(tmp_path):
    svc = Service(storage=tmp_path / "st")
    sample = main.config.ROOT / "data/samples/synthetic_room.usdz"
    pid = svc.create_project_from_usdz(sample.read_bytes(), "sample.usdz")["project_id"]
    svc._save_room(pid, _room(objects=[SOFA, TVSTAND]))
    main.app.dependency_overrides[main.get_service] = lambda: svc
    c = TestClient(main.app)
    r = c.post(f"/api/projects/{pid}/zones", json={"purpose": "living", "polygon_m": [[0, 0], [6, 0], [6, 4.5], [0, 4.5]]})
    assert r.status_code == 201, r.text
    try:
        yield c, svc, pid, r.json()["zone_id"]
    finally:
        main.app.dependency_overrides.clear()


@pytest.fixture
def seen(monkeypatch):
    """사진 읽기 대신: 밝은 곡선 부클레 소파 + 그 앞 원형 오크 테이블."""
    got = {"value": {
        "room": "living",
        "objects": [{"kind": "sofa", "forms": ["curved"], "materials": ["boucle"], "tone": "light", "color": "cream"},
                    {"kind": "coffee_table", "forms": ["round"], "materials": ["oak"], "tone": "mid"}],
        "relations": {"sofa_faces": "tv", "table_in_front_of_sofa": True},
        "unknowns": ["정확한 치수"]}}
    calls = []

    def observe(data, mime, *, request=None):
        calls.append(request)
        return copy.deepcopy(got["value"])
    monkeypatch.setattr("core.ai_furniture.observe", observe)
    got["calls"] = calls
    return got


def ask(c, pid, zid, prompt, image=None, **draft):
    body = {"prompt": prompt, "design": {"area_first": True, "scope": "space", "zone_id": zid, **draft}}
    if image:
        body["image"] = image
    r = c.post(f"/api/projects/{pid}/assist", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def adds(proposal):
    return [o for o in proposal["ops"] if o["op"] == "add"]


def visible_sofas(svc, pid, scene):
    room = svc.get_room(pid)
    hidden = set(scene.get("hidden_objects") or [])
    scanned = [o for o in room.objects if o.category == "sofa" and o.object_id not in hidden]
    placed = [x for x in scene["placements"]
              if TRAITS["variants"].get(fs.variant_of(TRAITS, x["sku"]) or "", {}).get("category") == "sofa"]
    return len(scanned) + len(placed)


def test_empty_room_can_be_furnished_from_chat_without_a_drawn_zone(living):
    c, svc, pid, zid = living
    svc._save_room(pid, _room(8, 6))
    svc.db.delete("zone", zid)
    url = f"/api/projects/{pid}"
    old = svc.get_project(pid)
    looks = []
    for prompt in ("북유럽풍 거실로 꾸며줘", "모던한 거실로 꾸며줘"):
        r = c.post(url + "/assist", json={"prompt": prompt})
        assert r.status_code == 200, r.text
        out = r.json()
        assert out["type"] == "furniture_style" and out["status"] == "ready", out
        prop = out["proposals"][0]
        assert {"sofa", "coffee_table"} <= {o["category"] for o in adds(prop)}
        assert all(o["sku"] in CANDIDATE_SKUS for o in adds(prop))
        assert any(o["op"] == "light" for o in prop["ops"])
        looks.append({o["sku"] for o in adds(prop)})
    assert looks[0] != looks[1]
    payload = {"zone_id": out["zone_id"], "ops": prop["ops"]}
    preview = c.post(url + "/design/furniture/preview", json=payload)
    assert preview.status_code == 200, preview.text
    assert preview.json()["scene_state"]["ceiling_lights"]
    assert svc.get_project(pid) == old
    applied = c.post(url + "/design/furniture/apply", json=payload)
    assert applied.status_code == 200, applied.text
    state = c.get(url).json()["scene_state"]
    assert state["placements"] and state["ceiling_lights"]
    assert not state["ceiling_lights"][0]["installation_verified"]
    # An old proposal cannot add another set to the now occupied room.
    assert c.post(url + "/design/furniture/apply", json=payload).status_code == 409
    assert c.post(url + "/assembly/undo", json={}).status_code == 200
    restored = c.get(url).json()["scene_state"]
    assert not restored["placements"] and not restored.get("ceiling_lights")
    assert c.post(url + "/assembly/redo", json={}).status_code == 200
    redone = c.get(url).json()["scene_state"]
    assert redone["placements"] == state["placements"]
    assert redone["ceiling_lights"] == state["ceiling_lights"]


def test_empty_living_area_adds_only_explicitly_requested_furniture(living):
    c, svc, pid, zid = living
    svc._save_room(pid, _room())
    out = ask(c, pid, zid, "북유럽풍 소파만 골라 배치해줘")
    assert out["type"] == "furniture_style" and out["proposals"], out
    assert all({o["category"] for o in prop["ops"]} == {"sofa"} for prop in out["proposals"])


def test_empty_dining_puts_modeled_pendant_above_the_modeled_table(living):
    c, svc, pid, zid = living
    svc._save_room(pid, _room())
    zone = svc.get_zone(pid, zid)
    svc.db.put("zone", zid, {**zone, "purpose": "dining"}, parent=pid)
    out = ask(c, pid, zid, "아늑한 우드 식당으로 꾸며줘")
    assert out["proposals"], out
    proposal = out["proposals"][0]
    assert {"dining_table", "chair", "light"} <= {o["category"] for o in proposal["ops"]}
    response = c.post(f"/api/projects/{pid}/design/furniture/apply",
                      json={"zone_id": zid, "ops": proposal["ops"]})
    assert response.status_code == 200, response.text
    scene = response.json()["scene_state"]
    light, = scene["ceiling_lights"]
    assert light["place"] == "pendant"
    table = next(o for o in scene["placements"] if o["placement_id"] == light["table_id"])
    assert light["center_xz"] == table["center_xz"]


def test_classic_and_nordic_pick_different_model_ids(living):
    c, svc, pid, zid = living
    before = svc.get_project(pid)
    a, b = ask(c, pid, zid, "클래식 유럽풍으로 꾸며줘"), ask(c, pid, zid, "북유럽풍으로 꾸며줘")
    assert a["type"] == b["type"] == "furniture_style"
    assert a["proposals"] and b["proposals"]
    sa = {o["sku"] for p in a["proposals"] for o in adds(p)}
    sb = {o["sku"] for p in b["proposals"] for o in adds(p)}
    assert sa and sb and sa.isdisjoint(sb)
    assert sa | sb <= CANDIDATE_SKUS
    assert svc.get_project(pid) == before  # 제안은 저장하지 않는다


def test_wide_style_word_gives_visibly_different_proposals(living):
    c, svc, pid, zid = living
    out = ask(c, pid, zid, "유럽풍으로 꾸며줘")
    styles = [p["style"] for p in out["proposals"]]
    assert len(out["proposals"]) >= 2 and len(set(styles)) == len(styles)
    sofas = [o["sku"] for p in out["proposals"] for o in adds(p) if o["category"] == "sofa"]
    assert len(set(sofas)) == len(sofas) >= 2


def test_photo_furniture_too_replaces_the_sofa_once_preview_cancel_apply_undo(living, seen):
    c, svc, pid, zid = living
    before = svc.get_project(pid)
    out = ask(c, pid, zid, "가구까지 이 느낌으로 바꿔줘", image=IMAGE)
    assert out["type"] == "furniture_style" and seen["calls"]
    prop = out["proposals"][0]
    assert any(o["op"] == "hide" and o["object_id"] == "sofa1" for o in prop["ops"])
    sofa = next(o for o in adds(prop) if o["category"] == "sofa")
    assert fs.variant_of(TRAITS, sofa["sku"]) in {"curved_boucle", "cloud_cream", "crescent_cream"}
    assert "기존 소파 →" in prop["summary"]
    web = main.config.ROOT / "apps/web"
    for o in adds(prop):  # 카드 썸네일은 그 상세 모델의 미리보기 그림 (카탈로그 thumbnail), GLB도 실제 파일
        assert o["thumb"].startswith("models/furniture2/previews/") and (web / o["thumb"]).is_file(), o
        assert (main.config.ROOT / o["glb"]).is_file(), o  # 특징표의 GLB 경로는 저장소 기준
    assert any(o["category"] == "coffee_table" for o in adds(prop))
    assert all(o["sku"] in CANDIDATE_SKUS for o in adds(prop))

    r = c.post(f"/api/projects/{pid}/design/furniture/preview", json={"zone_id": zid, "ops": prop["ops"]})
    assert r.status_code == 200, r.text
    scene = r.json()["scene_state"]
    assert visible_sofas(svc, pid, scene) == 1
    assert svc.get_project(pid) == before  # 미리 보기는 저장하지 않는다 (취소 = 아무것도 안 함)

    r = c.post(f"/api/projects/{pid}/design/furniture/apply", json={"zone_id": zid, "ops": prop["ops"]})
    assert r.status_code == 200, r.text
    saved = svc.get_project(pid)
    assert visible_sofas(svc, pid, saved["scene_state"]) == 1
    assert "sofa1" in saved["scene_state"]["hidden_objects"]
    assert c.get(f"/api/projects/{pid}").json()["scene_state"]["placements"] == saved["scene_state"]["placements"]  # 새로 읽어도 그대로
    fresh = c.get(f"/api/projects/{pid}").json()  # 새로 고친 화면도 '되돌리기 한 번'을 내줄 수 있게: 적용 뒤 바뀐 게 없다는 표시
    assert fresh["scene_state"]["asm_undo_at"] == fresh["version"]

    r = c.post(f"/api/projects/{pid}/assembly/undo")
    assert r.status_code == 200, r.text
    back = svc.get_project(pid)["scene_state"]
    assert "sofa1" not in back["hidden_objects"]
    assert [x["placement_id"] for x in back["placements"]] == [x["placement_id"] for x in before["scene_state"]["placements"]]
    assert visible_sofas(svc, pid, back) == 1


def test_photo_color_only_does_not_go_to_furniture(living, seen):
    c, svc, pid, zid = living
    out = c.post(f"/api/projects/{pid}/assist", json={"prompt": "색만 바꿔줘", "image": IMAGE,
                                                      "design": {"area_first": True, "scope": "space", "zone_id": zid}}).json()
    assert out.get("type") != "furniture_style"
    assert not seen["calls"]


def test_locked_sofa_is_kept_with_reason(living, seen):
    c, svc, pid, zid = living
    svc.set_locked(pid, "sofa1")
    out = ask(c, pid, zid, "가구까지 이 느낌으로 바꿔줘", image=IMAGE)
    assert all(o.get("object_id") != "sofa1" for p in out["proposals"] for o in p["ops"])
    kept = {k["id"]: k["reason"] for k in out["kept"]}
    assert "고정" in kept["sofa1"]
    assert not any(o.get("category") == "sofa" for p in out["proposals"] for o in adds(p))  # 고정한 소파 옆에 소파를 하나 더 두지 않는다


def test_no_similar_detailed_model_keeps_the_sofa_and_says_why(living, seen):
    c, svc, pid, zid = living
    seen["value"]["objects"] = [{"kind": "sofa", "forms": ["quilted"], "materials": ["leather"], "tone": "light", "color": "white"}]
    out = ask(c, pid, zid, "소파만 이 사진처럼 바꿔줘", image=IMAGE)
    assert out["type"] == "furniture_style"
    assert not any(o["op"] == "hide" for p in out["proposals"] for o in p["ops"])
    kept = {k["id"]: k["reason"] for k in out["kept"]}
    assert "비슷한 상세 모델이 없어" in kept["sofa1"]


def test_keep_word_wins_over_the_photo(living, seen):
    c, svc, pid, zid = living
    out = ask(c, pid, zid, "소파는 그대로 두고 이 사진 분위기로 가구 바꿔줘", image=IMAGE)
    assert all(o.get("object_id") != "sofa1" and o.get("category") != "sofa" for p in out["proposals"] for o in p["ops"])
    assert "말씀대로" in {k["id"]: k["reason"] for k in out["kept"]}["sofa1"]


def test_appliance_next_to_furniture_goes_to_direct_placing(living):
    """'소파 옆에 공기청정기 놓아 줘'는 가전을 놓는 말이다: 소파 교체 제안이 아니라 하우니 직접 놓기로 (service_agent)."""
    _, svc, pid, _ = living
    d = svc.assist(pid, "소파 옆에 공기청정기 놓아 줘")
    assert (d["type"], d.get("category")) == ("agent", "air_purifier")
    assert svc.assist(pid, "소파만 바꿔 줘")["type"] == "furniture_style"


def test_needs_zone_before_building(living):
    c, svc, pid, zid = living
    r = c.post(f"/api/projects/{pid}/assist", json={"prompt": "소파만 바꿔줘", "design": {"area_first": True, "scope": "space"}})
    assert r.status_code == 200, r.text
    assert r.json()["type"] == "furniture_style" and r.json()["status"] == "needs_zone"


def test_apply_rechecks_the_latest_scene(living):
    c, svc, pid, zid = living
    prop = ask(c, pid, zid, "북유럽풍으로 꾸며줘")["proposals"][0]
    sofa = next(o for o in adds(prop) if o["category"] == "sofa")
    svc.place_at(pid, "decor:plant", sofa["center_xz"], 0.0, snap=False)  # 그 사이 새 소파 자리에 다른 물건
    before = svc.get_project(pid)
    r = c.post(f"/api/projects/{pid}/design/furniture/apply", json={"zone_id": zid, "ops": prop["ops"]})
    assert r.status_code in (409, 422), r.text
    assert svc.get_project(pid) == before


def test_ops_cannot_add_appliances_or_basic_boxes(living):
    c, svc, pid, zid = living
    for sku in (FRIDGE, "decor:sofa"):
        ops = [{"op": "add", "category": "sofa", "sku": sku, "center_xz": [3, 2], "yaw_rad": 0, "size_m": [2, .8, .9]}]
        r = c.post(f"/api/projects/{pid}/design/furniture/preview", json={"zone_id": zid, "ops": ops})
        assert r.status_code == 422, r.text


def test_new_models_stay_inside_the_zone(living):
    c, svc, pid, zid = living
    out = ask(c, pid, zid, "북유럽풍으로 꾸며줘")
    from core.kitchen_area import foot, polygon_inside
    poly = svc.get_zone(pid, zid)["polygon_m"]
    for p in out["proposals"]:
        for o in adds(p):
            assert polygon_inside(foot(o), poly, tol=.02), o
            assert o["verdict"] in ("fit", "conditional")


# ---- 주방: 우드 톤 + 아일랜드 사진 ----
CABINETS = {"object_id": "cab1", "category": "storage",  # RoomPlan은 주방 하부장도 storage로 준다
            "bbox_m": {"w": 2.6, "h": .9, "d": .6},
            "position": (1.5, .45, .05 + .3 + .02), "yaw_rad": 0.0}  # z = 0 벽 하부장, 앞쪽 +z
KITCHEN_SEEN = {"room": "kitchen",
                "objects": [{"kind": "island", "forms": ["handleless", "drawers"], "materials": ["oak"], "tone": "mid"},
                            {"kind": "storage", "forms": ["doors"], "materials": ["oak"], "tone": "mid", "proportion": "tall"},
                            {"kind": "pendant"}, {"kind": "other"}],
                "relations": {"island": True, "pendant_over_island": True, "tall_cabinet_side": "left"},
                "unknowns": ["급배수 위치"]}


def _kitchen(tmp_path, depth):
    svc = Service(storage=tmp_path / "st")
    sample = main.config.ROOT / "data/samples/synthetic_room.usdz"
    pid = svc.create_project_from_usdz(sample.read_bytes(), "sample.usdz")["project_id"]
    svc._save_room(pid, _room(w=4.0, d=depth, objects=[CABINETS]))
    main.app.dependency_overrides[main.get_service] = lambda: svc
    c = TestClient(main.app)
    fridge = svc.place_at(pid, FRIDGE, [3.4, .46], 1.5707963, snap=False)["placement"]
    r = c.post(f"/api/projects/{pid}/zones", json={"purpose": "kitchen", "polygon_m": [[0, 0], [4, 0], [4, depth], [0, depth]]})
    assert r.status_code == 201, r.text
    return c, svc, pid, r.json()["zone_id"], fridge


@pytest.fixture
def kitchen_seen(monkeypatch):
    monkeypatch.setattr("core.ai_furniture.observe", lambda data, mime, *, request=None: copy.deepcopy(KITCHEN_SEEN))


def kitchen_ask(c, pid, zid, prompt):
    r = c.post(f"/api/projects/{pid}/assist", json={"prompt": prompt, "image": IMAGE,
                                                    "design": {"area_first": True, "scope": "kitchen", "zone_id": zid}})
    assert r.status_code == 200, r.text
    return r.json()


def test_kitchen_wood_island_photo_places_an_oak_island_with_passages_and_no_appliances(tmp_path, kitchen_seen):
    c, svc, pid, zid, fridge = _kitchen(tmp_path, 4.2)
    try:
        before = svc.get_project(pid)
        out = kitchen_ask(c, pid, zid, "가구까지 이 느낌으로 바꿔줘")
        assert out["type"] == "furniture_style" and out["proposals"], out
        prop = out["proposals"][0]
        island = next(o for o in adds(prop) if o["category"] == "island")
        assert fs.variant_of(TRAITS, island["sku"]) in {"oak_linear", "oak_stone", "compact_oak_shelf"}
        assert any(o["category"] == "storage" and "oak" in TRAITS["variants"][o["variant"]]["materials"] for o in adds(prop))
        assert all(o["sku"] in CANDIDATE_SKUS for p in out["proposals"] for o in adds(p))   # 가전·기본 상자는 더하지 않는다
        assert not any(o.get("object_id") == "cab1" for p in out["proposals"] for o in p["ops"])  # 주방 장은 그대로
        from core.kitchen_area import foot
        z_front = max(z for _x, z in foot(island))
        z_back = min(z for _x, z in foot(island))
        assert z_back - (.05 + .6 + .02) >= .9 - 1e-6 and 4.2 - .05 - z_front >= .9 - 1e-6  # 장 앞·뒤 벽 쪽 통로 0.9 m 이상
        r = c.post(f"/api/projects/{pid}/design/furniture/preview", json={"zone_id": zid, "ops": prop["ops"]})
        assert r.status_code == 200, r.text
        lg = lambda ss: sorted((x["sku"], tuple(x["center_xz"])) for x in ss["placements"] if not x["sku"].startswith("decor:"))  # noqa: E731
        assert lg(r.json()["scene_state"]) == lg(before["scene_state"]) == [(FRIDGE, tuple(fridge["center_xz"]))]
        assert any("펜던트" in x for x in prop["left_out"])
    finally:
        main.app.dependency_overrides.clear()


def test_small_kitchen_leaves_the_island_out_and_says_the_passage_is_why(tmp_path, kitchen_seen):
    c, svc, pid, zid, _fridge = _kitchen(tmp_path, 2.7)
    try:
        out = kitchen_ask(c, pid, zid, "가구까지 이 느낌으로 바꿔줘")
        assert out["type"] == "furniture_style"
        assert not any(o["category"] == "island" for p in out["proposals"] for o in adds(p))
        why = " ".join(x for p in out["proposals"] for x in p["left_out"]) + out["message"]
        assert "통로" in why
    finally:
        main.app.dependency_overrides.clear()


def test_undo_mark_goes_stale_once_anything_else_is_saved(living, seen):
    c, svc, pid, zid = living
    prop = ask(c, pid, zid, "가구까지 이 느낌으로 바꿔줘", image=IMAGE)["proposals"][0]
    assert c.post(f"/api/projects/{pid}/design/furniture/apply", json={"zone_id": zid, "ops": prop["ops"]}).status_code == 200
    svc.place_at(pid, "decor:plant", [.6, .6], 0.0)  # 적용 뒤 다른 것을 놓았다
    fresh = c.get(f"/api/projects/{pid}").json()
    assert fresh["scene_state"]["asm_undo_at"] != fresh["version"]  # 새로 고친 뒤 되돌리기로 그 사이 놓은 것을 지우지 않는다


def test_sofa_touching_the_zone_edge_is_replaced_not_doubled(living, seen):
    """실제 편집기에서 찾은 것 (data/samples/apt_living_kitchen 거실): 소파 뒷면이 영역 변에 딱 붙으면
    '영역 밖'으로 보고 기존 소파를 둔 채 소파를 하나 더 넣었다. 같은 치수로 다시 만든다."""
    c, svc, pid, _zid = living
    sofa = {"object_id": "sofa1", "category": "sofa", "bbox_m": {"w": 2.2, "h": .8, "d": .9}, "position": (5.7, .4, 4.1), "yaw_rad": 3.1416}  # 변환기가 준 값 그대로
    tv = {"object_id": "tv1", "category": "tvstand", "bbox_m": {"w": 1.8, "h": .45, "d": .42}, "position": (5.7, .225, .27), "yaw_rad": 0.0}
    svc._save_room(pid, _room(w=7.8, d=4.6, objects=[sofa, tv]))
    z = svc.create_zone(pid, "living", [[4.3, .05], [7.75, .05], [7.75, 4.55], [4.3, 4.55]], replace_overlap=True)
    out = ask(c, pid, z["zone_id"], "가구까지 이 느낌으로 바꿔줘", image=IMAGE)
    assert out["proposals"]
    for prop in out["proposals"]:
        if any(o["category"] == "sofa" for o in adds(prop)):
            assert any(o["op"] == "hide" and o["object_id"] == "sofa1" for o in prop["ops"]), prop["summary"]
    r = c.post(f"/api/projects/{pid}/design/furniture/apply", json={"zone_id": z["zone_id"], "ops": out["proposals"][0]["ops"]})
    assert r.status_code == 200, r.text
    assert visible_sofas(svc, pid, svc.get_project(pid)["scene_state"]) == 1


def test_apply_refuses_a_second_sofa_next_to_the_old_one(living, seen):
    c, svc, pid, zid = living
    prop = ask(c, pid, zid, "가구까지 이 느낌으로 바꿔줘", image=IMAGE)["proposals"][0]
    ops = [o for o in prop["ops"] if o["op"] != "hide"]  # 기존 소파를 숨기지 않고 새 소파만
    before = svc.get_project(pid)
    r = c.post(f"/api/projects/{pid}/design/furniture/apply", json={"zone_id": zid, "ops": ops})
    assert r.status_code == 409 and "그대로 두고" in r.json()["detail"], r.text
    assert svc.get_project(pid) == before


def test_kitchen_photo_in_the_living_zone_asks_for_the_kitchen_zone(living, seen):
    """실제 편집기에서 찾은 것: 거실 영역을 고른 채 주방 사진을 보내면 거실에 아일랜드를 넣었다."""
    c, svc, pid, zid = living
    seen["value"] = {"room": "kitchen", "objects": [{"kind": "island", "forms": ["handleless"], "materials": ["oak"], "tone": "mid"}],
                     "relations": {"island": True}, "unknowns": []}
    before = svc.get_project(pid)
    out = ask(c, pid, zid, "주방을 이 사진처럼 가구까지 바꿔줘", image=IMAGE)
    assert out["type"] == "furniture_style" and out["status"] == "needs_zone", out
    assert out["zone_id"] == zid and out["want"] == "kitchen"
    assert "주방" in out["message"] and "영역" in out["message"]
    assert "proposals" not in out
    assert svc.get_project(pid) == before
    kitchen = svc.create_zone(pid, "kitchen", [[.05, .05], [2.0, .05], [2.0, 1.5], [.05, 1.5]])
    again = ask(c, pid, kitchen["zone_id"], "주방을 이 사진처럼 가구까지 바꿔줘", image=IMAGE)
    assert again["zone_id"] == kitchen["zone_id"] and again["status"] in ("ready", "none")


def test_same_kept_items_are_counted_once_in_the_card(living, seen):
    """실제 편집기에서 찾은 것: 의자 네 개를 두면 요약에 '의자 유지'가 네 번 나왔다."""
    c, svc, pid, zid = living
    chairs = [{"object_id": f"ch{i}", "category": "chair", "bbox_m": {"w": .45, "h": .8, "d": .45},
               "position": (1.0 + .6 * i, .4, 1.0), "yaw_rad": 0.0} for i in range(3)]
    svc._save_room(pid, _room(objects=[SOFA, TVSTAND, *chairs]))
    out = ask(c, pid, zid, "소파만 이 사진처럼 바꿔줘", image=IMAGE)
    assert out["proposals"]
    for prop in out["proposals"]:
        lines = prop["summary"].split(" / ")
        assert len(lines) == len(set(lines)), prop["summary"]
        assert "의자 3개 유지" in lines, prop["summary"]


def test_two_sofas_in_one_zone_can_both_be_replaced(living, seen):
    """검토에서 찾은 것: 소파 둘을 각각 바꾸는 안을 '소파를 하나 더 둔다'로 보고 미리 보기·적용이 모두 409였다."""
    c, svc, pid, zid = living
    second = {"object_id": "sofa2", "category": "sofa", "bbox_m": {"w": 1.6, "h": .8, "d": .9},
              "position": (1.4, .4, 2.0), "yaw_rad": 0.0}
    svc._save_room(pid, _room(objects=[SOFA, TVSTAND, second]))
    out = ask(c, pid, zid, "가구까지 이 느낌으로 바꿔줘", image=IMAGE)
    assert out["proposals"]
    for prop in out["proposals"]:
        sofa_adds = sum(o["category"] == "sofa" for o in adds(prop))
        sofa_hides = sum(o["op"] == "hide" and o["object_id"] in ("sofa1", "sofa2") for o in prop["ops"])
        assert sofa_adds <= sofa_hides, prop["summary"]
        r = c.post(f"/api/projects/{pid}/design/furniture/preview", json={"zone_id": zid, "ops": prop["ops"]})
        assert r.status_code == 200, (prop["summary"], r.text)
    assert any(sum(o["op"] == "hide" for o in p["ops"]) == 2 for p in out["proposals"]), [p["summary"] for p in out["proposals"]]


def _dining(tmp_path):
    svc = Service(storage=tmp_path / "st")
    pid = svc.create_project_from_usdz((main.config.ROOT / "data/samples/synthetic_room.usdz").read_bytes(), "sample.usdz")["project_id"]
    table = {"object_id": "tb1", "category": "table", "bbox_m": {"w": 1.4, "h": .74, "d": .8}, "position": (3.0, .37, 2.25), "yaw_rad": 0.0}
    chairs = [{"object_id": f"ch{i}", "category": "chair", "bbox_m": {"w": .45, "h": .8, "d": .45},
               "position": (x, .4, z), "yaw_rad": yaw} for i, (x, z, yaw) in
              enumerate([(2.65, 1.55, 0.0), (3.35, 1.55, 0.0), (2.65, 2.95, 3.1416), (3.35, 2.95, 3.1416)])]
    svc._save_room(pid, _room(objects=[table, *chairs]))
    main.app.dependency_overrides[main.get_service] = lambda: svc
    c = TestClient(main.app)
    zid = c.post(f"/api/projects/{pid}/zones", json={"purpose": "dining", "polygon_m": [[0, 0], [6, 0], [6, 4.5], [0, 4.5]]}).json()["zone_id"]
    return c, svc, pid, zid


def test_old_chairs_are_replaced_together_around_the_table(tmp_path):
    """검토에서 찾은 것: 의자를 하나씩 바꾸려 해서 남은 옛 의자와 겹치거나, 옛 의자마다 새 의자를 여럿 더했다."""
    c, svc, pid, zid = _dining(tmp_path)
    try:
        out = ask(c, pid, zid, "북유럽풍으로 가구까지 바꿔줘")
        assert out["type"] == "furniture_style" and out["proposals"], out.get("message")
        olds = {f"ch{i}" for i in range(4)}
        swapped = [p for p in out["proposals"] if any(o["category"] == "chair" for o in adds(p))]
        assert swapped, [p["summary"] for p in out["proposals"]]
        for prop in swapped:
            hidden = {o["object_id"] for o in prop["ops"] if o["op"] == "hide"}
            assert olds <= hidden, prop["summary"]
            assert 2 <= sum(o["category"] == "chair" for o in adds(prop)) <= 4, prop["summary"]
            assert "의자 4개" in prop["summary"], prop["summary"]
        r = c.post(f"/api/projects/{pid}/design/furniture/apply", json={"zone_id": zid, "ops": swapped[0]["ops"]})
        assert r.status_code == 200, r.text
    finally:
        main.app.dependency_overrides.clear()


def test_apply_only_takes_what_the_planner_could_propose(living, seen):
    """검토에서 찾은 것: 지금 자리(expect) 없이 보내거나, 같은 가구를 두 번 보내거나, 바꿀 수 없는 가구를 숨겨도 받았다."""
    c, svc, pid, zid = living
    prop = ask(c, pid, zid, "가구까지 이 느낌으로 바꿔줘", image=IMAGE)["proposals"][0]
    hide = next(o for o in prop["ops"] if o["op"] == "hide")
    before = svc.get_project(pid)
    no_expect = [{k: v for k, v in o.items() if k != "expect"} for o in prop["ops"]]
    twice = [hide, *prop["ops"]]
    lamp = {"object_id": "lamp1", "category": "lamp", "bbox_m": {"w": .4, "h": 1.5, "d": .4}, "position": (5.5, .75, 1.0), "yaw_rad": 0.0}
    svc._save_room(pid, _room(objects=[SOFA, TVSTAND, lamp]))
    not_ours = [{"op": "hide", "object_id": "lamp1", "expect": {"center_xz": [5.5, 1.0], "yaw_rad": 1.5708}}, *[o for o in prop["ops"] if o["op"] == "add"]]
    for ops in (no_expect, twice, not_ours):
        r = c.post(f"/api/projects/{pid}/design/furniture/apply", json={"zone_id": zid, "ops": ops})
        assert r.status_code in (409, 422), r.text
    assert svc.get_project(pid)["scene_state"] == before["scene_state"]
