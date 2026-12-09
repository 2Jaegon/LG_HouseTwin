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


def test_balcony_wall_beside_the_elevator_stays_full_height():
    """창 없는 발코니의 집 밖 벽은 난간 높이로 낮추지만, 엘리베이터와 사이 벽은 집 밖이 아니다.
    엘리베이터 칸을 뺀 뒤에도 그 자리는 건물 안이라 벽 높이 그대로 (집도면 오른쪽 위 발코니)"""
    # 집 6 × 4 m (y 2~6 m). 위에 발코니 3 × 2 m (x 3~6 m, 창 없음), 그 오른쪽에 엘리베이터 3 × 2 m
    lines = [((0, 2000), (3000, 2000)), ((3000, 2000), (6000, 2000)), ((6000, 2000), (6000, 6000)), ((6000, 6000), (0, 6000)),
             ((0, 6000), (0, 2000)), ((3000, 0), (6000, 0)), ((3000, 0), (3000, 2000)), ((6000, 0), (6000, 2000)),
             ((6000, 0), (9000, 0)), ((9000, 0), (9000, 2000)), ((6000, 2000), (9000, 2000))]
    room = room_from_plan(PlanRead(readable=True, scale_from="dimensions", exact=True,
                                   walls=[PlanWall(x1=a[0], y1=a[1], x2=b[0], y2=b[1]) for a, b in lines],
                                   openings=[PlanOpening(type="door", wall=1, offset_mm=1000, width_mm=900)],
                                   spaces=[PlanSpace(names=["거실"], x_mm=3000, y_mm=4000), PlanSpace(names=["발코니"], x_mm=4500, y_mm=1000),
                                           PlanSpace(names=["엘리베이터"], x_mm=7500, y_mm=1000)]))
    height = {(w.start, w.end): w.scanned.height_m for w in room.walls}
    side = next(h for (a, b), h in height.items() if a[0] == b[0] == 6.0 and max(a[1], b[1]) <= 2.0)
    top = next(h for (a, b), h in height.items() if a[1] == b[1] == 0.0)
    assert top < 1.5        # 발코니 집 밖 벽은 난간
    assert side > 2.0       # 엘리베이터 쪽 벽은 그대로
    assert not any(min(a[0], b[0]) >= 6.0 and max(a[1], b[1]) <= 2.0 and a[0] != b[0] for (a, b) in height)  # 엘리베이터 칸은 빠졌다


def test_balcony_end_wall_stays_full_height_and_only_the_front_is_a_railing():
    """발코니 난간은 긴 앞쪽(방 창과 나란한 바깥 변)뿐이다. 짧은 옆벽은 집 바깥벽이 이어진 벽이라 천장까지 선다
    (집도면 발코니 옆벽이 반만 서서 바깥벽이 발코니 자리에서 끊겨 보였다, 지예 2026-12-07)"""
    # 집 6 × 4 m (y 2~6 m). 위에 발코니 6 × 1.2 m (창 없음)
    lines = [((0, 2000), (6000, 2000)), ((6000, 2000), (6000, 6000)), ((6000, 6000), (0, 6000)), ((0, 6000), (0, 2000)),
             ((0, 800), (6000, 800)), ((0, 800), (0, 2000)), ((6000, 800), (6000, 2000))]
    room = room_from_plan(PlanRead(readable=True, scale_from="dimensions", exact=True,
                                   walls=[PlanWall(x1=a[0], y1=a[1], x2=b[0], y2=b[1]) for a, b in lines],
                                   openings=[PlanOpening(type="door", wall=1, offset_mm=1000, width_mm=900)],
                                   spaces=[PlanSpace(names=["거실"], x_mm=3000, y_mm=4000), PlanSpace(names=["발코니"], x_mm=3000, y_mm=1400)]))
    height = {(w.start, w.end): w.scanned.height_m for w in room.walls}
    top = min(a[1] for a, _ in height)
    front = [h for (a, b), h in height.items() if a[1] == b[1] == top]
    ends = [h for (a, b), h in height.items() if a[0] == b[0] and max(a[1], b[1]) <= top + 1.2]
    assert front and all(h < 1.5 for h in front)
    assert len(ends) == 2 and all(h > 2.0 for h in ends)


