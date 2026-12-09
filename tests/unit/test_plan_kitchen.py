"""도면만으로 만든 집 주방: 도면에 그린 상판·가스레인지·개수대를 3D 물건으로 놓는다.

지예(2026-12-07): 도면만 올린 집은 주방 오른쪽 벽에 상판도 싱크대도 쿡탑도 없다 (도면에는 그려져 있다).
그림에서 찾은 상판 띠(worker/plan_symbols.py)를 하부장 줄로, 그 안 기호를 싱크대·쿡탑으로 놓는다. 스캔이 주는 물건과 같은 종류·모양.
"""
import math

from worker.plan_room import COUNTER_H_M, PlanRead, PlanSpace, PlanSymbol, PlanWall, room_from_plan


def kitchen(symbols):
    """집 8 × 6 m. 오른쪽 벽(x = 8000) 안쪽에 상판 띠 x 7300 ~ 7900, y 1000 ~ 5500"""
    walls = [PlanWall(x1=0, y1=0, x2=8000, y2=0), PlanWall(x1=8000, y1=0, x2=8000, y2=6000),
             PlanWall(x1=8000, y1=6000, x2=0, y2=6000), PlanWall(x1=0, y1=6000, x2=0, y2=0)]
    return room_from_plan(PlanRead(readable=True, scale_from="dimensions", walls=walls, exact=True, symbols=symbols,
                                   spaces=[PlanSpace(names=["주방 및 식당"], x_mm=4000, y_mm=3000)]))


COUNTER = PlanSymbol(kind="counter", x1=7300, y1=1000, x2=7900, y2=5500)
STOVE = PlanSymbol(kind="stove", x1=7450, y1=1600, x2=7850, y2=2400)
SINK = PlanSymbol(kind="sink", x1=7450, y1=3600, x2=7850, y2=4100)


def front(o):
    return -math.sin(o.yaw_rad), math.cos(o.yaw_rad)


def test_counter_becomes_a_run_of_base_cabinets_with_their_backs_on_the_wall():
    room = kitchen([COUNTER])
    cabs = sorted((o for o in room.objects if o.category == "storage"), key=lambda o: o.position[2])
    assert len(cabs) == 5                                              # 4.5 m를 0.9 m 밑으로 고르게
    for o in cabs:
        assert o.bbox_m.h == COUNTER_H_M and o.position[1] == COUNTER_H_M / 2
        assert abs(o.bbox_m.w - 0.9) < 1e-6
        fx, fy = front(o)
        assert fx < -0.99 and abs(fy) < 0.01                           # 앞은 방 쪽(−x), 등은 오른쪽 벽
        assert abs((o.position[0] + o.bbox_m.d / 2) - 7.9) < 0.011     # 등은 벽 안쪽 면
        assert abs((o.position[0] - o.bbox_m.d / 2) - 7.3) < 0.011     # 앞은 도면 상판 앞 줄
    assert abs(cabs[0].position[2] - 0.45 - 1.0) < 0.011 and abs(cabs[-1].position[2] + 0.45 - 5.5) < 0.011


def test_cooktop_and_sink_sit_in_the_counter_top_where_the_plan_drew_them():
    room = kitchen([COUNTER, STOVE, SINK])
    by = {o.category: o for o in room.objects if o.category in ("stove", "sink")}
    stove, sink = by["stove"], by["sink"]
    assert (round(stove.position[0], 2), round(stove.position[2], 2)) == (7.65, 2.0)
    assert (round(sink.position[0], 2), round(sink.position[2], 2)) == (7.6, 4.15)   # 개수대(z 3.85)가 든 하부장 칸 자리
    assert abs(stove.bbox_m.w - 0.8) < 1e-6 and abs(stove.bbox_m.d - 0.4) < 1e-6   # 폭은 벽을 따라
    assert stove.bbox_m.h <= 0.06 and abs(stove.position[1] - stove.bbox_m.h / 2 - COUNTER_H_M) < 1e-6   # 상판 위 얇은 판
    assert abs(sink.position[1] + sink.bbox_m.h / 2 - COUNTER_H_M) < 1e-6                              # 개수대 위는 상판 높이
    for o in (stove, sink):
        assert front(o)[0] < -0.99
    assert sum(o.category == "storage" for o in room.objects) == 4                                      # 개수대 칸은 싱크대가 된다


