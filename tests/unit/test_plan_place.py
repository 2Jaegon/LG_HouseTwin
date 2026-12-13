"""스캔한 부분이 도면의 어디인지 찾는 계산 (docs/specs/fit-rules.md '도면에 겹쳐 맞추기')."""
import math

import pytest

from core.models import Room, ScannedDims, Wall
from worker.plan_place import Place, place


def W(wid, a, b, t=None):
    return Wall(wall_id=wid, start=a, end=b, thickness_m=t, scanned=ScannedDims(length_m=math.dist(a, b), height_m=2.4))


def plan_home(k=1.0):
    """9 × 6 m 집(바깥벽 중심선, 두께 0.2). x=4 칸막이(0.1)로 왼쪽 방 A, 오른쪽은 y=3 칸막이로 B(위)·C(아래).
    A 안에는 붙박이장 벽 (0, 2) → (1.2, 2)이 있어 A는 위아래가 다르다. k: 도면 축척을 잘못 읽은 배율"""
    s = lambda p: (p[0] * k, p[1] * k)
    walls = [((0, 0), (9, 0), 0.2), ((9, 0), (9, 6), 0.2), ((9, 6), (0, 6), 0.2), ((0, 6), (0, 0), 0.2),
             ((4, 0), (4, 6), 0.1), ((4, 3), (9, 3), 0.1), ((0, 2), (1.2, 2), 0.1)]
    return Room(source="floorplan_image", walls=[W(f"w{i}", s(a), s(b), t * k) for i, (a, b, t) in enumerate(walls, 1)])


def room_a():
    """A 방을 안쪽 면으로 스캔한 벽 (도면 좌표 그대로). 붙박이장 벽은 아래쪽 면만 잡혔다"""
    pts = [(0.1, 0.1), (3.95, 0.1), (3.95, 5.9), (0.1, 5.9)]
    walls = [W(f"s{i}", pts[i], pts[(i + 1) % 4]) for i in range(4)]
    walls.append(W("s5", (0.1, 2.05), (1.2, 2.05)))
    return walls


def moved(walls, deg, t):
    """도면 좌표의 벽을 스캔 앱 좌표로 옮긴다 (돌리고 옮기기)"""
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    f = lambda p: (round(c * p[0] - s * p[1] + t[0], 4), round(s * p[0] + c * p[1] + t[1], 4))
    return [W(w.wall_id, f(w.start), f(w.end)) for w in walls]


def apply(pl: Place, p):
    c, s = math.cos(math.radians(pl.rot_deg)), math.sin(math.radians(pl.rot_deg))
    return (pl.scale * (c * p[0] - s * p[1]) + pl.tx, pl.scale * (s * p[0] + c * p[1]) + pl.ty)


def off(pl, scan, truth):
    return max(math.dist(apply(pl, q), p) for w, tw in zip(scan, truth) for q, p in ((w.start, tw.start), (w.end, tw.end)))


@pytest.mark.parametrize("deg", [0, 90, 180, 270, 33])
def test_finds_the_scanned_room_in_the_whole_plan(deg):
    truth = room_a()
    scan = moved(truth, deg, (7.3, -2.1))
    pl = place(scan, plan_home(), free_scale=False)
    assert pl.found
    assert off(pl, scan, truth) < 0.03
    assert pl.scale == pytest.approx(1.0, abs=0.01)


def test_plan_read_at_the_wrong_scale_gets_the_scale_from_the_scan():
    # 치수가 없어 방문 폭으로 어림한 도면이 15% 크게 읽혔다 → 스캔을 1.15배 해야 도면에 겹친다
    truth = room_a()
    scan = moved(truth, 90, (2, 2))
    pl = place(scan, plan_home(1.15), free_scale=True)
    assert pl.found and pl.scale == pytest.approx(1.15, abs=0.02)
    assert off(pl, scan, [W(w.wall_id, (w.start[0] * 1.15, w.start[1] * 1.15), (w.end[0] * 1.15, w.end[1] * 1.15)) for w in truth]) < 0.05


def test_scan_that_is_not_in_the_plan_is_not_found():
    scan = [W("s1", (0, 0), (2.3, 0)), W("s2", (2.3, 0), (2.3, 1.1)), W("s3", (2.3, 1.1), (0.7, 2.9)),
            W("s4", (0.7, 2.9), (0, 2.9)), W("s5", (0, 2.9), (0, 0))]
    pl = place(scan, plan_home(), free_scale=False)
    assert not pl.found


def test_place_round_trips_as_a_dict():
    pl = place(moved(room_a(), 90, (1, 1)), plan_home(), free_scale=False)
    assert Place(**pl.as_dict()) == pl


def test_does_not_stretch_onto_the_far_face_of_a_thin_wall():
    # 스캔이 2 cm 짧게 잡힌 A 방: 칸막이(두께 0.1) 이쪽 면 3.95에 붙어야지, 건너편 면 4.05까지 늘이면 안 된다
    pts = [(0.1, 0.1), (3.93, 0.1), (3.93, 5.9), (0.1, 5.9)]
    truth = [W(f"s{i}", pts[i], pts[(i + 1) % 4]) for i in range(4)] + [W("s5", (0.1, 2.05), (1.2, 2.05))]
    scan = moved(truth, 90, (3, 3))
    pl = place(scan, plan_home(), free_scale=False)
    right = apply(pl, scan[1].start)[0]
    assert pl.found and abs(pl.scale - 1) < 0.01
    assert right < 4.0, right


