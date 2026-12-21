"""The editor's free-text channel. Provider calls in this file are simulated."""
import pytest

from api import main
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
