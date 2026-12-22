"""하우니에 '#번호'로 집은 대상을 어떻게 고칠지 읽는다: 지우기 · 옮기기 · 돌리기 · 그 벽에 맞춤장 설계.

AI는 말을 동작 하나와 숫자로만 옮긴다. 어디로 옮길지·막히는지는 서비스(service_target)가 계산한다.
키가 없거나 실패하면 같은 것을 규칙으로 읽는다.
"""
from __future__ import annotations

import json
import logging
import os
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .ai_style import CHAT_PROVIDERS, chat_client, chat_extra, chat_model, pick_provider

log = logging.getLogger(__name__)


class TargetEdit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["remove", "move", "rotate", "cabinet", "paint", "none"] = Field(
        description="지우기·옮기기·돌리기·맞춤장 설계(cabinet)·마감 바꾸기(paint). 모두 아니면 none")
    right_cm: float = Field(0, ge=-1000, le=1000, description="대상 앞에 서서 볼 때 오른쪽 +, 왼쪽 - (cm)")
    forward_cm: float = Field(0, ge=-1000, le=1000, description="대상 앞쪽 +, 뒤쪽(등 쪽) - (cm)")
    turn_deg: float = Field(0, ge=-360, le=360, description="위에서 볼 때 시계 방향 +, 반시계 - (도)")
    finish_kind: Literal["wall", "floor"] | None = Field(None, description="paint에서 바꿀 벽 또는 바닥")
    finish_scope: Literal["wall", "area"] | None = Field(None, description="번호로 고른 벽만 또는 명시적으로 요청한 방·영역 전체")
    finish_temperature: Literal["warm", "cool"] | None = Field(None, description="의도한 색감이 따뜻한지 차가운지")


SYSTEM = """고객이 집 3D 화면에서 고른 대상(#번호)을 어떻게 바꿀지 말한다. 대상 정보는 아래에 있다.
말을 동작 하나로만 옮겨라: remove(지우기·빼기·치우기), move(옮기기), rotate(돌리기),
cabinet(그 자리에 맞춤장·수납장·붙박이장을 설계하거나 만들기), paint(벽·바닥의 색이나 마감 변경), 그 밖은 none.
벽·문·창·영역을 가리키며 '벽 색 따뜻하게 바꿔줘', '이 벽을 좀 더 포근한 톤으로'라고 하면
paint, finish_kind=wall, finish_temperature=warm을 반환한다. 바닥재를 바꾸라는 말이면 finish_kind=floor다.
벽을 하나 골랐고 '이 벽' 또는 고른 벽의 색을 말하면 finish_scope=wall이다. 방·영역 전체 벽지를
바꾸라는 말이면 finish_scope=area다. 벽의 위치를 설명하는 방 이름만으로 범위를 넓히지 않는다.
색·마감만 바꾸는 요청에서 cabinet을 고르지 않는다. 가전이나 장을 고른 경우 그 자체의 색은 paint 범위가 아니다.
move는 말한 거리만 cm로. 왼쪽·오른쪽은 대상 앞에 서서 볼 때 기준. 거리를 말하지 않았으면 0.
rotate는 말한 각도. 각도를 말하지 않았으면 90, 반대로·뒤로 돌리면 180, 왼쪽(반시계)으로 돌리면 음수.
짐작하지 마라."""

REMOVE = re.compile(r"삭제|지워|지우|없애|제거|치워|빼\s*(줘|주세요|버려|$)")
ROTATE = re.compile(r"돌려|돌리|회전")
DEG = re.compile(r"(\d+(?:\.\d+)?)\s*도")
DIST = re.compile(r"(\d+(?:\.\d+)?)\s*(cm|센티|센치|mm|밀리|m|미터)", re.I)
UNIT_CM = {"cm": 1, "센티": 1, "센치": 1, "mm": 0.1, "밀리": 0.1, "m": 100, "미터": 100}
# 맞춤장 설계: 장 이름과 만들기 말이 함께 있을 때만 ("맞춤장 왼쪽으로 옮겨"는 옮기기)
CABINET = re.compile(r"(맞춤\s*(장|가구)|수납장|붙박이|빌트인|(^|\s)장|(냉장고|오븐|가전|키\s*큰|팬트리|신발|스타일러|세탁기|워시타워)\s*장)"
                     r"(?=.*(설계|짜|만들|넣|달아|붙여|놓|배치|두고|원해|싶))")
MOVE = re.compile(r"옮겨|옮기|이동|밀어|당겨|붙여|쪽으로")


def rule_target(text: str) -> TargetEdit:
    t = re.sub(r"#[0-9a-f]{4,8}", " ", text or "", flags=re.I)
    if REMOVE.search(t):
        return TargetEdit(action="remove")
    if CABINET.search(t):
        return TargetEdit(action="cabinet")
    if ROTATE.search(t):
        m = DEG.search(t)
        deg = float(m.group(1)) if m else (180.0 if re.search(r"반대|뒤로|거꾸로", t) else 90.0)
        return TargetEdit(action="rotate", turn_deg=-deg if re.search(r"왼쪽|반시계", t) else deg)
    m = DIST.search(t)
    cm = float(m.group(1)) * UNIT_CM[m.group(2).lower()] if m else 0.0
    right = (-cm if "왼" in t else cm if "오른" in t else 0.0)
    fwd = (cm if re.search(r"앞", t) else -cm if re.search(r"뒤|벽\s*쪽", t) else 0.0)
    if right or fwd or MOVE.search(t):
        return TargetEdit(action="move", right_cm=right, forward_cm=fwd)
    return TargetEdit(action="none")


def read_target(text: str, targets: list[dict], *, client=None) -> tuple[TargetEdit, str]:
    """(동작, engine). engine = openai | gemini | rules. targets: [{hash, kind, label}] (AI에 대상 정보로만 넘긴다)"""
    provider = pick_provider() if client is None else "openai"
    if provider not in CHAT_PROVIDERS:
        return rule_target(text), "rules"
    t = re.sub(r"#[0-9a-f]{4,8}", " ", text or "", flags=re.I)
    if (rule := rule_target(text)).action == "cabinet" and not MOVE.search(t) and not ROTATE.search(t):
        # 장 이름 + 짜기 말(옮기기·돌리기 말 없이)은 뜻이 하나다. AI가 none으로 읽어 맞춤장 대화가 안 열리지 않게
        return rule, "rules"
    try:
        if client is None:
            client = chat_client(provider, timeout=float(os.getenv("STYLE_AI_TIMEOUT_S", "40")), max_retries=1)
        model = chat_model(provider)
        about = json.dumps([{k: t[k] for k in ("hash", "kind", "label")} for t in targets], ensure_ascii=False)
        r = client.chat.completions.parse(model=model, response_format=TargetEdit, **chat_extra(provider, model),
                                          messages=[{"role": "system", "content": f"{SYSTEM}\n대상: {about}"},
                                                    {"role": "user", "content": text}])
        msg = r.choices[0].message
        if getattr(msg, "refusal", None) or msg.parsed is None:
            return rule_target(text), "rules"
        return msg.parsed, provider
    except Exception as e:  # noqa: BLE001 - 키·네트워크·한도: 규칙으로 계속
        log.warning("대상 고치기 해석 실패 → 규칙: %s", type(e).__name__)
        return rule_target(text), "rules"


from .hauni_scope import SCOPE_RULE  # noqa: E402  하우니 범위 밖 말은 따르지 않는다 (지예 12-22)
SYSTEM = SYSTEM + "\n" + SCOPE_RULE
