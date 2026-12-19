"""도면에서 만든 붙박이장의 디자인 정하기: 문 스타일 · 여는 방식 · 손잡이 · 문짝 수 · 마감.

저장은 scene_state.object_designs[object_id]에 고른 값만 한다. 비어 있는 값은 장 크기와 도면이 읽은 문짝 수로 채운다.
치수 근거는 docs/closet-design/research.md.
"""
from __future__ import annotations

import math
import re

from recommender.cabinet import palette

# 문 스타일마다 달 수 있는 손잡이 (첫 번째가 기본)
DOORS = {
    "flat": ("bar_long", "bar_short", "edge", "groove", "knob", "push"),
    "slim": ("edge", "bar_long", "bar_short", "groove", "knob", "push"),
    "shaker": ("knob", "bar_short", "bar_long", "push"),
    "rib": ("bar_long", "push"),
    "mirror": ("push", "edge"),
    "glass": ("edge", "push"),
}
OPENS = ("hinged", "sliding")
HANDLES = DOORS["flat"]
METALS = ("black", "steel", "brass")
FRONT = "warmwhite_matte"
OLD_WOODS = {"#CBB799", "#8F6A45"}  # 디자인을 고르기 전에 쓰던 가구 색 가운데 나무 (furncolors.js DOOR)
LEAF = {"hinged": (.3, .5, .62), "sliding": (.6, .95, 1.3)}  # 문 한 짝 폭 (가장 좁게, 보통, 가장 넓게) m


def _finish(group: str, fid: str | None) -> dict | None:
    return next((f for f in palette()[group] if f["id"] == fid), None)


def painted(fid: str | None) -> dict | None:
    """마감 목록에 없는 직접 칠한 색 'hex_#RRGGBB'"""
    if not fid or not re.fullmatch(r"hex_#[0-9A-Fa-f]{6}", fid):
        return None
    colour = fid[4:].upper()
    return {"id": f"hex_{colour}", "label": "고른 색", "hex": colour, "kind": "wood" if colour in OLD_WOODS else "matte"}


def _range(w: float, open_: str) -> tuple[int, int]:
    lo, _, hi = LEAF[open_]
    least = max(2 if open_ == "sliding" else 1, math.ceil(w / hi - 1e-6))
    return least, max(least, math.floor(w / lo + 1e-6))


def resolve_design(size, door_count=None, estimated=(), saved: dict | None = None, colour: str | None = None) -> dict:
    """화면과 부재가 같이 쓰는, 빈 값이 없는 디자인. colour는 디자인을 고르기 전에 칠해 둔 색이다."""
    w, h, d = map(float, size)
    saved = saved or {}
    plan = door_count if door_count and "door_count" not in estimated else None
    opens = ["hinged"] + (["sliding"] if w >= 2 * LEAF["sliding"][0] and h >= 1.6 and d >= .3 else [])
    # 도면에 그려진 문짝 하나가 여닫이로는 너무 넓으면 미닫이 문으로 본다
    drawn_wide = plan and plan >= 2 and LEAF["hinged"][2] < w / plan <= LEAF["sliding"][2]
    open_ = saved.get("open") or ("sliding" if drawn_wide else "hinged")
    if open_ not in opens:
        open_ = "hinged"
    least, most = _range(w, open_)
    auto = plan if plan and least <= plan <= most else round(w / LEAF[open_][1])
    door = saved.get("door") if saved.get("door") in DOORS else "flat"
    handles = [] if open_ == "sliding" else list(DOORS[door])
    handle = saved.get("handle") if saved.get("handle") in handles else (handles[0] if handles else None)
    return {"door": door, "open": open_, "opens": opens, "handle": handle, "handles": handles, "fits": {k: list(v) for k, v in DOORS.items()},
            "doors": min(most, max(least, int(saved.get("doors") or auto))), "doors_min": least, "doors_max": most,
            "front": _finish("panel", saved.get("front")) or painted(saved.get("front")) or painted(f"hex_{colour}") or _finish("panel", FRONT),
            "metal": _finish("handle", saved.get("metal") if saved.get("metal") in METALS else METALS[0]),
            "custom": bool(saved)}


def object_design(ob, state: dict) -> dict:
    meta, box, oid = ob.plan_builtin, ob.bbox_m, ob.object_id
    return resolve_design((box.w, box.h, box.d), meta.door_count, getattr(meta, "estimated_fields", ()),
                          (state.get("object_designs") or {}).get(oid), (state.get("object_colors") or {}).get(oid))
