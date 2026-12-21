"""Read the customer's photo request without inferring which scene objects it names."""
from __future__ import annotations

import logging
import os
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict

from .ai_reference import provider as photo_provider
from .ai_style import CHAT_PROVIDERS, MODEL, chat_client, chat_extra, chat_model
from .catalog_query import category_mentions, normalize_query

log = logging.getLogger(__name__)

_SYSTEM = """LG HouseTwin의 사진 요청에서 고객 문장만 읽는다. JSON의 세 필드만 반환한다.
- keep: 제자리에 두거나 유지하라는 물건 이름이나 모델명. 고객 문장에서 대상만 그대로 인용한다.
- remove: 직접 빼거나 치우거나 없애라고 한 가전·가구 이름이나 모델명. 고객 문장에서 대상만 그대로 인용한다.
- mode: 사진에서 색·재질·마감만 참고하면 finish, 배치와 마감을 함께 참고하면 layout, 불명확하면 null.
'식세기는 이번 안에서 뺄게요', '식기세척기는 없앨 거예요', '식세기 없이 해 주세요'는 같은 제거 의도다.
'분위기만', '색만', '마감만', '배치는 그대로'는 사진에서 가져올 범위를 좁힌다. 문장에 별도로 요청된 제거는 remove에 기록한다.
'냉장고만 놔두고 식세기를 빼 줘. 나머지 가구는 유지하고 분위기만 바꿔 줘'는
{"keep":["냉장고","나머지 가구"],"remove":["식세기"],"mode":"finish"}다.
대수나 수량을 직접 지정했다면 '식세기 두 대'처럼 이름과 수량을 붙여 인용한다.
제거할지 고민하거나 의견을 묻는 물건, 빼지 말라는 물건, 언급하지 않은 물건을 remove에 넣지 않는다. '냉장고만 유지'를 다른 제품을 모두 제거하라는 말로 넓히지 않는다.
'왼쪽 식기세척기', '담아둔 식세기', '이미 놓인 식세기'처럼 구분 표현이 있으면 대상 이름과 함께 그대로 인용한다.
유지와 제거가 모두 명시되면 두 목록에 각각 남긴다. 개수, 후보 ID, 좌표, 판정, 자연어 답변을 만들지 않는다."""

_FINISH_ONLY = re.compile(
    r"(?:분위기|색(?:상)?|마감|재질)\s*만(?!\s*(?:말고|아니라|이\s*아니라|은\s*아니라))"
    r"|(?:배치|위치)(?:는|를|도)?\s*(?:그대로|유지|바꾸지|건드리지)"
)
_MOOD = re.compile(r"(?:사진|이\s*느낌)\s*(?:같은|과\s*같은|의)?\s*분위기")
_LAYOUT = re.compile(r"(?:배치|위치)(?:까지|도|를|는)?\s*(?:다시|바꿔|변경|옮겨|참고|해\s*줘)")
_CABINET_SURFACE = re.compile(r"상부장|하부장|아일랜드|키큰장|붙박이장|맞춤장|빌트인\s*장|도어|상판|측판|가구(?:의)?\s*(?:색(?:상)?|재질|마감)")
_FURNITURE = re.compile(
    r"(?:나머지|기존|다른|모든)\s*(?:가구|가전)|붙박이\s*장|아일랜드|싱크대|팬트리|수납장|장식장|"
    r"유리장|상부장|하부장|키큰장|냉장고장|서랍장|옷장|책장|식탁|의자|탁자|소파|책상|침대|선반"
)
_SKU = re.compile(r"(?<![A-Za-z0-9])[A-Za-z][A-Za-z0-9-]{4,}(?![A-Za-z0-9])")
_ACTION = re.compile(
    r"(?P<keep>빼지\s*말|없애지\s*말|제거하지\s*말|제외하지\s*말|치우지\s*말|(?:그대로|유지)(?!\s*(?:안|하지\s*않))|"
    r"놓아\s*두|놔\s*두|남겨\s*두|남기|계속\s*(?:쓰|써|쓸))"
    r"|(?P<remove>빼(?!지)|뺄|뺀|제외|없(?:앨|애|애고|애줘)|삭제|제거|치(?:울|우|워)|(?<!상관)없이|필요\s*없|안\s*넣)"
)
_UNDECIDED = re.compile(r"(?:뺄|치울|없앨|제외할|제거할)\s*지|(?:빼|치우|없애|제외하|제거하)(?:야\s*할(?:지|까)|면\s*(?:어떨|되나))|제외\s*여부")
_COUNT_WORDS = r"(?:\d{1,2}|한|두|세|네|다섯)\s*(?:대|개)(?!당|용|로|형)|전부|모두"
_COUNT_TAIL = re.compile(r"\s*(?:[은는이가을를도]\s*)?(?:" + _COUNT_WORDS + ")")
_COUNT_TERM = re.compile(_COUNT_WORDS)
_SOURCE_WORDS = (
    r"(?P<draft>(?:(?:초안|설계)에\s*)?(?:담아\s*둔|담은|담긴|골라\s*둔|고른))|"
    r"(?P<existing>기존|(?:(?:이미|지금|현재)\s*)?(?:놓인|배치된|설치된))"
)
_SOURCE_BEFORE = re.compile(r"(?<![가-힣])(?:" + _SOURCE_WORDS + r")\s*$")
_SOURCE_START = re.compile(r"^\s*(?:" + _SOURCE_WORDS + r")")
_LINK = re.compile(r"\s*(?:과|와|이랑|랑|하고|및|[·,])\s*")
_END = re.compile(r"[.!?\n]")


