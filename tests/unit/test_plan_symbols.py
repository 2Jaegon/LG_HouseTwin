"""욕실 설비를 도면 기호에서 읽는다: 욕조·변기·세면대 기호의 안쪽(선으로 둘러싸인 흰 칸)을 찾고, 놓을 자리는 코드가 정한다.

지예(2026-12-04): 욕조 없는 욕실에 욕조가 놓이고 변기·세면대가 반대로 놓였다. 크기 규칙이 아니라 도면 그대로.
"""
import math

from PIL import Image, ImageDraw

from worker.plan_pixels import PxWall
from worker.plan_room import PlanRead, PlanSpace, PlanSymbol, PlanWall, room_from_plan
from worker.plan_symbols import find_symbols

MMPX = 40.0  # 집도면 해상도 (약 40 mm/px)
LINE = (120, 120, 120)
FLOOR = (222, 234, 244)


def px(mm: float) -> float:
    return mm / MMPX


def _bath(tub: bool, door_tl: bool = True):
    """2.2 m × 2.0 m 욕실 하나. 벽 중심선 (0,0)-(2200,2000) mm, 그림 여백 400 mm.
    tub: 위 벽에 욕조. 오른쪽 벽에 세면대(위)와 변기(아래, 물탱크가 벽에 붙음). 문은 왼쪽 벽 아래(열리는 호가 벽에 닿음)."""
    pad, T = 400, 200
    W, H = 2200 + 2 * pad, 2000 + 2 * pad
    img = Image.new("RGB", (int(px(W)), int(px(H))), "white")
    d = ImageDraw.Draw(img)
    P = lambda x, y: (px(x + pad), px(y + pad))
    d.rectangle([P(0, 0), P(2200, 2000)], fill=FLOOR)
    for (x0, y0, x1, y1) in ((-T / 2, -T / 2, 2200 + T / 2, T / 2), (-T / 2, 2000 - T / 2, 2200 + T / 2, 2000 + T / 2),
                             (-T / 2, -T / 2, T / 2, 2000 + T / 2), (2200 - T / 2, -T / 2, 2200 + T / 2, 2000 + T / 2)):
        d.rectangle([P(x0, y0), P(x1, y1)], fill="black")
    walls = [PxWall(True, px(pad), px(pad - T / 2), px(pad + 2200 + T / 2), px(T)),
             PxWall(True, px(pad + 2000), px(pad - T / 2), px(pad + 2200 + T / 2), px(T)),
             PxWall(False, px(pad), px(pad - T / 2), px(pad + 2000 + T / 2), px(T)),
             PxWall(False, px(pad + 2200), px(pad - T / 2), px(pad + 2000 + T / 2), px(T))]
    if tub:  # 욕조: 바깥 테 1.7 × 0.75 m, 안쪽 1.5 × 0.55 m
        d.rounded_rectangle([P(150, 100), P(1850, 850)], radius=px(60), fill="white", outline=LINE, width=2)
        d.rounded_rectangle([P(250, 200), P(1750, 750)], radius=px(200), fill="white", outline=LINE, width=2)
        d.ellipse([P(1600, 440), P(1660, 500)], fill=LINE)  # 배수구
    # 세면대: 오른쪽 벽에 붙은 타원, 벽과 나란히 길다 (안쪽 0.3 × 0.45 m)
    d.ellipse([P(1660, 1000), P(2040, 1500)], fill="white", outline=LINE, width=2)
    # 변기: 오른쪽 벽에 물탱크(0.2 × 0.42 m), 벽에서 멀어지는 쪽으로 긴 변기 (안쪽 0.42 × 0.3 m)
    d.rectangle([P(1880, 1520), P(2090, 1950)], fill="white", outline=LINE, width=2)
    d.ellipse([P(1380, 1560), P(1880, 1910)], fill="white", outline=LINE, width=2)
    if door_tl:  # 문 열리는 호: 왼쪽 벽 경첩, 벽에 닿는 흰 부채꼴
        d.pieslice([P(-700, 1100), P(900, 2700)], 270, 360, fill="white", outline=LINE, width=2)
    return img, walls


def _kinds(symbols):
    return sorted(s.kind for s in symbols)


def test_tub_toilet_and_basin_are_found_from_their_drawn_shapes():
    img, walls = _bath(tub=True)
    got = find_symbols(img, walls, MMPX)
    assert _kinds(got) == ["bathtub", "bowl", "bowl"]
    tub = next(s for s in got if s.kind == "bathtub")
    cx, cy = ((tub.x0 + tub.x1) / 2 - px(400)) * MMPX, ((tub.y0 + tub.y1) / 2 - px(400)) * MMPX
    assert abs(cx - 1000) < 120 and abs(cy - 475) < 120


