"""The editor's free-text channel. Provider calls in this file are simulated."""
import pytest

from tests.integration.test_furniture_style_flow import IMAGE, SOFA, TVSTAND, _room, living

TABLE = {"object_id": "table1", "category": "table", "bbox_m": {"w": .85, "h": .4, "d": .55},
         "position": (3.0, .2, 2.6), "yaw_rad": 0.0}
FIRST = "거실은 북유럽풍으로, 소파는 그대로 두고 테이블만 바꿔줘"
SECOND = "아까 그 안에서 테이블은 원래 걸 쓰고, 대신 조명만 바꿔줘"


def post_turn(house, prompt=FIRST, previous=None, **extra):
    client, _, pid, zone = house
    return client.post(f"/api/projects/{pid}/assist", json={
        "prompt": prompt, "design": {"area_first": True, "scope": "space", "zone_id": zone},
        "design_text": {"previous_turn": previous}, **extra,
    })


def post_proposal(house, action, token, **extra):
    client, _, pid, _ = house
    return client.post(f"/api/projects/{pid}/design/text/{action}", json={"token": token}, **extra)


def test_design_text_disabled_by_default(living, monkeypatch):
    monkeypatch.delenv("HAUNI_LLM_DESIGN_DEV", raising=False)
    typed = post_turn(living)
    ordinary = post_turn(living, design_text=None)
    assert typed.status_code == ordinary.status_code == 200
    assert typed.json() == ordinary.json()
    assert typed.json()["type"] != "design_text"


def test_enabled_preserves_photo_and_button_routes(living, monkeypatch):
    monkeypatch.setenv("HAUNI_LLM_DESIGN_DEV", "1")
    for extra in ({"design_text": None}, {"image": IMAGE}):
        result = post_turn(living, **extra)
        assert result.status_code == 200
        assert result.json()["type"] != "design_text"


def test_provider_failure_does_not_fall_back_or_change_draft(living, monkeypatch):
    monkeypatch.setenv("HAUNI_LLM_DESIGN_DEV", "1")
    _, service, pid, _ = living
    before = service.get_project(pid)
    result = post_turn(living)
    assert result.status_code == 200
    assert result.json()["type"] == "design_text"
    assert result.json()["status"] == "retry"
    assert "engine" not in result.json()
    assert service.get_project(pid) == before


def test_free_input_and_proposals_require_existing_project_permission(living, monkeypatch):
    monkeypatch.setenv("HAUNI_LLM_DESIGN_DEV", "1")
    monkeypatch.setenv("SHARE_GATE", "1")
    assert post_turn(living).status_code == 403
    assert post_proposal(living, "preview", "invalid").status_code == 403
    assert post_proposal(living, "apply", "invalid").status_code == 403


def model_plan(operations=(), *, continue_previous=False, **kw):
    from core.ai_design_text import Decision

    return Decision.model_validate({
        "next": "plan", "style": "nordic", "operations": list(operations), "finishes": [],
        "continue_previous": continue_previous, "finish_look": None, "priority": None,
        "catalog_category": None, "catalog_query": None, "confirm": None, **kw,
    })


def operation(action, target=None, category=None, sku=None):
    return {"action": action, "target_id": target, "category": category, "product_id": sku}


@pytest.fixture
def furnished(living, monkeypatch):
    monkeypatch.setenv("HAUNI_LLM_DESIGN_DEV", "1")
    client, service, pid, zone = living
    service._save_room(pid, _room(objects=[SOFA, TVSTAND, TABLE]))
    service.update_zone(pid, zone, polygon_m=[[0, 0], [4.9, 0], [4.9, 4.5], [0, 4.5]])
    service.create_zone(pid, "bedroom", [[5, 0], [6, 0], [6, 4.5], [5, 4.5]])
    return client, service, pid, zone


