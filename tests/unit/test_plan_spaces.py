"""도면 글자(방 이름)를 3D로: AI는 칸마다 무엇이 적혔는지만 읽고, 자리는 코드가 정한다. 발코니 바깥은 도면에 창이 있으면 창, 없으면 난간."""
from worker.plan_room import PlanOpening, PlanRead, PlanSpace, PlanWall, room_from_plan
from worker.plan_spaces import LEDGE_M, PARAPET_M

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
    assert _height_at(room, (0.0, 0.7)) == 2.4                 # 발코니 짧은 옆벽은 집 바깥벽이 이어진 벽이라 그대로 (지예, 2026-12-07)
    assert _height_at(room, (0.0, 3.0)) == 2.4                 # 방 바깥벽은 그대로
    assert _height_at(room, (2.0, 1.5)) == 2.4                 # 방과 발코니 사이 벽은 그대로
    assert 1.0 <= PARAPET_M <= 1.3


def test_balcony_with_a_drawn_outer_window_keeps_it_as_the_second_window():
    # 지예(2026-12-04): 발코니 바깥에도 창이 그려진 곳은 방 창 + 바깥 창 2중이다. 난간으로 낮추지 않고 도면 창 그대로
    room = room_from_plan(plan([PlanSpace(names=["발코니"], x_mm=2000, y_mm=700)],
                               [PlanOpening(type="balcony_window", wall=0, offset_mm=500, width_mm=3000),
                                PlanOpening(type="window", wall=4, offset_mm=500, width_mm=1200)]))
    assert _height_at(room, (2.0, 0.0)) == 2.4 and _height_at(room, (0.0, 0.7)) == 2.4
    by_id = {w.wall_id: w for w in room.walls}
    on = lambda y: [o for o in room.openings if abs(by_id[o.wall_id].start[1] - y) < 1e-6 and abs(by_id[o.wall_id].end[1] - y) < 1e-6]
    assert [round(o.width_m, 1) for o in on(0.0)] == [3.0] and [round(o.width_m, 1) for o in on(1.5)] == [1.2]


def test_balcony_without_a_drawn_outer_window_gets_no_made_up_window():
    room = room_from_plan(plan([PlanSpace(names=["발코니"], x_mm=2000, y_mm=700)]))
    assert room.openings == []


def test_strip_outside_a_drawn_balcony_window_stays_outside_the_window():
    # 집도면 아래 발코니: 바깥 창 줄 밖에 회색 띠(창 밖 턱). 창 줄 벽과 창은 그대로.
    # 띠 바깥 선을 난간 높이 벽으로 세우면 창 앞을 막아 햇빛이 안 들고 '반만 선 벽'으로 보인다: 낮은 턱으로 둔다
    walls = W + [PlanWall(x1=0, y1=400, x2=4000, y2=400, exterior=False)]
    room = room_from_plan(PlanRead(readable=True, scale_from="dimensions", walls=walls, exact=True,
                                   openings=[PlanOpening(type="balcony_window", wall=6, offset_mm=300, width_mm=3400)],
                                   spaces=[PlanSpace(names=["발코니"], x_mm=2000, y_mm=900)]))
    assert _height_at(room, (2.0, 0.4)) == 2.4                 # 창 줄 벽은 그대로
    assert [o for o in room.openings if o.width_m == 3.4]      # 창도 그대로
    assert _height_at(room, (2.0, 0.0)) == LEDGE_M             # 띠 바깥은 턱
    assert LEDGE_M <= 0.3
    assert _height_at(room, (0.0, 1.0)) == 2.4                 # 창으로 닫힌 발코니 옆벽은 그대로


def test_window_line_strip_with_no_window_joins_the_balcony():
    walls = W + [PlanWall(x1=0, y1=400, x2=4000, y2=400, exterior=False)]
    room = room_from_plan(PlanRead(readable=True, scale_from="dimensions", walls=walls, exact=True, openings=[],
                                   spaces=[PlanSpace(names=["발코니"], x_mm=2000, y_mm=900)]))
    assert _height_at(room, (2.0, 0.4)) is None
    assert _height_at(room, (2.0, 0.0)) == PARAPET_M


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


def test_walls_between_a_balcony_and_a_small_shaft_inside_the_house_stay_full_height():
    # 집도면 위쪽 덕트(X 칸)는 방으로 잡히지 않을 만큼 작다. 그래도 집 안이라 덕트 벽은 난간이 아니다 (테라스 벽 구멍)
    walls = W + [PlanWall(x1=3400, y1=0, x2=3400, y2=800, exterior=False), PlanWall(x1=3400, y1=800, x2=4000, y2=800, exterior=False)]
    room = room_from_plan(PlanRead(readable=True, scale_from="dimensions", walls=walls, exact=True, openings=[],
                                   spaces=[PlanSpace(names=["발코니"], x_mm=1500, y_mm=700)]))
    assert _height_at(room, (3.4, 0.4)) == 2.4 and _height_at(room, (3.7, 0.8)) == 2.4
    assert _height_at(room, (1.5, 0.0)) == PARAPET_M


