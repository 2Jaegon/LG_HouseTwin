"""맞춤장(빌트인 주방) 모듈: 외경과 부재(측판·상판·뒷판·걸레받이·틈막이판·마감판)로 안쪽 빈 공간을 계산한다.

규칙은 docs/specs/builtin-kitchen.md. 단위 mm.
- 새 장 설계(mode="new"): 외경과 부재 두께로 안쪽 치수를 계산한다 (설계값, 현장 실측 아님).
- 기존 장에 넣기(mode="existing"): 줄자로 잰 안쪽 치수(measured_mm)를 그대로 쓴다. 제품을 바꿔도 장 크기는 그대로다.
- 판정은 이 안쪽 치수만 본다. 부재 두께는 여기서 이미 빠졌으니 판정에서 다시 빼지 않는다 (cabinet_fit.py).
"""
from __future__ import annotations

import copy
import json
import math
import re
from pathlib import Path

from . import cab_inner

FINISHES_PATH = Path(__file__).resolve().parents[3] / "data" / "finishes" / "cabinet_finishes.json"

# 부재 이름 → (최소, 최대). 두께는 mm, 개수는 개, 켜고 끄는 것은 bool, 고르는 것은 ENUM
THICK = (0, 60)
ENUM = "enum"
PART_RANGE: dict[str, tuple] = {
    "side_l": THICK, "side_r": THICK,          # 좌우 측판 (0이면 옆 장 측판을 쓴다)
    "back": THICK,                             # 뒷판 (0 = 없음)
    "counter": THICK,                          # 상판 두께
    "filler_l": (0, 200), "filler_r": (0, 200),  # 벽과 장 사이 틈막이판
    "end_l": THICK, "end_r": THICK,            # 노출 측면 마감판
    "upper_h": (0, 1600),                      # 냉장고장·가전 키큰장·TV월 위 수납장 높이 (판 포함). 드럼 세탁기(850) 위로 2300까지 채우면 1400쯤
    "toe_kick": (0, 250),                      # 걸레받이 높이
    "toe_recess": (0, 150),                    # 걸레받이가 정면에서 들어간 깊이
    "shelves": (0, 8), "drawers": (0, 6), "doors": (0, 4),
    "kick_across": (False, True),              # 식기세척기 자리 앞까지 걸레받이를 이어 붙임
    "bowl": (False, True),                     # 싱크볼·수전
    "style": (ENUM, ("door", "drawer", "open", "pullout", "flap", "homecafe", "niche", "hanger", "hanger2", "shoe", "rail", "rail2")),  # 문짝·서랍 유형 (옷봉·신발 선반·열린 옷봉 포함)
    "hinge": (ENUM, ("l", "r")),               # 한 짝 문이 열리는 쪽 (경첩 쪽)
    "niche_y": (0, 2000), "niche_h": (0, 1500),  # 키큰장 가운데 열린 칸·가전 칸 (밑면 높이, 높이)
    "niche_dividers": (0, 4),                  # 상부장 하단 니치의 얇은 세로 구획 수
    "display": (False, True), "internal_light": (False, True),
    "door_profile": (ENUM, ("flat", "shaker")),  # 몰딩 도어: 외곽 두께는 그대로, 불투명 안쪽 판
    "frame_w": (8, 40),                       # 진열장 프레임 형상, 제조사 설치 규격 아님
    "hood_style": (ENUM, ("hidden", "chimney")),
    "leg_b": (300, 1500),                      # 코너장: 옆 벽을 따라 차지하는 길이
    "corner": (ENUM, ("l", "r")),              # 코너장: 꺾이는 쪽 (정면에서 봤을 때)
    "door_leg": (ENUM, ("a", "b")),            # 코너장: 문이 달린 쪽 (a = 이 벽, b = 옆 벽)
    "overhang": (0, 600),                      # 아일랜드 상판 돌출 (앉는 쪽)
    "storage": (ENUM, ("front", "back", "both")),  # 아일랜드 수납 방향
    "attach_wall": (False, True),              # 아일랜드 한쪽을 벽에 붙임 (반도형)
    "island": (False, True),                   # 기능형 아일랜드의 하부 모듈 (벽면 천장 마감 제외)
    "side_w": (0, 1200),                       # TV월 좌우 키큰 수납 폭
    "media_h": (0, 1200),                      # TV월 아래 미디어장 높이
    "cable": (False, True),                    # TV월 배선 통로
    "vent": (0, 200),                          # TV·가전 둘레 통풍 여유 (표시용)
    "cutout_w": (0, 1000), "cutout_d": (0, 700),  # 인덕션 상판 타공 (공식 타공 치수를 확인한 경우만)
}
# 종류마다 고를 수 있는 문짝·서랍 유형
STYLES = {"base": ("door", "drawer", "open", "pullout"), "wall": ("door", "flap", "open", "niche"),
          "tall": ("door", "pullout", "open", "homecafe", "hanger", "hanger2", "shoe", "rail", "rail2"), "low": ("door", "drawer", "open"), "low_wall": ("door", "drawer", "open")}
