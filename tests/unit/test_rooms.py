"""방 나누기: 벽으로 닫힌 칸마다 방 하나. 벽 양쪽 면이 어느 방을 보는지도 정한다."""
from types import SimpleNamespace as W

from worker.rooms import find_rooms, name_rooms


def walls(*segs):
    return [W(wall_id=f"w{i + 1}", start=a, end=b) for i, (a, b) in enumerate(segs)]


BOX = [((0, 0), (8, 0)), ((8, 0), (8, 5)), ((8, 5), (0, 5)), ((0, 5), (0, 0))]


def test_one_room_owns_every_inside_face():
    rooms, sides = find_rooms(walls(*BOX))
    assert len(rooms) == 1 and abs(rooms[0]["area_m2"] - 40) < 1e-6
    rid = rooms[0]["room_id"]
    # 시계 반대로 도는 벽: 방은 벽 왼쪽에 있다
    assert all(sides[w] == {"left": [[0, 1, rid]], "right": []} for w in ("w1", "w2", "w3", "w4"))


def test_inner_wall_splits_into_two_rooms_and_each_face_looks_at_its_own_room():
    rooms, sides = find_rooms(walls(*BOX, ((3, 0), (3, 5))))  # 바깥벽 중간에 붙는 칸막이
    assert sorted(round(r["area_m2"]) for r in rooms) == [15, 25]
    small = next(r["room_id"] for r in rooms if round(r["area_m2"]) == 15)
    big = next(r["room_id"] for r in rooms if round(r["area_m2"]) == 25)
    assert sides["w5"] == {"left": [[0, 1, small]], "right": [[0, 1, big]]}  # (3,0)→(3,5): 왼쪽이 x<3
    assert sides["w1"]["left"] == [[0, 0.375, small], [0.375, 1, big]]   # 긴 바깥벽은 방마다 구간을 나눈다
    assert sides["w3"]["left"] == [[0, 0.625, big], [0.625, 1, small]]   # (8,5)→(0,5)
    assert sides["w4"]["left"] == [[0, 1, small]]


def test_room_ids_do_not_depend_on_wall_order():
    a, _ = find_rooms(walls(*BOX, ((3, 0), (3, 5))))
    b, _ = find_rooms(walls(((3, 5), (3, 0)), *BOX[::-1]))
    # 벽 번호가 바뀌면 id도 바뀌는 게 맞으니, 같은 번호로 순서만 섞어 본다
    ws = walls(*BOX, ((3, 0), (3, 5)))
    c, _ = find_rooms(ws[::-1])
    assert sorted(r["room_id"] for r in a) == sorted(r["room_id"] for r in c)
    assert len(b) == 2


def test_small_gaps_and_dangling_walls():
    ws = walls(((0, 0), (5, 0.04)), ((5.06, 0), (5, 3)), ((5, 3.05), (0, 3)), ((0.03, 3), (0, 0)), ((1, 1), (2, 1)))
    rooms, sides = find_rooms(ws)
    assert len(rooms) == 1 and abs(rooms[0]["area_m2"] - 15) < 0.5
    rid = rooms[0]["room_id"]
    assert sides["w5"] == {"left": [[0, 1, rid]], "right": [[0, 1, rid]]}  # 방 가운데 떠 있는 벽은 두 면 다 그 방


def test_open_walls_make_no_room():
    rooms, sides = find_rooms(walls(((0, 0), (5, 0)), ((5, 0), (5, 3))))
    assert rooms == [] and sides["w1"] == {"left": [], "right": []}


def test_names_come_from_what_is_inside():
    rooms, _ = find_rooms(walls(*BOX, ((3, 0), (3, 5)), ((3, 2.5), (8, 2.5))))
    things = [("bed", (1.5, 2.5)), ("sofa", (5, 1)), ("refrigerator", (5, 4))]
    names = {r["room_id"]: r["name"] for r in name_rooms(rooms, things)}
    at = lambda x, y: next(r["room_id"] for r in rooms if _inside((x, y), r["polygon"]))
    assert names[at(1.5, 2.5)] == "침실" and names[at(5, 1)] == "거실" and names[at(5, 4)] == "주방"


