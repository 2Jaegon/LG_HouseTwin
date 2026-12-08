"""도면 그림에서 문·창·발코니 창을 가리는 규칙 (집도면처럼 그린 합성 도면 "d").

지예 집도면에서 틀렸던 것:
- 문짝을 가는 선으로 그린 양개문(거실·현관)이 창이 됐다 → 열리는 호(부채꼴)가 있으면 문
- 다른 벽에 바로 붙은 방문이 아예 빠졌다 → 벽 끝과 다른 벽 사이 빈자리에 호가 있으면 문
- 벽에 붙은 주방 상판의 흰 칸(가스레인지·개수대)이 창이 됐다 → 벽 띠가 그대로 칠해져 있으면 벽
- 발코니 바깥 창을 방 창과 같게 만들었다 → 나란한 두 벽에 같은 자리 창이 있으면 바깥쪽이 발코니 창
  (지예 결정 2026-12-04: 발코니 바깥 창은 통창, 바닥 0.1 m 위부터 2.2 m까지)
"""
import io

import pytest
from PIL import Image

from plan_synth import draw_plan
from worker.plan_room import PlanOpening, PlanRead, PlanWall, room_from_plan
from worker.plan_vector import vectorize

TOL = 80  # mm. 합성 도면 1 px = 13 mm, 문 끝은 벽 끝·호 끝에서 몇 px 어긋날 수 있다


@pytest.fixture(scope="module")
def plan():
    data, truth = draw_plan("d")
    res = vectorize(Image.open(io.BytesIO(data)), truth["values"])
    assert res is not None
    return res.plan


def on_wall(plan, axis, at):
    """그 줄(x=at 세로벽 또는 y=at 가로벽) 위 문·창을 (종류, 시작, 끝) mm로. 시작·끝은 벽을 따라간 절대 좌표"""
    out = []
    for o in plan.openings:
        w = plan.walls[o.wall]
        if axis == "x" and abs(w.x1 - at) < 30 and abs(w.x2 - at) < 30:
            s = min(w.y1, w.y2) + o.offset_mm if w.y1 <= w.y2 else w.y1 - o.offset_mm - o.width_mm
        elif axis == "y" and abs(w.y1 - at) < 30 and abs(w.y2 - at) < 30:
            s = min(w.x1, w.x2) + o.offset_mm if w.x1 <= w.x2 else w.x1 - o.offset_mm - o.width_mm
        else:
            continue
        out.append((o.type, s, s + o.width_mm))
    return sorted(out, key=lambda t: t[1])


def near(found, kind, a, b):
    return any(k == kind and abs(s - a) <= TOL and abs(e - b) <= TOL for k, s, e in found)


def test_double_door_drawn_with_thin_leaf_lines_is_a_door(plan):
    assert near(on_wall(plan, "x", 5000), "door", 2000, 3600)


def test_plain_door_stays_a_door(plan):
    assert near(on_wall(plan, "x", 5000), "door", 5000, 5900)


def test_kitchen_counter_against_a_wall_is_not_a_window(plan):
    assert [o for o in on_wall(plan, "x", 5000) if o[0] != "door"] == []


def test_door_right_against_another_wall_is_found(plan):
    assert near(on_wall(plan, "y", 4000), "door", 4100, 4950)
    w = next(w for w in plan.walls if abs(w.y1 - 4000) < 30 and abs(w.y2 - 4000) < 30)
    assert max(w.x1, w.x2) == pytest.approx(5000, abs=30)  # 벽이 문 자리를 지나 옆 벽까지 간다


def test_balcony_outer_windows_are_balcony_windows(plan):
    outer = on_wall(plan, "y", 9000)
    assert near(outer, "balcony_window", 1000, 4000) and near(outer, "balcony_window", 6000, 11000)


def test_windows_between_rooms_and_balcony_are_glass_doors(plan):
    inner = on_wall(plan, "y", 7500)
    assert near(inner, "sliding_door", 1000, 4000) and near(inner, "sliding_door", 6000, 11000)


def test_outside_window_without_balcony_stays_a_window(plan):
    assert near(on_wall(plan, "x", 12000), "window", 1000, 3000)


def test_balcony_window_is_a_tall_window_in_3d():
    walls = [PlanWall(x1=0, y1=0, x2=6000, y2=0), PlanWall(x1=6000, y1=0, x2=6000, y2=4000),
             PlanWall(x1=6000, y1=4000, x2=0, y2=4000), PlanWall(x1=0, y1=4000, x2=0, y2=0)]
    plan = PlanRead(readable=True, scale_from="dimensions", walls=walls, exact=True,
                    openings=[PlanOpening(type="balcony_window", wall=0, offset_mm=1000, width_mm=4000)])
    o = room_from_plan(plan).openings[0]
    assert (o.type, o.sill_m, o.height_m) == ("window", 0.1, 2.1)


def door_on(plan, axis, at, a):
    w_ok = (lambda w: abs(w.x1 - at) < 30 and abs(w.x2 - at) < 30) if axis == "x" else (lambda w: abs(w.y1 - at) < 30 and abs(w.y2 - at) < 30)
    for o in plan.openings:
        w = plan.walls[o.wall]
        s = (min(w.y1, w.y2) if axis == "x" else min(w.x1, w.x2)) + o.offset_mm
        if o.type == "door" and w_ok(w) and abs(s - a) <= TOL:
            return o
    raise AssertionError("문 없음")


