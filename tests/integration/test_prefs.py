"""가입 설문: 목적과 관심 가전을 계정에 저장해 첫 화면·제품 목록·집 설문이 편해진다 (지예, 2026-12-07).

답이 있거나 '나중에'를 누르면 계정에 prefs가 생기고, 없으면 아직 안 물어본 것이다.
"""
import re

import pytest
from fastapi.testclient import TestClient

from api import main
from core import google_auth
from core.service import Service

CLIENT_ID = "test-client.apps.googleusercontent.com"
ME = {"email": "ji@example.com", "password": "pass-1234-word", "name": "지예", "role": "customer"}


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("USE_BLENDER", "0")
    monkeypatch.setenv("GOOGLE_CLIENT_ID", CLIENT_ID)
    svc = Service(storage=tmp_path)
    main.app.dependency_overrides[main.get_service] = lambda: svc
    main.reset_login_limits()
    yield TestClient(main.app)
    main.app.dependency_overrides.clear()


def signup(c, **over):
    r = c.post("/api/auth/signup", json={**ME, **over})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}, r.json()["user"]


def test_new_account_has_not_been_asked_yet(client):
    auth, user = signup(client)

    assert "prefs" not in user
    assert "prefs" not in client.get("/api/auth/me", headers=auth).json()


def test_answers_are_kept_on_the_account(client):
    auth, _ = signup(client)

    r = client.put("/api/me/prefs", json={"purpose": "move", "interests": ["refrigerator", "dishwasher", "refrigerator"]},
                   headers=auth)

    assert r.status_code == 200, r.text
    assert r.json()["prefs"] == {"purpose": "move", "interests": ["refrigerator", "dishwasher"]}  # 같은 것은 한 번만
    again = client.post("/api/auth/login", json={"email": ME["email"], "password": ME["password"]}).json()
    assert again["user"]["prefs"]["purpose"] == "move"
    assert "pw" not in again["user"]


def test_skipping_is_remembered_so_it_is_not_asked_again(client):
    auth, _ = signup(client)

    r = client.put("/api/me/prefs", json={"purpose": None, "interests": []}, headers=auth)

    assert r.status_code == 200
    assert client.get("/api/auth/me", headers=auth).json()["prefs"] == {"purpose": None, "interests": []}


@pytest.mark.parametrize("body", [
    {"purpose": "world-domination", "interests": []},
    {"purpose": "move", "interests": ["spaceship"]},
    {"purpose": "move", "interests": [], "role": "admin"},
    {"purpose": "move", "interests": ["tv"] * 40},
])
def test_odd_answers_are_refused(client, body):
    auth, _ = signup(client)

    assert client.put("/api/me/prefs", json=body, headers=auth).status_code == 422


def test_needs_a_login(client):
    assert client.put("/api/me/prefs", json={"purpose": "move", "interests": []}).status_code == 401


def test_google_tells_the_web_when_it_just_made_the_account(client, monkeypatch):
    monkeypatch.setattr(google_auth, "fetch_tokeninfo", lambda credential: {
        "aud": CLIENT_ID, "iss": "https://accounts.google.com", "sub": "sub-" + credential, "email": credential,
        "email_verified": "true", "name": "구글 사람", "exp": "9999999999"})

    first = client.post("/api/auth/google", json={"credential": "new@gmail.com"}).json()
    second = client.post("/api/auth/google", json={"credential": "new@gmail.com"}).json()

    assert first["created"] is True and "prefs" not in first["user"]
    assert second["created"] is False


def test_every_appliance_the_screen_offers_is_accepted(client):
    # 화면의 가전 고르기(core.js CATEGORY_GROUP)에 있는 것은 모두 저장돼야 한다
    web = (main.config.ROOT / "apps" / "web" / "js" / "core.js").read_text(encoding="utf-8")
    block = web.split("export const CATEGORY_GROUP = [", 1)[1].split("];", 1)[0]
    offered = [c for group in re.findall(r"\[\"[a-z]+\", \"[^\"]+\", \[(.*?)\]\]", block) for c in re.findall(r"\"([a-z_]+)\"", group)]
    assert len(offered) > 20
    auth, _ = signup(client)

    r = client.put("/api/me/prefs", json={"purpose": "appliance", "interests": offered[:20]}, headers=auth)
    rest = client.put("/api/me/prefs", json={"purpose": "appliance", "interests": offered[20:]}, headers=auth)

    assert r.status_code == 200 and rest.status_code == 200, (r.text, rest.text)