def test_unknown_rooms_get_plain_names_without_clashing():
    rooms, _ = find_rooms(walls(*BOX, ((3, 0), (3, 5)), ((6, 0), (6, 5))))
    names = sorted(r["name"] for r in name_rooms(rooms, [("bed", (1, 1)), ("bed", (7, 1))]))
    assert names == ["거실", "침실 1", "침실 2"]  # 단서가 없으면 가장 큰 방이 거실


def _inside(p, poly):
    x, y, c = p[0], p[1], False
    for (ax, ay), (bx, by) in zip(poly, poly[1:] + poly[:1]):
        if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay):
            c = not c
    return c


def test_crossing_walls_split_rooms_where_they_cross():
    # 도면에서 읽은 벽은 방 여러 개를 지나 길게 이어져서 서로 + 자로 지난다 (끝이 다른 벽에 닿지 않는다)
    rooms, _ = find_rooms(walls(*BOX, ((4, -0.2), (4, 5.2)), ((-0.2, 2), (8.2, 2))))
    assert sorted(round(r["area_m2"]) for r in rooms) == [8, 8, 12, 12]


def test_names_written_on_the_plan_win_over_guesses():
    rooms, _ = find_rooms(walls(*BOX, ((3, 0), (3, 5))))  # 왼쪽 3×5, 오른쪽 5×5
    labels = [W(text="침실", at=(1.5, 2.5)), W(text="거실", at=(6, 1)), W(text="주방 및 식당", at=(6, 4))]
    named = {round(r["area_m2"]): r["name"] for r in name_rooms(rooms, [], labels)}
    assert named == {15: "침실", 25: "거실"}  # 한 칸에 도면 이름이 여럿이면 이어 붙이지 않고 하나만 (거실 > 주방 > 침실 …)


def test_open_plan_cell_with_balcony_kitchen_living_labels_is_named_living():
    rooms, _ = find_rooms(walls(*BOX))
    labels = [W(text="발코니", at=(1, 1)), W(text="주방 및 식당", at=(4, 2)), W(text="거실", at=(6, 4))]
    assert [r["name"] for r in name_rooms(rooms, [], labels)] == ["거실"]


def test_same_plan_name_gets_numbers_and_unlabelled_room_stays_plain():
    rooms, _ = find_rooms(walls(*BOX, ((3, 0), (3, 5)), ((6, 0), (6, 5))))
    labels = [W(text="침실", at=(1, 1)), W(text="침실", at=(4, 1))]
    named = sorted(r["name"] for r in name_rooms(rooms, [], labels))
    assert named == ["방", "침실 1", "침실 2"]


# ---- 욕실 개수대는 세면대 (스캔·도면 모두 종류가 "sink" 하나라 자리로 가린다) ----
from worker.rooms import bath_sinks  # noqa: E402

TWO = [{"room_id": "r1", "name": "욕실 1", "polygon": [(0, 0), (3, 0), (3, 5), (0, 5)], "area_m2": 15},
       {"room_id": "r2", "name": "주방", "polygon": [(3, 0), (8, 0), (8, 5), (3, 5)], "area_m2": 25}]


def test_sink_in_a_room_named_bathroom_is_a_basin():
    assert bath_sinks([("s1", (1, 1)), ("s2", (6, 1))], TWO, [], []) == {"s1"}


def test_kitchen_zone_wins_over_room_name():
    z = [{"purpose": "kitchen", "name": None, "polygon_m": [(0, 0), (2, 0), (2, 2), (0, 2)]}]
    assert bath_sinks([("s1", (1, 1))], TWO, z, []) == set()


def test_zone_named_bathroom_makes_a_basin():
    z = [{"purpose": "other", "name": "화장실", "polygon_m": [(5, 0), (7, 0), (7, 2), (5, 2)]}]
    assert bath_sinks([("s2", (6, 1))], TWO, z, []) == {"s2"}


def test_without_closed_room_a_nearby_toilet_decides():
    near = [("toilet", (1.2, 0)), ("stove", (5, 0))]
    assert bath_sinks([("s1", (0, 0))], [], [], near) == {"s1"}
    kitchen = [("toilet", (1.8, 0)), ("stove", (0.8, 0))]  # 주방 가전이 더 가깝다
    assert bath_sinks([("s1", (0, 0))], [], [], kitchen) == set()
    assert bath_sinks([("s1", (0, 0))], [], [], [("toilet", (4, 0))]) == set()  # 너무 멀다


