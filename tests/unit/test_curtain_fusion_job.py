"""커튼 레일·모인 천 뭉치의 Fusion 장착 기준 작업: 부품 이름과 겹침 사전 점검."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/furniture"))

from curtain_ref import designs, fusion_job  # noqa: E402

NAMES = {"wall", "rail_inner", "rail_outer", "stack_inner_L", "stack_outer_L", "stack_inner_R", "stack_outer_R"}


def test_job_parts_and_exports(tmp_path):
    job = fusion_job.job_for_spec(designs.spec(), "t", tmp_path)
    assert {p["name"] for p in job["parts"]} == NAMES
    assert job["job_id"] == "t" and set(job["export"]) == {"f3d", "step", "png"}
    rail = next(p for p in job["parts"] if p["name"] == "rail_inner")["box"]
    assert rail[4] == 2300 and rail[1] == 2270 and rail[3] - rail[0] == 3000


def test_parts_do_not_overlap(tmp_path):
    assert fusion_job.box_overlaps(fusion_job.job_for_spec(designs.spec(), "t", tmp_path)["parts"]) == []


def test_overlap_check_finds_a_real_overlap():
    parts = [{"name": "a", "box": [0, 0, 0, 10, 10, 10]}, {"name": "b", "box": [5, 5, 5, 20, 20, 20]},
             {"name": "c", "box": [10, 0, 0, 12, 4, 4]}]  # a와 맞닿기만, b와는 떨어짐
    assert fusion_job.box_overlaps(parts) == [("a", "b", 125.0)]


def test_reference_counts_match_server_rule():
    from recommender.curtain import _count, _panel_width
    s = designs.spec()
    W = _panel_width(s, 0, s["ref"]["rail_len_mm"])
    assert designs.ref_counts(s) == {k: _count(s, k, W) for k in ("inner", "outer")}
