"""고객이 말로 적은 취향 → 스타일(팔레트·재질 키워드·선호 질감).

생성형 AI(Claude)는 말을 스타일로 '옮기는' 일만 한다. 어떤 벽지·바닥재·가전 색이 맞는지
점수는 recommender(finishes.py, cmf.py)가 계산한다 (CLAUDE.md: 판정·점수는 코드가 계산).

API 키는 서버 .env에만 둔다. ANTHROPIC_API_KEY가 있으면 Claude, 없으면 OpenAI, 그다음 Gemini(GEMINI_API_KEY 또는 GEMINI_API_KEY_1·_2·…, 한도에 걸리면 다음 키)를 쓴다
(여럿 있으면 STYLE_AI_PROVIDER=claude|openai|gemini로 고른다). 키가 없거나 호출이 실패하면
키워드 규칙(rule_based_style)으로 대신 해석하고 engine="rules"로 알려 준다.
"""
from __future__ import annotations

import logging
import os
import re
import time
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, PrivateAttr, field_validator

log = logging.getLogger(__name__)

MODEL = os.getenv("STYLE_AI_MODEL", "claude-opus-5-5")
OPENAI_MODEL = os.getenv("STYLE_AI_OPENAI_MODEL", "gpt-5-mini")
# gpt-5·o 계열은 생각 단계가 길어 기본값으로는 30~60초 걸린다. 짧은 구조화 답이라 minimal이면 충분 (PC 실측 17~20초)
OPENAI_EFFORT = os.getenv("STYLE_AI_OPENAI_EFFORT", "minimal")


def openai_extra(model: str = OPENAI_MODEL) -> dict:
    return {"reasoning_effort": OPENAI_EFFORT} if OPENAI_EFFORT and re.match(r"^(gpt-5|o\d)", model) else {}


# Gemini는 OpenAI 호환 주소로 같은 openai 라이브러리에 붙는다 (새 의존성 없음). 무료 등급에서도 그림을 읽는다.
GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
# 기본은 gemini-4-hydrogen (2026-12-11 지예 결정. 실측: 키 1번 503, 2번 60초 시간 초과, 3번 4.8초에 답). 혼잡·한도면 아래 가벼운 모델(하우니 1~2초, 도면 7초)로 한 번 더
GEMINI_MODEL = os.getenv("STYLE_AI_GEMINI_MODEL", "gemini-4-hydrogen")
# Gemini 3·4 일부 모델은 minimal을 거절한다. low는 모든 모델이 받는다
GEMINI_EFFORT = os.getenv("STYLE_AI_GEMINI_EFFORT", "low")
# 무료 등급은 큰 모델이 자주 혼잡(503)하다. 그때는 가벼운 모델로 한 번 더 보낸다 (2026-12-06 실측: 3.8 flash 503, flash-lite 1초)
GEMINI_FALLBACK_MODEL = os.getenv("STYLE_AI_GEMINI_FALLBACK", "gemini-3.5-flash-lite")
CHAT_PROVIDERS = ("openai", "gemini")  # chat.completions.parse로 부르는 쪽


def _gemini_busy(e: Exception) -> bool:
    import openai
    return isinstance(e, (openai.InternalServerError, openai.RateLimitError, openai.APITimeoutError, openai.APIConnectionError))


# 한도(429)·크레딧 바닥(402)·잘못된 키(401·403·400 "API key")·시간 초과에 걸린 키는 이만큼 쉬게 하고 다음 키로 넘긴다
GEMINI_KEY_REST_S = float(os.getenv("GEMINI_KEY_REST_S", "300"))  # 도면 하나 읽는 동안(몇 분)은 쉬게 둔다
_RESTING: dict[tuple[str, str], float] = {}  # (키, 모델) → 다시 써 볼 시각. 한도는 모델마다 따로라 모델까지 묶는다


def _key_spent(e: Exception) -> bool:
    import openai
    if isinstance(e, (openai.RateLimitError, openai.AuthenticationError, openai.PermissionDeniedError)):
        return True
    if getattr(e, "status_code", None) == 402:  # 선불 크레딧 바닥 (2026-12-15 운영 4번 키). 다음 키로
        return True
    return isinstance(e, openai.BadRequestError) and "api key" in str(e).lower()