def test_area_sides_follow_drawn_zones_not_closed_rooms():
    """벽지를 영역(직접 그린 것) 단위로: 벽 면마다 앞에 있는 영역 구간. 벽으로 닫히지 않은 영역도 된다."""
    from worker.rooms import area_sides
    ws = walls(*BOX)  # 칸막이 없는 한 칸 집을 왼쪽 3 m 주방, 오른쪽 5 m 거실 영역으로 나눴다
    zones = [{"id": "zk", "polygon": [[0, 0], [3, 0], [3, 5], [0, 5]]}, {"id": "zl", "polygon": [[3, 0], [8, 0], [8, 5], [3, 5]]}]
    sides = area_sides(ws, zones)
    (a0, a1, k), (b0, b1, l) = sides["w1"]["left"]
    assert (k, l) == ("zk", "zl") and a0 == 0 and b1 == 1 and abs(a1 - 0.375) < 0.02 and abs(b0 - 0.375) < 0.02
    assert sides["w1"]["right"] == []           # 집 밖
    assert sides["w4"]["left"] == [[0, 1, "zk"]]
    assert sides["w2"]["left"] == [[0, 1, "zl"]]


def test_area_sides_leave_faces_outside_any_zone_empty():
    from worker.rooms import area_sides
    sides = area_sides(walls(*BOX), [{"id": "z", "polygon": [[0, 0], [3, 0], [3, 5], [0, 5]]}])
    assert sides["w2"]["left"] == []


# 8 × 5 m 방 + 오른쪽 0.6 m 붙박이장 띠(w5~w7) + 위쪽 바깥에 닫히지 않은 덕트 상자(w8~w10)
CLOSET_HOME = [*BOX, ((8, 0), (8.6, 0)), ((8.6, 0), (8.6, 5)), ((8.6, 5), (8, 5)),
               ((2, 5), (2, 5.6)), ((2, 5.6), (2.6, 5.6)), ((2.6, 5.6), (2.6, 5.3))]


def _paint(segs, labels=()):
    from worker.rooms import is_nook, paint_sides
    ws = walls(*segs)
    cells, raw = find_rooms(ws)
    keep = {c["room_id"] for c in cells if not is_nook(c, labels)}
    return cells, keep, paint_sides(cells, raw, ws, keep)


def test_walls_of_a_closet_strip_take_the_room_next_to_it():
    """방으로 안 치는 좁은 칸(붙박이장 띠·발코니 바깥 띠) 벽도 맞닿은 방 벽지로 칠한다 (지예 12-16: 벽지를 골라도 안 바뀌는 벽)."""
    cells, keep, sides = _paint(CLOSET_HOME)
    (rid,) = keep
    assert rid == find_rooms(walls(*BOX))[0][0]["room_id"]  # 방 id는 그대로 (칠해 둔 벽지가 안 풀린다)
    for w in ("w5", "w6", "w7"):  # 띠 안쪽 면
        assert sides[w]["left"] == [[0, 1, rid]], w
    assert sides["w2"] == {"left": [[0, 1, rid]], "right": [[0, 1, rid]]}  # 방과 띠 사이 벽은 양쪽 다 그 방
    assert sides["w1"] == {"left": [[0, 1, rid]], "right": []}             # 보통 바깥벽은 그대로 (집 밖 면은 비움)


def test_walls_in_no_closed_cell_take_the_nearest_room():
    """닫히지 않은 덕트 상자처럼 어느 칸에도 안 닿은 벽: 1 m 안 가장 가까운 방"""
    _, keep, sides = _paint(CLOSET_HOME)
    (rid,) = keep
    for w in ("w8", "w9", "w10"):
        assert sides[w] == {"left": [[0, 1, rid]], "right": [[0, 1, rid]]}, w
    _, _, far = _paint([*BOX, ((2, 7), (2, 8))])  # 방에서 2 m 떨어진 벽은 그대로
    assert far["w5"] == {"left": [], "right": []}


