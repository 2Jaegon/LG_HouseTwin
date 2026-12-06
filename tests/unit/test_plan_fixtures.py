"""도면만으로 만든 집의 욕실에 기본 설비(변기·세면대, 넉넉하면 욕조)를 놓는다. 자리는 코드가 정한다:
문 반대쪽 끝에 욕조, 문에서 먼 긴 벽에 변기와 세면대, 문 앞은 비운다."""
import math

from worker.plan_room import PlanOpening, PlanRead, PlanSpace, PlanWall, room_from_plan

X0 = 2.0  # 욕실 왼쪽 벽 자리 (m). 집 6 × 5 m 안 위쪽에 욕실, 왼쪽 벽(짧은 벽)에 문


def bath(w_mm, d_mm, name="욕실"):
    x0 = X0 * 1000
    walls = [PlanWall(x1=0, y1=0, x2=6000, y2=0), PlanWall(x1=6000, y1=0, x2=6000, y2=5000), PlanWall(x1=6000, y1=5000, x2=0, y2=5000),
             PlanWall(x1=0, y1=5000, x2=0, y2=0), PlanWall(x1=x0, y1=0, x2=x0, y2=d_mm, exterior=False),
             PlanWall(x1=x0 + w_mm, y1=0, x2=x0 + w_mm, y2=d_mm, exterior=False), PlanWall(x1=x0, y1=d_mm, x2=x0 + w_mm, y2=d_mm, exterior=False)]
    door = PlanOpening(type="door", wall=4, offset_mm=(d_mm - 800) / 2, width_mm=800)
    return room_from_plan(PlanRead(readable=True, scale_from="dimensions", walls=walls, openings=[door], exact=True,
                                   spaces=[PlanSpace(names=[name], x_mm=x0 + w_mm / 2, y_mm=d_mm / 2), PlanSpace(names=["거실"], x_mm=1000, y_mm=4000)]))


def corners(o):
    c, s = math.cos(o.yaw_rad), math.sin(o.yaw_rad)
    hw, hd = o.bbox_m.w / 2, o.bbox_m.d / 2
    x, z = o.position[0], o.position[2]
    return [(x + c * a - s * b, z + s * a + c * b) for a in (-hw, hw) for b in (-hd, hd)]


def test_roomy_bathroom_gets_tub_toilet_and_basin_inside_the_room():
    room = bath(2600, 1800)
    cats = sorted(o.category for o in room.objects)
    assert cats == ["bathtub", "sink", "toilet"]
    for o in room.objects:
        assert all(X0 - 0.01 <= x <= X0 + 2.61 and -0.01 <= z <= 1.81 for x, z in corners(o)), o
        assert o.position[1] == o.bbox_m.h / 2


def test_tub_sits_at_the_end_away_from_the_door_and_the_doorway_stays_clear():
    room = bath(2600, 1800)
    tub = next(o for o in room.objects if o.category == "bathtub")
    assert tub.position[0] > X0 + 2.0                 # 문(왼쪽 벽) 반대쪽 끝
    for o in room.objects:  # 문짝이 열리는 자리(문 폭 0.8 × 0.8 m)와 겹치지 않는다
        cs = corners(o)
        assert min(x for x, _ in cs) >= X0 + 0.8 or max(z for _, z in cs) <= 0.55 or min(z for _, z in cs) >= 1.25, o  # 5 cm 스침은 괜찮다


def test_fixture_backs_face_the_wall():
    # 모델 정면은 local +z(평면에서 orient.front_of 쪽), 물탱크는 뒤(-z). 놓은 뒤 정면은 방 안, 등은 가까운 벽을 본다
    from worker.orient import front_of

    room = bath(2600, 1800)
    for o in room.objects:
        fx, fz = front_of(o.yaw_rad)
        front = (o.position[0] + fx * 0.3, o.position[2] + fz * 0.3)
        back = (o.position[0] - fx * 0.3, o.position[2] - fz * 0.3)
        dist = lambda p: min(p[1], 1.8 - p[1], X0 + 2.6 - p[0], p[0] - X0)  # noqa: E731
        assert dist(back) < dist(front), o


def test_small_bathroom_has_no_tub():
    assert sorted(o.category for o in bath(1800, 1400).objects) == ["sink", "toilet"]


def test_other_rooms_get_nothing():
    assert bath(2600, 1800, name="드레스룸").objects == []
