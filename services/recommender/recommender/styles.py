"""하우니 스타일 사전: 고객이 쓰는 스타일 말 → 고정된 하위 스타일 (docs/hauni-flow/PLAN.md 2-A).

- 자주 쓰는 말은 이 표로만 바꾼다. 같은 말은 늘 같은 해석이 나온다 (LLM에 맡기지 않는다).
- 순수 데이터·계산만 한다.
"""
from __future__ import annotations

import re

# 말 → 하위 스타일 id. 긴 말부터 지워 가며 찾는다 ('북유럽'을 '유럽'으로 세지 않게).
# 여러 뜻이 섞인 말(유럽풍)은 하위 스타일 여러 개로 펼친다: 안마다 하나씩 보여 준다.
STYLE_WORDS: dict[str, tuple[str, ...]] = {
    "유럽풍": ("french_classic", "nordic", "mediterranean"),
    "유럽": ("french_classic", "nordic", "mediterranean"),
    "북유럽": ("nordic",),
    "스칸디": ("nordic",),
    "프렌치": ("french_classic",),
    "클래식": ("french_classic",),
    "지중해": ("mediterranean",),
    "모던": ("modern",),
    "미니멀": ("minimal",),
    "심플": ("minimal",),
    "깔끔": ("minimal",),
    "내추럴": ("natural",),
    "자연": ("natural",),
    "우드": ("natural",),
    "원목": ("natural",),
    "오크": ("natural",),
    "화이트": ("white",),
    "하얀": ("white",),
    "밝은": ("white",),
    "블랙": ("dark",),
    "다크": ("dark",),
    "네이비": ("dark",),
    "시크": ("dark",),
    "그레이": ("modern",),
    "베이지": ("natural",),
    "따뜻한": ("natural",),
    "아늑한": ("natural",),
    "호텔": ("hotel",),
    "럭셔리": ("hotel",),
    "고급": ("hotel",),
    "대리석": ("hotel",),
    "마블": ("hotel",),
    "빈티지": ("vintage",),
    "레트로": ("vintage",),
    "헤링본": ("french_classic",),
}
_ORDER = sorted(STYLE_WORDS, key=lambda w: -len(w))


def style_words(text: str) -> list[str]:
    """말에 나온 스타일 말 전부, 말한 순서대로 (같은 말은 한 번). 왼쪽부터 가장 긴 말: '북유럽풍'은 북유럽이지 유럽풍이 아니다."""
    t, i, out = text or "", 0, []
    while i < len(t):
        w = next((w for w in _ORDER if t.startswith(w, i)), None)
        if w is None:
            i += 1
            continue
        if w not in out:
            out.append(w)
        i += len(w)
    return out


# 하위 스타일 → 이름·대표색(벽·바닥·장 색 고르기)·재질 말. 색은 설계용 근사색이다 (제품 색이 아니다).
STYLES: dict[str, dict] = {
    "french_classic": {"label": "프렌치 클래식", "palette": ["#efe8dc", "#d9cbb3", "#b08d57"], "materials": ["matte", "stone", "metal"],
                       "wall": "paint", "floor": "wood"},
    "nordic": {"label": "북유럽", "palette": ["#f4f1ea", "#d8c3a5", "#9aa59a"], "materials": ["wood", "matte", "fabric"],
               "wall": "paint", "floor": "wood"},
    "mediterranean": {"label": "지중해", "palette": ["#f3eee4", "#c9876a", "#d5c6ae"], "materials": ["plaster", "stone", "wood"],
                      "wall": "plaster", "floor": "stone"},
    "modern": {"label": "모던", "palette": ["#d9d6d0", "#8a8580", "#2f2f2f"], "materials": ["matte", "metal", "glass"],
               "wall": "paint", "floor": "stone"},
    "minimal": {"label": "미니멀", "palette": ["#f2f1ec", "#e2dfd8", "#bdb8af"], "materials": ["matte"],
                "wall": "paint", "floor": "wood"},
    "natural": {"label": "내추럴", "palette": ["#e8dccb", "#a8845e", "#6f7d5c"], "materials": ["wood", "fabric", "stone"],
                "wall": "plaster", "floor": "wood"},
    "white": {"label": "화이트", "palette": ["#f6f5f1", "#e9e6df", "#cfc9bf"], "materials": ["matte", "glass"],
              "wall": "paint", "floor": "wood"},
    "dark": {"label": "다크", "palette": ["#2f2d2a", "#4a4642", "#8c857c"], "materials": ["matte", "metal", "wood"],
             "wall": "paint", "floor": "wood"},
    "hotel": {"label": "호텔식", "palette": ["#efeae2", "#b9a48a", "#3a3530"], "materials": ["stone", "metal", "wood"],
              "wall": "fabric", "floor": "stone"},
    "vintage": {"label": "빈티지", "palette": ["#e7dcc6", "#8a5a3c", "#5e6b4f"], "materials": ["wood", "fabric"],
                "wall": "paint", "floor": "wood"},
}
DEFAULT_AXES = ("modern", "natural", "white")  # 스타일 말이 없을 때 보여 줄 세 가지
MAX_AXES = 3


def interpret(words: list[str]) -> dict:
    """스타일 말 → 안마다 쓸 하위 스타일(axes)과 모든 안에 같이 넣을 꾸밈 말(modifiers). 표로만 정한다.
    - 여러 뜻인 말(유럽풍)이 있으면 그 하위 스타일 하나씩이 안이 된다. 그 안의 한 뜻인 말(클래식)을 같이 말하면 그 하나.
    - 한 뜻인 말뿐이면 첫 말이 중심 스타일, 나머지는 꾸밈 말 (안은 같은 스타일로 레퍼런스·배치만 다르게).
    - 말이 없으면 기본 세 가지."""
    multi = next((STYLE_WORDS[w] for w in words if len(STYLE_WORDS.get(w, ())) > 1), None)
    singles = list(dict.fromkeys(s for w in words if len(STYLE_WORDS.get(w, ())) == 1 for s in STYLE_WORDS[w]))
    narrow = [s for s in singles if multi and s in multi]  # '클래식 유럽풍' → 유럽풍 셋 중 클래식 하나
    if narrow:
        axes, mods, multi = narrow[:1], [s for s in singles if s not in narrow[:1]], None
    elif multi:
        axes, mods = list(multi[:MAX_AXES]), [s for s in singles if s not in multi]
    elif singles:
        axes, mods = singles[:1], singles[1:]
    else:
        axes, mods = list(DEFAULT_AXES), []
    label = " ".join(STYLES[s]["label"] for s in [*mods, *axes[:1]]) if not multi else " · ".join(STYLES[s]["label"] for s in axes)
    return {"words": list(words), "axes": axes, "modifiers": mods, "label": label, "spread": bool(multi) or not singles}


def pick_reference(style: str, modifiers: list[str], tags: dict[str, dict], used: set[str]) -> str | None:
    """하위 스타일에 맞는 레퍼런스 하나: 그 스타일 태그가 있어야 하고, 꾸밈 말 태그·사진 있음 순으로, 같으면 id 순.
    이미 다른 안에 쓴 것은 피한다 (모두 썼으면 다시 쓴다)."""
    pool = sorted(r for r, t in tags.items() if style in t.get("styles", ()))
    if not pool:
        return None
    key = lambda r: (-(sum(m in tags[r]["styles"] for m in modifiers) + bool(tags[r].get("image"))), r)
    fresh = [r for r in pool if r not in used]
    return min(fresh or pool, key=key)
