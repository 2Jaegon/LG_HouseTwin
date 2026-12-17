"""스캔 가구끼리 겹친 것 바로잡기 (worker/tidy.py tidy_objects).

지예(2026-12-16): 스캔을 넣으면 가구·장이 실제로는 있을 수 없게 서로 파고들어 생긴다.
RoomPlan이 준 상자부터 겹쳐 있고, 변환·도면 맞춤 어디에도 물건끼리 겹침을 푸는 단계가 없었다.
식탁 밑 의자, 장 속 오븐·개수대처럼 원래 겹치는 것은 그대로 두고, 나머지는
같은 것을 두 번 읽은 것은 하나로, 장끼리는 겹친 만큼 잘라 내고, 가구는 가장 조금 밀어 뗀다.
"""
import pytest

from core.models import BBox, Room, RoomObject, Wall
from worker.tidy import object_overlaps, tidy_objects

PI = 3.141592653589793


def obj(oid, cat, w, h, d, x, y0, z, yaw=0.0):
    """y0 = 밑면 높이"""
    return RoomObject(object_id=oid, category=cat, bbox_m=BBox(w=w, h=h, d=d), position=(x, y0 + h / 2, z), yaw_rad=yaw)


def room(*objects, walls=()):
    return Room(source="test", walls=list(walls), openings=[], objects=list(objects))


def by_id(r):
    return {o.object_id: o for o in r.objects}


def x_range(o):
    return o.position[0] - o.bbox_m.w / 2, o.position[0] + o.bbox_m.w / 2


def test_nothing_to_fix_returns_the_same_room():
    r = room(obj("a", "sofa", 2, 0.8, 0.9, 0, 0, 0), obj("b", "chair", 0.5, 0.8, 0.5, 3, 0, 0))
    assert tidy_objects(r) is r


def test_chairs_under_a_table_and_ovens_in_a_cabinet_stay():
    r = room(
        obj("t", "table", 1.7, 0.86, 1.0, 0, 0, 0), obj("c", "chair", 0.5, 0.69, 0.57, 0.3, 0, 0.3),
        obj("cab", "storage", 2.0, 2.3, 0.6, 5, 0, 0), obj("ov", "oven", 0.6, 0.6, 0.6, 5, 0.9, 0),
        obj("lower", "storage", 2.0, 0.9, 0.6, 5, 0, 3), obj("sk", "sink", 0.5, 0.27, 0.43, 5, 0.63, 3),
    )
    assert object_overlaps(r) == []
    assert tidy_objects(r) is r


def test_chairs_jammed_into_each_other_are_pushed_apart_a_little():
    r = room(obj("t", "table", 1.72, 0.86, 0.99, 3.91, 0, -5.41),
             obj("o14", "chair", 0.5, 0.69, 0.57, 4.49, 0, -5.82), obj("o18", "chair", 0.5, 0.69, 0.57, 4.69, 0, -5.41, yaw=PI / 2))
    assert len(object_overlaps(r)) == 1
    fixed = tidy_objects(r)
    assert object_overlaps(fixed) == []
    before, after = by_id(r), by_id(fixed)
    for i in ("o14", "o18"):
        moved = abs(after[i].position[0] - before[i].position[0]) + abs(after[i].position[2] - before[i].position[2])
        assert moved <= 0.3
        assert after[i].bbox_m == before[i].bbox_m and after[i].position[1] == before[i].position[1]
    assert after["t"] == before["t"]


def test_kitchen_upper_cabinet_through_tall_cabinets_is_trimmed_not_moved():
    """지예 스캔 주방 벽: 키 큰 장(o8·o5·o6) 사이 오븐 두 칸 위로 윗장(o10)이 키 큰 장을 꿰뚫고 잡혔다"""
    r = room(
        obj("o8", "storage", 1.54, 2.31, 0.6, 2.96, 0, -1.1, yaw=-PI),
        obj("o5", "storage", 0.34, 2.31, 0.6, 4.54, 0, -1.1, yaw=-PI),
        obj("o6", "storage", 0.55, 2.31, 0.6, 5.61, 0, -1.09, yaw=-PI),
        obj("o7", "storage", 0.63, 1.01, 0.6, 5.02, 0, -1.09, yaw=-PI),
        obj("o10", "storage", 2.25, 0.8, 0.6, 4.27, 1.52, -1.07, yaw=-PI),
        obj("o12", "oven", 0.63, 0.55, 0.6, 5.02, 1.02, -1.4, yaw=-PI),
        obj("o13", "oven", 0.64, 0.77, 0.6, 4.05, 0.88, -1.41, yaw=-PI),
    )
    assert len(object_overlaps(r)) >= 3
    fixed = tidy_objects(r)
    assert object_overlaps(fixed) == []
    after = by_id(fixed)
    assert set(after) == set(by_id(r))  # 장은 잘라도 지우지 않는다
    lo, hi = x_range(after["o10"])
    assert lo >= 3.73 - 0.02 and hi <= 5.34 + 0.02 and hi - lo > 1.4  # 오븐 두 칸 위에만
    assert after["o10"].position[2] == -1.07  # 방 쪽으로 밀어내지 않는다
    for i in ("o8", "o5", "o6"):  # 바닥에 선 장은 바닥에 그대로
        assert after[i].position[1] - after[i].bbox_m.h / 2 == pytest.approx(0, abs=1e-6)


def test_same_thing_read_twice_is_kept_once():
    r = room(obj("s1", "sofa", 2.0, 0.8, 0.9, 0, 0, 0), obj("s2", "sofa", 1.9, 0.78, 0.88, 0.05, 0, 0.02))
    fixed = tidy_objects(r)
    assert [o.object_id for o in fixed.objects] == ["s1"]


def test_push_does_not_go_into_a_wall():
    wall = Wall(wall_id="w1", start=(-3, 0.3), end=(3, 0.3), thickness_m=0.1, scanned={"length_m": 6, "height_m": 2.4})
    # 작은 의자 b는 벽 면(z 0.25)에 붙어 있고 a가 반대쪽에서 파고든다: b를 벽 쪽으로 밀 수 없으니 a를 빼낸다
    r = room(obj("a", "chair", 0.5, 0.8, 0.5, 0, 0, -0.35), obj("b", "chair", 0.45, 0.8, 0.45, 0, 0, 0.025), walls=[wall])
    fixed = tidy_objects(r)
    assert object_overlaps(fixed) == []
    b = by_id(fixed)["b"]
    assert b.position == by_id(r)["b"].position  # 벽 쪽으로 밀지 않는다


def test_too_far_to_push_is_left_alone():
    r = room(obj("a", "sofa", 2.0, 0.8, 0.9, 0, 0, 0), obj("b", "bed", 2.0, 0.5, 1.6, 0.9, 0, 0.3, yaw=PI / 2))
    fixed = tidy_objects(r)
    assert by_id(fixed)["a"].position == by_id(r)["a"].position or by_id(fixed)["b"].position == by_id(r)["b"].position
