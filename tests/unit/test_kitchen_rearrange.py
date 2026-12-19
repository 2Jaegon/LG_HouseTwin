"""주방 전체 재배치의 순위(덜 옮기는 안)와 기존 가전 보류 규칙."""
from core.kitchen_rearrange import BUILT_IN, hold_reason, with_moves_rank
from recommender import plan_select


def _cand(cid, *, status="pass", narrow=0, sequence=0, moves=0, walk=5.0):
    return {"id": cid, "layout": "straight", "spec": {}, "walls": [{"wall_id": "w1", "roles": []}],
            "furniture_changes": {"moves": [{"object_id": f"o{i}"} for i in range(moves)], "hide": []},
            "assessment": {"installation": {"status": status},
                           "movement": {"narrow_count": narrow, "sequence_penalty": sequence, "length_m": walk},
                           "aesthetics": {"score": 100},
                           "rank_key": [0, 0, narrow, sequence, walk, -100]}}


def test_a_clearly_shorter_route_wins_even_if_it_moves_furniture():
    # 동선(②)이 미관·이동 수보다 앞: 걸음 수 구간이 다르면 비슷한 안이 아니다
    moved, stay = _cand("a", moves=1, walk=3.0), _cand("b", moves=0, walk=6.0)
    for c in (moved, stay):
        with_moves_rank(c)
    assert sorted([stay, moved], key=plan_select.order_key)[0]["id"] == "a"


def test_similar_plans_put_the_one_moving_fewer_things_first():
    moved, stay = _cand("a", moves=1, walk=5.2), _cand("b", moves=0, walk=5.6)
    for c in (moved, stay):
        with_moves_rank(c)
    assert sorted([moved, stay], key=plan_select.order_key)[0]["id"] == "b"


def test_a_move_that_opens_the_aisle_outranks_a_narrow_plan():
    moved, stay = _cand("a", moves=1), _cand("b", narrow=1)
    for c in (moved, stay):
        with_moves_rank(c)
    assert sorted([stay, moved], key=plan_select.order_key)[0]["id"] == "a"


def test_moves_rank_leaves_the_shared_rank_key_alone():
    # rank_key는 다른 후보(일부·공사안)와 같은 길이로 비교된다
    c = _cand("a", moves=2)
    with_moves_rank(c)
    with_moves_rank(c)
    assert c["_moved"] == 2 and c["assessment"]["rank_key"] == [0, 0, 0, 0, 5.0, -100]


def test_ordinary_plans_keep_their_previous_order_key():
    c = _cand("a")
    assert len(plan_select.order_key(c)) == len(plan_select.order_key({**c, "_rearrange": True, "_moved": 0})) - 1


def test_connected_and_built_in_appliances_wait_for_site_confirmation():
    assert BUILT_IN == hold_reason("refrigerator", {"in_cab": "cab1"}, {})
    assert "급배수" in hold_reason("dishwasher", {}, {})
    assert hold_reason("dishwasher", {}, {"dishwasher_connections": {"state": "ok", "origin": "reported"}}) is None
    assert hold_reason("dishwasher", {}, {"dishwasher_connections": {"state": "ok", "origin": "measured"}}) is None
    # 스캔에서 짐작한 값은 확인이 아니다 (설치 판정 kitchen_install.CONFIRMED와 같은 기준)
    assert hold_reason("dishwasher", {}, {"dishwasher_connections": {"state": "ok", "origin": "scan"}})
    assert hold_reason("dishwasher", {}, {"dishwasher_connections": {"state": "ok"}})
    assert hold_reason("dishwasher", {}, {"dishwasher_connections": {"state": "unknown"}})
    assert "전원" in hold_reason("cooktop", {}, {})
    assert hold_reason("water_purifier", {}, {"sink_supply": {"state": "ok"}})
    assert hold_reason("refrigerator", {}, {}) is None
