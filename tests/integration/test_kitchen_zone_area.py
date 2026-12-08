"""주방 영역(바닥 사각형)이 실제 계산에 쓰인다 (주방 설계 개선 10절).

- 영역은 방 안에만 그릴 수 있다. 방 밖·잘못된 좌표는 서버가 거절한다 (화면 검사만 믿지 않는다).
- 영역에 닿은 실제 벽만 쓴다. 영역 테두리를 벽으로 보지 않는다.
- 영역이 벽의 일부만 덮으면 그 구간에만 장을 놓는다.
- 장·가전의 전체 바닥 범위(중심점이 아니라)가 영역 안에 있어야 한다. 밖으로 나가는 안은 까닭과 함께 뺀다.
- 영역은 통로까지 포함한 설계 범위다. 영역 전체를 장으로 채우지 않는다.
"""
import copy
import importlib.util
import math
from collections import Counter
from pathlib import Path

import pytest
from api import main
from core.service import Service
from fastapi.testclient import TestClient

_spec = importlib.util.spec_from_file_location("spaces_builtin", Path(__file__).with_name("test_spaces_builtin.py"))
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
SPACES = _mod.SPACES

FRIDGE, DW, COOK = "G646MEE021", "DUB61TBE", "BEI3HRBLE"
TOL = 0.02  # 계산 오차 (설치 공차 아님)


@pytest.fixture
def env(tmp_path):
    svc = Service(storage=tmp_path / "st")
    main.app.dependency_overrides[main.get_service] = lambda: svc
    c = TestClient(main.app)

    def home(name):
        return svc.create_project_from_plan(b"\x89PNG\r\n\x1a\n", f"{name}.png", name=name, reader=lambda *a, plan=SPACES[name]: plan)["project_id"]
    yield c, home
    main.app.dependency_overrides.clear()


def zone(c, pid, poly):
    return c.post(f"/api/projects/{pid}/zones", json={"purpose": "kitchen", "polygon_m": poly})


def plans(c, pid, wall, skus):
    r = c.post(f"/api/projects/{pid}/assembly/plans", json={"scope": "kitchen", "wall_id": wall, "skus": skus})
    assert r.status_code == 200, r.text
    return r.json()


def preview(c, pid, cand):
    r = c.post(f"/api/projects/{pid}/assembly/candidates/preview", json={"spec": cand["spec"], "apps": cand["apps"]})
    assert r.status_code == 200, r.text
    return r.json()


def corners(p):
    """배치 바닥 사각형 네 모서리. yaw = 장 앞쪽(벽 안쪽) 방향이라 깊이는 (cos, sin), 폭은 그에 수직."""
    (cx, cz), (w, _h, d), yaw = p["center_xz"], p["size_m"], p.get("yaw_rad") or 0.0
    vx, vz = math.cos(yaw), math.sin(yaw)
    ux, uz = -math.sin(yaw), math.cos(yaw)
    return [(cx + a * w / 2 * ux + b * d / 2 * vx, cz + a * w / 2 * uz + b * d / 2 * vz) for a in (-1, 1) for b in (-1, 1)]


def inside(pt, box):
    x0, z0, x1, z1 = box
    return x0 - TOL <= pt[0] <= x1 + TOL and z0 - TOL <= pt[1] <= z1 + TOL


def designed(p):
    return bool(p.get("cab") or p.get("in_cab") or p.get("sku") in (FRIDGE, DW, COOK))


def test_zone_outside_the_room_is_refused(env):
    c, home = env
    pid = home("mid")  # 3.8 × 3.0
    r = zone(c, pid, [[-1.0, 0.0], [2.0, 0.0], [2.0, 2.0], [-1.0, 2.0]])
    assert r.status_code == 422, r.text
    assert "방" in r.json()["detail"]
    ok = zone(c, pid, [[0.0, 0.0], [2.0, 0.0], [2.0, 2.0], [0.0, 2.0]])
    assert ok.status_code == 201, ok.text
    zid = ok.json()["zone_id"]
    moved = c.patch(f"/api/projects/{pid}/zones/{zid}", json={"polygon_m": [[3.0, 0.0], [5.0, 0.0], [5.0, 2.0], [3.0, 2.0]]})
    assert moved.status_code == 422, moved.text
    # 거절한 값은 저장하지 않는다
    assert c.get(f"/api/projects/{pid}/zones").json()[0]["polygon_m"][1] == [2.0, 0.0]


