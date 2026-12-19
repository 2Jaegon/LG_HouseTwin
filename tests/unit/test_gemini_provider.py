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


def test_defaults_use_hydrogen_with_the_light_model_behind(only_gemini):
    """기본은 gemini-4-hydrogen. 혼잡·한도면 가벼운 모델(집도면.jpg 7초, 2026-12-06)로 한 번 더."""
    from core.ai_style import GEMINI_FALLBACK_MODEL, GEMINI_MODEL
    from core.plan_read import PLAN_GEMINI_MODEL
    assert GEMINI_MODEL == PLAN_GEMINI_MODEL == "gemini-4-hydrogen"
    assert GEMINI_FALLBACK_MODEL == "gemini-3.5-flash-lite"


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


def test_reference_photo_uses_a_simplified_gemini_schema(only_gemini, monkeypatch):
    import json
    from core import ai_reference

    sent = {}

    def parse(**kw):
        sent.update(kw)
        content = json.dumps({"referenceId": "from-model", "title": "밝은 ㄱ자 주방",
                              "layoutPreferences": {"primary": "l"},
                              "materialPreferences": {"lower": "#e5e5e5"}})
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))])

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(parse=parse)))
    monkeypatch.setattr(ai_reference, "chat_client", lambda *a, **kw: client)
    result = ai_reference.analyze(b"photo", "image/jpeg", "upload")
    assert result.referenceId == "upload"
    assert result.layoutPreferences.primary == "l"
    assert result.materialPreferences.lower == "#e5e5e5"
    assert result.analyzed_by["photo_checked"]
    assert sent["reasoning_effort"] == ai_reference.chat_extra("gemini")["reasoning_effort"]
    wire = sent["response_format"]["json_schema"]["schema"]
    assert {"title", "layoutPreferences", "materialPreferences"} <= wire["properties"].keys()
    assert "presetRules" not in wire["properties"]
    assert "analyzed_by" not in wire["properties"]
    assert '"maxItems"' not in json.dumps(wire)
    assert '"minimum"' not in json.dumps(wire)
    assert "maxItems" in ai_reference.ReferenceAnalysis.model_json_schema()["properties"]["unknownFields"]


@pytest.mark.parametrize("payload", [
    '{"referenceId":"photo","title":"사진","materialPreferences":{"lower":"red"}}',
    '{"referenceId":"photo","title":"사진","roomWidthMm":1200}',
    '{"referenceId":"photo","title":"사진","colorPalette":[' + ','.join(['"#ffffff"'] * 9) + ']}',
])
def test_reference_photo_still_validates_gemini_json(only_gemini, monkeypatch, payload):
    from core import ai_reference

    completion = SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=payload))])
    parse = lambda **kw: completion
    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(parse=parse)))
    monkeypatch.setattr(ai_reference, "chat_client", lambda *a, **kw: client)
    with pytest.raises(ai_reference.RefAIFailed):
        ai_reference.analyze(b"photo", "image/jpeg", "upload")


# 키 여러 개: 한 키가 한도(429)에 걸리면 잠시 쉬게 하고 다음 키로 보낸다

def _spent():
    import httpx
    import openai
    req = httpx.Request("POST", GEMINI_URL + "chat/completions")
    return openai.RateLimitError("Error code: 429 RESOURCE_EXHAUSTED", response=httpx.Response(429, request=req), body=None)


class SpentChat(FakeChat):
    """한도가 다 된 키. 부를 때마다 429를 내고 몇 번 불렸는지 센다."""

    def __init__(self):
        super().__init__(None)
        self.calls = 0

    def _parse(self, **kw):
        self.calls += 1
        raise _spent()


@pytest.fixture
def numbered_keys(monkeypatch):
    for k in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "STYLE_AI_PROVIDER", "REF_AI_PROVIDER", "GEMINI_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("GEMINI_API_KEY_1", "gm-one")
    monkeypatch.setenv("GEMINI_API_KEY_2", "gm-two")


def test_numbered_keys_alone_turn_gemini_on(numbered_keys):
    from core import ai_reference
    from core.ai_style import pick_provider
    assert pick_provider() == "gemini"
    assert ai_reference.provider() == "gemini"


def test_all_key_forms_are_read_once_in_order(monkeypatch):
    from core.ai_style import gemini_keys
    monkeypatch.setenv("GEMINI_API_KEY", "gm-a")
    monkeypatch.setenv("GEMINI_API_KEYS", "gm-b, gm-c,,gm-a")
    monkeypatch.setenv("GEMINI_API_KEY_10", "gm-f")
    monkeypatch.setenv("GEMINI_API_KEY_2", "gm-e")
    monkeypatch.setenv("GEMINI_API_KEY_1", "gm-d")
    assert gemini_keys() == ["gm-a", "gm-b", "gm-c", "gm-d", "gm-e", "gm-f"]


def test_client_has_one_connection_per_key(numbered_keys):
    from core.ai_style import chat_client
    c = chat_client("gemini", timeout=5, max_retries=0)
    assert [cl.api_key for cl in c.clients] == ["gm-one", "gm-two"]
    # 키가 여럿이면 SDK가 같은 키로 다시 보내지 않고 바로 다음 키로 넘긴다
    assert [cl.max_retries for cl in chat_client("gemini", timeout=5, max_retries=1).clients] == [0, 0]
    assert str(c.base_url) == GEMINI_URL


