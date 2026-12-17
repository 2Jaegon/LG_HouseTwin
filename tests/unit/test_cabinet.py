"""맞춤장(빌트인 주방) 부재와 내부 빈 공간 — 테스트 먼저. 규칙은 docs/specs/builtin-kitchen.md."""
import pytest

from recommender.cabinet import cavity_floor_mm, KINDS, interior, normalize, suggest
from recommender.cabinet_fit import load_rules

RULES = load_rules()


def fridge_cab(**parts):
    return normalize({"kind": "fridge", "mode": "new", "outer_mm": {"w": 958, "h": 2300, "d": 720}, "parts": parts})


def test_fridge_housing_interior_is_outer_minus_its_parts():
    c = fridge_cab()  # 측판 18 + 18, 위 수납장 400, 뒷판 없음
    assert interior(c) == {"w": 922, "h": 1900, "d": 720, "source": "designed"}


def test_thicker_side_panel_shrinks_the_inside_but_not_the_outside():
    c = fridge_cab(side_l=25)
    assert c["outer_mm"]["w"] == 958
    assert interior(c)["w"] == 915


def test_fillers_end_panels_and_back_take_room_from_the_inside():
    c = fridge_cab(filler_l=20, end_r=16, back=9, upper_h=350)
    i = interior(c)
    assert (i["w"], i["h"], i["d"]) == (958 - 18 - 18 - 20 - 16, 2300 - 350, 711)


def test_dishwasher_bay_is_the_space_under_the_counter_between_fixed_faces():
    c = normalize({"kind": "dishwasher", "mode": "new", "outer_mm": {"w": 636, "h": 850, "d": 600}})
    assert interior(c) == {"w": 600, "h": 820, "d": 600, "source": "designed"}  # 상판 30, 측판 18 + 18


def test_existing_cabinet_uses_measured_inside_as_typed():
    c = normalize({"kind": "fridge", "mode": "existing", "outer_mm": {"w": 958, "h": 2300, "d": 720},
                   "measured_mm": {"w": 925, "h": 1880, "d": None}, "parts": {"side_l": 40}})
    assert interior(c) == {"w": 925, "h": 1880, "d": None, "source": "measured"}


def test_existing_cabinet_outer_follows_the_measured_inside_so_3d_matches():
    """기존 장 안쪽을 재면 3D 외경도 그만큼 (외경 = 실측 안쪽 + 판재). 안 잰 축은 그대로."""
    c = normalize({"kind": "fridge", "mode": "existing", "outer_mm": {"w": 958, "h": 2300, "d": 720},
                   "measured_mm": {"w": 925, "h": 1880, "d": None}, "parts": {"side_l": 40}})
    assert c["outer_mm"] == {"w": 925 + 40 + 18, "h": 1880 + 400, "d": 720}
    dw = normalize({"kind": "dishwasher", "mode": "existing", "measured_mm": {"w": 602, "h": 818, "d": 580}})
    p = dw["parts"]
    assert dw["outer_mm"]["w"] == 602 + p["side_l"] + p["side_r"] + p.get("filler_l", 0) + p.get("filler_r", 0)
    assert dw["outer_mm"]["h"] == 818 + p["counter"] and dw["outer_mm"]["d"] == 580 + p.get("back", 0)
    new = normalize({"kind": "fridge", "mode": "new", "outer_mm": {"w": 958, "h": 2300, "d": 720}})
    assert new["outer_mm"] == {"w": 958, "h": 2300, "d": 720}


def test_suggest_new_housing_from_official_rule_only():
    c = suggest("fridge", RULES.get("G646GBB031"))
    assert interior(c) == {"w": 922, "h": 1869, "d": 720, "source": "designed"}
    assert c["outer_mm"] == {"w": 958, "h": 2269, "d": 720}
    dw = suggest("dishwasher", RULES.get("DUE6BGE"))
    assert interior(dw)["w"] == 600 and interior(dw)["h"] == 820 and interior(dw)["d"] == 600
    assert suggest("fridge", RULES.get("D646GBB021")) is None  # 공식 기준이 없는 모델은 권장 치수를 내지 않는다


def test_parts_are_checked():
    with pytest.raises(ValueError):
        fridge_cab(side_l=-1)
    with pytest.raises(ValueError):
        fridge_cab(side_l=80)
    with pytest.raises(ValueError):
        normalize({"kind": "fridge", "mode": "new", "outer_mm": {"w": 900, "h": 2300, "d": 720}, "parts": {"side_l": 500}})
    with pytest.raises(ValueError):
        normalize({"kind": "fridge", "mode": "new", "outer_mm": {"w": 958, "h": 2300, "d": 720}, "parts": {"nope": 1}})
    with pytest.raises(ValueError):
        normalize({"kind": "fridge", "mode": "guess", "outer_mm": {"w": 958, "h": 2300, "d": 720}})


def test_all_wall_modules_open_and_styles_checked():
    first = {k for k, v in KINDS.items() if v["stage"] == 1}
    assert {"fridge", "dishwasher", "sink", "base", "wall", "tall", "glass_tall", "low", "corner", "island_storage", "tvwall",
            "oven_tall", "cooktop_base", "hood_cab"} <= first
    c = normalize({"kind": "base", "parts": {"style": "drawer", "drawers": 2}})
    assert c["parts"]["style"] == "drawer" and c["outer_mm"]["h"] == 910  # 몸체 800 + 다리 80 + 상판 30
    with pytest.raises(ValueError):  # 상부장에 서랍은 없다
        normalize({"kind": "wall", "parts": {"style": "drawer"}})
    with pytest.raises(ValueError):
        normalize({"kind": "base", "parts": {"hinge": "x"}})


