"""스캔 평면을 도면에 겹쳐 직접 맞춘 결과로 벽 길이를 고치는 계산 (docs/specs/fit-rules.md '도면에 겹쳐 맞추기')."""
import math

import pytest

from core.models import ScannedDims, Wall
from recommender.planfit import MAX_SHIFT_M, PlanFitError, fit_lengths


def wall(wid, start, end):
    return Wall(wall_id=wid, start=start, end=end, scanned=ScannedDims(length_m=math.dist(start, end), height_m=2.4))


def rect(w=5.0, d=4.0):
    """w1 아래, w2 오른쪽, w3 위, w4 왼쪽 (반시계). 왼쪽 법선은 방 안쪽"""
    pts = {"w1": ((0, 0), (w, 0)), "w2": ((w, 0), (w, d)), "w3": ((w, d), (0, d)), "w4": ((0, d), (0, 0))}
    return [wall(k, a, b) for k, (a, b) in pts.items()]


def test_no_shift_keeps_every_length():
    assert fit_lengths(rect(), {}) == {}


def test_moving_one_wall_stretches_its_two_neighbours():
    # 오른쪽 벽(w2)을 바깥으로 5 cm 밀면(안쪽 법선 반대) 아래·위 벽이 5 cm 길어지고 w2 자신은 그대로
    out = fit_lengths(rect(), {"w2": -0.05})
    assert out == {"w1": pytest.approx(5.05), "w3": pytest.approx(5.05)}


def test_moving_opposite_walls_inwards_shortens_the_cross_walls():
    out = fit_lengths(rect(), {"w1": 0.02, "w3": 0.03})
    assert out["w2"] == pytest.approx(3.95) and out["w4"] == pytest.approx(3.95)
    assert "w1" not in out and "w3" not in out


def test_free_end_just_slides_with_the_wall():
    # 끝이 다른 벽에 붙지 않은 벽(칸막이)은 옮겨도 길이가 그대로다
    walls = rect() + [wall("w5", (2, 0), (2, 1.5))]
    out = fit_lengths(walls, {"w5": 0.1})
    assert "w5" not in out
    # 칸막이는 w1 가운데에 닿을 뿐 끝끼리 붙은 게 아니라 w1 길이도 그대로
    assert "w1" not in out


def test_scanned_length_is_the_base_not_the_drawn_line():
    # 스캔 길이가 그린 선과 조금 달라도 고친 길이는 스캔 길이 기준 비율로 낸다
    walls = rect()
    walls[0] = walls[0].model_copy(update={"scanned": ScannedDims(length_m=5.02, height_m=2.4)})
    out = fit_lengths(walls, {"w2": -0.05})
    assert out["w1"] == pytest.approx(5.02 * 5.05 / 5.0)


def test_rejects_unknown_wall_and_too_big_shift():
    with pytest.raises(PlanFitError):
        fit_lengths(rect(), {"w9": 0.01})
    with pytest.raises(PlanFitError):
        fit_lengths(rect(), {"w1": MAX_SHIFT_M + 0.01})
    with pytest.raises(PlanFitError):
        fit_lengths(rect(), {}, scale=1.5)


def test_tiny_changes_are_not_reported():
    assert fit_lengths(rect(), {"w2": -0.001}) == {}


# ---------- 도면 벽 면에 붙이기 ----------
from recommender.planfit import SNAP_M, snap_shifts  # noqa: E402


def plan_box(w=5.2, d=4.2, t=0.2):
    """중심선 사각형 (두께 0.2) → 안쪽 면은 0.1 m 안쪽"""
    pts = [(0, 0), (w, 0), (w, d), (0, d)]
    return [Wall(wall_id=f"p{i}", start=pts[i], end=pts[(i + 1) % 4], thickness_m=t,
                 scanned=ScannedDims(length_m=math.dist(pts[i], pts[(i + 1) % 4]), height_m=2.4)) for i in range(4)]


def test_scan_walls_snap_onto_the_inner_faces_of_the_plan():
    # 안쪽 면은 0.1~5.1 × 0.1~4.1 (5.0 × 4.0). 스캔은 오른쪽 벽만 4 cm 안쪽으로 잡혔다 (4.96 m)
    scan = [wall("w1", (0.1, 0.1), (5.06, 0.1)), wall("w2", (5.06, 0.1), (5.06, 4.1)),
            wall("w3", (5.06, 4.1), (0.1, 4.1)), wall("w4", (0.1, 4.1), (0.1, 0.1))]
    shifts = snap_shifts(scan, plan_box(), 0, 1, 0, 0)
    assert shifts == {"w2": pytest.approx(-0.04, abs=1e-6)}
    assert fit_lengths(scan, shifts) == {"w1": pytest.approx(5.0, abs=1e-3), "w3": pytest.approx(5.0, abs=1e-3)}


def test_snap_works_through_the_place_transform():
    # 같은 스캔을 90° 돌려 (3, 1)로 옮긴 좌표계에 있다 → 자리(돌리기·옮기기)를 거꾸로 풀어 같은 결과
    def f(p):
        return (round(-p[1] + 3, 6), round(p[0] + 1, 6))  # 스캔 = R(90)·도면 + (3, 1)
    raw = [((0.1, 0.1), (5.06, 0.1)), ((5.06, 0.1), (5.06, 4.1)), ((5.06, 4.1), (0.1, 4.1)), ((0.1, 4.1), (0.1, 0.1))]
    scan = [wall(f"w{i}", f(a), f(b)) for i, (a, b) in enumerate(raw, 1)]
    # 도면 = R(-90)·(스캔 − (3, 1)) → rot -90, t = R(-90)·(−3, −1) = (−1, 3)
    shifts = snap_shifts(scan, plan_box(), -90, 1, -1, 3)
    assert shifts == {"w2": pytest.approx(-0.04, abs=1e-6)}


