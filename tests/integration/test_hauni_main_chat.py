"""The main Hauni requests run through the model-selected editor path."""
import math

import pytest

from tests.integration.test_furniture_style_flow import IMAGE, living


def ask(house, prompt, **context):
    client, _, pid, _ = house
    return client.post(f"/api/projects/{pid}/assist", json={"prompt": prompt, "main_chat": context})


def test_main_finish_schema_offers_white_wood_as_a_style_choice():
    from core.ai_main_hauni import Decision
    from core.ai_reference import _gemini_schema

    schema = _gemini_schema(Decision.model_json_schema())
    style = schema["$defs"]["CurrentEdit"]["properties"]["style"]
    string_variants = [variant for variant in style["anyOf"] if variant.get("type") == "string"]
    assert len(string_variants) == 1
    assert {"white", "white_wood", "nordic"} <= set(string_variants[0]["enum"])


def test_typed_main_chat_uses_the_model_path_without_a_legacy_fallback(living, monkeypatch):
    _, service, pid, _ = living
    before = service.get_project(pid)

    def legacy(*args, **kwargs):
        pytest.fail("typed main chat went to the legacy parser")

    monkeypatch.setattr(service, "assist", legacy)
    reply = ask(living, "거실 소파를 좀 빼 줄래?")
    assert reply.status_code == 200
    assert reply.json()["type"] == "main_hauni"
    assert reply.json()["status"] == "retry"  # test fixture has no provider credentials
    assert service.get_project(pid) == before


def test_guided_photo_and_survey_keep_their_existing_path(living, monkeypatch):
    client, service, pid, _ = living
    monkeypatch.setattr(service, "assist", lambda *_, **kw: {"type": "legacy"})
    endpoint = f"/api/projects/{pid}/assist"
    assert client.post(endpoint, json={"prompt": "사용자 버튼"}).json()["type"] == "legacy"
    assert client.post(endpoint, json={"prompt": "이 사진처럼", "image": IMAGE,
                                      "design": {"area_first": True}}).json()["type"] == "legacy"


def model_decision(action, **changes):
    from core.ai_main_hauni import Decision

    return Decision.model_validate({
        "action": action, "zone_id": None, "targets": [], "use_focus": False, "bulk_scope": None,
        "right_cm": None, "forward_cm": None, "turn_deg": None, "current_edit": None, "design": None,
        "catalog": None, "query": None, "message": None, **changes,
    })


def execute(house, token):
    client, _, pid, _ = house
    return client.post(f"/api/projects/{pid}/assist/main/apply", json={"token": token})


@pytest.mark.parametrize("prompt", ["거실 소파를 치워줘", "거실의 푹신한 긴 의자를 잠깐 빼 둘래"])
def test_model_selects_furniture_and_removes_only_after_confirmation(living, monkeypatch, prompt):
    from core import ai_main_hauni

    _, service, pid, zone = living

    def decide(context, trace):
        assert context["request"] == prompt
        assert not context["explicit_targets"]
        sofa = next(row for row in context["targets"] if row["category"] == "sofa")
        assert sofa["zone_id"] == zone
        return model_decision("remove", zone_id=zone, targets=[sofa["ref"]])

    monkeypatch.setattr(ai_main_hauni, "decide", decide)
    before = service.get_project(pid)
    result = ask(living, prompt).json()
    assert result["status"] == "edit_confirmation", result
    assert result["edit_action"] == "remove"
    assert [target["id"] for target in result["targets"]] == ["sofa1"]
    assert service.get_project(pid) == before
    token = result["turn_token"]
    assert execute(living, token).json()["changed"]
    assert service.get_project(pid)["scene_state"]["hidden_objects"] == ["sofa1"]
    assert execute(living, token).status_code == 409
    service.assembly_undo(pid)
    assert not service.get_project(pid)["scene_state"].get("hidden_objects")


