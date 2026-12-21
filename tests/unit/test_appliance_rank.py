"""요청한 품목 순서·품목 안 적합도 순위·실제 속성 근거 이유·후보 없음 안내 (core/appliance_rank.py)."""
from core.appliance_rank import rank_appliances
from core.models import Product

WALLS = [{"ranges_mm": [[0, 3000]]}]


def P(sku, cat, name, price, w=600, d=600, install="built_in", **options):
    return Product.model_validate({"sku": sku, "name": name, "category": cat, "zone_fit": ["kitchen"], "install_type": install,
        "product_dims_mm": {"w": w, "h": 900, "d": d}, "source_url": "https://www.lge.co.kr/x/" + sku,
        "source_checked_at": "2026-12-16", "sale_status": "ACTIVE", "price_krw": price, "options": options})


CATALOG = [
    P("R1", "refrigerator", "냉장고 (650L)", 3_000_000, w=900, d=700, install="built_in_look", capacity_l=650),
    P("R2", "refrigerator", "냉장고 (400L)", 1_200_000, w=600, d=700, install="built_in_look", capacity_l=400),
    P("K1", "kimchi_refrigerator", "김치톡톡 (320L)", 1_500_000, capacity_l=320),
    P("C1", "cooktop", "인덕션 2구", 500_000, kind="인덕션"),
    P("C3", "cooktop", "인덕션 3구 (와이드존)", 1_400_000, kind="인덕션"),
    P("CP", "cooktop", "포터블 인덕션", 159_000, w=300, d=410, install="freestanding", kind="인덕션"),
    P("D12", "dishwasher", "식기세척기 (빌트인/12인용)", 700_000, capacity="12인용"),
    P("D14", "dishwasher", "식기세척기 (빌트인/14인용)", 1_300_000, capacity="14인용"),
]


def context(people=None):
    return {"household": {"minimum_people": people, "people_count": people, "label": f"{people}인" if people else "unknown",
                          "confirmed_count": bool(people)},
            "kitchen": {"width_mm": 4000, "depth_mm": 3000, "area_m2": 12, "pyeong": 3.63},
            "house": {"area_m2": None, "confirmed": False}}


def groups(out):
    return [(g["category"], g["requested"]) for g in out["groups"]]


def tops(out):
    return [g["skus"][0] if g["skus"] else None for g in out["groups"] if g["requested"]]


def test_requested_categories_come_first_in_spoken_order_and_others_fold():
    out = rank_appliances(CATALOG, context(2), WALLS, {"wanted": ["refrigerator", "cooktop", "dishwasher"]})
    assert groups(out)[:3] == [("refrigerator", True), ("cooktop", True), ("dishwasher", True)]
    assert groups(out)[3] == ("kimchi_refrigerator", False)
    assert len(tops(out)) == 3


def test_household_size_ranks_fridge_capacity_without_making_it_a_filter():
    out = rank_appliances(CATALOG, context(2), WALLS, {"wanted": ["refrigerator"]})
    fridge = out["groups"][0]
    assert fridge["skus"] == ["R2", "R1"]  # 2인은 400 L가 비교 범위 안, 650 L도 후보로 남는다
    why = out["rows"]["R2"]["reasons"]
    assert any("400" in r and "L" in r for r in why)


def test_guided_premium_compares_price_after_household_and_physical_fit():
    models = [
        P("MATCH", "refrigerator", "냉장고 (550L)", 2_500_000, w=730, capacity_l=550),
        P("PREMIUM", "refrigerator", "냉장고 (640L)", 3_500_000, w=750, capacity_l=640),
        P("OVERSIZED", "refrigerator", "냉장고 (640L)", 5_500_000, w=1350, capacity_l=640),
        P("PICKED", "refrigerator", "냉장고 (412L)", 800_000, w=690, capacity_l=412),
    ]
    needs = {"wanted": ["refrigerator"]}
    walls = [{"ranges_mm": [[0, 1000]]}]
    options = {"premium_when_unbudgeted": True, "preferred_skus": {"PICKED"}}
    out = rank_appliances(models, context(3), walls, needs, **options)
    assert out["groups"][0]["skus"] == ["PREMIUM", "MATCH", "PICKED"]
    assert any("예산 미정" in reason for reason in out["rows"]["PREMIUM"]["reasons"])
    capped = rank_appliances(models, context(3), walls, {**needs, "caps": {"refrigerator": 3_000_000}}, **options)
    assert "PREMIUM" not in capped["rows"]
    assert tops(rank_appliances(models, context(3), walls, {**needs, "sort": "price_asc"}, **options)) == ["PICKED"]