def test_walls_far_from_any_plan_face_are_left_alone():
    scan = [wall("w1", (0.1, 0.1 + SNAP_M + 0.05), (5.1, 0.1 + SNAP_M + 0.05))]
    assert snap_shifts(scan, plan_box(), 0, 1, 0, 0) == {}


def test_plan_scale_turns_into_real_lengths():
    # 스캔이 2% 작게 잡혔다: 도면에 놓으려면 1.02배 → 고친 길이도 1.02배
    out = fit_lengths(rect(), {}, scale=1.02)
    assert out["w1"] == pytest.approx(5.1) and out["w2"] == pytest.approx(4.08)


# ---------- 문·창을 도면에 맞추기 ----------
from core.models import Opening  # noqa: E402
from recommender.planfit import fit_openings  # noqa: E402


def op(oid, kind, wall_id, offset, width, h=2.1, sill=0.0):
    return Opening(opening_id=oid, type=kind, wall_id=wall_id, offset_m=offset, width_m=width, height_m=h, sill_m=sill)


def scan_box():
    """안쪽 면 0.1~5.1 × 0.1~4.1 (도면 plan_box의 안쪽 면과 같은 자리)"""
    pts = [(0.1, 0.1), (5.1, 0.1), (5.1, 4.1), (0.1, 4.1)]
    return [wall(f"w{i + 1}", pts[i], pts[(i + 1) % 4]) for i in range(4)]


def test_scan_door_takes_the_plan_position_and_width():
    # 스캔: 아래 벽 문이 1.0 m에서 0.80 m 폭. 도면: 같은 벽 중심선 1.2 m(안쪽 면 기준 1.1 m)에서 0.90 m
    scan_ops = [op("d1", "door", "w1", 1.0, 0.80)]
    plan_ops = [op("pd", "door", "p0", 1.2, 0.90)]
    out, changed, added = fit_openings(scan_box(), scan_ops, plan_box(), plan_ops, (0, 1, 0, 0))
    d = out[0]
    assert changed == ["d1"] and added == []
    assert d.offset_m == pytest.approx(1.1, abs=1e-6) and d.width_m == pytest.approx(0.9)
    assert d.height_m == 2.1  # 높이는 스캔 그대로 (도면에 없다)


def test_window_does_not_match_a_door():
    scan_ops = [op("win1", "window", "w1", 1.0, 1.2, h=1.2, sill=0.9)]
    plan_ops = [op("pd", "door", "p0", 1.2, 0.90)]
    out, changed, added = fit_openings(scan_box(), scan_ops, plan_box(), plan_ops, (0, 1, 0, 0), add_missing=False)
    assert changed == [] and out[0] == scan_ops[0]


def test_plan_only_opening_is_added_on_the_scan_wall():
    # 스캔이 오른쪽 벽 창을 놓쳤다 → 도면 창을 그 벽에 단다 (도면 창 기본 높이 1.2, 창턱 0.9)
    plan_ops = [op("pw", "window", "p1", 1.0, 1.5, h=1.2, sill=0.9)]
    out, changed, added = fit_openings(scan_box(), [], plan_box(), plan_ops, (0, 1, 0, 0))
    assert len(added) == 1 and added[0].startswith("fp")
    w = out[0]
    assert w.wall_id == "w2" and w.type == "window" and w.sill_m == 0.9
    assert w.offset_m == pytest.approx(0.9, abs=1e-6) and w.width_m == pytest.approx(1.5)


def test_plan_opening_on_an_unscanned_wall_is_skipped():
    # 도면에는 있지만 스캔 밖(다른 방) 벽에 난 문은 달지 않는다
    far = [Wall(wall_id="p9", start=(9, 0), end=(9, 4), thickness_m=0.1, scanned=ScannedDims(length_m=4, height_m=2.4))]
    out, changed, added = fit_openings(scan_box(), [], plan_box() + far, [op("pd", "door", "p9", 1, 0.9)], (0, 1, 0, 0))
    assert out == [] and added == []


def test_add_missing_can_be_turned_off():
    plan_ops = [op("pw", "window", "p1", 1.0, 1.5, h=1.2, sill=0.9)]
    out, _, added = fit_openings(scan_box(), [], plan_box(), plan_ops, (0, 1, 0, 0), add_missing=False)
    assert out == [] and added == []


def test_far_away_scan_door_on_the_same_wall_is_a_different_door():
    # 같은 벽이라도 3 m 떨어진 스캔 문은 다른 문이다 → 도면 문은 새로 달고, 스캔 문은 그대로
    scan_ops = [op("d1", "door", "w1", 3.8, 0.9)]
    plan_ops = [op("pd", "door", "p0", 0.4, 0.9)]
    out, changed, added = fit_openings(scan_box(), scan_ops, plan_box(), plan_ops, (0, 1, 0, 0))
    assert changed == [] and len(added) == 1
    assert next(o for o in out if o.opening_id == "d1").offset_m == 3.8


