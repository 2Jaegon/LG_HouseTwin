"""주방 상판(싱크대 라인)을 벽으로 보지 않는다.

지예(2026-12-04): 주방 라인을 벽으로 본다, 이상하게 생긴 벽들도 있다.
집도면 주방 상판은 벽에 붙은 깊이 0.6 m쯤 되는 색 칠한 띠다. 테두리는 가는 선, 안에 가스레인지·개수대 기호.
그 테두리와 기호 칸 선이 벽 조각으로 잡혀 상판 자리에 벽 7개가 섰고, 기호 때문에 두꺼워진 벽이 같은 자리에 한 번 더 생겼다.
"""
from PIL import Image, ImageDraw

from worker.plan_pixels import PxWall, drop_doubles, find_walls
from worker.plan_room import COUNTER_H_M
from worker.plan_symbols import counter_runs, drop_counter_lines, find_counters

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


# ---- 상판에 이어진 아일랜드(ㄱ자 상판) ----
# 지예(2026-12-04): 집도면 주방 아래 거실과 나뉘는 2.8 m 검은 막대는 아일랜드·상판이다. 허리 높이 낮은 상판으로.
# 막대 한쪽 끝은 상판 끝(상판 뒤 벽)에 붙고, 다른 끝은 바닥 한가운데서 끝난다. 방을 나누는 벽은 양쪽 끝이 다 벽에 닿는다.

def _with_bar(free_end: bool = True):
    img = _kitchen()
    d = ImageDraw.Draw(img)
    d.rectangle([120, 199, 200, 203], fill="black")        # 상판 끝에서 왼쪽으로 뻗은 막대
    if not free_end:
        d.rectangle([118, 20, 122, 280], fill="black")     # 막대 끝에 닿는 세로벽
    return img


def test_bar_leaving_the_counter_end_with_a_free_end_is_an_island():
    img = _with_bar()
    walls = drop_counter_lines(find_walls(img), find_counters(img, find_walls(img), MMPX))
    flags = counter_runs(walls, find_counters(img, find_walls(img), MMPX))
    islands = [w for w, f in zip(walls, flags) if f]
    assert len(islands) == 1 and islands[0].horiz and abs(islands[0].pos - 201) <= 1 and islands[0].a <= 125


def test_wall_behind_the_counter_and_a_bar_closed_by_a_wall_stay_walls():
    img = _with_bar(free_end=False)
    cs = find_counters(img, find_walls(img), MMPX)
    walls = drop_counter_lines(find_walls(img), cs)
    assert not any(counter_runs(walls, cs))
    img = _with_bar()
    cs = find_counters(img, find_walls(img), MMPX)
    walls = drop_counter_lines(find_walls(img), cs)
    back = [f for w, f in zip(walls, counter_runs(walls, cs)) if not w.horiz and abs(w.pos - 200) <= 1]
    assert back and not any(back)


def test_island_wall_is_waist_high_in_3d():
    from worker.plan_room import PlanRead, PlanWall, room_from_plan
    walls = [PlanWall(x1=0, y1=0, x2=5000, y2=0), PlanWall(x1=5000, y1=0, x2=5000, y2=4000),
             PlanWall(x1=5000, y1=4000, x2=0, y2=4000), PlanWall(x1=0, y1=4000, x2=0, y2=0),
             PlanWall(x1=1500, y1=2000, x2=4000, y2=2000, exterior=False, counter=True)]
    room = room_from_plan(PlanRead(readable=True, scale_from="dimensions", walls=walls, exact=True))
    low = [w for w in room.walls if w.scanned.height_m < 2]
    assert len(low) == 1 and abs(low[0].scanned.height_m - COUNTER_H_M) < 1e-9 and 0.8 <= COUNTER_H_M <= 0.95


def _kitchen_with_symbols():
    """_kitchen 상판에 집도면처럼 가스레인지(테두리 안에 화구 동그라미 둘)와 개수대(흰 네모)를 그린다"""
    img = _kitchen()
    d = ImageDraw.Draw(img)
    d.rectangle([182, 62, 196, 198], fill=COUNTER)          # _kitchen의 흰 칸을 지운다
    d.rectangle([184, 80, 194, 104], fill="white", outline=EDGE)
    d.ellipse([185, 82, 193, 90], outline=EDGE)
    d.ellipse([186, 84, 192, 88], fill=EDGE)
    d.ellipse([185, 94, 193, 102], outline=EDGE)
    d.ellipse([186, 96, 192, 100], fill=EDGE)
    d.line([184, 92, 194, 92], fill=EDGE)
    d.rectangle([184, 150, 194, 162], fill="white")
    for x in (185, 188, 191):                                # 개수대 옆 물받이 줄
        d.line([x, 168, x, 176], fill=EDGE)
    return img


def test_cooktop_and_sink_drawn_on_the_counter_are_found():
    """지예(2026-12-07): 도면만 올린 집 주방에 싱크대·쿡탑이 없다. 상판 안의 흰 네모는 개수대, 화구 동그라미가 든 칸은 가스레인지다.
    물받이 줄처럼 가는 선과 상판 뒤 벽은 기호가 아니다"""
    from worker.plan_symbols import counter_parts

    img = _kitchen_with_symbols()
    parts = counter_parts(img, find_counters(img, find_walls(img), MMPX), MMPX)
    assert sorted(p.kind for p in parts) == ["sink", "stove"]
    stove, sink = (next(p for p in parts if p.kind == k) for k in ("stove", "sink"))
    assert 183 <= stove.x0 <= 185 and 194 <= stove.x1 <= 196 and 79 <= stove.y0 <= 81 and 104 <= stove.y1 <= 106
    assert 183 <= sink.x0 <= 185 and 194 <= sink.x1 <= 196 and 149 <= sink.y0 <= 151 and 162 <= sink.y1 <= 164


def test_plain_counter_has_no_symbols():
    from worker.plan_symbols import counter_parts

    img = _kitchen()
    ImageDraw.Draw(img).rectangle([182, 62, 196, 198], fill=COUNTER)
    assert counter_parts(img, find_counters(img, find_walls(img), MMPX), MMPX) == []
