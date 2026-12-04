"""도면 글자(방 이름)를 3D로: AI는 칸마다 무엇이 적혔는지만 읽고, 자리는 코드가 정한다. 발코니엔 바깥 통창."""
from worker.plan_room import PlanOpening, PlanRead, PlanSpace, PlanWall, room_from_plan

# 4 m × 6 m 집. 위 1.5 m는 발코니(바깥 창 없음), 아래 4.5 m는 왼쪽 2 m, 오른쪽 2 m 두 칸
W = [PlanWall(x1=0, y1=0, x2=4000, y2=0), PlanWall(x1=4000, y1=0, x2=4000, y2=6000),
     PlanWall(x1=4000, y1=6000, x2=0, y2=6000), PlanWall(x1=0, y1=6000, x2=0, y2=0),
     PlanWall(x1=0, y1=1500, x2=4000, y2=1500, exterior=False), PlanWall(x1=2000, y1=1500, x2=2000, y2=6000, exterior=False)]


def plan(spaces, openings=()):
    return PlanRead(readable=True, scale_from="dimensions", walls=W, openings=list(openings), exact=True, spaces=spaces)


def test_labels_land_in_room_json_in_metres():
    room = room_from_plan(plan([PlanSpace(names=["주방 및 식당"], x_mm=3000, y_mm=4000)]))
    assert [(l.text, l.at) for l in room.labels] == [("주방 및 식당", (3.0, 4.0))]


def test_balcony_gets_a_full_height_outer_window_when_the_plan_draws_none():
    room = room_from_plan(plan([PlanSpace(names=["발코니"], x_mm=2000, y_mm=700)]))
    outer = [o for o in room.openings if o.wall_id == "w1"]
    assert len(outer) == 1 and outer[0].sill_m == 0.1 and outer[0].width_m > 3.0
    assert not [o for o in room.openings if o.wall_id in ("w2", "w4")]  # 옆 벽은 그대로


def test_balcony_keeps_the_window_the_plan_already_has():
    room = room_from_plan(plan([PlanSpace(names=["발코니"], x_mm=2000, y_mm=700)],
                               [PlanOpening(type="window", wall=0, offset_mm=500, width_mm=1200)]))
    assert len([o for o in room.openings if o.wall_id == "w1"]) == 1


def test_no_spaces_changes_nothing():
    room = room_from_plan(plan([]))
    assert room.labels == [] and room.objects == [] and room.openings == []