FRAME = {"side_l": 18, "side_r": 18, "back": 0, "filler_l": 0, "filler_r": 0, "end_l": 0, "end_r": 0}
BASE = {**FRAME, "counter": 30, "toe_kick": 150, "toe_recess": 50}
# 벽면 맞춤가구 하부: 몸체 800 + 다리(걸레받이) 80 + 상판 30 (IKEA METOD 몸체·다리 구성을 시작값으로)
BASE2 = {**FRAME, "counter": 30, "toe_kick": 80, "toe_recess": 50}
DOOR = {"doors": 1, "hinge": "r"}

# 1단계 모듈과 다음 단계 모듈. 다음 단계도 같은 구조(외경 + 부재 + 마감)로 늘린다
# host: 가전을 넣는 장 (그 카테고리) · hang: 벽에 거는 장 (밑면 높이 base_mm) · band: 벽면에서 차지하는 높이 구간
# shape: 같은 상자가 아닌 것 (corner = ㄱ자, island = 바닥에 따로, tvwall = TV 칸이 빈 조합)
KINDS: dict[str, dict] = {
    "fridge": {"label": "냉장고·김치냉장고장", "stage": 1, "host": ("refrigerator", "kimchi_refrigerator", "freezer"), "band": "tall",
               "outer": (958, 2300, 720), "parts": {**FRAME, "upper_h": 400, "doors": 2}},
    "dishwasher": {"label": "식기세척기 자리", "stage": 1, "host": ("dishwasher",), "band": "base",
                   "outer": (636, 850, 600), "parts": {**FRAME, "counter": 30, "toe_kick": 150, "toe_recess": 50, "kick_across": False}},
    "sink": {"label": "싱크 하부장", "stage": 1, "band": "base", "outer": (900, 850, 600), "parts": {**BASE, "doors": 2, "bowl": True}},
    "drawer": {"label": "서랍형 하부장", "stage": 1, "band": "base", "outer": (600, 850, 600), "parts": {**BASE, "back": 9, "drawers": 3}},
    "base": {"label": "하부장", "stage": 1, "band": "base", "outer": (600, 910, 600),
             "parts": {**BASE2, "back": 9, "style": "door", **DOOR, "shelves": 1, "drawers": 3}},
    "wall": {"label": "상부장", "stage": 1, "hang": 1450, "band": "wall", "outer": (800, 700, 350),
             "parts": {**FRAME, "back": 9, "shelves": 2, "doors": 2, "style": "door", "hinge": "r", "niche_h":180,"niche_dividers":1}},
    "pantry": {"label": "키큰 팬트리장", "stage": 1, "band": "tall", "outer": (600, 2100, 600), "parts": {**FRAME, "back": 9, "toe_kick": 100, "toe_recess": 50, "shelves": 4, "doors": 1}},
    "tall": {"label": "키큰장", "stage": 1, "band": "tall", "outer": (600, 2280, 600),
             "parts": {**FRAME, "back": 9, "toe_kick": 80, "toe_recess": 50, "style": "door", **DOOR, "shelves": 4, "drawers": 4,
                       "niche_y": 950, "niche_h": 550}},
    "glass_wall": {"label": "유리 상부장", "stage": 1, "hang": 1450, "band": "wall", "outer": (800, 700, 370), "glass": True,
                   "parts": {**FRAME, "back": 9, "shelves": 2, "doors": 2}},
    "glass_tall": {"label": "유리 키큰장", "stage": 1, "band": "tall", "outer": (600, 2080, 400), "glass": True,
                   "parts": {**FRAME, "back": 9, "toe_kick": 80, "toe_recess": 50, "shelves": 4, **DOOR,
                             "display": False, "internal_light": False, "frame_w": 22}},
    "low": {"label": "낮은 수납장", "stage": 1, "band": "base", "outer": (1200, 380, 400),
            "parts": {**FRAME, "back": 9, "toe_kick": 0, "toe_recess": 0, "style": "door", "doors": 2, "hinge": "r", "drawers": 2, "shelves": 1}},
    "low_wall": {"label": "벽걸이 하부장", "stage": 1, "hang": 300, "band": "base", "outer": (1800, 380, 400),
                 "parts": {**FRAME, "back": 9, "style": "drawer", "doors": 2, "hinge": "r", "drawers": 3, "shelves": 0}},
    "corner": {"label": "코너장", "stage": 1, "band": "base", "shape": "corner", "outer": (900, 910, 600),
               "parts": {**BASE2, "back": 9, "leg_b": 900, "corner": "r", "door_leg": "a", "doors": 1, "shelves": 1}},
    "island_storage": {"label": "수납형 아일랜드", "stage": 1, "band": "floor", "shape": "island", "outer": (1800, 900, 900),
                       "parts": {**FRAME, "counter": 30, "toe_kick": 80, "toe_recess": 50, "overhang": 300, "storage": "front",
                                 "attach_wall": False, "drawers": 3}},
    "tvwall": {"label": "TV월", "stage": 1, "band": "tall", "shape": "tvwall", "host": ("tv",), "outer": (3000, 2400, 400),
               "parts": {**FRAME, "back": 9, "toe_kick": 0, "side_w": 600, "media_h": 450, "upper_h": 400, "cable": True, "vent": 50,
                         "shelves": 4, "doors": 1}},
    # 세탁기·워시타워·스타일러·슈케어 칸: 냉장고장과 같은 열린 칸 + 위 수납장. 이 가전들은 LG 빌트인 공식 기준이 없어 칸 크기는 몸체 + 설치가이드 여유로만 잡는다
    "appliance_tall": {"label": "가전 키큰장", "stage": 1, "host": ("wash_tower", "washer", "dryer", "washer_dryer", "styler", "shoe_care"), "band": "tall",
                       "outer": (800, 2300, 900), "parts": {**FRAME, "back": 9, "upper_h": 400, "doors": 2}},
    "oven_tall": {"label": "오븐·전자레인지 키큰장", "stage": 1, "band": "tall", "host": ("oven", "microwave"), "outer": (600, 2280, 600),
                  "parts": {**FRAME, "back": 0, "toe_kick": 80, "toe_recess": 50, "niche_y": 850, "niche_h": 600, "drawers": 2, "doors": 1}},
    "cooktop_base": {"label": "인덕션 하부장", "stage": 1, "band": "base", "host": ("cooktop",), "outer": (800, 910, 600),
                     "parts": {**BASE2, "back": 9, "drawers": 2, "cutout_w": 0, "cutout_d": 0}},
    "hood_cab": {"label": "후드 상부장", "stage": 1, "hang": 1600, "band": "wall", "outer": (600, 400, 350), "parts": {**FRAME, "back": 9, "doors": 1, "hood_style":"hidden"}},
    "counter": {"label": "연속 상판", "stage": 1, "outer": (1800, 30, 620), "base": 820, "parts": {}},
    "filler": {"label": "틈막이판", "stage": 1, "band": "base", "outer": (50, 850, 20), "parts": {}},
    "end_panel": {"label": "측면 마감판", "stage": 1, "band": "base", "outer": (20, 880, 620), "parts": {}},
    # 일반 가구장 (지예 12-22): 크기가 정해진 장. 가전을 넣어도 장이 커지지 않아 안 들어가면 그대로 설치 불가로 보인다 (fixed).
    # 가전 맞춤장과 같은 열린 칸 + 위 수납장. host는 큰 가전 전부, 종류 목록 맨 끝이라 제품의 기본 장으로 뽑히지 않는다
    "furniture": {"label": "일반 가구장", "stage": 1, "band": "tall", "fixed": True,
                  "host": ("refrigerator", "kimchi_refrigerator", "freezer", "wash_tower", "washer", "dryer", "washer_dryer",
                           "styler", "shoe_care", "dishwasher", "oven", "microwave"),
                  "outer": (800, 2100, 600), "parts": {**FRAME, "back": 9, "upper_h": 300, "doors": 2}},
}
# 웹·GLB 모두 네 테두리 도어를 지원하는 모듈. 특수 형상·서랍 전용은 제외한다.
DOOR_PROFILE_KINDS = frozenset({"fridge", "appliance_tall", "furniture", "sink", "base", "wall", "pantry", "tall",
                                "glass_wall", "glass_tall", "low", "low_wall", "oven_tall", "hood_cab"})
