"""스타일·사진 관찰 → 분류별 상세 가구 순위 (recommender/furniture_style.py).

특징표(data/furniture_style/furniture2_traits.json)에서 그 모델에서 확인한 특징으로만 점수를 낸다.
비슷한 모델이 없으면 빈 목록: 기본 상자 가구로 바꿔 넣지 않는다.
"""
from recommender import furniture_style as fs

T = fs.load()


def top(category, **kw):
    got = fs.rank(T, category, fs.want(**kw))
    return [r["variant"] for r in got]


def test_classic_and_nordic_choose_different_sofa_models():
    classic, nordic = top("sofa", style="french_classic"), top("sofa", style="nordic")
    assert classic and nordic
    assert classic[0] != nordic[0] and not set(classic) & set(nordic)
    assert all("french_classic" in T["variants"][v]["style_tags"] for v in classic)
    assert all("nordic" in T["variants"][v]["style_tags"] for v in nordic)


def test_ranked_models_carry_reasons_from_their_own_features():
    r = fs.rank(T, "sofa", fs.want(style="french_classic"))[0]
    assert r["reasons"] and r["score"] >= fs.STYLE_MIN
    assert r["variant"] in T["variants"] and r["label"] == T["variants"][r["variant"]]["label"]


def test_no_similar_model_gives_nothing_instead_of_a_stand_in():
    assert top("sofa", style="mediterranean") == []
    assert top("bed", style="nordic") == []


def test_photo_observation_matches_form_material_and_tone():
    seen = {"forms": ["curved"], "materials": ["boucle"], "tone": "light", "color": "cream"}
    got = top("sofa", seen=seen)
    assert got[0] in {"curved_boucle", "cloud_cream", "crescent_cream"}
    dark = top("sofa", seen={"forms": ["chaise"], "materials": ["leather"], "tone": "dark", "color": "black"})
    assert dark[0] in {"leather_chaise_left", "leather_chaise_right"}
    assert "curved_boucle" not in dark


def test_photo_side_of_chaise_is_kept():
    got = top("sofa", seen={"forms": ["chaise", "chaise_left"], "materials": ["leather"], "tone": "dark", "color": "black"})
    assert got[0] == "leather_chaise_left"


def test_photo_wins_over_style_word_for_form_and_material():
    got = top("coffee_table", style="nordic", seen={"forms": ["round"], "materials": ["oak"], "tone": "mid"})
    assert got[0] == "round_oak_fin"


def test_photo_with_nothing_similar_gives_nothing():
    assert top("tv_console", seen={"materials": ["glass"], "forms": ["open_shelf"]}) == []
    assert top("armchair", seen={"materials": ["leather"], "forms": ["quilted"], "tone": "light"}) == []


def test_kitchen_wood_island_from_photo():
    got = top("island", seen={"materials": ["oak"], "forms": ["handleless"], "tone": "mid"})
    assert got and got[0] in {"oak_linear", "oak_stone", "compact_oak_shelf"}


def test_no_cue_keeps_every_candidate_in_a_fixed_order():
    a, b = top("sofa"), top("sofa")
    assert a == b and len(a) == len([v for v in T["variants"].values() if v["category"] == "sofa"])


def test_exclude_skips_the_current_model():
    got = top("sofa", style="nordic")
    assert got[0] not in [r["variant"] for r in fs.rank(T, "sofa", fs.want(style="nordic"), exclude={got[0]})]


def test_sizes_are_ordered_small_to_large_with_meters():
    sz = fs.sizes(T, "curved_boucle")
    assert [s["size"] for s in sz] == ["s", "m", "l"]
    assert all(s["sku"].startswith("decor:") and len(s["size_m"]) == 3 for s in sz)
    assert sz[0]["size_m"][0] < sz[-1]["size_m"][0]
