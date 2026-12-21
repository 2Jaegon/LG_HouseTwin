"""디자인 프로필: 고객이 말한 색·분위기 낱말 → 우리 마감 조합 2~3개 (docs/hauni-flow/REFERENCE_PLAN.md L3).

data/finishes/design_profiles.json. 프로필은 사진이 아니라 우리 마감 id의 묶음이다. 있는 마감 조합(kitchen_palette)은 palette_id로 잇고,
모자란 색은 groups로 직접 적는다. 배치·치수·설치 판정과는 무관하고, 입히는 것은 지금 있는 마감 적용 길이 한다 (L4).
"""
from __future__ import annotations

import json
import re

from . import kitchen_palette, style_ref, styles
from .cabinet import FINISHES_PATH, palette as cabinet_palette

PROFILES_PATH = FINISHES_PATH.with_name("design_profiles.json")
# 팀원 레퍼런스 태그 낱말 중 우리 마감으로 나타낼 수 있는 것. 몰딩 도어·옐로 같은 것은 그릴 수 없어 넣지 않는다
COLORS = ("white", "black", "gray", "beige", "green", "blue")
TAGS = COLORS + ("wood_look", "stone_look", "bright_mood", "warm_mood", "modern")
WORDS = {
    "화이트": "white", "하얀": "white", "흰": "white", "블랙": "black", "검정": "black", "다크": "black", "차콜": "black",
    "그레이지": "beige", "그레이": "gray", "회색": "gray", "베이지": "beige", "크림": "beige", "아이보리": "beige",
    "그린": "green", "초록": "green", "세이지": "green", "네이비": "blue", "블루": "blue", "파란": "blue",
    "우드": "wood_look", "원목": "wood_look", "나무": "wood_look", "오크": "wood_look", "월넛": "wood_look",
    "대리석": "stone_look", "마블": "stone_look", "스톤": "stone_look", "석재": "stone_look",
    "밝은": "bright_mood", "환한": "bright_mood", "따뜻": "warm_mood", "포근": "warm_mood", "모던": "modern",
}
_BY_LENGTH = sorted(WORDS, key=lambda w: -len(w))  # '그레이지'를 '그레이'로 읽지 않게

_cache: list[dict] | None = None


def validate(p: dict) -> dict:
    """프로필 하나를 검사한다. 우리에게 없는 마감·부위·꼬리표가 하나라도 있으면 ValueError."""
    pid = p.get("profile_id")

    def fail(msg):
        raise ValueError(f"디자인 프로필 {pid}: {msg}")
    if not pid or p.get("room") != "kitchen":
        fail("profile_id와 room(kitchen)이 필요해요")
    if "ready_for_preview" in p and not isinstance(p["ready_for_preview"], bool):
        fail("ready_for_preview는 참/거짓이어야 해요")
    if not p.get("tags") or (unknown := set(p["tags"]) - set(TAGS)):
        fail(f"모르는 꼬리표예요 {sorted(unknown) if p.get('tags') else '(없음)'}")
    if set(p.get("styles") or []) - set(styles.STYLES):
        fail("모르는 스타일이에요")
    if p.get("palette_id"):
        kitchen_palette.get(p["palette_id"])  # 없으면 ValueError
        return p
    if not p.get("label") or not p.get("groups"):
        fail("label과 groups가 필요해요")
    for group, fin in p["groups"].items():
        if group not in kitchen_palette.GROUPS or not fin:
            fail(f"없는 부위이거나 비었어요 ({group})")
        slots = kitchen_palette._slots(group)
        for slot, fid in fin.items():
            if slot not in slots or fid not in {f["id"] for f in cabinet_palette()[slots[slot]]}:
                fail(f"쓸 수 없는 마감이에요 ({group}.{slot} = {fid})")
    return p


def profiles() -> list[dict]:
    """모든 프로필. 하나라도 틀리거나 id가 겹치면 ValueError."""
    global _cache
    if _cache is None:
        items = [validate(p) for p in json.loads(PROFILES_PATH.read_text(encoding="utf-8"))["profiles"]]
        if len({p["profile_id"] for p in items}) != len(items):
            raise ValueError("디자인 프로필 id가 겹쳐요")
        _cache = items
    return _cache


def groups(p: dict) -> dict:
    """부위별 마감. assembly_palette가 받는 groups와 같은 모양이다."""
    return kitchen_palette.get(p["palette_id"])["groups"] if p.get("palette_id") else p["groups"]


