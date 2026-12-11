"""커튼 비교 렌더 작업값: 웹 편집기(applyCurtainPose)와 같은 노드 값을 Blender에 넘긴다."""
import importlib.util
import json
from pathlib import Path

import pytest

from recommender.curtain import panel_pose

ROOT = Path(__file__).resolve().parents[2]
SPEC = json.loads((ROOT / "data/curtains/double_wave.json").read_text(encoding="utf-8"))
_spec = importlib.util.spec_from_file_location("curtain_review", ROOT / "tools/furniture/curtain_ref/review.py")
review = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(review)


def test_render_curtain_is_solved_on_a_real_window():
    c = review.render_curtain(SPEC)
    assert c["geometry_state"] == "ok" and c["rail"]["mount"] == "ceiling"
    assert c["rail"]["y_mm"] == review.CEILING_MM  # 천장형: 레일 윗면 = 천장 (설계서 3장)
    assert c["window"] == {"width_m": review.WINDOW["width_m"], "sill_m": review.WINDOW["sill_m"], "height_m": review.WINDOW["height_m"]}


@pytest.mark.parametrize("state", [{"inner": 0, "outer": 1}, {"inner": 1, "outer": 0}, {"inner": 0.5, "outer": 0.5}])
def test_pose_nodes_follow_web_rules(state):
    c = review.render_curtain(SPEC)
    p = review.pose_nodes(SPEC, c, state)
    dy = (c["rail"]["y_mm"] - SPEC["ref"]["rail_top_mm"]) / 1000
    cap, L = SPEC["rail"]["cap_mm"], c["rail"]["length_mm"]
    assert p["set_z"] == pytest.approx(dy)
    assert p["nodes"]["Rail_Body"]["scale_x"] == pytest.approx((L - 2 * cap) / 1000)
    assert p["nodes"]["Rail_Cap_R"]["x"] == pytest.approx((L / 2 - cap / 2) / 1000)
    assert p["nodes"]["Rail_Cap_L"]["x"] == pytest.approx(-(L / 2 - cap / 2) / 1000)
    assert not any(p["nodes"][f"Rail_Bracket_{i:02d}"]["visible"] for i in range(1, SPEC["rail"]["brackets_max"] + 1))
    for key in ("inner", "outer"):
        lay = SPEC["layers"][key]
        for side in ("L", "R"):
            panel = c["panels"][key][side]
            want = panel_pose(panel, lay, state[key])
            for i in range(lay["modules_max"]):
                n = p["nodes"][f"{lay['prefix']}_{side}_M{i:02d}"]
                assert n["visible"] == (i < panel["count"])
                if n["visible"]:
                    assert n["x"] == pytest.approx(want["modules"][i]["x_mm"] / 1000)
                    assert n["stack"] == pytest.approx(want["weight"]) and n["drop"] == pytest.approx(dy)


def test_score_verdict_needs_every_score_at_70_and_never_averages():
    ok = {k: {"look": 80, "material": 75, "note": ""} for k in ("inner", "outer", "set")}
    assert review.score_verdict(ok) == {"pass": True, "below": [], "below_target": ["inner.material", "outer.material", "set.material"]}
    bad = {**ok, "outer": {"look": 95, "material": 65, "note": ""}}  # 평균은 80이지만 재질 65 → 미달
    assert review.score_verdict(bad)["pass"] is False and review.score_verdict(bad)["below"] == ["outer.material"]
    with pytest.raises(ValueError):
        review.score_verdict({"inner": ok["inner"], "outer": ok["outer"]})