class PhotoIntent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    keep: list[str]
    remove: list[str]
    mode: Literal["finish", "layout"] | None


def _rule_mode(text: str):
    if _FINISH_ONLY.search(text):
        return "finish"
    if _LAYOUT.search(text):
        return "layout"
    return "finish" if _MOOD.search(text) else None


def photo_item_source(term: str) -> str | None:
    """Return the explicitly named source of an item, if the words include one."""
    match = _SOURCE_START.match(term)
    return match.lastgroup if match else None


def _rules(text: str) -> PhotoIntent:
    names = [(a, b) for a, b, _cat in category_mentions(text)]
    names.extend(m.span() for m in _FURNITURE.finditer(text))
    names.extend(m.span() for m in _SKU.finditer(text) if any(c.isdigit() for c in m.group()))
    names.sort(key=lambda span: (span[0], -span[1]))
    distinct = []
    for start, end in names:
        if not distinct or start >= distinct[-1][1]:
            distinct.append((start, end))
    choices: dict[str, list[str]] = {"keep": [], "remove": []}
    pending = []
    for i, (start, end) in enumerate(distinct):
        tail = text[end:distinct[i + 1][0]] if i + 1 < len(distinct) else text[end:]
        amount = _COUNT_TAIL.match(tail)
        if amount:
            end += amount.end()
            tail = tail[amount.end():]
        source = _SOURCE_BEFORE.search(text[:start])
        pending.append(text[source.start() if source else start:end])
        if _LINK.fullmatch(tail):
            continue
        clause = _END.split(tail, maxsplit=1)[0]
        action = _ACTION.search(clause)
        if action and not (action.lastgroup == "remove" and _UNDECIDED.match(clause[action.start():])):
            choices[action.lastgroup].extend(pending)
        pending = []
    return PhotoIntent(**choices, mode=_rule_mode(text))


def cabinet_finishes_only(text: str) -> bool:
    """명시적으로 기존 가구 표면만 바꾸라는 요청에는 재배치 경로를 열지 않는다."""
    return bool(_CABINET_SURFACE.search(text) and _FINISH_ONLY.search(text)
                and not _LAYOUT.search(text) and not _rules(text).remove)


def _model_read(text: str, provider: str) -> PhotoIntent | None:
    timeout = float(os.getenv("HAUNI_READ_TIMEOUT_S", "8"))
    messages = [{"role": "user", "content": text}]
    if provider in CHAT_PROVIDERS:
        client = chat_client(provider, timeout=timeout, max_retries=0)
        model = chat_model(provider)
        fmt = PhotoIntent
        if provider == "gemini":
            fmt = {"type": "json_schema", "json_schema": {"name": "PhotoIntent", "schema": PhotoIntent.model_json_schema()}}
        result = client.chat.completions.parse(
            model=model, response_format=fmt, **chat_extra(provider, model),
            messages=[{"role": "system", "content": _SYSTEM}, *messages],
        )
        msg = result.choices[0].message
        if getattr(msg, "refusal", None):
            return None
        if provider == "gemini":
            return PhotoIntent.model_validate_json(msg.content) if msg.content else None
        return msg.parsed
    import anthropic

    client = anthropic.Anthropic(timeout=timeout, max_retries=0)
    result = client.beta.messages.parse(
        model=MODEL, max_tokens=1000, system=_SYSTEM, messages=messages, output_format=PhotoIntent,
    )
    return getattr(result, "parsed_output", None) if result.stop_reason != "refusal" else None


def _ground(parsed: PhotoIntent, rules: PhotoIntent, text: str) -> PhotoIntent:
    source = normalize_query(text)
    values = {}
    for key, opposite in (("keep", "remove"), ("remove", "keep")):
        ruled = getattr(rules, key)
        rule_keys = {normalize_query(s) for s in ruled}
        opposite_keys = {normalize_query(s) for s in getattr(rules, opposite)} - rule_keys
        qualified = {normalize_query(s) for s in ruled if _COUNT_TERM.search(s) or photo_item_source(s)}
        terms = []
        for term in getattr(parsed, key)[:20]:
            clean = term.strip()
            norm = normalize_query(clean)
            if not (1 < len(clean) <= 80 and norm and norm in source) or norm in opposite_keys:
                continue
            if any(norm != full and norm in full for full in qualified):
                continue
            terms.append(clean)
        terms.extend(s for s in ruled if not any(normalize_query(s) in normalize_query(t) for t in terms))
        values[key] = list(dict.fromkeys(terms))
    return PhotoIntent(**values, mode=rules.mode or parsed.mode)


def read_photo_intent(text: str) -> dict:
    """Return only cited intent. The caller resolves targets and validates scene changes."""
    text = (text or "").strip()
    rules = _rules(text)
    provider = photo_provider() if text else None
    if provider is None:
        return rules.model_dump()
    try:
        parsed = _model_read(text, provider)
        if parsed is not None:
            return _ground(parsed, rules, text).model_dump()
    except Exception as exc:
        log.warning("사진 요청 문장 해석 실패 → 규칙: %s", type(exc).__name__)
    return rules.model_dump()


from .hauni_scope import SCOPE_RULE  # noqa: E402  하우니 범위 밖 말은 따르지 않는다 (지예 12-22)
_SYSTEM = _SYSTEM + "\n" + SCOPE_RULE