def _box(o):
    """바닥에서 본 상자 (x0, z0, x1, z1)와 높이 (y0, y1). 주방 줄은 벽을 따라 놓여 돌림이 0 또는 90도"""
    along_z = abs(math.sin(o.yaw_rad)) > 0.5
    hx, hz = (o.bbox_m.d, o.bbox_m.w) if along_z else (o.bbox_m.w, o.bbox_m.d)
    x, y, z = o.position
    return (x - hx / 2, z - hz / 2, x + hx / 2, z + hz / 2), (y - o.bbox_m.h / 2, y + o.bbox_m.h / 2)


def test_sink_is_its_own_base_unit_not_buried_in_a_cabinet():
    """지예(2026-12-09): 도면으로 만든 집은 싱크대가 하부장 안에 묻혀 수전만 보였다.
    개수대 칸 하부장이 싱크대 자체(상판 높이까지, 그 칸 폭·깊이)가 되고, 다른 장과 겹치지 않는다"""
    room = kitchen([COUNTER, STOVE, SINK])
    sink = next(o for o in room.objects if o.category == "sink")
    assert sink.bbox_m.h == COUNTER_H_M and sink.position[1] == COUNTER_H_M / 2
    assert abs(sink.bbox_m.w - 0.9) < 1e-6 and abs(sink.bbox_m.d - 0.6) < 1e-6
    (sx0, sz0, sx1, sz1), _ = _box(sink)
    assert sz0 <= 3.85 <= sz1                                                    # 도면에 그린 개수대 자리를 품는다
    for o in room.objects:
        if o is sink or o.category not in ("storage", "stove"):
            continue
        (x0, z0, x1, z1), (y0, y1) = _box(o)
        across = min(x1, sx1) - max(x0, sx0) > 1e-6 and min(z1, sz1) - max(z0, sz0) > 1e-6
        assert not (across and min(y1, COUNTER_H_M) - max(y0, 0) > 1e-6), o.object_id


def test_symbols_without_a_counter_are_not_kitchen_things():
    room = kitchen([STOVE, SINK])
    assert [o for o in room.objects if o.category in ("stove", "sink", "storage")] == []


def test_counter_drawn_into_a_wall_is_cut_at_the_wall_face():
    """그림에서 찾은 상판 띠가 벽 두께까지 들어가 있어도 하부장은 벽 면에서 끝난다 (우리 집: 끝 칸이 아래 벽을 172 mm 뚫고 나왔다)"""
    from worker.clear_walls import overlaps
    walls = [PlanWall(x1=0, y1=0, x2=8000, y2=0), PlanWall(x1=8000, y1=0, x2=8000, y2=6000),
             PlanWall(x1=8000, y1=6000, x2=0, y2=6000), PlanWall(x1=0, y1=6000, x2=0, y2=0),
             PlanWall(x1=5000, y1=5400, x2=8000, y2=5400, exterior=False)]           # 상판 아래 끝을 지나는 벽 (면 5.35 ~ 5.45)
    room = room_from_plan(PlanRead(readable=True, scale_from="dimensions", walls=walls, exact=True,
                                   symbols=[PlanSymbol(kind="counter", x1=7300, y1=1000, x2=7950, y2=5500)],
                                   spaces=[PlanSpace(names=["주방 및 식당"], x_mm=4000, y_mm=3000)]))
    cabs = sorted((o for o in room.objects if o.category == "storage"), key=lambda o: o.position[2])
    assert overlaps(cabs, room.walls) == []
    assert abs(cabs[-1].position[2] + cabs[-1].bbox_m.w / 2 - 5.35) < 1e-6          # 끝 칸은 벽 면까지
    assert abs(cabs[0].position[0] + cabs[0].bbox_m.d / 2 - 7.9) < 1e-6             # 등은 벽 안쪽 면
    assert len({o.bbox_m.w for o in cabs}) == 1                                     # 칸 폭은 고르게