def test_unnamed_niche_behind_solid_wall_next_to_stairs_stays_in_home():
    """계단실과 맞닿아 있어도 그 사이가 문 없는 막힌 벽이면 공용 로비가 아니라 집 안 수납칸(현관 신발장 등)이다"""
    # 집(거실+현관 0~5m, y 0~4m) 오른쪽에 이름 없는 신발장 칸(5~6m, y 0~2m, 현관 쪽 문 열림)과 계단실(6~9m, y 0~4m, 신발장과는 막힌 벽)
    lines = [
        ((0, 0), (5000, 0)), ((5000, 0), (6000, 0)), ((6000, 0), (9000, 0)),
        ((0, 0), (0, 4000)), ((0, 4000), (6000, 4000)), ((6000, 4000), (9000, 4000)),
        ((9000, 0), (9000, 4000)), ((6000, 0), (6000, 2000)), ((6000, 2000), (6000, 4000)),
        ((5000, 0), (5000, 2000)), ((5000, 2000), (6000, 2000)),
    ]
    openings = [
        PlanOpening(type="door", wall=9, offset_mm=300, width_mm=900),   # 집 ↔ 이름 없는 신발장 칸
        PlanOpening(type="door", wall=8, offset_mm=500, width_mm=1000),  # 집 ↔ 계단실(현관문)
    ]
    spaces = [PlanSpace(names=["현관"], x_mm=2500, y_mm=2000), PlanSpace(names=["계단실"], x_mm=7500, y_mm=2000)]
    room = room_from_plan(PlanRead(readable=True, scale_from="dimensions", exact=True,
                                   walls=[PlanWall(x1=a[0], y1=a[1], x2=b[0], y2=b[1]) for a, b in lines],
                                   openings=openings, spaces=spaces))
    # 계단실(6~9m)만 빠지고 신발장 칸(5~6m, y 0~2m)의 위벽·오른쪽벽은 남아야 한다
    top_niche = [w for w in room.walls if w.start[1] == w.end[1] == 0.0 and max(w.start[0], w.end[0]) == 6.0 and min(w.start[0], w.end[0]) == 5.0]
    assert len(top_niche) == 1


# 현관이 제 칸인 집 (지예 집도면): 거실 6 × 4 m, 그 위 오른쪽에 현관 3 × 2 m, 현관 오른쪽에 공용 로비 3 × 2 m, 로비 아래 계단실.
# 거실 ↔ 현관 중문(벽 3), 현관 ↔ 로비 현관문(벽 9), 로비 ↔ 계단실 문(벽 7). 벽 줄은 위 LINES 그대로
ENTRY_DOORS = [PlanOpening(type="door", wall=3, offset_mm=1000, width_mm=1000), PlanOpening(type="door", wall=9, offset_mm=500, width_mm=1000),
               PlanOpening(type="door", wall=7, offset_mm=1000, width_mm=1000)]


def entry_house(spaces):
    return room_from_plan(PlanRead(readable=True, scale_from="dimensions", walls=WALLS, openings=ENTRY_DOORS, exact=True, spaces=spaces))


def has_entry_cell(room):
    lines = {(w.start, w.end) for w in room.walls} | {(w.end, w.start) for w in room.walls}
    front = [o for o in room.openings if {w.start[0] for w in room.walls if w.wall_id == o.wall_id} == {6.0}]
    return ((3.0, 4.0), (3.0, 6.0)) in lines and ((3.0, 6.0), (6.0, 6.0)) in lines and len(front) == 1 and len(room.openings) == 2


def test_entrance_read_into_the_living_room_name_still_keeps_its_own_cell_and_front_door():
    # 2026-12-06 읽기: 방 이름을 읽는 AI가 흐리게 한 옆 칸의 '현관' 글자까지 거실 칸 이름으로 적었다 (주방 및 식당·거실·현관).
    # 현관 칸은 이름 없는 칸이 되어 계단실에 붙은 공용 로비로 같이 빠지고, 현관문도 없어졌다
    room = entry_house([PlanSpace(names=["거실", "현관"], x_mm=1500, y_mm=2000), PlanSpace(names=["계단실"], x_mm=7500, y_mm=2000)])
    assert has_entry_cell(room)
    at = {l.text: l.at for l in room.labels}
    assert at["거실"] == (1.5, 2.0)
    assert 3.0 < at["현관"][0] < 6.0 and 4.0 < at["현관"][1] < 6.0
    assert max(p[0] for w in room.walls for p in (w.start, w.end)) == 6.0  # 로비·계단실은 그대로 빠진다


def test_entrance_whose_name_was_not_read_at_all_is_still_the_entrance():
    # 이름이 없어도: 공용부에서 문을 지나 들어와 다시 문을 지나야 집인 칸은 현관이다 (로비는 현관문 밖까지)
    room = entry_house([PlanSpace(names=["거실"], x_mm=1500, y_mm=2000), PlanSpace(names=["계단실"], x_mm=7500, y_mm=2000)])
    assert has_entry_cell(room)
    at = {l.text: l.at for l in room.labels}
    assert 3.0 < at["현관"][0] < 6.0 and 4.0 < at["현관"][1] < 6.0


def test_entrance_read_in_its_own_cell_is_left_alone():
    room = entry_house([PlanSpace(names=["거실"], x_mm=1500, y_mm=2000), PlanSpace(names=["현관"], x_mm=4500, y_mm=5000),
                        PlanSpace(names=["계단실"], x_mm=7500, y_mm=2000)])
    assert has_entry_cell(room)
    assert [l.at for l in room.labels if l.text == "현관"] == [(4.5, 5.0)]
