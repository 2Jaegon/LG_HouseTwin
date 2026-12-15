"""잰 벽을 기준으로 집 전체 배율을 구한다 (docs/specs/fit-rules.md '기준 벽').

지예(2026-12-02): 스캔 1 m인 벽을 재 보니 1.7 m면, 그 비율(1.7)로 집 전체를 바로잡는다. 여러 벽을 재면 평균.
"""
import pytest

import math

from core.models import MeasuredDims, Opening, Room, ScannedDims, Wall
from recommender.reference import estimate, fit_taped, needs_confirm, refused, taped_gaps


def wall(wid, start, end, measured=None, by="customer", scan=None):
    import math
    L = scan if scan is not None else math.dist(start, end)
    m = MeasuredDims(length_m=measured, by=by) if measured is not None else None
    return Wall(wall_id=wid, start=start, end=end, scanned=ScannedDims(length_m=L, height_m=2.4), measured=m)


def rect(w=5.0, d=4.0, **measured):
    """w1 아래, w2 오른쪽, w3 위, w4 왼쪽"""
    pts = {"w1": ((0, 0), (w, 0)), "w2": ((w, 0), (w, d)), "w3": ((w, d), (0, d)), "w4": ((0, d), (0, 0))}
    return [wall(k, a, b, measured.get(k)) for k, (a, b) in pts.items()]


def test_nothing_measured_gives_nothing():
    e = estimate(rect())
    assert e.lengths == {} and e.used == [] and e.scale == 1.0


def test_one_wall_sets_the_ratio_for_the_whole_house():
    e = estimate(rect(w1=5.05))
    assert e.used == ["w1"] and e.scale == pytest.approx(1.01)
    assert e.lengths["w2"] == pytest.approx(4.04, abs=1e-3)
    assert "w1" not in e.lengths  # 잰 벽은 잰 값 그대로


def test_big_difference_still_scales_everything():
    # 스캔 1 m → 실제 1.7 m: 그 비율 그대로
    walls = [wall("a", (0, 0), (1, 0), measured=1.7), wall("b", (1, 0), (1, 3))]
    e = estimate(walls)
    assert e.scale == pytest.approx(1.7) and e.lengths["b"] == pytest.approx(5.1)


def test_more_measured_walls_are_averaged_by_length():
    e = estimate(rect(w1=5.05, w2=4.08))
    assert set(e.used) == {"w1", "w2"}
    assert e.scale == pytest.approx((5.05 + 4.08) / 9, abs=1e-4)


def test_one_wall_far_off_from_the_rest_fixes_only_that_wall():
    # 세 벽 중 하나만 크게 다르면 그 벽을 스캔이 잘못 잡은 것: 배율에는 쓰지 않는다
    e = estimate(rect(w1=5.05, w2=4.04, w3=5.6))
    assert e.skipped == ["w3"] and set(e.used) == {"w1", "w2"}
    assert e.scale == pytest.approx(1.01, abs=1e-4)


def test_opposite_wall_takes_the_measured_length():
    e = estimate(rect(w1=5.05))
    assert e.lengths["w3"] == pytest.approx(5.05)


def test_every_other_wall_gets_the_same_error_rate():
    # 지예(12-15): 잰 벽들의 오차율 하나를 다른 벽에 그대로. 맞은편 벽만 잰 값을 베끼면 3D(배율대로 늘린 모양)와 길이 글자가 어긋난다
    e = estimate(rect(w1=5.05, w2=4.08))
    k = (5.05 + 4.08) / 9
    assert e.lengths["w3"] == pytest.approx(5.0 * k, abs=1e-3) and e.lengths["w4"] == pytest.approx(4.0 * k, abs=1e-3)


# ---- 잰 벽 길이에 딱 맞추기 (집을 배율대로 늘린 뒤): 수학·물리적으로 가능한 모양이어야 한다 ----
def scaled_room(pts, **tape):
    """스캔 모양(pts: {id: (a, b)})을 잰 벽의 배율로 늘린 집. 서비스가 저장해 두는 모양과 같다 (스캔 길이는 처음 값)"""
    walls = [wall(k, a, b, tape.get(k)) for k, (a, b) in pts.items()]
    est = estimate(walls)
    out = []
    for w in walls:
        sc = lambda p: (p[0] * est.scale, p[1] * est.scale)  # noqa: E731
        m = w.measured if w.wall_id not in est.lengths else MeasuredDims(length_m=est.lengths[w.wall_id], by="reference")
        out.append(w.model_copy(update={"start": sc(w.start), "end": sc(w.end), "measured": m}))
    return Room(walls=out), est.scale


def fit(room):
    out, done, grow = fit_taped(room, taped_gaps(room.walls), keep=[w.wall_id for w in room.walls if w.measured.by == "customer"])
    return out


def geo(room, wid):
    w = room.wall(wid)
    return math.dist(w.start, w.end)


def joints_meet(room, pairs):
    for a, b in pairs:
        assert room.wall(a).end == pytest.approx(room.wall(b).start, abs=1e-6), (a, b)


RECT = {"w1": ((0, 0), (5, 0)), "w2": ((5, 0), (5, 4)), "w3": ((5, 4), (0, 4)), "w4": ((0, 4), (0, 0))}
# ㄱ자 집: a = c + e, f = b + d (긴 벽 = 맞은편 토막 합)
ELL = {"a": ((0, 0), (6, 0)), "b": ((6, 0), (6, 3)), "c": ((6, 3), (3, 3)),
       "d": ((3, 3), (3, 5)), "e": ((3, 5), (0, 5)), "f": ((0, 5), (0, 0))}