def gemini_keys() -> list[str]:
    """GEMINI_API_KEY, GEMINI_API_KEYS(콤마), GEMINI_API_KEY_1·_2·…(번호 순, 개수 제한 없음)을 이 순서로, 겹치면 한 번만."""
    numbered = sorted((int(k.rsplit("_", 1)[1]), v) for k, v in os.environ.items() if re.fullmatch(r"GEMINI_API_KEY_\d+", k))
    keys = [os.getenv("GEMINI_API_KEY", ""), *os.getenv("GEMINI_API_KEYS", "").split(","), *(v for _, v in numbered)]
    return list(dict.fromkeys(k.strip() for k in keys if k.strip()))


class GeminiChat:
    """키마다 만든 openai 클라이언트를 감싼다. chat.completions.parse가 한도에 걸리면 다음 키로,
    혼잡(503)하면 가벼운 모델로 다시 보낸다. 나머지는 첫 클라이언트로 그대로 넘긴다."""

    def __init__(self, clients, fallback: str = GEMINI_FALLBACK_MODEL):
        from types import SimpleNamespace
        self._keyed = clients if isinstance(clients, list) else [("", clients)]  # [(키, 클라이언트)]
        self.clients = [c for _, c in self._keyed]
        self._fallback = fallback
        self.chat = SimpleNamespace(completions=SimpleNamespace(parse=self._parse))

    def __getattr__(self, name):
        return getattr(self.clients[0], name)

    def _ready(self, model: str) -> list:
        """쉬지 않는 키들. 다 쉬는 중이면 가장 먼저 풀리는 키 하나만 써 본다."""
        now = time.monotonic()
        ready = [(n, kc) for n, kc in enumerate(self._keyed, 1) if _RESTING.get((kc[0], model), 0) <= now]
        return ready or [min(enumerate(self._keyed, 1), key=lambda nk: _RESTING.get((nk[1][0], model), 0))]

    def _parse(self, **kw):
        import openai
        model = kw.get("model")
        models = [model] + ([self._fallback] if self._fallback and self._fallback != model else [])
        last = None
        for m in models:
            for n, (key, client) in self._ready(m):
                try:
                    return client.chat.completions.parse(**{**kw, "model": m})
                except Exception as e:
                    last = e
                    if len(self._keyed) > 1 and _key_spent(e):
                        _RESTING[(key, m)] = time.monotonic() + GEMINI_KEY_REST_S
                        log.warning("Gemini 키 %d번 %s 한도·거절 → 다음 키로 (%s)", n, m, type(e).__name__)  # 키 값은 남기지 않는다
                        continue
                    if isinstance(e, openai.InternalServerError):
                        continue  # 503 혼잡은 키마다 달랐다 (2026-12-11 실측). 다음 키로, 쉬게 하지는 않는다
                    if isinstance(e, openai.APITimeoutError):
                        # 시간 초과는 오래 기다린 뒤라 다음 부름에서는 그 키·모델을 건너뛴다 (2026-12-15 5번 키 hydrogen 120초씩)
                        _RESTING[(key, m)] = time.monotonic() + GEMINI_KEY_REST_S
                    if not _gemini_busy(e):
                        raise
                    break
            if m != models[-1]:
                log.warning("Gemini %s 혼잡 → %s로 다시: %s", m, models[-1], type(last).__name__)
        raise last


def chat_client(provider: str, *, timeout: float, max_retries: int):
    """OpenAI 또는 Gemini(호환 주소) 클라이언트. 키는 .env·.env.ai에서만 읽는다. Gemini는 키마다 하나씩 만든다."""
    import openai
    if provider == "gemini":
        base, keys = os.getenv("GEMINI_BASE_URL") or GEMINI_BASE_URL, gemini_keys() or [""]
        tries = max_retries if len(keys) == 1 else 0  # 키가 여럿이면 같은 키로 다시 보내지 말고 바로 다음 키로
        return GeminiChat([(k, openai.OpenAI(api_key=k, base_url=base, timeout=timeout, max_retries=tries)) for k in keys])
    return openai.OpenAI(timeout=timeout, max_retries=max_retries)


def chat_model(provider: str, openai_model: str = OPENAI_MODEL) -> str:
    return GEMINI_MODEL if provider == "gemini" else openai_model


def chat_extra(provider: str, model: str = OPENAI_MODEL) -> dict:
    if provider == "gemini":
        return {"reasoning_effort": GEMINI_EFFORT} if GEMINI_EFFORT else {}
    return openai_extra(model)


HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")
TextureName = Literal["plaster", "fabric", "stone", "wood", "paint"]


