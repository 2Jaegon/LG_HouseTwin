"""전원·급배수 연결 판정 (docs/specs/utility-pins.md).

핀 하나 찍었다고 연결 조건을 통과시키지 않는다. 위치 확인과 연결 조건 확인은 따로 본다.
신설·이설 후보만 있으면 기존 설비로 보지 않는다. 공식 기준이 모자라면 비율을 만들지 않는다.
"""
from recommender import utility as U

AIR = {"sku": "AS-TEST", "category": "air_purifier", "name": "퓨리케어 공기청정기"}
DW = {"sku": "DUE6BGE", "category": "dishwasher", "name": "식기세척기"}
COOK = {"sku": "BEI3ANHLE", "category": "cooktop", "name": "인덕션"}
FRIDGE = {"sku": "F-TEST", "category": "refrigerator", "name": "디오스 냉장고"}
ICE = {"sku": "F-ICE", "category": "refrigerator", "name": "디오스 얼음정수기 냉장고"}
WASHER = {"sku": "W-TEST", "category": "washer", "name": "트롬 세탁기"}

AT = {"center_xz": [1.0, 1.0], "yaw_rad": 0.0, "size_m": [0.6, 0.85, 0.6], "wall_id": "w1"}


def pin(kind, status="existing", xz=(1.2, 0.8), **kw):
    return {"pin_id": f"pin_{kind}_{status}", "kind": kind, "status": status, "source": "user", "wall_id": "w1",
            "xz": list(xz), "height_m": None, "route": None, "conn_checked": False, **kw}


def items(r):
    return {i["code"]: i for i in r["items"]}


# ---- 제품마다 필요한 입력만 ----
def test_air_purifier_needs_power_only():
    n = U.needs_for(AIR)
    assert n["needs"] == ["power"]
    r = U.judge(AIR, AT, [pin("power")])
    assert all(not c.startswith(("water", "drain", "hose")) for c in items(r))


def test_dishwasher_needs_power_water_drain_and_hose():
    n = U.needs_for(DW)
    assert n["needs"] == ["power", "water", "drain"]
    assert n["hose"] is True


def test_plain_fridge_power_only_but_ice_water_fridge_needs_water():
    assert U.needs_for(FRIDGE)["needs"] == ["power"]
    assert U.needs_for(ICE)["needs"] == ["power", "water"]


def test_washer_needs_water_and_drain():
    assert U.needs_for(WASHER)["needs"] == ["power", "water", "drain"]


# ---- 위치 상태 ----
def test_confirmed_existing_outlet_location_met_but_condition_not_without_check():
    it = items(U.judge(AIR, AT, [pin("power")]))
    assert it["power_loc"]["status"] == "met"
    assert it["power_cond"]["status"] == "site"   # 핀 하나 찍었다고 연결 조건은 통과하지 않는다


def test_condition_met_only_after_user_checks_it():
    it = items(U.judge(AIR, AT, [pin("power", conn_checked=True)]))
    assert it["power_cond"]["status"] == "met"


def test_estimated_outlet_needs_site_check():
    it = items(U.judge(AIR, AT, [pin("power", status="estimated")]))
    assert it["power_loc"]["status"] == "site"


def test_new_candidate_alone_is_not_existing_and_needs_work():
    r = U.judge(AIR, AT, [pin("power", status="candidate", conn_checked=True)])
    it = items(r)
    assert it["power_loc"]["status"] == "unmet"
    assert it["power_cond"]["status"] == "unmet"
    assert r["plan_kind"] == "work"
    assert "add_outlet" in r["work"]


def test_no_pin_is_unknown_not_pass():
    r = U.judge(AIR, AT, [])
    assert items(r)["power_loc"]["status"] == "site"
    assert r["plan_kind"] == "unknown"


def test_far_pin_is_not_used_for_this_product():
    it = items(U.judge(AIR, AT, [pin("power", xz=(5.0, 5.0))]))
    assert it["power_loc"]["status"] == "site"


def test_explicit_link_overrides_distance():
    it = items(U.judge(AIR, {**AT, "placement_id": "pl_1"}, [pin("power", xz=(5.0, 5.0), for_id="pl_1")]))
    assert it["power_loc"]["status"] == "met"


def test_existing_preferred_over_candidate_when_both_near():
    r = U.judge(AIR, AT, [pin("power", status="candidate"), pin("power")])
    assert items(r)["power_loc"]["status"] == "met"
    assert r["plan_kind"] == "existing"


# ---- 개수 집계 ----
def test_complete_list_counts_items():
    r = U.judge(AIR, AT, [pin("power", conn_checked=True)])
    assert r["complete"] is True
    assert r["summary"] == "필수 2항목 중 2항목 확인 완료"


