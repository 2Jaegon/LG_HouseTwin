"""빌트인 설계안 API: 벽 하나 자동 채움(미리보기·확정) → 연속 상판·걸레받이 → 가전 교체 재조정 (docs/builtin-layout/PLAN.md)."""
import math

import pytest
from api import main
from core.service import Service
from fastapi.testclient import TestClient

REAL = main.config.ROOT / "data" / "samples" / "ugscan_2026-11-18.usdz"


@pytest.fixture
def svc(tmp_path):
    return Service(storage=tmp_path / "st")


@pytest.fixture
def c(svc):
    main.app.dependency_overrides[main.get_service] = lambda: svc
    yield TestClient(main.app)
    main.app.dependency_overrides.clear()


@pytest.fixture
def pid(c):
    with open(REAL, "rb") as f:
        pid = c.post("/api/projects", files={"file": ("home.usdz", f)}, data={"scanned_by": "customer"}).json()["project_id"]
    c.put(f"/api/projects/{pid}/objects/hidden", json={"hidden": True})
    return pid


def walls_by_length(c, pid):
    room = c.get(f"/api/projects/{pid}/room").json()
    return sorted(room["walls"], key=lambda w: -math.dist(w["start"], w["end"]))


def fill_ok(c, pid, path="/assembly/autofill/preview", **body):
    """긴 벽부터 자동 채움이 되는 벽을 찾는다 (스캔 집마다 문·창 자리가 달라서)."""
    for w in walls_by_length(c, pid):
        r = c.post(f"/api/projects/{pid}{path}", json={"wall_id": w["wall_id"], **body})
        assert r.status_code == 200, r.text
        out = r.json()
        res = out.get("assembly_result", out)
        if res["ok"]:
            return w, out
    pytest.skip("이 스캔에는 일자형 자동 채움이 되는 벽이 없어요")


def pls(c, pid):
    return c.get(f"/api/projects/{pid}").json()["scene_state"]["placements"]


def test_old_project_has_no_assembly(c, pid):
    assert c.get(f"/api/projects/{pid}/assembly").json() == {"assembly": None}


def test_preview_fills_wall_and_saves_nothing(c, pid):
    before = pls(c, pid)
    w, pv = fill_ok(c, pid)
    assert pv["preview"] is True
    assert pls(c, pid) == before
    asm = pv["assembly"]
    assert asm["schema_version"] == 1 and asm["layout"] == "straight"
    ar = asm["runs"][0]
    assert ar["wall_id"] == w["wall_id"]
    assert ar["apps"]["fridges"][0]["recommended"] is True  # 기본 가전은 카탈로그 후보, 추천 제품으로 표시
    base = sorted((m for m in pv["plan"]["modules"] if m["tier"] == "base"), key=lambda m: m["s0"])
    for a, b in zip(base, base[1:]):
        assert b["s0"] == pytest.approx(a["s0"] + a["w"], abs=0.5)
    cts = ar["finishes"]["countertops"]
    assert cts and all(ct["box"]["size_m"][0] > 0.5 for ct in cts)
    # 세트 장마다 따로 그리던 상판은 숨기고 연속 상판으로 그린다
    cabs = [x for x in pv["scene_state"]["placements"] if (x.get("cab") or {}).get("asm")]
    assert cabs and all(x["cab"]["asm"]["counter"] for x in cabs)
    assert pv["run"]["modules"]


def test_confirm_saves_assembly_and_cabinets(c, pid):
    fill_ok(c, pid, path="/assembly/autofill")
    ss = c.get(f"/api/projects/{pid}").json()["scene_state"]
    asm = ss["kitchen_assembly"]
    rid = asm["runs"][0]["run_id"]
    assert any(r["run_id"] == rid for r in ss["cab_runs"])
    ids = {x["placement_id"] for x in ss["placements"]}
    assert all(cab["placement_id"] in ids for cab in asm["runs"][0]["cabinets"])
    assert c.get(f"/api/projects/{pid}/assembly").json()["assembly"]["assembly_id"] == asm["assembly_id"]
    # 만든 그대로 세트에서도 겹치지 않는다 (가전 장 측면 마감판만큼 외경이 커지는 것까지 계산에 넣었는지)
    rep = c.get(f"/api/projects/{pid}/runs/{rid}").json()
    bad = [i for i in rep["issues"] if i["code"] in ("row_overlap", "overlap", "past_wall", "blocks_door", "blocks_window",
                                                      "overlaps_placement", "front_line")]
    assert not bad, bad
    plan = {cb["placement_id"]: cb["w"] for cb in asm["runs"][0]["cabinets"]}
    for m in rep["modules"]:
        assert m["s1"] - m["s0"] == pytest.approx(plan[m["id"]], abs=0.5)


