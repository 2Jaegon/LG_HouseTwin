"""치수가 적힌 도면에서 부분 스캔 자리를 근거로 찾는 계산 (docs/specs/plan-match.md)."""
import math

import pytest

from core.models import Opening, Room, RoomLabel, ScannedDims, Wall
from worker.plan_match import judge, match, refine, why_not
from worker.plan_place import Place


def W(wid, a, b, t=None):
    return Wall(wall_id=wid, start=a, end=b, thickness_m=t, scanned=ScannedDims(length_m=math.dist(a, b), height_m=2.4))


def O(oid, kind, wall_id, offset, width):
    return Opening(opening_id=oid, type=kind, wall_id=wall_id, offset_m=offset, width_m=width, height_m=2.0)


def plan_home():
    """10 × 8 m 집 (바깥벽 중심선, 두께 0.2 · 칸막이 0.1).
    왼쪽 위 침실1(4 × 5), 왼쪽 아래 침실2(4 × 3), 오른쪽 위 구석 욕실(3 × 2), 오른쪽 아래 주방(3 × 3), 나머지가 거실."""
    walls = [W("e1", (0, 0), (10, 0), 0.2), W("e2", (10, 0), (10, 8), 0.2), W("e3", (10, 8), (0, 8), 0.2), W("e4", (0, 8), (0, 0), 0.2),
             W("p1", (4, 0), (4, 8), 0.1), W("p2", (0, 5), (4, 5), 0.1), W("p3", (7, 0), (7, 2), 0.1), W("p4", (7, 2), (10, 2), 0.1),
             W("p5", (7, 5), (10, 5), 0.1), W("p6", (7, 5), (7, 8), 0.1)]
    ops = [O("d1", "door", "p1", 3.8, 0.9), O("d2", "door", "p1", 5.3, 0.9), O("d3", "door", "p3", 0.6, 0.8),
           O("o1", "opening", "p6", 0.5, 1.5), O("w1", "window", "e4", 4.5, 2.0), O("w2", "window", "e1", 4.8, 1.7),
           O("d0", "door", "e2", 3.0, 0.9)]
    labels = [RoomLabel(text="침실1", at=(2, 2.5)), RoomLabel(text="침실2", at=(2, 6.5)), RoomLabel(text="거실", at=(5.5, 3.5)),
              RoomLabel(text="주방", at=(8.5, 6.5)), RoomLabel(text="욕실", at=(8.5, 1.0))]
    return Room(source="floorplan_image", walls=walls, openings=ops, labels=labels)


def ring(prefix, pts):
    return [W(f"{prefix}{i + 1}", pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts))]


def bedroom():
    """침실1을 방 쪽 면으로 스캔 (도면 좌표 그대로). 문은 오른쪽 벽, 창은 왼쪽 벽"""
    pts = [(0.1, 0.1), (3.95, 0.1), (3.95, 4.95), (0.1, 4.95)]
    return Room(walls=ring("a", pts), openings=[O("ad", "door", "a2", 3.7, 0.9), O("aw", "window", "a4", 1.45, 2.0)],
                labels=[RoomLabel(text="침실", at=(2, 2.5))], floor=pts)


def living():
    """거실 전체 (벽 8개). 창 1, 문 4, 주방으로 트인 곳 1"""
    pts = [(4.05, 0.1), (6.95, 0.1), (6.95, 2.05), (9.9, 2.05), (9.9, 4.95), (6.95, 4.95), (6.95, 7.9), (4.05, 7.9)]
    ops = [O("lw", "window", "l1", 0.75, 1.7), O("lb", "door", "l2", 0.5, 0.8), O("le", "door", "l4", 0.95, 0.9),
           O("lk", "opening", "l6", 0.55, 1.5), O("l2d", "door", "l8", 1.7, 0.9), O("l1d", "door", "l8", 3.2, 0.9)]
    return Room(walls=ring("l", pts), openings=ops, labels=[RoomLabel(text="거실", at=(5.5, 3.5))], floor=pts)


