"""우리 자산 목록 → 팀원 양식 CSV (scripts/export_design_assets.py, docs/hauni-flow/REFERENCE_PLAN.md L1).

팀원이 사진 부위를 실제 모델·마감 id에 연결할 때 쓴다. 손으로 적지 않고 코드·마감 목록에서 뽑고, 모르는 값은 비운다.
"""
import importlib.util
from pathlib import Path

import pytest

from recommender.cabinet import DOOR_PROFILE_KINDS, KINDS, STYLES, normalize, palette

ROOT = Path(__file__).parents[2]
_spec = importlib.util.spec_from_file_location("export_design_assets", ROOT / "scripts" / "export_design_assets.py")
assets = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(assets)

MODEL_COLS = ["model_asset_id", "asset_path", "module_type", "supported_rooms", "material_slots", "dimension_parameters",
              "door_profiles", "handle_profiles", "geometry_constraints", "availability_status", "review_note"]
MATERIAL_COLS = ["material_preset_id", "display_name", "appearance_family", "base_color", "base_color_texture_asset", "normal_texture_asset",
                 "roughness_texture_asset", "roughness", "metalness", "pattern_scale_mm", "grain_direction", "applicable_slots",
                 "availability_status", "review_note"]


def by_id(rows, key):
    return {r[key]: r for r in rows}


def test_columns_are_the_teammates_template():
    assert assets.MODEL_COLS == MODEL_COLS and assets.MATERIAL_COLS == MATERIAL_COLS


def test_every_cabinet_kind_is_listed_once():
    rows = assets.model_rows()
    assert sorted(r["model_asset_id"] for r in rows) == sorted(KINDS)
    for r in rows:
        assert set(r) == set(MODEL_COLS) and r["availability_status"] == "available"


def test_every_finish_is_listed_once():
    rows = assets.material_rows()
    want = [f["id"] for g in ("panel", "top", "handle", "glass") for f in palette()[g]]
    assert [r["material_preset_id"] for r in rows] == want and len(set(want)) == len(want)


def test_open_shelf_is_listed_only_where_the_cabinet_really_supports_it():
    m = by_id(assets.model_rows(), "model_asset_id")
    for kind, r in m.items():
        styles = [x for x in r["door_profiles"].split("|") if x != "shaker"]
        assert ("open" in styles) == ("open" in STYLES.get(kind, ())), kind
        if "open" in styles:
            assert normalize({"kind": kind, "parts": {"style": "open"}})["parts"]["style"] == "open"
    assert "open" in m["wall"]["door_profiles"] and m["glass_wall"]["door_profiles"].split("|")[0] == "glass"


def test_moulded_door_is_listed_only_where_the_cabinet_supports_it():
    assert {r["model_asset_id"] for r in assets.model_rows() if "shaker" in r["door_profiles"].split("|")} == set(DOOR_PROFILE_KINDS)


@pytest.mark.parametrize("kind, has, lacks", [
    ("base", {"front", "body", "top", "handle"}, {"glass"}),
    ("wall", {"front", "body", "handle"}, {"top", "glass"}),
    ("glass_wall", {"glass", "body", "handle"}, {"top"}),
    ("counter", {"top"}, {"front", "handle", "glass"}),
    ("filler", {"body"}, {"front", "handle", "top", "glass"}),
])
def test_material_slots_match_what_is_drawn(kind, has, lacks):
    slots = set(by_id(assets.model_rows(), "model_asset_id")[kind]["material_slots"].split("|"))
    assert has <= slots and not lacks & slots


def test_unknown_values_stay_blank():
    for r in assets.material_rows():  # 그림 파일이 없고(코드로 그린 무늬) 실제 무늬 크기도 모른다
        assert r["base_color_texture_asset"] == r["normal_texture_asset"] == r["roughness_texture_asset"] == r["pattern_scale_mm"] == ""
    m = by_id(assets.material_rows(), "material_preset_id")
    assert m["push"]["base_color"] == "" and m["wenge_dark"]["grain_direction"] == "horizontal" and m["walnut"]["grain_direction"] == "vertical"
    assert m["warmwhite_matte"]["grain_direction"] == ""


def test_committed_csv_is_up_to_date(tmp_path):
    """장이나 마감을 바꾸고 CSV를 다시 뽑지 않으면 여기서 걸린다: uv run python scripts/export_design_assets.py"""
    assets.write(tmp_path)
    for name in ("model-assets.csv", "material-presets.csv"):
        fresh, saved = ((d / name).read_text(encoding="utf-8-sig").splitlines() for d in (tmp_path, assets.OUT_DIR))
        assert fresh == saved, name