def test_zone_faces_of_closet_strip_take_the_zone_just_inside_the_room():
    """영역 단위로 칠할 때도: 좁은 칸·덕트 벽 면은 맞닿은 방 안쪽 바로 그 자리 영역. 그 자리에 영역이 없으면 그대로 (집 전체 벽지)."""
    from worker.rooms import area_sides
    cells, keep, paint = _paint(CLOSET_HOME)
    ws, rooms = walls(*CLOSET_HOME), [c for c in cells if c["room_id"] in keep]
    whole = area_sides(ws, [{"id": "z", "polygon": [[0, 0], [8, 0], [8, 5], [0, 5]]}], paint, rooms)
    assert whole["w6"]["left"] == [[0, 1, "z"]] and whole["w2"]["right"] == [[0, 1, "z"]]
    assert whole["w9"] == {"left": [[0, 1, "z"]], "right": [[0, 1, "z"]]}
    assert whole["w1"]["right"] == []  # 집 밖 면은 그대로
    kitchen = area_sides(ws, [{"id": "zk", "polygon": [[0, 0], [3, 0], [3, 5], [0, 5]]}], paint, rooms)
    assert kitchen["w6"]["left"] == [] and kitchen["w2"]["right"] == []  # 붙박이장 앞은 주방 영역이 아니다
    assert kitchen["w9"] == {"left": [[0, 1, "zk"]], "right": [[0, 1, "zk"]]}  # 덕트는 주방 바로 위


def test_closet_strip_is_not_a_room():
    """붙박이장처럼 깊이 60 cm 남짓한 좁은 칸은 방으로 치지 않는다 (영역 미리 채우기·벽지 방 목록에서 빠진다)."""
    from worker.rooms import is_nook
    assert is_nook({"polygon": [[0, 0], [2.4, 0], [2.4, 0.6], [0, 0.6]], "area_m2": 1.44})
    assert is_nook({"polygon": [[0, 0], [3, 0], [3, 0.8], [0, 0.8]], "area_m2": 2.4})
    assert not is_nook({"polygon": [[0, 0], [1.5, 0], [1.5, 2.1], [0, 2.1]], "area_m2": 3.15})   # 좁은 욕실
    assert not is_nook({"polygon": [[0, 0], [1.2, 0], [1.2, 5], [0, 5]], "area_m2": 6.0})        # 복도


def test_closet_cell_marked_on_plan_is_not_a_room_even_if_a_bit_wide():
    """집도면 오른쪽 침실 옆 붙박이장 칸은 벽 사이 폭이 0.94 m라 좁은 칸 기준을 넘는다 (지예 2026-12-14: 붙박이장이 영역으로 잡힘).
    도면 읽기가 붙박이장 칸에 '붙박이장' 이름을 붙여 두니, 그 이름이 있으면 폭과 상관없이 방이 아니다."""
    from worker.rooms import is_nook
    closet = {"polygon": [[18.92, 9.07], [19.86, 9.07], [19.86, 13.49], [18.92, 13.49]], "area_m2": 4.155}
    assert not is_nook(closet)  # 폭만 보면 방
    assert is_nook(closet, [W(text="붙박이장", at=(19.39, 11.28))])
    assert not is_nook(closet, [W(text="붙박이장", at=(17, 11))])  # 다른 칸 이름
    bedroom = {"polygon": [[14.7, 9.07], [18.92, 9.07], [18.92, 13.49], [14.7, 13.49]], "area_m2": 18.652}
    assert not is_nook(bedroom, [W(text="침실", at=(16.8, 11.3))])


def test_thin_strip_outside_balcony_is_not_a_room():
    from worker.rooms import is_nook
    assert is_nook({"polygon": [[0, 0], [6, 0], [6, 0.3], [0, 0.3]], "area_m2": 1.8})
    assert is_nook({"polygon": [[0, 0], [9, 0], [9, 0.5], [0, 0.5]], "area_m2": 4.5})
    assert not is_nook({"polygon": [[0, 0], [1.2, 0], [1.2, 1.5], [0, 1.5]], "area_m2": 1.8})   # 작은 현관


def _house_with_balcony():
    """6 × 4 m 방 + 아래 1.5 m 폭 발코니(바깥벽 전체가 새시). 발코니와 방 사이 벽에도 창이 있다."""
    ws = walls(((0, 0), (6, 0)), ((6, 0), (6, 5.5)), ((6, 5.5), (0, 5.5)), ((0, 5.5), (0, 0)), ((0, 4), (6, 4)))
    ops = [W(type="window", wall_id="w3", offset_m=0.3, width_m=5.4), W(type="window", wall_id="w5", offset_m=1, width_m=2.4),
           W(type="window", wall_id="w1", offset_m=2, width_m=1.5)]
    return ws, ops