def test_plan_door_is_not_added_on_top_of_a_scan_window():
    # 스캔이 베란다 문을 창으로 읽었는데 도면엔 문이 있으면, 그 자리에 문을 겹쳐 달지 않는다
    scan_ops = [op("win1", "window", "w1", 1.0, 1.2, h=1.2, sill=0.9)]
    plan_ops = [op("pd", "door", "p0", 1.2, 0.90)]
    out, changed, added = fit_openings(scan_box(), scan_ops, plan_box(), plan_ops, (0, 1, 0, 0))
    assert added == [] and out == scan_ops


def test_glass_door_opening_counts_as_a_window():
    # fit-rules.md: 베란다 유리문은 창과 같은 종류
    scan_ops = [op("o1", "opening", "w1", 1.0, 1.2)]
    plan_ops = [op("pw", "window", "p0", 1.2, 1.5, h=1.2, sill=0.9)]
    out, changed, added = fit_openings(scan_box(), scan_ops, plan_box(), plan_ops, (0, 1, 0, 0))
    assert changed == ["o1"] and added == []


def test_plan_structure_keeps_low_plan_walls_low_and_gives_the_rest_the_scanned_ceiling():
    """도면이 난간·허리벽으로 본 낮은 벽은 스캔과 합쳐도 낮은 벽이다 (벽 구조는 도면, 지예 2026-12-07). 천장까지 닿는 벽만 스캔 천장 높이"""
    from core.models import ScannedDims, Wall
    from recommender.planfit import plan_structure

    def wall(wid, a, b, h):
        return Wall(wall_id=wid, start=a, end=b, thickness_m=0.2, scanned=ScannedDims(length_m=math.dist(a, b), height_m=h))
    scan = [wall("w1", (0, 0), (4, 0), 2.3), wall("w2", (4, 0), (4, 3), 2.3), wall("w3", (4, 3), (0, 3), 1.2), wall("w4", (0, 3), (0, 0), 2.3)]
    plan = [wall("1", (0, 0), (4, 0), 2.4), wall("2", (4, 0), (4, 3), 2.4), wall("3", (4, 3), (0, 3), 1.2), wall("4", (0, 3), (0, 0), 2.4),
            wall("5", (2, 0), (2, 1.5), 0.9)]   # 난간 자리는 스캔도 낮게 쟀고, 허리벽 자리는 스캔에 벽이 없다
    walls, *_ = plan_structure(scan, [], plan, [], (0.0, 1.0, 0.0, 0.0), keep_size=True, height_m=2.3)
    assert {w.wall_id: w.scanned.height_m for w in walls} == {"f1": 2.3, "f2": 2.3, "f3": 1.2, "f4": 2.3, "f5": 0.9}


def test_low_plan_wall_where_the_scan_measured_a_full_wall_stands_to_the_ceiling():
    """도면이 낮게 본 벽이라도 스캔이 그 자리에서 천장까지 선 벽을 쟀으면 천장까지 세운다 (지예 2026-12-08, 거실·주방 사이 벽).
    스캔이 못 본 자리의 난간, 스캔 벽이 살짝 걸치기만 한 낮은 벽은 그대로"""
    from core.models import ScannedDims, Wall
    from recommender.planfit import plan_structure

    def wall(wid, a, b, h):
        return Wall(wall_id=wid, start=a, end=b, thickness_m=0.2, scanned=ScannedDims(length_m=math.dist(a, b), height_m=h))
    scan = [wall("w1", (0, 0), (4, 0), 2.3), wall("w2", (4, 0), (4, 3), 2.3), wall("w3", (4, 3), (0, 3), 2.3), wall("w4", (0, 3), (0, 0), 2.3),
            wall("w5", (2.1, 0), (2.1, 2.0), 2.3)]
    plan = [wall("1", (0, 0), (4, 0), 2.4), wall("2", (4, 0), (4, 3), 2.4), wall("3", (4, 3), (0, 3), 2.4), wall("4", (0, 3), (0, 0), 2.4),
            wall("5", (2, 0), (2, 1.5), 0.9), wall("6", (0, 5), (4, 5), 1.2), wall("7", (2, 1.8), (2, 3), 0.9)]
    walls, *_ = plan_structure(scan, [], plan, [], (0.0, 1.0, 0.0, 0.0), keep_size=True, height_m=2.3)
    assert {w.wall_id: w.scanned.height_m for w in walls}["f5"] == 2.3
    assert {w.wall_id: w.scanned.height_m for w in walls}["f6"] == 1.2
    assert {w.wall_id: w.scanned.height_m for w in walls}["f7"] == 0.9   # 1.2 m 가운데 0.2 m만 스캔 벽과 겹친다


