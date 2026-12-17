"""설치 판정 흐름: 1차 판정(모델 치수) → 실측 대상? → 실측 → 최종 판정(잰 치수) → 구매 검토/보류."""
from recommender.install_flow import measure_reason, stage


def gap(mm, need=0):
    return {"mm": mm, "need_mm": need}


def test_built_in_products_need_measuring():
    assert measure_reason("built_in", in_cab=False, niche=False, gaps={}) == "built_in"
    assert measure_reason("built_in_look", in_cab=False, niche=False, gaps={}) == "built_in"


def test_appliance_in_cabinet_needs_measuring():
    assert measure_reason("freestanding", in_cab=True, niche=False, gaps={}) == "in_cab"


def test_niche_between_walls_needs_measuring():
    assert measure_reason("freestanding", in_cab=False, niche=True, gaps={}) == "niche"


def test_tight_side_gap_needs_measuring():
    assert measure_reason("freestanding", in_cab=False, niche=False, gaps={"left": gap(30, 10)}) == "tight"
    assert measure_reason("freestanding", in_cab=False, niche=False, gaps={"top": gap(20)}) == "tight"


def test_open_room_freestanding_is_not_a_target():
    gaps = {"left": gap(800, 10), "right": gap(None), "top": gap(600), "back": gap(5, 50)}
    assert measure_reason("freestanding", in_cab=False, niche=False, gaps=gaps) is None


def test_back_gap_alone_does_not_make_a_target():
    # 벽에 붙여 놓으면 뒤 틈은 늘 빠듯하다. 재도 바뀌지 않으니 실측 대상이 아니다.
    assert measure_reason("freestanding", in_cab=False, niche=False, gaps={"back": gap(0, 50)}) is None


def test_first_verdict_no_fit_holds_placement():
    assert stage("no_fit", need=None, done=False) == "hold"
    assert stage("no_fit", need="built_in", done=False) == "hold"


def test_target_not_measured_waits_for_measure():
    assert stage("fit", need="niche", done=False) == "measure"
    assert stage("conditional", need="niche", done=False) == "measure"


def test_measured_target_gets_final_verdict():
    assert stage("fit", need="niche", done=True) == "ready"
    assert stage("no_fit", need="niche", done=True) == "final_hold"


def test_non_target_goes_straight_to_review():
    assert stage("fit", need=None, done=False) == "ready"
    assert stage("unknown", need=None, done=False) == "ready"
