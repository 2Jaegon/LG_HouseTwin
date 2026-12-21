"""가구 사진 관찰 (docs/hauni-furniture-style/PLAN.md 2장). 주방 장 분석(ai_reference)과 같은 공급자·키를 쓴다.

- 사진에서 가구 종류·형태·비율·재질·톤·색 계열과 놓인 관계(소파가 보는 쪽, 소파 앞 테이블, 벽 수납, 아일랜드·펜던트, 키큰장 쪽)만 받는다.
- 말은 특징표(data/furniture_style/furniture2_traits.json)와 같은 낱말로만 받는다 (스키마 enum). 그래서 바로 모델 후보 점수에 쓴다.
- 치수·가려진 부분·급배수·콘센트 위치·제품 모델명은 스키마에 없어 받을 수 없다. 모르는 것은 unknowns에 적는다.
- 키가 없거나 실패하면 FurnitureAIUnavailable / FurnitureAIFailed. 부르는 쪽은 말로만 고르거나 사진을 못 읽었다고 알린다.
- 구독 로그인 토큰으로 부르지 않는다 (CLAUDE.md). 사진은 저장하지 않는다.
"""
from __future__ import annotations

import base64
import json
import logging
import os
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from .ai_style import CHAT_PROVIDERS, chat_client, chat_extra

log = logging.getLogger(__name__)
PROMPT_VERSION = "furn-v1"

Kind = Literal["sofa", "armchair", "chair", "coffee_table", "dining_table", "tv_console", "storage", "island", "pendant", "other"]
Form = Literal["curved", "chaise", "chaise_left", "chaise_right", "modular", "quilted", "boxy", "slim", "low", "rounded_arm",
               "headrest", "round", "oval", "rectangular", "pedestal", "nesting", "sculpted", "legs_visible", "waterfall",
               "fluted", "framed", "handleless", "drawers", "doors", "open_shelf", "plinth", "sideboard", "flush", "cantilever",
               "wishbone", "cross_base", "wire", "pleated", "straight"]
Material = Literal["fabric", "boucle", "velvet", "leather", "oak", "walnut", "dark_wood", "marble", "stone", "glass", "metal",
                   "painted", "lacquer"]
Tone = Literal["light", "mid", "dark"]
Color = Literal["cream", "white", "beige", "grey", "black", "brown", "mustard", "cognac", "clear", "oak", "walnut"]

SYSTEM = """실내 사진 한 장에서 가구를 하나씩 보고 스키마에 맞춰 적는다.
- 보이는 가구마다 objects에 하나: kind(종류), forms(모양), materials(겉 재질, 넓은 것부터), tone(밝기), color(색 계열),
  proportion(비율), place(사진 속 자리). 사진 전체 분위기를 모든 가구에 복사하지 않는다. 그 가구에서 보이는 것만 적는다.
- 소파 끝에 다리를 뻗는 긴 칸이 있으면 chaise, 앉은 사람 기준 왼쪽이면 chaise_left, 오른쪽이면 chaise_right.
- relations: 소파가 보는 쪽(sofa_faces), 소파 앞 낮은 테이블(table_in_front_of_sofa), 벽을 따라 둔 수납(storage_along_wall),
  아일랜드(island), 아일랜드 위 펜던트(pendant_over_island), 키큰장이 있는 쪽(tall_cabinet_side). 모르면 null / unknown.
- 치수, 가려진 부분, 급배수·콘센트 위치, 제품 모델명은 적지 않는다. 확실하지 않은 것은 unknowns에 짧게 적는다.
- 고객 문장이 있으면 볼 가구의 우선순위에만 쓴다. 사진에 없는 가구를 만들지 않는다. 가전(냉장고·정수기 등)은 kind=other."""