def test_plan_structure_brings_plan_fixtures_with_their_backs_still_on_the_wall():
    """도면에서 읽은 욕실 설비·붙박이장은 도면 자리 그대로 놓는다. 도면이 돌아가 있어도 등은 같은 벽을 본다.
    스캔 바닥 안이어도 같은 종류 스캔 물건이 겹치지 않으면 놓는다 (도면 먼저, 지예 2026-12-08)"""
    from core.models import BBox, RoomObject, ScannedDims, Wall
    from recommender.planfit import plan_structure

    def wall(wid, a, b):
        return Wall(wall_id=wid, start=a, end=b, thickness_m=0.2, scanned=ScannedDims(length_m=math.dist(a, b), height_m=2.4))
    scan = [wall("w1", (0, 0), (4, 0)), wall("w2", (4, 0), (4, 3)), wall("w3", (4, 3), (0, 3)), wall("w4", (0, 3), (0, 0))]
    turn = lambda p: (-p[1], p[0])                      # 도면은 90° 돌아가 있다: 도면 = R(90°)·스캔
    plan = [wall(w.wall_id[1:], turn(w.start), turn(w.end)) for w in scan]
    box = BBox(w=0.4, h=0.78, d=0.7)
    toilet = RoomObject(object_id="fx1", category="toilet", bbox_m=box, position=(-2.6, 0.39, 2.0), yaw_rad=-math.pi / 2)  # 등이 도면 -x (3번 벽)
    sink = RoomObject(object_id="fx2", category="sink", bbox_m=box, position=(-0.5, 0.39, 0.5), yaw_rad=0.0)
    *_, objects = plan_structure(scan, [], plan, [], (90.0, 1.0, 0.0, 0.0), keep_size=True, height_m=2.4,
                                 plan_objects=[toilet, sink], scan_floors=[[(0, 0), (1, 0), (1, 3), (0, 3)]])
    t, s = objects                                       # 세면대 자리(스캔 0.5, 0.5)는 스캔 바닥 안이지만 스캔 세면대가 없어 남는다
    assert s.object_id == "ffx2" and (s.position[0], s.position[2]) == pytest.approx((0.5, 0.5), abs=1e-3)
    assert t.object_id == "ffx1" and t.category == "toilet" and t.bbox_m == box
    assert (t.position[0], t.position[2]) == pytest.approx((2.0, 2.6), abs=1e-3) and t.position[1] == 0.39
    back = (math.sin(t.yaw_rad), -math.cos(t.yaw_rad))  # 정면 (-sin yaw, cos yaw)의 반대
    assert back == pytest.approx((0.0, 1.0), abs=1e-3)   # 스캔 좌표에서 3번 벽(y = 3) 쪽


def _plan_objects_case():
    from core.models import ScannedDims, Wall

    def wall(wid, a, b):
        return Wall(wall_id=wid, start=a, end=b, thickness_m=0.2, scanned=ScannedDims(length_m=math.dist(a, b), height_m=2.4))
    scan = [wall("w1", (0, 0), (4, 0)), wall("w2", (4, 0), (4, 3)), wall("w3", (4, 3), (0, 3)), wall("w4", (0, 3), (0, 0))]
    plan = [wall(w.wall_id[1:], w.start, w.end) for w in scan]
    return scan, plan, [[(0, 0), (4, 0), (4, 3), (0, 3)]]


def test_plan_closet_just_inside_the_scanned_floor_stays_when_no_scan_object_overlaps_it():
    """스캔 바닥 가장자리가 붙박이장 위를 지나가도(가운데가 바닥 안) 겹치는 스캔 수납장이 없으면 도면 붙박이장은 남는다.
    스캔 자리 맞추기가 조금 달라져도 빠지지 않는다 (도면 먼저, 지예 2026-12-08)"""
    from core.models import BBox, RoomObject
    from recommender.planfit import plan_structure

    scan, plan, floors = _plan_objects_case()
    closet = RoomObject(object_id="cl1", category="storage", bbox_m=BBox(w=1.6, h=2.3, d=0.76), position=(3.9, 1.15, 1.5), yaw_rad=math.pi / 2)
    island = RoomObject(object_id="o1", category="storage", bbox_m=BBox(w=1.8, h=0.9, d=0.9), position=(1.0, 0.45, 1.5), yaw_rad=0.0)
    table = RoomObject(object_id="o2", category="table", bbox_m=BBox(w=1.0, h=0.7, d=1.0), position=(3.6, 0.35, 1.5), yaw_rad=0.0)
    *_, objects = plan_structure(scan, [], plan, [], (0.0, 1.0, 0.0, 0.0), keep_size=True, height_m=2.4,
                                 plan_objects=[closet], scan_floors=floors, scan_objects=[island, table])
    assert [o.object_id for o in objects] == ["fcl1"]   # 멀리 있는 스캔 수납장, 겹쳐도 종류가 다른 스캔 물건으로는 빠지지 않는다


def test_plan_fixture_overlapped_by_a_scan_object_of_the_same_kind_gives_way_to_the_scan_one():
    """스캔이 실제로 본 변기·수납장이 도면 것과 겹치면(작은 쪽 바닥 넓이의 30% 넘게) 스캔 것을 쓰고 도면 것은 놓지 않는다.
    살짝 걸친 것, 종류가 다른 것(스캔 세면대와 도면 변기)은 겹친 것으로 보지 않는다"""
    from core.models import BBox, RoomObject
    from recommender.planfit import plan_structure

    scan, plan, floors = _plan_objects_case()
    box = BBox(w=0.4, h=0.78, d=0.7)
    obj = lambda oid, cat, x, y, b=box: RoomObject(object_id=oid, category=cat, bbox_m=b, position=(x, 0.39, y), yaw_rad=0.0)
    plan_objs = [obj("fx1", "toilet", 1.0, 0.45), obj("fx2", "toilet", 3.0, 0.45), obj("fx3", "sink", 2.0, 2.5),
                 obj("cl1", "storage", 0.5, 2.6, BBox(w=1.0, h=2.3, d=0.6))]
    scan_objs = [obj("o1", "toilet", 1.1, 0.5),                      # fx1과 거의 같은 자리
                 obj("o2", "toilet", 3.35, 0.45),                    # fx2에 5 cm만 걸친다 (12%)
                 obj("o3", "toilet", 2.0, 2.5),                      # fx3(세면대)과 같은 자리지만 종류가 다르다
                 obj("o4", "cabinet", 0.6, 2.6, BBox(w=0.9, h=2.0, d=0.6))]  # cl1과 겹치는 스캔 장
    *_, objects = plan_structure(scan, [], plan, [], (0.0, 1.0, 0.0, 0.0), keep_size=True, height_m=2.4,
                                 plan_objects=plan_objs, scan_floors=floors, scan_objects=scan_objs)
    assert [o.object_id for o in objects] == ["ffx2", "ffx3"]