def test_appliance_bays_have_their_own_cavity():
    oven = normalize({"kind": "oven_tall", "parts": {"niche_y": 900, "niche_h": 590}})
    assert interior(oven)["h"] == 590 and cavity_floor_mm(oven) == 900
    tv = normalize({"kind": "tvwall", "outer_mm": {"w": 3000, "h": 2400, "d": 400}, "parts": {"side_w": 600, "media_h": 450, "upper_h": 400}})
    assert interior(tv)["w"] == 1800 and interior(tv)["h"] == 1550 and cavity_floor_mm(tv) == 450
    cook = normalize({"kind": "cooktop_base"})
    assert interior(cook)["w"] == 0  # 공식 타공 치수를 모르면 0 (판정 불가)


def test_cooktop_sits_on_counter_top_surface():
    # 인덕션 모델 원점은 조리대 윗면(유리 4 mm 위, 본체는 그 아래로 매립). 상판 아랫면에 두면 상판 속에 묻힌다
    cook = normalize({"kind": "cooktop_base"})
    assert cavity_floor_mm(cook) == cook["outer_mm"]["h"] == 910


def test_old_saved_wall_cabinet_gets_default_style():
    c = normalize({"kind": "wall", "outer_mm": {"w": 800, "h": 700, "d": 350}, "parts": {"shelves": 2}})
    assert c["parts"]["style"] == "door"


def test_glass_wall_cabinet_has_glass_doors_and_opaque_body():
    c = normalize({"kind": "glass_wall", "mode": "new", "outer_mm": {"w": 800, "h": 700, "d": 370}})
    assert c["glass"] == "clear" and c["parts"]["shelves"] >= 1
    tinted = normalize({**c, "glass": "bronze"})
    assert tinted["glass"] == "bronze"
    with pytest.raises(ValueError):
        normalize({**c, "glass": "mirror"})


def test_finishes_are_per_part_and_only_from_the_palette():
    c = normalize({"kind": "drawer", "mode": "new", "outer_mm": {"w": 600, "h": 850, "d": 600},
                   "finish": {"front": "sage_matte", "top": "stone_white"}})
    assert c["finish"]["front"] == "sage_matte" and c["finish"]["top"] == "stone_white"
    assert c["finish"]["body"]  # 몸통은 기본 마감
    with pytest.raises(ValueError):
        normalize({**c, "finish": {"front": "stone_white"}})  # 상판 돌을 문짝에 쓰지 않는다
    with pytest.raises(ValueError):
        normalize({**c, "finish": {"front": "#ff0000"}})


def test_dishwasher_bay_matches_base_height_when_official_range_allows():
    # DUB61TBE: 공간 높이 815~880 (820 초과는 다리 조절). 연속 상판 아래(910 − 30 = 880)는 범위 안이라 하부장과 같은 높이로
    from recommender.cabinet import counter_height
    rule = RULES.get("DUB61TBE")
    dw = suggest("dishwasher", rule)
    assert dw["outer_mm"]["h"] == 850  # 권장 820 + 상판 30 (예전엔 이대로 두어 상판 아래 60 mm가 비었다)
    assert counter_height(dw, rule, 910) == 910
    assert counter_height(dw, rule, 950) is None  # 920은 공식 범위(880) 밖: 장을 늘리지 않는다
    assert counter_height(dw, None, 910) is None  # 공식 기준이 없으면 모른다


def test_dishwasher_leg_lift_stays_in_official_range():
    from recommender.cabinet import leg_lift_mm
    rule = RULES.get("DUB61TBE")
    dw = suggest("dishwasher", rule)
    tall = normalize({**dw, "outer_mm": {**dw["outer_mm"], "h": 910}})
    assert leg_lift_mm(tall, rule) == 60   # 공간 880: 다리 60 mm 올림 → 제품 윗면 875, 상판 아래 5 mm (권장 820 − 제품 815와 같은 틈)
    assert leg_lift_mm(dw, rule) == 0      # 권장 높이 820이면 그대로 바닥에
    over = normalize({**dw, "outer_mm": {**dw["outer_mm"], "h": 990}})
    assert leg_lift_mm(over, rule) == 60   # 다리는 공식 최대까지만 (장 판정은 따로 부적합)
    assert leg_lift_mm(tall, None) == 0


def test_inside_size_can_be_set_directly_and_the_outside_follows():
    """가전 칸 안쪽 폭·높이·깊이를 직접 (지예 12-17). 겉 크기는 판재만큼 따라가고, 높이는 그 칸만 바꾼다."""
    from recommender.cabinet import with_inside
    oven = normalize({"kind": "oven_tall"})
    cur = interior(oven)
    got = with_inside(oven, {"w": cur["w"] + 20, "h": cur["h"] + 30, "d": cur["d"] - 10})
    assert {a: interior(got)[a] for a in "whd"} == {"w": cur["w"] + 20, "h": cur["h"] + 30, "d": cur["d"] - 10}
    assert got["outer_mm"]["h"] == oven["outer_mm"]["h"]  # 오븐 칸만 커지고 키큰장 높이는 그대로
    fridge = normalize({"kind": "fridge"})
    got = with_inside(fridge, {"h": interior(fridge)["h"] + 40})
    assert interior(got)["h"] == interior(fridge)["h"] + 40 and got["outer_mm"]["h"] == fridge["outer_mm"]["h"]
    dw = normalize({"kind": "dishwasher"})
    got = with_inside(dw, {"h": interior(dw)["h"] + 15})
    assert interior(got)["h"] == interior(dw)["h"] + 15
