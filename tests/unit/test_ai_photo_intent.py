from types import SimpleNamespace
from importlib import import_module

import pytest


@pytest.fixture
def reader():
    return import_module("core.ai_photo_intent")


@pytest.mark.parametrize("prompt", [
    "냉장고만 놔두고 식기세척기는 없앨 거야. 나머지 가구는 다 유지해 주고 사진과 같이 분위기만 바꿔 줘.",
    "냉장고는 그대로 두고 식세기는 이번 안에서 뺄게요. 나머지 가구는 유지하고 사진 색만 가져와 줘.",
    "냉장고는 그대로. 식세기 없이 해 주세요. 나머지 가구도 유지, 사진 같은 분위기로.",
])
def test_no_key_uses_explicit_object_intent_and_photo_scope(reader, prompt):
    outcome = reader.read_photo_intent(prompt)
    assert outcome["keep"] == ["냉장고", "나머지 가구"]
    assert outcome["remove"] == ["식기세척기" if "식기세척기" in prompt else "식세기"]
    assert outcome["mode"] == "finish"
    assert reader.cabinet_finishes_only(prompt) is False


def test_cabinet_surface_path_does_not_override_explicit_removal(reader):
    assert reader.cabinet_finishes_only("상부장과 아일랜드는 도어 색만 사진처럼 바꿔 줘.")
    assert not reader.cabinet_finishes_only("식세기는 빼고 상부장 도어 색만 사진처럼 바꿔 줘.")


@pytest.mark.parametrize(("prompt", "expected"), [
    ("식세기는 빼지 말고 사진처럼 배치해 줘", {"remove": [], "keep": ["식세기"], "mode": "layout"}),
    ("식기세척기와 인덕션만 유지하고 색만 바꿔 줘", {"remove": [], "keep": ["식기세척기", "인덕션"], "mode": "finish"}),
    ("DUB61TBE만 빼고 냉장고는 유지해 줘", {"remove": ["DUB61TBE"], "keep": ["냉장고"], "mode": None}),
    ("식기세척기 사용법을 알려 줘", {"remove": [], "keep": [], "mode": None}),
    ("식세기를 뺄지 아직 고민이야. 사진은 색만", {"remove": [], "keep": [], "mode": "finish"}),
    ("식세기는 제외하지 말고 색만 바꿔 줘", {"remove": [], "keep": ["식세기"], "mode": "finish"}),
    ("식세기 두 대는 빼고 냉장고는 유지", {"remove": ["식세기 두 대"], "keep": ["냉장고"], "mode": None}),
    ("사진 같은 분위기로 하고 배치도 바꿔 줘", {"remove": [], "keep": [], "mode": "layout"}),
    ("사진처럼 배치해도 색만, 배치는 그대로", {"remove": [], "keep": [], "mode": "finish"}),
    ("이 사진 느낌으로 하되 배치는 그대로 두고 싶어요.", {"remove": [], "keep": [], "mode": "finish"}),
    ("분위기만 말고 이 사진의 배치까지 참고해 줘.", {"remove": [], "keep": [], "mode": "layout"}),
])
def test_rules_do_not_imply_changes(reader, prompt, expected):
    assert reader.read_photo_intent(prompt) == expected


def test_llm_reads_an_unlisted_object_word_but_its_hallucinations_do_not_erase_others(reader, monkeypatch):
    calls = []
    def parse(**kw):
        calls.append(kw)
        msg = SimpleNamespace(content=(
            '{"keep":["냉장고"],"remove":["진열용 사다리","식기세척기","냉장고"],"mode":"layout"}'
        ))
        return SimpleNamespace(choices=[SimpleNamespace(message=msg)])
    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(parse=parse)))
    monkeypatch.setattr(reader, "photo_provider", lambda: "gemini")
    monkeypatch.setattr(reader, "chat_client", lambda *_args, **_kw: client)
    prompt = "냉장고는 그대로 두고 진열용 사다리는 이번엔 자리를 비워 줘. 사진과 같은 색만 입혀 줘."
    outcome = reader.read_photo_intent(prompt)
    assert outcome == {"keep": ["냉장고"], "remove": ["진열용 사다리"], "mode": "finish"}
    assert calls[0]["messages"][1]["content"] == prompt
    assert calls[0]["response_format"]["json_schema"]["schema"]["required"] == ["keep", "remove", "mode"]


def test_invalid_structured_response_keeps_rules_and_never_uses_extra_fields(reader, monkeypatch):
    msg = SimpleNamespace(parsed=None, content='{"keep":[],"remove":["식세기"],"mode":"finish","run":true}')
    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(parse=lambda **kw: SimpleNamespace(
        choices=[SimpleNamespace(message=msg)]))))
    monkeypatch.setattr(reader, "photo_provider", lambda: "openai")
    monkeypatch.setattr(reader, "chat_client", lambda *_args, **_kw: client)
    assert reader.read_photo_intent("식세기 그대로 두고 사진 마감만") == {
        "keep": ["식세기"], "remove": [], "mode": "finish",
    }