def test_cell_along_a_long_sash_is_a_balcony_not_a_room():
    from worker.rooms import balconies
    ws, ops = _house_with_balcony()
    rooms, sides = find_rooms(ws)
    bal = balconies(rooms, sides, ws, ops)
    assert [round(r["area_m2"], 1) for r in rooms if r["room_id"] in bal] == [9.0]
    names = sorted(r["name"] for r in name_rooms(rooms, [], (), bal))
    assert names == ["거실", "발코니"]


def test_narrow_unnamed_cell_is_a_hallway_not_a_room():
    rooms, _ = find_rooms(walls(*BOX, ((3, 0), (3, 5)), ((4.2, 0), (4.2, 5))))  # 가운데 1.2 m 폭 칸
    names = {round(r["area_m2"]): r["name"] for r in name_rooms(rooms, [], ())}
    assert names[6] == "복도" and "방" in names[15]


def test_auto_zone_fixes_for_houses_made_before():
    """예전에 도면 이름으로 미리 만든 영역: 붙박이장·좁은 칸의 '방'은 지우고, 발코니 칸의 '방'은 발코니로, 이어 붙인 이름은 하나로."""
    from worker.rooms import auto_zone_fixes
    closet = {"room_id": "c", "polygon": [[0, 0], [2.4, 0], [2.4, 0.6], [0, 0.6]], "area_m2": 1.44}
    bal = {"room_id": "b", "polygon": [[0, 4], [6, 4], [6, 5.5], [0, 5.5]], "area_m2": 9.0}
    big = {"room_id": "g", "polygon": [[10, 0], [18, 0], [18, 5], [10, 5]], "area_m2": 40.0}
    labels = [W(text="발코니", at=(11, 1)), W(text="주방 및 식당", at=(14, 2)), W(text="거실", at=(16, 4))]
    zones = [{"zone_id": "z1", "name": "방", "polygon_m": closet["polygon"]},
             {"zone_id": "z2", "name": "방 2", "polygon_m": bal["polygon"]},
             {"zone_id": "z3", "name": "발코니·주방 및 식당·거실", "polygon_m": big["polygon"]},
             {"zone_id": "z4", "name": "우리 방", "polygon_m": closet["polygon"]},   # 직접 이름을 바꾼 것은 그대로
             {"zone_id": "z5", "name": "방", "polygon_m": [[0, 0], [1, 0], [1, 1], [0, 1]]}]  # 칸과 모양이 다르면 그대로
    got = auto_zone_fixes(zones, [closet, bal, big], labels, nooks={"c"}, balcony_ids={"b"})
    assert got == [("z1", None), ("z2", "발코니"), ("z3", "거실")]


def test_zone_drawn_short_of_the_walls_still_paints_them():
    """스캔 벽처럼 영역 테두리가 벽 면까지 안 닿아도 1 m 안이면 그 영역 벽지 (지예 12-17: 스캔·고친 벽은 벽지가 안 바뀜)"""
    from worker.rooms import area_sides
    sides = area_sides(walls(*BOX), [{"id": "z", "polygon": [[0.3, 0.3], [7.7, 0.3], [7.7, 4.7], [0.3, 4.7]]}])
    for w in ("w1", "w2", "w3", "w4"):
        assert sides[w] == {"left": [[0, 1, "z"]], "right": []}, w


def test_near_zone_does_not_reach_through_the_wall():
    """칸막이 건너편 영역은 가까워도 이쪽 면을 칠하지 않는다"""
    from worker.rooms import area_sides
    sides = area_sides(walls(*BOX, ((3, 0), (3, 5))), [{"id": "zk", "polygon": [[0, 0], [3, 0], [3, 5], [0, 5]]}])
    assert sides["w5"] == {"left": [[0, 1, "zk"]], "right": []}


def test_short_unpainted_ends_of_a_face_take_the_next_piece():
    """벽 끝 몇 cm만 영역 밖이면 이어 칠한다 (옮긴 벽·스캔 벽 끝이 집 전체 색으로 남았다)"""
    from worker.rooms import area_sides
    sides = area_sides(walls(((-0.2, 0), (8, 0))), [{"id": "z", "polygon": [[0, 0], [8, 0], [8, 5], [0, 5]]}])
    assert sides["w1"]["left"] == [[0, 1, "z"]]
