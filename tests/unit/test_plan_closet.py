"""방 벽에 붙은 붙박이장(서랍장)을 창으로 읽지 않는다.

지예(2026-12-04): 집도면 오른쪽 아래 침실 옆 띠는 서랍장인데 큰 창으로 나왔다.
붙박이장 문은 벽 자리에 가는 선으로 여러 짝(구분선 셋 넘게)을 그리고, 바로 뒤에 얕은 칸(1.2 m 안)이 있다.
창은 두 짝(구분선 하나)이거나, 뒤가 방·발코니처럼 깊다.
"""
import math

from PIL import Image, ImageDraw

from worker.plan_doors import closet_back, closet_leaves, ink_mask
from worker.plan_pixels import PxWall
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