def test_spent_key_hands_over_to_the_next_one():
    from core.ai_style import GeminiChat
    want = StyleIntent(palette=["#FFFFFF"], materials=["white"], summary="화이트")
    spent, good = SpentChat(), FakeChat(want)
    chat = GeminiChat([("t1-one", spent), ("t1-two", good)])
    got = chat.chat.completions.parse(model="gemini-big", messages=[], response_format=StyleIntent)
    assert got.choices[0].message.parsed == want
    assert good.sent["model"] == "gemini-big"  # 키만 바꾸고 모델은 그대로
    chat.chat.completions.parse(model="gemini-big", messages=[], response_format=StyleIntent)
    assert spent.calls == 1  # 쉬는 키는 다음 요청에서 건너뛴다


class NoCreditChat(SpentChat):
    """선불 크레딧이 바닥난 키. Gemini는 402를 낸다 (2026-12-15 운영 실측: 4번 키)."""

    def _parse(self, **kw):
        import httpx
        import openai
        self.calls += 1
        req = httpx.Request("POST", GEMINI_URL + "chat/completions")
        raise openai.APIStatusError("Error code: 402 prepayment credits are depleted",
                                    response=httpx.Response(402, request=req), body=None)


def test_key_without_credit_hands_over_to_the_next_one():
    """402에서 바로 멈춰 5번 키·가벼운 모델을 못 써 보고 도면 읽기가 422로 끝났다 (2026-12-15)."""
    from core.ai_style import GeminiChat
    want = StyleIntent(palette=["#FFFFFF"], materials=["white"], summary="화이트")
    broke, good = NoCreditChat(), FakeChat(want)
    got = GeminiChat([("t6-one", broke), ("t6-two", good)]).chat.completions.parse(
        model="gemini-big", messages=[], response_format=StyleIntent)
    assert got.choices[0].message.parsed == want


class SlowChat(FlakyChat):
    """큰 모델만 시간 초과(120초)로 끝나는 키 (2026-12-15 운영 5번 키 gemini-4-hydrogen)."""

    def _parse(self, **kw):
        import httpx
        import openai
        self.models.append(kw["model"])
        if kw["model"] == self._busy:
            raise openai.APITimeoutError(request=httpx.Request("POST", GEMINI_URL + "chat/completions"))
        return FakeChat._parse(self, **kw)


def test_timed_out_key_is_skipped_on_the_next_call():
    """도면 하나 읽는 데 AI를 여러 번 부른다. 부를 때마다 같은 키에서 120초씩 기다려 10분 가까이 걸렸다 (2026-12-15)."""
    from core.ai_style import GeminiChat
    want = StyleIntent(palette=["#FFFFFF"], materials=["white"], summary="화이트")
    slow, good = SlowChat(want, busy_model="gemini-big"), FakeChat(want)
    chat = GeminiChat([("t7-one", slow), ("t7-two", good)])
    for _ in range(2):
        chat.chat.completions.parse(model="gemini-big", messages=[], response_format=StyleIntent)
    assert slow.models.count("gemini-big") == 1


def test_rested_key_comes_back(monkeypatch):
    import core.ai_style as m
    monkeypatch.setattr(m, "GEMINI_KEY_REST_S", 0.0)
    want = StyleIntent(palette=["#FFFFFF"], materials=["white"], summary="화이트")
    spent = SpentChat()
    chat = m.GeminiChat([("t2-one", spent), ("t2-two", FakeChat(want))])
    for _ in range(2):
        chat.chat.completions.parse(model="gemini-big", messages=[], response_format=StyleIntent)
    assert spent.calls == 2  # 쉬는 시간이 지나면 다시 써 본다


def test_all_keys_spent_reports_the_limit():
    import openai
    from core.ai_style import GEMINI_FALLBACK_MODEL, GeminiChat
    a, b = SpentChat(), SpentChat()
    with pytest.raises(openai.RateLimitError):
        GeminiChat([("t3-one", a), ("t3-two", b)]).chat.completions.parse(
            model=GEMINI_FALLBACK_MODEL, messages=[], response_format=StyleIntent)
    assert (a.calls, b.calls) == (1, 1)


def test_key_values_never_reach_the_log(caplog):
    from core.ai_style import GeminiChat
    want = StyleIntent(palette=["#FFFFFF"], materials=["white"], summary="화이트")
    with caplog.at_level("WARNING"):
        GeminiChat([("t4-secret-one", SpentChat()), ("t4-secret-two", FakeChat(want))]).chat.completions.parse(
            model="gemini-big", messages=[], response_format=StyleIntent)
    assert caplog.text and "t4-secret" not in caplog.text


def test_busy_key_tries_the_next_key_before_the_light_model():
    """혼잡(503)은 키마다 달랐다: 1번 503, 3번은 4.8초에 답 (2026-12-11 gemini-4-hydrogen 실측). 쉬게 하지는 않는다."""
    from core.ai_style import GeminiChat
    want = StyleIntent(palette=["#FFFFFF"], materials=["white"], summary="화이트")
    busy, good = FlakyChat(None, busy_model="gemini-big"), FakeChat(want)
    chat = GeminiChat([("t5-one", busy), ("t5-two", good)])
    chat.chat.completions.parse(model="gemini-big", messages=[], response_format=StyleIntent)
    assert good.sent["model"] == "gemini-big"
    chat.chat.completions.parse(model="gemini-big", messages=[], response_format=StyleIntent)
    assert busy.models == ["gemini-big", "gemini-big"]
