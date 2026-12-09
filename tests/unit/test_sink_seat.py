"""하부장 안에 묻힌 얕은 개수대를 싱크대 칸으로 (worker/sink_seat.py).

지예(2026-12-09): 도면으로 만든 집은 싱크대가 하부장 안에 묻혀 수전만 보였다. 스캔(RoomPlan)도 섬 하부장 안에
얕은 개수대 상자(0.27 m)를 따로 준다. 3D 싱크대 모델은 하부장·상판·개수대·수전을 다 그리니, 개수대가 든 하부장 자리를
싱크대 칸으로 바꾸고 남은 하부장은 양옆·뒤 조각으로 둔다. 이미 만든 집은 불러올 때 고친다.
"""
import math

from core.models import BBox, Room, RoomObject
from worker.orient import front_of
from worker.sink_seat import seat_sinks


def obj(oid, cat, w, h, d, x, y, z, yaw=0.0):
    return RoomObject(object_id=oid, category=cat, bbox_m=BBox(w=w, h=h, d=d), position=(x, y, z), yaw_rad=yaw)


def room(*objects):
    return Room(source="test", walls=[], openings=[], objects=list(objects))


def footprint(o):
    """바닥에서 본 네 꼭짓점"""
    u = (math.cos(o.yaw_rad), math.sin(o.yaw_rad))
    v = front_of(o.yaw_rad)
    x, _, z = o.position
    return [(x + u[0] * a * o.bbox_m.w / 2 + v[0] * b * o.bbox_m.d / 2, z + u[1] * a * o.bbox_m.w / 2 + v[1] * b * o.bbox_m.d / 2)
            for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


def area(objs):
    return sum(o.bbox_m.w * o.bbox_m.d for o in objs)


def overlap(a, b):
    """두 돌린 직사각형이 겹치는가 (분리축)"""
    pa, pb = footprint(a), footprint(b)
    for poly in (pa, pb):
        for i in range(4):
            (x0, y0), (x1, y1) = poly[i], poly[(i + 1) % 4]
            n = (y0 - y1, x1 - x0)
            sa = [n[0] * x + n[1] * y for x, y in pa]
            sb = [n[0] * x + n[1] * y for x, y in pb]
            if min(max(sa), max(sb)) - max(min(sa), min(sb)) <= 1e-6:
                return False
    return True


def test_scan_island_sink_becomes_a_sink_unit_and_the_rest_stays_storage():
    """우리 집 스캔(p_006): 섬 하부장 2.97 × 1.25 m 앞쪽에 개수대 0.51 × 0.43 m"""
    island = obj("o9", "storage", 2.9671, 0.9078, 1.25, 3.8283, 0.4539, -3.5094, 0.001)
    sink = obj("o11", "sink", 0.5099, 0.2676, 0.4305, 4.7322, 0.774, -3.242, 0.001)
    out = seat_sinks(room(island, sink)).objects
    s = next(o for o in out if o.category == "sink")
    assert s.object_id == "o11"
    assert abs(s.bbox_m.h - 0.9078) < 1e-6 and abs(s.position[1] - 0.4539) < 1e-6   # 바닥에서 상판까지
    assert math.dist((s.position[0], s.position[2]), (4.7322, -3.242)) < 0.35       # 스캔 개수대 근처
    assert front_of(s.yaw_rad)[1] > 0.99                                            # 개수대 쪽(+z)을 본다
    assert 0.8 - 1e-6 <= s.bbox_m.w <= 1.0 and s.bbox_m.d < 0.8                     # 섬 전체가 아니라 한 칸
    rest = [o for o in out if o.category == "storage"]
    assert rest and all(o.bbox_m.h == island.bbox_m.h for o in rest)
    assert abs(area(rest) + s.bbox_m.w * s.bbox_m.d - 2.9671 * 1.25) < 1e-3          # 섬 바닥을 빈틈없이 나눈다
    parts = rest + [s]
    assert not any(overlap(a, b) for i, a in enumerate(parts) for b in parts[i + 1:])
    assert len({o.object_id for o in out}) == len(out)


def test_old_plan_kitchen_sink_takes_over_its_base_unit():
    """예전 도면 집: 0.77 m 하부장 칸 안에 0.53 m 개수대. 칸이 통째로 싱크대가 된다"""
    cab = obj("kc1d", "storage", 0.77, 0.9, 0.785, 10.478, 0.45, 5.658, 1.5708)
    sink = obj("ks1a", "sink", 0.532, 0.25, 0.417, 10.502, 0.775, 5.893, 1.5708)
    out = seat_sinks(room(obj("kc1c", "storage", 0.77, 0.9, 0.785, 10.478, 0.45, 4.887, 1.5708), cab, sink)).objects
    assert [o.object_id for o in out] == ["kc1c", "ks1a"]
    s = out[1]
    assert (s.bbox_m.w, s.bbox_m.h, s.bbox_m.d) == (0.77, 0.9, 0.785) and s.position == cab.position
    assert s.yaw_rad == cab.yaw_rad


def test_already_seated_or_standalone_sinks_are_left_alone():
    r = room(obj("ks1a", "sink", 0.77, 0.9, 0.785, 0, 0.45, 0),          # 이미 싱크대 칸
             obj("fx1", "sink", 0.6, 0.85, 0.45, 5, 0.425, 5))           # 세면대 하나
    assert seat_sinks(r) is r


def test_bath_basins_are_skipped():
    vanity = obj("o3", "storage", 0.9, 0.8, 0.5, 0, 0.4, 0)
    basin = obj("o4", "sink", 0.5, 0.2, 0.4, 0, 0.7, 0)
    r = room(vanity, basin)
    assert seat_sinks(r, bath=lambda: {"o4"}) is r