def test_zone_with_no_area_is_refused(env):
    c, home = env
    pid = home("mid")
    flat = zone(c, pid, [[0.5, 0.0], [2.0, 0.0], [2.0, 0.0], [0.5, 0.0]])  # 넓이 0
    assert flat.status_code == 422, flat.text


def test_area_on_part_of_a_wall_keeps_every_cabinet_inside(env):
    c, home = env
    pid = home("wide")  # 6.0 × 4.5
    box = (2.0, 0.0, 6.0, 3.0)  # 실제 장과 사용 공간이 함께 들어가는 부분 구간: 아래 벽 4 m + 오른쪽 벽 3 m
    assert zone(c, pid, [[box[0], box[1]], [box[2], box[1]], [box[2], box[3]], [box[0], box[3]]]).status_code == 201
    r = plans(c, pid, "w1", [FRIDGE, DW, COOK])
    assert r["walls_from"] == "zone"
    shown = r["candidates"] + r["partial"]
    assert shown, r
    for cand in shown:
        ss = preview(c, pid, cand)["scene_state"]
        assert Counter(p["sku"] for p in ss["placements"] if not p.get("cab") and p["sku"] in (FRIDGE,DW,COOK)) == Counter([FRIDGE,DW,COOK])
        for p in ss["placements"]:
            if not designed(p):
                continue
            bad = [pt for pt in corners(p) if not inside(pt, box)]
            assert not bad, (cand["layout"], p.get("sku"), p["center_xz"], bad)


def test_area_on_second_wall_segment_stays_inside_after_refit(env, monkeypatch):
    plan = _mod.rect(6000, 4500, [])
    first = plan.walls[0]
    plan.walls = [first.model_copy(update={"x2": 2000}), first.model_copy(update={"x1": 2000}), *plan.walls[1:]]
    monkeypatch.setitem(SPACES, "split_wide", plan)
    c, home = env
    pid = home("split_wide")
    original_room = c.get(f"/api/projects/{pid}/room").json()
    polygon = [[2.6, 0], [6, 0], [6, 2.4], [2.6, 2.4]]
    zid = zone(c, pid, polygon).json()["zone_id"]
    result = plans(c, pid, "w2", [FRIDGE, DW, COOK])
    shown = result["candidates"] + result["partial"]
    assert shown, result
    candidate = next(cand for cand in shown if any(w["wall_id"] == "w1" for w in cand["walls"]))
    assert all(w["wall_id"] != "w2" for cand in shown for w in cand["walls"])
    for placement in preview(c, pid, candidate)["scene_state"]["placements"]:
        if designed(placement):
            assert all(inside(pt, (2.6, 0, 6, 2.4)) for pt in corners(placement))
    apply(c, pid, candidate)
    svc = main.app.dependency_overrides[main.get_service]()
    state = svc.get_project(pid)["scene_state"]
    assert next(run for run in state["cab_runs"] if run["wall_id"] == "w1")["wall_ids"] == ["w1", "w2"]
    assert c.get(f"/api/projects/{pid}/room").json() == original_room

    shrunk = [[3.2, 0], [6, 0], [6, 2.4], [3.2, 2.4]]
    changed = c.patch(f"/api/projects/{pid}/zones/{zid}", json={"polygon_m": shrunk})
    assert changed.status_code == 200, changed.text
    before = copy.deepcopy(svc.get_project(pid)["scene_state"])
    response = c.post(f"/api/projects/{pid}/assembly/refit/preview")
    assert response.status_code == 200, response.text
    refit = response.json()
    kept = [item for item in refit["kept"] if item["wall_id"] == "w1"]
    if kept:
        assert all(item["reason"] and item.get("issues") for item in kept)
        old_ids = {p["placement_id"] for p in before["placements"] if ((p.get("cab") or {}).get("run") or {}).get("id") == kept[0]["run_id"]}
        def geometry(p):
            # 다른 벽을 다시 놓으면 동적 설치 판정은 갱신된다. 유지한 벽의 모델·몸체·위치·마감은 그대로다.
            return {**{k:p.get(k) for k in ("placement_id","sku","center_xz","yaw_rad","size_m","base_m","in_cab")},
                    "cab":{k:(p.get("cab") or {}).get(k) for k in ("kind","mode","outer_mm","parts","finish","base_mm","preset")}}
        assert [geometry(p) for p in refit["scene_state"]["placements"] if p["placement_id"] in old_ids or p.get("in_cab") in old_ids] == [
            geometry(p) for p in before["placements"] if p["placement_id"] in old_ids or p.get("in_cab") in old_ids]
    else:
        for placement in refit["scene_state"]["placements"]:
            if designed(placement):
                assert all(inside(pt, (3.2, 0, 6, 2.4)) for pt in corners(placement))
    assert svc.get_project(pid)["scene_state"] == before


