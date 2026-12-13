"""방 벽에 붙은 붙박이장(서랍장)을 창으로 읽지 않는다.

지예(2026-12-04): 집도면 오른쪽 아래 침실 옆 띠는 서랍장인데 큰 창으로 나왔다.
붙박이장 문은 벽 자리에 가는 선으로 여러 짝(구분선 셋 넘게)을 그리고, 바로 뒤에 얕은 칸(1.2 m 안)이 있다.
창은 두 짝(구분선 하나)이거나, 뒤가 방·발코니처럼 깊다.
"""
import math

from PIL import Image, ImageDraw

from worker.plan_doors import closet_back, closet_leaves, end_closets, ink_mask
from worker.plan_pixels import PxWall, dark_mask
from worker.plan_room import PlanOpening, PlanRead, PlanSpace, PlanSymbol, PlanWall, room_from_plan

MMPX = 40.0


def _wall_with_gap(panels: int, back_px: float | None):
    """세로벽 x=100 (y 20~280), y 80~170이 끊기고 가는 선 두 줄 + 구분선. back_px: 뒤(오른쪽) 나란한 벽까지 px"""
    img = Image.new("RGB", (300, 300), "white")
    d = ImageDraw.Draw(img)
    d.rectangle([98, 20, 102, 80], fill="black")
    d.rectangle([98, 170, 102, 280], fill="black")
    d.line([(98, 80), (98, 170)], fill=(90, 90, 90))
    d.line([(102, 80), (102, 170)], fill=(90, 90, 90))
    for i in range(1, panels):
        y = 80 + 90 * i / panels
        d.line([(98, y), (102, y)], fill=(60, 60, 60), width=1)
    walls = [PxWall(False, 100.0, 20.0, 280.0, 5.0, [(80.0, 170.0, True)])]
    if back_px is not None:
        x = 100 + back_px
        d.rectangle([x - 2, 20, x + 2, 280], fill="black")
        walls.append(PxWall(False, x, 20.0, 280.0, 5.0))
    return ink_mask(img), walls


def test_many_door_panels_with_a_shallow_space_behind_is_a_closet():
    ink, walls = _wall_with_gap(panels=8, back_px=900 / MMPX)
    assert closet_back(ink, walls[0], 80, 170, walls, MMPX) is walls[1]


def test_two_pane_window_is_not_a_closet():
    ink, walls = _wall_with_gap(panels=2, back_px=900 / MMPX)
    assert closet_back(ink, walls[0], 80, 170, walls, MMPX) is None


def test_many_panes_with_a_deep_room_behind_is_still_a_window():
    ink, walls = _wall_with_gap(panels=8, back_px=3000 / MMPX)
    assert closet_back(ink, walls[0], 80, 170, walls, MMPX) is None
    ink, walls = _wall_with_gap(panels=8, back_px=None)
    assert closet_back(ink, walls[0], 80, 170, walls, MMPX) is None



def test_closet_door_count_is_read_from_the_divider_lines():
    # 집도면 오른쪽 침실 붙박이장은 문 8짝(두 짝씩 넷). 짝 수 = 구분선 + 1
    for panels in (8, 5):
        ink, walls = _wall_with_gap(panels=panels, back_px=900 / MMPX)
        assert closet_leaves(ink, walls[0], 80, 170) == panels


def _niche(depth_px: float | None = 20, panels: int = 2):
    """복도 벽(y=100, x 150~280)이 옆벽(x=150)에서 끝나고, 그 너머 x=100 벽까지는 문 두 짝 기호만 그린 칸 (집도면 복도·침실 옆 수납장).
    depth_px: 문 줄에서 칸 뒤 벽까지 px (None이면 뒤 벽 없음)"""
    img = Image.new("RGB", (300, 300), "white")
    d = ImageDraw.Draw(img)
    d.rectangle([150, 98, 280, 102], fill="black")                       # 복도 벽
    d.rectangle([98, 60, 102, 200], fill="black")                        # 칸 왼쪽 벽 (위아래로 더 간다)
    walls = [PxWall(True, 100.0, 150.0, 280.0, 5.0), PxWall(False, 100.0, 60.0, 200.0, 5.0)]
    end = 100 + (depth_px or 80)
    d.rectangle([148, 98, 152, end], fill="black")                       # 칸 오른쪽 벽
    walls.append(PxWall(False, 150.0, 100.0, float(end), 5.0))
    if depth_px is not None:
        d.rectangle([100, end - 2, 150, end + 2], fill="black")          # 칸 뒤 벽
        walls.append(PxWall(True, float(end), 100.0, 150.0, 5.0))
    if panels:
        d.line([(103, 98), (147, 98)], fill=(90, 90, 90))
        d.line([(103, 102), (147, 102)], fill=(90, 90, 90))
        for i in range(1, panels):
            x = 103 + 44 * i / panels
            d.line([(x, 98), (x, 102)], fill=(60, 60, 60), width=1)
    return ink_mask(img), dark_mask(img), walls