def test_doors_break_the_tie_of_a_plain_rectangle_room():
    # 네모난 방은 180° 돌려도 벽이 똑같이 겹친다 → 문이 도면 문과 겹치는 쪽을 고른다
    from core.models import Opening
    pts = [(0.1, 0.1), (3.95, 0.1), (3.95, 5.9), (0.1, 5.9)]
    truth = [W(f"s{i}", pts[i], pts[(i + 1) % 4]) for i in range(4)]
    plan = plan_home()
    plan.walls.pop()  # 붙박이장 벽을 빼서 A 방을 위아래 같은 네모로
    # 도면: A 방 아래 바깥벽(w1, (0,0)→(9,0))에 문 x 1.0~1.9
    plan = plan.model_copy(update={"openings": [Opening(opening_id="d1", type="door", wall_id="w1", offset_m=1.0, width_m=0.9, height_m=2.1)]})
    scan_door = [Opening(opening_id="d1", type="door", wall_id="s0", offset_m=0.9, width_m=0.9, height_m=2.1)]
    for deg in (0, 180):
        scan = moved(truth, deg, (5, 5))
        pl = place(scan, plan, free_scale=False, scan_openings=scan_door)
        assert off(pl, scan, truth) < 0.03, deg


@pytest.mark.parametrize("gap", [0.2, 0.3, 0.5])
def test_finds_the_room_even_when_one_wall_differs_from_the_plan(gap):
    # 도면과 스캔이 다를 때 (지예, 2026-12-03): 오른쪽 벽이 도면보다 gap만큼 안쪽이어도 자리는 찾는다.
    # 다른 벽은 plandiff가 맞추고 알린다.
    truth = room_a()
    truth[1] = W("s1", (3.95 - gap, 0.1), (3.95 - gap, 5.9))
    truth[0] = W("s0", (0.1, 0.1), (3.95 - gap, 0.1))
    truth[2] = W("s2", (3.95 - gap, 5.9), (0.1, 5.9))
    scan = moved(truth, 90, (7.3, -2.1))
    pl = place(scan, plan_home(), free_scale=False)
    assert pl.found and pl.fit < 0.8
    good = [w for w in range(len(scan)) if w != 1]
    assert off(pl, [scan[i] for i in good], [truth[i] for i in good]) < 0.05
    assert pl.scale == pytest.approx(1.0, abs=0.01)


def _home_with_names():
    """11 × 14 m 집. 왼쪽 6 m 줄: 위 2 m 발코니, 그 아래 주방·거실이 벽 없이 이어진다.
    주방 조리대를 벽으로 잘못 읽었다 (5, 3) → (5, 6). 오른쪽 5 m 줄은 침실 셋"""
    from core.models import RoomLabel
    ws = [((0, 0), (11, 0), .2), ((11, 0), (11, 14), .2), ((11, 14), (0, 14), .2), ((0, 14), (0, 0), .2),
          ((0, 2), (6, 2), .1), ((6, 0), (6, 14), .1), ((6, 5), (11, 5), .1), ((6, 9.5), (11, 9.5), .1), ((5, 3), (5, 6), .1)]
    names = [("발코니", (3, 1)), ("주방 및 식당", (3, 4)), ("거실", (3, 10)), ("침실", (8.5, 2.5)), ("침실", (8.5, 7.2)), ("침실", (8.5, 11.7))]
    return Room(source="floorplan_image", walls=[W(f"w{i}", a, b, t) for i, (a, b, t) in enumerate(ws, 1)],
                labels=[RoomLabel(text=n, at=p) for n, p in names])


def test_scanned_room_names_pick_the_right_spot_when_the_walls_alone_point_elsewhere():
    # 집도면 + 전집 스캔 (지예, 2026-12-04): 스캔은 주방·거실만, 실제 집은 주방과 거실 사이에 벽이 있다.
    # 도면은 그 벽이 없고 조리대를 벽으로 읽어서, 벽만 보면 위아래를 뒤집은 자리가 더 잘 맞는다.
    # 스캔 구역 이름(주방·거실)이 도면 같은 이름 자리에 떨어지는 쪽을 고른다.
    from core.models import RoomLabel
    truth = [W("s1", (0.1, 2.05), (0.1, 13.9)), W("s2", (0.1, 13.9), (5.95, 13.9)), W("s3", (5.95, 13.9), (5.95, 2.05)),
             W("s4", (5.95, 2.05), (0.1, 2.05)), W("s5", (0.1, 6.5), (5.95, 6.5))]
    c, s = math.cos(math.radians(77)), math.sin(math.radians(77))
    to_scan = lambda p: (c * p[0] - s * p[1] + 3, s * p[0] + c * p[1] - 4)
    scan = moved(truth, 77, (3, -4))
    labels = [RoomLabel(text="주방", at=to_scan((3, 4))), RoomLabel(text="거실", at=to_scan((3, 9)))]
    pl = place(scan, _home_with_names(), free_scale=False, scan_labels=labels)
    assert pl.found
    good = [0, 1, 2, 3]  # 도면에도 있는 벽: 왼쪽, 아래, 오른쪽, 위
    assert off(pl, [scan[i] for i in good], [truth[i] for i in good]) < 0.05
    assert pl.scale == pytest.approx(1.0, abs=0.01)