def test_no_tub_symbol_no_tub():
    img, walls = _bath(tub=False)
    assert _kinds(find_symbols(img, walls, MMPX)) == ["bowl", "bowl"]


def test_door_swing_and_white_corners_against_walls_are_not_fixtures():
    # 문 부채꼴·벽과 설비 사이 흰 틈은 벽에 닿아 있다. 설비 안쪽은 테두리로 벽과 떨어져 있다
    img, walls = _bath(tub=False, door_tl=True)
    for s in find_symbols(img, walls, MMPX):
        assert (s.x1 - s.x0) * MMPX < 700 and (s.y1 - s.y0) * MMPX < 700


def test_square_floor_tiles_are_not_fixtures():
    img, walls = _bath(tub=False, door_tl=False)
    d = ImageDraw.Draw(img)
    for i in range(1, 7):  # 0.3 m 바닥 타일 줄 (왼쪽 반)
        x = px(400 + i * 150)
        d.line([(x, px(400 + 900)), (x, px(400 + 1950))], fill=LINE, width=1)
        y = px(400 + 900 + i * 150)
        d.line([(px(450), y), (px(400 + 1000), y)], fill=LINE, width=1)
    assert _kinds(find_symbols(img, walls, MMPX)) == ["bowl", "bowl"]


# ---- 찾은 기호로 놓기 (m, 평면 좌표) ----
BW = [PlanWall(x1=0, y1=0, x2=2200, y2=0), PlanWall(x1=2200, y1=0, x2=2200, y2=2000),
      PlanWall(x1=2200, y1=2000, x2=0, y2=2000), PlanWall(x1=0, y1=2000, x2=0, y2=0)]


def _room(symbols):
    return room_from_plan(PlanRead(readable=True, scale_from="dimensions", walls=BW, exact=True,
                                   spaces=[PlanSpace(names=["욕실"], x_mm=1100, y_mm=1000)], symbols=symbols))


def _back(o):
    """모델 등 쪽 단위 벡터 (평면). 정면이 (−sin yaw, cos yaw)(orient.front_of)라 등은 그 반대"""
    return (round(math.sin(o.yaw_rad)), round(-math.cos(o.yaw_rad)))


def test_fixtures_follow_the_drawn_symbols():
    # 오른쪽 욕실(집도면): 위에 욕조, 오른쪽 벽에 세면대(위)·변기(아래)
    room = _room([PlanSymbol(kind="bathtub", x1=250, y1=200, x2=1750, y2=750),
                  PlanSymbol(kind="bowl", x1=1710, y1=1050, x2=1990, y2=1450),   # 벽과 나란히 길다 → 세면대
                  PlanSymbol(kind="bowl", x1=1420, y1=1600, x2=1840, y2=1870)])  # 벽 쪽으로 길다 → 변기
    by = {o.category: o for o in room.objects}
    assert sorted(by) == ["bathtub", "sink", "toilet"]
    assert _back(by["bathtub"]) == (0, -1) and abs(by["bathtub"].position[0] - 1.0) < 0.05
    assert _back(by["sink"]) == (1, 0) and _back(by["toilet"]) == (1, 0)
    assert by["sink"].position[2] < by["toilet"].position[2]  # 세면대가 위
    assert abs(by["toilet"].position[2] - 1.735) < 0.05


def test_bath_without_a_drawn_tub_gets_no_tub():
    # 왼쪽 욕실(집도면): 욕조 없이 아래 벽에 세면대(가운데)·변기(오른쪽 구석, 물탱크가 아래 벽)
    room = _room([PlanSymbol(kind="bowl", x1=1700, y1=1350, x2=1980, y2=1790),   # 세로로 길고 아래 벽이 가깝다 → 변기
                  PlanSymbol(kind="bowl", x1=900, y1=1550, x2=1340, y2=1830)])   # 아래 벽과 나란히 → 세면대
    by = {o.category: o for o in room.objects}
    assert sorted(by) == ["sink", "toilet"]
    assert _back(by["toilet"]) == (0, 1) and _back(by["sink"]) == (0, 1)
    assert by["sink"].position[0] < by["toilet"].position[0]


def test_bath_with_no_symbols_still_gets_basic_fixtures():
    assert {o.category for o in _room([]).objects} >= {"toilet", "sink"}