def test_two_door_symbol_closing_a_shallow_niche_from_wall_to_wall_is_a_closet():
    # 지예(2026-12-08): 복도 쪽·침실 쪽 두 짝 문 수납장이 빈 칸으로 나왔다. 문 줄이 벽 조각 없이 기호뿐이라 벽에 끊긴 자리로 잡히지 않았다
    ink, dark, walls = _niche(depth_px=20)
    front, back = walls[0], walls[3]

    assert end_closets(ink, walls, MMPX, dark) == 1

    assert front.a == 100.0                                  # 복도 벽이 칸 건너편 벽까지 이어지고
    (g0, g1, glazed), = front.gaps                           # 그 사이가 문 자리
    assert abs(g0 - 102.5) <= 1 and abs(g1 - 147.5) <= 1 and glazed
    assert closet_back(ink, front, g0, g1, walls, MMPX) is back
    assert closet_leaves(ink, front, g0, g1) == 2


def test_two_door_symbol_in_front_of_a_deep_room_stays_as_it_was():
    # 전실·드레스룸 입구도 같은 두 짝 기호지만 뒤가 방이다
    for depth in (60, None):
        ink, dark, walls = _niche(depth_px=depth)
        assert end_closets(ink, walls, MMPX, dark) == 0
        assert walls[0].a == 150.0 and walls[0].gaps == []


def test_open_niche_without_a_door_symbol_stays_open():
    ink, dark, walls = _niche(depth_px=20, panels=0)
    assert end_closets(ink, walls, MMPX, dark) == 0
    assert walls[0].a == 150.0 and walls[0].gaps == []


def test_one_wide_pane_across_a_shallow_niche_is_not_a_closet():
    ink, dark, walls = _niche(depth_px=20, panels=1)
    assert end_closets(ink, walls, MMPX, dark) == 0


# ---- 3D: 문 자리는 트이고(창틀 없음) 뒤 칸에 붙박이장, 바깥벽은 그대로, 그 칸 이름은 붙박이장 ----
CW = [PlanWall(x1=0, y1=0, x2=5000, y2=0), PlanWall(x1=5000, y1=0, x2=5000, y2=4000),
      PlanWall(x1=5000, y1=4000, x2=0, y2=4000), PlanWall(x1=0, y1=4000, x2=0, y2=0),
      PlanWall(x1=4060, y1=0, x2=4060, y2=4000, exterior=False)]


def test_closet_becomes_open_front_and_a_storage_unit_and_its_misread_name_goes():
    room = room_from_plan(PlanRead(readable=True, scale_from="dimensions", walls=CW, exact=True,
                                   openings=[PlanOpening(type="sliding_door", wall=4, offset_mm=300, width_mm=3400, closet=True)],
                                   symbols=[PlanSymbol(kind="closet", x1=4110, y1=300, x2=4900, y2=3700)],
                                   spaces=[PlanSpace(names=["침실"], x_mm=2000, y_mm=2000),
                                           PlanSpace(names=["발코니"], x_mm=4500, y_mm=150)]))  # 수납장 상자 밖, 같은 칸
    assert [o.type for o in room.openings] == ["opening"]
    unit = [o for o in room.objects if o.category == "storage"]
    assert len(unit) == 1 and abs(unit[0].position[0] - 4.505) < 0.02 and abs(unit[0].position[2] - 2.0) < 0.02
    assert unit[0].bbox_m.w > 3.3 and unit[0].bbox_m.h >= 2.0
    assert round(-math.sin(unit[0].yaw_rad)) == -1   # 정면(문, orient.front_of)은 방 쪽(-x), 등은 바깥벽 쪽
    assert sorted(l.text for l in room.labels) == ["붙박이장", "침실"]   # 잘못 읽은 '발코니' 대신
    assert all(w.scanned.height_m == 2.4 for w in room.walls)


def test_unnamed_closet_next_to_the_stair_core_is_not_taken_for_the_lobby():
    # 집도면: 서랍장 띠 위가 계단실이다. 이름 없는 칸이 공용부에 붙으면 로비로 빠지는데, 붙박이장은 집이다
    walls = CW + [PlanWall(x1=0, y1=-3000, x2=5000, y2=-3000), PlanWall(x1=0, y1=-3000, x2=0, y2=0),
                  PlanWall(x1=5000, y1=-3000, x2=5000, y2=0)]
    room = room_from_plan(PlanRead(readable=True, scale_from="dimensions", walls=walls, exact=True,
                                   openings=[PlanOpening(type="sliding_door", wall=4, offset_mm=300, width_mm=3400, closet=True)],
                                   symbols=[PlanSymbol(kind="closet", x1=4110, y1=300, x2=4900, y2=3700)],
                                   spaces=[PlanSpace(names=["침실"], x_mm=2000, y_mm=2000),
                                           PlanSpace(names=["계단실"], x_mm=2500, y_mm=-1500)]))
    xs = {round(w.start[0], 2) for w in room.walls if abs(w.start[0] - w.end[0]) < 1e-6}
    assert 5.0 in xs  # 붙박이장 바깥 벽이 남는다