def corner():
    """거실 구석만 찍은 스캔 (벽 2개)"""
    walls = [W("c1", (4.05, 0.1), (6.95, 0.1)), W("c2", (4.05, 0.1), (4.05, 3.0))]
    return Room(walls=walls, openings=[O("cw", "window", "c1", 0.75, 1.7)],
                floor=[(4.05, 0.1), (6.95, 0.1), (6.95, 3.0), (4.05, 3.0)])


def other_home():
    """이 집에 없는 크기의 방 (5.5 × 3.3 m)"""
    pts = [(0, 0), (5.5, 0), (5.5, 3.3), (0, 3.3)]
    return Room(walls=ring("x", pts), openings=[O("xd", "door", "x1", 1.0, 0.9)], floor=pts)


def moved(room: Room, deg: float, t):
    """도면 좌표로 적은 스캔을 스캔 앱 좌표로 옮긴다: 도면 = R(deg) · 스캔 + t"""
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    f = lambda p: (round(c * (p[0] - t[0]) + s * (p[1] - t[1]), 4), round(-s * (p[0] - t[0]) + c * (p[1] - t[1]), 4))
    return room.model_copy(update={
        "walls": [w.model_copy(update={"start": f(w.start), "end": f(w.end)}) for w in room.walls],
        "labels": [l.model_copy(update={"at": f(l.at)}) for l in room.labels],
        "floor": [f(p) for p in room.floor] if room.floor else None})


def apply(pl, p):
    c, s = math.cos(math.radians(pl.rot_deg)), math.sin(math.radians(pl.rot_deg))
    return (pl.scale * (c * p[0] - s * p[1]) + pl.tx, pl.scale * (s * p[0] + c * p[1]) + pl.ty)


def off(pl, scan: Room, truth: Room) -> float:
    """찾은 자리로 옮긴 스캔 벽 끝이 정답에서 가장 멀리 떨어진 거리 (m)"""
    return max(math.dist(apply(pl, q), p) for w, tw in zip(scan.walls, truth.walls) for q, p in ((w.start, tw.start), (w.end, tw.end)))


T = (7.3, -2.1)


@pytest.mark.slow      # 자리 찾기 한 번에 몇 초
# ---- 찾기 ----
@pytest.mark.parametrize("deg", [0, 90, 200, 33])
def test_whole_living_room_is_found_at_the_right_place(deg):
    truth = living()
    scan = moved(truth, deg, T)
    m = match(scan, plan_home())
    assert m.status == "found"
    assert len(m.candidates) == 1
    assert off(m.candidates[0], scan, truth) < 0.03
    assert m.candidates[0].scale == pytest.approx(1.0, abs=0.01)


@pytest.mark.slow      # 자리 찾기 한 번에 몇 초
def test_rectangular_room_is_not_flipped_because_the_door_must_sit_on_a_plan_door():
    truth = bedroom()
    scan = moved(truth, 90, T)
    m = match(scan, plan_home())
    assert m.status == "found"
    assert off(m.candidates[0], scan, truth) < 0.03   # 180° 뒤집힌 자리면 4 m 넘게 어긋난다


@pytest.mark.slow      # 자리 찾기 한 번에 몇 초
def test_two_wall_corner_is_not_decided_automatically():
    scan = moved(corner(), 90, T)
    m = match(scan, plan_home())
    assert m.status == "ambiguous"
    assert m.n_places >= 2
    assert 2 <= len(m.candidates) <= 4          # 화면에 내는 후보는 4개까지


@pytest.mark.slow      # 자리 찾기 한 번에 몇 초
def test_tapping_the_plan_keeps_only_places_around_the_tap():
    truth = corner()
    scan = moved(truth, 90, T)
    at = (5.5, 1.55)   # 정답 자리에서 스캔 가운데쯤
    m = match(scan, plan_home(), at=at, radius_m=2.0, limit=8)
    assert m.candidates
    assert all(math.dist(c.center, at) <= 2.0 + 0.35 for c in m.candidates)   # 다듬으면서 35 cm까지는 움직일 수 있다
    assert min(off(c, scan, truth) for c in m.candidates) < 0.05   # 정답이 목록에 있다
    assert m.n_places < match(scan, plan_home(), limit=8).n_places   # 짚지 않았을 때보다 적다