def test_changed_or_unauthorized_scene_cannot_use_a_saved_proposal(living, monkeypatch):
    from core import ai_main_hauni

    _, service, pid, zone = living
    monkeypatch.setattr(ai_main_hauni, "decide", lambda *_: model_decision(
        "remove", zone_id=zone, targets=["object:sofa1"],
    ))
    token = ask(living, "소파 치워줘").json()["turn_token"]
    monkeypatch.setenv("SHARE_GATE", "1")
    assert execute(living, token).status_code == 403
    monkeypatch.setenv("SHARE_GATE", "0")
    service.set_locked(pid, "sofa1")
    assert execute(living, token).status_code == 409
    assert not service.get_project(pid)["scene_state"].get("hidden_objects")


@pytest.mark.parametrize(("model_step", "expected"), [("construction", "construction"), ("appliances", "construction")])
def test_handoff_keeps_confirmed_appliances_and_uses_live_next_stage(living, monkeypatch, model_step, expected):
    from core import ai_main_hauni

    _, service, pid, zone = living
    service.db.put("zone", zone, {**service.get_zone(pid, zone), "purpose": "kitchen"}, parent=pid)
    fridge = next(p.sku for p in service.catalog.products if p.category == "refrigerator" and p.listed)

    def decide(context, trace):
        draft = context["drafts"][0]
        assert draft["appliances_confirmed"] and draft["skus"] == [fridge]
        assert draft["current_stage"] == "construction"
        return model_decision("design", zone_id=zone, design={"stage": model_step, "style": "nordic",
                              "construction": None, "priority": None})

    monkeypatch.setattr(ai_main_hauni, "decide", decide)
    before = service.get_project(pid)
    result = ask(living, "이미 고른 가전으로 주방 설계 이어서 해줘", drafts=[
        {"active": True, "zone_id": zone, "skus": [fridge], "appliances_confirmed": True,
         "furniture_review_started": True, "furniture_review_step": "construction"},
    ]).json()
    assert (result["status"], result["zone_id"], result["stage"]) == ("design_handoff", zone, expected)
    assert result["patch"] == {"finish": ["북유럽"]}
    assert service.get_project(pid) == before


def test_clarification_keeps_model_candidates_for_the_next_text_turn(living, monkeypatch):
    from core import ai_main_hauni

    answers = []

    def decide(context, trace):
        if not answers:
            answers.append(context)
            return model_decision("clarify", targets=["object:sofa1", "object:tv1"], message="어느 가구를 치울까요?")
        assert context["previous"]["targets"] == ["object:sofa1", "object:tv1"]
        return model_decision("remove", targets=["object:sofa1"])

    monkeypatch.setattr(ai_main_hauni, "decide", decide)
    first = ask(living, "가구를 치워줘").json()
    assert first["status"] == "clarify"
    second = ask(living, "앉는 쪽", previous_turn=first["turn_token"]).json()
    assert second["status"] == "edit_confirmation"
    assert [target["id"] for target in second["targets"]] == ["sofa1"]


def test_main_catalog_request_excludes_the_exact_capacity_boundary(living, monkeypatch):
    from core import ai_main_hauni

    _, service, _, _ = living
    fridge = next(p for p in service.catalog.products if p.category == "refrigerator" and p.listed)
    service.catalog.products = [
        fridge.model_copy(update={"sku": f"CAP{cap:g}", "name": f"냉장고 {cap:g} L",
                                  "options": {**fridge.options, "capacity_l": cap}})
        for cap in (599.0, 600.0, 600.5)
    ]
    monkeypatch.setattr(ai_main_hauni, "decide", lambda *_: model_decision(
        "catalog", catalog={
            "wants_products": True, "also_style": False, "category": "refrigerator",
            "capacity_min": 600, "capacity_min_exclusive": True,
        },
    ))
    data = ask(living, "600L 넘는 냉장고 찾아줘").json()
    assert [row["product"]["sku"] for row in data["items"]] == ["CAP600.5"]
    assert "600L 초과" in data["message"]