def test_names_in_the_wrong_rooms_do_not_count_as_found():
    # 벽이 그럭저럭 겹쳐도 스캔 구역 이름이 도면의 다른 이름 칸에만 떨어지면 자동으로 놓지 않는다 (사람이 놓는다)
    from core.models import RoomLabel
    truth = room_a()
    scan = moved(truth, 90, (7.3, -2.1))
    at = (-3 + 7.3, 2 - 2.1)  # 방 A 가운데쯤 (2, 3)을 90° 돌려 옮긴 자리
    plan = plan_home().model_copy(update={"labels": [RoomLabel(text="침실", at=(2, 3)), RoomLabel(text="욕실", at=(6.5, 1.5))]})
    assert not place(scan, plan, free_scale=False, scan_labels=[RoomLabel(text="욕실", at=at)]).found
    assert place(scan, plan, free_scale=False, scan_labels=[RoomLabel(text="침실", at=at)]).found


def _scanned(walls, floors=None):
    return Room(source="ugscan_roomplan_usdz", walls=walls, floors=floors, floor=floors[0] if floors else None)


def test_scan_faces_move_each_wall_onto_its_room_side_surface():
    """room.json 벽선은 두께 가운데 줄. 도면에 견줄 때는 스캔이 잰 방 쪽 면(가운데 줄에서 두께 반)으로 옮긴다"""
    from worker.plan_place import scan_faces
    t = 0.16
    walls = [W("a", (-0.08, -0.08), (4.08, -0.08), t), W("b", (4.08, -0.08), (4.08, 3.08), t),
             W("c", (4.08, 3.08), (-0.08, 3.08), t), W("d", (-0.08, 3.08), (-0.08, -0.08), t),
             W("p", (2.0, -0.08), (2.0, 3.08), 0.1)]  # 스캔한 두 방 사이 칸막이: 양쪽 다 방이라 그대로
    floor = [(0.0, 0.0), (4.0, 0.0), (4.0, 3.0), (0.0, 3.0)]
    got = {w.wall_id: w for w in scan_faces(_scanned(walls, [floor])).walls}
    assert got["a"].start == pytest.approx((-0.08, 0.0)) and got["a"].end == pytest.approx((4.08, 0.0))
    assert got["b"].start == pytest.approx((4.0, -0.08)) and got["b"].end == pytest.approx((4.0, 3.08))
    assert got["c"].start[1] == pytest.approx(3.0) and got["d"].start[0] == pytest.approx(0.0)
    assert got["p"].start == (2.0, -0.08) and got["p"].end == (2.0, 3.08)
    assert [w.thickness_m for w in got.values()] == [t, t, t, t, 0.1]


def test_scan_faces_without_a_scanned_floor_use_the_wall_outline():
    from worker.plan_place import scan_faces
    walls = [W("a", (0, 0), (5, 0), 0.1), W("b", (5, 0), (5, 3), 0.1), W("c", (5, 3), (0, 3), 0.1), W("d", (0, 3), (0, 0), 0.1)]
    got = {w.wall_id: w for w in scan_faces(_scanned(walls)).walls}
    assert got["a"].start == pytest.approx((0, 0.05)) and got["c"].start == pytest.approx((5, 2.95))
    assert got["b"].start == pytest.approx((4.95, 0)) and got["d"].start == pytest.approx((0.05, 3))


def test_scan_faces_follow_the_side_the_scan_measured_when_both_sides_are_floor():
    """칸막이·복도 벽처럼 양쪽 다 스캔 바닥이면 바닥으로는 못 정한다: 스캔이 잰 쪽(face_side)으로 옮긴다"""
    from worker.plan_place import scan_faces
    walls = [W("a", (-0.08, -0.08), (4.08, -0.08), 0.16), W("b", (4.08, -0.08), (4.08, 3.08), 0.16),
             W("c", (4.08, 3.08), (-0.08, 3.08), 0.16), W("d", (-0.08, 3.08), (-0.08, -0.08), 0.16),
             W("p", (2.0, -0.08), (2.0, 3.08), 0.16).model_copy(update={"face_side": -1}),
             W("q", (4.08, -0.08), (-0.08, -0.08), 0.16).model_copy(update={"face_side": 1})]  # 잰 면이 바깥이라고 하면 그 말을 따른다
    got = {w.wall_id: w for w in scan_faces(_scanned(walls, [[(0, 0), (4, 0), (4, 3), (0, 3)]])).walls}
    assert got["p"].start == pytest.approx((2.08, -0.08))   # 왼쪽 법선 (-1, 0)의 반대쪽 = +x
    assert got["q"].start == pytest.approx((4.08, -0.16))