def test_partial_count_and_unmet_reason():
    r = U.judge(AIR, AT, [pin("power", status="candidate")])
    assert r["summary"] == "필수 2항목 중 0항목 확인 완료"
    assert any(i["status"] == "unmet" and i["why"] for i in r["items"])


def test_na_excluded_from_count():
    r = U.summarize([{"code": "a", "status": "met"}, {"code": "b", "status": "na"}, {"code": "c", "status": "site"}], complete=True)
    assert r == "필수 2항목 중 1항목 확인 완료"


def test_incomplete_official_list_shows_no_ratio():
    r = U.judge(COOK, AT, [pin("power", conn_checked=True)])
    assert r["complete"] is False
    assert r["summary"] == "공식 기준 추가 확인 필요"
    assert "항목 중" not in r["summary"]
    assert r["missing"]  # 무엇이 없는지 적는다


def test_cooktop_condition_never_met_without_official_circuit_value():
    it = items(U.judge(COOK, AT, [pin("power", conn_checked=True)]))
    assert it["power_cond"]["status"] == "site"


def test_cooktop_new_candidate_outlet_does_not_pass_power():
    it = items(U.judge(COOK, AT, [pin("power", status="candidate", conn_checked=True)]))
    assert it["power_loc"]["status"] == "unmet"
    assert it["power_cond"]["status"] != "met"


# ---- 식기세척기 호스 ----
def test_dishwasher_hose_never_passes_by_straight_distance():
    pins = [pin("power", conn_checked=True), pin("water", xz=(1.1, 1.0)), pin("drain", xz=(1.1, 1.0))]
    it = items(U.judge(DW, AT, pins))
    assert it["hose_water"]["status"] == "site"
    assert it["hose_drain"]["status"] == "site"


def test_dishwasher_hose_route_without_official_length_stays_site():
    pins = [pin("water", route={"length_m": 1.2}), pin("drain", route={"length_m": 1.0})]
    it = items(U.judge(DW, AT, pins))
    assert it["hose_drain"]["status"] == "site"
    assert "공식" in it["hose_drain"]["why"]


def test_dishwasher_existing_vs_work_plans():
    ex = U.judge(DW, AT, [pin("power"), pin("water"), pin("drain")])
    assert ex["plan_kind"] == "existing"
    wk = U.judge(DW, AT, [pin("power"), pin("water", status="candidate"), pin("drain")])
    assert wk["plan_kind"] == "work"
    assert "move_plumbing" in wk["work"]


def test_relocation_candidate_reports_relocate():
    wk = U.judge(DW, AT, [pin("power"), pin("water", status="candidate", from_pin="pin_x"), pin("drain")])
    assert "relocate_plumbing" in wk["work"]


# ---- 한 줄 요약 ----
def test_headline_separates_space_and_utility():
    r = U.judge(DW, AT, [pin("power", conn_checked=True)])
    # 식기세척기는 공식 전원 기준도 모자라서 전원도 '확인 필요'로 남는다
    assert U.headline("fit", r) == "공간 배치 가능 · 전원·급배수 확인 필요"
    r2 = U.judge(WASHER, AT, [])
    assert "급배수 확인 필요" in U.headline("fit", r2)
    assert U.headline("no_fit", r).startswith("공간 배치 어려움")


def test_headline_power_only():
    r = U.judge(AIR, AT, [])
    assert U.headline("fit", r) == "공간 배치 가능 · 전원 확인 필요"


def test_headline_all_confirmed():
    r = U.judge(AIR, AT, [pin("power", conn_checked=True)])
    assert U.headline("fit", r) == "공간 배치 가능 · 연결 조건 확인 완료"


def test_headline_work():
    r = U.judge(AIR, AT, [pin("power", status="candidate")])
    assert U.headline("fit", r) == "공간 배치 가능 · 콘센트 공사 필요"


# ---- 사용자 조건 ----
def test_work_plan_hidden_by_default_when_user_keeps_existing():
    r = U.judge(AIR, AT, [pin("power", status="candidate")])
    assert U.default_hidden(r, {"utility": "existing"}) is True
    assert U.default_hidden(r, {"utility": "consider"}) is False
    assert U.default_hidden(r, {"utility": "unknown"}) is False
    ex = U.judge(AIR, AT, [pin("power")])
    assert U.default_hidden(ex, {"utility": "existing"}) is False