def test_plan_kitchen_run_inside_the_scanned_floor_is_left_to_the_scan():
    """도면 주방 줄(하부장·쿡탑·개수대)은 스캔이 본 곳(스캔 바닥 안)이면 놓지 않는다. 스캔한 주방은 섬 식탁으로 옮긴 쿡탑처럼
    도면과 자리가 달라 겹치지 않아도 스캔 것이 맞다. 스캔이 안 본 곳의 주방 줄은 그대로 놓는다"""
    from core.models import BBox, RoomObject
    from recommender.planfit import plan_structure

    scan, plan, _ = _plan_objects_case()
    obj = lambda oid, cat, x, y: RoomObject(object_id=oid, category=cat, bbox_m=BBox(w=0.8, h=0.9, d=0.6), position=(x, 0.45, y), yaw_rad=0.0)
    plan_objs = [obj("kc1a", "storage", 0.5, 0.4), obj("kt1a", "stove", 0.5, 0.4), obj("ks1a", "sink", 1.3, 0.4),
                 obj("kc2a", "storage", 3.5, 0.4)]
    island_stove = obj("o1", "stove", 1.0, 2.0)
    *_, objects = plan_structure(scan, [], plan, [], (0.0, 1.0, 0.0, 0.0), keep_size=True, height_m=2.4,
                                 plan_objects=plan_objs, scan_floors=[[(0, 0), (2, 0), (2, 3), (0, 3)]], scan_objects=[island_stove])
    assert [o.object_id for o in objects] == ["fkc2a"]


def test_wide_scan_opening_replaces_narrower_plan_door_on_same_wall():
    """도면에는 0.9m 방문이지만 실제 스캔 벽에는 2.4m 트인 통로(아치·가벽 철거 구간)가 뚫려 있으면 막지 않고 2.4m 트인 곳으로 둔다"""
    from core.models import Opening, ScannedDims, Wall
    from recommender.planfit import plan_structure

    def wall(wid, a, b):
        return Wall(wall_id=wid, start=a, end=b, thickness_m=0.15, scanned=ScannedDims(length_m=math.dist(a, b), height_m=2.4))

    scan_w = [wall("w1", (0, 0), (5, 0)), wall("w2", (5, 0), (5, 4)), wall("w3", (5, 4), (0, 4)), wall("w4", (0, 4), (0, 0))]
    plan_w = [wall("1", (0, 0), (5, 0)), wall("2", (5, 0), (5, 4)), wall("3", (5, 4), (0, 4)), wall("4", (0, 4), (0, 0))]
    scan_ops = [Opening(opening_id="op1", type="opening", wall_id="w1", offset_m=1.2, width_m=2.4, height_m=2.15, sill_m=0.0)]
    plan_ops = [Opening(opening_id="d1", type="door", wall_id="1", offset_m=1.9, width_m=0.9, height_m=2.1, sill_m=0.0)]
    _, openings, *_ = plan_structure(scan_w, scan_ops, plan_w, plan_ops, (0.0, 1.0, 0.0, 0.0), keep_size=True, height_m=2.4)
    [got] = [o for o in openings if o.wall_id == "f1"]
    assert got.type == "opening" and got.width_m == pytest.approx(2.4, abs=0.01)


def test_calibrate_scan_objects_snaps_cabinets_to_shifted_plan_wall_and_clears_wall_overlap():
    """스캔 수납장이 붙어 있던 벽이 도면에서 25cm 뒤에 있으면 도면 벽 안쪽 면에 깔끔하게 붙이고, 비스듬한 각도와 옆벽 침범도 바로잡는다"""
    from core.models import BBox, RoomObject, ScannedDims, Wall
    from recommender.planfit import calibrate_scan_objects

    def wall(wid, a, b, t=0.2):
        return Wall(wall_id=wid, start=a, end=b, thickness_m=t, scanned=ScannedDims(length_m=math.dist(a, b), height_m=2.4))

    # 스캔 벽은 y=0.25(장 앞면 오차)에 잡혔고, 실제 도면 벽 중심선은 y=0.0(두께 0.2 -> 안쪽 면 y=0.10), 오른쪽 도면 벽 중심선은 x=4.0(안쪽 면 x=3.90)
    scan_walls = [wall("w1", (0, 0.25), (4, 0.25), 0.0), wall("w2", (4, 0.25), (4, 3), 0.0)]
    plan_walls = [wall("f1", (0, 0.0), (4, 0.0), 0.2), wall("f2", (4, 0.0), (4, 3.0), 0.2),
                  wall("f3", (4, 3.0), (0, 3.0), 0.2), wall("f4", (0, 3.0), (0, 0.0), 0.2)]
    # 수납장: 스캔 벽(y=0.25)에 등(y - 0.3 = 0.27)을 대고 있었고 살짝 2° 틀어져 있으며, 오른쪽 끝(x + 0.6 = 3.96)이 오른쪽 벽 안쪽 면(3.90)을 침범
    cab = RoomObject(object_id="o1", category="storage", bbox_m=BBox(w=1.2, h=0.9, d=0.6),
                     position=(3.36, 0.45, 0.57), yaw_rad=math.radians(2.0))
    [out] = calibrate_scan_objects([cab], scan_walls, plan_walls)
    assert out.yaw_rad == pytest.approx(0.0, abs=1e-3)
    # 등(z - 0.3)이 도면 위벽 안쪽 면(y=0.10)에서 1~3cm 안에 붙는다
    assert 0.10 <= out.position[2] - 0.3 <= 0.13
    # 오른쪽 끝(x + 0.6)이 오른쪽 도면 벽 안쪽 면(x=3.90)을 침범하지 않는다
    assert out.position[0] + 0.6 <= 3.901