class SeenObject(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Kind
    forms: list[Form] = Field(default_factory=list, max_length=8)
    materials: list[Material] = Field(default_factory=list, max_length=4)
    tone: Optional[Tone] = None
    color: Optional[Color] = None
    proportion: Optional[Literal["long_low", "compact", "tall", "wide", "square"]] = None
    place: Optional[Literal["left", "center", "right", "back", "front", "along_wall", "middle"]] = None


class SeenRelations(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sofa_faces: Optional[Literal["tv", "window", "wall", "open", "unknown"]] = None
    table_in_front_of_sofa: Optional[bool] = None
    storage_along_wall: Optional[bool] = None
    island: Optional[bool] = None
    pendant_over_island: Optional[bool] = None
    tall_cabinet_side: Optional[Literal["left", "right", "both", "none", "unknown"]] = None


class FurnitureObservation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    room: Literal["living", "kitchen", "dining", "bedroom", "other", "unknown"] = "unknown"
    objects: list[SeenObject] = Field(default_factory=list, max_length=12)
    relations: SeenRelations = Field(default_factory=SeenRelations)
    unknowns: list[str] = Field(default_factory=list, max_length=8)


class FurnitureAIUnavailable(RuntimeError):
    pass


class FurnitureAIFailed(RuntimeError):
    pass


def validate(data: dict) -> dict:
    """모델이 준 것(또는 테스트가 바꿔 끼운 것)을 스키마로 다시 거른 dict."""
    extra = {k: data[k] for k in ("analyzed_by",) if k in data}
    return {**FurnitureObservation.model_validate({k: v for k, v in data.items() if k not in extra}).model_dump(), **extra}


def _response_format() -> dict:
    from .ai_reference import _gemini_schema
    return {"type": "json_schema", "json_schema": {"name": "FurnitureObservation",
                                                   "schema": _gemini_schema(FurnitureObservation.model_json_schema())}}


def observe(data: bytes, mime: str, *, request: str | None = None) -> dict:
    """사진 → FurnitureObservation (dict). 공급자·모델은 ai_reference와 같다 (REF_AI_PROVIDER 등)."""
    from .ai_reference import _model, provider
    p = provider()
    if p is None:
        raise FurnitureAIUnavailable("사진 분석 모델이 설정되지 않았어요 (서버 .env에 API 키 필요)")
    model = _model(p)
    b64 = base64.b64encode(data).decode()
    user = "가구를 하나씩 관찰해 주세요."
    if request:
        user += "\n고객 요청(볼 가구의 우선순위): " + json.dumps(request[:1000], ensure_ascii=False)
    timeout = float(os.getenv("REF_AI_TIMEOUT_S", 60))
    try:
        if p in CHAT_PROVIDERS:
            oc = chat_client(p, timeout=timeout, max_retries=1)
            gemini = p == "gemini"
            r = oc.chat.completions.parse(model=model, response_format=_response_format() if gemini else FurnitureObservation, messages=[
                {"role": "system", "content": SYSTEM},
                {"role": "user", "content": [{"type": "text", "text": user},
                                             {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}}]}],
                **(chat_extra(p, model) if gemini else {}))
            msg = r.choices[0].message
            out = (json.loads(msg.content) if msg.content else None) if gemini else (msg.parsed.model_dump() if msg.parsed else None)
        else:
            import anthropic
            client = anthropic.Anthropic(timeout=timeout, max_retries=1)
            r = client.beta.messages.parse(model=model, max_tokens=2000, system=SYSTEM, output_format=FurnitureObservation,
                                           messages=[{"role": "user", "content": [
                                               {"type": "image", "source": {"type": "base64", "media_type": mime, "data": b64}},
                                               {"type": "text", "text": user}]}])
            parsed = getattr(r, "parsed_output", None)
            out = parsed.model_dump() if parsed is not None else None
        if out is None:
            raise FurnitureAIFailed("사진 관찰 결과가 비어 있어요")
        return validate({**out, "analyzed_by": {"model": model, "prompt_version": PROMPT_VERSION}})
    except FurnitureAIFailed:
        raise
    except Exception as e:
        log.warning("가구 사진 관찰 실패: %s", e)
        raise FurnitureAIFailed("사진을 읽지 못했어요") from None
