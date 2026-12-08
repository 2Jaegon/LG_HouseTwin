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
                 "marble_white_panel", "cream_matte", "oak_medium"},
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