def test_editing_run_rebuilds_countertop(c, pid):
    w, _ = fill_ok(c, pid, path="/assembly/autofill")
    ss = c.get(f"/api/projects/{pid}").json()["scene_state"]
    ar = ss["kitchen_assembly"]["runs"][0]
    run = next(r for r in ss["cab_runs"] if r["run_id"] == ar["run_id"])
    store = [cb for cb in ar["cabinets"] if cb["type"] in ("storage", "prep") and cb["tier"] == "base"]
    if not store:
        pytest.skip("수납장이 없는 배치")
    gone = store[0]["placement_id"]
    rows = {t: [{"id": r["id"], "s_mm": r["s_mm"], "fill": r.get("fill", True)} for r in run["rows"][t] if r["id"] != gone]
            for t in ("base", "wall")}
    r = c.post(f"/api/projects/{pid}/runs", json={"run_id": run["run_id"], "wall_id": w["wall_id"], "absolute": True, "rows": rows})
    assert r.status_code == 200, r.text
    ar2 = c.get(f"/api/projects/{pid}/assembly").json()["assembly"]["runs"][0]
    assert gone not in {cb["placement_id"] for cb in ar2["cabinets"]}
    before = sum(ct["s1"] - ct["s0"] for ct in ar["finishes"]["countertops"])
    after = sum(ct["s1"] - ct["s0"] for ct in ar2["finishes"]["countertops"])
    assert after == pytest.approx(before - store[0]["w"], abs=1)  # 빠진 장만큼 상판이 끊긴다


def test_swap_smaller_fridge_readjusts_neighbours(c, pid):
    apps = {"fridges": [{"sku": "G646GBB031"}], "dishwasher": {"sku": "DUE6BGE"}, "cooktop": None}
    fill_ok(c, pid, path="/assembly/autofill", apps=apps, tall_side="l")
    ar = c.get(f"/api/projects/{pid}/assembly").json()["assembly"]["runs"][0]
    fr = next(cb for cb in ar["cabinets"] if cb["module_id"] == "fridge1")
    body = {"run_id": ar["run_id"], "slot_id": "slot_fridge1", "sku": "Z386GBB281"}
    pv = c.post(f"/api/projects/{pid}/assembly/swap/preview", json=body).json()
    assert pv["ok"], pv
    new = next(m for m in pv["plan"]["modules"] if m["key"] == "fridge1")
    assert new["w"] < fr["w"]  # 새 모델 공식 기준 폭으로
    assert "fridge1" in pv["changed"]

    def order(keys):
        return [k for k in keys if not k.startswith(("st", "fl", "up"))]
    assert order(m["key"] for m in sorted(pv["plan"]["modules"], key=lambda m: (m["tier"], m["s0"]))) == \
        order(cb["module_id"] for cb in sorted(ar["cabinets"], key=lambda m: (m["tier"], m["s0"])))  # 조합 순서는 그대로
    assert c.get(f"/api/projects/{pid}/assembly").json()["assembly"]["runs"][0]["apps"]["fridges"][0]["sku"] == "G646GBB031"
    done = c.post(f"/api/projects/{pid}/assembly/swap", json=body)
    assert done.status_code == 200, done.text
    ar2 = c.get(f"/api/projects/{pid}/assembly").json()["assembly"]["runs"][0]
    assert ar2["apps"]["fridges"][0]["sku"] == "Z386GBB281"
    app = [x for x in pls(c, pid) if x.get("sku") == "Z386GBB281"]
    assert len(app) == 1 and app[0].get("in_cab")
    assert not [x for x in pls(c, pid) if x.get("sku") == "G646GBB031"]  # 장과 같이 만든 예전 냉장고는 빠진다


def test_fridge_you_placed_goes_in_and_returns_to_its_spot_when_swapped(c, pid):
    """직접 놓은 냉장고와 같은 모델로 채우면 하나 더 만들지 않고 그 냉장고를 장에 넣는다.
    그 자리 모델을 바꾸면 원래 냉장고는 처음 놓았던 자리로 돌아간다 (새 냉장고와 같은 자리에 겹쳐 남지 않게)."""
    r = c.post(f"/api/projects/{pid}/auto-place", json={"sku": "G646GBB031"})
    assert r.status_code == 200, r.text
    mine = next(x for x in pls(c, pid) if x["sku"] == "G646GBB031")
    apps = {"fridges": [{"sku": "G646GBB031"}], "dishwasher": {"sku": "DUE6BGE"}, "cooktop": None}
    fill_ok(c, pid, path="/assembly/autofill", apps=apps, tall_side="l")
    fr = [x for x in pls(c, pid) if x["sku"] == "G646GBB031"]
    assert [x["placement_id"] for x in fr] == [mine["placement_id"]] and fr[0]["in_cab"]
    ar = c.get(f"/api/projects/{pid}/assembly").json()["assembly"]["runs"][0]
    r = c.post(f"/api/projects/{pid}/assembly/swap", json={"run_id": ar["run_id"], "slot_id": "slot_fridge1", "sku": "Z386GBB281"})
    assert r.status_code == 200, r.text
    old = next(x for x in pls(c, pid) if x["sku"] == "G646GBB031")
    assert not old.get("in_cab")
    assert old["center_xz"] == mine["center_xz"] and old["yaw_rad"] == mine["yaw_rad"]


