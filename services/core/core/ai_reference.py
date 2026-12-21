"""레퍼런스 사진 분석 모델 (docs/builtin-layout/PLAN.md Phase 5). 일반 대화(하우니)와 따로 둔다.

- 하우니 대화는 지금 규칙(정규식) 해석이라 이미지를 볼 수 없다. 그래서 사진 분석은 이 모듈이 따로 맡고, 모델은 .env로 바꾼다:
  REF_AI_PROVIDER (claude|openai|gemini, 비우면 STYLE_AI_PROVIDER, 그것도 없으면 키가 있는 쪽),
  REF_AI_MODEL (Claude), REF_AI_OPENAI_MODEL (OpenAI), REF_AI_GEMINI_MODEL (Gemini), REF_AI_TIMEOUT_S.
- 키는 서버 .env에만 있다. 웹에 키를 보내지 않는다. 구독 로그인 토큰으로 부르지 않는다 (CLAUDE.md).
- 결과는 recommender.style_ref.ReferenceAnalysis 스키마로만 받는다(구조화 출력 + 다시 검증). 치수·모델명·좌표는 스키마에 없어 받을 수 없다.
- 키가 없거나 실패하면 RefAIUnavailable / RefAIFailed. 기본 제공 레퍼런스(미리 분석한 JSON)와 규칙 추천은 이와 상관없이 돈다.
"""
from __future__ import annotations

import base64
import json
import logging
import os

from recommender.style_ref import ReferenceAnalysis, validate

from .ai_style import CHAT_PROVIDERS, GEMINI_MODEL, chat_client, chat_extra, gemini_keys

log = logging.getLogger(__name__)
PROMPT_VERSION = "ref-v4"
SYSTEM = """주방 인테리어 사진 한 장을 보고 구조적 특징을 스키마에 맞춰 적는다. 한국어로 짧게.
- 보이는 것만 적는다. 안 보이거나 확실하지 않으면 null / unknown으로 두고 unknownFields에 이름을 넣는다.
- 고객 문장이 함께 있으면 사진에서 찾을 특징의 우선순위에만 쓴다. 문장에 있더라도 사진에서 보이지 않는 특징은 적지 않는다.
- 레이아웃은 사진에 보이는 벽 구성으로 고른다. 하나로 정할 수 없으면 alternatives에 가설을 넣고 confidence를 낮춘다.
- 아일랜드 끝과 기준 장이 보일 때만 layoutPreferences의 island_aspect_ratio (긴 면/짧은 면, 1~8), island_length_share (아일랜드 긴 면/주요 장 줄 길이, 0.15~0.95), island_position (주요 장 줄 기준 center/offset_start/offset_end), island_alignment (parallel/perpendicular)을 추정한다. 원근이 심하거나 방향이 불명확하면 unknown/null로 둔다. 픽셀·실측값으로 환산하지 않는다.
- 장 앞선이 이어지는지 wallFill.continuous_front에, 상판과 코너가 이어지는지 counter.continuous와 counter.corner_joined에 기록한다.
- 치수, 제품 모델명, 급배수 위치, 설치 규격은 적지 않는다. 내부 장 프리셋 이름이나 presetRules도 만들지 않는다.
- 색은 사진에서 본 대표색을 #rrggbb로. 아일랜드 도어(island), 상판(island_counter), 측판(island_side), 벽면 장 측판(side), 일반 상판(counter), 벽(wall), 바닥(floor), 벽 타일(backsplash)을 나눠 기록한다. 부위별 재질 종류도 보이는 대로 쓴다. 상판 재질이 측판을 따라 바닥까지 이어지면 detailPreferences.end_panel=waterfall로 적는다.
- 상부장(상판 위 벽에 달린 장), 하부장(상판 아래 줄), 키큰장(바닥부터 높은 장), 아일랜드(벽면 장과 떨어진 작업대)를 먼저 구분한다. 각 그룹에서 도어 전면(upper/lower/tall/island)과 옆 면(upper_side/lower_side/tall_side/island_side)은 서로 다른 관찰값이다. 아일랜드 옆판을 하부장 측판이나 아일랜드 도어로 기록하지 않는다. 부위가 보이지 않으면 다른 부위의 색을 복사하지 않는다.
- referenceId는 주어진 값을, title은 특징을 한 줄로."""