def test_one_taped_wall_needs_nothing_more():
    room, _ = scaled_room(RECT, w1=5.05)
    out = fit(room)
    for w in room.walls:
        assert out.wall(w.wall_id).start == pytest.approx(w.start) and out.wall(w.wall_id).end == pytest.approx(w.end)


def test_two_taped_walls_both_match_and_the_room_stays_a_closed_rectangle():
    room, _ = scaled_room(RECT, w1=5.05, w2=4.08)
    out = fit(room)
    assert geo(out, "w1") == pytest.approx(5.05, abs=1e-4) and geo(out, "w2") == pytest.approx(4.08, abs=1e-4)
    assert geo(out, "w3") == pytest.approx(5.05, abs=1e-4) and geo(out, "w4") == pytest.approx(4.08, abs=1e-4)
    joints_meet(out, [("w1", "w2"), ("w2", "w3"), ("w3", "w4"), ("w4", "w1")])
    for w in out.walls:  # 스캔 값·길이 글자는 건드리지 않는다 (서비스가 늘거나 준 만큼 고친다)
        assert w.scanned == room.wall(w.wall_id).scanned and w.measured == room.wall(w.wall_id).measured


def test_moves_can_be_undone_exactly():
    room, _ = scaled_room(RECT, w1=5.05, w2=4.08)
    taped = ["w1", "w2"]
    out, done, grow = fit_taped(room, taped_gaps(room.walls), keep=taped)
    assert set(done) == {"w1", "w2"} and grow["w3"] == pytest.approx(done["w1"]) and grow["w4"] == pytest.approx(done["w2"])
    back, undone, _ = fit_taped(out, {k: -v for k, v in done.items()}, keep=taped)
    assert undone == {k: -v for k, v in done.items()}
    for w in room.walls:
        assert back.wall(w.wall_id).start == pytest.approx(w.start) and back.wall(w.wall_id).end == pytest.approx(w.end)


def test_l_shaped_home_keeps_its_chain_sums_and_right_angles():
    room, _ = scaled_room(ELL, a=6.12, f=5.05)
    out = fit(room)
    assert geo(out, "a") == pytest.approx(6.12, abs=1e-4) and geo(out, "f") == pytest.approx(5.05, abs=1e-4)
    assert geo(out, "a") == pytest.approx(geo(out, "c") + geo(out, "e"), abs=1e-4)
    assert geo(out, "f") == pytest.approx(geo(out, "b") + geo(out, "d"), abs=1e-4)
    joints_meet(out, [("a", "b"), ("b", "c"), ("c", "d"), ("d", "e"), ("e", "f"), ("f", "a")])
    for w in out.walls:  # 가로 벽은 가로로, 세로 벽은 세로로 (각도 그대로)
        assert min(abs(w.end[0] - w.start[0]), abs(w.end[1] - w.start[1])) < 1e-9


def test_opposite_walls_taped_differently_are_left_as_scaled():
    # 네모 방에서 마주 본 두 벽이 다르면 닫힌 네모가 될 수 없다: 어느 쪽도 억지로 맞추지 않는다
    room, _ = scaled_room(RECT, w1=5.05, w3=5.10)
    out = fit(room)
    for w in room.walls:
        assert out.wall(w.wall_id).start == pytest.approx(w.start) and out.wall(w.wall_id).end == pytest.approx(w.end)


def test_door_on_a_stretched_wall_stays_where_it_was_and_door_on_a_moved_wall_moves_with_it():
    room, _ = scaled_room(RECT, w1=5.05, w2=4.08)
    room = room.model_copy(update={"openings": [
        Opening(opening_id="d1", type="door", wall_id="w3", offset_m=1.0, width_m=0.9, height_m=2.1),
        Opening(opening_id="d2", type="door", wall_id="w2", offset_m=1.0, width_m=0.9, height_m=2.1)]})
    out = fit(room)

    def at(r, oid):
        o = next(x for x in r.openings if x.opening_id == oid)
        w = r.wall(o.wall_id)
        L = math.dist(w.start, w.end)
        return tuple(w.start[i] + (w.end[i] - w.start[i]) * (o.offset_m + o.width_m / 2) / L for i in (0, 1))

    # w3는 시작점(오른쪽 끝)이 w2와 같이 움직였다: 문은 집 안 제자리
    assert at(out, "d1")[0] == pytest.approx(at(room, "d1")[0], abs=1e-6)
    # w2는 통째로 옮겨졌다: 문도 같이 x로 옮겨진다
    assert at(out, "d2")[0] == pytest.approx(out.wall("w2").start[0], abs=1e-6)


def test_floorplan_and_old_estimates_are_not_measurements():
    walls = rect()
    walls[0].measured = MeasuredDims(length_m=5.05, by="floorplan")
    walls[1].measured = MeasuredDims(length_m=4.2, by="reference")
    e = estimate(walls)
    assert e.used == [] and e.lengths == {}


def test_floorplan_wall_keeps_its_plan_length():
    walls = rect(w1=5.05)
    walls[1].measured = MeasuredDims(length_m=4.0, by="floorplan")
    e = estimate(walls)
    assert "w2" not in e.lengths and "w4" in e.lengths


def test_plan_home_uses_the_same_ratio():
    e = estimate(rect(w1=5.6), plan=True)
    assert e.scale == pytest.approx(1.12) and e.lengths["w2"] == pytest.approx(4.48, abs=1e-3)


def test_more_than_30_percent_asks_once_and_3x_is_refused():
    assert not needs_confirm(5.0, 5.05) and not needs_confirm(1.0, 1.3)
    assert needs_confirm(1.0, 1.7) and needs_confirm(1.0, 0.6)
    assert refused(1.0, 3.5) and refused(1.0, 0.3) and not refused(1.0, 1.7)
