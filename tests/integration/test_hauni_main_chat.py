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