def test_area_does_not_fill_the_whole_floor(env):
    c, home = env
    pid = home("wide")
    assert zone(c, pid, [[0, 0], [6, 0], [6, 4.5], [0, 4.5]]).status_code == 201  # 방 전체를 주방으로 그려도
    r = plans(c, pid, "w1", [FRIDGE, DW, COOK])
    assert r["candidates"]
    for cand in r["candidates"]:
        ss = preview(c, pid, cand)["scene_state"]
        used = sum(p["size_m"][0] * p["size_m"][2] for p in ss["placements"] if p.get("cab"))
        assert used < 0.5 * 6 * 4.5, (cand["layout"], used)  # 통로를 남긴다


def test_layout_leaving_the_area_is_excluded_with_a_reason(env):
    c, home = env
    pid = home("wide")
    # 아래 벽을 따라 얇은 띠 (깊이 0.75 m): 벽 쪽 장은 들어가지만 다른 벽 줄·아일랜드는 영역 밖
    box = (0.0, 0.0, 6.0, 0.75)
    assert zone(c, pid, [[0, 0], [6, 0], [6, 0.75], [0, 0.75]]).status_code == 201
    r = plans(c, pid, "w1", [FRIDGE, DW, COOK])
    assert r["candidates"] == [] and r["partial"] == []  # 몸체만 들어가도 앞 사용 공간이 없으면 적용할 부분안을 만들지 않는다
    for cand in r["candidates"] + r["partial"]:
        assert {w["wall_id"] for w in cand["walls"]} == {"w1"}, cand["layout"]
        assert not cand.get("island"), cand["layout"]
        for p in preview(c, pid, cand)["scene_state"]["placements"]:
            if designed(p):
                assert all(inside(pt, box) for pt in corners(p)), (cand["layout"], p.get("sku"))
    whys = " ".join(x["why"] for x in r["excluded"])
    assert "주방 영역" in whys, r["excluded"]


def apply(c, pid, cand):
    r = c.post(f"/api/projects/{pid}/assembly/candidates/apply", json={"spec": cand["spec"], "apps": cand["apps"]})
    assert r.status_code == 200, r.text
    return r.json()


def test_refit_follows_the_zone_as_it_is_now(env):
    """영역을 고친 뒤 '새 규칙으로 다시 맞추기'는 저장할 때의 영역이 아니라 지금 영역으로 채운다."""
    c, home = env
    pid = home("wide")
    zid = zone(c, pid, [[0, 0], [6, 0], [6, 1.8], [0, 1.8]]).json()["zone_id"]  # 아래 벽 한 줄과 필수 사용 공간
    r = plans(c, pid, "w1", [FRIDGE, DW, COOK])
    apply(c, pid, (r["candidates"] + r["partial"])[0])  # 이 집에서는 장이 벽 오른쪽 끝(6 m)까지 간다
    box = (0.0, 0.0, 4.6, 1.8)  # 오른쪽 끝을 잘라 장이 옮겨져야 한다
    assert c.patch(f"/api/projects/{pid}/zones/{zid}", json={"polygon_m": [[0, 0], [4.6, 0], [4.6, 1.8], [0, 1.8]]}).status_code == 200
    out = c.post(f"/api/projects/{pid}/assembly/refit/preview").json()
    kept = {k["wall_id"]: k["reason"] for k in out["kept"]}
    if "w1" in kept:  # 새 영역에 다 안 들어가면 그대로 두고 영역 때문이라고 알려 준다
        assert kept["w1"] and any(item.get("issues") for item in out["kept"] if item["wall_id"] == "w1"), kept
        return
    assert any("자리" in w for ch in out["changed"] for w in ch["what"]), out["changed"]  # 자리를 옮긴 것도 바뀐 것으로 알려 준다
    for p in out["scene_state"]["placements"]:
        if designed(p):
            bad = [pt for pt in corners(p) if not inside(pt, box)]
            assert not bad, (p.get("sku"), p["center_xz"], bad)


