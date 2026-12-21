"""상세 가구(furniture2) 모델 특징 규칙 (docs/hauni-furniture-style/PLAN.md).

- 재질: 카탈로그 materialSlots 이름 + 그 재질을 GLB에서 잰 평균 밝기
- 색 계열·톤: GLB에서 잰 평균색
- 형태: GLB 부품 이름 + 카탈로그 이름
- 스타일 태그: 위 특징에서 아래 표(STYLE_RULES)로만 계산한다. 사진 분위기를 가구에 옮겨 적지 않는다.
스타일 id는 recommender/styles.py STYLES와 같다. 순수 계산만 한다.
"""
from __future__ import annotations

import re

SECONDARY_SHARE = .15  # 겉넓이 15% 미만 재질(다리 크롬, 박음질 등)은 그 가구 재질로 치지 않는다
TAG_MIN = 2.0          # 스타일 점수가 이 이상이면 태그

# 재질 이름 → 재질 말. 차례대로 본다 (boucle은 fabric보다 먼저)
_SLOT_RULES: tuple[tuple[tuple[str, ...], str], ...] = (
    (("boucle",), "boucle"), (("velvet",), "velvet"), (("fabric",), "fabric"), (("leather",), "leather"),
    (("dark_wood",), "dark_wood"), (("walnut",), "walnut"), (("oak",), "oak"),
    (("marble",), "marble"), (("stone", "travertine", "microcement"), "stone"), (("glass",), "glass"),
    (("chrome", "metal"), "metal"), (("lacquer",), "lacquer"), (("finish", "powder", "paint"), "painted"),
)
_DETAIL_SLOTS = {"seam", "interior", "light"}  # 박음질·장 안쪽·조명: 겉모습 재질이 아니다
WOOD_OAK_MIN = .30  # 이름이 그냥 wood인 재질: 이보다 밝으면 오크, 어두우면 월넛 (잰 밝기)


def slot_material(slot: str, lum: float | None) -> str | None:
    base = re.sub(r"\.\d+$", "", (slot or "").lower())
    if base in _DETAIL_SLOTS:
        return None
    for keys, material in _SLOT_RULES:
        if any(k in base for k in keys):
            return material
    if base == "legs" or base.startswith("leg_"):
        return "metal"  # 카탈로그 다리 재질(legs)은 금속(metallic 0.45~0.9)이다
    if "wood" in base:
        return "oak" if (lum or 0) >= WOOD_OAK_MIN else "walnut"
    return None


def tone(lum: float) -> str:
    return "light" if lum >= .65 else "mid" if lum >= .35 else "dark"


