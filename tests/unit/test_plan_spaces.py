"""도면 글자(방 이름)를 3D로: AI는 칸마다 무엇이 적혔는지만 읽고, 자리는 코드가 정한다. 발코니엔 바깥 통창."""
from worker.plan_room import PlanOpening, PlanRead, PlanSpace, PlanWall, room_from_plan
from worker.plan_spaces import PARAPET_M

# 4 m × 6 m 집. 위 1.5 m는 발코니(바깥 창 없음), 아래 4.5 m는 왼쪽 2 m, 오른쪽 2 m 두 칸
W = [PlanWall(x1=0, y1=0, x2=4000, y2=0), PlanWall(x1=4000, y1=0, x2=4000, y2=6000),
     PlanWall(x1=4000, y1=6000, x2=0, y2=6000), PlanWall(x1=0, y1=6000, x2=0, y2=0),
     PlanWall(x1=0, y1=1500, x2=4000, y2=1500, exterior=False), PlanWall(x1=2000, y1=1500, x2=2000, y2=6000, exterior=False)]


def plan(spaces, openings=()):
    return PlanRead(readable=True, scale_from="dimensions", walls=W, openings=list(openings), exact=True, spaces=spaces)


def test_labels_land_in_room_json_in_metres():
    room = room_from_plan(plan([PlanSpace(names=["주방 및 식당"], x_mm=3000, y_mm=4000)]))
    assert [(l.text, l.at) for l in room.labels] == [("주방 및 식당", (3.0, 4.0))]


def _height_at(room, p):
    """평면 점 p를 지나는 벽의 높이"""
    for w in room.walls:
        (ax, ay), (bx, by) = w.start, w.end
        if min(ax, bx) - 1e-6 <= p[0] <= max(ax, bx) + 1e-6 and min(ay, by) - 1e-6 <= p[1] <= max(ay, by) + 1e-6:
            return w.scanned.height_m
    return None


def test_balcony_outer_walls_are_a_parapet_not_a_full_wall():
    # 가장 바깥 발코니(테라스) 벽이 천장까지 서 있으면 너무 높다 (지예, 2026-12-04): 난간 높이로 낮춘다
    room = room_from_plan(plan([PlanSpace(names=["발코니"], x_mm=2000, y_mm=700)]))
    assert _height_at(room, (2.0, 0.0)) == PARAPET_M           # 바깥쪽
    assert _height_at(room, (0.0, 0.7)) == PARAPET_M           # 발코니 옆 바깥벽
    assert _height_at(room, (0.0, 3.0)) == 2.4                 # 방 바깥벽은 그대로
    assert _height_at(room, (2.0, 1.5)) == 2.4                 # 방과 발코니 사이 벽은 그대로
    assert 1.0 <= PARAPET_M <= 1.3


def test_parapet_has_no_window_frames():
    room = room_from_plan(plan([PlanSpace(names=["발코니"], x_mm=2000, y_mm=700)],
                               [PlanOpening(type="window", wall=0, offset_mm=500, width_mm=1200)]))
    low = {w.wall_id for w in room.walls if w.scanned.height_m == PARAPET_M}
    assert low and not [o for o in room.openings if o.wall_id in low]


def test_window_line_strip_outside_a_balcony_joins_the_balcony():
    # 도면 발코니 바깥 창을 두 줄로 그려서 발코니 밖에 얇은 띠 칸이 생긴다: 창 줄 벽을 빼고 띠는 발코니로
    walls = W + [PlanWall(x1=0, y1=400, x2=4000, y2=400, exterior=False)]
    room = room_from_plan(PlanRead(readable=True, scale_from="dimensions", walls=walls, exact=True,
                                   openings=[PlanOpening(type="window", wall=6, offset_mm=300, width_mm=3400)],
                                   spaces=[PlanSpace(names=["발코니"], x_mm=2000, y_mm=900)]))
    assert _height_at(room, (2.0, 0.4)) is None                # 창 줄 벽은 없어지고
    assert _height_at(room, (2.0, 0.0)) == PARAPET_M           # 바깥 벽이 난간
    assert not [o for o in room.openings if o.width_m == 3.4]


def test_no_spaces_changes_nothing():
    room = room_from_plan(plan([]))
    assert room.labels == [] and room.objects == [] and room.openings == []


def test_strip_whose_short_end_meets_the_living_room_still_joins_the_balcony():
    # 집도면 왼쪽 아래: 발코니 옆이 거실이라 띠 칸 끝이 거실 벽에 닿는다. 긴 두 변만 발코니·집 밖이면 띠다
    walls = [PlanWall(x1=0, y1=0, x2=6000, y2=0), PlanWall(x1=6000, y1=0, x2=6000, y2=3000), PlanWall(x1=6000, y1=3000, x2=0, y2=3000),
             PlanWall(x1=0, y1=3000, x2=0, y2=0), PlanWall(x1=3000, y1=0, x2=3000, y2=3000, exterior=False),
             PlanWall(x1=0, y1=1500, x2=3000, y2=1500, exterior=False), PlanWall(x1=0, y1=2500, x2=3000, y2=2500, exterior=False)]
    room = room_from_plan(PlanRead(readable=True, scale_from="dimensions", walls=walls, exact=True, openings=[],
                                   spaces=[PlanSpace(names=["발코니"], x_mm=1500, y_mm=2000), PlanSpace(names=["거실"], x_mm=4500, y_mm=1500),
                                           PlanSpace(names=["침실"], x_mm=1500, y_mm=700)]))
    assert _height_at(room, (1.5, 2.5)) is None
    assert _height_at(room, (1.5, 3.0)) == PARAPET_M
    assert _height_at(room, (4.5, 3.0)) == 2.4                 # 거실 바깥벽은 그대로


def test_two_names_in_one_cell_spread_along_it_in_the_order_they_are_written():
    # 집도면 '주방 및 식당'(위)과 '거실'(아래)이 한 칸이라 한 점에 겹쳤다. AI는 위에 적힌 것부터 읽는다
    room = room_from_plan(plan([PlanSpace(names=["주방", "거실"], x_mm=1000, y_mm=3750)]))
    at = {l.text: l.at for l in room.labels}
    assert at["주방"] == (1.0, 2.625) and at["거실"] == (1.0, 4.875)