class StyleIntent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    palette: list[str] = Field(description="공간 전체 색 2~5개, #RRGGBB. 밝은 바탕색부터")
    materials: list[str] = Field(description="재질·마감·색 키워드(영어 소문자): wood, oak, stone, marble, plaster, fabric, "
                                             "linen, paint, matte, glossy, metal, glass, white, beige, gray, black, brown, green, navy, natural, minimal, warm")
    summary: str = Field(description="고객에게 보여 줄 한두 문장 한국어 설명. 숫자·점수·제품명 없이 분위기만")
    wall_texture: Optional[TextureName] = Field(default=None, description="벽에 어울리는 질감")
    floor_texture: Optional[TextureName] = Field(default=None, description="바닥에 어울리는 질감 (wood 또는 stone)")
    _engine: str = PrivateAttr(default="claude")

    @field_validator("palette")
    @classmethod
    def _hex(cls, v: list[str]) -> list[str]:
        if not v or len(v) > 6:
            raise ValueError("팔레트는 1~6색")
        for h in v:
            if not HEX.match(h):
                raise ValueError(f"#RRGGBB 형식이어야 함: {h}")
        return [h.upper() for h in v]

    @field_validator("materials")
    @classmethod
    def _lower(cls, v: list[str]) -> list[str]:
        return [m.strip().lower() for m in v if m.strip()][:10]

    @property
    def engine(self) -> str:
        return self._engine

    @engine.setter
    def engine(self, v: str) -> None:
        self._engine = v


SYSTEM = """너는 LG HouseTwin의 인테리어 스타일 해석기다.
고객이 집을 어떻게 꾸미고 싶은지 한국어로 말하면, 그 말을 공간 스타일로 옮긴다.
- palette: 벽·바닥·가구·가전에 쓸 대표색. 고객 말에 없는 강한 색은 넣지 않는다.
- materials: 정해진 영어 키워드만 쓴다.
- wall_texture / floor_texture: 아래 카탈로그에 있는 질감 중 고른다.
- summary: 고객이 읽을 짧은 설명. 점수·치수·제품명은 쓰지 않는다 (제품 추천과 점수는 프로그램이 따로 계산한다).
지금 고를 수 있는 실제 벽지·바닥재 (2026 트렌드 조사):
{catalog}"""


def pick_provider() -> Optional[str]:
    has = {"claude": bool(os.getenv("ANTHROPIC_API_KEY")), "openai": bool(os.getenv("OPENAI_API_KEY")),
           "gemini": bool(gemini_keys())}
    want = (os.getenv("STYLE_AI_PROVIDER") or "").strip().lower()
    if want in has and has[want]:
        return want
    return next((p for p in ("claude", "openai", "gemini") if has[p]), None)


def interpret_style(prompt: str, catalog_brief: str = "", client=None) -> StyleIntent:
    """서버에 있는 키로 해석 (Claude 우선, 없으면 OpenAI). 키가 없거나 실패·거절이면 규칙 기반으로."""
    if client is None:
        provider = pick_provider()
        if provider is None:
            return rule_based_style(prompt)
        if provider in CHAT_PROVIDERS:
            return interpret_with_openai(prompt, catalog_brief, provider=provider)
        import anthropic
        client = anthropic.Anthropic(timeout=float(os.getenv("STYLE_AI_TIMEOUT_S", 40)), max_retries=1)
    try:
        r = client.beta.messages.parse(
            model=MODEL,
            max_tokens=2000,
            output_config={"effort": "low"},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            system=SYSTEM.format(catalog=catalog_brief or "(없음)"),
            messages=[{"role": "user", "content": prompt}],
            output_format=StyleIntent,
        )
        out = getattr(r, "parsed_output", None)
        if r.stop_reason == "refusal" or out is None:
            log.warning("스타일 해석 거절/빈 응답 → 규칙 기반 (stop_reason=%s)", r.stop_reason)
            return rule_based_style(prompt)
        out.engine = "claude"
        return out
    except Exception as e:  # 네트워크·키·한도 문제여도 시연은 계속된다
        log.warning("스타일 해석 실패 → 규칙 기반: %s", e)
        return rule_based_style(prompt)


