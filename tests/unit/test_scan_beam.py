"""스캔이 잰 보(통로 위에 천장에서 내려온 벽)를 도면과 합쳐도 남긴다 (우리 집 12-08).

우리 집 RoomPlan 스캔: 거실·주방 사이 벽(Wall10) 길이 6.17 m, 높이 2.31 m. 그 벽 한쪽 끝 2.80 m가 바닥부터 2.12 m까지 뚫려 있고
그 위 19 cm는 벽이 남아 있다 (실제 보). 도면은 그 자리에 벽을 2.84 m만 그리고 나머지는 통로라 보를 그리지 않는다.
벽은 도면이 정하니 통로 위에 벽을 세우지 않고, 스캔이 잰 높이·두께의 보만 도면 통로 위 천장 밑에 단다.
"""
import math

import pytest

from core.models import Beam, Opening, Room, ScannedDims, Wall
from recommender.planfit import scan_beams
from worker.glb import boxes_for_room


def wall(wid, a, b, h=2.3, t=0.2):
    return Wall(wall_id=wid, start=a, end=b, thickness_m=t, scanned=ScannedDims(length_m=math.dist(a, b), height_m=h))


def passage(height=2.1, offset=2.0, width=2.0):
    return Opening(opening_id="op1", type="opening", wall_id="w5", offset_m=offset, width_m=width, height_m=height)


# 스캔: 8 × 4 m 집, 가운데 벽 w5(x = 4)의 뒤쪽 2 m가 통로. 도면(스캔 좌표로 옮긴 뒤): 가운데 벽을 5 cm 옆에 1.7 m만 그렸다
SCAN = [wall("w1", (0, 0), (8, 0)), wall("w2", (8, 0), (8, 4)), wall("w3", (8, 4), (0, 4)), wall("w4", (0, 4), (0, 0)),
        wall("w5", (4, 0), (4, 4), t=0.16)]
PLAN = [wall("f1", (0, 0), (8, 0)), wall("f2", (8, 0), (8, 4)), wall("f3", (8, 4), (0, 4)), wall("f4", (0, 4), (0, 0)),
        wall("f5", (4.05, 0), (4.05, 1.7), t=0.1)]


def test_scanned_header_over_a_plan_passage_becomes_a_beam_under_the_ceiling():
    beam, = scan_beams(SCAN, [passage()], PLAN, ceiling_m=2.3)
    # 도면 통로 위: 도면 벽 끝(1.7)에서 맞은편 도면 벽 안쪽 면(4 - 0.1)까지, 도면 벽과 한 줄(x = 4.05)
    assert beam.start == pytest.approx((4.05, 1.7), abs=1e-3) and beam.end == pytest.approx((4.05, 3.9), abs=1e-3)
    assert beam.thickness_m == 0.16                      # 두께는 스캔 벽 것
    assert (beam.bottom_m, beam.top_m) == (2.1, 2.3)     # 밑은 스캔 통로 윗선, 위는 천장


def test_passage_open_up_to_the_ceiling_gets_no_beam():
    """통로 윗선이 천장에서 15 cm 안쪽이면 스캔이 보를 쟀다고 보지 않는다"""
    assert scan_beams(SCAN, [passage(height=2.2)], PLAN, ceiling_m=2.3) == []


def test_header_over_a_plan_wall_is_not_a_beam():
    """도면에 벽이 있는 자리의 통로는 그 도면 벽의 트인 곳이다 (윗벽은 벽이 그린다). 보를 따로 달지 않는다"""
    plan = PLAN[:4] + [wall("f5", (4.05, 0), (4.05, 4), t=0.1)]
    assert scan_beams(SCAN, [passage()], plan, ceiling_m=2.3) == []


def test_doors_and_windows_never_become_beams():
    ops = [passage().model_copy(update={"type": "door"}), passage().model_copy(update={"type": "window", "sill_m": 0.9, "height_m": 1.0})]
    assert scan_beams(SCAN, ops, PLAN, ceiling_m=2.3) == []


def test_beam_far_from_any_plan_wall_keeps_the_scanned_span():
    """통로 끝 가까이(60 cm 안)에 도면 벽이 없으면 스캔이 잰 자리 그대로"""
    plan = PLAN[:4]
    beam, = scan_beams(SCAN, [passage(offset=1.0, width=2.0)], plan, ceiling_m=2.3)
    assert beam.start == pytest.approx((4, 1.0), abs=1e-3) and beam.end == pytest.approx((4, 3.0), abs=1e-3)


def test_beam_is_drawn_as_a_box_under_the_ceiling_and_not_as_a_wall():
    room = Room(walls=PLAN, beams=[Beam(beam_id="b1", start=(4.05, 1.7), end=(4.05, 3.9), thickness_m=0.16, bottom_m=2.1, top_m=2.3)])
    boxes = boxes_for_room(room)
    b, = [x for x in boxes if x["kind"] == "beam"]
    assert b["name"] == "b1"
    assert b["center"] == pytest.approx([4.05, 2.2, 2.8], abs=1e-3)   # 바닥에서 2.1 ~ 2.3 m
    assert b["size"] == pytest.approx([2.2, 0.2, 0.16], abs=1e-3)
    assert b["yaw"] == pytest.approx(math.pi / 2)
    assert len([x for x in boxes if x["kind"] == "wall"]) == 5        # 벽은 도면 벽 그대로