def test_partial_area_cannot_drop_a_selected_model_to_become_applicable(env):
    c,home = env
    pid = home("wide")
    assert zone(c,pid,[[2.6,0],[6,0],[6,2.4],[2.6,2.4]]).status_code == 201
    out = plans(c,pid,"w1",[FRIDGE,DW,COOK])
    assert out["candidates"] == [] and out["partial"] == []
    assert out["excluded"]
    assert not c.get(f"/api/projects/{pid}").json()["scene_state"]["placements"]


def _wall_area_design(c,home,monkeypatch):
    monkeypatch.setitem(SPACES,"refit_open_wall",_mod.rect(6000,4500,[]))
    pid = home("refit_open_wall")
    zid = zone(c,pid,[[0,0],[6,0],[6,1.8],[0,1.8]]).json()["zone_id"]
    candidates = plans(c,pid,"w1",[FRIDGE,DW,COOK])["candidates"]
    cand = next(cand for cand in candidates if cand["layout"] == "straight")
    apply(c,pid,cand)
    return pid,zid,main.app.dependency_overrides[main.get_service]()


def test_refit_updates_only_selected_zone_ceiling_polygon_and_keeps_other_furniture(env,monkeypatch):
    c,home = env
    pid,zid,svc = _wall_area_design(c,home,monkeypatch)
    # 영역 밖의 별도 가구는 이번 설계의 소유 부재가 아니다.
    svc.add_cabinet(pid,"base",center_xz=[5,4],yaw_rad=0)
    assert zone(c,pid,[[4,3],[6,3],[6,4.5],[4,4.5]]).status_code == 201
    other = [p for p in svc.get_project(pid)["scene_state"]["placements"] if p.get("cab") and not p["cab"].get("run")]
    latest = [[0,0],[6,0],[6,2.0],[0,2.0]]
    assert c.patch(f"/api/projects/{pid}/zones/{zid}",json={"polygon_m":latest}).status_code == 200
    before = copy.deepcopy(svc.get_project(pid)["scene_state"])
    response = c.post(f"/api/projects/{pid}/assembly/refit/preview")
    assert response.status_code == 200,response.text
    out = response.json()
    assert not out["kept"],out
    assert out["scene_state"]["kitchen_assembly"]["zone_id"] == zid
    assert out["scene_state"]["kitchen_assembly"]["zone_polygon_m"] == latest
    assert [p for p in out["scene_state"]["placements"] if p["placement_id"] in {x["placement_id"] for x in other}] == other
    assert svc.get_project(pid)["scene_state"] == before
    saved = c.post(f"/api/projects/{pid}/assembly/refit/apply")
    assert saved.status_code == 200,saved.text
    assert saved.json()["scene_state"]["kitchen_assembly"]["zone_polygon_m"] == latest
    assert svc.get_project(pid)["scene_state"]["kitchen_assembly"]["zone_polygon_m"] == latest
    assert Counter(p["sku"] for p in saved.json()["scene_state"]["placements"] if not p.get("cab") and p["sku"] in (FRIDGE,DW,COOK)) == Counter([FRIDGE,DW,COOK])


