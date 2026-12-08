"""주방 마감 조합(팔레트): 사진 한 곳에서 본 부위별 마감을 묶은 것. 레퍼런스(배치 프리셋)와 따로 둔다.

data/finishes/kitchen_palettes.json. 같은 배치에 다른 팔레트를 입힐 수 있고, 팔레트를 바꿔도 장 치수·위치·판정은 그대로다.
색은 사진 미리보기 근삿값이며 브랜드 색·소재명이 아니다. observed는 사진에서 확인(photo) / 추정(estimate) / 확인 불가(unknown)를,
principles는 관찰한 조합에 대한 해석(interpretation)만 적는다.
"""
from __future__ import annotations

import json
import re

from .cabinet import FINISHES_PATH, KINDS, palette as cabinet_palette

PALETTES_PATH = FINISHES_PATH.with_name("kitchen_palettes.json")

# 장 종류 → 그룹: 종류의 band(wall·base·tall)를 그대로 따른다. 섬(island)은 종류가 아니라 asm.island.placement_ids로 정한다.
_BAND = {"upper": "wall", "lower": "base", "tall": "tall"}
GROUP_KINDS = {g: frozenset(k for k, v in KINDS.items() if v.get("band") == b) for g, b in _BAND.items()}
TALL_MM = 1500  # 하부 줄에 선 틈막이판·마감판이 이보다 높으면 키큰장 그룹으로 본다
CAB_GROUPS = ("upper", "lower", "tall", "island")
GROUPS = CAB_GROUPS + ("counter", "island_counter", "glass")
SLOTS = {"front": "panel", "body": "panel", "accent": "panel", "handle": "handle"}
PARTS = ("lower", "upper", "tall", "island", "counter", "backsplash", "glass", "handle", "floor")  # 요청서 9부위
EXTRA_PARTS = ("island_counter", "accent", "end_panel")
STATUSES = ("photo", "estimate", "unknown")
GLOSS = ("matte", "satin", "gloss", "unknown")
OBS_KINDS = ("matte", "gloss", "wood", "stone", "stone_veined", "travertine", "plaster", "metal", "glass", "tile",
             "microcement", "unknown")
GRAIN_DIRS = ("v", "h", "diagonal", "none")
ID_RE = re.compile(r"^pal_k\d{2}_[a-z0-9_]+$")
HEX_RE = re.compile(r"^#[0-9A-F]{6}$")

_cache: list[dict] | None = None


def group_of(kind: str, tier: str | None, h_mm: float) -> str:
    """설계안 줄의 장 하나가 어느 그룹(upper·lower·tall)인지. 벽에 거는 줄(tier wall)의 틈막이판은 상부장이다."""
    if tier == "wall":
        return "upper"
    if kind in GROUP_KINDS["tall"] or h_mm >= TALL_MM:
        return "tall"
    return "lower"


def _ids(group: str) -> set[str]:
    return {f["id"] for f in cabinet_palette()[group]}


def _fail(pid, msg):
    raise ValueError(f"마감 조합 {pid}: {msg}")


def _num(v, lo, hi) -> bool:
    return v is None or (not isinstance(v, bool) and isinstance(v, (int, float)) and lo <= v <= hi)


def _slots(group: str) -> dict:
    if group in ("counter", "island_counter"):
        return {"top": "top"}
    if group == "glass":
        return {"glass": "glass"}
    return SLOTS


def validate(p: dict) -> dict:
    """팔레트 하나를 검사한다. 틀리면 ValueError (이유 포함). 통과하면 그대로 돌려준다."""
    pid = p.get("palette_id")
    if not isinstance(pid, str) or not ID_RE.match(pid):
        _fail(pid, "palette_id는 pal_kNN_이름 형식이에요")
    if not isinstance(p.get("label"), str) or not p["label"].strip():
        _fail(pid, "label이 필요해요")
    photos = p.get("photo_ids")
    if not photos or any(isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= 12 for n in photos):
        _fail(pid, "photo_ids는 1~12 사진 번호예요")
    for g, fin in (p.get("groups") or {}).items():
        if g not in GROUPS:
            _fail(pid, f"없는 그룹 {g}")
        if not isinstance(fin, dict) or not fin:
            _fail(pid, f"{g} 그룹이 비었어요")
        allowed = _slots(g)
        for slot, fid in fin.items():
            if slot not in allowed:
                _fail(pid, f"{g} 그룹에는 {slot}을 둘 수 없어요")
            if fid not in _ids(allowed[slot]):
                _fail(pid, f"{g}.{slot}에 쓸 수 없는 마감 {fid}")
    obs = p.get("observed") or []
    if missing := [x for x in PARTS if x not in {o.get("part") for o in obs}]:
        _fail(pid, f"observed에 빠진 부위 {', '.join(missing)}")
    for o in obs:
        part = o.get("part")
        if part not in PARTS + EXTRA_PARTS:
            _fail(pid, f"없는 부위 {part}")
        if o.get("status") not in STATUSES:
            _fail(pid, f"{part}.status는 photo·estimate·unknown 중 하나예요")
        if o.get("hex") is not None and not HEX_RE.match(str(o["hex"])):
            _fail(pid, f"{part}.hex 형식이 틀렸어요")
        if o.get("kind", "unknown") not in OBS_KINDS:
            _fail(pid, f"{part}.kind {o.get('kind')}")
        if o.get("gloss", "unknown") not in GLOSS:
            _fail(pid, f"{part}.gloss {o.get('gloss')}")
        grain = o.get("grain")
        if grain is not None and (not isinstance(grain, dict) or grain.get("dir") not in GRAIN_DIRS):
            _fail(pid, f"{part}.grain.dir는 v·h·diagonal·none 중 하나예요")
        if not _num(o.get("value"), 0, 100):
            _fail(pid, f"{part}.value는 0~100이에요")
        for key in ("roughness", "transparency"):
            if not _num(o.get(key), 0, 1):
                _fail(pid, f"{part}.{key}는 0~1 사이여야 해요")
    for x in p.get("principles") or []:
        if x.get("status") != "interpretation" or not str(x.get("text") or "").strip():
            _fail(pid, "배색 원칙은 관찰한 조합의 해석(status interpretation)으로만 적어요")
    for e in p.get("user_editable") or []:
        if e not in GROUPS + ("accent", "handle"):
            _fail(pid, f"user_editable에 없는 항목 {e}")
    return p


def palettes() -> list[dict]:
    """모든 팔레트. 하나라도 틀리거나 id가 겹치면 ValueError."""
    global _cache
    if _cache is None:
        data = json.loads(PALETTES_PATH.read_text(encoding="utf-8"))
        items = [validate(p) for p in data["palettes"]]
        ids = [p["palette_id"] for p in items]
        if len(ids) != len(set(ids)):
            raise ValueError("마감 조합 id가 겹쳐요")
        _cache = items
    return _cache


def get(palette_id: str) -> dict:
    p = next((x for x in palettes() if x["palette_id"] == palette_id), None)
    if p is None:
        raise ValueError(f"없는 마감 조합: {palette_id}")
    return p