def test_main_catalog_uses_price_and_excludes_unknown_prices(living, monkeypatch):
    from core import ai_main_hauni

    _, service, _, _ = living
    dwr = next(p for p in service.catalog.products if p.category == "dishwasher" and p.listed)
    service.catalog.products = [dwr.model_copy(update={"sku": sku, "name": sku, "price_krw": price}) for sku, price in
                                [("MATCH", 2_000_000), ("EXPENSIVE", 2_000_001), ("UNKNOWN", None)]]
    catalog = {"wants_products": True, "also_style": False, "category": "dishwasher", "price_max": 2_000_000}
    monkeypatch.setattr(ai_main_hauni, "decide", lambda *_: model_decision("catalog", catalog=catalog))
    assert [row["product"]["sku"] for row in ask(living, "200만원 이하 식기세척기").json()["items"]] == ["MATCH"]
    monkeypatch.setattr(ai_main_hauni, "decide",
                        lambda *_: model_decision("catalog", catalog=catalog, query="EXPENSIVE"))
    assert not ask(living, "EXPENSIVE 검색, 200만원 이하면 보여줘").json()["items"]


def test_main_number_moves_one_placed_item_in_centimeters(living, monkeypatch):
    from core import ai_main_hauni

    _, service, pid, _ = living
    chair = service.place_at(pid, "decor:chair", [3.2, 1], snap=False, slot=False)["placement"]
    number = next(row["hash"] for row in service.elements(pid) if row["id"] == chair["placement_id"])
    before = service.get_project(pid)

    def decide(context, trace):
        assert context["explicit_targets"] == [f"placement:{chair['placement_id']}"]
        assert context["focused_target"]["point_editable"]
        return model_decision("move", use_focus=True, right_cm=-1)

    monkeypatch.setattr(ai_main_hauni, "decide", decide)
    proposal = ask(living, f"#{number} 왼쪽으로 1cm 옮겨줘").json()
    assert proposal["status"] == "edit_confirmation", proposal
    assert service.get_project(pid) == before
    assert execute(living, proposal["turn_token"]).json()["changed"]
    item = service.get_project(pid)["scene_state"]["placements"][0]
    assert item["placement_id"] == chair["placement_id"]
    yaw = chair["yaw_rad"]
    assert item["center_xz"] == pytest.approx([chair["center_xz"][0] - .01 * math.sin(yaw),
                                               chair["center_xz"][1] + .01 * math.cos(yaw)])


def test_one_pointed_target_cannot_be_expanded_to_a_second_object(living, monkeypatch):
    from core import ai_main_hauni

    _, service, pid, _ = living
    focus = next(row["hash"] for row in service.elements(pid) if row["id"] == "sofa1")
    before = service.get_project(pid)

    def decide(context, trace):
        assert context["focused_target"]["ref"] == "object:sofa1"
        return model_decision("move", use_focus=True, targets=["object:sofa1", "object:tv1"], right_cm=-30)

    monkeypatch.setattr(ai_main_hauni, "decide", decide)
    reply = ask(living, "왼쪽으로 30cm 옮겨줘", focus_hash=focus)
    assert reply.status_code == 200, reply.text
    assert reply.json()["status"] == "clarify"
    assert service.get_project(pid) == before


def test_number_cannot_edit_a_wall_even_if_model_selects_it(living, monkeypatch):
    from core import ai_main_hauni

    _, service, pid, _ = living
    wall = next(row for row in service.elements(pid) if row["kind"] == "wall")
    before = service.get_project(pid)
    monkeypatch.setattr(ai_main_hauni, "decide", lambda *_: model_decision(
        "move", use_focus=True, targets=[f"wall:{wall['id']}"], right_cm=-30,
    ))
    result = ask(living, f"#{wall['hash']} 왼쪽으로 30cm 옮겨줘").json()
    assert result["status"] == "blocked"
    assert execute(living, result["turn_token"]).status_code == 409
    assert service.get_project(pid) == before