def test_refit_revalidates_current_installation_conditions_without_changing_selected_models(env,monkeypatch):
    c,home = env
    pid,zid,svc = _wall_area_design(c,home,monkeypatch)
    update = c.patch(f"/api/projects/{pid}/assembly/context",json={"site_checks":{
        "cooktop_power":{"state":"bad","origin":"measured","source":"현장 전원 미확보"}}})
    assert update.status_code == 200,update.text
    before = copy.deepcopy(svc.get_project(pid)["scene_state"])
    response = c.post(f"/api/projects/{pid}/assembly/refit/preview")
    assert response.status_code == 200,response.text
    out = response.json()
    assert out["kept"] and not out["changed"],out
    assert any(any(i["code"] == "installation_blocked" for i in item["issues"]) for item in out["kept"])
    assert out["scene_state"]["placements"] == before["placements"]
    assert svc.get_project(pid)["scene_state"] == before


def test_refit_rejects_body_fitting_area_when_required_front_space_leaves_it(env,monkeypatch):
    c,home = env
    pid,zid,svc = _wall_area_design(c,home,monkeypatch)
    latest = [[0,0],[6,0],[6,.75],[0,.75]]
    assert c.patch(f"/api/projects/{pid}/zones/{zid}",json={"polygon_m":latest}).status_code == 200
    before = copy.deepcopy(svc.get_project(pid)["scene_state"])
    response = c.post(f"/api/projects/{pid}/assembly/refit/preview")
    assert response.status_code == 200,response.text
    out = response.json()
    assert out["kept"] and not out["changed"],out
    assert all(any(i["code"] == "out_of_area" for i in item["issues"]) for item in out["kept"])
    assert out["scene_state"]["placements"] == before["placements"]
    assert svc.get_project(pid)["scene_state"] == before


def test_refit_rejects_authoritative_cabinet_no_fit_even_without_layout_issue(env,monkeypatch):
    """공식 매입/문 여유 판정이 report.fit에만 있어도 refit의 승인 경로가 될 수 없다."""
    c,home = env
    pid,zid,svc = _wall_area_design(c,home,monkeypatch)
    before = copy.deepcopy(svc.get_project(pid)["scene_state"])
    original_fill = svc._asm_fill
    def fill_with_authoritative_failure(*args,**kwargs):
        out = original_fill(*args,**kwargs)
        assert out["ok"] and not any(i.get("level") == "no" for i in out["run"]["issues"])
        # 계약시험용 권위 판정: 실제 치수/제품 카탈로그를 위조하지 않고 report 경계를 검증한다.
        out["run"]["fit"] = [{"id":"official_fit_test","label":"선택 가전장","verdict":"no_fit",
                              "summary":"공식 설치 자료의 매입부·문 여유 조건 미충족 (계약시험)","rule_id":"contract_fixture"}]
        return out
    monkeypatch.setattr(svc,"_asm_fill",fill_with_authoritative_failure)
    response = c.post(f"/api/projects/{pid}/assembly/refit/preview")
    assert response.status_code == 200,response.text
    out = response.json()
    assert out["kept"] and not out["changed"],out
    assert any(any(i["code"] == "cabinet_fit" and i["level"] == "no" for i in item["issues"]) for item in out["kept"])
    assert out["scene_state"]["placements"] == before["placements"]
    assert svc.get_project(pid)["scene_state"] == before


def test_renaming_a_kitchen_zone_does_not_recheck_its_shape(env):
    """이름만 바꾸는 요청은 모양을 다시 검사하지 않는다 (예전에 저장한 영역도 이름은 바꿀 수 있다)."""
    c, home = env
    pid = home("mid")
    zid = zone(c, pid, [[0.0, 0.0], [2.0, 0.0], [2.0, 2.0], [0.0, 2.0]]).json()["zone_id"]
    svc = main.app.dependency_overrides[main.get_service]()
    z = dict(svc.get_zone(pid, zid)); z["polygon_m"] = [[-1.0, 0.0], [2.0, 0.0], [2.0, 2.0], [-1.0, 2.0]]  # 예전 규칙으로 저장된 방 밖 영역
    svc.db.put("zone", zid, z, parent=pid)
    assert c.patch(f"/api/projects/{pid}/zones/{zid}", json={"name": "우리 주방"}).status_code == 200
    assert c.patch(f"/api/projects/{pid}/zones/{zid}", json={"polygon_m": z["polygon_m"]}).status_code == 422