class RefAIUnavailable(RuntimeError):
    pass


class RefAIFailed(RuntimeError):
    pass


def provider() -> str | None:
    has = {"claude": bool(os.getenv("ANTHROPIC_API_KEY")), "openai": bool(os.getenv("OPENAI_API_KEY")),
           "gemini": bool(gemini_keys())}
    want = (os.getenv("REF_AI_PROVIDER") or os.getenv("STYLE_AI_PROVIDER") or "").strip().lower()
    if want in has and has[want]:
        return want
    return next((p for p in ("claude", "openai", "gemini") if has[p]), None)


def _model(p: str | None) -> str | None:
    if p == "claude":
        return os.getenv("REF_AI_MODEL") or "claude-opus-5-5"
    if p == "openai":
        return os.getenv("REF_AI_OPENAI_MODEL") or "gpt-5-mini"
    if p == "gemini":
        return os.getenv("REF_AI_GEMINI_MODEL") or GEMINI_MODEL
    return None


def status() -> dict:
    """화면에 보여 줄 분석 모델 상태 (키 값은 내보내지 않는다)."""
    p = provider()
    model = _model(p)
    return {"available": p is not None, "provider": p, "model": model, "prompt_version": PROMPT_VERSION, "chat_can_see_images": False,
            "note": "하우니 대화는 규칙 해석이라 사진을 볼 수 없어 사진 분석 모델을 따로 써요"}


def _gemini_schema(node):
    """Gemini의 구조화 출력 문법에서 제약을 줄이고 원래 모델로 후검증한다."""
    if isinstance(node, list):
        return [_gemini_schema(item) for item in node]
    if not isinstance(node, dict):
        return node
    annotations = {"title", "default", "minLength", "maxLength", "minItems", "maxItems", "minimum", "maximum"}
    return {
        key: {name: _gemini_schema(field) for name, field in value.items()}
        if key in ("$defs", "properties") else _gemini_schema(value)
        for key, value in node.items() if key not in annotations
    }


def _gemini_response_format() -> dict:
    schema = _gemini_schema(ReferenceAnalysis.model_json_schema())
    properties = schema["properties"]
    properties.pop("analyzed_by", None)  # 서버가 기록한다.
    properties.pop("presetRules", None)  # 프리셋은 등록한 레퍼런스에서만 온다.
    properties.pop("photoSpace", None)
    properties.pop("photoPins", None)
    schema.get("$defs", {}).pop("PhotoPin", None)
    return {"type": "json_schema", "json_schema": {"name": "PhotoReference", "schema": schema}}


def sample_photo_regions(pixels, points, *, unique_surfaces=True):
    """Return EXIF-aligned patches, or one per visible surface for legacy callers."""
    from statistics import median_low
    from PIL import Image

    size = pixels.size
    radius = max(1, min(8, round(min(size) * .006)))
    seen, locations = set(), set()
    for pin in points:
        x, y = (round(v / 1000 * (n - 1)) for v, n in zip((pin.x, pin.y), size))
        if (unique_surfaces and pin.surface in seen) or (x, y) in locations:
            continue
        crop = pixels.crop((max(0, x-radius), max(0, y-radius),
                            min(size[0], x+radius+1), min(size[1], y+radius+1)))
        rgba = crop.get_flattened_data() if hasattr(Image.Image, "get_flattened_data") else crop.getdata()
        colors = [p[:3] for p in rgba if p[3] >= 192]
        if not colors:
            continue
        seen.add(pin.surface)
        locations.add((x, y))
        rgb = tuple(median_low(channel) for channel in zip(*colors))
        yield pin, "#" + "".join(f"{v:02x}" for v in rgb), colors