@pytest.mark.parametrize(("scope", "scoped"), [("furniture", False), ("both", False), ("both", True)])
def test_main_clear_includes_builtins_and_fixed_structures(living, monkeypatch, scope, scoped):
    from core import ai_main_hauni
    from core.models import Opening, RoomObject

    _, svc, pid, zone = living
    room = svc.get_room(pid)
    fixed = RoomObject.model_validate({
        "object_id": "stair_fixture", "category": "stairs", "bbox_m": {"w": .8, "h": 2, "d": .8},
        "position": [2.1, 1, 1.8], "yaw_rad": 0,
    })
    opening = Opening(opening_id="wall_window", type="window", wall_id="w2",
                      offset_m=1, width_m=1, height_m=1.2, sill_m=1)
    svc._save_room(pid, room.model_copy(update={"objects": [*room.objects, fixed], "openings": [opening]}))
    cab = svc.add_cabinet(pid, "fridge", sku="G646GBB341", center_xz=[1.0, 3.7], yaw_rad=0)["placement"]["placement_id"]
    partition = svc.place_at(pid, "decor:partition", [2.8, 2.6], snap=False, slot=False)["placement"]["placement_id"]
    wall = svc.place_at(pid, "decor:wall", [5.0, 3.5], snap=False, slot=False)["placement"]["placement_id"]
    washer = svc.place_at(pid, "DEMO-WM-01", [5.2, 1.2], snap=False, slot=False)["placement"]["placement_id"]
    if scoped:
        svc.update_zone(pid, zone, polygon_m=[[0, 0], [3.4, 0], [3.4, 4.5], [0, 4.5]])
    room = svc.get_room(pid)
    before = svc.get_project(pid)
    child = next(item["placement_id"] for item in before["scene_state"]["placements"] if item.get("in_cab") == cab)
    monkeypatch.setattr(ai_main_hauni, "decide", lambda *_: model_decision(
        "bulk_remove", bulk_scope=scope, zone_id=zone if scoped else None,
    ))
    prompt = "가구 전체 치워줘" if scope == "furniture" else "가구와 가전 모두 치워줘"
    proposal = ask(living, prompt).json()
    assert proposal["status"] == "edit_confirmation", proposal
    picked = {row["id"] for row in proposal["targets"]}
    assert {cab, child, partition, fixed.object_id} <= picked
    assert "고정 구조물" in proposal["message"]
    assert (wall in picked) == (not scoped)
    assert opening.opening_id not in picked
    assert (washer in picked) == (scope == "both" and not scoped)
    assert svc.get_project(pid) == before
    assert execute(living, proposal["turn_token"]).json()["changed"]
    cleared = svc.get_project(pid)["scene_state"]
    remaining = {item["placement_id"] for item in cleared["placements"]}
    assert not remaining & {cab, child, partition}
    assert (wall in remaining) == scoped
    assert fixed.object_id in cleared["hidden_objects"]
    assert (washer in remaining) == (scope == "furniture" or scoped)
    assert svc.get_room(pid).walls == room.walls and svc.get_room(pid).openings == room.openings
    svc.assembly_undo(pid)
    restored = svc.get_project(pid)["scene_state"]
    assert restored["placements"] == before["scene_state"]["placements"]
    assert fixed.object_id not in restored.get("hidden_objects", [])


