"""배치 불가·조건부 제품의 대안 추천 (docs/specs/fit-rules.md '대안 추천').

판정은 같은 자리에서 다시 한 결과(judge)를 그대로 쓰고, 이 모듈은 고르고 줄 세우고 까닭을 쓴다."""
from core.models import CmfOption, Clearance, Dims, Product
from recommender.alternatives import recommend_alternatives


def _p(sku, w=900, h=1800, d=700, cap=600, price=3_000_000, color="베이지", hex_="#E8DFD0", cat="refrigerator",
       install="freestanding", swing=None, side=10, top=10, back=20, status="ACTIVE"):
    return Product(sku=sku, name=f"제품 {sku}", category=cat, zone_fit=["kitchen"], install_type=install,
                   product_dims_mm=Dims(w=w, h=h, d=d), clearance_mm=Clearance(side=side, top=top, back=back),
                   door_swing_mm=swing, options=({"capacity_l": cap} if cap else {}),
                   cmf_options=[CmfOption(color=color, hex_approx=hex_)],
                   source_url=None, source_checked_at=None, sale_status=status, price_krw=price)


def _r(code, verdict="no_fit", label=None):
    return {"code": code, "label": label or code, "ref": None, "verdict": verdict}


FIT = {"verdict": "fit", "reasons": [], "pose": {"center_xz": [1, 1], "yaw_rad": 0, "wall_id": "w1"}}


def _judge(table):
    return lambda prod: table[prod.sku]


def skus(res):
    return [it["sku"] for it in res["items"]]


def test_fit_needs_no_alternative():
    base = _p("base")
    res = recommend_alternatives(base, {"verdict": "fit", "reasons": []}, [_p("a", w=800)], _judge({"a": FIT}))
    assert res["status"] == "not_needed" and res["items"] == []


def test_unknown_asks_for_missing_info_instead():
    base = _p("base")
    res = recommend_alternatives(base, {"verdict": "unknown", "reasons": [_r("dims_unknown", "unknown", "제품 치수 정보 없음")]},
                                 [_p("a", w=800)], _judge({"a": FIT}))
    assert res["status"] == "need_info" and res["items"] == []
    assert "제품 치수 정보 없음" in res["missing"]
    assert "치수" in res["message"]


def test_no_fit_recommends_only_placeable_products_same_category():
    base = _p("base", w=914)
    cands = [_p("ok", w=830), _p("still_bad", w=900), _p("other_cat", w=600, cat="washer"),
             _p("discontinued", w=800, status="DISCONTINUED"), base]
    table = {"ok": FIT, "still_bad": {"verdict": "no_fit", "reasons": [_r("hits_wall")], "pose": FIT["pose"]},
             "other_cat": FIT, "discontinued": FIT}
    res = recommend_alternatives(base, {"verdict": "no_fit", "reasons": [_r("hits_wall")]}, cands, _judge(table))
    assert res["status"] == "recommend"
    assert skus(res) == ["ok"]


def test_fit_ranks_before_conditional_then_resolution_then_similarity():
    base = _p("base", w=914, cap=650, price=4_000_000)
    cands = [_p("cond", w=860, cap=640, price=4_000_000), _p("fit_far", w=700, cap=300, price=1_500_000),
             _p("fit_near", w=850, cap=620, price=3_800_000)]
    cond = {"verdict": "conditional", "reasons": [_r("tight", "conditional")], "pose": FIT["pose"]}
    res = recommend_alternatives(base, {"verdict": "no_fit", "reasons": [_r("hits_wall")]}, cands,
                                 _judge({"cond": cond, "fit_far": FIT, "fit_near": FIT}))
    assert skus(res) == ["fit_near", "fit_far", "cond"]


def test_conditional_base_only_gets_safer_fit_products():
    base = _p("base", w=900)
    cond = {"verdict": "conditional", "reasons": [_r("tight", "conditional")], "pose": FIT["pose"]}
    res = recommend_alternatives(base, {"verdict": "conditional", "reasons": [_r("tight", "conditional", "여유가 마진보다 적음")]},
                                 [_p("c", w=880), _p("f", w=850)], _judge({"c": cond, "f": FIT}))
    assert skus(res) == ["f"]
    assert res["base_checks"] == ["여유가 마진보다 적음"]   # 지금 제품을 그대로 둘 때 확인할 것


def test_top_three_and_one_per_family():
    base = _p("base", w=914)
    cands = [_p(f"x{i}", w=800 + i) for i in range(5)]
    family = {"x0": "F1", "x1": "F1", "x2": "F2", "x3": "F3", "x4": "F4"}
    res = recommend_alternatives(base, {"verdict": "no_fit", "reasons": [_r("hits_wall")]}, cands,
                                 _judge({c.sku: FIT for c in cands}), family_of=family.get)
    assert len(res["items"]) == 3
    fams = [family[s] for s in skus(res)]
    assert len(set(fams)) == 3


def test_same_color_wins_when_everything_else_ties():
    base = _p("base", w=914, color="베이지")
    cands = [_p("black", w=850, color="블랙", hex_="#111111"), _p("beige", w=851, color="베이지")]
    res = recommend_alternatives(base, {"verdict": "no_fit", "reasons": [_r("hits_wall")]}, cands,
                                 _judge({"black": FIT, "beige": FIT}))
    assert skus(res) == ["beige", "black"]


