"""주방 사진 레퍼런스용 마감 추가분 (docs/builtin-layout/kitchen-photo-refs-2026-12-08.plan.md 작업 1).

색은 사진 미리보기 근삿값이다. 기존 항목은 그대로 두고 더하기만 한다.
"""
import json
import math
import re
import subprocess
from pathlib import Path

import pytest

from core.models import Room
from recommender.cabinet import normalize, palette
from worker.glb import boxes_for_room, finish_role

ROOT = Path(__file__).resolve().parents[2]
NEW = {"panel": {"plaster_lightgreige", "plaster_greige", "smoked_oak", "wenge_dark", "charcoal_oak",
                 "marble_white_panel", "cream_matte", "oak_medium", "smoked_oak_dark", "taupe_greige_matte"},
       "top": {"marble_white", "marble_darkvein", "travertine_beige", "stone_lightgreige", "steel_brushed"},
       "handle": {"groove_alu", "groove_black", "groove_brass", "groove_bronze", "groove_oak"}}


def hex_of(fid, group="panel"):
    return next(f["hex"] for f in palette()[group] if f["id"] == fid)


def test_new_finishes_are_photo_approximations_with_photo_ids():
    pal = palette()
    for group, ids in NEW.items():
        got = {f["id"]: f for f in pal[group] if f["id"] in ids}
        assert set(got) == ids
        for f in got.values():
            assert f["tone_basis"] == "photo_approx" and f["photo_ids"]
            assert set(f["photo_ids"]) <= set(range(1, 13))
            assert re.fullmatch(r"#[0-9A-F]{6}", f["hex"])


def test_existing_finish_entries_are_untouched():
    old = json.loads(subprocess.run(["git", "show", "4e88967a:data/finishes/cabinet_finishes.json"],
                                    capture_output=True, check=True, cwd=ROOT).stdout)
    for g in ("panel", "top", "handle", "glass"):
        cur = {f["id"]: f for f in palette()[g]}
        assert all(cur[f["id"]] == f for f in old[g])


def test_new_texture_kinds():
    kinds = {f["kind"] for g in ("panel", "top") for f in palette()[g]}
    assert {"stone_veined", "travertine", "plaster"} <= kinds
    assert next(f for f in palette()["panel"] if f["id"] == "wenge_dark")["grain"] == "h"


def _lum(hex_):
    r, g, b = (int(hex_[i:i + 2], 16) for i in (1, 3, 5))
    return .2126 * r + .7152 * g + .0722 * b


def test_k6_island_wood_is_darker_than_k5_smoked_oak():
    """K6(사진 8) 섬은 역광을 감안해도 K5(사진 7) 키큰장보다 짙은 갈색 나무다. 같은 마감 하나로 두 사진을 덮지 않는다."""
    from recommender import kitchen_palette
    k5 = kitchen_palette.get("pal_k05_smoked_oak_travertine")["groups"]["tall"]["front"]
    k6 = kitchen_palette.get("pal_k06_white_smoked_oak")["groups"]["island"]["front"]
    assert k5 == "smoked_oak" and k6 != k5
    panel = {f["id"]: f for f in palette()["panel"]}
    assert panel[k6]["kind"] == "wood" and panel[k6]["photo_ids"] == [8]
    assert panel["smoked_oak"]["photo_ids"] == [7]
    assert _lum(panel[k6]["hex"]) < _lum(panel["smoked_oak"]["hex"]) - 25


def test_accent_is_optional_and_only_from_panel():
    assert "accent" not in normalize({"kind": "base"})["finish"]
    assert normalize({"kind": "base", "finish": {"accent": "oak_medium"}})["finish"]["accent"] == "oak_medium"
    with pytest.raises(ValueError):
        normalize({"kind": "base", "finish": {"accent": "stone_white"}})


def test_kick_uses_accent_and_falls_back_to_body():
    cab = normalize({"kind": "base", "finish": {"body": "warmwhite_matte", "accent": "oak_medium"}})
    assert finish_role(cab, "kick") == ("panel", "oak_medium")
    assert finish_role(normalize({"kind": "base", "finish": {"body": "warmwhite_matte"}}), "kick") == ("panel", "warmwhite_matte")
    assert finish_role(cab, "front") == ("panel", cab["finish"]["front"])
    assert finish_role(cab, "top") == ("top", cab["finish"]["top"])


def test_assembly_plinth_takes_accent():
    sink = normalize({"kind": "sink", "finish": {"body": "warmwhite_matte", "accent": "oak_medium"}})
    sink["asm"] = {"counter": True, "plinth": True}
    pl = {"placement_id": "cab", "sku": "decor:cab_sink", "cab": sink, "center_xz": [2, 1], "base_m": .1,
          "yaw_rad": math.pi / 2, "size_m": [sink["outer_mm"][a] / 1000 for a in "whd"]}
    box = {"center_xz": [2, 1], "base_m": 0, "size_m": [1.2, .08, .018], "yaw_rad": math.pi / 2}
    state = {"placements": [pl], "kitchen_assembly": {"runs": [{"run_id": "r1",
             "cabinets": [{"placement_id": "cab", "tier": "base", "s0": 0}],
             "finishes": {"plinths": [{"s0": 0, "s1": 1200, "box": box}]}}]}}
    room = Room.model_validate_json((ROOT / "data/samples/synthetic_room.room.json").read_text())
    plinths = [b for b in boxes_for_room(room, state) if b["name"].startswith("assembly:r1:plinth")]
    assert plinths and all(b["color"] == hex_of("oak_medium") for b in plinths)


def test_k2_wall_cabinets_are_taupe_greige_darker_than_catalog_greige():
    """K2(사진 3) 벽장은 같은 사진 안 미장 벽의 약 0.56배 밝기다. 기존 그레이지 무광(#CFC6B8)보다 짙은 토프 그레이지로 둔다.
    기존 그레이지 무광 항목은 바꾸지 않는다."""
    from recommender import kitchen_palette
    groups = kitchen_palette.get("pal_k02_greige_wenge")["groups"]
    fids = {groups[g]["front"] for g in ("upper", "lower", "tall")}
    assert len(fids) == 1
    fid = fids.pop()
    panel = {f["id"]: f for f in palette()["panel"]}
    assert fid != "greige_matte" and panel[fid]["kind"] == "matte" and panel[fid]["photo_ids"] == [3]
    assert _lum(panel[fid]["hex"]) < _lum(panel["greige_matte"]["hex"]) - 40


def test_k5_over_fridge_has_no_bar_like_the_photo():
    """K5(사진 7) 냉장고 위 장에는 손잡이가 안 보인다. 막대 손잡이는 키큰장(tall)에만 둔다. K5에는 다른 상부장이 없다."""
    from recommender import kitchen_palette
    g = kitchen_palette.get("pal_k05_smoked_oak_travertine")["groups"]
    assert g["upper"]["handle"] == "push" and g["tall"]["handle"] == "black"
