"""The existing editor chat sends main_chat only for typed requests."""
import pytest

from tests.integration.test_furniture_style_flow import IMAGE, living


def ask(house, prompt, **context):
    client, _, pid, _ = house
    return client.post(f"/api/projects/{pid}/assist", json={"prompt": prompt, "main_chat": context})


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


def test_photo_and_survey_calls_keep_their_existing_path(living, monkeypatch):
    client, service, pid, _ = living
    monkeypatch.setattr(service, "assist", lambda *_, **kw: {"type": "legacy"})
    endpoint = f"/api/projects/{pid}/assist"
    assert client.post(endpoint, json={"prompt": "사용자 버튼"}).json()["type"] == "legacy"
    assert client.post(endpoint, json={"prompt": "이 사진처럼", "image": IMAGE,
                                      "main_chat": {}}).json()["type"] == "legacy"


def model_decision(action, **changes):
    from core.ai_main_hauni import Decision

    return Decision.model_validate({
        "action": action, "zone_id": None, "targets": [], "furniture": None,
        "right_cm": None, "forward_cm": None, "turn_deg": None, "design": None,
        "catalog": None, "query": None, "placement": None, "life": None, "cabinet": None,
        "combo": None, "message": None, **changes,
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
