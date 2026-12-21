"""스타일·사진 관찰 → 분류별 상세 가구 순위 (docs/hauni-furniture-style/PLAN.md 3장).

후보는 tools/furniture/style_traits.py가 만든 특징표에 있는 상세 가구뿐이다 (예전 늘이는 가구 decor:sofa 등은 없다).
점수는 그 모델에서 확인한 특징(재질·색·톤·형태·스타일 점수)으로만 낸다. 기준에 못 미치면 빈 목록을 돌려준다:
비슷한 모델이 없을 때 다른 것으로 채우지 않고 기존 가구를 둔다.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from .furniture_traits import TAG_MIN, features

TRAITS = Path(__file__).resolve().parents[3] / "data" / "furniture_style" / "furniture2_traits.json"
STYLE_MIN = TAG_MIN  # 말로 고른 스타일: 그 스타일 태그가 붙은 모델만
PHOTO_MIN = 2.5      # 사진: 재질이 맞고 형태·톤·색 중 하나가 더 맞아야 비슷하다고 본다

W_FORM, W_MAT, W_MAT2, W_TONE, W_COLOR, W_OPPOSITE = 1.5, 2.0, 1.0, 1.0, 1.0, -1.5

KO = {
    "curved": "곡선형", "chaise": "카우치형", "chaise_left": "왼쪽 카우치", "chaise_right": "오른쪽 카우치", "modular": "모듈형",
    "quilted": "퀼팅", "boxy": "박스형", "slim": "슬림", "low": "낮은", "rounded_arm": "둥근 팔걸이", "headrest": "헤드레스트",
    "round": "원형", "oval": "타원형", "rectangular": "사각", "pedestal": "받침형", "nesting": "겹쳐 쓰는", "sculpted": "조형적인",
    "legs_visible": "다리가 보이는", "waterfall": "워터폴", "fluted": "세로 홈", "framed": "프레임", "handleless": "손잡이 없는",
    "drawers": "서랍", "doors": "여닫이", "open_shelf": "오픈 선반", "plinth": "걸레받이", "sideboard": "사이드보드",
    "flush": "평평한 문", "cantilever": "캔틸레버", "wishbone": "위시본", "cross_base": "십자 받침", "wire": "와이어",
    "pleated": "주름", "straight": "직선형",
    "fabric": "패브릭", "boucle": "부클레", "velvet": "벨벳", "leather": "가죽", "oak": "오크", "walnut": "월넛",
    "dark_wood": "짙은 나무", "marble": "대리석", "stone": "스톤", "glass": "유리", "metal": "메탈", "painted": "도장",
    "lacquer": "래커",
    "light": "밝은 톤", "mid": "중간 톤", "dark": "어두운 톤",
    "cream": "크림색", "white": "흰색", "beige": "베이지", "grey": "회색", "black": "검정", "brown": "갈색", "mustard": "머스터드",
    "cognac": "코냑색", "clear": "투명",
}
STYLE_KO = {"french_classic": "클래식", "nordic": "북유럽", "mediterranean": "지중해", "modern": "모던", "minimal": "미니멀",
            "natural": "내추럴", "white": "화이트", "dark": "다크", "hotel": "호텔식", "vintage": "빈티지"}
CATEGORY_KO = {"sofa": "소파", "armchair": "암체어", "chair": "의자", "coffee_table": "낮은 테이블", "dining_table": "식탁",
               "tv_console": "TV장", "storage": "수납장", "island": "아일랜드", "cupboard": "찬장"}
_OPPOSITE = {("light", "dark"), ("dark", "light")}
# 사진에서 본 재질과 같은 계열이면 반만 맞은 것으로 본다 (사진의 부클레 ↔ 모델 재질 이름 fabric)
FAMILY = {"boucle": "fabric", "velvet": "fabric", "fabric": "fabric", "leather": "leather",
          "oak": "wood", "walnut": "wood", "dark_wood": "wood", "marble": "stone", "stone": "stone",
          "metal": "metal", "glass": "glass", "painted": "painted", "lacquer": "painted"}


@lru_cache(maxsize=4)
def _read(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def load(path: Path | str | None = None) -> dict:
    """특징표. 파일이 없으면 후보 없는 표 (서버는 가구 교체 없이 뜬다)."""
    p = Path(path or TRAITS)
    return _read(str(p)) if p.is_file() else {"variants": {}, "excluded": []}


def want(style: str | None = None, seen: dict | None = None) -> dict:
    """찾는 조건. style: 하위 스타일 id 하나. seen: 사진에서 그 분류 가구 하나를 본 것
    {forms: [...], materials: [...], tone: light|mid|dark, color: 색 계열}. 둘 다 없으면 조건 없음."""
    seen = seen or {}
    return {"style": style, "forms": list(seen.get("forms") or []), "materials": list(seen.get("materials") or []),
            "tone": seen.get("tone"), "color": seen.get("color"), "photo": bool(seen)}


def score(v: dict, w: dict) -> tuple[float, list[str], bool]:
    """(점수, 까닭 말, 기준 넘음)."""
    s, why, have = 0.0, [], features(v)
    ok = True
    if w["style"]:
        x = float(v.get("style_scores", {}).get(w["style"], 0))
        s += x
        if w["style"] in v.get("style_tags", ()):
            why.append(f"{STYLE_KO.get(w['style'], w['style'])} 특징")
        elif not w["photo"]:
            ok = False
    if w["photo"]:
        got = 0.0
        mats = v.get("materials") or []
        mat_hit = False
        if w["materials"]:
            if mats and mats[0] in w["materials"]:
                got += W_MAT
                mat_hit = True
                why.append(KO.get(mats[0], mats[0]))
            elif hit := next((m for m in w["materials"] if m in have
                              or FAMILY.get(m) in {FAMILY.get(x) for x in mats[:1]}), None):
                got += W_MAT2
                mat_hit = True
                why.append(KO.get(mats[0] if hit not in have else hit, ""))
        for f in w["forms"]:
            if f in (v.get("forms") or ()):
                got += W_FORM
                why.append(KO.get(f, f))
        tone = (v.get("color") or {}).get("tone")
        if w["tone"] and tone:
            if tone == w["tone"]:
                got += W_TONE
                why.append(KO[tone])
            elif (tone, w["tone"]) in _OPPOSITE:
                got += W_OPPOSITE
        if w["color"] and (v.get("color") or {}).get("family") == w["color"]:
            got += W_COLOR
            why.append(KO.get(w["color"], w["color"]))
        s += got
        ok = got >= PHOTO_MIN and (mat_hit or not w["materials"])
    return round(s, 2), [x for x in dict.fromkeys(why) if x], ok


def rank(traits: dict, category: str, w: dict, exclude=()) -> list[dict]:
    """그 분류 후보를 점수 순으로. 기준을 못 넘은 모델은 넣지 않는다. 같은 점수면 이름 순 (늘 같은 순서)."""
    out = []
    for key, v in sorted((traits.get("variants") or {}).items()):
        if v.get("category") != category or key in exclude:
            continue
        s, why, ok = score(v, w)
        if ok:
            out.append({"variant": key, "label": v["label"], "score": s, "reasons": why, "category": category})
    return sorted(out, key=lambda r: -r["score"])


def sizes(traits: dict, variant: str) -> list[dict]:
    """그 모양의 크기들 (작은 것부터). size_m = [폭, 높이, 깊이] m (카탈로그 mm를 바꿈)."""
    order = {"xs": 0, "s": 1, "m": 2, "l": 3, "xl": 4}
    v = traits["variants"][variant]
    out = [{**s, "size_m": [round(s["mm"]["w"] / 1000, 4), round(s["mm"]["h"] / 1000, 4), round(s["mm"]["d"] / 1000, 4)]}
           for s in v["sizes"]]
    return sorted(out, key=lambda s: (order.get(s.get("size"), 9), s["mm"]["w"]))


def label(traits: dict, variant: str) -> str:
    return traits["variants"][variant]["label"]


def variant_of(traits: dict, sku: str | None) -> str | None:
    """decor:<id> → 그 크기가 속한 모양 이름. 후보가 아니면 None (예전 늘이는 가구, LG 가전)."""
    return next((k for k, v in (traits.get("variants") or {}).items() for s in v["sizes"] if s["sku"] == sku), None)


def size_of(traits: dict, sku: str) -> dict | None:
    """decor:<id> → 그 크기 한 줄 (size_m 포함). 후보가 아니면 None."""
    v = variant_of(traits, sku)
    return next((s for s in sizes(traits, v) if s["sku"] == sku), None) if v else None