MOULDED_HANDLES = frozenset({"steel", "black", "brass"})
NO_MOULDED_STYLES = frozenset({"drawer", "open", "pullout", "flap", "rail", "rail2"})

# 가전을 넣는 장의 빈 공간 (부재 계산식이 다른 것)
HOSTS = {k for k, v in KINDS.items() if v.get("host")}
UPPER_BAYS = ("fridge", "appliance_tall", "furniture")  # 바닥부터 열린 가전 칸 + 위 수납장(upper_h)

# 본체 밖 부재 (apps/web/js/cabinet.js layout과 같은 값, tests/unit/test_cabinet_envelope.py가 견준다).
# 손잡이는 문 앞면에서 30 mm(HANDLE_OUT). 상판이 있는 하부장은 문 앞면이 상판 끝에서 20 mm(OVERHANG) 들어가 있어 10 mm 나온다
HANDLE_OUT_MM, COUNTER_OVERHANG_MM, FAUCET_H_MM = 30, 20, 300
_HANDLE_SET_BACK = {"sink", "drawer", "base", "corner", "island_storage", "cooktop_base"}
_NO_HANDLE = {"dishwasher", "counter", "filler", "end_panel"}


def handle_protrudes(cab: dict) -> bool:
    """손잡이가 문 앞면 밖으로 나오는지. 푸시(손잡이 없음)와 홈 손잡이(groove_*)는 나오지 않는다."""
    h = (cab.get("finish") or {}).get("handle")
    return h != "push" and not str(h or "").startswith("groove_")


