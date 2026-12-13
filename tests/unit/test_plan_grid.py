"""도면 치수로 직교 격자를 세우는 규칙 (2026-12-08, 1단계 마무리).

우리 집(집도면.jpg)은 왼쪽·오른쪽 치수 줄이 서로 다른 벽을 재고, 그림 비율도 숫자와 칸마다 다르다.
두 줄의 눈금을 한 줄로 섞어 늘이면 눈금 사이 6 ~ 17 px 구간의 배율이 32 ~ 73 mm/px(실제 41)가 되어,
눈금이 없는 벽·문 폭이 20 cm 넘게 늘거나 줄었다 (전실 → 큰 침실 문 0.87 m가 1.10 m).
"""
import pytest

from worker.plan_pixels import PxWall
from worker.plan_vector import Knot, _Axis, _axis, along_wall, wall_lines

BOX = (53.5, 57.5, 538.0, 443.5)  # 집 테두리 px (왼쪽, 위, 오른쪽, 아래)


def y_axis():
    """우리 집 세로축: 왼쪽 줄과 오른쪽 줄이 서로 다른 벽을 잰다"""
    left = [Knot(70.5, 0, "left", 15540), Knot(94.0, 1000, "left", 15540), Knot(193.5, 5120, "left", 15540),
            Knot(296.5, 9620, "left", 15540), Knot(394.5, 13440, "left", 15540), Knot(446.5, 15540, "left", 15540)]
    right = [Knot(59.5, -455, "right", 15290), Knot(76.5, 350, "right", 15290), Knot(168.5, 3900, "right", 15290),
             Knot(221.5, 6214, "right", 15290), Knot(279.0, 8578, "right", 15290), Knot(387.0, 13024, "right", 15290),
             Knot(428.5, 14835, "right", 15290)]
    return _Axis(sorted(left + right, key=lambda k: k.px), 41.33)


def test_tick_binds_the_wall_it_reaches_first_from_its_own_side():
    # 왼쪽 1,000 눈금(94 px)은 왼쪽 발코니 윗벽(96.5 px)의 치수다. 3.5 px 떨어진 오른쪽 침실 창 벽(90.5 px)은
    # 오른쪽 줄 눈금 사이에 있으니 오른쪽 줄 비율로 선다 (전에는 둘 다 1,000이라 침실이 25 cm 짧아졌다)
    left_top = PxWall(True, 96.5, 53.5, 177.0, 7)
    right_window = PxWall(True, 90.5, 320.2, 409.1, 5)
    pos = wall_lines([left_top, right_window], _Axis([], 40.78), y_axis(), BOX)
    assert pos[0] == 1000
    assert pos[1] == pytest.approx(350 + (90.5 - 76.5) * (3900 - 350) / (168.5 - 76.5), abs=1)


def test_wall_without_a_tick_follows_the_chain_on_its_own_side_only():
    # 오른쪽 벽 사이(279 ~ 387 px)에 왼쪽 눈금 296.5 px(9,620)가 끼어도 오른쪽 벽은 오른쪽 줄 비율 그대로다.
    # 섞어 늘이면 279 ~ 296.5 px 구간이 57 mm/px가 되어 수납장 칸막이가 15 cm 밀린다
    ay = y_axis()
    assert ay.free(294.5, near_lo=False) == pytest.approx(8578 + 15.5 * (13024 - 8578) / 108, abs=1)
    assert ay.free(294.5, near_lo=True) == pytest.approx(5120 + 101 * (9620 - 5120) / 103, abs=1)


def test_short_wall_drawn_on_the_same_line_as_a_longer_wall_stands_on_that_line():
    # 덕트 아랫벽(76 px, 305 ~ 320)은 주방 발코니 윗벽(74.5 px, 177 ~ 305)에 이어 그린 한 줄이다.
    # 오른쪽 800 눈금(76.5 px)을 따로 받으면 덕트가 발코니 안으로 35 cm 내려온다
    balcony_top = PxWall(True, 74.5, 177.0, 305.5, 7)
    duct_bottom = PxWall(True, 76.0, 305.5, 320.2, 4)
    pos = wall_lines([balcony_top, duct_bottom], _Axis([], 40.78), y_axis(), BOX)
    assert pos == [0, 0]


def test_opening_keeps_its_drawn_share_between_the_walls_it_sits_between():
    # 세로벽(409 px)에 가로벽 둘(277.6 px → 8,578 · 317.5 px → 10,163)이 닿고 그 사이에 문(281 ~ 302 px)이 있다.
    # 문은 두 벽 사이 비율 그대로: 21 px × (1,585 / 39.9) = 0.83 m. 다른 변 눈금이 사이에 끼어도 늘지 않는다
    anchors = [(62.5, -455.0), (277.6, 8578.0), (317.5, 10163.0), (426.5, 14835.0)]
    s, e = along_wall(anchors, 281.0, 41.33), along_wall(anchors, 302.0, 41.33)
    assert e - s == pytest.approx(21 * 1585 / 39.9, abs=1)
    assert 8578 < s < e < 10163


def test_walls_between_two_dimensioned_walls_keep_their_drawn_share_of_the_gap():
    # 눈금은 벽 가운데에서 몇 px 비껴 그려진다 (우리 집 왼쪽 위 5,000 눈금은 173.5 px, 벽은 177 px).
    # 눈금 없는 벽은 눈금 자리가 아니라 치수를 받은 두 벽 줄 사이에서 그림 비율대로 선다:
    # 복도 벽(128 px)은 0(53.5 px)과 5,000(177 px) 사이 60.3 % 자리. 눈금 px로 늘이면 12 cm 밀리고 그 옆 문이 6 cm 준다
    ax = _Axis([Knot(51.5, 0, "top", 19860), Knot(173.5, 5000, "top", 19860), Knot(323.5, 10970, "top", 19860)], 40.78)
    left, corridor, mid, far = (PxWall(False, 53.5, 96.5, 443.5, 7), PxWall(False, 128.0, 192.5, 297.5, 4),
                                PxWall(False, 177.0, 74.5, 443.5, 4), PxWall(False, 320.2, 57.5, 237.0, 5.6))
    pos = wall_lines([left, corridor, mid, far], ax, _Axis([], 41.33), BOX)
    assert pos[0] == 0 and pos[2] == 5000 and pos[3] == 10970
    assert pos[1] == pytest.approx(5000 * (128.0 - 53.5) / (177.0 - 53.5), abs=1)
    assert ax.free(128.0, near_lo=True) == pytest.approx(pos[1], abs=1)  # 벽 끝·기호도 같은 줄자를 쓴다
def test_parts_that_do_not_add_up_to_the_total_are_spread_in_proportion():
    # 오른쪽 줄: 나눠 적은 합 15,200, 전체 15,290. 한 칸(첫 칸 800 → 890)에 몰지 않고 칸 길이에 비례해 나눈다
    parts = [800, 3530, 2300, 2350, 4420, 1800]
    ticks = [59.5, 76.5, 168.5, 221.5, 279.0, 387.0, 428.5]
    warn = []
    knots = _axis([("right", [59.5, 428.5], [15290.0]), ("right", ticks, [float(v) for v in parts])], warn)
    got = [k.mm - knots[0].mm for k in knots]
    k = 15290 / 15200
    want = [0.0]
    for v in parts:
        want.append(want[-1] + v * k)
    assert got == pytest.approx(want, abs=0.5)
    assert max(abs((b - a) - v) for a, b, v in zip(got, got[1:], parts)) < 30  # 칸마다 30 mm 안
    assert len(warn) == 1 and "15,200" in warn[0] and "15,290" in warn[0] and "비례" in warn[0]