def tags_for(words: list[str]) -> list[str]:
    """말한 색·마감 낱말 → 꼬리표 (말한 순서, 같은 것은 한 번). 모르는 낱말은 버린다."""
    out = []
    for word in words or []:
        rest = word
        for w in _BY_LENGTH:
            if w in rest:
                rest = rest.replace(w, " ")
                if WORDS[w] not in out:
                    out.append(WORDS[w])
    return out


def _requested_styles(words: list[str]) -> list[str]:
    """Reuse the shared style vocabulary, keeping existing colour/material requests intact."""
    # Match leftmost first: a longer suffix such as 유럽풍 must not consume 북유럽풍.
    pattern = re.compile("|".join(re.escape(w) for w in sorted(styles.STYLE_WORDS, key=len, reverse=True)))
    # '따뜻한'처럼 프로필 낱말('따뜻')을 품은 말은 이미 꼬리표로 읽었다. 스타일 축으로 또 세면 그 축이 없는 색 프로필이 다 빠진다
    named = [m.group() for text in words or [] for m in pattern.finditer(text) if not any(w in m.group() for w in WORDS)]
    return list(dict.fromkeys(axis for name in named for axis in styles.STYLE_WORDS[name]))


def _palette_styles(references) -> dict[str, set[str]]:
    """Join reviewed references to palettes explicitly; never infer from an id or colour.

    Reference/photo identifiers stay inside this function and are not public results.
    """
    path = style_ref.REF_DIR / "style_tags.json"
    try:
        tags = json.loads(path.read_text(encoding="utf-8"))["references"]
    except (OSError, ValueError, KeyError):
        return {}
    result = {}
    for ref in references:
        meta = tags.get(ref.referenceId) or {}
        if not ref.paletteId or not ref.analyzed_by.get("photo_checked") or meta.get("space") != "kitchen":
            continue
        registered = set(meta.get("styles") or []) & set(styles.STYLES)
        result.setdefault(ref.paletteId, set()).update(registered)
    return result


def _look(g: dict) -> tuple:
    """벽 쪽 장이 어떻게 보이는지. 섬만 다른 조합은 섬이 없는 집에서 똑같이 보이므로 함께 내놓지 않는다."""
    return tuple((g.get(k) or {}).get(s) for k, s in (("upper", "front"), ("lower", "front"), ("tall", "front"), ("counter", "top")))


def rank(words: list[str], limit: int = 3) -> list[dict]:
    """말과 맞는 프로필을 가까운 순으로 limit개까지. 맞는 것이 없으면 빈 목록 (짐작으로 내놓지 않는다).
    순서: 말한 색이 맞는 수 → 맞은 꼬리표 수 → 말하지 않은 색이 적은 것 → 목록 순서."""
    want = tags_for(words)
    requested_styles = _requested_styles(words)
    references = style_ref.builtin() if requested_styles else []
    palette_styles = _palette_styles(references) if requested_styles else {}
    reviewed = {ref.referenceId for ref in references if ref.analyzed_by.get("photo_checked")}
    requested_colors = set(want) & set(COLORS)
    scored = []
    for n, p in enumerate(profiles()):
        if p.get("ready_for_preview") is False:
            continue
        direct_styles = p.get("styles", ()) if p.get("reference_id") in reviewed else ()
        profile_styles = palette_styles.get(p.get("palette_id"), set()) | set(direct_styles)
        matched_styles = [axis for axis in requested_styles if axis in profile_styles]
        if requested_styles and not matched_styles:
            continue
        matched = [t for t in want if t in p["tags"]]
        if requested_colors and not requested_colors.intersection(matched):
            continue  # 해당 색이 없으면 분위기만 맞는 다른 색으로 채우지 않는다
        if matched or matched_styles:
            color = sum(t in COLORS for t in matched)
            extra = sum(t in COLORS and t not in want for t in p["tags"])
            scored.append(((-len(matched_styles), -color, -len(matched), extra, not p.get("reference_id"), n),
                           p, matched, matched_styles))
    out, seen = [], set()
    for _, p, matched, matched_styles in sorted(scored, key=lambda x: x[0]):
        g = groups(p)
        if _look(g) in seen:
            continue
        seen.add(_look(g))
        label = p.get("label") or kitchen_palette.get(p["palette_id"])["label"]
        out.append({"profile_id": p["profile_id"], "label": label, "palette_id": p.get("palette_id"), "tags": list(p["tags"]),
                    "matched": list(dict.fromkeys([*matched, *matched_styles])), "groups": g,
                    **({"style_tags": [styles.STYLES[axis]["label"] for axis in p["styles"]]} if p.get("styles") else {}),
                    **({"matched_styles": [{"id": axis, "label": styles.STYLES[axis]["label"]} for axis in matched_styles]}
                       if matched_styles else {})})
        if len(out) == limit:
            break
    return out
