"""도면과 스캔이 다를 때 (지예, 2026-12-07): 벽의 구조·크기는 도면, 스캔은 디테일과 물건.

- 도면 벽은 스캔과 달라도 옮기지 않고, 스캔에만 있는 벽은 달지 않고, 스캔에 없는 도면 벽도 빼지 않는다.
- 단, 스캔에서 뚫려 있는 곳(스캔 바닥이 지나가는 곳)을 도면 벽이 막으면 그 구간만 트인 곳으로 낸다.
- 벽마다 스캔이 실제로 본 구간(seen_m)은 그대로 적는다.
"""
import math

import pytest

from core.models import Opening, ScannedDims, Wall
from recommender.plandiff import reconcile


def wall(wid, a, b, t=None):
    return Wall(wall_id=wid, start=a, end=b, thickness_m=t, scanned=ScannedDims(length_m=math.dist(a, b), height_m=2.4))


def plan_house(extra=()):
    """도면 집 0~8 × 0~4 (벽 두께 0.2, 중심선), x=5 칸막이. 왼쪽 방(안쪽 0.1~4.9 × 0.1~3.9)을 스캔했다."""
    ws = [wall("f1", (0, 0), (8, 0), 0.2), wall("f2", (8, 0), (8, 4), 0.2), wall("f3", (8, 4), (0, 4), 0.2),
          wall("f4", (0, 4), (0, 0), 0.2), wall("f5", (5, 0), (5, 4), 0.2)]
    return ws + list(extra)


def scan_room(x0=0.1, x1=4.9, y0=0.1, y1=3.9):
    return [wall("w1", (x0, y0), (x1, y0)), wall("w2", (x1, y0), (x1, y1)),
            wall("w3", (x1, y1), (x0, y1)), wall("w4", (x0, y1), (x0, y0))]


def floor(ws):
    return [w.start for w in ws]


def run(scan, plan=None, openings=()):
    plan = plan or plan_house()
    return reconcile(scan, plan, list(openings), [floor(scan)])


def by_id(ws):
    return {w.wall_id: w for w in ws}


def same_walls(r, plan):
    return [(w.wall_id, w.start, w.end, w.thickness_m, w.scanned.height_m) for w in r.walls] ==            [(w.wall_id, w.start, w.end, w.thickness_m, w.scanned.height_m) for w in plan]


def test_plan_walls_stay_where_the_plan_drew_them_even_when_the_scan_differs():
    for scan in (scan_room(), scan_room(x0=0.13), scan_room(x0=0.5)):   # 같음, 3 cm, 40 cm 안쪽
        r = run(scan)
        assert same_walls(r, plan_house()) and r.diffs == [] and r.openings == []


def test_wall_only_in_the_scan_is_not_added():
    r = run(scan_room(x1=2.9))            # 도면에는 x=5 칸막이뿐인데 스캔 방은 2.9에서 끝난다
    assert same_walls(r, plan_house()) and r.diffs == []


def test_plan_wall_crossing_the_scanned_floor_stays_but_is_opened_there():
    plan = plan_house(extra=[wall("f6", (2.5, 0), (2.5, 4), 0.1)])  # 스캔한 방 한가운데를 지나는 도면 벽: 스캔에선 뚫려 있다
    r = run(scan_room(), plan=plan)
    assert same_walls(r, plan) and r.diffs == []
    [o] = r.openings
    assert o.type == "opening" and o.wall_id == "f6" and o.sill_m == 0 and o.height_m == pytest.approx(2.4)
    assert o.offset_m == pytest.approx(0.18, abs=0.04) and o.offset_m + o.width_m == pytest.approx(3.82, abs=0.04)  # 바깥벽 면에서 조금 띄우고


def test_only_the_part_inside_the_scanned_floor_is_opened():
    plan = plan_house(extra=[wall("f6", (2.5, 0), (2.5, 4), 0.1)])
    r = run(scan_room(y1=1.9), plan=plan)   # 스캔은 아래쪽 반만: 위쪽 반은 스캔이 못 본 곳이라 도면 벽 그대로
    [o] = r.openings
    assert o.offset_m == pytest.approx(0.18, abs=0.04) and o.offset_m + o.width_m == pytest.approx(1.9, abs=0.03)


