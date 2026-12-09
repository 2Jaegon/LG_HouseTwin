"""도면에 적힌 치수와 만든 집의 같은 구간 대조 (recommender.dimcompare). 30 mm 안이면 OK."""
import math

from core.models import ScannedDims, Wall
from recommender.dimcompare import compare


def wall(wid, x1, y1, x2, y2):
    a, b = (x1 / 1000, y1 / 1000), (x2 / 1000, y2 / 1000)
    return Wall(wall_id=wid, start=a, end=b, thickness_m=0.1,
                scanned=ScannedDims(length_m=round(math.dist(a, b), 3), height_m=2.4))


# 세로벽 x = 0, 5000, 10970, 14520, 19860 / 가로벽 y = 0, 9000
HOUSE = [wall("left", 0, 0, 0, 9000), wall("a", 5000, 0, 5000, 9000), wall("b", 10970, 0, 10970, 9000),
         wall("entry", 14520, 0, 14520, 9000), wall("right", 19860, 0, 19860, 9000),
         wall("top", 0, 0, 19860, 0), wall("bottom", 0, 9000, 19860, 9000)]
DIMS = {"top": [[5000, 5970, 3550, 5340], [19860]], "bottom": [[5000, 5970, 3730, 5160], [19860]],
        "left": [[9000]]}


def rows(out, side, chain=0):
    return [r for r in out["rows"] if r["side"] == side and r["row"] == chain]


def test_each_drawing_number_is_set_beside_the_built_length():
    out = compare(HOUSE, DIMS)
    top = rows(out, "top")
    assert [(r["drawing_mm"], r["built_mm"], r["diff_mm"], r["status"]) for r in top] == [
        (5000, 5000, 0, "ok"), (5970, 5970, 0, "ok"), (3550, 3550, 0, "ok"), (5340, 5340, 0, "ok")]
    assert [(r["from_wall"], r["to_wall"]) for r in top] == [("left", "a"), ("a", "b"), ("b", "entry"), ("entry", "right")]
    assert [r["sum_mm"] for r in top] == [5000, 10970, 14520, 19860]  # 14,520은 벽 길이가 아니라 왼쪽 끝에서 잰 자리


def test_more_than_30_mm_off_needs_a_check():
    out = compare(HOUSE, DIMS)
    bottom = rows(out, "bottom")
    assert [(r["built_mm"], r["diff_mm"], r["status"]) for r in bottom[2:]] == [(3550, -180, "check"), (5340, 180, "check")]
    assert bottom[2]["sum_mm"] == 14700 and bottom[2]["sum_built_mm"] == 14520
    near = compare([wall("e2", 5030, 0, 5030, 9000) if w.wall_id == "a" else w for w in HOUSE], {"top": [[5000, 5970]]})
    assert near["rows"][0]["status"] == "ok" and near["rows"][0]["diff_mm"] == 30


def test_total_rows_are_marked():
    out = compare(HOUSE, DIMS)
    assert [r["total"] for r in rows(out, "top", 1)] == [True]
    assert not any(r["total"] for r in rows(out, "top", 0))
    assert out["ok"] + out["check"] == len(out["rows"])


def test_top_and_bottom_numbers_for_one_wall_are_told_once():
    c = compare(HOUSE, DIMS)["conflicts"]
    assert len(c) == 1
    assert c[0] == {"axis": "x", "a": {"side": "top", "mm": 14520}, "b": {"side": "bottom", "mm": 14700},
                    "built_mm": 14520, "from_wall": "left", "wall_id": "entry", "line_walls": ["entry"]}


def test_two_close_walls_that_are_both_built_are_not_a_conflict():
    # 위 10,970 · 아래 10,900은 서로 다른 벽 두 장이다
    house = HOUSE + [wall("b2", 10900, 4000, 10900, 9000)]
    out = compare(house, {"top": [[5000, 5970, 8890]], "bottom": [[5000, 5900, 8960]]})
    assert out["conflicts"] == []
    assert all(r["status"] == "ok" for r in out["rows"])


def test_a_tick_without_a_wall_is_not_given_a_made_up_difference():
    out = compare(HOUSE, {"top": [[2500, 2500, 14860]]})
    first, second = out["rows"][0], out["rows"][1]
    for r in (first, second):
        assert r["status"] == "no_wall" and r["built_mm"] is None and r["diff_mm"] is None
    assert out["rows"][2]["status"] == "ok"


def test_a_scan_house_turned_to_the_scan_is_compared_in_the_plan_direction():
    """스캔 + 도면 집은 스캔 좌표다: 도면 좌표 = R(rot_deg)·집 좌표 (worker/plan_place.py)"""
    def turned(w, deg=270.283):
        r = math.radians(-deg)
        c, s = math.cos(r), math.sin(r)
        f = lambda p: (c * p[0] - s * p[1] + 1.3, s * p[0] + c * p[1] - 4.2)  # noqa: E731
        return w.model_copy(update={"start": f(w.start), "end": f(w.end)})

    out = compare([turned(w) for w in HOUSE], DIMS, rot_deg=270.283)
    assert [r["built_mm"] for r in rows(out, "top")] == [5000, 5970, 3550, 5340]
    assert rows(out, "left")[0]["built_mm"] == 9000
    assert rows(out, "top")[0]["from_wall"] == "left"


def test_an_end_wall_standing_only_on_the_other_half_is_still_found():
    """위 치수줄 끝의 바깥벽이 아래 절반에만 서 있어도 (계단·엘리베이터를 뺀 집) 그 벽으로 잰다"""
    house = [wall("right_low", 19860, 5000, 19860, 9000) if w.wall_id == "right" else w for w in HOUSE]
    out = compare(house, {"top": [[5000, 5970, 3550, 5340]]})
    assert out["rows"][-1]["status"] == "ok" and out["rows"][-1]["to_wall"] == "right_low"


def test_a_line_of_several_walls_is_named_by_its_longest_one_and_lists_them_all():
    # 치수가 가리키는 줄은 토막 여럿일 수 있다: 이름은 알아보기 쉬운 긴 벽으로, 줄 전체도 알려 준다
    house = [w for w in HOUSE if w.wall_id != "entry"] + [
        wall("stub", 14520, 0, 14520, 600), wall("hall", 14520, 600, 14520, 5000), wall("low", 14520, 7000, 14520, 9000)]
    out = compare(house, DIMS)
    assert rows(out, "top")[2]["to_wall"] == "hall"
    assert out["conflicts"][0]["wall_id"] == "hall"
    assert out["conflicts"][0]["line_walls"] == ["stub", "hall", "low"]


def test_a_line_missing_from_the_house_is_not_paired_with_a_wall_far_away():
    """도면 오른쪽 위 800처럼 계단·엘리베이터 선(집에 넣지 않은 벽)을 가리키는 눈금은 350 mm 떨어진 다른 벽에 짝짓지 않는다"""
    house = HOUSE + [wall("stair", 1150, 0, 1150, 3000)]
    out = compare(house, {"top": [[800, 10170]]})
    first, second = out["rows"]
    assert (first["status"], first["to_wall"], first["built_mm"]) == ("no_wall", None, None)
    assert (second["status"], second["from_wall"], second["to_wall"]) == ("no_wall", None, "b")
