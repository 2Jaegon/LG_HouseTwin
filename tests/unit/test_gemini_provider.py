"""Gemini 키로도 도면 읽기·하우니가 돈다 (OpenAI 호환 주소로 같은 openai 라이브러리를 쓴다)."""
from types import SimpleNamespace

import pytest

from core.ai_style import StyleIntent

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"


class FakeChat:
    """chat.completions.parse만 흉내 낸다. 보낸 값을 남긴다."""

    def __init__(self, parsed):
        self.sent, self._parsed = None, parsed
        self.chat = SimpleNamespace(completions=SimpleNamespace(parse=self._parse))

    def _parse(self, **kw):
        self.sent = kw
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(parsed=self._parsed, refusal=None))])


@pytest.fixture
def only_gemini(monkeypatch):
    for k in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "STYLE_AI_PROVIDER", "REF_AI_PROVIDER"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("GEMINI_API_KEY", "gm-test")


def test_gemini_key_alone_turns_ai_on(only_gemini):
    from core.ai_style import pick_provider
    assert pick_provider() == "gemini"


def test_existing_keys_keep_their_order(only_gemini, monkeypatch):
    from core.ai_style import pick_provider
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    assert pick_provider() == "openai"  # 키가 여럿이면 예전처럼 Claude > OpenAI > Gemini
    monkeypatch.setenv("STYLE_AI_PROVIDER", "gemini")  # OpenAI 크레딧이 없을 때처럼 골라 쓸 수 있다
    assert pick_provider() == "gemini"


def test_gemini_client_points_at_the_compatible_address(only_gemini):
    from core.ai_style import chat_client
    c = chat_client("gemini", timeout=5, max_retries=0)
    assert str(c.base_url) == GEMINI_URL
    assert c.api_key == "gm-test"
    assert hasattr(c.chat.completions, "parse")


def _overloaded():
    import httpx
    import openai
    req = httpx.Request("POST", GEMINI_URL + "chat/completions")
    return openai.InternalServerError("Error code: 503", response=httpx.Response(503, request=req), body=None)


class FlakyChat(FakeChat):
    """처음 모델은 503(혼잡)을 내고, 다른 모델이면 답한다."""

    def __init__(self, parsed, busy_model):
        super().__init__(parsed)
        self.models, self._busy = [], busy_model

    def _parse(self, **kw):
        self.models.append(kw["model"])
        if kw["model"] == self._busy:
            raise _overloaded()
        return super()._parse(**kw)


def test_busy_gemini_model_falls_back_to_the_light_one(only_gemini):
    """.env로 큰 모델을 골라도 혼잡하면 가벼운 모델로 한 번 더 보낸다."""
    from core.ai_style import GEMINI_FALLBACK_MODEL, GeminiChat
    big = "gemini-3.8-flash"
    want = StyleIntent(palette=["#FFFFFF"], materials=["white"], summary="화이트")
    raw = FlakyChat(want, busy_model=big)
    got = GeminiChat(raw).chat.completions.parse(model=big, messages=[], response_format=StyleIntent)
    assert got.choices[0].message.parsed == want
    assert raw.models == [big, GEMINI_FALLBACK_MODEL]


def test_defaults_use_the_fast_model(only_gemini):
    """무료 등급 큰 모델은 혼잡하면 2분씩 기다린다. 가벼운 모델이 집도면.jpg를 7초에 치수대로 읽었다 (2026-12-06)."""
    from core.ai_style import GEMINI_FALLBACK_MODEL, GEMINI_MODEL
    from core.plan_read import PLAN_GEMINI_MODEL
    assert GEMINI_MODEL == PLAN_GEMINI_MODEL == GEMINI_FALLBACK_MODEL


def test_fallback_model_failing_too_is_reported(only_gemini):
    from core.ai_style import GEMINI_FALLBACK_MODEL, GeminiChat
    raw = FlakyChat(None, busy_model=GEMINI_FALLBACK_MODEL)
    with pytest.raises(Exception):
        GeminiChat(raw).chat.completions.parse(model=GEMINI_FALLBACK_MODEL, messages=[], response_format=StyleIntent)
    assert raw.models == [GEMINI_FALLBACK_MODEL]  # 같은 모델로 또 보내지 않는다