def test_main_bulk_confirm_clears_placed_and_scanned_furniture_and_appliances(living, monkeypatch):
    from core import ai_main_hauni

    _, service, pid, _ = living
    service.place_at(pid, "DEMO-WM-01", [1.0, 1.2], snap=False, slot=False)
    service.place_at(pid, "decor:chair", [4, 1.2], snap=False, slot=False)
    service.set_locked(pid, "sofa1")
    before = service.get_project(pid)
    walls_before = service.get_room(pid).walls
    monkeypatch.setattr(ai_main_hauni, "decide", lambda *_: model_decision("bulk_remove", bulk_scope="both"))
    blocked = ask(living, "가구랑 가전을 다 치워줘").json()
    assert blocked["status"] == "blocked"
    assert "잠금" in blocked["message"]
    assert service.get_project(pid) == before

    service.set_locked(pid, "sofa1", False)
    before = service.get_project(pid)
    proposal = ask(living, "가구랑 가전을 다 치워줘").json()
    assert proposal["status"] == "edit_confirmation", proposal
    assert proposal["edit_action"] == "bulk_remove"
    assert {"sofa1", "tv1"} <= {row["id"] for row in proposal["targets"]}
    assert all(row["kind"] in {"object", "placement"} for row in proposal["targets"])
    assert service.get_project(pid) == before
    assert execute(living, proposal["turn_token"]).json()["changed"]
    state = service.get_project(pid)["scene_state"]
    assert {"sofa1", "tv1"} <= set(state["hidden_objects"])
    assert not state["placements"]
    assert service.get_room(pid).walls == walls_before
    service.assembly_undo(pid)
    restored = service.get_project(pid)["scene_state"]
    assert restored["placements"] == before["scene_state"]["placements"]
    assert not restored.get("hidden_objects")


@pytest.mark.parametrize("guided", [False, True])
def test_appliance_clear_removes_fixed_appliances_and_keeps_the_draft_and_cabinets(living, monkeypatch, guided):
    from core import ai_main_hauni
    from core.models import RoomObject

    client, svc, pid, zone = living
    cabinet = svc.add_cabinet(pid, "fridge", sku="G646GBB341", center_xz=[1.0, 3.7], yaw_rad=0)["placement"]["placement_id"]
    washer = svc.place_at(pid, "DEMO-WM-01", [5.15, 1.2], snap=False, slot=False)["placement"]["placement_id"]
    room = svc.get_room(pid)
    oven = RoomObject.model_validate({
        "object_id": "scan_oven", "category": "oven", "bbox_m": {"w": .6, "h": .6, "d": .55},
        "position": [1.8, 1.2, 3.9], "yaw_rad": 0,
    })
    svc._save_room(pid, room.model_copy(update={"objects": [*room.objects, oven]}))
    if guided:
        svc.update_zone(pid, zone, polygon_m=[[0, 0], [3.4, 0], [3.4, 4.5], [0, 4.5]])
    project = svc.get_project(pid)
    state = project["scene_state"]
    inside = next(item["placement_id"] for item in state["placements"] if item.get("in_cab") == cabinet)
    planned = [{"sku": "G646GBB341", "category": "refrigerator"}]
    home = svc._home(project)
    home["profile"]["planned"] = planned
    home["owned"].append({"id": "owned_oven", "category": "oven", "keep": True, "object_id": oven.object_id,
                          "place": {"center_xz": [1.8, 3.9], "yaw_rad": 0, "zone_id": zone}})
    state["home"] = home
    svc._save_project(project)
    monkeypatch.setenv("HAUNI_LLM_DESIGN_DEV", "0")

    def decide(context, _):
        if guided:
            assert context["guided_clear_zone"]["zone_id"] == zone
        return model_decision("bulk_remove", bulk_scope="appliances")

    monkeypatch.setattr(ai_main_hauni, "decide", decide)
    draft = {"area_first": True, "scope": "space", "zone_id": zone, "skus": ["G646GBB341"]}
    payload = {"design": draft, "design_text": {}} if guided else {"main_chat": {}}

    def send():
        res = client.post(f"/api/projects/{pid}/assist", json={
            "prompt": "고정된 가전도 전부 치워줘", **payload,
        })
        assert res.status_code == 200, res.text
        return res.json()

    svc.set_locked(pid, inside)
    locked = svc.get_project(pid)
    assert send()["status"] == "blocked"
    assert svc.get_project(pid) == locked
    svc.set_locked(pid, inside, False)
    before = svc.get_project(pid)["scene_state"]
    pending = send()
    assert pending.get("guided_clear", False) == guided
    assert (pending["status"], pending["bulk_scope"]) == ("edit_confirmation", "appliances"), pending
    assert {inside, oven.object_id} <= {row["id"] for row in pending["targets"]}
    assert svc.get_project(pid)["scene_state"] == before
    applied = execute(living, pending["turn_token"])
    assert applied.status_code == 200, applied.text
    after = applied.json()["scene_state"]
    ids = {row["placement_id"] for row in after["placements"]}
    assert cabinet in ids and inside not in ids
    assert (washer in ids) == guided
    assert oven.object_id in after["hidden_objects"] and "sofa1" not in after["hidden_objects"]
    assert after["home"]["profile"]["planned"] == planned
    assert after["home"]["owned"][0]["id"] == "owned_oven" and after["home"]["owned"][0]["place"] is None
    svc.assembly_undo(pid)
    restored = svc.get_project(pid)["scene_state"]
    assert restored["placements"] == before["placements"]
    assert restored["home"] == before["home"]
    assert oven.object_id not in restored.get("hidden_objects", ())