# 6 m × 6 m 집. 왼쪽은 거실, 오른쪽 위(2.5 m × 2 m)는 이름 없는 전실, 오른쪽 아래는 침실. 현관문은 거실 왼쪽 바깥벽
HALL = [PlanWall(x1=0, y1=0, x2=6000, y2=0), PlanWall(x1=6000, y1=0, x2=6000, y2=6000),
        PlanWall(x1=6000, y1=6000, x2=0, y2=6000), PlanWall(x1=0, y1=6000, x2=0, y2=0),
        PlanWall(x1=3500, y1=0, x2=3500, y2=6000, exterior=False), PlanWall(x1=3500, y1=2000, x2=6000, y2=2000, exterior=False)]
ENTRY = PlanOpening(type="door", wall=3, offset_mm=2500, width_mm=900)
INTO_BEDROOM = PlanOpening(type="door", wall=5, offset_mm=800, width_mm=900)
LEAVES = PlanOpening(type="window", wall=4, offset_mm=500, width_mm=1000)  # 문 두 짝을 흰 네모 둘로 그려 창처럼 보인다
ROOMS = [PlanSpace(names=["거실"], x_mm=1500, y_mm=3000), PlanSpace(names=["침실"], x_mm=4700, y_mm=4000)]


def _hall(openings, walls=HALL, spaces=ROOMS):
    return room_from_plan(PlanRead(readable=True, scale_from="dimensions", walls=walls, exact=True, openings=openings, spaces=spaces))


def _on_line(room, x):
    by_id = {w.wall_id: w for w in room.walls}
    return [o for o in room.openings if abs(by_id[o.wall_id].start[0] - x) < 1e-6 and abs(by_id[o.wall_id].end[0] - x) < 1e-6]


def test_window_that_is_the_only_way_into_a_room_is_a_door():
    # 집도면: 복도에서 침실 둘로 가는 전실 입구(문 두 짝)를 창으로 읽어 3D에서 벽으로 막혔다 (지예, 2026-12-07).
    # 현관에서 문으로 못 가는 방이 있고 그 앞 안쪽 벽에 '창'이 있으면 그 창이 문이다
    room = _hall([ENTRY, INTO_BEDROOM, LEAVES])
    (way_in,) = _on_line(room, 3.5)
    assert (way_in.type, way_in.sill_m, way_in.height_m, round(way_in.width_m, 2)) == ("door", 0.0, 2.1, 1.0)
    assert len({o.opening_id for o in room.openings}) == len(room.openings) == 3


def test_inner_window_stays_a_window_when_the_room_has_its_own_door():
    # 주방과 다용도실 사이 창처럼 안쪽 벽에도 진짜 창이 있다: 문으로 갈 수 있는 방 앞의 창은 그대로 둔다
    own_door = PlanOpening(type="door", wall=4, offset_mm=3000, width_mm=900)  # 거실 → 침실
    room = _hall([ENTRY, INTO_BEDROOM, own_door, LEAVES])
    assert sorted(o.type for o in _on_line(room, 3.5)) == ["door", "window"]


def test_balcony_reached_through_its_window_keeps_the_window():
    # 발코니는 큰 유리문(창)으로 드나든다. 문이 없다고 그 창을 문으로 바꾸지 않는다
    spaces = [PlanSpace(names=["거실"], x_mm=1500, y_mm=3000), PlanSpace(names=["발코니"], x_mm=4700, y_mm=1000),
              PlanSpace(names=["침실"], x_mm=4700, y_mm=4000)]
    glass = PlanOpening(type="sliding_door", wall=4, offset_mm=300, width_mm=1500)
    room = _hall([ENTRY, PlanOpening(type="door", wall=4, offset_mm=3000, width_mm=900), glass], spaces=spaces)
    assert sorted((o.type, round(o.width_m, 1)) for o in _on_line(room, 3.5)) == [("door", 0.9), ("window", 1.5)]


def test_house_with_no_front_door_drawn_is_left_as_read():
    # 현관문을 못 읽은 도면은 어디서 출발할지 모른다: 지어내지 않고 읽은 대로 둔다
    room = _hall([INTO_BEDROOM, LEAVES])
    assert [o.type for o in _on_line(room, 3.5)] == ["window"]


def test_outside_walls_are_the_outer_walls_and_the_walls_around_a_balcony():
    # 스캔에만 있는 창을 달 수 있는 벽: 집 밖을 보는 바깥벽과 발코니에 닿은 벽. 방과 방 사이 벽은 아니다
    from worker.plan_spaces import outside_walls

    room = room_from_plan(plan([PlanSpace(names=["발코니"], x_mm=2000, y_mm=700), PlanSpace(names=["거실"], x_mm=1000, y_mm=4000),
                                PlanSpace(names=["침실"], x_mm=3000, y_mm=4000)]))
    out = outside_walls(room)
    mid = lambda w: ((w.start[0] + w.end[0]) / 2, (w.start[1] + w.end[1]) / 2)
    inner = {w.wall_id for w in room.walls if mid(w)[0] == 2.0 and 1.5 < mid(w)[1] < 6.0}   # 거실과 침실 사이
    assert inner and not inner & out
    assert out == {w.wall_id for w in room.walls} - inner                    # 바깥벽 전부 + 방과 발코니 사이 벽
