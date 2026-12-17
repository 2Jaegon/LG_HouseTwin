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


# ---- 장 안 가전: 실측은 그 장 안쪽 폭·높이·깊이 (지예 12-17) ----
from recommender.cabinet import normalize  # noqa: E402
from recommender.install_flow import cab_guide, cab_measured  # noqa: E402


def test_measured_after_target_without_official_basis_goes_to_consult():
    # 잰 뒤에도 공식 기준·필요 정보가 없어 판정 불가면 구매 검토가 아니라 설치 상담
    assert stage("unknown", need="in_cab", done=True) == "consult"
    assert stage("conditional", need="in_cab", done=True) == "ready"


def test_new_cabinet_design_values_are_not_a_measurement():
    assert cab_measured(normalize({"kind": "fridge"})) is False


def test_existing_cabinet_is_measured_only_with_all_three_inside_values():
    full = normalize({"kind": "fridge", "mode": "existing", "measured_mm": {"w": 940, "h": 1910, "d": 720}})
    assert cab_measured(full) is True
    for a in "whd":
        part = normalize({"kind": "fridge", "mode": "existing", "measured_mm": {**full["measured_mm"], a: None}})
        assert cab_measured(part) is False, a
    assert cab_measured(normalize({"kind": "fridge", "mode": "existing"})) is False


def _inside_local(cx, cz, yaw, xz):
    import math
    u = (math.cos(yaw - math.pi / 2), math.sin(yaw - math.pi / 2))
    f = (math.cos(yaw), math.sin(yaw))
    dx, dz = xz[0] - cx, xz[1] - cz
    return (dx * u[0] + dz * u[1]) * 1000, (dx * f[0] + dz * f[1]) * 1000


def test_cabinet_guide_points_at_the_inside_of_that_cabinet_whatever_its_turn():
    import math
    cfg = normalize({"kind": "fridge", "mode": "existing", "measured_mm": {"w": 940, "h": 1910, "d": 720}})
    o, p = cfg["outer_mm"], cfg["parts"]
    for yaw in (0.0, math.pi / 2, 2.3):
        tags = cab_guide((2.0, -1.0), yaw, 0.0, cfg)
        assert [t["key"] for t in tags] == ["w_mm", "h_mm", "d_mm"]
        for t in tags:
            a, b = _inside_local(2.0, -1.0, yaw, t["xz"])
            assert -o["w"] / 2 + p["side_l"] - 1 <= a <= o["w"] / 2 - p["side_r"] + 1, (yaw, t)
            assert -o["d"] / 2 + p["back"] - 1 <= b <= o["d"] / 2 + 1, (yaw, t)
            assert 0 < t["y"] < (o["h"] - p["upper_h"]) / 1000, t  # 위 수납장 밑 가전 칸 안
        w = _inside_local(2.0, -1.0, yaw, tags[0]["xz"])
        assert abs(w[1] - o["d"] / 2) < 1  # 폭은 장 앞면에서 잰다


def test_cabinet_guide_follows_the_bay_floor():
    cfg = normalize({"kind": "oven_tall"})
    low = cab_guide((0.0, 0.0), 0.0, 0.0, cfg)
    up = cab_guide((0.0, 0.0), 0.0, 0.5, cfg)
    floor = cfg["parts"]["niche_y"] / 1000
    assert all(t["y"] > floor for t in low)
    assert all(abs(b["y"] - a["y"] - 0.5) < 1e-6 for a, b in zip(low, up))
