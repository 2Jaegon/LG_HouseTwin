"""영역(주방·거실·베란다…)으로 '배치하기' 자리를 고르는 규칙 (recommender/areas.py)."""
from recommender.areas import purposes_of_name, wanted, search_order, Area

SQ = lambda x0, x1: [[x0, 0], [x1, 0], [x1, 4], [x0, 4]]


def test_room_names_from_plans_map_to_purposes():
    assert purposes_of_name("주방") == ["kitchen"]
    assert purposes_of_name("부엌·식당") == ["kitchen"]
    assert purposes_of_name("거실·주방") == ["living", "kitchen"]
    assert purposes_of_name("발코니") == ["veranda"]
    assert purposes_of_name("테라스") == ["veranda"]
    assert purposes_of_name("안방") == ["bedroom"]
    assert purposes_of_name("다용도실") == ["utility"]
    assert purposes_of_name("현관") == ["entrance"]
    assert purposes_of_name("욕실") == ["bathroom"]
    assert purposes_of_name("화장실") == ["bathroom"]
    assert purposes_of_name("드레스룸") == ["dressroom"]
    assert purposes_of_name("작은방") == ["room"]
    assert purposes_of_name("방2") == ["room"]
    assert purposes_of_name("침실1") == ["bedroom"]
    assert purposes_of_name("") == []


def test_what_each_thing_wants():
    assert wanted("refrigerator", ["kitchen"]) == {"kitchen"}
    assert wanted("washer", ["utility"]) == {"utility", "veranda"}  # 우리나라 집은 베란다에 세탁기를 많이 둔다
    assert wanted("decor_sofa", []) == {"living"}
    assert wanted("decor_bed", []) == {"bedroom"}
    assert wanted("decor_cab_fridge", []) == {"kitchen"}
    assert wanted("decor_lamp", []) == set()          # 어디든 (베란다·현관만 피한다)
    assert wanted("decor_wall", []) is None           # 벽·문·창은 영역을 보지 않는다


def test_matching_area_first_then_avoid_others_then_anywhere():
    kitchen = Area("z1", "주방", {"kitchen"}, SQ(0, 3))
    veranda = Area("z2", "베란다", {"veranda"}, SQ(6, 8))
    order = search_order([kitchen, veranda], {"kitchen"})
    assert [o.kind for o in order] == ["in", "avoid", "any"]
    first = order[0]
    assert first.ok((1, 1)) and not first.ok((4, 1)) and not first.ok((7, 1))
    assert first.name == "주방"
    second = order[1]
    assert second.ok((4, 1)) and not second.ok((7, 1))


def test_no_matching_area_never_puts_fridge_on_veranda_before_last_resort():
    veranda = Area("z2", "발코니", {"veranda"}, SQ(6, 8))
    order = search_order([veranda], {"kitchen"})
    assert [o.kind for o in order] == ["avoid", "any"]
    assert order[0].ok((1, 1)) and not order[0].ok((7, 1))


def test_lamp_avoids_veranda_and_entrance_only():
    bed = Area("z1", "침실", {"bedroom"}, SQ(0, 3))
    veranda = Area("z2", "베란다", {"veranda"}, SQ(6, 8))
    order = search_order([bed, veranda], set())
    assert [o.kind for o in order] == ["avoid", "any"]
    assert order[0].ok((1, 1)) and not order[0].ok((7, 1))


def test_no_areas_or_structure_means_anywhere():
    assert [o.kind for o in search_order([], {"kitchen"})] == ["any"]
    veranda = Area("z2", "베란다", {"veranda"}, SQ(6, 8))
    assert [o.kind for o in search_order([veranda], None)] == ["any"]


def test_living_kitchen_room_takes_both():
    ldk = Area("z1", "거실·주방", {"living", "kitchen"}, SQ(0, 5))
    assert search_order([ldk], {"kitchen"})[0].kind == "in"
    assert search_order([ldk], {"living"})[0].kind == "in"


def test_new_kinds_count_as_their_parent_kind_when_placing():
    # 방·드레스룸은 침실처럼, 식당은 주방처럼, 세탁실은 다용도실처럼 자리를 찾는다
    assert Area("z", "작은방", {"room"}, SQ(0, 3)).purposes >= {"room", "bedroom"}
    assert Area("z", "드레스룸", {"dressroom"}, SQ(0, 3)).purposes >= {"dressroom", "bedroom"}
    assert Area("z", "식당", {"dining"}, SQ(0, 3)).purposes >= {"dining", "kitchen"}
    assert Area("z", "세탁실", {"laundry"}, SQ(0, 3)).purposes >= {"laundry", "utility"}
    assert Area("z", "욕실", {"bathroom"}, SQ(0, 3)).purposes == {"bathroom"}
    bed = search_order([Area("z", "작은방", {"room"}, SQ(0, 3))], wanted("decor_bed", []))
    assert bed[0].kind == "in" and bed[0].ok((1, 1))


def test_every_kind_has_a_korean_label():
    from recommender.areas import PURPOSES
    for k, label in {"room": "방", "dressroom": "드레스룸", "bathroom": "욕실", "dining": "식당", "laundry": "세탁실"}.items():
        assert PURPOSES[k] == label


def test_kind_of_gives_the_parent_kind():
    from recommender.areas import kind_of
    assert [kind_of(k) for k in ("room", "dressroom", "dining", "laundry", "bathroom", "kitchen", None)] == \
        ["bedroom", "bedroom", "kitchen", "utility", "bathroom", "kitchen", None]