def test_plan_wall_that_is_the_scanned_wall_a_little_off_is_not_opened():
    r = run(scan_room(x1=5.3))              # 스캔 방이 도면보다 40 cm 넓다: 칸막이 f5는 스캔 벽 w2와 같은 벽
    assert same_walls(r, plan_house()) and r.openings == []


def test_door_already_in_the_opened_stretch_is_replaced_by_the_opening():
    plan = plan_house(extra=[wall("f6", (2.5, 0), (2.5, 4), 0.1)])
    door = Opening(opening_id="fd", type="door", wall_id="f6", offset_m=1.0, width_m=0.9, height_m=2.1)
    away = Opening(opening_id="fw", type="window", wall_id="f2", offset_m=1.0, width_m=1.0, height_m=1.2, sill_m=0.9)
    r = run(scan_room(), plan=plan, openings=[door, away])
    assert sorted(o.type for o in r.openings) == ["opening", "window"]
    assert next(o for o in r.openings if o.type == "window") == away


def test_short_gap_is_not_opened():
    plan = plan_house(extra=[wall("f6", (2.5, 0), (2.5, 0.35), 0.1)])   # 스캔 바닥 안으로 25 cm 들어온 벽 토막
    assert run(scan_room(), plan=plan).openings == []


def test_seen_span_marks_what_the_scan_actually_saw():
    w = by_id(run(scan_room()).walls)
    assert w["f2"].seen_m == (0.0, 0.0)                       # 오른쪽 방 바깥벽: 스캔이 못 봄
    a, b = w["f1"].seen_m                                       # 아래 바깥벽: 왼쪽 방 부분만
    assert a == pytest.approx(0.1, abs=0.01) and b == pytest.approx(4.9, abs=0.01)
    assert w["f5"].seen_m is not None and w["f5"].seen_m[1] - w["f5"].seen_m[0] > 3.5


def test_plan_opening_wider_than_the_scanned_floor_is_not_narrowed():
    """우리 집 드레스룸 붙박이장 앞(fw32, 길이 1.938): 도면 트인 곳 1.582 m 가운데 스캔 바닥이 닿은 0.745 m만 남고
    나머지 0.864 m가 벽으로 막혀 장 절반을 가렸다 (2026-12-09)."""
    plan = plan_house(extra=[wall("f6", (2.5, 0), (2.5, 1.938), 0.1)])
    closet = Opening(opening_id="fop1", type="opening", wall_id="f6", offset_m=0.178, width_m=1.582, height_m=2.2)
    r = run(scan_room(y1=0.9), plan=plan, openings=[closet])   # 스캔은 아래 0.9 m까지만 찍혔다
    assert r.openings == [closet]


def test_door_in_a_partly_opened_stretch_stays_open_over_its_whole_width():
    plan = plan_house(extra=[wall("f6", (2.5, 0), (2.5, 4), 0.1)])
    door = Opening(opening_id="fd", type="door", wall_id="f6", offset_m=1.0, width_m=0.9, height_m=2.1)
    [o] = run(scan_room(y1=1.5), plan=plan, openings=[door]).openings   # 스캔 바닥은 문 폭 중간(1.5)에서 끝난다
    assert o.type == "opening" and o.offset_m == pytest.approx(0.18, abs=0.04)
    assert o.offset_m + o.width_m == pytest.approx(1.9)   # 문이 열려 있던 1.9까지는 벽으로 막지 않는다


def test_plan_wall_with_the_scan_wall_just_beyond_it_is_not_opened():
    """우리 집 부엌 옆 벽(fw56, 2026-12-16): 스캔 방 벽이 도면 벽보다 37 cm 바깥에 찍혀 그 사이로 스캔 바닥이 지나갔다.
    스캔 벽이 길어 이 도면 벽과 같은 벽으로 짝지어지지 않으니, 도면 벽이 스캔 바닥 안에 있다고 1.9 m를 뚫었다.
    나란한 스캔 벽이 같은 벽으로 볼 거리(MATCH_M) 안에 있으면 그 벽이 조금 비켜 찍힌 것이다."""
    plan = plan_house(extra=[wall("f6", (0, 2), (2, 2), 0.1)])
    r = run(scan_room(y1=2.37), plan=plan)       # 스캔 윗벽(길이 4.8)이 도면 벽 f6(길이 2)보다 37 cm 위
    assert same_walls(r, plan) and r.openings == []
