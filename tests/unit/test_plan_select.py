"""배치안 고르기·설명 (recommender/plan_select.py). docs/hauni-flow/LAYOUT_PLAN.md 5-2·5-5·5-6.

- 설치 → 못 가는 곳 → 좁은 곳은 늘 앞. 그 뒤 동선 묶음과 수납·작업대 묶음의 순서만 고객이 고른 우선에 따라 바뀐다.
- 처음에 보이는 것은 최대 3개이고 서로 다른 배치다 (벽 역할·가전 순서·아일랜드 유무). 모자라면 있는 만큼만.
- 설명은 계산값에서만 만든다.
"""
from recommender import plan_select as ps

ALL = ("tall", "sink", "dishwasher", "cooktop")


def cand(cid, layout="straight", walls=(("w1", ALL),), walk=10.0, storage=800.0, prep=1800.0, status="check",
         unreachable=0, narrow=0, seq=0, island=None, works=(), replaced=0, moves=(), width=1.2, split=False):
    routes = [{"label": "sink → cooktop", "reachable": True, "length_m": walk, "min_width_m": width}]
    return {"id": cid, "layout": layout, "island": island, "replaces": [{"label": "x"}] * replaced, "clears": [],
            "spec": {"layout": layout, "storage_split": split, "walls": [{"wall_id": w, "roles": list(r)} for w, r in walls]},
            "_walls": [{"wall_id": w, "modules": [{"role": r, "tier": "base", "sku": None} for r in roles]} for w, roles in walls],
            "_m": {"storage_l": storage, "prep_mm": prep},
            "_home": {"kind": "work" if works else "unknown", "works": list(works), "moves": list(moves)},
            "assessment": {"installation": {"status": status, "checks": [{"status": "check", "label": "확인"}] if status == "check" else []},
                           "movement": {"length_m": walk, "operation_length_m": 0, "unreachable": unreachable, "operation_unreachable": 0,
                                        "narrow_count": narrow, "operation_narrow_count": 0, "sequence_penalty": seq,
                                        "entry_routes": [], "work_routes": routes, "operation_routes": []},
                           "aesthetics": {"score": 100}}}


def ids(cs):
    return [c["id"] for c in cs]


def test_install_and_passage_always_come_first():
    a = cand("a", status="check", walk=5)
    b = cand("b", status="pass", walk=30)
    c = cand("c", status="pass", walk=5, unreachable=1)
    d = cand("d", status="pass", walk=5, narrow=1)
    assert ids(sorted([a, c, d, b], key=lambda x: ps.order_key(x, "storage"))) == ["b", "d", "c", "a"]


def test_priority_swaps_flow_and_storage_groups():
    short = cand("short", walk=8, storage=600)
    roomy = cand("roomy", walk=14, storage=1400, walls=(("w2", ALL),))
    assert ids(sorted([roomy, short], key=lambda x: ps.order_key(x, "flow"))) == ["short", "roomy"]
    assert ids(sorted([short, roomy], key=lambda x: ps.order_key(x, "storage"))) == ["roomy", "short"]
    assert ids(sorted([roomy, short], key=lambda x: ps.order_key(x, None))) == ["short", "roomy"]  # 고르지 않으면 동선 먼저


def test_small_walk_difference_lets_storage_decide():
    a = cand("a", walk=10.2, storage=700)
    b = cand("b", walk=10.6, storage=1300, walls=(("w2", ALL),))
    assert ids(sorted([a, b], key=lambda x: ps.order_key(x, "flow"))) == ["b", "a"]  # 걷는 거리 0.4 m 차이는 같은 칸


