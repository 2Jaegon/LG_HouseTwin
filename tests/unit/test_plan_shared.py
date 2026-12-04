"""계단·엘리베이터는 아파트 공용부다. 도면에 그려져 있어도 고객 집 3D에는 넣지 않는다 (지예, 2026-12-04).
현관 밖 공용 로비(이름 없는 칸이 계단·엘리베이터에 붙어 있는 것)도 같이 뺀다."""
import math

from worker.plan_room import PlanOpening, PlanRead, PlanSpace, PlanWall, room_from_plan

# 집 6 × 4 m (거실). 오른쪽에 계단실 3 × 4 m, 그 위에 엘리베이터 3 × 2 m, 집 위 오른쪽 반에 공용 로비 3 × 2 m (이름 없음)
LINES = [((0, 0), (6000, 0)), ((0, 0), (0, 4000)), ((0, 4000), (3000, 4000)), ((3000, 4000), (6000, 4000)),
         ((6000, 0), (6000, 4000)), ((6000, 0), (9000, 0)), ((9000, 0), (9000, 6000)), ((6000, 4000), (9000, 4000)),
         ((6000, 6000), (9000, 6000)), ((6000, 4000), (6000, 6000)), ((3000, 4000), (3000, 6000)), ((3000, 6000), (6000, 6000))]
WALLS = [PlanWall(x1=a[0], y1=a[1], x2=b[0], y2=b[1]) for a, b in LINES]
FRONT_DOOR = PlanOpening(type="door", wall=3, offset_mm=1000, width_mm=1000)   # 집 ↔ 로비 (현관문)
EV_DOOR = PlanOpening(type="door", wall=9, offset_mm=500, width_mm=1000)       # 로비 ↔ 엘리베이터
SPACES = [PlanSpace(names=["거실"], x_mm=1500, y_mm=2000), PlanSpace(names=["계단실"], x_mm=7500, y_mm=2000),
          PlanSpace(names=["엘리베이터"], x_mm=7500, y_mm=5000)]


def build(spaces=SPACES):
    return room_from_plan(PlanRead(readable=True, scale_from="dimensions", walls=WALLS, openings=[FRONT_DOOR, EV_DOOR],
                                   exact=True, spaces=spaces))


def test_stairs_elevator_and_the_lobby_outside_the_front_door_are_gone():
    room = build()
    xs = [p[0] for w in room.walls for p in (w.start, w.end)]
    ys = [p[1] for w in room.walls for p in (w.start, w.end)]
    assert (min(xs), max(xs), min(ys), max(ys)) == (0, 6.0, 0, 4.0)
    assert round(sum(math.dist(w.start, w.end) for w in room.walls), 3) == 20.0  # 집 둘레만


def test_the_front_door_stays_and_the_elevator_door_goes():
    room = build()
    assert [o.width_m for o in room.openings] == [1.0]
    door = room.openings[0]
    wall = next(w for w in room.walls if w.wall_id == door.wall_id)
    assert {wall.start[1], wall.end[1]} == {4.0}


def test_shared_names_leave_the_labels():
    assert [l.text for l in build().labels] == ["거실"]


def test_without_stair_or_elevator_names_nothing_is_dropped():
    room = build([PlanSpace(names=["거실"], x_mm=1500, y_mm=2000)])
    assert round(sum(math.dist(w.start, w.end) for w in room.walls), 3) == 20.0 + 3 + 6 + 3 + 3 + 2 + 2 + 3
    assert len(room.openings) == 2


def test_entrance_label_moves_inside_the_front_door_when_it_shares_a_cell():
    # 집도면처럼 현관이 거실과 한 칸이면 이름이 한 점에 겹친다: 현관은 공용부 쪽으로 난 문(현관문) 안쪽에 둔다
    room = build([PlanSpace(names=["거실", "현관"], x_mm=1500, y_mm=2000), PlanSpace(names=["계단실"], x_mm=7500, y_mm=2000),
                  PlanSpace(names=["엘리베이터"], x_mm=7500, y_mm=5000)])
    at = {l.text: l.at for l in room.labels}
    assert at["거실"] == (1.5, 2.0)
    x, y = at["현관"]
    assert 3.0 < x < 6.0 and 3.0 <= y < 4.0  # 현관문(위쪽 벽 x 4~5 m) 바로 안쪽