def luminance(hex_: str) -> float:
    r, g, b = (int(hex_[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return .2126 * r + .7152 * g + .0722 * b


def color_family(hex_: str, material: str | None) -> str:
    """잰 평균색 → 색 계열 말. 나무는 오크·월넛으로 부른다."""
    if material == "glass":
        return "clear"
    r, g, b = (int(hex_[i:i + 2], 16) for i in (1, 3, 5))
    mx, mn, lum = max(r, g, b), min(r, g, b), luminance(hex_)
    s = (mx - mn) / mx if mx else 0.
    if material == "dark_wood" or (lum < .16 and s < .3):
        return "black"
    if material in ("oak", "walnut"):
        return material
    if s < .06 or (s < .15 and lum < .7):
        return "white" if lum >= .75 else "grey"
    if lum >= .7:
        return "cream"
    if lum >= .45 and s < .45:
        return "beige"
    hue = 0. if mx == mn else (60 * ((g - b) / (mx - mn)) % 360 if mx == r else
                               60 * ((b - r) / (mx - mn) + 2) if mx == g else 60 * ((r - g) / (mx - mn) + 4))
    if s >= .5 and lum >= .2:
        return "mustard" if hue >= 33 else "cognac"
    return "brown"


# 부품 이름(소문자, .001 뗀 것)에 들어 있으면 그 형태
_NODE_FORMS: tuple[tuple[tuple[str, ...], str], ...] = (
    (("chaise_extension",), "chaise"), (("rounded_arm",), "rounded_arm"),
    (("module_base",), "modular"), (("quilt",), "quilted"),
    (("curved_", "cloud_seat_lobe"), "curved"),
    (("recessed_plinth", "toe_kick"), "plinth"), (("waterfall",), "waterfall"),
    (("drawer",), "drawers"), (("door_", "sliding_upper"), "doors"),
    (("open_display_shelf", "open_end_shelf"), "open_shelf"), (("finger_pull", "handleless"), "handleless"),
    (("pedestal", "cluster_column", "central_chrome_stem"), "pedestal"), (("sculpted",), "sculpted"),
    (("cantilever",), "cantilever"), (("wishbone",), "wishbone"), (("cross_blade",), "cross_base"),
    (("wire_ladder",), "wire"),
)
_LEG_PARTS = ("foot", "splayed_leg", "base_rail", "tapered_", "_leg")
# 카탈로그 이름(사람이 붙인 이름)에 들어 있으면 그 형태
_LABEL_FORMS: tuple[tuple[tuple[str, ...], str], ...] = (
    (("곡선", "초승달", "물결", "유기형", "오가닉", "조약돌"), "curved"),
    (("카우치",), "chaise"), (("모듈",), "modular"), (("퀼팅",), "quilted"), (("박스",), "boxy"),
    (("슬림",), "slim"), (("로우",), "low"), (("플로팅",), "floating"), (("조형",), "sculpted"),
    (("세로홈",), "fluted"), (("워터폴",), "waterfall"), (("네스팅",), "nesting"), (("테두리",), "framed"),
    (("플러시",), "flush"), (("위시본",), "wishbone"), (("주름",), "pleated"), (("헤드레스트",), "headrest"),
    (("오픈",), "open_shelf"), (("사이드보드",), "sideboard"), (("받침",), "pedestal"),
)
_TABLES = {"coffee_table", "dining_table"}
_BOXES = {"sofa", "storage", "tv_console", "island", "cupboard"}


def forms(category: str, nodes: list[str], label: str) -> set[str]:
    out: set[str] = set()
    for raw in nodes:
        n = re.sub(r"\.\d+$", "", raw.lower())
        out.update(form for keys, form in _NODE_FORMS if any(k in n for k in keys))
        if any(k in n for k in _LEG_PARTS) or n == "legs" or n.startswith("legs_"):
            out.add("legs_visible")
    label = label or ""
    out.update(form for keys, form in _LABEL_FORMS if any(k in label for k in keys))
    if category in _TABLES:  # 상판 모양은 근거(부품·이름)가 있을 때만 적는다
        low = " ".join(n.lower() for n in nodes)
        if any(k in label for k in ("원형", "드럼")) or "round_top" in low or "circular" in low:
            out.add("round")
        if any(k in label for k in ("타원", "캡슐")) or "stadium" in low or "oval_top" in low:
            out.add("oval")
        if "슬랩" in label or "rectangle" in low:
            out.add("rectangular")
    if "chaise" in out and "· 좌" in label:
        out.add("chaise_left")
    if "chaise" in out and "· 우" in label:
        out.add("chaise_right")
    if category in _BOXES and "curved" not in out:
        out.add("straight")
    return out


# 특징 → 스타일 점수. 높을수록 그 스타일에 가깝다. 음수는 그 스타일과 멀다.
STYLE_RULES: dict[str, dict[str, float]] = {
    "nordic": {"oak": 2, "light": 1, "cream": .5, "white": .5, "fabric": .5, "boucle": .5, "legs_visible": .5,
               "wishbone": 1, "round": .5, "straight": .5,
               "walnut": -1, "dark_wood": -1.5, "black": -1, "leather": -1, "glass": -1, "metal_main": -1,
               "marble": -1, "velvet": -1, "quilted": -1},
    "french_classic": {"walnut": 2, "marble": 2, "velvet": 1.5, "quilted": 2, "leather": .5, "cognac": .5, "stone": .5,
                       "pedestal": 1, "oval": 1, "sculpted": .5, "framed": 1, "fluted": 1, "rounded_arm": .5, "curved": .5,
                       "glass": -1.5, "black": -1, "metal_main": -1},
    "modern": {"glass": 2, "metal": 1, "black": 1.5, "white": .5, "painted": .5, "leather": .5, "straight": .5,
               "plinth": .5, "cantilever": 1, "floating": 1, "cross_base": .5, "handleless": .5,
               "oak": -.5, "quilted": -1, "velvet": -.5},
    "minimal": {"painted": 1, "white": 1, "cream": .5, "straight": .5, "plinth": .5, "handleless": 1, "flush": 1,
                "boxy": 1, "quilted": -1, "fluted": -.5},
    "natural": {"oak": 1.5, "stone": 1, "cream": .5, "beige": .5, "boucle": .5},
    "mediterranean": {"stone": 1.5, "beige": 1, "curved": .5, "round": .5, "oak": .5},
    "white": {"white": 2, "cream": 1.5, "light": .5},
    "dark": {"black": 2, "walnut": 1.5, "brown": 1, "dark": 1},
    "hotel": {"marble": 2, "leather": 1, "velvet": 1, "walnut": .5, "metal": .25, "waterfall": .5},
    "vintage": {"cognac": 1.5, "mustard": 2, "walnut": .5, "wishbone": .5, "leather": .5, "brown": .5},
}


def features(v: dict) -> set[str]:
    """모델 특징 말 모음: 겉넓이 15% 이상 재질 + 색 계열 + 톤 + 형태."""
    share = v.get("material_share") or {}
    mats = [m for m in v.get("materials") or [] if share.get(m, 1.) >= SECONDARY_SHARE]
    out = set(mats) | set(v.get("forms") or [])
    if {"boucle", "velvet"} & out:
        out.add("fabric")
    if mats and mats[0] == "metal":
        out.add("metal_main")
    color = v.get("color") or {}
    out.update(x for x in (color.get("family"), color.get("tone")) if x)
    return out


def style_why(v: dict, style: str) -> dict[str, float]:
    rule, have = STYLE_RULES[style], features(v)
    return {f: w for f, w in rule.items() if f in have}


def style_scores(v: dict) -> dict[str, float]:
    return {s: round(sum(style_why(v, s).values()), 2) for s in STYLE_RULES}


def style_tags(v: dict) -> list[str]:
    scores = style_scores(v)
    return [s for s, x in sorted(scores.items(), key=lambda kv: (-kv[1], kv[0])) if x >= TAG_MIN]