def test_top_is_at_most_three_distinct_arrangements_with_roles():
    cs = [cand("a", walk=8), cand("a2", walk=8.1),  # a2: 같은 벽·같은 순서 (몇 cm만 다름)
          cand("b", walk=9, walls=(("w2", ALL),)), cand("c", walk=11, walls=(("w3", ALL),)), cand("d", walk=12, walls=(("w4", ALL),))]
    ordered, n = ps.choose(cs, "flow")
    top = ordered[:n]
    assert n == 3 and ids(top)[0] == "a" and "a2" not in ids(top)
    assert len({ps.arrangement(c) for c in top}) == 3
    assert top[0]["pick"]["role"] == "main" and all(c["pick"]["role_ko"] for c in top)
    assert sorted(ids(ordered)) == ["a", "a2", "b", "c", "d"] and all("pick" not in c for c in ordered[n:])


def test_dishwasher_side_alone_is_not_a_different_arrangement():
    a = cand("a", walk=8, walls=(("w1", ("tall", "sink", "dishwasher", "cooktop")),))
    flipped = cand("f", walk=8.2, walls=(("w1", ("tall", "dishwasher", "sink", "cooktop")),))
    other = cand("o", walk=12, walls=(("w2", ALL),))
    ordered, n = ps.choose([a, flipped, other], "flow")
    assert ids(ordered[:n]) == ["a", "o"] and ids(ordered[n:]) == ["f"]


def test_only_one_valid_candidate_shows_one():
    ordered, n = ps.choose([cand("a"), cand("x", status="blocked", walls=(("w2", ALL),))], None)
    assert n == 1 and ids(ordered) == ["a"]


def test_keep_role_goes_to_the_plan_that_changes_least_and_says_what_it_loses():
    main = cand("main", walk=8, replaced=2, works=("싱크대 위치 변경",))
    keep = cand("keep", walk=13, walls=(("w2", ALL),))
    other = cand("other", walk=9, replaced=2, works=("싱크대 위치 변경",), walls=(("w3", ALL),))
    ordered, n = ps.choose([main, keep, other], "flow")
    got = {c["pick"]["role"]: c for c in ordered[:n]}
    assert got["main"]["id"] == "main" and got["keep"]["id"] == "keep"
    assert got["keep"]["pick"]["role_ko"] == "설비 유지안"
    assert any("걷는 거리" in w and "+5" in w for w in got["keep"]["pick"]["why"])  # 잃는 편의를 숫자로


def test_better_role_is_stronger_on_the_other_group():
    main = cand("main", walk=8, storage=600)
    roomy = cand("roomy", walk=12, storage=1500, walls=(("w2", ALL),))
    ordered, n = ps.choose([main, roomy], "flow")
    top = ordered[:n]
    assert ids(top) == ["main", "roomy"] and top[1]["pick"]["role"] == "better" and top[1]["pick"]["role_ko"] == "수납 우선안"
    swapped, _ = ps.choose([main, roomy], "storage")
    assert ids(swapped[:2]) == ["roomy", "main"] and swapped[1]["pick"]["role_ko"] == "동선 우선안"
    assert any("수납" in w and "+900" in w for w in top[1]["pick"]["why"])


def test_checked_and_conditional_plans_are_not_mixed_in_one_line():
    ok = cand("ok", status="pass", walk=20)
    cond = cand("cond", status="check", walk=5, walls=(("w2", ALL),))
    ordered, n = ps.choose([cond, ok], "flow")
    assert ids(ordered[:n]) == ["ok", "cond"]
    assert ordered[0]["pick"]["verification"] == "checked" and ordered[1]["pick"]["verification"] == "conditional"


def test_facts_come_from_computed_values_and_flag_narrow_aisle():
    f = ps.facts(cand("a", walk=12.34, storage=1234.6, prep=2412.0, narrow=1, width=0.98, works=("싱크대 위치 변경",)))
    assert f["walk_m"]["value"] == 12.3 and f["storage_l"]["value"] == 1235 and f["prep_mm"]["value"] == 2410
    assert f["narrow"]["value"] == 1 and f["min_width_mm"]["value"] == 980
    assert f["work"]["value"] == ["싱크대 위치 변경"] and f["checks"]["value"] == 1
    assert any("권장" in a["label"] and "1,100" in a["label"] for a in ps.advice(f))
    assert not ps.advice(ps.facts(cand("b", width=1.3)))