def test_closet_unit_is_split_by_door_pairs_and_its_front_stays_one_opening():
    """붙박이장 문 8짝: 수납장을 한 덩이(3.4 m에 문 두 짝)로 두지 않고 두 짝마다 한 칸(수납장 모델이 문 두 짝).
    문 자리는 트인 곳 하나 그대로 (도면도 문짝 줄만 긋고 여는 호는 없다)"""
    room = room_from_plan(PlanRead(readable=True, scale_from="dimensions", walls=CW, exact=True,
                                   openings=[PlanOpening(type="sliding_door", wall=4, offset_mm=300, width_mm=3400, closet=True, leaves=8)],
                                   symbols=[PlanSymbol(kind="closet", x1=4110, y1=300, x2=4900, y2=3700)],
                                   spaces=[PlanSpace(names=["침실"], x_mm=2000, y_mm=2000)]))
    assert [(o.type, o.width_m, o.hinge) for o in room.openings] == [("opening", 3.4, None)]
    units = sorted((o for o in room.objects if o.category == "storage"), key=lambda o: o.position[2])
    assert len(units) == 4 and all(abs(u.bbox_m.w - 0.85) < 0.002 for u in units)
    assert [round(u.position[2], 3) for u in units] == [0.725, 1.575, 2.425, 3.275]
    assert all(abs(u.position[0] - 4.505) < 0.02 and u.yaw_rad == units[0].yaw_rad for u in units)
    assert len({o.object_id for o in units}) == 4


def test_closet_with_an_odd_door_count_ends_with_a_single_door_unit():
    room = room_from_plan(PlanRead(readable=True, scale_from="dimensions", walls=CW, exact=True,
                                   openings=[PlanOpening(type="sliding_door", wall=4, offset_mm=300, width_mm=3000, closet=True, leaves=5)],
                                   symbols=[PlanSymbol(kind="closet", x1=4110, y1=300, x2=4900, y2=3300)],
                                   spaces=[PlanSpace(names=["침실"], x_mm=2000, y_mm=2000)]))
    widths = sorted(round(o.bbox_m.w, 3) for o in room.objects if o.category == "storage")
    assert widths == [0.6, 1.2, 1.2]


NICHE = CW + [PlanWall(x1=4060, y1=1000, x2=5000, y2=1000, exterior=False), PlanWall(x1=4060, y1=3000, x2=5000, y2=3000, exterior=False)]


def test_two_door_closet_is_one_unit_filling_its_niche_with_the_front_at_the_door_line():
    """두 짝 문 수납장(복도 옆): 칸 깊이만큼, 두 짝이라 한 칸, 문은 문 줄 쪽"""
    room = room_from_plan(PlanRead(readable=True, scale_from="dimensions", walls=NICHE, exact=True,
                                   openings=[PlanOpening(type="sliding_door", wall=4, offset_mm=1150, width_mm=1700, closet=True, leaves=2)],
                                   symbols=[PlanSymbol(kind="closet", x1=4110, y1=1150, x2=4900, y2=2850)],
                                   spaces=[PlanSpace(names=["복도"], x_mm=2000, y_mm=2000)]))
    assert [(o.type, o.width_m) for o in room.openings] == [("opening", 1.7)]
    unit, = [o for o in room.objects if o.category == "storage"]
    assert (unit.bbox_m.w, unit.bbox_m.d) == (1.7, 0.79)
    assert abs(unit.position[0] - 4.505) < 0.002 and abs(unit.position[2] - 2.0) < 0.002
    assert round(-math.sin(unit.yaw_rad)) == -1               # 정면은 복도 쪽(-x)
    assert "붙박이장" in [l.text for l in room.labels]