def _box_walls(prefix, x0, y0, x1, y1, h=2.4):
    from core.models import ScannedDims, Wall
    pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    return [Wall(wall_id=f"{prefix}{i + 1}", start=pts[i], end=pts[(i + 1) % 4], thickness_m=0.2,
                 scanned=ScannedDims(length_m=math.dist(pts[i], pts[(i + 1) % 4]), height_m=h)) for i in range(4)]


def test_scan_door_opens_a_plan_window_that_has_a_sill():
    """도면은 창턱 있는 창으로 봤는데 스캔에서는 드나드는 문인 자리: 스캔에서 뚫린 곳은 막지 않는다 (지예 2026-12-07).
    자리·폭은 도면 창 그대로 두고, 문 종류·높이·창턱 0은 스캔 문에서 가져온다"""
    from recommender.planfit import plan_structure

    scan, plan = _box_walls("w", 0, 0, 6, 4), _box_walls("", 0, 0, 6, 4)
    plan_ops = [op("win2", "window", "1", 3.7, 1.0, h=1.2, sill=0.9)]
    scan_ops = [op("d1", "door", "w1", 3.8, 0.9, h=2.2)]
    _, openings, added, kept, *_ = plan_structure(scan, scan_ops, plan, plan_ops, (0.0, 1.0, 0.0, 0.0), keep_size=True, height_m=2.4)
    [d1] = openings
    assert (d1.opening_id, d1.type, d1.wall_id, d1.offset_m, d1.width_m, d1.sill_m, d1.height_m) == ("d1", "door", "f1", 3.7, 1.0, 0.0, 2.2)
    assert "d1" in kept and "fwin2" not in added


def test_scan_door_replaces_the_plan_glass_door_it_overlaps_at_its_own_place():
    """도면은 바닥까지 내려오는 큰 창(유리문) 2.0 m인데 스캔은 그 자리에 양개문 1.35 m를 본 벽 (우리 집 주방·발코니 사이).
    스캔 문이 제 자리·제 폭으로 그 창을 대신한다. 옆의 창턱 있는 작은 창은 스캔 문이 겹칠 때만 문이 된다"""
    from recommender.planfit import plan_structure

    scan, plan = _box_walls("w", 0, 0, 6, 4), _box_walls("", 0, 0, 6, 4)
    plan_ops = [op("win1", "window", "1", 0.5, 2.0, h=2.1, sill=0.0), op("win2", "window", "1", 3.7, 1.0, h=1.2, sill=0.9)]
    d2 = op("d2", "door", "w1", 1.0, 1.35, h=2.2).model_copy(update={"hinge": "both"})
    run = lambda ops: plan_structure(scan, ops, plan, plan_ops, (0.0, 1.0, 0.0, 0.0), keep_size=True, height_m=2.4)
    _, openings, added, kept, *_ = run([d2, op("d1", "door", "w1", 3.8, 0.9, h=2.2)])
    by = {o.opening_id: o for o in openings}
    assert set(by) == {"d2", "d1"}
    assert (by["d2"].type, by["d2"].wall_id, by["d2"].offset_m, by["d2"].width_m, by["d2"].hinge) == ("door", "f1", 1.0, 1.35, "both")
    assert (by["d1"].type, by["d1"].offset_m, by["d1"].width_m) == ("door", 3.7, 1.0)
    assert {"d1", "d2"} <= set(kept) and not {"fwin1", "fwin2"} & set(added)
    # 작은 창 자리에 스캔 문이 없으면 그 창은 창으로 남는다
    _, openings, *_ = run([d2])
    assert {o.opening_id: o.type for o in openings} == {"d2": "door", "fwin2": "window"}


def test_scan_door_takes_the_plan_window_it_overlaps_most_not_the_first_one():
    """스캔 문이 도면 창 둘에 걸치면 더 많이 겹친 창 하나만 문이 된다 (먼저 나온 창이 아니다)"""
    from recommender.planfit import plan_structure

    scan, plan = _box_walls("w", 0, 0, 6, 4), _box_walls("", 0, 0, 6, 4)
    plan_ops = [op("win1", "window", "1", 0.5, 1.0, h=1.2, sill=0.9), op("win2", "window", "1", 1.6, 1.0, h=1.2, sill=0.9)]
    scan_ops = [op("d1", "door", "w1", 1.0, 1.4, h=2.2)]   # win1과 0.5 m, win2와 0.8 m 겹친다
    _, openings, *_ = plan_structure(scan, scan_ops, plan, plan_ops, (0.0, 1.0, 0.0, 0.0), keep_size=True, height_m=2.4)
    assert {o.opening_id: (o.type, o.offset_m) for o in openings} == {"fwin1": ("window", 0.5), "d1": ("door", 1.6)}


