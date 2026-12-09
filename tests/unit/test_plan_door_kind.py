"""도면 문 기호 가리기 (지예 2026-12-08: "열리는 범위가 있는 게 문이고, 아니면 장인가? 그런 요소들 분석해서").

- 열리는 호가 있으면 여닫이문. 경첩과 열리는 쪽은 호에서 읽는다
- 호 없이 문짝 두 짝(양쪽 선 + 구분선)이고 뒤가 얕은 칸이면 붙박이장 (tests/unit/test_plan_closet.py)
- 호 없이 문짝 두 짝이고 뒤가 방·통로면 미닫이문. 여닫이로 그리지 않는다 (우리 집 전실 d5, 드레스룸 d14)
"""
import json

import pytest
from PIL import Image, ImageDraw

from core.models import Opening, Room
from worker.plan_doors import door_swing, ink_mask
from worker.plan_pixels import PxWall, find_walls
from worker.plan_room import PlanOpening, PlanRead, PlanWall, room_from_plan
from worker.plan_vector import vectorize


def _house(niche: bool = False) -> Image.Image:
    """10,000 × 6,250 mm 집 (1 px = 31.25 mm). 아래 바깥벽에 호를 그린 현관문, 가운데 가로 내벽(y=140)에 호 없는 두 짝 문 기호.
    niche면 내벽 위 4 px 자리에 벽을 하나 더 그어 문 뒤를 얕은 칸(약 690 mm)으로 막는다"""
    img = Image.new("RGB", (400, 300), "white")
    d = ImageDraw.Draw(img)
    for box in ([36, 36, 364, 44], [36, 236, 364, 244], [36, 36, 44, 244], [356, 36, 364, 244]):
        d.rectangle(box, fill="black")
    d.rectangle([80, 236, 112, 244], fill="white")                 # 현관문: 문짝 선 + 열리는 호
    d.line([(80, 208), (80, 240)], fill="black", width=2)
    d.arc([48, 208, 112, 272], 270, 360, fill="black", width=2)
    d.rectangle([40, 138, 180, 142], fill="black")                 # 내벽, x = 180..213이 문 자리 (약 1,030 mm)
    d.rectangle([213, 138, 360, 142], fill="black")
    d.line([(180, 139), (213, 139)], fill=(90, 90, 90))            # 문짝 두 짝: 양쪽 선 + 가운데 구분선
    d.line([(180, 141), (213, 141)], fill=(90, 90, 90))
    d.line([(196, 138), (196, 142)], fill=(50, 50, 50))
    if niche:
        d.rectangle([178, 116, 182, 142], fill="black")            # 칸 옆벽 둘과 뒤 벽
        d.rectangle([211, 116, 215, 142], fill="black")
        d.rectangle([178, 116, 215, 120], fill="black")
    d.line([(40, 16), (360, 16)], fill=(60, 60, 60))               # 치수선
    for tx in (40, 360):
        d.line([(tx, 11), (tx, 21)], fill=(60, 60, 60))
    d.line([(16, 40), (16, 240)], fill=(60, 60, 60))
    for ty in (40, 240):
        d.line([(11, ty), (21, ty)], fill=(60, 60, 60))
    return img


DIMS = {"top": [[10000]], "left": [[6250]]}


def _inner(room: Room):
    """가운데 내벽(y = 3.125 m)의 문·창"""
    walls = {w.wall_id: w for w in room.walls}
    return [o for o in room.openings if abs(walls[o.wall_id].start[1] - 3.125) < 0.1 and abs(walls[o.wall_id].end[1] - 3.125) < 0.1]


def test_arc_means_a_swing_door_hinged_where_the_arc_starts():
    room = room_from_plan(vectorize(_house(), DIMS).plan)
    entry, = [o for o in room.openings if o not in _inner(room)]
    assert (entry.type, entry.operation) == ("door", "swing")
    assert entry.hinge in ("start", "end") and entry.swing in ("left", "right")


def test_two_panels_without_an_arc_in_front_of_a_room_are_a_sliding_door():
    room = room_from_plan(vectorize(_house(), DIMS).plan)
    door, = _inner(room)
    assert (door.type, door.operation, door.sill_m) == ("door", "sliding", 0.0)
    assert door.hinge is None and door.swing is None      # 여닫이 두 짝(경첩 양쪽)으로 그리지 않는다
    assert door.width_m == pytest.approx(1.03, abs=0.07)