@pytest.mark.slow      # 자리 찾기 한 번에 몇 초
def test_scan_of_another_home_is_never_confirmed():
    m = match(moved(other_home(), 0, (1.0, 1.0)), plan_home())
    assert m.status in ("none", "ambiguous")


@pytest.mark.slow      # 자리 찾기 한 번에 몇 초
def test_candidates_use_the_same_place_convention_as_plan_place():
    truth = living()
    scan = moved(truth, 200, T)
    c = match(scan, plan_home()).candidates[0]
    pl = c.place()
    assert isinstance(pl, Place) and pl.found and pl.auto
    assert pl.rot_deg == pytest.approx(200, abs=0.5)
    assert (pl.tx, pl.ty) == pytest.approx(T, abs=0.05)


@pytest.mark.slow      # 자리 찾기 한 번에 몇 초
def test_plan_that_drew_no_doors_or_windows_does_not_count_scan_openings_against_the_place():
    """문·창을 하나도 안 그린 도면(읽다 만 도면): 스캔 문·창이 '막힌 벽 위'라는 까닭으로 정답 자리를 지우지 않는다"""
    plan = plan_home().model_copy(update={"openings": [], "labels": []})
    truth = living()
    scan = moved(truth, 90, T)
    m = match(scan, plan)
    assert m.status == "found", (m.status, m.n_places)
    assert off(m.candidates[0].place(), scan, truth) < 0.03
    assert m.candidates[0].doubts == ()


def evidence_at(plan_room, scan_room, deg, t):
    """자세 (deg, 배율 1, t)에서 잰 근거 (칸 단위로 가장 가까운 자리)"""
    import numpy as np
    from worker.plan_match import Plan, Scan, _Variant

    plan, scan = Plan.from_room(plan_room), Scan.from_room(scan_room)
    v = _Variant(plan, scan, deg, 1.0)
    ix, iy = np.rint((np.array(t) - np.array(plan.origin)) / plan.px_m - v.o).astype(int)
    return v.measure(int(ix), int(iy))


def test_scan_openings_are_checked_only_against_the_kinds_the_plan_drew():
    """창은 그렸고 문은 안 그린 도면: 스캔 창은 견주고, 스캔 문은 견주지 않는다. 아무것도 안 그린 도면은 문·창 근거가 없다"""
    truth = living()                              # 창 1, 문 4, 트인 곳 1
    scan = moved(truth, 90, T)
    full = plan_home()
    windows_only = full.model_copy(update={"openings": [o for o in full.openings if o.type == "window"]})
    r = evidence_at(windows_only, scan, 90, T)
    assert (r["ap_ok"], r["ap_bad"]) == (1, 0)     # 창 하나만 견줬고 도면 창 자리에 있다
    moved_window = truth.model_copy(update={"openings": [o.model_copy(update={"wall_id": "l3"}) if o.type == "window" else o for o in truth.openings]})
    r = evidence_at(windows_only, moved(moved_window, 90, T), 90, T)
    assert r["ap_bad"] == 1 and r["rev_bad"] == 1  # 창이 도면의 막힌 벽 위에 왔고, 도면 창 자리는 스캔에서 막힌 벽이다
    r = evidence_at(full.model_copy(update={"openings": []}), scan, 90, T)
    assert (r["ap_ok"], r["ap_bad"], r["rev_bad"]) == (0, 0, 0)
    r = evidence_at(full, scan, 90, T)
    assert (r["ap_ok"], r["ap_bad"]) == (6, 0)