def test_scan_only_window_is_hung_only_on_a_plan_wall_that_faces_outside():
    """도면에 없는 스캔 창은 집 밖(바깥·발코니)을 보는 도면 벽에만 단다. 그런 벽이 닿는 곳에 없으면 달지 않는다 (도면 먼저, 지예 2026-12-07).
    방과 방 사이 벽에 창이 생기지 않는다. 스캔 문·트인 곳은 그대로 안쪽 벽을 연다 (스캔에서 뚫린 곳은 막지 않는다)"""
    from recommender.planfit import plan_structure

    scan = _box_walls("w", 0, 0, 3, 4)                                      # w2: (3,0)→(3,4), w4: (0,4)→(0,0)
    plan = _box_walls("", 0, 0, 6, 4) + [wall("5", (3, 0), (3, 4))]          # 5: 거실과 침실 사이 벽
    outside = {"1", "2", "3", "4"}
    run = lambda ops, **kw: plan_structure(scan, ops, plan, [], (0.0, 1.0, 0.0, 0.0), keep_size=True, height_m=2.4, **kw)[1]
    ops = [op("win2", "window", "w2", 1.0, 1.85, h=1.3, sill=0.77), op("win1", "window", "w4", 1.0, 1.5, h=1.2, sill=0.9)]
    assert [(o.opening_id, o.wall_id) for o in run(ops, outside_walls=outside)] == [("win1", "f4")]
    inner = [op("d1", "door", "w2", 0.5, 0.9), op("op1", "opening", "w2", 2.0, 1.5)]
    assert [(o.opening_id, o.wall_id) for o in run(inner, outside_walls=outside)] == [("d1", "f5"), ("op1", "f5")]
    assert [o.opening_id for o in run(ops)] == ["win2", "win1"]              # 집 밖을 보는 벽을 모르면 예전대로


def test_scan_window_on_a_wall_the_plan_draws_further_out_moves_to_that_plan_wall():
    """실제 방이 도면보다 짧아 스캔 벽이 도면 바깥벽보다 안쪽에 있을 때: 벽은 도면 자리 그대로, 스캔 창은 그쪽 도면 바깥벽에 단다.
    스캔에서 뚫려 있던 창이 막힌 벽이 되지 않는다. 문은 멀리 옮기지 않는다"""
    from recommender.planfit import plan_structure

    scan, plan = _box_walls("w", 0, 0, 6, 4), _box_walls("", 0, 0, 6, 5.8)   # 도면 방이 y쪽으로 1.8 m 더 길다
    scan_ops = [op("win1", "window", "w3", 0.5, 4.9, h=2.2), ]             # w3: (6,4)→(0,4)
    floor = [(0, 0), (6, 0), (6, 4), (0, 4)]
    _, openings, _, kept, *_ = plan_structure(scan, scan_ops, plan, [], (0.0, 1.0, 0.0, 0.0), keep_size=True, height_m=2.4,
                                              scan_floors=[floor])
    [w] = openings
    assert (w.opening_id, w.type, w.wall_id, w.width_m) == ("win1", "window", "f3", 4.9) and w.offset_m == pytest.approx(0.5, abs=1e-3)
    assert kept == ["win1"]
    door = [op("d9", "door", "w3", 2.0, 0.9)]
    _, openings, *_ = plan_structure(scan, door, plan, [], (0.0, 1.0, 0.0, 0.0), keep_size=True, height_m=2.4, scan_floors=[floor])
    assert openings == []


def test_plan_structure_carries_the_sliding_door_over_from_the_plan():
    """도면이 미닫이로 읽은 문은 스캔과 합쳐도 미닫이다: 스캔 문과 짝지어진 것도, 도면에만 있는 것도 (지예 2026-12-08)"""
    from recommender.planfit import plan_structure

    scan, plan = _box_walls("w", 0, 0, 6, 4), _box_walls("", 0, 0, 6, 4)
    slide = lambda oid, wall, off: op(oid, "door", wall, off, 1.05).model_copy(update={"operation": "sliding"})
    plan_ops = [slide("d5", "1", 1.0), slide("d14", "3", 2.0), op("d1", "door", "2", 1.0, 0.9).model_copy(update={"hinge": "end", "swing": "left"})]
    _, openings, *_ = plan_structure(scan, [op("d7", "door", "w1", 1.0, 1.0, h=2.2)], plan, plan_ops, (0.0, 1.0, 0.0, 0.0), keep_size=True, height_m=2.4)
    by = {o.opening_id: o for o in openings}
    assert (by["d7"].operation, by["d7"].hinge) == ("sliding", None)      # 스캔 문과 짝지어진 도면 미닫이
    assert (by["fd14"].operation, by["fd14"].hinge) == ("sliding", None)  # 도면에만 있는 미닫이
    assert (by["fd1"].operation, by["fd1"].hinge, by["fd1"].swing) == ("swing", "end", "left")