def interpret_with_openai(prompt: str, catalog_brief: str = "", client=None, provider: str = "openai") -> StyleIntent:
    """OpenAI(또는 Gemini 호환 주소) structured output으로 같은 StyleIntent를 받는다. 실패·거절이면 규칙 기반으로."""
    try:
        if client is None:
            client = chat_client(provider, timeout=float(os.getenv("STYLE_AI_TIMEOUT_S", 40)), max_retries=1)
        model = chat_model(provider)
        r = client.chat.completions.parse(
            model=model,
            messages=[{"role": "system", "content": SYSTEM.format(catalog=catalog_brief or "(없음)")},
                      {"role": "user", "content": prompt}],
            response_format=StyleIntent,
            **chat_extra(provider, model),
        )
        msg = r.choices[0].message
        if getattr(msg, "refusal", None) or msg.parsed is None:
            log.warning("스타일 해석(%s) 거절/빈 응답 → 규칙 기반", provider)
            return rule_based_style(prompt)
        out = msg.parsed
        out.engine = provider
        return out
    except Exception as e:
        log.warning("스타일 해석(%s) 실패 → 규칙 기반: %s", provider, e)
        return rule_based_style(prompt)


# ---------------- 키 없이 쓰는 규칙 기반 ----------------
# (키워드들, 팔레트 색, 재질 키워드, 벽 질감, 바닥 질감, 설명 조각)
_RULES = [
    (("우드", "나무", "원목", "오크", "내추럴", "따뜻"), ["#F0EEE9", "#D5B48C", "#B08A62"], ["wood", "natural", "warm"], None, "wood", "따뜻한 나무 결"),
    (("대리석", "마블", "스톤", "돌", "호텔"), ["#E6E3DE", "#B9B6B0"], ["stone"], "stone", "stone", "대리석 같은 돌 질감"),
    (("회벽", "미장", "석회", "질감"), ["#ECE8E1", "#CFC9C0"], ["plaster", "matte"], "plaster", None, "손으로 바른 듯한 회벽"),
    (("린넨", "패브릭", "직물", "포근", "아늑"), ["#E6DFD3", "#D6CBB9"], ["fabric", "warm"], "fabric", None, "포근한 직물 느낌"),
    (("화이트", "하얀", "밝", "깨끗", "미니멀", "심플"), ["#F0EEE9", "#E8E4DC"], ["white", "minimal", "matte"], "paint", None, "밝고 깔끔한 화이트"),
    (("어둡", "다크", "블랙", "검정", "무드", "시크", "모던"), ["#2B2B2B", "#4E4643", "#8D8D8A"], ["black", "matte"], None, "stone", "차분하고 어두운 무드"),
    (("브라운", "갈색", "카라멜", "초콜릿", "테라코타", "어스"), ["#C19C78", "#8B5E3C", "#C08E73"], ["brown", "warm"], None, "wood", "흙빛 브라운 톤"),
    (("그린", "초록", "식물", "자연"), ["#9DA388", "#E9E1D2"], ["green", "natural"], "fabric", None, "편안한 그린 포인트"),
    (("블루", "파랑", "네이비", "청"), ["#AEB9C2", "#3B4A5A"], ["navy"], "fabric", None, "차분한 블루 그레이"),
    (("그레이", "회색", "그레이지"), ["#CFCAC2", "#9A9893"], ["gray"], "plaster", None, "부드러운 그레이"),
    (("베이지", "크림", "아이보리"), ["#EDE7DC", "#E3D9CB"], ["beige"], "plaster", None, "크림빛 베이지"),
]
_NEUTRAL = (["#F0EEE9", "#D5B48C", "#CFC9C0"], ["natural", "matte"], "plaster", "wood")


def rule_based_style(prompt: str) -> StyleIntent:
    text = prompt or ""
    palette: list[str] = []
    materials: list[str] = []
    wall = floor = None
    bits: list[str] = []
    for words, pal, mats, w, f, bit in _RULES:
        if any(k in text for k in words):
            palette += [h for h in pal if h not in palette]
            materials += [m for m in mats if m not in materials]
            wall, floor = wall or w, floor or f
            bits.append(bit)
    if not palette:
        palette, materials, wall, floor = list(_NEUTRAL[0]), list(_NEUTRAL[1]), _NEUTRAL[2], _NEUTRAL[3]
        summary = "말씀에서 특정 취향을 찾지 못해, 요즘 많이 쓰는 밝은 화이트와 내추럴 오크로 시작해 볼게요."
    else:
        summary = f"{', '.join(bits)}을 살린 공간으로 맞춰 볼게요."
    s = StyleIntent(palette=palette[:6], materials=materials, summary=summary,
                    wall_texture=wall, floor_texture=floor or "wood")
    s.engine = "rules"
    return s


from .hauni_scope import SCOPE_RULE  # noqa: E402  하우니 범위 밖 말은 따르지 않는다 (지예 12-22)
SYSTEM = SYSTEM + "\n" + SCOPE_RULE
