"""주방 상판(싱크대 라인)을 벽으로 보지 않는다.

지예(2026-12-04): 주방 라인을 벽으로 본다, 이상하게 생긴 벽들도 있다.
집도면 주방 상판은 벽에 붙은 깊이 0.6 m쯤 되는 색 칠한 띠다. 테두리는 가는 선, 안에 가스레인지·개수대 기호.
그 테두리와 기호 칸 선이 벽 조각으로 잡혀 상판 자리에 벽 7개가 섰고, 기호 때문에 두꺼워진 벽이 같은 자리에 한 번 더 생겼다.
"""
from PIL import Image, ImageDraw

from worker.plan_pixels import PxWall, drop_doubles, find_walls
from worker.plan_symbols import drop_counter_lines, find_counters

MMPX = 35.0
COUNTER = (148, 127, 96)   # 집도면 상판 색 (밤색 도는 회색)
WOOD = (233, 174, 104)
EDGE = (60, 60, 60)


def _kitchen():
    """바깥벽 7 px 집 (20,20)-(380,280), 가운데 세로벽 x=200 (5 px). 그 왼쪽에 상판 띠 x 180~197, y 60~200
    (깊이 17 px ≈ 0.6 m, 길이 4.9 m), 테두리 2 px, 가스레인지 칸(위 테 4 px)."""
    img = Image.new("RGB", (400, 300), "white")
    d = ImageDraw.Draw(img)
    d.rectangle([20, 20, 380, 280], fill=WOOD)
    for box in ([17, 17, 383, 23], [17, 277, 383, 283], [17, 17, 23, 283], [377, 17, 383, 283]):
        d.rectangle(box, fill="black")
    d.rectangle([198, 20, 202, 280], fill="black")
    d.rectangle([180, 60, 197, 200], fill=COUNTER)
    d.rectangle([180, 60, 181, 200], fill=EDGE)
    d.rectangle([180, 59, 197, 60], fill=EDGE)
    d.rectangle([180, 200, 197, 201], fill=EDGE)
    d.rectangle([183, 100, 195, 120], fill="white")
    d.rectangle([183, 100, 197, 103], fill="black")   # 가스레인지 칸 위 테가 벽에 붙어 벽 띠가 그만큼 두꺼워진다
    d.rectangle([183, 119, 195, 120], fill=EDGE)
    return img


def test_counter_strip_against_a_wall_is_found():
    img = _kitchen()
    cs = find_counters(img, find_walls(img), MMPX)
    assert len(cs) == 1
    c = cs[0]
    assert 178 <= c.x0 <= 182 and 196 <= c.x1 <= 199 and 58 <= c.y0 <= 61 and 199 <= c.y1 <= 203


def test_wood_floor_and_plain_rooms_are_not_counters():
    img = _kitchen()
    ImageDraw.Draw(img).rectangle([178, 55, 197, 205], fill=WOOD)   # 상판을 지우면
    assert find_counters(img, find_walls(img), MMPX) == []


def test_shaded_floor_along_a_wall_without_a_front_line_is_not_a_counter():
    # 집도면: 발코니 창 밑 나무 바닥이 그늘져 0.4 m 띠로 어둡다. 상판은 앞쪽(방 쪽) 긴 변에 테두리 선이 있다
    img = _kitchen()
    ImageDraw.Draw(img).rectangle([180, 59, 181, 201], fill=WOOD)
    assert find_counters(img, find_walls(img), MMPX) == []


def test_counter_outline_and_symbol_lines_are_not_walls():
    img = _kitchen()
    walls = drop_counter_lines(find_walls(img), find_counters(img, find_walls(img), MMPX))
    inner = [w for w in walls if not (w.horiz and w.pos in (20.5, 280.5)) and not (not w.horiz and w.pos in (20.5, 380.5))]
    assert len(inner) == 1 and not inner[0].horiz and abs(inner[0].pos - 200) <= 1 and inner[0].a <= 25 and inner[0].b >= 275


def test_lines_inside_a_counter_go_but_the_wall_behind_and_a_wall_reaching_out_stay():
    c = find_counters(_kitchen(), find_walls(_kitchen()), MMPX)
    walls = [PxWall(False, 200.0, 20.0, 280.0, 5.0),        # 상판 뒤 벽
             PxWall(False, 180.8, 60.0, 200.0, 2.0),        # 상판 앞 테두리
             PxWall(True, 101.5, 181.0, 197.0, 4.0),        # 가스레인지 칸 선
             PxWall(True, 200.0, 120.0, 200.0, 5.0)]        # 상판 끝에서 방으로 뻗은 벽 (상판 밖까지 간다)
    kept = drop_counter_lines(walls, c)
    assert kept == [walls[0], walls[3]]


def test_a_thicker_piece_on_the_same_wall_line_is_not_a_second_wall():
    # 집도면: 가스레인지 기호가 벽에 붙은 구간만 벽 띠가 9 px로 두꺼워져, 같은 자리에 벽이 한 번 더 섰다
    wall = PxWall(False, 320.2, 57.5, 237.0, 5.6)
    piece = PxWall(False, 318.5, 142.0, 165.0, 9.0)
    near = PxWall(False, 330.0, 142.0, 165.0, 5.0)    # 띠가 겹치지 않는 나란한 벽은 다른 벽
    assert drop_doubles([wall, piece, near]) == [wall, near]


# ---- 상판 끝에서 뻗은 벽 ----
# 집도면 주방과 거실 사이 2.8 m 벽. 한쪽 끝은 상판 뒤 벽에 붙고 다른 끝은 바닥 한가운데서 끝난다.

def test_bar_leaving_the_counter_end_stands_to_the_ceiling():
    """상판 끝에서 뻗어 한쪽 끝이 비어 있는 벽도 도면에 벽으로 그렸으면 천장까지 선다 (지예, 2026-12-08:
    "왜 벽이 저 만큼만 생성된거야? 천장까지 안가고?"). 12-04에는 아일랜드 막대로 보고 0.9 m로 세웠다.
    전에 읽어 둔 도면에 남아 있는 counter 표시도 높이를 낮추지 않는다"""
    from worker.plan_room import WALL_HEIGHT_M, PlanRead, PlanWall, room_from_plan
    walls = [PlanWall(x1=0, y1=0, x2=5000, y2=0), PlanWall(x1=5000, y1=0, x2=5000, y2=4000),
             PlanWall(x1=5000, y1=4000, x2=0, y2=4000), PlanWall(x1=0, y1=4000, x2=0, y2=0),
             PlanWall(x1=1500, y1=2000, x2=5000, y2=2000, exterior=False, counter=True)]
    room = room_from_plan(PlanRead(readable=True, scale_from="dimensions", walls=walls, exact=True))
    assert {w.scanned.height_m for w in room.walls} == {WALL_HEIGHT_M}
