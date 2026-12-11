"""여러 개를 한 묶음으로 돌릴 때 경로 검사 (docs/specs/collide.md '선택 묶음 돌리기') — 테스트 먼저.

turn_sweep: 상자들을 기준점(pivot)을 중심으로 angle만큼 돌릴 때, 끝 자리뿐 아니라 도는 도중에도
다른 상자·바닥 경계에 걸리는지 본다. 묶음 구성원끼리는 서로 막지 않는다 (같이 돈다).
"""
import math

import pytest
from recommender.collide import turn_body, turn_sweep

UP = math.pi / 2


def b(i, x, y, w=0.6, d=0.6, y0=0.0, y1=0.85, yaw=UP):
    return {"id": i, "xz": [x, y], "yaw": yaw, "w": w, "d": d, "y0": y0, "y1": y1}


def test_turn_body_moves_around_pivot_and_adds_yaw():
    out = turn_body(b("a", 1.0, 0.0), [0.0, 0.0], math.pi / 2)
    assert out["xz"] == pytest.approx([0.0, 1.0], abs=1e-9)  # (1,0) → (0,1): 평면 y가 아래로 늘면 화면에서 시계 방향
    assert out["yaw"] == pytest.approx(UP + math.pi / 2)


def test_free_turn_is_ok():
    r = turn_sweep([b("t", 0, 0, w=1.6, d=0.9)], [0, 0], math.pi / 2, [])
    assert r["ok"] and r["hits"] == []


def test_end_pose_overlap_blocks_and_names_who():
    # 긴 식탁(폭 1.6 x축)을 90° 돌리면 y로 0.8까지 나온다 → y 0.7에 있는 의자에 걸린다
    table = b("t", 0, 0, w=1.6, d=0.9)
    chair = b("c", 0.0, 0.75, w=0.5, d=0.4)
    r = turn_sweep([table], [0, 0], math.pi / 2, [chair])
    assert not r["ok"]
    assert r["hits"] == [{"by": "t", "hit": "c"}]


def test_blocked_on_the_way_even_if_end_pose_is_free():
    # 끝 자리(180°)는 처음과 같은 자리라 비어 있지만, 도중(90°)에 옆 상자를 쓸고 지나간다
    arm = b("a", 1.0, 0.0, w=0.4, d=0.4)
    post = b("p", 0.0, 1.0, w=0.3, d=0.3)
    r = turn_sweep([arm], [0, 0], math.pi, [post])
    assert not r["ok"] and r["hits"][0]["hit"] == "p"


def test_members_do_not_block_each_other_and_existing_overlap_is_kept():
    # 식탁 밑에 넣은 의자: 둘 다 돌면 처음 겹침 그대로라 막지 않는다
    table = b("t", 0, 0, w=1.6, d=0.9, y1=0.74)
    tucked = b("c", 0.3, 0.2, w=0.5, d=0.5, y1=0.85)
    r = turn_sweep([table, tucked], [0, 0], math.pi / 2, [])
    assert r["ok"]


def test_obstacle_already_overlapping_is_not_judged_while_turning():
    # 처음부터 겹쳐 있던 바깥 상자(식탁 밑에 남겨 둔 의자 등)는 돌리기로 판정하지 않는다:
    # 겹침 깊이(SAT)는 돌리면 저절로 달라져서, 제자리에서 돌기만 해도 '더 깊어졌다'고 잘못 막는다
    chair = b("c", 0.0, 0.0, w=0.5, d=0.5)
    under = b("o", 0.0, 0.0, w=0.3, d=0.3)
    assert turn_sweep([chair], [0, 0], math.pi / 4, [under])["ok"]
    # 겹치지 않던 상자는 그대로 막는다
    apart = b("o", 0.6, 0.0, w=0.3, d=0.3)
    assert not turn_sweep([chair], [0.0, -1.0], -math.pi / 6, [apart])["ok"]


def test_floor_boundary_blocks_turn():
    floor = [[-1.0, -0.5], [1.0, -0.5], [1.0, 0.5], [-1.0, 0.5]]  # 폭 2 m, 깊이 1 m 바닥
    r = turn_sweep([b("t", 0, 0, w=1.6, d=0.9)], [0, 0], math.pi / 2, [], floors=[floor])
    assert not r["ok"] and r["hits"][0]["hit"] == "__floor__"


def test_height_separated_items_do_not_block():
    low = b("t", 0, 0, w=1.6, d=0.9, y1=0.74)
    high = b("u", 0.0, 0.75, w=0.5, d=0.4, y0=1.5, y1=2.2)  # 상부장
    assert turn_sweep([low], [0, 0], math.pi / 2, [high])["ok"]