def test_door_sized_gap_in_the_outer_wall_does_not_turn_the_house_inside_out():
    """바깥벽이 문 너비만큼 끊긴 도면(현관문을 벽이 끊긴 자리로 그렸거나, 읽다가 벽 한 토막을 놓쳤거나):
    그 틈으로 '집 밖'이 안까지 번져 정답 자리가 집 밖으로 지워지면 안 된다"""
    full = plan_home()
    walls = [w for w in full.walls if w.wall_id != "e2"] + [W("e2a", (10, 0), (10, 3.0), 0.2), W("e2b", (10, 3.9), (10, 8), 0.2)]
    gap = full.model_copy(update={"walls": walls, "openings": [o for o in full.openings if o.wall_id != "e2"]})
    scan = moved(living(), 90, T)
    assert evidence_at(full, scan, 90, T)["out_share"] == 0.0
    assert evidence_at(gap, scan, 90, T)["out_share"] == 0.0
    # 집 밖은 여전히 집 밖이다: 끊긴 데 바로 안쪽은 집 안, 바깥벽에서 1 m 나간 곳은 집 밖
    from worker.plan_match import Plan
    plan = Plan.from_room(gap)
    inside = lambda x, y: bool(plan.inside_tol[tuple(int(round(v)) for v in plan.to_px([(x, y)])[0][::-1])])  # noqa: E731
    assert inside(9.5, 3.45) and inside(5.0, 4.0)
    assert not inside(11.0, 3.45) and not inside(11.0, 6.0) and not inside(5.0, -1.0)


@pytest.mark.slow      # 자리 찾기 한 번에 몇 초
@pytest.mark.parametrize("deg", [0, 90])
def test_one_spot_with_only_the_direction_undecided_is_placed_for_confirmation(deg):
    """네모난 방 + 문·창을 안 그린 도면: 자리는 한 곳인데 놓는 방향을 가릴 근거가 없다.
    못 찾은 것으로 두지 않고 덜 돌린 쪽을 먼저 놓아 확인을 받는다. 반대 방향도 후보로 남긴다"""
    plan = plan_home().model_copy(update={"openings": [], "labels": []})
    truth = bedroom()
    scan = moved(truth, deg, T).model_copy(update={"labels": []})
    m = match(scan, plan)
    assert (m.status, m.n_places, len(m.candidates)) == ("unsure", 2, 2)
    a, b = m.candidates
    assert math.dist(a.center, b.center) < 0.1
    assert abs((a.rot_deg - b.rot_deg) % 360 - 180) < 2
    assert round(a.rot_deg / 90) % 4 < round(b.rot_deg / 90) % 4          # 덜 돌린 쪽이 먼저
    assert off(a.place(), scan, truth) < 0.03                              # 이 두 경우는 그쪽이 정답이다


@pytest.mark.slow      # 자리 찾기 한 번에 몇 초
def test_places_that_settle_on_the_same_spot_count_as_one(monkeypatch):
    """칸 그림 위에서는 두 자리였는데 벽 면에 다듬으니 같은 곳: 후보 하나만 남기고, 여럿이 아니라 '한 곳(확인 필요)'으로 본다"""
    from worker import plan_match

    scan = moved(living(), 200, T)
    row = lambda tx: {"best": {"pose": (200.0, 1.0, tx, T[1]), "support": 1.0, "strikes": [], "sure": False}}
    monkeypatch.setattr(plan_match, "search", lambda *a, **k: {"status": "ambiguous", "places": [row(T[0] + 0.1), row(T[0] - 0.1)], "saturated": False})
    m = match(scan, plan_home())
    assert (m.status, m.n_places, len(m.candidates)) == ("unsure", 1, 1)
    assert off(m.candidates[0].place(), scan, living()) < 0.03


def test_too_few_walls_gives_none():
    one = Room(walls=[W("s1", (0, 0), (3, 0))])
    assert match(one, plan_home()).status == "none"


# ---- 다듬기 ----
def test_refine_moves_a_roughly_placed_scan_onto_the_plan_faces():
    truth = living()
    scan = moved(truth, 0, (0.0, 0.0))
    rough = Place(rot_deg=0.4, scale=1.0, tx=0.08, ty=-0.07)
    pl = refine(scan, plan_home(), rough)
    assert off(pl, scan, truth) < 0.02