def test_color_only_variants_show_once_closest_color_first():
    """묶음(family) 정보가 없어도 크기·설치 형태가 같은 제품은 색만 다른 것으로 보고 하나만."""
    base = _p("base", w=914, color="베이지")
    cands = [_p("black", w=850, color="블랙", hex_="#111111"), _p("beige", w=850, color="베이지")]
    res = recommend_alternatives(base, {"verdict": "no_fit", "reasons": [_r("hits_wall")]}, cands,
                                 _judge({"black": FIT, "beige": FIT}))
    assert skus(res) == ["beige"]


def test_reasons_explain_width_capacity_and_price_differences():
    base = _p("base", w=914, cap=650, price=4_000_000)
    res = recommend_alternatives(base, {"verdict": "no_fit", "reasons": [_r("hits_wall")]},
                                 [_p("a", w=844, cap=638, price=3_680_000)], _judge({"a": FIT}))
    it = res["items"][0]
    assert "선택한 제품보다 폭이 70mm 작아 현재 공간에 배치할 수 있어요." in it["reasons"]
    assert "용량은 12L 작고 가격은 8% 낮아요." in it["reasons"]
    assert it["diff"] == {"price_krw": -320_000, "price_pct": -8, "capacity_l": -12, "w_mm": -70, "h_mm": 0, "d_mm": 0}
    assert it["resolved"] == ["hits_wall"]


def test_front_space_reason_uses_door_swing_difference():
    base = _p("base", swing=780)
    res = recommend_alternatives(base, {"verdict": "no_fit", "reasons": [_r("front_blocked")]},
                                 [_p("a", swing=600)], _judge({"a": FIT}))
    assert "문 열림 공간이 180mm 적게 필요해요." in res["items"][0]["reasons"]


def test_clearance_and_height_reasons():
    base = _p("base", h=1860, side=50, top=50, back=50)
    res = recommend_alternatives(base, {"verdict": "no_fit", "reasons": [_r("clearance_blocked"), _r("ceiling_low")]},
                                 [_p("a", h=1790, side=10, top=10, back=20)], _judge({"a": FIT}))
    rs = res["items"][0]["reasons"]
    assert "필요한 설치 여유(옆·위·뒤)가 150mm 적어요." in rs
    assert "선택한 제품보다 높이가 70mm 낮아 현재 공간에 배치할 수 있어요." in rs


def test_mount_problem_prefers_install_type_that_fits_here():
    base = _p("base", install="built_in")
    res = recommend_alternatives(base, {"verdict": "no_fit", "reasons": [_r("needs_wall")]},
                                 [_p("free", install="freestanding")], _judge({"free": FIT}))
    assert "설치 형태가 일반형이라 이 자리에 놓을 수 있어요." in res["items"][0]["reasons"]


def test_remaining_checks_and_utility_lines():
    base = _p("base", w=914, cat="dishwasher")
    cond = {"verdict": "conditional", "reasons": [_r("passage_narrow", "conditional", "문을 열었을 때 앞 통로가 좁음")],
            "pose": FIT["pose"]}
    util = {"a": {"needs": ["power", "water", "drain"], "plan_kind": "unknown",
                  "items": [{"code": "power_loc", "status": "met"}, {"code": "water_loc", "status": "site"},
                            {"code": "drain_loc", "status": "site"}]}}
    res = recommend_alternatives(base, {"verdict": "no_fit", "reasons": [_r("hits_wall")]}, [_p("a", w=850, cat="dishwasher")],
                                 _judge({"a": cond}), utility=lambda prod: util.get(prod.sku))
    it = res["items"][0]
    assert "현재 콘센트 위치를 사용할 수 있어요." in it["reasons"]
    assert "급배수 연결은 현장 확인이 필요해요." in it["remaining"]
    assert "문을 열었을 때 앞 통로가 좁음" in it["remaining"]


def test_utility_problem_prefers_products_that_use_existing_pins():
    base = _p("base", cat="washer")
    work = {"needs": ["power", "water"], "plan_kind": "work", "items": []}
    ok = {"needs": ["power", "water"], "plan_kind": "existing",
          "items": [{"code": "power_loc", "status": "met"}, {"code": "water_loc", "status": "met"}]}
    util = {"base": work, "needs_work": work, "uses_existing": ok}
    res = recommend_alternatives(base, {"verdict": "conditional", "reasons": []},
                                 [_p("needs_work", cat="washer"), _p("uses_existing", cat="washer")],
                                 _judge({"needs_work": FIT, "uses_existing": FIT}), utility=lambda prod: util[prod.sku])
    assert skus(res)[0] == "uses_existing"
    assert "utility" in res["items"][0]["resolved"]


def test_nothing_placeable_says_so():
    base = _p("base", w=914)
    res = recommend_alternatives(base, {"verdict": "no_fit", "reasons": [_r("hits_wall")]}, [_p("a", w=910)],
                                 _judge({"a": {"verdict": "no_fit", "reasons": [_r("hits_wall")], "pose": FIT["pose"]}}))
    assert res["status"] == "recommend" and res["items"] == []
    assert "찾지 못했어요" in res["message"]