def test_recommendation_prioritizes_only_eligible_placed_models():
    result = rank_appliances(CATALOG, context(2), WALLS, {"wanted": ["refrigerator", "dishwasher"]},
                             eligibility=lambda p: "검증됨" if p.sku in ("R1", "R2") else None,
                             preferred_skus={"R1", "D12"})
    assert result["groups"][0]["skus"] == ["R1", "R2"]
    assert result["groups"][1]["empty"]["code"] == "model_installation_missing"
    assert "D12" not in result["rows"]
    mixed = rank_appliances(CATALOG, context(2), WALLS,
                            {"wanted": ["refrigerator", "dishwasher"], "budget_krw": 2_000_000, "budget_scope": "total"},
                            eligibility=lambda p: "검증됨" if p.sku in ("R1", "R2") else None, preferred_skus={"R1"})
    assert mixed["groups"][0]["skus"] == ["R2"]
    assert mixed["combination"]["items"] == []


def test_cooktop_reason_uses_burner_count_from_the_model_for_pot_habit():
    out = rank_appliances(CATALOG, context(4), WALLS, {"wanted": ["cooktop"], "prefs": {"burners_min": 3}})
    assert out["groups"][0]["skus"][0] == "C3"
    assert any("3구" in r and "냄비 3개" in r for r in out["rows"]["C3"]["reasons"])
    assert out["rows"]["C3"]["reasons"] != out["rows"]["C1"]["reasons"]


def test_built_in_cooktop_beats_portable_by_default():
    out = rank_appliances(CATALOG, context(), WALLS, {"wanted": ["cooktop"]})
    assert out["groups"][0]["skus"][-1] == "CP"


def test_budget_is_a_hard_filter_and_empty_category_says_why():
    out = rank_appliances(CATALOG, context(2), WALLS, {"wanted": ["dishwasher", "refrigerator"], "budget_krw": 1_000_000,
                                                      "budget_scope": "each"})
    dish, fridge = out["groups"][:2]
    assert dish["skus"] == ["D12"]
    assert fridge["skus"] == [] and "예산" in fridge["empty"]["why"] and "1,200,000원" in fridge["empty"]["why"]
    assert fridge["empty"]["adjust"]


def test_cheapest_first_when_asked():
    out = rank_appliances(CATALOG, context(), WALLS, {"wanted": ["cooktop"], "sort": "price_asc"})
    assert out["groups"][0]["skus"] == ["CP", "C1", "C3"]


def test_total_budget_picks_a_combination_and_ambiguous_budget_is_flagged_only_when_it_matters():
    needs = {"wanted": ["refrigerator", "dishwasher"], "budget_krw": 2_000_000, "budget_scope": "total",
             "prefs": {"place_settings": 14}}
    each = rank_appliances(CATALOG, context(2), WALLS, {**needs, "budget_scope": "each"})
    assert tops(each) == ["R2", "D14"]  # 품목마다 200만 원 안이면 14인용
    out = rank_appliances(CATALOG, context(2), WALLS, needs)
    assert tops(out) == ["R2", "D12"]  # 합쳐서 200만 원이면 12인용으로 맞춘다
    assert sum(out["rows"][s]["price_krw"] for s in tops(out)) <= 2_000_000
    assert "합산 예산" in out["rows"]["D12"]["reasons"][0]
    amb = rank_appliances(CATALOG, context(2), WALLS, {**needs, "budget_scope": None})
    assert amb["budget_question"] is not None
    one = rank_appliances(CATALOG, context(2), WALLS, {"wanted": ["dishwasher"], "budget_krw": 2_000_000})
    assert one["budget_question"] is None