def test_main_photo_failure_keeps_project_and_does_not_call_legacy(living, monkeypatch):
    client, service, pid, _ = living
    before = service.get_project(pid)
    monkeypatch.setattr(service, "_read_photo", lambda *_, **kw: None)

    def legacy(*args, **kwargs):
        pytest.fail("main photo went to the legacy parser")

    monkeypatch.setattr(service, "assist", legacy)
    result = client.post(f"/api/projects/{pid}/assist", json={
        "prompt": "이 사진 분위기로 바꿔줘", "image": IMAGE, "main_chat": {},
    })
    assert result.status_code == 200, result.text
    assert result.json()["status"] == "retry"
    assert service.get_project(pid) == before


@pytest.mark.parametrize(("prompt", "whole_house"), [
    ("이 사진처럼 전체 분위기만 바꿔줘", True),
    ("거실 벽지만 이 사진처럼 바꿔줘", False),
])
def test_main_photo_proposes_current_finish_without_using_guided_photo(living, monkeypatch, prompt, whole_house):
    from core import ai_main_hauni

    client, service, pid, zone = living
    before = service.get_project(pid)
    scoped_zone = None if whole_house else zone
    reference = {"colorPalette": ["#f6f5f1"], "materialPreferences": {"wall": {"hex": "#f6f5f1"}},
                 "confidence": .9}
    monkeypatch.setattr(service, "_read_photo", lambda *_, **kw: reference)

    def decide(context, trace):
        assert context["reference_appearance"]["colorPalette"] == ["#f6f5f1"]
        assert "data:image" not in repr(context)
        assert context["drafts"][0]["active"] and context["drafts"][0]["zone_id"] == zone
        return model_decision("current_style", zone_id=scoped_zone, current_edit={"surfaces": ["wall"]})

    def build(candidate_pid, action, payload, *, version, commit=False):
        assert (candidate_pid, action, version, commit) == (pid, "current_style", before["version"], False)
        assert payload == {"style": None, "surfaces": ["wall"], "zone_id": scoped_zone, "reference_analysis": reference}
        return {"can_apply": True, "scene_state": before["scene_state"], "message": "마감 미리보기"}

    monkeypatch.setattr(ai_main_hauni, "decide", decide)
    monkeypatch.setattr(service, "_main_current_edit", build, raising=False)
    result = client.post(f"/api/projects/{pid}/assist", json={
        "prompt": prompt, "image": IMAGE,
        "main_chat": {"drafts": [{"zone_id": zone, "active": True}]},
    })
    assert result.status_code == 200, result.text
    assert result.json()["status"] == "preview"
    assert service.get_project(pid) == before


