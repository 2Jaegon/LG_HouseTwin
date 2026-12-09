"""이중 커튼 사양 숫자: 물결 길이, 레일 깊이, 사양 파일이 designs.py 계산과 같은지."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/furniture"))

from curtain_ref import designs  # noqa: E402


def test_arc_of_flat_wave_is_pitch():
    assert abs(designs.sine_arc_mm(120, 0) - 120) < 0.01


def test_amp_for_arc_inverts_arc():
    a = designs.amp_for_arc(32, 240)
    assert abs(designs.sine_arc_mm(32, a) - 240) < 0.05


def test_stacked_layers_do_not_touch_each_other_or_wall():
    s = designs.spec()
    i, o = s["layers"]["inner"], s["layers"]["outer"]
    assert s["rail"]["inner_z_mm"] - i["amp_stack_mm"] >= 10
    assert s["rail"]["outer_z_mm"] - o["amp_stack_mm"] >= s["rail"]["inner_z_mm"] + i["amp_stack_mm"] + 10


def test_closed_is_shallower_than_stacked():
    for layer in designs.spec()["layers"].values():
        assert layer["amp_closed_mm"] < layer["amp_stack_mm"]


def test_spec_file_matches_designs():  # 손으로 고친 사양 파일 금지
    assert json.loads((ROOT / "data/curtains/double_wave.json").read_text(encoding="utf-8")) == designs.spec()


def test_colors_unique_and_default_present():
    s = designs.spec()
    ids = [c["id"] for c in s["colors"]]
    assert len(ids) == len(set(ids)) == 6
    assert s["default_color"] == "cream" and "cream" in ids
