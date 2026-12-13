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


def test_rounded_wave_spans_one_pitch_and_crosses_rail_line_at_half():
    import math
    for b in (0.0, -0.45):
        assert designs.wave_point(120, 40, 0, b) == (0.0, 0.0)
        x, z = designs.wave_point(120, 40, math.pi, b)
        assert abs(x - 60) < 1e-9 and abs(z) < 1e-9
        x, z = designs.wave_point(120, 40, 2 * math.pi, b)
        assert abs(x - 120) < 1e-9 and abs(z) < 1e-9
    assert designs.wave_arc_mm(120, 30, 0.0) == designs.sine_arc_mm(120, 30)


def test_closed_wave_has_round_crests_and_keeps_fabric_length():
    # 사인 물결은 마루 반지름이 5~7 mm라 렌더에서 칼날 같은 주름(블라인드처럼)이 됐다 → 둥근 물결
    for L in designs.spec()["layers"].values():
        b, P, A = L["closed_beta"], L["pitch_closed_mm"], L["amp_closed_mm"]
        assert designs.crest_radius_mm(P, A, b) >= 0.2 * P
        assert designs.crest_radius_mm(P, A, b) >= 3 * designs.crest_radius_mm(P, designs.amp_for_arc(P, L["fullness"] * P), 0.0)
        assert abs(designs.wave_arc_mm(P, A, b) - L["fullness"] * P) < 0.5