@pytest.mark.parametrize(("prompt", "initial_edit", "finished_surfaces"), [
    ("“이 사진처럼 전체 분위기만 바꿔줘”", None, ["cabinet", "door", "wall", "floor"]),
    ("거실 벽지만 이 사진처럼", {"surfaces": []}, ["wall"]),
    ("이 사진 분위기로 바꿔줘", None, None),
])
def test_photo_finish_recovers_surface_selection_when_model_omits_it(
        living, monkeypatch, prompt, initial_edit, finished_surfaces):
    from core import ai_main_hauni

    client, service, pid, zone = living
    before = service.get_project(pid)
    scoped_zone = zone if finished_surfaces == ["wall"] else None
    reference = {"colorPalette": ["#f6f5f1"], "materialPreferences": {"wall": "#f6f5f1"}}
    monkeypatch.setattr(service, "_read_photo", lambda *_, **kw: reference)
    monkeypatch.setattr(ai_main_hauni, "decide", lambda *_: model_decision(
        "current_style", zone_id=scoped_zone, current_edit=initial_edit,
    ))
    attempt_traces = []

    def recover(context, trace, schema, system, channel, timeout_key, *, phase):
        assert context == {"request": prompt}
        assert (channel, phase) == ("main_hauni", "photo_surfaces")
        attempt_traces.append(trace)
        if finished_surfaces is None:
            raise ai_main_hauni.ModelFailed
        return schema.model_validate({"surfaces": finished_surfaces})

    def build(candidate_pid, action, payload, *, version, commit=False):
        assert finished_surfaces is not None
        assert (candidate_pid, action, version, commit) == (pid, "current_style", before["version"], False)
        assert payload == {"style": None, "surfaces": finished_surfaces, "zone_id": scoped_zone,
                           "reference_analysis": reference}
        return {"can_apply": True, "scene_state": before["scene_state"], "message": "사진 마감 미리보기"}

    monkeypatch.setattr(ai_main_hauni, "read_decision", recover)
    monkeypatch.setattr(service, "_main_current_edit", build)
    data = client.post(f"/api/projects/{pid}/assist", json={
        "prompt": prompt, "image": IMAGE, "main_chat": {},
    }).json()
    assert attempt_traces == [data["trace_id"]]
    assert data["status"] == ("preview" if finished_surfaces is not None else "retry")
    assert service.get_project(pid) == before


def _photo_floor(tone):
    from recommender.style_ref import DetailPreferences, Materials, ReferenceAnalysis

    return ReferenceAnalysis(
        referenceId="photo", title="검수용 마감",
        materialPreferences=Materials(floor=tone),
        detailPreferences=DetailPreferences(floor_kind="wood"),
    ).model_dump()


def test_repeat_photo_keeps_first_preview_finishes_after_service_restart(living, monkeypatch):
    from core import ai_main_hauni
    from core.service import Service
    from core.service_main_hauni import PHOTO_FINISH_KIND

    client, service, pid, _ = living
    prompt = "이 사진처럼 전체 분위기 바꿔줘"
    before = service.get_project(pid)
    monkeypatch.setattr(service, "_read_photo", lambda *_, **__: _photo_floor("#E5DCC3"))
    monkeypatch.setattr(ai_main_hauni, "decide", lambda *_: model_decision(
        "current_style", current_edit={"surfaces": ["floor"]},
    ))
    first = client.post(f"/api/projects/{pid}/assist", json={
        "prompt": prompt, "image": IMAGE, "main_chat": {},
    }).json()
    assert first["status"] == "preview"
    assert service.get_project(pid) == before
    assert execute(living, first["turn_token"]).json()["changed"]
    service.assembly_undo(pid)
    placed = service.place_at(pid, "decor:chair", [1.3, 1.3], snap=False, slot=False)["placement"]
    current = service.get_project(pid)

    reopened = Service(storage=service.root)

    def unexpected_model(*_, **__):
        pytest.fail("the same photo and request called a model again after reopening the service")

    monkeypatch.setattr(reopened, "_read_photo", unexpected_model)
    monkeypatch.setattr(ai_main_hauni, "decide", unexpected_model)
    repeated = reopened.main_chat_turn(pid, f"  {prompt}  ", {}, image=IMAGE)
    assert repeated["status"] == "preview"
    assert repeated["scene_state"]["finish_ids"] == first["scene_state"]["finish_ids"]
    assert repeated["turn_token"] != first["turn_token"]
    assert placed in repeated["scene_state"]["placements"]
    assert reopened.get_project(pid) == current
    recipe, = reopened.db.list(PHOTO_FINISH_KIND, parent=pid)
    assert set(recipe) == {"zone_id", "style", "surfaces", "reference_analysis"}
    assert set(recipe["reference_analysis"]) == {"referenceId", "title", "materialPreferences", "detailPreferences"}
    reopened.delete_project(pid, None, share_token=current["share_token"])
    assert reopened.db.list(PHOTO_FINISH_KIND, parent=pid) == []


