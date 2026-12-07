"""도면 치수선 숫자로 벽 좌표를 맞추는 규칙.

AI는 치수선 눈금이 어디 있는지와 적힌 숫자만 읽는다. 벽 좌표는 코드가 그 숫자로 맞춘다.
치수가 적힌 벽은 숫자와 10 mm 안으로 같아야 한다.
"""
import pytest

from worker.plan_dims import DimChain, axis_knots, fit_axis
from worker.plan_room import PlanOpening, PlanRead, PlanWall, room_from_plan


def chain(side, ticks, values):
    return DimChain(side=side, ticks=ticks, values=values)


# ---------- 한 축 맞추기 ----------

def test_ticks_land_on_the_written_numbers():
    # AI가 읽은 눈금 자리는 조금씩 어긋났지만 숫자는 5,000 / 5,970
    knots, _ = axis_knots([chain("top", [0, 5150, 10800], [5000, 5970])])
    assert [t for _, t in knots] == [0, 5000, 10970]
    f = fit_axis(knots)
    assert f(5150) == 5000 and f(10800) == 10970


def test_wall_near_a_tick_snaps_to_it_and_between_ticks_is_stretched():
    knots, _ = axis_knots([chain("top", [0, 5100, 10000], [5000, 5000])])
    f = fit_axis(knots)
    assert f(5180) == 5000            # 눈금 근처 벽은 숫자 그대로
    assert f(7550) == pytest.approx(7500, abs=1)  # 눈금 사이는 비율대로 늘린다


def test_chain_starting_later_is_placed_by_a_shared_end():
    # 위: 12,600 한 줄. 아래: 6,000 / 3,900 이 오른쪽 끝을 같이 쓴다 → 아래 줄은 2,700에서 시작
    knots, _ = axis_knots([chain("top", [0, 12500], [12600]), chain("bottom", [2900, 8800, 12550], [6000, 3900])])
    assert sorted(t for _, t in knots) == [0, 2700, 8700, 12600]


def test_overall_dimension_wins_when_the_parts_do_not_add_up():
    # 오른쪽 전체 15,290인데 나눠 적은 숫자 합은 15,200 → 전체를 지키고 알린다
    parts = chain("right", [0, 800, 4330, 6630, 8980, 13400, 15200], [800, 3530, 2300, 2350, 4420, 1800])
    knots, warn = axis_knots([chain("right", [0, 15250], [15290]), parts])
    trues = sorted(t for _, t in knots)
    assert trues[0] == 0 and trues[-1] == 15290 and 13400 in trues
    assert warn and "15,290" in warn[0]


def test_two_close_but_different_ticks_both_survive():
    # 위 10,970, 아래 10,900: 70 mm 떨어진 다른 벽이다
    knots, _ = axis_knots([chain("top", [0, 5000, 10970, 19860], [5000, 5970, 8890]),
                           chain("bottom", [0, 5000, 10900, 19860], [5000, 5900, 8960])])
    trues = sorted(t for _, t in knots)
    assert 10900 in trues and 10970 in trues


def test_no_chains_means_identity():
    knots, warn = axis_knots([])
    f = fit_axis(knots)
    assert f(1234.5) == 1234.5 and warn == []


# ---------- 도면 전체 ----------

def lshape(dims=True):
    # 정답: 가로 9,000, 세로 6,000, 안쪽 벽 x=4,000. AI는 좌표를 3~4% 크게 어림했다
    walls = [PlanWall(x1=0, y1=0, x2=9300, y2=0), PlanWall(x1=9300, y1=0, x2=9300, y2=6200),
             PlanWall(x1=9300, y1=6200, x2=0, y2=6200), PlanWall(x1=0, y1=6200, x2=0, y2=0),
             PlanWall(x1=4150, y1=0, x2=4150, y2=6200, exterior=False)]
    chains = [chain("top", [0, 4150, 9300], [4000, 5000]), chain("left", [0, 6200], [6000])] if dims else []
    return PlanRead(readable=True, scale_from="dimensions", walls=walls, dims=chains,
                    openings=[PlanOpening(type="door", wall=4, offset_mm=3100, width_mm=900)])


def test_room_walls_match_written_dimensions():
    room = room_from_plan(lshape())
    xs = sorted({round(p[0] * 1000) for w in room.walls for p in (w.start, w.end)})
    ys = sorted({round(p[1] * 1000) for w in room.walls for p in (w.start, w.end)})
    assert xs == [0, 4000, 9000] and ys == [0, 6000]


def test_opening_keeps_its_relative_place_on_a_stretched_wall():
    room = room_from_plan(lshape())
    d = room.openings[0]
    assert d.width_m == 0.9 and d.offset_m == pytest.approx(3.0, abs=0.01)  # 3,100 / 6,200 × 6,000


def test_without_dims_nothing_changes():
    room = room_from_plan(lshape(dims=False))
    xs = sorted({round(p[0] * 1000) for w in room.walls for p in (w.start, w.end)})
    assert xs == [0, 4150, 9300]


def test_old_saved_readings_without_dims_still_load():
    old = '{"readable": true, "scale_from": "dimensions", "walls": [], "openings": []}'
    assert PlanRead.model_validate_json(old).dims == []
