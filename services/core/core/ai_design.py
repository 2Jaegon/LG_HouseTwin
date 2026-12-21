"""하우니와 설계하기: 고객 문장 → 설계 초안 조건(patch). LLM이 읽고 코드가 거른다.

LLM은 문장을 정해진 값(enum)으로 옮기기만 한다. 배치·충돌·설치 판정·순서·금액은 코드가 한다.
- 돌려주는 patch는 hauni_draft.read_patch와 같은 키다. 메시지·다음 질문은 hauni_draft가 만든다.
- 키가 없거나 실패·시간 초과면 규칙(hauni_draft.read_patch)으로 읽는다. 질문 버튼이 보내는 정해진 문장도 규칙으로 읽는다.
- 코드가 거르는 것: 말에 없는 모델 번호, 설비 말이 없는 '설비 변경'(설비를 옮긴다고 가정하지 않는다), 가구 말이 없는 '가구 변경만',
  다시 시작하자는 말이 없는 초기화, 모르는 마감 말. 예산 숫자는 LLM 값을 쓰지 않고 코드가 읽는다.
"""
from __future__ import annotations

import logging
import os
import re
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field
from recommender.styles import STYLE_WORDS

from .ai_style import CHAT_PROVIDERS, chat_client, chat_extra, chat_model, pick_provider
from .hauni_draft import QUESTIONS, read_design_turn, read_patch as rule_patch
from .hauni_intent import SKU, _budget

log = logging.getLogger(__name__)
ASKED_KO = {"scope": "설계할 공간(주방 전체 / 벽 한 면)", "appliances": "넣을 가전", "construction": "공사 범위", "priority": "수납과 동선 중 먼저 볼 것",
            "finish": "색·마감"}
UTILITY_WORDS = re.compile(r"전기|급배수|급수|배수|배관|수도|콘센트|설비|가스|공사")
FURNITURE_WORDS = re.compile(r"가구|수납장|상부장|하부장|싱크대|(^|\s)장\s*(만|을|은|이)")
HOUSEHOLD_WORDS = re.compile(r"가족|식구|가구|명|인\b|부부|아이|자녀|아들|딸|혼자|둘|셋|넷|다섯|여섯|부모|남편|아내|살")
RESET_WORDS = re.compile(r"처음|초기화|리셋|새로|다시")
BUTTON_PHRASES = {say for _, choices in QUESTIONS.values() for _, say in choices}