def test_refine_keeps_the_place_when_it_would_jump_far_away():
    scan = moved(other_home(), 0, (0.0, 0.0))
    rough = Place(rot_deg=0.0, scale=1.0, tx=4.3, ty=0.6)
    pl = refine(scan, plan_home(), rough)
    mid = (2.75, 1.65)   # 스캔 가운데
    assert math.dist(apply(pl, mid), apply(rough, mid)) <= 0.35 + 0.01


# ---- 판정 규칙 (근거 값만으로) ----
def ev(**kw):
    """의심도 지울 까닭도 없는 자리의 근거. 스캔 바닥 20 m² → 바닥을 지나가도 되는 도면 벽 1.5 m"""
    base = dict(pose=(0.0, 1.0, 0.0, 0.0), c=(0.0, 0.0), support=0.9, wall_share=0.9, out_share=0.0, cross_m=0.0, area_m2=20.0,
                ok_dir=[5.0, 5.0], has_dir=[5.0, 5.0],
                walls_ev=[(4.0, 0, "on"), (4.0, 0, "on"), (3.0, 1, "on"), (3.0, 1, "on")],
                ap_ok=1, ap_bad=0, rev_bad=0, door_gap=1, name_ok=0, name_bad=0, name_strong_bad=0)
    base.update(kw)
    return base


def test_clean_evidence_survives_and_is_sure():
    r = ev()
    assert why_not(r) == []
    assert r["strikes"] == [] and r["sure"]


@pytest.mark.parametrize("kw, why, strikes", [
    (dict(out_share=0.05), [], ["out"]),                       # 집 밖 3% 넘음: 의심
    (dict(out_share=0.09), ["out"], []),                       # 8% 넘음: 지움
    (dict(cross_m=2.0), [], ["cross"]),                        # 바닥을 지나는 도면 벽 1.5 m 넘음: 의심
    (dict(cross_m=3.1), ["cross"], []),                        # 그 2배 넘음: 지움
    (dict(support=0.55), [], ["walls"]),                       # 벽 맞음 60% 미만: 의심
    (dict(support=0.4), ["walls"], []),                        # 45% 미만: 지움
    (dict(ok_dir=[5.0, 0.5]), ["walls1dir"], []),              # 한 방향 벽이 1 m도 안 맞음: 지움
    (dict(ap_bad=1), [], ["ap"]),                              # 문·창 1개 어긋남: 의심
    (dict(ap_bad=1, rev_bad=1), ["aps"], []),                  # 2개: 지움
    (dict(name_bad=1), [], ["name"]),                          # 방 종류가 다름: 의심
    (dict(name_bad=1, name_strong_bad=1), ["name"], []),       # 주방·욕실 스캔이 다른 방에: 지움
])
def test_each_evidence_has_a_doubt_level_and_a_drop_level(kw, why, strikes):
    r = ev(**kw)
    assert why_not(r) == why
    assert r["strikes"] == strikes
    assert not r["sure"]


def test_two_kinds_of_doubt_drop_the_place():
    assert why_not(ev(out_share=0.05, cross_m=2.0)) == ["strikes"]


def test_low_wall_share_and_a_floating_wall_count_as_one_doubt():
    r = ev(support=0.55, walls_ev=[(4.0, 0, "on"), (3.0, 1, "on"), (3.0, 1, "on"), (5.0, 0, "float")])
    assert why_not(r) == []
    assert r["n_strikes"] == 1


def test_short_floating_wall_is_ignored():
    r = ev(walls_ev=[(4.0, 0, "on"), (4.0, 0, "on"), (3.0, 1, "on"), (3.0, 1, "on"), (1.2, 0, "float")])
    assert why_not(r) == [] and r["strikes"] == [] and r["sure"]