# ---- 공사 종류 구분: 호스 연결·연장 / 급배수관 신설·이설 / 싱크대 이동 / 콘센트 추가 ----
def test_hose_longer_than_official_is_hose_extension_not_plumbing():
    pins = [pin("power"), pin("water", route={"length_m": 2.5}), pin("drain", route={"length_m": 1.0})]
    r = U.judge(DW, AT, pins, hose_limit_mm={"water": 1500, "drain": 1500})
    it = items(r)
    assert it["hose_water"]["status"] == "unmet" and it["hose_drain"]["status"] == "met"
    assert r["work"] == ["hose_extend"]
    assert r["plan_kind"] == "work"
    assert "move_plumbing" not in r["work"] and "relocate_plumbing" not in r["work"]
    assert U.headline("fit", r) == "공간 배치 가능 · 호스 연결·연장 검토 필요"


def test_hose_without_official_length_is_not_called_extension():
    pins = [pin("power"), pin("water", route={"length_m": 9.0}), pin("drain", route={"length_m": 9.0})]
    r = U.judge(DW, AT, pins)
    assert "hose_extend" not in r["work"]


def test_work_kinds_have_distinct_labels():
    keys = ("hose_extend", "move_plumbing", "relocate_plumbing", "move_sink", "add_outlet", "relocate_outlet")
    labels = [U.WORK_KO[k] for k in keys]
    assert len(set(labels)) == len(keys)
    assert U.WORK_GROUP["hose_extend"] != U.WORK_GROUP["move_plumbing"] != U.WORK_GROUP["add_outlet"]


def test_mixed_work_headline_names_each_group():
    pins = [pin("power", status="candidate"), pin("water", status="candidate"), pin("drain")]
    r = U.judge(DW, AT, pins)
    assert U.headline("fit", r) == "공간 배치 가능 · 콘센트·급배수 공사 필요"


# ---- 놓을 때 바로 띄우는 경고 (warn_lines): 근처에 표시한 설비가 없으면 알린다. 없다고 단정하지 않는다 ----
SINK = {"sku": "decor:cab_sink", "category": "sink", "name": "싱크대"}
TUB = {"sku": "obj", "category": "bathtub", "name": "욕조"}


def test_sink_and_bathtub_need_water_and_drain_but_are_not_complete():
    for p in (SINK, TUB):
        n = U.needs_for(p)
        assert n["needs"] == ["water", "drain"]
        assert n["complete"] is False  # 공식 연결 조건 자료가 없어 비율을 만들지 않는다


def test_warn_when_no_outlet_marked_near():
    lines = U.warn_lines(FRIDGE, AT, [])
    assert lines == ["근처에 표시된 콘센트가 없어요. 영역·설비 창에서 찍어 두거나 현장에서 확인해 주세요"]


def test_no_warn_when_outlet_marked_near_even_if_only_estimated():
    assert U.warn_lines(FRIDGE, AT, [pin("power")]) == []
    assert U.warn_lines(FRIDGE, AT, [pin("power", "estimated")]) == []


def test_far_outlet_still_warns():
    assert U.warn_lines(FRIDGE, AT, [pin("power", xz=(5.0, 5.0))]) != []


def test_water_things_warn_per_missing_kind():
    assert U.warn_lines(SINK, AT, []) == ["근처에 표시된 급수·배수가 없어요. 영역·설비 창에서 찍어 두거나 현장에서 확인해 주세요"]
    assert U.warn_lines(SINK, AT, [pin("water")]) == ["근처에 표시된 배수가 없어요. 영역·설비 창에서 찍어 두거나 현장에서 확인해 주세요"]
    assert U.warn_lines(DW, AT, [pin("water"), pin("drain")]) == [
        "근처에 표시된 콘센트가 없어요. 영역·설비 창에서 찍어 두거나 현장에서 확인해 주세요"]


def test_candidate_only_means_work_not_existing():
    assert U.warn_lines(FRIDGE, AT, [pin("power", "candidate")]) == ["근처 콘센트는 신설·이설 후보뿐이라 공사가 필요해요"]


# ---- 설치 불가로 보는 설비 (missing): 근처에 표시한 핀이 아예 없는 것만. 신설·이설 후보는 공사 필요라 빼지 않는다 ----
def test_missing_lists_unmarked_needs_only():
    assert U.missing(DW, AT, []) == ["콘센트", "급수", "배수"]
    assert U.missing(DW, AT, [pin("power"), pin("water", "estimated")]) == ["배수"]
    assert U.missing(DW, AT, [pin("power"), pin("water"), pin("drain", "candidate")]) == []
    assert U.missing(FRIDGE, AT, [pin("power", xz=(5.0, 5.0))]) == ["콘센트"]