def test_closets_back_to_back_each_keep_their_own_unit():
    """집도면: 복도 쪽 수납장과 침실 쪽 수납장이 등을 맞대고 있다 (x=4060이 같이 쓰는 뒤 벽). 문 자리마다 제 뒤 칸의 수납장을 나눈다"""
    walls = NICHE + [PlanWall(x1=3200, y1=1000, x2=3200, y2=3000, exterior=False), PlanWall(x1=4800, y1=1000, x2=4800, y2=3000, exterior=False),
                     PlanWall(x1=3200, y1=1000, x2=4060, y2=1000, exterior=False), PlanWall(x1=3200, y1=3000, x2=4060, y2=3000, exterior=False)]
    room = room_from_plan(PlanRead(readable=True, scale_from="dimensions", walls=walls, exact=True,
                                   openings=[PlanOpening(type="sliding_door", wall=7, offset_mm=150, width_mm=1700, closet=True, leaves=4),
                                             PlanOpening(type="sliding_door", wall=8, offset_mm=150, width_mm=1700, closet=True, leaves=4)],
                                   symbols=[PlanSymbol(kind="closet", x1=4110, y1=1150, x2=4750, y2=2850),
                                            PlanSymbol(kind="closet", x1=3250, y1=1150, x2=4010, y2=2850)],
                                   spaces=[PlanSpace(names=["복도"], x_mm=2000, y_mm=2000)]))
    units = [o for o in room.objects if o.category == "storage"]
    assert sorted((round(u.position[0], 2), u.bbox_m.w) for u in units) == [(3.63, 0.85), (3.63, 0.85), (4.43, 0.85), (4.43, 0.85)]


# ---- 수납장 상자는 3D에 선 벽 면과 문 자리에서 만든다 (그림에서 읽은 상자는 벽 두께·자리가 3D와 다르다) ----
def _gaps(room, unit):
    """수납장 등 ↔ 뒤 벽 면(x = 4.9), 앞 ↔ 문 줄 벽 면(x = 4.11), m"""
    return round(4.9 - (unit.position[0] + unit.bbox_m.d / 2), 4), round(unit.position[0] - unit.bbox_m.d / 2 - 4.11, 4)


def test_closet_unit_sits_on_the_back_wall_face_even_when_the_drawn_box_is_shallower():
    """우리 집 도면: 그림의 벽이 3D 벽(0.1 · 0.2 m)보다 두껍게 그려져 읽은 상자가 뒤 벽 면에서 22 ~ 53 mm, 문 줄에서 40 mm 떠 있었다.
    수납장은 3D 문 줄 벽 면에서 뒤 벽 면까지 채운다"""
    room = room_from_plan(PlanRead(readable=True, scale_from="dimensions", walls=NICHE, exact=True,
                                   openings=[PlanOpening(type="sliding_door", wall=4, offset_mm=1150, width_mm=1700, closet=True, leaves=2)],
                                   symbols=[PlanSymbol(kind="closet", x1=4150, y1=1150, x2=4847, y2=2850)],  # 앞 40, 뒤 53 mm 뜬 상자
                                   spaces=[PlanSpace(names=["복도"], x_mm=2000, y_mm=2000)]))
    unit, = [o for o in room.objects if o.category == "storage"]
    assert _gaps(room, unit) == (0.0, 0.0) and unit.bbox_m.d == 0.79


def test_closet_unit_stands_behind_its_door_opening_even_when_the_drawn_box_is_off_to_the_side():
    """우리 집 도면: 읽은 상자가 문 자리에서 옆으로 42 mm 어긋나 있었다 (벽은 치수에 맞춰 옮기는데 상자는 그림 자리 그대로).
    수납장은 3D 문 자리 폭 그대로 그 뒤에 선다"""
    room = room_from_plan(PlanRead(readable=True, scale_from="dimensions", walls=NICHE, exact=True,
                                   openings=[PlanOpening(type="sliding_door", wall=4, offset_mm=1150, width_mm=1700, closet=True, leaves=2)],
                                   symbols=[PlanSymbol(kind="closet", x1=4110, y1=1108, x2=4900, y2=2808)],
                                   spaces=[PlanSpace(names=["복도"], x_mm=2000, y_mm=2000)]))
    unit, = [o for o in room.objects if o.category == "storage"]
    assert abs(unit.position[2] - 2.0) < 0.001 and unit.bbox_m.w == 1.7


def test_split_closet_units_fill_the_door_opening_and_reach_the_back_wall():
    """문 8짝 수납장(네 칸)도 같다: 읽은 상자가 옆으로 42 mm, 뒤로 22 mm 어긋나도 네 칸이 문 자리를 채우고 등은 뒤 벽 면"""
    room = room_from_plan(PlanRead(readable=True, scale_from="dimensions", walls=CW, exact=True,
                                   openings=[PlanOpening(type="sliding_door", wall=4, offset_mm=300, width_mm=3400, closet=True, leaves=8)],
                                   symbols=[PlanSymbol(kind="closet", x1=4110, y1=342, x2=4878, y2=3742)],
                                   spaces=[PlanSpace(names=["침실"], x_mm=2000, y_mm=2000)]))
    units = sorted((o for o in room.objects if o.category == "storage"), key=lambda o: o.position[2])
    assert [round(u.position[2], 3) for u in units] == [0.725, 1.575, 2.425, 3.275]
    assert all(_gaps(room, u) == (0.0, 0.0) and abs(u.bbox_m.w - 0.85) < 0.002 for u in units)