def envelope_mm(cab: dict) -> dict:
    """장 본체(outer_mm) 밖으로 나온 만큼: front = 손잡이, top = 천장 마감판·수전 (mm). 겹침·통로 검사가 쓴다 (⑥ Q1)."""
    kind, parts = cab.get("kind"), cab.get("parts") or {}
    front = 0
    if kind not in _NO_HANDLE and handle_protrudes(cab):
        front = HANDLE_OUT_MM - (COUNTER_OVERHANG_MM if kind in _HANDLE_SET_BACK else 0)
    if kind == "island_storage" or parts.get("island") or cab.get("island"):
        top = 0
    elif "ceiling_finish" in cab:
        top = max([0] + [p["box"][4] - cab["outer_mm"]["h"] for p in cab["ceiling_finish"].get("parts", [])])
    else:
        top = max(0, round(cab.get("top_fill_mm") or 0))
    if kind == "sink" and parts.get("bowl") and (parts.get("counter") or 0) > 0:
        top = max(top, FAUCET_H_MM)
    return {"front": front, "top": top}
MODES = ("new", "existing")
# accent: 걸레받이 포인트 마감 (예: 오크 걸레받이). 선택값이라 DEFAULT_FINISH에 없고, 없으면 몸통 마감을 쓴다.
FINISH_PARTS = {"front": "panel", "body": "panel", "top": "top", "handle": "handle", "accent": "panel", "side": "side"}
DEFAULT_FINISH = {"front": "warmwhite_matte", "body": "warmwhite_matte", "top": "stone_white", "handle": "steel"}
OUTER_RANGE = {"w": (10, 4000), "h": (10, 3000), "d": (10, 1500)}

_palette: dict | None = None


def palette() -> dict:
    """마감 목록 (data/finishes/cabinet_finishes.json). LG 가전 색과 따로 관리한다."""
    global _palette
    if _palette is None:
        _palette = json.loads(FINISHES_PATH.read_text(encoding="utf-8"))
        _palette["side"] = _palette["panel"] + _palette["top"]
    return _palette


def _ids(group: str) -> set[str]:
    return {f["id"] for f in palette()[group]}


