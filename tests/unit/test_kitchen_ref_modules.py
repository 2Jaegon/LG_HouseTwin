"""주방 사진 모듈 표 (tools/furniture/kitchen_ref/modules.py, 계획 작업 7). Blender 없이 부재·재질·기준점·상태를 확인한다."""
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("kitchen_ref_modules", ROOT / "tools/furniture/kitchen_ref/modules.py")
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
MODULES, module_record = mod.MODULES, mod.module_record

BAR = {"steel", "black", "brass"}


@pytest.fixture(scope="module")
def records():
    return [module_record(m) for m in MODULES]


def test_every_module_uses_an_existing_preset_and_valid_enums():
    from recommender.runs import presets
    ids = [m["module_id"] for m in MODULES]
    assert len(ids) == len(set(ids))
    for m in MODULES:
        assert m["module_id"].startswith("km_")
        assert m["preset"] in presets()["by_id"]
        assert m["mount"] in {"floor", "wall", "counter"} and m["anchor"] in {"floor_center", "wall_bottom_back"}
        assert (m["mount"] == "wall") == (m["anchor"] == "wall_bottom_back")
        assert m["status"] in {"reuse", "modify", "new", "housetwin_supplement"}
        assert m["photo_ids"] and all(1 <= n <= 12 for n in m["photo_ids"])
        assert set(m["dims_basis"]) == {"w", "h", "d"}
        assert set(m["dims_basis"].values()) <= {"preset", "official", "photo_proportion", "planning_estimate"}
        assert m["evidence"]


def test_module_parts_stay_inside_outer_except_bar_handles(records):
    from recommender.cabinet import FAUCET_H_MM, HANDLE_OUT_MM
    for r in records:
        w, h, d = (r["outer_mm"][k] for k in "whd")
        z0 = 0 if r["anchor"] == "wall_bottom_back" else -d / 2
        for p in r["parts"]:
            x0, y0, a, x1, y1, b = p["box"]
            bar = p["role"] == "handle" and r["finish"]["handle"] in BAR
            assert -w / 2 - .5 <= x0 <= x1 <= w / 2 + .5, (r["module_id"], p)
            assert -.5 <= y0 <= y1 <= h + .5 + (FAUCET_H_MM if p["role"] == "faucet" else 0), (r["module_id"], p)
            assert z0 - .5 <= a <= b <= z0 + d + .5 + (HANDLE_OUT_MM if bar else 0), (r["module_id"], p)


def test_part_material_points_to_palette_ids(records):
    fin = json.loads((ROOT / "data/finishes/cabinet_finishes.json").read_text(encoding="utf-8"))
    ids = {f["id"] for g, v in fin.items() if not g.startswith("_") for f in v}
    for r in records:
        assert set(r["part_material"]) == {p["name"] for p in r["parts"]}, r["module_id"]
        assert set(r["part_material"].values()) <= ids, r["module_id"]


def test_sink_bowl_and_faucet_are_steel_like_the_web(records):
    # 웹 cabinet3d.js: bowl·faucet은 문짝 마감과 상관없이 스테인리스 (대리석 섬 싱크도 마찬가지)
    sink = next(r for r in records if r["module_id"] == "km_sink_800_island")
    metal = [p["name"] for p in sink["parts"] if p["role"] in ("bowl", "faucet")]
    assert metal
    assert {sink["part_material"][n] for n in metal} == {"steel"}
    assert {sink["part_group"][n] for n in metal} == {"handle"}


def test_k1_modules_cover_photo_1_and_2():
    ids = {m["module_id"] for m in MODULES if {1, 2} & set(m["photo_ids"])}
    assert {"km_tall_pantry_groove", "km_base_drawer3_island_groove_oak", "km_sink_800_island", "km_bay_cooktop_island",
            "km_wall_door"} <= ids


def test_new_status_only_for_groove_modules():
    for m in MODULES:
        if m["status"] == "new":
            assert m["cab"]["finish"]["handle"].startswith("groove_"), m["module_id"]


def test_same_shape_is_one_module_colour_is_a_finish():
    """같은 모양(프리셋·부재 설정·손잡이 형식)에 색만 다른 모듈을 따로 만들지 않는다."""
    def shape(m):
        h = m["cab"]["finish"].get("handle", "steel")
        kind = "groove" if h.startswith("groove_") else "push" if h == "push" else "bar"
        return m["preset"], json.dumps(m["cab"].get("parts") or {}, sort_keys=True), kind
    sigs = [shape(m) for m in MODULES]
    assert len(sigs) == len(set(sigs))


def test_width_change_keeps_groove_panel_and_kick():
    m = next(x for x in MODULES if x["module_id"] == "km_base_drawer3_island_groove_oak")
    a, b = module_record(m), module_record(m, w=900)
    assert b["outer_mm"]["w"] == 900 and a["outer_mm"]["h"] == b["outer_mm"]["h"]

    def size(r, name, i):
        p = next(p for p in r["parts"] if p["name"] == name)["box"]
        return round(p[i + 3] - p[i], 1)
    for name in ("drawer1_groove", "drawer2_groove"):
        assert size(a, name, 1) == size(b, name, 1) == 30  # 홈 높이 30 그대로
    assert size(a, "side_l", 0) == size(b, "side_l", 0) == 18  # 판 두께 18 그대로
    assert size(a, "kick", 1) == size(b, "kick", 1)  # 걸레받이 높이 그대로
    assert len([p for p in a["parts"] if p["role"] == "front"]) == len([p for p in b["parts"] if p["role"] == "front"])


def test_record_carries_anchor_rule_and_editable_range(records):
    for r in records:
        assert r["anchor_rule"] and r["units"] == {"glb": "m", "metadata": "mm", "up": "+Y", "front": "+Z"}
        lo, hi = r["editable"]["w"]
        assert lo <= r["outer_mm"]["w"] <= hi
