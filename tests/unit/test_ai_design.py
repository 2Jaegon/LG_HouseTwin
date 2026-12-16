"""하우니와 설계하기: 고객 문장을 LLM으로 읽기 (core/ai_design.py).

LLM은 문장을 정해진 값(enum)으로 옮기기만 한다. 배치·판정·금액은 코드가 한다.
- 키가 없거나 실패하면 규칙(hauni_draft.read_patch)으로 읽는다.
- 말에 없는 모델 번호, 설비 말이 없는 '설비 변경', 다시 시작하자는 말이 없는 '초기화'는 코드가 버린다.
- 예산 숫자는 LLM 값을 쓰지 않고 코드가 읽는다.
- 버튼으로 보낸 정해진 문장은 LLM을 부르지 않는다.
"""
from types import SimpleNamespace as NS

from core import ai_design
from core.ai_design import DesignRead, read_patch
from core.hauni_draft import read_design_turn

BLANK = dict(scope=None, categories=[], skus=[], construction=None, priority=None, finish=[], preview=False, recommend=False,
             reset=False, manual=False, later=False, people_count=None)


class Fake:
    """openai.chat.completions.parse 모양. 받은 메시지를 적어 둔다."""

    def __init__(self, **read):
        self.read, self.seen = DesignRead(**{**BLANK, **read}), []
        self.chat = NS(completions=NS(parse=self._parse))

    def _parse(self, **kw):
        self.seen.append(kw)
        return NS(choices=[NS(message=NS(parsed=self.read, refusal=None))])


class Broken:
    chat = NS(completions=NS(parse=lambda **kw: (_ for _ in ()).throw(RuntimeError("down"))))


def test_no_key_reads_with_rules(monkeypatch):
    monkeypatch.setattr(ai_design, "pick_provider", lambda: None)
    patch, engine = read_patch("벽 한 면만 설계해 줘. 수납이 더 중요해")
    assert engine == "rules" and patch == {"scope": "wall", "priority": "storage"}


def test_llm_reads_what_rules_cannot():
    fake = Fake(construction="keep", priority="flow", categories=["dishwasher"])
    patch, engine = read_patch("배관은 건드리기 싫고, 요리할 때 왔다 갔다 하는 게 제일 힘들어. 냉장고는 됐고 식세기만", client=fake)
    assert engine != "rules"
    assert patch == {"construction": "keep", "priority": "flow", "categories": ["dishwasher"]}  # 규칙은 냉장고도 넣었을 문장
    system = fake.seen[0]["messages"][0]["content"]
    assert "짐작" in system and fake.seen[0]["response_format"] is DesignRead


def test_last_question_is_given_as_context():
    fake = Fake(construction="keep")
    patch, _ = read_patch("그냥 지금 그대로요", asked="construction", client=fake)
    assert patch == {"construction": "keep"}
    assert "공사 범위" in fake.seen[0]["messages"][-1]["content"]


def test_code_drops_what_the_customer_did_not_say():
    fake = Fake(construction="utilities", skus=["ZZZ999XX"], reset=True, finish=["보라"])
    patch, _ = read_patch("싱크대 쪽을 좀 넓게 쓰고 싶어", client=fake)
    assert patch == {}  # 설비 말 없음 → 설비 변경 아님, 말하지 않은 모델·없는 마감 말·다시 시작 아님
    ok, _ = read_patch("콘센트를 옮기는 것도 검토해 줘. g646mee021 넣고 화이트로, 처음부터 다시", client=Fake(
        construction="utilities", skus=["G646MEE021"], reset=True, finish=["화이트"]))
    assert ok == {"construction": "utilities", "skus": ["G646MEE021"], "reset": True, "finish": ["화이트"]}


def test_budget_is_read_by_code_not_by_the_model():
    patch, _ = read_patch("예산은 삼백 정도? 아니 300만 원 안쪽으로", client=Fake())
    assert patch == {"budget_krw": 3_000_000}


def test_failure_and_refusal_fall_back_to_rules():
    patch, engine = read_patch("주방 전체 설계해 줘", client=Broken())
    assert engine == "rules" and patch["scope"] == "kitchen"
    refused = Fake()
    refused.chat.completions.parse = lambda **kw: NS(choices=[NS(message=NS(parsed=None, refusal="no"))])
    assert read_patch("주방 전체로", client=refused)[1] == "rules"


def test_button_phrases_and_empty_text_do_not_call_the_model():
    fake = Fake(scope="wall")
    patch, engine = read_patch("주방 전체 설계해 줘", client=fake)  # 질문 버튼이 보내는 문장
    assert engine == "rules" and patch["scope"] == "kitchen" and not fake.seen
    assert read_patch("  ", client=fake) == ({}, "rules") and not fake.seen


def test_turn_uses_the_reader_and_later_skips_the_asked_question():
    turn = read_design_turn("음 그건 아직 잘 모르겠네", {"scope": "kitchen", "skus": ["A"], "asked": "construction"},
                            reader=lambda text, asked: {"later": True})
    assert turn["patch"] == {"skipped": ["construction"]} and turn["ask"]["key"] == "priority"
    turn = read_design_turn("벽 한 면만", reader=lambda text, asked: {"scope": "wall"})
    assert turn["patch"] == {"scope": "wall"} and "벽 한 면" in turn["message"]
    assert read_design_turn("벽 한 면만")["patch"] == {"scope": "wall"}  # reader를 안 주면 규칙 그대로


def test_furniture_only_is_kept_only_when_furniture_was_said():
    # 평가(docs/hauni-flow/READ_EVAL.md)에서 LLM이 말하지 않은 '가구 변경만'을 붙인 문장들
    assert read_patch("부엌 통으로 다 바꾸고 싶어", client=Fake(scope="kitchen", construction="furniture"))[0] == {"scope": "kitchen"}
    assert read_patch("전기 공사는 하기 싫어요", client=Fake(construction="furniture"))[0] == {"construction": "keep"}  # 규칙이 읽은 '하기 싫다'
    assert read_patch("장만 새로 짜고 싶어요", client=Fake(construction="furniture"))[0] == {"construction": "furniture"}
    assert read_patch("가구만 바꿀게요", client=Fake(construction="furniture"))[0] == {"construction": "furniture"}


def test_household_count_from_the_model_needs_household_words():
    patch, _ = read_patch("우리 가족은 여섯이야", client=Fake(people_count=6))
    assert patch["people_count"] == 6
    patch, _ = read_patch("인덕션 보여줘", client=Fake(people_count=4))
    assert "people_count" not in patch