def test_unknown_dimensions_stay_with_install_check():
    odd = P("RX", "refrigerator", "냉장고 (300L)", 900_000, capacity_l=300)
    odd = odd.model_copy(update={"product_dims_mm": odd.product_dims_mm.model_copy(update={"d": None})})
    out = rank_appliances([*CATALOG, odd], context(2), WALLS, {"wanted": ["refrigerator"]})
    assert "RX" in out["groups"][0]["skus"]
    assert any("설치 확인 필요" in r for r in out["rows"]["RX"]["reasons"])


def test_same_input_same_output():
    needs = {"wanted": ["cooktop", "dishwasher"], "prefs": {"color": "화이트"}}
    assert rank_appliances(CATALOG, context(3), WALLS, needs) == rank_appliances(CATALOG, context(3), WALLS, needs)


def test_item_budget_limits_only_that_item():
    """'식기세척기는 100만 원 안에서': 식기세척기에만 건다. 다른 품목은 그대로, 비면 그 품목 예산을 말한다."""
    out = rank_appliances(CATALOG, context(2), WALLS, {"wanted": ["refrigerator", "dishwasher"], "caps": {"refrigerator": 1_000_000}})
    fridge, dish = out["groups"][:2]
    assert fridge["skus"] == [] and "냉장고 예산 100만 원" in fridge["empty"]["why"]
    assert not any("합쳐서" in a for a in fridge["empty"]["adjust"])
    assert dish["skus"] and dish["empty"] is None


def test_explicit_price_order_precedes_soft_preferences_after_required_filtering():
    """명시 가격 정렬은 가구원·습관 선호보다 우선한다. 필수 사양은 prefs.strict로 먼저 거른다."""
    out = rank_appliances(CATALOG, context(4), WALLS, {"wanted": ["cooktop", "refrigerator"], "sort": "price_asc",
                                                      "prefs": {"burners_min": 3}})
    cook, fridge = out["groups"][:2]
    assert cook["skus"] == ["CP", "C1", "C3"]
    assert fridge["skus"] == ["R2", "R1"]


def test_comparison_uses_known_laundry_and_tv_specs_in_correct_units():
    products=[P('DRY10','dryer','건조기',900_000,dry_kg=10,kind='건조기'),
              P('TOWER25','wash_tower','워시타워',2_000_000,wash_kg=25,dry_kg=21,kind='워시타워'),
              P('TV163','tv','텔레비전',1_000_000,screen_cm=163,kind='LED TV')]
    out=rank_appliances(products,{},[],{'wanted':['dryer','wash_tower','tv']})
    reasons={sku:' '.join(row['reasons']) for sku,row in out['rows'].items()}
    assert '건조 10 kg' in reasons['DRY10'] and '건조기' in reasons['DRY10']
    assert '세탁 25 kg' in reasons['TOWER25'] and '건조 21 kg' in reasons['TOWER25']
    assert '화면 163 cm' in reasons['TV163'] and 'LED TV' in reasons['TV163']
    assert all('용량 확인 필요' not in text for text in reasons.values())
    assert out['rows']['DRY10']['dry_kg']==10
    assert out['rows']['TOWER25']['wash_kg']==25
    assert out['rows']['TV163']['screen_cm']==163


def test_missing_product_specs_are_not_invented_from_category_or_other_models():
    products=[P('DRYUNKNOWN','dryer','건조기',500_000),P('TVUNKNOWN','tv','TV',800_000),
              P('WASHONLY','wash_tower','워시타워',1_900_000,wash_kg=22)]
    out=rank_appliances(products,{},[],{'wanted':['dryer','tv','wash_tower']})
    dry=' '.join(out['rows']['DRYUNKNOWN']['reasons'])
    television=' '.join(out['rows']['TVUNKNOWN']['reasons'])
    tower=' '.join(out['rows']['WASHONLY']['reasons'])
    assert '건조 용량 확인 필요' in dry and ' kg' not in dry
    assert '화면 크기 확인 필요' in television and ' cm' not in television
    assert '세탁 22 kg' in tower and '건조 용량 확인 필요' in tower
    assert out['rows']['DRYUNKNOWN']['dry_kg'] is None