def test_doors_remember_which_side_the_hinge_is_and_which_way_they_open(plan):
    # 벽은 x·y가 커지는 쪽으로 간다. 왼쪽 = 벽을 따라 서서 왼쪽 (가로벽은 y+, 세로벽은 x-)
    side = door_on(plan, "x", 5000, 5000)      # 경첩 (5000, 5000), 문짝이 x+ 쪽으로 열린다
    assert (side.hinge, side.swing) == ("start", "right")
    top = door_on(plan, "y", 4000, 4100)       # 경첩 (4100, 4000), 문짝이 y+ 쪽으로
    assert (top.hinge, top.swing) == ("start", "left")
    assert door_on(plan, "x", 5000, 2000).hinge == "both"


def test_door_hinged_at_the_far_end():
    import numpy as np

    from worker.plan_doors import door_swing
    from worker.plan_pixels import PxWall

    ink = np.zeros((200, 200), dtype=bool)
    w = PxWall(horiz=True, pos=100, a=50, b=110, thick=6)
    for t in np.radians(np.linspace(0, 90, 400)):  # 경첩 = 끝(110, 100), 위쪽(y-)으로 열린다
        ink[int(round(100 - 60 * np.sin(t))), int(round(110 - 60 * np.cos(t)))] = True
    assert door_swing(ink, w, 50, 110) == ("end", -1)


def test_plan_door_direction_reaches_room_json_and_glb():
    import json

    from worker.glb import boxes_for_room

    p = PlanRead(readable=True, scale_from="dimensions", exact=True,
                 walls=[PlanWall(x1=0, y1=0, x2=4000, y2=0), PlanWall(x1=4000, y1=0, x2=4000, y2=3000),
                        PlanWall(x1=4000, y1=3000, x2=0, y2=3000), PlanWall(x1=0, y1=3000, x2=0, y2=0)],
                 openings=[PlanOpening(type="door", wall=0, offset_mm=1000, width_mm=900, hinge="end", swing="left")])
    room = room_from_plan(p)
    assert (room.openings[0].hinge, room.openings[0].swing) == ("end", "left")
    box = next(b for b in boxes_for_room(room) if b["kind"] == "door")
    assert box["extras"] == {"hinge": "end", "swing": "left"}
    json.dumps(box)


def test_double_door_stays_one_opening_hinged_at_both_ends_with_its_full_width():
    """양개문(호 두 개)은 문 하나: 폭은 두 짝을 합친 전체, 경첩 both. 문짝 두 장은 그리는 쪽(평면도·3D)이 반씩 나눠 그린다
    (스캔 쪽 양개문과 같은 모양이라야 3D가 한 번만 고쳐도 둘 다 맞는다)"""
    p = PlanRead(readable=True, scale_from="dimensions", exact=True,
                 walls=[PlanWall(x1=0, y1=0, x2=4000, y2=0), PlanWall(x1=4000, y1=0, x2=4000, y2=3000),
                        PlanWall(x1=4000, y1=3000, x2=0, y2=3000), PlanWall(x1=0, y1=3000, x2=0, y2=0)],
                 openings=[PlanOpening(type="door", wall=0, offset_mm=1000, width_mm=1600, hinge="both", swing="left")])
    room = room_from_plan(p)
    assert [(o.offset_m, o.width_m, o.hinge, o.swing) for o in room.openings] == [(1.0, 1.6, "both", "left")]


def test_thin_interior_wall_two_pane_gap_becomes_two_leaf_door_not_window():
    """현관이 있는 집에서 닫힌 안쪽 방 앞 얇은 내벽의 두 짝 선 문은 창턱 0.9m 창문이 아니라 문으로 만든다.
    열리는 호가 없으니 여닫이 두 짝(경첩 양쪽)이 아니라 미닫이다 (지예 2026-12-08)"""
    from PIL import ImageDraw

    img = Image.new("RGB", (400, 300), "white")
    d = ImageDraw.Draw(img)
    # 두꺼운 바깥벽(8 px): (40,40)-(360,240), 위·아래 치수선(10,000 mm, 6,250 mm)
    for box in ([36, 36, 364, 44], [36, 236, 364, 244], [36, 36, 44, 244], [356, 36, 364, 244]):
        d.rectangle(box, fill="black")
    # 현관문(아래 바깥벽 x=80..112): 현관문이 있어야 안쪽 닫힌 칸 앞 두 짝 문을 open_sealed_rooms가 연다
    d.rectangle([80, 236, 112, 244], fill="white")
    d.line([(80, 208), (80, 240)], fill="black", width=2)
    d.arc([48, 208, 112, 272], 270, 360, fill="black", width=2)
    # 얇은 내벽(4 px): y=140, 가운데 x=180..213(약 1,030 mm) 끊기고 가는 가로선 두 줄 + 가운데 세로 구분선 1개
    d.rectangle([40, 138, 180, 142], fill="black")
    d.rectangle([213, 138, 360, 142], fill="black")
    d.line([(180, 139), (213, 139)], fill=(90, 90, 90))
    d.line([(180, 141), (213, 141)], fill=(90, 90, 90))
    d.line([(196, 138), (196, 142)], fill=(50, 50, 50))
    # 치수선 (위 y=16: x=40..360 -> 10000mm, 왼쪽 x=16: y=40..240 -> 6250mm)
    d.line([(40, 16), (360, 16)], fill=(60, 60, 60))
    for tx in (40, 360):
        d.line([(tx, 11), (tx, 21)], fill=(60, 60, 60))
    d.line([(16, 40), (16, 240)], fill=(60, 60, 60))
    for ty in (40, 240):
        d.line([(11, ty), (21, ty)], fill=(60, 60, 60))

    res = vectorize(img, {"top": [[10000]], "left": [[6250]]})
    assert res is not None
    room = room_from_plan(res.plan)
    two_leaf = [o for o in room.openings if o.operation == "sliding"]
    assert len(two_leaf) == 1
    op = two_leaf[0]
    assert op.type == "door" and op.sill_m == 0.0 and op.hinge is None