def test_concurrent_photo_previews_use_the_first_saved_finish_recipe(living, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    from core import ai_main_hauni

    _, service, pid, _ = living
    before = service.get_project(pid)
    ready = Barrier(2, timeout=10)
    tones = iter(["#E5DCC3", "#5C3A20"])

    def observe(*_, **__):
        tone = next(tones)
        ready.wait()
        return _photo_floor(tone)

    monkeypatch.setattr(service, "_read_photo", observe)
    monkeypatch.setattr(ai_main_hauni, "decide", lambda *_: model_decision(
        "current_style", current_edit={"surfaces": ["floor"]},
    ))

    def run():
        return service.main_chat_turn(pid, "이 사진처럼 바닥만 바꿔줘", {}, image=IMAGE)

    with ThreadPoolExecutor(max_workers=2) as jobs:
        first, second = [job.result() for job in (jobs.submit(run), jobs.submit(run))]
    assert first["status"] == second["status"] == "preview"
    assert first["scene_state"]["finish_ids"] == second["scene_state"]["finish_ids"]
    assert service.get_project(pid) == before


def test_photo_handoff_carries_style_and_keeps_confirmed_appliances(living, monkeypatch):
    from core import ai_main_hauni

    client, service, pid, zone = living
    service.db.put("zone", zone, {**service.get_zone(pid, zone), "purpose": "kitchen"}, parent=pid)
    sku = next(prod.sku for prod in service.catalog.products if prod.category == "refrigerator" and prod.listed)
    before = service.get_project(pid)
    monkeypatch.setattr(service, "_read_photo", lambda *_, **__: {
        "colorPalette": ["#f6f5f1", "#c0a487"], "confidence": .9, "layoutPreferences": {"primary": "island"},
        "appliancePreferences": ["oven"],
    })

    def decide(context, trace):
        observed = context["reference_appearance"]
        assert observed["colorPalette"] == ["#f6f5f1", "#c0a487"]
        assert "layoutPreferences" not in observed and "appliancePreferences" not in observed
        draft = context["drafts"][0]
        assert draft["current_stage"] == "finish" and draft["skus"] == [sku]
        return model_decision("design", zone_id=zone, design={"stage": "finish", "style": "nordic",
                              "construction": None, "priority": None})

    monkeypatch.setattr(ai_main_hauni, "decide", decide)
    result = client.post(f"/api/projects/{pid}/assist", json={
        "prompt": "이 사진 느낌으로 집에 맞는 빌트인 배치까지 설계하고 싶어", "image": IMAGE,
        "main_chat": {"drafts": [{"active": True, "zone_id": zone, "skus": [sku], "appliances_confirmed": True,
                                  "furniture_review_started": True, "furniture_review_step": "finish", "construction": "keep"}]},
    }).json()
    assert (result["status"], result["stage"], result["zone_id"]) == ("design_handoff", "finish", zone)
    assert result["patch"] == {"finish": ["북유럽"]}
    assert service.get_project(pid) == before


def test_unrequested_main_capabilities_do_not_run_other_tools(living, monkeypatch):
    from core import ai_main_hauni

    _, service, pid, _ = living
    monkeypatch.setattr(ai_main_hauni, "decide", lambda *_: model_decision("unsupported"))
    before = service.get_project(pid)
    reply = ask(living, "현관 출입문을 직접 열어 줘").json()
    assert reply["status"] == "unsupported"
    assert execute(living, reply["turn_token"]).status_code == 409
    assert service.get_project(pid) == before
