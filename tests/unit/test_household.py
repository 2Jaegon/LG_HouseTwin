"""인원·면적 → 주방·거실 배치 기준 (docs/hauni-flow/PLAN.md 2-B)."""
from recommender.household import aisle_mm, basis_line, dining_seats, layout_rule, people_of, pyeong, sofa_seats


def test_people_from_profile_count_or_label():
    assert people_of({"people": "2인"}) == (2, "profile")
    assert people_of({"people": "4인 이상", "people_count": 5}) == (5, "profile")
    assert people_of({"people": "4인 이상"}) == (4, "profile")
    assert people_of({"people": "unknown"}) == (None, None)


def test_area_rule_by_pyeong():
    small, mid, big = layout_rule(15), layout_rule(24), layout_rule(30)
    assert small["island"] is False and small["prefer"] == ["straight"]
    assert "island" not in small["allowed"] and "u" not in small["allowed"]
    assert mid["island"] is False and mid["prefer"][:2] == ["l", "peninsula"]
    assert big["island"] is True and set(big["prefer"]) >= {"u", "island"}


def test_pyeong_from_m2():
    assert pyeong(79.3) == 24
    assert pyeong(None) is None


def test_aisle_and_seats_follow_people():
    assert aisle_mm(1) == 900 and aisle_mm(2) == 1200
    assert dining_seats(1) == 2 and dining_seats(3) == 4 and dining_seats(4) == 4 and dining_seats(5) == 6
    assert dining_seats(1) != dining_seats(4)  # 1인 → 4인이면 식탁이 바뀐다
    assert sofa_seats(1) < sofa_seats(4)


def test_basis_line_names_its_sources():
    line = basis_line(2, 24, "ㄱ자형", 2, people_src="profile", area_src="scan")
    assert line.startswith("2인 · 24평 기준으로 ㄱ자형")
    assert "2인 식탁" in line and "바닥 면적으로 추정" in line
    assert "가구원 수를 몰라" in basis_line(None, 24, "일자형", 2, people_src=None, area_src="profile")


def test_kitchen_defaults_follow_people():
    """살 주방 가전을 모를 때 기본: 냉장고·인덕션, 3인 이상은 식기세척기도 (요청서 2-B: 인원이 가전을 정한다)"""
    from recommender.household import default_kitchen
    assert default_kitchen(None) == ["refrigerator", "cooktop"]
    assert default_kitchen(1) == default_kitchen(2) == ["refrigerator", "cooktop"]
    assert default_kitchen(3) == default_kitchen(4) == ["refrigerator", "dishwasher", "cooktop"]