def test_style_goes_to_gemini_with_its_model(only_gemini):
    from core.ai_style import GEMINI_MODEL, interpret_with_openai
    want = StyleIntent(palette=["#E6E3DE"], materials=["stone"], summary="대리석")
    c = FakeChat(want)
    got = interpret_with_openai("대리석 바닥", client=c, provider="gemini")
    assert got.engine == "gemini"
    assert c.sent["model"] == GEMINI_MODEL
    assert c.sent["response_format"] is StyleIntent
    assert c.sent.get("reasoning_effort") != "minimal"  # Gemini 3·4는 minimal을 거절하는 모델이 있다


def test_style_picks_gemini_by_itself(only_gemini, monkeypatch):
    import core.ai_style as m
    want = StyleIntent(palette=["#FFFFFF"], materials=["white"], summary="화이트")
    c = FakeChat(want)
    monkeypatch.setattr(m, "chat_client", lambda provider, **kw: c)
    assert m.interpret_style("화이트").engine == "gemini"


def test_products_go_to_gemini(only_gemini, monkeypatch):
    import core.ai_products as m
    from core.ai_style import GEMINI_MODEL
    c = FakeChat(m.ProductIntent(wants_products=True, also_style=False, category="refrigerator"))
    monkeypatch.setattr(m, "chat_client", lambda provider, **kw: c)
    got = m.interpret_products("냉장고 보여줘")
    assert got.engine == "gemini" and c.sent["model"] == GEMINI_MODEL


def test_life_story_goes_to_gemini(only_gemini, monkeypatch):
    import core.ai_life as m
    from core.ai_style import GEMINI_MODEL
    c = FakeChat(m.LifeFacts(people=4, baby=False, lots_of_food=False, kimchi=None, dual_income=False, pet=False))
    monkeypatch.setattr(m, "chat_client", lambda provider, **kw: c)
    life, engine = m.read_life("네 식구예요")
    assert engine == "gemini" and life.people == 4 and c.sent["model"] == GEMINI_MODEL


def test_combo_ideas_go_to_gemini(only_gemini, monkeypatch):
    import core.combos as m
    from core.ai_style import GEMINI_MODEL
    c = FakeChat(None)
    monkeypatch.setattr(m, "chat_client", lambda provider, **kw: c)
    m.ask_ideas("밝은 주방")
    assert c.sent["model"] == GEMINI_MODEL


def test_plan_image_goes_to_gemini_as_a_data_url(only_gemini):
    from core.plan_read import PLAN_GEMINI_MODEL, read_plan
    from worker.plan_room import PlanRead, PlanWall
    plan = PlanRead(readable=True, scale_from="dimensions", walls=[PlanWall(x1=0, y1=0, x2=3000, y2=0)])
    c = FakeChat(plan)
    assert read_plan(b"\x89PNG", "image/png", "a.png", client=c, provider="gemini") == plan
    part = c.sent["messages"][1]["content"][0]
    assert part["type"] == "image_url" and part["image_url"]["url"].startswith("data:image/png;base64,")
    assert c.sent["model"] == PLAN_GEMINI_MODEL


def test_plan_reading_builds_a_gemini_client(only_gemini, monkeypatch):
    import core.plan_read as m
    made = {}

    def fake_client(provider, **kw):
        made["provider"] = provider
        raise RuntimeError("no network in tests")

    monkeypatch.setattr(m, "chat_client", fake_client)
    with pytest.raises(m.PlanReadError):
        m.read_plan(b"x", "image/png")
    assert made["provider"] == "gemini"


def test_reference_photo_can_use_gemini(only_gemini):
    from core import ai_reference
    st = ai_reference.status()
    assert st["available"] and st["provider"] == "gemini" and st["model"].startswith("gemini")