def analyze_pins(data: bytes, mime: str, ref_id: str, *, request: str | None = None) -> ReferenceAnalysis:
    """Use the vision model for surface locations. Measure the colors in the uploaded image."""
    from io import BytesIO
    from typing import Literal, get_args

    from PIL import Image, ImageOps
    from pydantic import BaseModel, ConfigDict, Field
    from recommender.style_ref import Materials, PhotoPin, PhotoPoint, PhotoSpace

    class PinScan(BaseModel):
        model_config = ConfigDict(extra="forbid")
        space: PhotoSpace
        layout: Literal["straight", "l", "u", "galley", "island", "peninsula", "unknown"]
        island_alignment: Literal["parallel", "perpendicular", "unknown"] = "unknown"
        island_end: Literal["waterfall", "panel", "unknown"] = "unknown"
        pins: list[PhotoPoint] = Field(max_length=13)

    p = provider()
    if p is None:
        raise RefAIUnavailable("사진 분석 모델이 설정되지 않았어요.")
    model = _model(p)
    system = """주방 레퍼런스 사진에서 색을 잴 핀만 찾으세요.
space: 실제 주방 사진이면 kitchen, 다른 방은 other, 방 사진이 아니면 not_room, 판단이 어려우면 unknown.
layout: 사진의 주방 구성. 아일랜드 작업대가 있으면 island. 확실하지 않으면 unknown.
island_alignment: 아일랜드가 벽면 장과 나란하면 parallel, 직각이면 perpendicular.
island_end: 상판과 같은 재질이 끝판을 타고 흘러내리면 waterfall, 일반 측판이면 panel. 안 보이면 unknown.
핀의 x와 y는 사진 왼쪽 위가 (0, 0), 오른쪽 아래가 (1000, 1000)인 정수 좌표입니다.
상부장 도어 upper, 상부장 옆면 upper_side, 하부장 도어 lower, 하부장 옆면 lower_side,
벽면 조리대 counter, 키큰장 도어 tall, 키큰장 옆면 tall_side를 구분하세요.
아일랜드 도어 island, 윗면 island_counter, 끝판 island_side는 각각 따로 찍으세요.
벽 wall, 벽 타일 backsplash, 바닥 floor도 명확하게 보이면 찍으세요.
표면당 하나, 모서리·손잡이·가전·반사광·짙은 그림자에서 떨어진 대표 위치에 찍으세요.
사진에서 보이는 면만 찍으세요. 색 이름이나 HEX 값은 쓰지 말고 재질만 고르세요.
재질이 불명확하면 unknown. 다른 방이나 주방장을 볼 수 없는 사진이면 pins는 빈 목록입니다."""
    user = "보이는 주방 면의 핀 좌표를 반환해 주세요."
    if request:
        user += "\n사진에서 먼저 볼 부위: " + json.dumps(request[:500], ensure_ascii=False)
    try:
        with Image.open(BytesIO(data)) as uploaded:
            if uploaded.width * uploaded.height > 20_000_000:
                raise ValueError("image is too large")
            pixels = ImageOps.exif_transpose(uploaded).convert("RGBA")
        small = pixels.convert("RGB")
        small.thumbnail((1200, 1200))
        encoded = BytesIO()
        small.save(encoded, format="JPEG", quality=88)
        b64 = base64.b64encode(encoded.getvalue()).decode()
        if p in CHAT_PROVIDERS:
            oc = chat_client(p, timeout=22, max_retries=0)
            fmt = ({"type": "json_schema", "json_schema": {"name": "KitchenPhotoPins", "schema": _gemini_schema(PinScan.model_json_schema())}}
                   if p == "gemini" else PinScan)
            r = oc.chat.completions.parse(model=model, response_format=fmt, messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": [{"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}},
                                            {"type": "text", "text": user}]}], **chat_extra(p, model))
            message = r.choices[0].message
            scan = PinScan.model_validate_json(message.content) if p == "gemini" else message.parsed
        else:
            import anthropic
            client = anthropic.Anthropic(timeout=28, max_retries=0)
            r = client.beta.messages.parse(model=model, max_tokens=1000, system=system, output_format=PinScan,
                                           messages=[{"role": "user", "content": [
                                               {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": b64}},
                                               {"type": "text", "text": user}]}])
            scan = getattr(r, "parsed_output", None)
    except Exception as e:
        log.warning("주방 사진 핀 분석 실패 (%s): %s", p, type(e).__name__)
        raise RefAIFailed("사진의 가구 표면을 확인하지 못했어요.") from None
    if scan is None:
        raise RefAIFailed("사진 분석 결과가 비어 있어요.")

    materials, points = {}, []
    for pin, color, _ in sample_photo_regions(pixels, scan.pins if scan.space == "kitchen" else ()):
        points.append(PhotoPin(**pin.model_dump(), hex=color))
        materials[pin.surface] = color
        field = Materials.model_fields.get(pin.surface + "_kind")
        if field and pin.kind in get_args(field.annotation):
            materials[pin.surface + "_kind"] = pin.kind
    floor_kind = next((pin.kind for pin in points if pin.surface == "floor" and pin.kind in ("wood", "tile")), "unknown")
    return ReferenceAnalysis(referenceId=ref_id, title="붙인 주방 사진", photoSpace=scan.space, photoPins=points,
                             materialPreferences=Materials.model_validate(materials),
                             colorPalette=list(dict.fromkeys(pin.hex for pin in points))[:8],
                             layoutPreferences={"primary": scan.layout, "island_alignment": scan.island_alignment},
                             detailPreferences={"floor_kind": floor_kind, "end_panel": scan.island_end},
                             analyzed_by={"source": "사진 핀", "model": getattr(r, "model", None) or model,
                                          "prompt_version": "pins-v1", "photo_checked": True})


def analyze(data: bytes, mime: str, ref_id: str, client=None, *, request: str | None = None) -> ReferenceAnalysis:
    p = "claude" if client is not None else provider()
    if p is None:
        raise RefAIUnavailable("사진 분석 모델이 설정되지 않았어요 (서버 .env에 API 키 필요). 기본 레퍼런스는 그대로 쓸 수 있어요")
    st = status()
    model = st["model"] or "claude-opus-5-5"
    b64 = base64.b64encode(data).decode()
    user = f"referenceId: {ref_id}"
    if request:
        user += "\n고객 요청(사진에서 볼 특징의 우선순위): " + json.dumps(request[:1000], ensure_ascii=False)
    try:
        if p in CHAT_PROVIDERS:
            oc = chat_client(p, timeout=float(os.getenv("REF_AI_TIMEOUT_S", 60)), max_retries=1)
            gemini = p == "gemini"
            fmt = _gemini_response_format() if gemini else ReferenceAnalysis
            r = oc.chat.completions.parse(model=model, response_format=fmt, messages=[
                {"role": "system", "content": SYSTEM},
                {"role": "user", "content": [{"type": "text", "text": user}, {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}}]}],
                **(chat_extra(p, model) if gemini else {}))
            message = r.choices[0].message
            if gemini:
                observed = json.loads(message.content) if message.content else None
                if isinstance(observed, dict):
                    observed.pop("presetRules", None)
                out = ReferenceAnalysis.model_validate(observed) if observed is not None else None
            else:
                out = message.parsed
        else:
            if client is None:
                import anthropic
                client = anthropic.Anthropic(timeout=float(os.getenv("REF_AI_TIMEOUT_S", 60)), max_retries=1)
            r = client.beta.messages.parse(model=model, max_tokens=3000, system=SYSTEM, output_format=ReferenceAnalysis,
                                           messages=[{"role": "user", "content": [
                                               {"type": "image", "source": {"type": "base64", "media_type": mime, "data": b64}},
                                               {"type": "text", "text": user}]}])
            out = getattr(r, "parsed_output", None)
    except Exception as e:
        log.warning("레퍼런스 분석 실패: %s", type(e).__name__)
        raise RefAIFailed("사진을 분석하지 못했어요. 기본 레퍼런스나 규칙 추천은 그대로 쓸 수 있어요") from None
    if out is None:
        raise RefAIFailed("분석 결과가 비어 있어요")
    data = out.model_dump()
    data["referenceId"] = ref_id
    used_model = getattr(r, "model", None) or model
    data["analyzed_by"] = {"source": "사진 분석", "model": used_model,
                           "prompt_version": PROMPT_VERSION, "photo_checked": True}
    return validate(data)  # 다시 검증한 것만 넘긴다