def test_swap_rejects_wrong_category(c, pid):
    fill_ok(c, pid, path="/assembly/autofill")
    ar = c.get(f"/api/projects/{pid}/assembly").json()["assembly"]["runs"][0]
    r = c.post(f"/api/projects/{pid}/assembly/swap/preview",
               json={"run_id": ar["run_id"], "slot_id": "slot_fridge1", "sku": "DUE6BGE"})
    assert r.status_code == 422  # 이 앱의 잘못된 요청(Invalid)은 422


def test_failed_fill_changes_nothing(c, pid):
    before = pls(c, pid)
    for w in walls_by_length(c, pid)[::-1]:
        out = c.post(f"/api/projects/{pid}/assembly/autofill", json={"wall_id": w["wall_id"]}).json()
        if out.get("ok") is False:
            assert out["plan"]["issues"]
            assert pls(c, pid) == before
            return
        break


APPS3 = {"fridges": [{"sku": "G646MEE021"}], "dishwasher": {"sku": "DUB61TBE"}, "cooktop": {"sku": "BEI3HRBLE"}}


def _hosted(ss, kind):
    pl = {x["placement_id"]: x for x in ss["placements"]}
    cab = next(x for x in ss["placements"] if (x.get("cab") or {}).get("kind") == kind)
    app = next(x for x in ss["placements"] if x.get("in_cab") == cab["placement_id"])
    return pl[cab["placement_id"]], app


def test_cooktop_glass_sits_on_counter_not_buried(c, svc, pid):
    """인덕션 모델 원점 = 조리대 윗면. 상판 아랫면(880)에 두면 상판 속에 통째로 묻힌다 (사용자 제보 ③)."""
    fill_ok(c, pid, path="/assembly/autofill", apps=APPS3)
    ss = c.get(f"/api/projects/{pid}").json()["scene_state"]
    cab, app = _hosted(ss, "cooktop_base")
    top = cab["base_m"] + cab["cab"]["outer_mm"]["h"] / 1000
    assert app["sku"] == "BEI3HRBLE" and app["base_m"] == pytest.approx(top)
    # 예전에 저장된 집(상판 아랫면 높이로 저장)도 읽을 때 조리대 윗면으로 바로잡는다
    p = svc.db.get("project", pid)
    next(x for x in p["scene_state"]["placements"] if x["placement_id"] == app["placement_id"])["base_m"] = round(top - 0.03, 3)
    svc.db.put("project", pid, p)
    ss = c.get(f"/api/projects/{pid}").json()["scene_state"]
    assert _hosted(ss, "cooktop_base")[1]["base_m"] == pytest.approx(top)


def test_dishwasher_fills_under_counter_with_official_leg_lift(c, pid):
    """식기세척기 장이 하부장보다 60 mm 낮아 상판 아래가 비던 것 (사용자 제보 ⑤): DUB61TBE 공식 815~880·다리 최대 60."""
    fill_ok(c, pid, path="/assembly/autofill", apps=APPS3)
    ss = c.get(f"/api/projects/{pid}").json()["scene_state"]
    cab, app = _hosted(ss, "dishwasher")
    sink = next(x for x in ss["placements"] if (x.get("cab") or {}).get("kind") == "sink")
    assert cab["cab"]["outer_mm"]["h"] == sink["cab"]["outer_mm"]["h"] == 910
    assert app["size_m"][1] == pytest.approx(0.815)  # 제품 높이는 그대로 (늘리지 않는다)
    assert app["base_m"] == pytest.approx(0.06) and app["leg_lift_mm"] == 60
    under = (910 - cab["cab"]["parts"]["counter"]) - (60 + 815)
    assert under == 5  # 상판 아래 틈 = 공식 권장 공간 820 − 제품 815
    assert cab["cab_check"]["verdict"] != "no_fit"
    asm = ss["kitchen_assembly"]["runs"][0]["finishes"]["countertops"]
    assert not any("낮아요" in n for ct in asm for n in ct.get("notes", []))