def test_two_panels_drawn_without_window_lines_are_a_sliding_door_too():
    # 드레스룸 입구(d14): 끊긴 자리에 창 선은 없고 구분선만 있다
    img = _house()
    walls = find_walls(img)
    for w in walls:
        w.gaps = [(a, b, False) for a, b, _ in w.gaps]
    plan = vectorize(img, DIMS, walls).plan
    door, = [o for o in plan.openings if o.width_mm < 1200 and o.hinge is None]
    assert (door.type, door.operation) == ("door", "sliding")


def test_two_panels_without_an_arc_closing_a_shallow_niche_are_a_closet_not_a_door():
    plan = vectorize(_house(niche=True), DIMS).plan
    front, = [o for o in plan.openings if o.width_mm < 1000]
    assert front.closet and front.type != "door" and front.operation == "swing"   # 수납장 앞. 미닫이문으로 세우지 않는다
    assert [s.kind for s in plan.symbols] == ["closet"]
    room = room_from_plan(plan)
    assert _inner(room) == [] or [o.type for o in _inner(room)] == ["opening"]
    assert [o.category for o in room.objects if o.object_id.startswith("cl")] == ["storage"]


def test_sliding_door_goes_from_the_plan_reading_into_the_room():
    walls = [PlanWall(x1=0, y1=0, x2=6000, y2=0), PlanWall(x1=6000, y1=0, x2=6000, y2=4000),
             PlanWall(x1=6000, y1=4000, x2=0, y2=4000), PlanWall(x1=0, y1=4000, x2=0, y2=0)]
    plan = PlanRead(readable=True, scale_from="dimensions", walls=walls, exact=True,
                    openings=[PlanOpening(type="door", wall=0, offset_mm=1000, width_mm=1070, operation="sliding"),
                              PlanOpening(type="door", wall=1, offset_mm=1000, width_mm=900, hinge="end", swing="left")])
    assert [(o.operation, o.hinge) for o in room_from_plan(plan).openings] == [("sliding", None), ("swing", "end")]


# ---- room.json: 여는 방식 칸이 없던 예전 집도 그대로 열린다 ----
def test_old_room_json_without_operation_loads_as_swing():
    old = {"opening_id": "d1", "type": "door", "wall_id": "w1", "offset_m": 1.0, "width_m": 0.9, "height_m": 2.1, "hinge": "both"}
    o = Opening.model_validate(old)
    assert o.operation == "swing" and o.hinge == "both"
    room = Room.model_validate_json(open("data/samples/synthetic_room.room.json", encoding="utf-8").read())
    assert {o.operation for o in room.openings} == {"swing"}


def test_operation_survives_a_save_and_only_takes_known_values():
    o = Opening(opening_id="d1", type="door", wall_id="w1", offset_m=1.0, width_m=1.0, height_m=2.1, operation="sliding")
    assert Opening.model_validate(json.loads(o.model_dump_json())).operation == "sliding"
    with pytest.raises(ValueError):
        Opening(opening_id="d1", type="door", wall_id="w1", offset_m=1.0, width_m=1.0, height_m=2.1, operation="folding")


def _narrow_balcony_door(arc: bool = True):
    """우리 집 주방 옆 발코니 문 (d10): 문틀이 벽 면보다 안쪽에서 시작해, 호가 벽 면에서 25 px까지 나간다 (끊긴 폭 20 px의 1.25배)"""
    img = Image.new("RGB", (90, 100), "white")
    d = ImageDraw.Draw(img)
    d.rectangle([58, 10, 62, 39], fill="black")                    # 세로벽 (x = 60), 문 자리 y = 40..60
    d.rectangle([58, 61, 62, 90], fill="black")
    d.rectangle([14, 32, 60, 36], fill="black")                    # 발코니 위아래 벽
    d.rectangle([14, 64, 60, 68], fill="black")
    d.line([(14, 62), (44, 62)], fill=(60, 60, 60))                # 창 선
    if arc:
        d.line([(33, 39), (57, 39)], fill=(40, 40, 40))            # 문짝 (경첩은 위쪽)
        d.arc([33, 18, 79, 60], 90, 180, fill=(40, 40, 40), width=2)
    return ink_mask(img), PxWall(horiz=False, pos=60, a=10, b=90, thick=4)


def test_arc_between_two_close_walls_still_says_which_way_the_door_opens():
    ink, wall = _narrow_balcony_door()
    # 경첩은 문 시작(위), 벽 자리가 작아지는 쪽(발코니)으로 열린다
    assert door_swing(ink, wall, 40, 60, mm_per_px=41) == ("start", -1)


def test_walls_around_a_door_without_an_arc_do_not_invent_a_swing():
    ink, wall = _narrow_balcony_door(arc=False)
    assert door_swing(ink, wall, 40, 60, mm_per_px=41) is None