def test_two_turns_keep_room_finishes_when_restoring_table_and_replacing_light(furnished, monkeypatch, caplog):
    from core import ai_design_text

    _, service, pid, zone = furnished
    calls = []

    def decide(context, trace, *, retry=False):
        assert not retry
        calls.append(context)
        if len(calls) == 1:
            assert {"sofa1", "table1"} <= {r["id"] for r in context["targets"]}
            assert context["zone"]["id"] == zone
            return model_plan([operation("keep", "sofa1"), operation("replace", "table1")],
                              finishes=["wall", "floor"])
        assert context["previous"]["operations"][1]["target_id"] == "table1"
        assert set(context["previous"]["finishes"]) == {"wall", "floor"}
        return model_plan([operation("restore", "table1"), operation("add", category="light")],
                          continue_previous=True, style=None)

    monkeypatch.setattr(ai_design_text, "decide", decide)
    before = service.get_project(pid)
    zones = service.list_zones(pid)
    with caplog.at_level("INFO", logger="core.service_design_text"):
        first = post_turn(furnished).json()
        assert first["status"] == "ready", first
        r1 = post_proposal(furnished, "preview", first["turn_token"])
        assert r1.status_code == 200, r1.text
        first_preview = r1.json()["scene_state"]
        assert first_preview["hidden_objects"] == ["table1"]
        for kind, key in (("wall", "room_finishes"), ("floor", "room_floors")):
            assert set(first_preview[key]) == {zone}
            ranked = service._design_finishes("nordic", [])[kind]
            assert first_preview[key][zone] == {"id": ranked["id"], "tone": ranked["tone"]}
        assert service.get_project(pid) == before

        second = post_turn(furnished, SECOND, first["turn_token"]).json()
        assert second["status"] == "ready", second
        assert any("현장" in s for s in second["unknowns"])
        token = second["turn_token"]
        r2 = post_proposal(furnished, "preview", token)
        assert r2.status_code == 200, r2.text
        preview = r2.json()["scene_state"]
        assert not preview["hidden_objects"]
        assert preview["placements"] == before["scene_state"]["placements"]
        assert len(preview["ceiling_lights"]) == 1
        assert preview["room_finishes"] == first_preview["room_finishes"]
        assert preview["room_floors"] == first_preview["room_floors"]
        assert service.get_project(pid) == before

        applied = post_proposal(furnished, "apply", token)
        assert applied.status_code == 200, applied.text
        saved = service.get_project(pid)["scene_state"]
        assert len(saved["ceiling_lights"]) == 1
        assert saved["room_finishes"] == first_preview["room_finishes"]
        assert saved["room_floors"] == first_preview["room_floors"]
        assert service.list_zones(pid) == zones
        assert not saved["hidden_objects"]
        assert post_proposal(furnished, "apply", token).status_code == 409
    assert "work=preview result=ok" in caplog.text
    assert "work=apply result=ok" in caplog.text
    assert all(private not in caplog.text for private in (FIRST, SECOND, "table1", token, pid))


def test_replan_uses_actual_blockers_without_altering_constraints(furnished, monkeypatch):
    from core import ai_design_text

    _, service, pid, _ = furnished
    plan = service.design_furniture_plan
    attempts = []
    blocker = {"code": "walkway", "message": "지정된 통로와 겹쳐요", "target_id": "table1"}

    def try_plan(pid, zone, operations, style, **kw):
        attempts.append((operations, style, kw))
        if not kw["alternative"]:
            return {"proposals": [], "blockers": [blocker], "unknowns": []}
        return plan(pid, zone, operations, style, **kw)

    def decide(context, trace, *, retry=False):
        if not retry:
            return model_plan([operation("replace", "table1")])
        assert context["blockers"] == [blocker]
        return ai_design_text.RetryDecision(try_alternative=True)

    monkeypatch.setattr(service, "design_furniture_plan", try_plan)
    monkeypatch.setattr(ai_design_text, "decide", decide)
    before = service.get_project(pid)
    outcome = post_turn(furnished).json()
    assert outcome["status"] == "ready", outcome
    a, b = attempts
    assert a[:2] == b[:2]
    assert a[2]["finishes"] == b[2]["finishes"]
    assert [a[2]["alternative"], b[2]["alternative"]] == [False, True]
    assert service.get_project(pid) == before


@pytest.mark.parametrize(("action", "target", "sku", "expected"), [
    ("replace", "sofa1", None, "confirmation"),
    ("replace", "other-area-table", None, "confirmation"),
    ("replace", "table1", "MODEL-DOES-NOT-EXIST", "blocked"),
])
def test_scope_lock_and_catalog_validation(furnished, monkeypatch, action, target, sku, expected):
    from core import ai_design_text

    _, service, pid, _ = furnished
    service.set_locked(pid, "sofa1")
    monkeypatch.setattr(ai_design_text, "decide", lambda *_: model_plan([operation(action, target, sku=sku)]))
    before = service.get_project(pid)
    outcome = post_turn(furnished, FIRST if not sku else f"{sku} 테이블로 바꿔줘").json()
    assert outcome["status"] == expected, outcome
    assert "proposals" not in outcome
    assert service.get_project(pid) == before


def test_proposal_rejects_live_changes_and_off_switch(furnished, monkeypatch):
    from core import ai_design_text

    _, service, pid, _ = furnished
    monkeypatch.setattr(ai_design_text, "decide", lambda *_: model_plan([operation("replace", "table1")]))
    out = post_turn(furnished).json()
    token = out["turn_token"]
    assert post_proposal(furnished, "preview", token).status_code == 200
    service.set_locked(pid, "table1")
    before = service.get_project(pid)
    assert post_proposal(furnished, "apply", token).status_code == 409
    assert service.get_project(pid) == before
    monkeypatch.setenv("HAUNI_LLM_DESIGN_DEV", "0")
    assert post_proposal(furnished, "preview", token).status_code == 404
    assert post_turn(furnished).json()["type"] != "design_text"


def test_catalog_step_with_explicit_model_edits_produces_a_verified_proposal(furnished, monkeypatch):
    from core import ai_design_text

    monkeypatch.setattr(ai_design_text, "decide", lambda *_: model_plan(
        [operation("keep", "sofa1"), operation("replace", "table1")], next="catalog",
    ))
    result = post_turn(furnished, "쇼파 손대지 말고 낮은 탁자만 다른 것으로 골라줘").json()
    assert result["status"] == "ready", result
    preview = post_proposal(furnished, "preview", result["turn_token"])
    assert preview.status_code == 200, preview.text
    scene = preview.json()["scene_state"]
    assert scene["hidden_objects"] == ["table1"]
    assert not scene.get("room_finishes")
    assert not scene.get("room_floors")