def test_partial_model_search_preserves_explicit_price_and_size_order():
    products=[P('GROUP77A','dryer','건조기',900_000,w=800),
              P('GROUP77B','dryer','건조기',300_000,w=400),
              P('GROUP77C','dryer','건조기',600_000,w=600)]
    for sort in ('price_asc','size_asc'):
        out=rank_appliances(products,{},[],{'query':'GROUP77','sort':sort})
        assert out['groups'][0]['skus']==['GROUP77B','GROUP77C','GROUP77A']


def test_exact_sku_priority_is_preserved_with_explicit_price_order():
    products=[P('GROUP77','dryer','건조기',900_000),P('GROUP77B','dryer','건조기',300_000)]
    out=rank_appliances(products,{},[],{'query':' group 77 ','sort':'price_asc'})
    assert out['groups'][0]['skus'][0]=='GROUP77'


def test_explicit_sort_precedes_sale_status_for_information_lookup():
    scenarios=[('price_asc',300_000,400),('price_desc',1_500_000,900),('size_asc',300_000,400),('size_desc',1_500_000,900)]
    for sort,price,width in scenarios:
        retired=P('RETIRED','dryer','단종 건조기',price,w=width).model_copy(update={'sale_status':'DISCONTINUED'})
        active=P('ACTIVE','dryer','현재 건조기',900_000,w=600)
        out=rank_appliances([active,retired],{},[],{'wanted':['dryer'],'sort':sort})
        assert out['groups'][0]['skus']==['RETIRED','ACTIVE'], sort
        assert out['rows']['RETIRED']['capabilities']['purchase'] is False
    default=rank_appliances([retired,active],{},[],{'wanted':['dryer']})
    assert default['groups'][0]['skus'][0]=='ACTIVE'
def test_installation_evidence_prioritizes_eligible_models_and_respects_strict_limits():
    def evidence(product):
        return "공식 설치 자료 확인" if product.sku == "R1" else None

    needs = {"wanted": ["refrigerator"]}
    out = rank_appliances(CATALOG, context(2), WALLS, needs, installation_doc=evidence)
    assert out["groups"][0]["skus"] == ["R1", "R2"]
    assert out["rows"]["R1"]["reasons"][0] == "공식 설치 자료 확인"
    assert out["rows"]["R1"]["install"] == "check"
    for restricted in ({"caps": {"refrigerator": 2_000_000}}, {"sort": "price_asc"}):
        out = rank_appliances(CATALOG, context(2), WALLS, {**needs, **restricted}, installation_doc=evidence)
        assert out["groups"][0]["skus"][0] == "R2"


def test_shared_quantity_applies_to_all_requested_categories():
    from core.appliance_needs import read_needs

    got = read_needs("냉장고는 그대로 쓰고 식기세척기랑 인덕션을 각 두 대 살 거야", CATALOG)
    assert got["quantities"] == {"dishwasher": 2, "cooktop": 2}
    assert got["drop"] == ["refrigerator"]


def test_induction_excludes_hybrid_radiant_and_unverified_heating_types():
    other = [P("H1", "cooktop", "하이브리드 인덕션", 100_000, kind="하이브리드"),
             P("E1", "cooktop", "하이라이트", 110_000),
             P("U1", "cooktop", "전기레인지 2구", 120_000)]
    needs = {"wanted": ["cooktop"], "prefs": {"cooktop_kind": "induction"}}
    assert set(rank_appliances(CATALOG + other, context(), WALLS, needs)["groups"][0]["skus"]) == {"C1", "C3", "CP"}
    needs["prefs"]["cooktop_kind"] = "electric_range"
    assert {"E1", "H1"} <= set(rank_appliances(CATALOG + other, context(), WALLS, needs)["groups"][0]["skus"])