def test_one_built_in_wall_is_sure_only_when_enough_other_walls_pin_the_place():
    near = (3.0, 0, "near")   # 도면 벽 앞 80 cm 안에 나란히 선 긴 벽 (붙박이장 앞면)
    enough = ev(walls_ev=[(4.0, 0, "on"), (4.0, 0, "on"), (3.0, 1, "on"), (3.0, 1, "on"), near])
    few = ev(walls_ev=[(4.0, 0, "on"), (3.0, 1, "on"), (3.0, 1, "on"), near])
    assert why_not(enough) == [] and enough["sure"]
    assert why_not(few) == [] and not few["sure"]


def test_judge_gives_one_of_four_results():
    here, there = ev(c=(1.0, 1.0)), ev(c=(6.0, 1.0))
    gone = ev(c=(3.0, 3.0), out_share=0.5)
    assert judge([[gone]], False)["status"] == "none"
    assert judge([[here], [gone]], False)["status"] == "found"
    assert judge([[here], [there]], False)["status"] == "ambiguous"
    assert judge([[here]], True)["status"] == "unsure"                     # 후보 칸이 다 찼으면 확정하지 않는다
    assert judge([[ev(name_bad=1)]], False)["status"] == "unsure"          # 하나 남았지만 의심이 있다


def test_same_spot_turned_around_keeps_the_side_where_doors_meet_plan_doors():
    right = ev(c=(1.0, 1.0), pose=(0.0, 1.0, 0.0, 0.0), door_gap=1)
    flipped = ev(c=(1.0, 1.0), pose=(180.0, 1.0, 2.0, 2.0), door_gap=0)
    res = judge([[flipped], [right]], False)
    assert res["status"] == "found"
    assert res["places"][0]["best"]["pose"][0] == 0.0


def test_same_spot_with_only_the_direction_undecided_is_one_place_to_confirm():
    """남은 자리가 모두 한 곳이면 '여러 곳'이 아니다. 방향을 고른 근거는 없으니 덜 돌린 쪽을 먼저 놓고 확인을 받는다"""
    a = ev(c=(1.0, 1.0), pose=(0.0, 1.0, 0.0, 0.0))
    b = ev(c=(1.0, 1.0), pose=(180.0, 1.0, 2.0, 2.0))
    res = judge([[b], [a]], False)
    assert res["status"] == "unsure" and [g["best"]["pose"][0] for g in res["places"]] == [0.0, 180.0]
    assert judge([[a], [b]], False, plain=True)["status"] == "found"      # 방향을 가릴 것이 스캔에 없으면 결과가 같다
    # 90°와 270°는 돌린 크기가 같다: 반시계 쪽을 먼저. 재는 오차(0.5°)로 차례가 바뀌지 않는다
    res = judge([[ev(c=(1.0, 1.0), pose=(270.0, 1.0, 0.0, 2.0))], [ev(c=(1.0, 1.0), pose=(90.5, 1.0, 2.0, 0.0))]], False)
    assert [g["best"]["pose"][0] for g in res["places"]] == [90.5, 270.0]
    # 의심 없는 쪽이 방향 차례보다 먼저다
    res = judge([[ev(c=(1.0, 1.0), pose=(0.0, 1.0, 0.0, 0.0), name_bad=1)], [b]], False)
    assert res["status"] == "unsure" and res["places"][0]["best"]["pose"][0] == 180.0


def test_places_a_wall_thickness_apart_are_one_spot_but_farther_ones_are_not():
    here = ev(c=(1.0, 1.0))
    assert judge([[here], [ev(c=(1.6, 1.3))]], False)["status"] == "unsure"       # 0.67 m: 같은 방 안에서 벽 두께만큼 밀린 자리
    assert judge([[here], [ev(c=(1.8, 1.0))]], False)["status"] == "ambiguous"    # 0.8 m
    assert judge([[here], [ev(c=(1.6, 1.3))], [ev(c=(6.0, 1.0))]], False)["status"] == "ambiguous"   # 다른 곳이 하나라도 있으면 여러 곳