def finish_tint(cab: dict, slot: str) -> str | None:
    """사진에서 읽은 색은 해당 부위에 선택된 마감에만 연결한다."""
    if slot not in ("front", "top", "side", "body"):
        return None
    tints = cab.get("finish_tints")
    tint = tints.get(slot) if isinstance(tints, dict) else None
    current = (cab.get("finish") or {}).get(slot)
    if not isinstance(tint, dict) or not current or tint.get("id") != current:
        return None
    color = tint.get("hex")
    return color.upper() if isinstance(color, str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", color) else None


def forget_finish_tints(cab: dict, slots) -> None:
    """직접 선택한 카탈로그 마감은 예전에 관찰한 사진 색을 덮어쓴다."""
    if tints := cab.get("finish_tints"):
        cab["finish_tints"] = {k: v for k, v in tints.items() if k not in slots}
        if not cab["finish_tints"]:
            cab.pop("finish_tints")


def _num(v, name: str) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise ValueError(f"{name}는 숫자여야 해요")
    return float(v)


def _int_if(v: float):
    return int(v) if float(v).is_integer() else round(v, 1)


def normalize(cfg: dict) -> dict:
    """장 설정을 검사하고 빠진 값은 기본값으로 채운다. 잘못된 값이면 ValueError."""
    kind = cfg.get("kind")
    if kind not in KINDS:
        raise ValueError(f"없는 장 종류: {kind}")
    spec = KINDS[kind]
    if spec["stage"] != 1:
        raise ValueError(f"{spec['label']}은 다음 단계에서 열어요")
    mode = cfg.get("mode", "new")
    if mode not in MODES:
        raise ValueError("mode는 new(새 장 설계) 또는 existing(기존 장에 넣기)")
    outer_in = cfg.get("outer_mm") or {}
    outer = {}
    for i, a in enumerate("whd"):
        v = _num(outer_in.get(a, spec["outer"][i]), f"외경 {a}")
        lo, hi = OUTER_RANGE[a]
        if not lo <= v <= hi:
            raise ValueError(f"외경 {a}는 {lo}~{hi} mm")
        outer[a] = _int_if(v)
    parts = dict(spec["parts"])
    for k, v in (cfg.get("parts") or {}).items():
        if k == "inner":  # 안쪽 칸 나누기: 있을 때만 남긴다 (없으면 종류마다 정한 기본 칸)
            if v := cab_inner.clean(v):
                parts["inner"] = v
            continue
        if k not in spec["parts"] and k != "island" and not (k == "door_profile" and kind in DOOR_PROFILE_KINDS):
            raise ValueError(f"{spec['label']}에는 {k} 부재가 없어요")
        lo, hi = PART_RANGE[k]
        if lo == ENUM:
            allowed = STYLES.get(kind, hi) if k == "style" else hi
            if v not in allowed:
                raise ValueError(f"{k}는 {', '.join(allowed)} 중 하나예요")
            parts[k] = v
            continue
        if isinstance(lo, bool):
            if not isinstance(v, bool):
                raise ValueError(f"{k}는 켜고 끄는 값이에요")
            parts[k] = v
            continue
        v = _num(v, k)
        if not lo <= v <= hi:
            raise ValueError(f"{k}는 {lo}~{hi} 사이여야 해요")
        parts[k] = int(v) if k in ("shelves", "drawers", "doors", "niche_dividers") else _int_if(v)
    if parts.get("door_profile") == "shaker" and parts.get("style") in NO_MOULDED_STYLES:
        raise ValueError("몰딩 도어는 여닫이 문이 있는 구성에만 쓸 수 있어요")
    if kind=="wall" and parts.get("style")=="niche":
        # 18mm 바닥판/구분판/천판 + 최소 120mm 닫힌 수납. 사진의 실측치가 아닌 프로젝트 설계 가정.
        if parts["niche_h"]<=0 or outer["h"]-parts["niche_h"]-54<120:
            raise ValueError("하단 니치와 닫힌 상부 수납을 함께 둘 높이가 부족해요")
        clear_w=outer["w"]-sum(parts.get(k,0) for k in ("side_l","side_r","filler_l","filler_r","end_l","end_r"))
        if clear_w-parts["niche_dividers"]*18<=0:
            raise ValueError("니치 세로판을 두고 남는 열린 폭이 없어요")
    out = {"kind": kind, "mode": mode, "outer_mm": outer, "parts": parts}
    if mode == "existing":
        # 줄자 실측·도면·스캔 값은 따로 둔다 (판정은 실측 → 도면 → 스캔 순서, 서로 덮어쓰지 않는다)
        for key, ko in (("measured_mm", "실측"), ("drawing_mm", "도면"), ("scanned_mm", "스캔")):
            m = cfg.get(key)
            if m is None and key != "measured_mm":
                continue
            m = m or {}
            out[key] = {a: (None if m.get(a) is None else _int_if(_num(m[a], f"{ko} {a}"))) for a in "whd"}
            for a, v in out[key].items():
                if v is not None and not 1 <= v <= OUTER_RANGE[a][1]:
                    raise ValueError(f"{ko} {a}가 너무 작거나 커요")
        # 3D도 잰 장 크기로: 외경 = 실측 안쪽 + 판재 (_designed의 거꾸로). 안 잰 축·되짚을 수 없는 칸은 그대로
        for a, v in out["measured_mm"].items():
            extra = _panels(kind, parts, a)
            if v is not None and extra is not None and OUTER_RANGE[a][0] <= v + extra <= OUTER_RANGE[a][1]:
                outer[a] = _int_if(v + extra)
    finish = {**DEFAULT_FINISH}
    for k, v in (cfg.get("finish") or {}).items():
        if k not in FINISH_PARTS:
            raise ValueError(f"마감을 바꿀 수 없는 부위: {k}")
        if v not in _ids(FINISH_PARTS[k]):
            raise ValueError(f"{k}에 쓸 수 없는 마감: {v}")
        finish[k] = v
    if parts.get("door_profile") == "shaker" and finish["handle"] not in MOULDED_HANDLES:
        raise ValueError("몰딩 도어 손잡이는 steel, black, brass 중 하나예요")
    out["finish"] = finish
    tints = {}
    for slot in ("front", "top", "side", "body"):
        color = finish_tint({**cfg, "finish": finish}, slot)
        if not color:
            continue
        original = cfg["finish_tints"][slot]
        tint = {"id": finish[slot], "hex": color}
        if original.get("grain") in ("h", "v", "diag"):
            tint["grain"] = original["grain"]
        if original.get("pattern") in ("fine", "medium", "bold"):
            tint["pattern"] = original["pattern"]
        detail = original.get("detail_hex")
        if isinstance(detail, str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", detail):
            tint["detail_hex"] = detail.upper()
        tints[slot] = tint
    if tints:
        out["finish_tints"] = tints
    if spec.get("glass"):
        g = cfg.get("glass", "clear")
        if g not in _ids("glass"):
            raise ValueError(f"없는 유리: {g}")
        out["glass"] = g
    if cfg.get("appliance"):
        out["appliance"] = str(cfg["appliance"])
    if "base_mm" in cfg or spec.get("hang") or spec.get("base"):
        out["base_mm"] = _int_if(_num(cfg.get("base_mm", spec.get("hang") or spec.get("base") or 0), "밑면 높이"))
    inside = _designed(out)
    if any(v <= 0 for v in inside.values()) and kind not in ("counter", "filler", "end_panel", "cooktop_base"):
        raise ValueError("부재가 장보다 두꺼워 안쪽 공간이 없어요")
    if "inner" in parts and kind in cab_inner.NONE:
        raise ValueError(f"{spec['label']}은 안쪽을 나눌 수 없어요")
    if cfg.get("preset"):
        out["preset"] = str(cfg["preset"])
    if cfg.get("dims_by") == "user":  # 프리셋 값을 손으로 바꾼 장 (치수 출처 표시)
        out["dims_by"] = "user"
    if isinstance(cfg.get("run"), dict):  # 벽면 세트에 묶인 장
        out["run"] = copy.deepcopy(cfg["run"])
    if "installation_voids_mm" in cfg:
        from .ceiling_finish import validated_voids
        out["installation_voids_mm"] = validated_voids(cfg["installation_voids_mm"])
    if "worktop_extension_parts" in cfg:
        extension = cfg["worktop_extension_parts"]
        if not isinstance(extension, list):
            raise ValueError("돌출 상판 부재는 목록이어야 해요")
        out["worktop_extension_parts"] = []
        for p in extension:
            b = p.get("box") if isinstance(p, dict) else None
            if (not isinstance(p, dict) or not isinstance(p.get("name"), str) or not p["name"].strip()
                    or not isinstance(b, (list, tuple)) or len(b) != 6
                    or any(isinstance(v, bool) or not isinstance(v, (int,float)) or not math.isfinite(v) for v in b)
                    or any(b[i+3] <= b[i] for i in range(3))):
                raise ValueError("돌출 상판 부재는 이름과 양의 크기를 가진 로컬 mm 상자가 필요해요")
            out["worktop_extension_parts"].append({"name": p["name"], "box": list(b)})
    if "rear_finish" in cfg:
        from .island_finish import validate_rear_finish
        out["rear_finish"] = validate_rear_finish(cfg["rear_finish"])
    if cfg.get("addons"):  # 추가 부품(팀원 키트 데모): 기록만 저장하고 부재·검사 공간은 지금 장 치수로 다시 만든다
        from .cab_addons import apply
        apply(out, cfg["addons"])
    return out


def _side_total(p: dict) -> float:
    return sum(p.get(k, 0) for k in ("side_l", "side_r", "filler_l", "filler_r", "end_l", "end_r"))


def _panels(kind: str, p: dict, axis: str) -> float | None:
    """안쪽 → 외경에 더할 판재 (_designed와 짝). 칸 높이처럼 외경으로 되짚을 수 없으면 None."""
    if axis == "w":
        return None if kind in ("tvwall", "cooktop_base") else _side_total(p)
    if axis == "d":
        return None if kind == "cooktop_base" else p.get("back", 0)
    if kind in UPPER_BAYS:
        return p.get("upper_h", 0)
    if kind == "dishwasher":
        return p.get("counter", 0)
    if kind in ("oven_tall", "tvwall", "cooktop_base"):
        return None
    return p.get("counter", 0) + p.get("toe_kick", 0)


def _designed(c: dict) -> dict:
    o, p, kind = c["outer_mm"], c["parts"], c["kind"]
    w = o["w"] - _side_total(p)
    d = o["d"] - p.get("back", 0)
    if kind in UPPER_BAYS:
        h = o["h"] - p.get("upper_h", 0)
    elif kind == "dishwasher":
        h = o["h"] - p.get("counter", 0)
    elif kind == "oven_tall":  # 가전 칸: 그 칸 높이만
        h = p.get("niche_h", 0)
    elif kind == "tvwall":  # TV 칸: 좌우 키큰 수납을 뺀 가운데, 미디어장 위 · 위 수납장 아래
        w = o["w"] - 2 * p.get("side_w", 0)
        h = o["h"] - p.get("upper_h", 0) - p.get("media_h", 0)
    elif kind == "cooktop_base":  # 상판 타공 (공식 치수를 넣지 않았으면 0 = 모름)
        return {"w": _int_if(p.get("cutout_w", 0)), "h": _int_if(o["h"]), "d": _int_if(p.get("cutout_d", 0))}
    else:  # 수납장: 상판·걸레받이를 뺀 몸통 안
        h = o["h"] - p.get("counter", 0) - p.get("toe_kick", 0)
    return {"w": _int_if(w), "h": _int_if(h), "d": _int_if(d)}


def cavity_floor_mm(c: dict) -> float:
    """장 안 가전이 놓이는 바닥 높이 (장 밑면 기준, mm). 냉장고·식기세척기는 바닥, 오븐 칸·TV 칸은 그 칸 밑.
    인덕션은 조리대 윗면: 전달받은 인덕션 모델은 원점이 조리대 윗면이고 유리만 4 mm 위, 본체는 아래로 매립된다
    (service_cooktop._glass_top도 같은 기준)."""
    kind, p, o = c["kind"], c["parts"], c["outer_mm"]
    if kind == "oven_tall":
        return p.get("niche_y", 0)
    if kind == "tvwall":
        return p.get("media_h", 0)
    if kind == "cooktop_base":
        return o["h"]
    return 0.0


def interior(cfg: dict) -> dict:
    """가전이 들어가는 안쪽 유효 폭·높이·깊이 (mm)와 그 값의 출처.
    source: designed(새 장 설계값) | measured(기존 장 실측값)."""
    if cfg.get("mode") == "existing":
        return {**cfg["measured_mm"], "source": "measured"}
    return {**_designed(cfg), "source": "designed"}


def with_inside(cfg: dict, want: dict) -> dict:
    """새 장의 안쪽(가전 칸) 폭·높이·깊이를 직접 정한다 (지예 12-17). 폭·깊이는 겉 크기가 판재만큼 따라가고,
    높이는 그 칸만: 오븐 칸은 칸 높이, 냉장고·가전 키큰장은 위 수납장을 줄여서(겉 높이 그대로), 인덕션은 타공 치수, 나머지는 겉 높이."""
    c = normalize(cfg)
    o, p, kind, cur = dict(c["outer_mm"]), dict(c["parts"]), c["kind"], _designed(c)
    for a in "whd":
        if want.get(a) is None:
            continue
        dv = want[a] - cur[a]
        if kind == "cooktop_base" and a in "wd":
            p["cutout_" + a] = want[a]
        elif a in "wd":
            o[a] += dv
        elif kind == "oven_tall":
            p["niche_h"] = p.get("niche_h", 0) + dv
        elif kind in UPPER_BAYS or kind == "tvwall":
            p["upper_h"] = p.get("upper_h", 0) - dv
        else:
            o["h"] += dv
    return normalize({**c, "outer_mm": o, "parts": p})


def suggest(kind: str, rule: dict | None, base: dict | None = None) -> dict | None:
    """새 장 설계: 공식 기준이 있는 모델만 안쪽 권장 치수를 내고, 그만큼 들어가게 외경을 정한다. 기준이 없으면 None."""
    if not rule:
        return None
    cfg = normalize({**(base or {}), "kind": kind, "mode": "new"})
    if kind == "dishwasher" and rule.get("dishwasher_site") and "toe_kick" not in ((base or {}).get("parts") or {}):
        cfg["parts"]["toe_kick"] = rule["toe_kick_mm"]["nominal"]
    if rule.get("schema") == 2:  # 가전 기준 맞춤장: 공식 조건으로 잡은 안쪽 + 판재 (recommender.bay)
        from .bay import propose_outer
        cfg["outer_mm"] = propose_outer(rule, cfg)
        return normalize(cfg)
    want = {a: rule["axes"][a]["recommend"] for a in "whd"}
    p = cfg["parts"]
    cfg["outer_mm"] = {
        "w": _int_if(want["w"] + _side_total(p)),
        "h": _int_if(want["h"] + (p.get("upper_h", 0) if kind in UPPER_BAYS else p.get("counter", 0))),
        "d": _int_if(want["d"] + p.get("back", 0)),
    }
    return normalize(cfg)


def _h_ok(rule: dict, inner_h: float) -> bool:
    """공식 높이 구간(bands) 안이면 True (no_fit 구간·구간 밖은 False)."""
    for b in ((rule.get("axes") or {}).get("h") or {}).get("bands") or []:
        if b["lo"] <= inner_h and (b.get("hi") is None or inner_h < b["hi"]):
            return b["verdict"] != "no_fit"
    return False


def counter_height(cfg: dict, rule: dict | None, base_h: float) -> int | None:
    """식기세척기 장을 옆 하부장(연속 상판) 높이 base_h에 맞출 수 있으면 그 외경 높이, 아니면 None.
    상판 아래 공간(base_h − 상판)이 그 모델의 공식 높이 구간 안일 때만 (다리 조절 범위 포함). 범위 밖은 늘리지 않는다."""
    if not rule or rule.get("schema") == 2 or cfg.get("kind") != "dishwasher":
        return None
    inner = base_h - cfg["parts"].get("counter", 0)
    return _int_if(base_h) if _h_ok(rule, inner) else None


def leg_lift_mm(cfg: dict, rule: dict | None) -> float:
    """식기세척기 다리를 올리는 높이 (mm): 공간 높이 − 공식 권장 공간 높이, 0 ~ 공식 최대 다리 조절값.
    제품 본체를 늘리지 않고 다리만 올린다. 공식 최대 다리 조절값이 없으면 0 (그대로 바닥에)."""
    if not rule or cfg.get("kind") != "dishwasher":
        return 0
    leg = rule.get("leg_adjust_max_mm") or 0
    rec = ((rule.get("axes") or {}).get("h") or {}).get("recommend")
    if not leg or rec is None:
        return 0
    return max(0, min(leg, interior(cfg)["h"] - rec))


def kinds_list() -> list[dict]:
    """웹 목록용: 종류·이름·단계·기본 크기·부재 기본값."""
    return [{"kind": k, "label": v["label"], "stage": v["stage"], "host": list(v.get("host", ())),
             "outer_mm": dict(zip("whd", v["outer"])), "parts": copy.deepcopy(v["parts"]), "glass": bool(v.get("glass")),
             "hang_mm": v.get("hang"), "base_mm": v.get("base"), "band": v.get("band"), "shape": v.get("shape"), "fixed": bool(v.get("fixed")),
             "styles": list(STYLES.get(k, ())), "door_profiles": ["flat", "shaker"] if k in DOOR_PROFILE_KINDS else []} for k, v in KINDS.items()]