def test_conflicts_name_the_conditions_and_ways_out():
    k = ps.conflicts(scope="wall", appliances=["냉장고", "식기세척기"], why=["이 벽 빈 구간(2,400 mm)에 다 놓으려면 300 mm가 더 필요해요"],
                     partial=[["식기세척기"]], work=0, cleared=0, blocked=1, construction=None, walls_limited=False)
    assert len(k["conditions"]) >= 3  # 고른 가전, 벽 구간, 자리를 유지하는 기존 가전
    labels = [r["label"] for r in k["relax"]]
    assert any("식기세척기" in x and "빼면" in x for x in labels)
    assert any("이동 허용" in x for x in labels) and any("주방 전체" in x for x in labels)
    assert [r for r in k["relax"] if "주방 전체" in r["label"]][0]["verified"] is False
    assert "함께" in k["message"]


def test_conflicts_mention_construction_when_work_plans_exist():
    k = ps.conflicts(scope="kitchen", appliances=["식기세척기"], why=[], partial=[], work=2, cleared=1, blocked=0,
                     construction="keep", walls_limited=True)
    labels = [r["label"] for r in k["relax"]]
    assert any("공사 범위" in c for c in k["conditions"])
    assert any("변경 검토" in x and "2개" in x for x in labels) and any("치우면" in x for x in labels)


def test_photo_mixed_island_does_not_outrank_installation_pass():
    passed = cand("passed", status="pass", walk=30)
    island = cand("island", layout="island", status="check", walk=5, island={"w": 3000})
    for c, match in ((passed, .2), (island, 1.0)):
        c["_photo_match"] = {"source": "kitchen_vision", "score": match}
    island["_photo_island_first"] = True
    ordered, _ = ps.choose([island, passed])
    assert ids(ordered)[0] == "passed"


def test_photo_mixed_island_does_not_outrank_better_movement():
    for movement in ({"unreachable": 1}, {"narrow_count": 1}, {"sequence_penalty": 1},
                     {"length_m": 20}, {"operation_unreachable": 1},
                     {"operation_narrow_count": 1}, {"operation_length_m": 20}):
        clear = cand("clear", status="pass", walk=10)
        island = cand("island", layout="island", status="pass", walk=10, island={"w": 3000})
        for c, match in ((clear, .2), (island, 1.0)):
            c["_photo_match"] = {"source": "kitchen_vision", "score": match}
        island["_photo_island_first"] = True
        island["assessment"]["movement"].update(movement)
        ordered, _ = ps.choose([island, clear])
        assert ids(ordered)[0] == "clear", movement


def test_photo_similarity_only_breaks_equal_installation_and_movement():
    for movement in ({"unreachable": 1}, {"narrow_count": 1}, {"sequence_penalty": 1}, {"length_m": 20}):
        clear = cand("clear", status="pass", walk=10)
        closer = cand("closer", status="pass", walk=10)
        clear["_photo_match"] = {"source": "kitchen_vision", "score": .2}
        closer["_photo_match"] = {"source": "kitchen_vision", "score": 1.0}
        closer["assessment"]["movement"].update(movement)
        assert ps.order_key(clear) < ps.order_key(closer), movement


def test_photo_mixed_island_remains_preferred_when_installation_and_movement_tie():
    straight = cand("straight", status="pass", walk=10)
    island = cand("island", layout="island", status="pass", walk=10, island={"w": 3000})
    for c in (straight, island):
        c["_photo_match"] = {"source": "kitchen_vision", "score": 1.0}
    island["_photo_island_first"] = True
    ordered, _ = ps.choose([straight, island])
    assert ids(ordered)[0] == "island"