def _kitchen_case():
    """우리 집 주방: 스캔이 잰 벽 면 y = 0.484, 도면 벽 안쪽 면은 239 mm 더 안쪽(y = 0.723)"""
    from core.models import ScannedDims, Wall

    def wall(wid, a, b, t):
        return Wall(wall_id=wid, start=a, end=b, thickness_m=t, scanned=ScannedDims(length_m=math.dist(a, b), height_m=2.3133))

    return [wall("w3", (0.0, 0.484), (4.712, 0.484), 0.16)], [wall("f1", (0.0, 0.623), (4.712, 0.623), 0.2)]


def test_measured_cabinet_flush_on_the_scanned_wall_moves_flush_onto_the_plan_wall():
    """깊이를 잰 장(0.554)이 스캔 벽 면에 등을 대고 있었으면, 도면 벽 면이 239 mm 안쪽이어도 묻히지 않고 그 면에 닿게 옮긴다. 크기는 그대로"""
    from core.models import BBox, RoomObject
    from recommender.planfit import calibrate_scan_objects

    scan_walls, plan_walls = _kitchen_case()
    cab = RoomObject(object_id="o2", category="storage", bbox_m=BBox(w=0.535, h=0.827, d=0.554), position=(1.74, 0.41, 0.761), yaw_rad=0.0)
    [out] = calibrate_scan_objects([cab], scan_walls, plan_walls)
    assert out.position[2] - 0.277 == pytest.approx(0.723, abs=0.001)
    assert out.position[0] == pytest.approx(1.74, abs=0.001) and out.bbox_m == cab.bbox_m


@pytest.mark.parametrize("plan_face", [0.723, 0.3])
def test_cabinet_deepened_to_the_scanned_wall_keeps_its_front_on_the_plan_wall(plan_face):
    """스캔이 깊이를 못 재 벽까지 늘린 키큰장(스캔 깊이 0.6, 앞면 y = 1.725): 도면 벽 면이 스캔보다 안쪽(0.723)이든 바깥(0.3)이든
    앞면은 그 자리, 등만 도면 벽 면에 닿는다. 통째로 옮기지 않는다"""
    from core.models import BBox, RoomObject
    from recommender.planfit import calibrate_scan_objects

    scan_walls, plan_walls = _kitchen_case()
    plan_walls = [plan_walls[0].model_copy(update={"start": (0.0, plan_face - 0.1), "end": (4.712, plan_face - 0.1)})]
    cab = RoomObject(object_id="o8", category="storage", bbox_m=BBox(w=1.543, h=2.312, d=1.241), position=(1.74, 1.156, 1.1045),
                     yaw_rad=0.0, scan_depth_m=0.6)
    [out] = calibrate_scan_objects([cab], scan_walls, plan_walls)
    assert out.position[2] + out.bbox_m.d / 2 == pytest.approx(1.725, abs=0.001)   # 앞면
    assert out.position[2] - out.bbox_m.d / 2 == pytest.approx(plan_face, abs=0.001)  # 등
    assert (out.bbox_m.w, out.bbox_m.h, out.scan_depth_m) == (1.543, 2.312, 0.6)


@pytest.mark.parametrize("gap", [0.152, 0.0])
def test_cabinet_standing_by_a_scanned_wall_moves_with_it_when_the_plan_wall_is_further_out(gap):
    """우리 집 거실 장 o3(1.2925 × 2.0017 × 0.7058)는 스캔 벽 면에서 152 mm 떨어져 서 있고, 도면 벽 안쪽 면은 그 벽보다 460 mm 바깥이다.
    벽이 옮겨 간 만큼(460 mm) 장도 같이 간다: 벽과의 틈 152 mm와 크기는 스캔 그대로. 전에는 장 등에서 도면 벽까지(612 mm)로 따져 빠졌다"""
    from core.models import BBox, RoomObject
    from recommender.planfit import calibrate_scan_objects

    scan_walls, plan_walls = _kitchen_case()   # 스캔 벽 면 y = 0.484
    plan_walls = [plan_walls[0].model_copy(update={"start": (0.0, 0.484 - 0.46 - 0.1), "end": (4.712, 0.484 - 0.46 - 0.1)})]  # 안쪽 면 y = 0.024
    back = 0.484 + gap
    cab = RoomObject(object_id="o3", category="storage", bbox_m=BBox(w=1.2925, h=2.0017, d=0.7058), position=(1.74, 1.0, back + 0.3529), yaw_rad=0.0)
    [out] = calibrate_scan_objects([cab], scan_walls, plan_walls)
    assert out.position[2] - 0.3529 == pytest.approx(0.024 + gap, abs=0.001)
    assert out.bbox_m == cab.bbox_m and out.position[0] == pytest.approx(1.74, abs=0.001)


def test_cabinet_by_a_scanned_wall_stays_when_the_plan_wall_is_too_far_to_be_the_same_wall():
    """도면 벽 면이 스캔 벽보다 0.6 m 넘게 떨어져 있으면 같은 벽이 아니다: 장을 끌고 가지 않는다"""
    from core.models import BBox, RoomObject
    from recommender.planfit import calibrate_scan_objects

    scan_walls, plan_walls = _kitchen_case()
    plan_walls = [plan_walls[0].model_copy(update={"start": (0.0, 0.484 - 0.7 - 0.1), "end": (4.712, 0.484 - 0.7 - 0.1)})]
    cab = RoomObject(object_id="o3", category="storage", bbox_m=BBox(w=1.2925, h=2.0017, d=0.7058), position=(1.74, 1.0, 0.484 + 0.152 + 0.3529), yaw_rad=0.0)
    assert calibrate_scan_objects([cab], scan_walls, plan_walls) == [cab]