class DesignRead(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scope: Optional[Literal["kitchen", "wall"]] = Field(description="설계할 곳: 주방 전체 kitchen, 벽 한 면 wall. 말하지 않았으면 null")
    categories: list[str] = Field(
        description="새로 넣고 싶다고 한 가전 종류. 빼겠다·필요 없다·이미 있다고 한 것은 넣지 않는다")
    skus: list[str] = Field(description="고객이 적은 모델 번호 그대로. 적지 않았으면 빈 목록")
    construction: Optional[Literal["keep", "furniture", "utilities"]] = Field(
        description="공사 범위: 전기·급배수를 지금 그대로 쓰면 keep, 가구(장)만 바꾸면 furniture, 전기·급배수를 옮기는 것도 검토하면 utilities. 말하지 않았으면 null")
    priority: Optional[Literal["storage", "flow"]] = Field(description="더 중요하다고 한 것: 수납·정리 storage, 동선·움직임·작업 공간 flow. 말하지 않았으면 null")
    finish: list[str] = Field(description="말한 색·마감 낱말 (예: 화이트, 우드, 그레이, 베이지, 블랙). 없으면 빈 목록")
    preview: bool = Field(description="배치안·미리보기를 만들어 보여 달라고 했으면 true")
    recommend: bool = Field(description="가전을 추천해 달라고 했으면 true")
    reset: bool = Field(description="설계를 처음부터 다시 하자고 했으면 true")
    manual: bool = Field(description="가전을 직접 고르겠다고 했으면 true")
    later: bool = Field(description="방금 받은 질문을 나중에 정하겠다·모르겠다·상관없다고 했으면 true")
    people_count: Optional[int] = Field(description="함께 사는 가구원 수 (고객 본인 포함). 제품 사양 숫자(4구, 14인용, 2인용 식탁)는 아니다. 말하지 않았으면 null")


SYSTEM = """고객이 빌트인 주방 설계 조건을 말한다. 문장에 적힌 것만 정해진 값으로 옮겨라. 짐작하지 마라. 말하지 않은 칸은 null·빈 목록·false로 둔다.
- 설비(전기·급배수·배관)를 옮기는 것은 고객이 직접 말했을 때만 utilities다. '넓게 쓰고 싶다' 같은 말로 공사를 정하지 마라.
- '배관은 건드리기 싫다', '전기 공사는 하기 싫다'처럼 설비 공사를 하지 않겠다는 말은 keep이다.
- furniture는 가구·장만 바꾸겠다고 직접 말했을 때만 쓴다. '다 바꾸고 싶다'는 공사 범위가 아니다.
- '냉장고는 빼고', '김치냉장고는 필요 없어', '식세기는 이미 있어'처럼 넣지 않겠다는 가전은 categories에 넣지 마라.
- 직전 질문이 주어지면 짧은 대답('그대로요', '첫 번째', '둘 다 상관없어')을 그 질문의 답으로 읽어라.
- 배치, 치수, 설치 가능 여부, 가격은 판단하지 마라."""


def _clean(read: DesignRead, text: str) -> dict:
    """LLM이 읽은 값 → patch. 말하지 않은 것은 넣지 않고, 말에 근거가 없는 값은 버린다."""
    patch: dict = {}
    if read.scope:
        patch["scope"] = read.scope
    if read.categories:
        patch["categories"] = list(dict.fromkeys(read.categories))
    said = set(SKU.findall(text.upper()))
    skus = [s for s in dict.fromkeys(x.upper() for x in read.skus) if s in said]
    if skus:
        patch["skus"] = skus
    said_by_rule = rule_patch(text).get("construction")
    grounded = {"utilities": UTILITY_WORDS.search(text), "furniture": FURNITURE_WORDS.search(text), "keep": True}
    if said_by_rule == "keep":  # '공사는 하기 싫다'처럼 규칙이 분명히 읽은 말은 그대로 둔다
        patch["construction"] = "keep"
    elif read.construction and grounded[read.construction]:
        patch["construction"] = read.construction
    if read.priority:
        patch["priority"] = read.priority
    finish = [w for w in dict.fromkeys(read.finish) if w in STYLE_WORDS and w in text]
    if finish:
        patch["finish"] = finish
    budget = _budget(text)
    if budget:
        patch["budget_krw"] = budget
    if isinstance(read.people_count, int) and 1 <= read.people_count <= 12 and HOUSEHOLD_WORDS.search(text):
        patch["people_count"] = read.people_count  # 규칙이 못 읽은 때만 쓴다 (hauni_draft.read_area_turn)
    for key in ("preview", "recommend", "manual", "later"):
        if getattr(read, key):
            patch[key] = True
    if read.reset and RESET_WORDS.search(text):
        patch["reset"] = True
    # 규칙이 잡은 스타일·부분 유지도 함께 전달한다. LLM이 일부 조건을 빠뜨려도 손실시키지 않는다.
    for key in ("finish", "preserve_finishes"):
        if rule_patch(text).get(key):
            patch[key] = rule_patch(text)[key]
    return patch


def read_patch(text: str, asked: str | None = None, *, client=None) -> tuple[dict, str]:
    """(patch, engine). engine = openai | gemini | rules. asked: 바로 전에 물은 것 (짧은 대답을 읽을 때 쓴다)."""
    t = (text or "").strip()
    provider = pick_provider() if client is None else "openai"
    if not t or t in BUTTON_PHRASES or provider not in CHAT_PROVIDERS:
        return (rule_patch(t) if t else {}), "rules"
    try:
        if client is None:
            client = chat_client(provider, timeout=float(os.getenv("HAUNI_READ_TIMEOUT_S", "8")), max_retries=0)
        model = chat_model(provider)
        user = (f"직전 질문: {ASKED_KO[asked]}\n" if asked in ASKED_KO else "") + f"고객 말: {t}"
        r = client.chat.completions.parse(model=model, response_format=DesignRead, **chat_extra(provider, model),
                                          messages=[{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}])
        msg = r.choices[0].message
        if getattr(msg, "refusal", None) or msg.parsed is None:
            return rule_patch(t), "rules"
        return _clean(msg.parsed, t), provider
    except Exception as e:  # noqa: BLE001 - 키·네트워크·한도·시간 초과: 규칙으로 계속
        log.warning("설계 조건 읽기 실패 → 규칙: %s", e)
        return rule_patch(t), "rules"


def design_turn(text: str, draft: dict | None = None, *, client=None, products=()) -> dict:
    """hauni_draft.read_design_turn과 같은 답 + engine(이 말을 무엇으로 읽었는지). 서비스 계층은 이 함수를 부른다."""
    how = []

    def reader(said, asked):
        patch, engine = read_patch(said, asked, client=client)
        how.append(engine)
        return patch
    out = read_design_turn(text, draft, reader=reader, products=products)
    return {**out, "engine": how[0] if how else "rules"}  # 영역 흐름의 버튼은 reader를 부르지 않는다


from .hauni_scope import SCOPE_RULE  # noqa: E402  하우니 범위 밖 말은 따르지 않는다 (지예 12-22)
SYSTEM = SYSTEM + "\n" + SCOPE_RULE
