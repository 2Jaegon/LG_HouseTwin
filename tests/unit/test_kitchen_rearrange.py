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


def test_similar_plans_put_the_one_moving_fewer_things_first():
    moved, stay = _cand("a", moves=1, walk=3.0), _cand("b", moves=0, walk=6.0)
    for c in (moved, stay):
        with_moves_rank(c)
    assert sorted([moved, stay], key=plan_select.order_key)[0]["id"] == "b"
    assert stay["assessment"]["rank_key"] == [0, 0, 0, 0, 0, 6.0, -100]
    assert moved["assessment"]["rank_key"][4] == 1


def test_a_move_that_opens_the_aisle_outranks_a_narrow_plan():
    moved, stay = _cand("a", moves=1), _cand("b", narrow=1)
    for c in (moved, stay):
        with_moves_rank(c)
    assert sorted([stay, moved], key=plan_select.order_key)[0]["id"] == "a"


def test_rank_key_is_extended_only_once():
    c = _cand("a", moves=2)
    with_moves_rank(c)
    with_moves_rank(c)
    assert len(c["assessment"]["rank_key"]) == 7


def test_ordinary_plans_keep_their_previous_order_key():
    c = _cand("a")
    assert len(plan_select.order_key(c)) == len(plan_select.order_key({**c, "_rearrange": True, "_moved": 0})) - 2


def test_connected_and_built_in_appliances_wait_for_site_confirmation():
    assert BUILT_IN == hold_reason("refrigerator", {"in_cab": "cab1"}, {})
    assert "급배수" in hold_reason("dishwasher", {}, {})
    assert hold_reason("dishwasher", {}, {"dishwasher_connections": {"state": "ok"}}) is None
    assert hold_reason("dishwasher", {}, {"dishwasher_connections": {"state": "unknown"}})
    assert "전원" in hold_reason("cooktop", {}, {})
    assert hold_reason("water_purifier", {}, {"sink_supply": {"state": "ok"}})
    assert hold_reason("refrigerator", {}, {}) is None
