"""우리 집 정보(온보딩) · 보유 가전 위치 · 설비 핀 · 설비 판정 (docs/specs/utility-pins.md).

- 온보딩 답은 집마다 scene_state.home.profile에. 공간별로 싱크대 이동 의향과 설비 공사 의향을 따로 저장한다.
- 예전 집(home 없음)도 열기·저장이 되고, 빠진 값은 '아직 모름'.
- 보유 가전은 위치를 모르면 자리를 막지 않고 '위치 미확인'. 위치를 찍은 '유지' 가전은 다른 배치가 겹치지 못한다.
- 설비 핀: 콘센트·급수·배수. 신설·이설 후보는 기존 설비로 승격되지 않는다. 이설 후보를 만들어도 기존 기록은 남는다.
- 설비 판정은 공간 판정과 따로. 가전·핀을 옮기면 다시 계산된다.
"""
import importlib.util
import math
from pathlib import Path

import pytest
from api import main
from core.service import Service
from fastapi.testclient import TestClient

_spec = importlib.util.spec_from_file_location("spaces_builtin", Path(__file__).with_name("test_spaces_builtin.py"))
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
SPACES = _mod.SPACES

FRIDGE, DW, COOK = "G646MEE021", "DUB61TBE", "BEI3ANHLE"


@pytest.fixture
def env(tmp_path):
    svc = Service(storage=tmp_path / "st")
    main.app.dependency_overrides[main.get_service] = lambda: svc
    c = TestClient(main.app)

    def home(name="mid"):
        return svc.create_project_from_plan(b"\x89PNG\r\n\x1a\n", f"{name}.png", name=name, reader=lambda *a, plan=SPACES[name]: plan)["project_id"]
    yield c, home, svc
    main.app.dependency_overrides.clear()


def get_home(c, pid):
    r = c.get(f"/api/projects/{pid}/home")
    assert r.status_code == 200, r.text
    return r.json()


def wall_point(c, pid, wid, t=0.5, inward=0.35):
    """벽 wid 위 t 지점에서 방 안쪽으로 inward m 들어온 점과 벽이 바라보는 방향(yaw)."""
    room = c.get(f"/api/projects/{pid}/room").json()
    w = next(x for x in room["walls"] if x["wall_id"] == wid)
    xs = [v for q in room["walls"] for v in (q["start"][0], q["end"][0])]
    zs = [v for q in room["walls"] for v in (q["start"][1], q["end"][1])]
    mid = ((min(xs) + max(xs)) / 2, (min(zs) + max(zs)) / 2)
    (ax, az), (bx, bz) = w["start"], w["end"]
    px, pz = ax + (bx - ax) * t, az + (bz - az) * t
    L = math.hypot(bx - ax, bz - az)
    nx, nz = -(bz - az) / L, (bx - ax) / L
    if (mid[0] - px) * nx + (mid[1] - pz) * nz < 0:
        nx, nz = -nx, -nz
    return [px + nx * inward, pz + nz * inward], math.atan2(nz, nx)


def place(c, pid, sku, at, yaw):
    r = c.post(f"/api/projects/{pid}/placements", json={"sku": sku, "center_xz": at, "yaw_rad": yaw, "snap": False})
    assert r.status_code == 200, r.text
    return r.json()["placement"]


def pin(c, pid, **body):
    r = c.post(f"/api/projects/{pid}/pins", json=body)
    assert r.status_code == 200, r.text
    return r.json()["pin"]


def check(c, pid):
    r = c.get(f"/api/projects/{pid}/utility-check")
    assert r.status_code == 200, r.text
    return r.json()


def items_of(chk, placement_id):
    it = next(x for x in chk["products"] if x["placement_id"] == placement_id)
    return it, {i["code"]: i for i in it["utility"]["items"]}


# ---- 1. 온보딩: 공간별 공사 의향 ----
def test_new_home_asks_onboarding_and_old_home_defaults_to_unknown(env, tmp_path):
    c, home, svc = env
    pid = home()
    h = get_home(c, pid)
    assert h["pending"] is True
    assert h["profile"]["spaces"]["kitchen"]["sink"] == "unknown"
    # 예전 집: home 자체가 없다
    p = svc.get_project(pid)
    p["scene_state"].pop("home", None)
    svc.db.put("project", pid, p)
    old = get_home(c, pid)
    assert old["pending"] is False
    assert old["profile"]["remodel"] == "unknown"
    assert old["owned"] == [] and old["pins"] == []
    assert c.get(f"/api/projects/{pid}").status_code == 200
    assert check(c, pid)["products"] == []


def test_sink_keep_with_outlet_work_is_saved_per_space(env):
    c, home, _ = env
    pid = home()
    body = {"people": "2인", "owned": [{"category": "refrigerator"}], "planned": [{"category": "dishwasher", "sku": DW}],
            "remodel": "partial",
            "spaces": {"kitchen": {"on": True, "sink": "keep", "utility": "consider"},
                       "living": {"on": True, "utility": "existing"}}}
    r = c.put(f"/api/projects/{pid}/home/profile", json=body)
    assert r.status_code == 200, r.text
    h = get_home(c, pid)
    assert h["pending"] is False
    k = h["profile"]["spaces"]["kitchen"]
    assert (k["sink"], k["utility"]) == ("keep", "consider")       # 싱크대 유지 + 공사 고려를 같이
    assert h["profile"]["spaces"]["living"]["utility"] == "existing"
    assert h["profile"]["spaces"]["veranda"]["on"] is False
    assert [o["category"] for o in h["owned"]] == ["refrigerator"]
    assert h["owned"][0]["place"] is None and h["owned"][0]["keep"] is True  # 위치 모름, 기본은 유지
    # 설계 범위(주방 전체/벽 한 면)를 바꿔도 답은 그대로
    c.post(f"/api/projects/{pid}/assembly/plans", json={"scope": "wall", "wall_id": "w1", "skus": [DW]})
    c.post(f"/api/projects/{pid}/assembly/plans", json={"scope": "kitchen", "wall_id": "w1", "skus": [DW]})
    assert get_home(c, pid)["profile"]["spaces"]["kitchen"] == k


def test_profile_rejects_unknown_values(env):
    c, home, _ = env
    pid = home()
    assert c.put(f"/api/projects/{pid}/home/profile", json={"spaces": {"kitchen": {"on": True, "sink": "maybe"}}}).status_code == 422
    assert c.put(f"/api/projects/{pid}/home/profile", json={"owned": [{"category": "spaceship"}]}).status_code == 422


def test_skip_onboarding_keeps_unknown(env):
    c, home, _ = env
    pid = home()
    assert c.post(f"/api/projects/{pid}/home/skip").status_code == 200
    h = get_home(c, pid)
    assert h["pending"] is False and h["profile"]["spaces"]["kitchen"]["utility"] == "unknown"


# ---- 2. 보유 가전 위치 ----
def _own_fridge(c, pid, keep=True, wid="w1", t=0.5):
    c.put(f"/api/projects/{pid}/home/profile", json={"owned": [{"category": "refrigerator"}]})
    oid = get_home(c, pid)["owned"][0]["id"]
    at, yaw = wall_point(c, pid, wid, t, 0.4)
    r = c.patch(f"/api/projects/{pid}/owned/{oid}", json={"place": {"center_xz": at, "yaw_rad": yaw, "wall_id": wid,
                                                                  "precision": "exact", "source": "user"}, "keep": keep})
    assert r.status_code == 200, r.text
    return r.json()["item"], at, yaw


def test_kept_owned_appliance_blocks_overlap_and_movable_does_not(env):
    c, home, _ = env
    pid = home()
    own, at, yaw = _own_fridge(c, pid, keep=True)
    assert own["dims_known"] is False and own["place"]["center_xz"] == at
    x = place(c, pid, DW, at, yaw)
    assert x["verdict"] == "no_fit"
    assert any(r["code"] == "overlaps_placement" for r in x["reasons"])
    c.delete(f"/api/projects/{pid}/placements/{x['placement_id']}")
    c.patch(f"/api/projects/{pid}/owned/{own['id']}", json={"keep": False})
    y = place(c, pid, DW, at, yaw)
    assert not any(r["code"] == "overlaps_placement" for r in y["reasons"])


def test_owned_place_and_design_place_are_separate_and_survive_reload(env):
    c, home, svc = env
    pid = home()
    own, at, yaw = _own_fridge(c, pid)
    new_at = [at[0] + 0.5, at[1]]
    c.patch(f"/api/projects/{pid}/owned/{own['id']}", json={"plan_place": {"center_xz": new_at, "yaw_rad": yaw}})
    h = get_home(c, pid)
    assert h["owned"][0]["place"]["center_xz"] == at        # 기존 위치는 그대로
    assert h["owned"][0]["plan_place"]["center_xz"] == new_at
    svc2 = Service(storage=svc.root)                          # 새로 열어도 남는다
    assert svc2.get_project(pid)["scene_state"]["home"]["owned"][0]["place"]["center_xz"] == at


def test_approx_owned_position_is_marked_approx(env):
    c, home, _ = env
    pid = home()
    c.put(f"/api/projects/{pid}/home/profile", json={"owned": [{"category": "refrigerator"}]})
    oid = get_home(c, pid)["owned"][0]["id"]
    at, yaw = wall_point(c, pid, "w2")
    r = c.patch(f"/api/projects/{pid}/owned/{oid}", json={"place": {"center_xz": at, "yaw_rad": yaw, "precision": "approx",
                                                                  "approx_label": "냉장고장 왼쪽 칸", "source": "user"}})
    assert r.json()["item"]["place"]["precision"] == "approx"
    assert r.json()["item"]["place"]["approx_label"] == "냉장고장 왼쪽 칸"


def test_unlocated_owned_kitchen_appliance_warns_plans(env):
    c, home, _ = env
    pid = home()
    c.put(f"/api/projects/{pid}/home/profile", json={"owned": [{"category": "refrigerator"}]})
    r = c.post(f"/api/projects/{pid}/assembly/plans", json={"scope": "kitchen", "wall_id": "w1", "skus": [DW]}).json()
    for cand in r["candidates"] + r["partial"]:
        assert any("기존 가전 위치 확인 필요" in n for n in cand["notes"])
    chk = check(c, pid)
    assert chk["owned_unlocated"] and chk["owned_unlocated"][0]["category"] == "refrigerator"


def test_wall_plan_leaves_kept_fridge_spot_empty(env):
    c, home, _ = env
    pid = home()
    own, at, _ = _own_fridge(c, pid)  # 고른 벽 한가운데에 '유지' 냉장고
    r = c.post(f"/api/projects/{pid}/assembly/plans", json={"scope": "wall", "wall_id": "w1", "skus": [DW]}).json()
    cands = r["candidates"] or r["partial"]
    assert cands, r
    res = c.post(f"/api/projects/{pid}/assembly/candidates/apply", json={"spec": cands[0]["spec"], "apps": cands[0]["apps"]})
    assert res.status_code == 200, res.text
    assert get_home(c, pid)["owned"][0]["place"]["center_xz"] == at
    for x in c.get(f"/api/projects/{pid}").json()["scene_state"]["placements"]:
        assert not any(q.get("ref") == own["id"] and q["verdict"] == "no_fit" for q in x.get("reasons") or []), x["sku"]  # 붙어 있는 건(tight) 괜찮다


def test_kept_owned_fridge_is_not_moved_by_kitchen_plan(env):
    c, home, _ = env
    pid = home()
    own, at, _ = _own_fridge(c, pid, wid="w3", t=0.85)
    r = c.post(f"/api/projects/{pid}/assembly/plans", json={"scope": "kitchen", "wall_id": "w1", "skus": [DW, COOK]}).json()
    cands = r["candidates"] or r["partial"]
    assert cands, r
    res = c.post(f"/api/projects/{pid}/assembly/candidates/apply", json={"spec": cands[0]["spec"], "apps": cands[0]["apps"]})
    assert res.status_code == 200, res.text
    h = get_home(c, pid)
    assert h["owned"][0]["place"]["center_xz"] == at and h["owned"][0]["keep"] is True
    for x in c.get(f"/api/projects/{pid}").json()["scene_state"]["placements"]:
        if x.get("size_m") and x["sku"] in (DW, COOK):
            assert x["verdict"] != "no_fit" or not any(q.get("ref") == own["id"] for q in x["reasons"])


# ---- 3. 설비 핀 ----
def test_pins_keep_status_and_source_and_survive_reload(env):
    c, home, svc = env
    pid = home()
    at, _ = wall_point(c, pid, "w1", 0.3, 0.05)
    a = pin(c, pid, kind="power", status="existing", source="user", xz=at, wall_id="w1", height_m=1.1)
    b = pin(c, pid, kind="power", status="estimated", source="floorplan", xz=[at[0] + 0.3, at[1]], wall_id="w1")
    n = pin(c, pid, kind="power", status="candidate", source="user", xz=[at[0] + 0.6, at[1]], wall_id="w1")
    got = {p["pin_id"]: p for p in Service(storage=svc.root).get_project(pid)["scene_state"]["home"]["pins"]}
    assert got[a["pin_id"]]["status"] == "existing" and got[a["pin_id"]]["height_m"] == 1.1
    assert got[b["pin_id"]]["source"] == "floorplan"
    assert got[n["pin_id"]]["status"] == "candidate" and got[n["pin_id"]]["conn_checked"] is False


def test_candidate_cannot_be_promoted_to_existing(env):
    c, home, _ = env
    pid = home()
    at, _ = wall_point(c, pid, "w1")
    n = pin(c, pid, kind="water", status="candidate", source="user", xz=at)
    assert c.patch(f"/api/projects/{pid}/pins/{n['pin_id']}", json={"status": "existing"}).status_code == 422
    assert c.patch(f"/api/projects/{pid}/pins/{n['pin_id']}", json={"status": "estimated"}).status_code == 422
    est = pin(c, pid, kind="water", status="estimated", source="estimate", xz=at)
    assert c.patch(f"/api/projects/{pid}/pins/{est['pin_id']}", json={"status": "existing"}).status_code == 422  # 앱 추정은 승격 안 됨
    mine = pin(c, pid, kind="water", status="estimated", source="floorplan", xz=at)
    r = c.patch(f"/api/projects/{pid}/pins/{mine['pin_id']}", json={"status": "existing", "confirm": True})
    assert r.status_code == 200 and r.json()["pin"]["source"] == "user_confirmed"


def test_relocation_candidate_keeps_original_pin(env):
    c, home, _ = env
    pid = home()
    at, _ = wall_point(c, pid, "w1")
    old = pin(c, pid, kind="drain", status="existing", source="user", xz=at)
    new = pin(c, pid, kind="drain", status="candidate", source="user", xz=[at[0] + 1.0, at[1]], from_pin=old["pin_id"])
    c.patch(f"/api/projects/{pid}/pins/{new['pin_id']}", json={"xz": [at[0] + 1.5, at[1]]})
    pins = {p["pin_id"]: p for p in get_home(c, pid)["pins"]}
    assert pins[old["pin_id"]]["xz"] == at and pins[old["pin_id"]]["status"] == "existing"
    assert pins[new["pin_id"]]["from_pin"] == old["pin_id"]
    assert c.delete(f"/api/projects/{pid}/pins/{new['pin_id']}").status_code == 200
    assert old["pin_id"] in {p["pin_id"] for p in get_home(c, pid)["pins"]}


def test_pin_rejects_bad_kind(env):
    c, home, _ = env
    pid = home()
    assert c.post(f"/api/projects/{pid}/pins", json={"kind": "gas", "status": "existing", "source": "user", "xz": [0, 0]}).status_code == 422


# ---- 4. 설비 판정 ----
def test_cooktop_candidate_outlet_does_not_pass_and_air_purifier_shows_outlet_only(env):
    c, home, svc = env
    pid = home()
    at, yaw = wall_point(c, pid, "w2", 0.5, 0.3)
    air = next(p.sku for p in svc.catalog.products if p.category == "air_purifier" and not getattr(p, "demo_only", False))
    a = place(c, pid, air, at, yaw)
    pin(c, pid, kind="power", status="candidate", source="user", xz=at, conn_checked=True)
    chk = check(c, pid)
    it, items = items_of(chk, a["placement_id"])
    assert set(items) == {"power_loc", "power_cond"}       # 공기청정기는 콘센트만
    assert items["power_loc"]["status"] == "unmet"
    assert it["utility"]["plan_kind"] == "work"
    assert "급배수" not in it["headline"]


def test_moving_pin_or_product_recomputes(env):
    c, home, _ = env
    pid = home()
    at, yaw = wall_point(c, pid, "w2", 0.5, 0.35)
    x = place(c, pid, DW, at, yaw)
    for k in ("power", "water", "drain"):
        pin(c, pid, kind=k, status="existing", source="user", xz=at)
    it, items = items_of(check(c, pid), x["placement_id"])
    assert it["utility"]["plan_kind"] == "existing"
    assert items["hose_drain"]["status"] == "site"          # 직선거리로 통과시키지 않는다
    assert it["utility"]["summary"] == "공식 기준 추가 확인 필요"
    far, fyaw = wall_point(c, pid, "w4", 0.5, 0.35)
    r = c.patch(f"/api/projects/{pid}/placements/{x['placement_id']}", json={"center_xz": far, "yaw_rad": fyaw, "snap": False})
    assert r.status_code == 200, r.text
    it2, items2 = items_of(check(c, pid), x["placement_id"])
    assert items2["water_loc"]["status"] == "site" and it2["utility"]["plan_kind"] == "unknown"


def test_dishwasher_plans_split_existing_and_work(env):
    c, home, _ = env
    pid = home()
    c.put(f"/api/projects/{pid}/home/profile", json={"spaces": {"kitchen": {"on": True, "sink": "keep", "utility": "consider"}}})
    at, _ = wall_point(c, pid, "w1", 0.5, 0.05)
    for k in ("power", "water", "drain"):
        pin(c, pid, kind=k, status="existing", source="user", xz=at, wall_id="w1")
    r = c.post(f"/api/projects/{pid}/assembly/plans", json={"scope": "kitchen", "wall_id": "w1", "skus": [DW]}).json()
    kinds = {n for cand in r["candidates"] + r["partial"] for n in cand["notes"] if n.startswith(("기존 설비 활용안", "별도 공사 검토안", "설비 확인 필요"))}
    assert kinds, r
    for cand in r["candidates"]:
        assert all("성공" not in n and "%" not in n for n in cand["notes"])


def test_work_plans_marked_not_default_when_user_keeps_existing(env):
    c, home, _ = env
    pid = home()
    c.put(f"/api/projects/{pid}/home/profile", json={"spaces": {"kitchen": {"on": True, "sink": "keep", "utility": "existing"}}})
    at, _ = wall_point(c, pid, "w3", 0.5, 0.05)  # 고른 벽(w1)과 먼 벽에만 기존 급배수
    pin(c, pid, kind="water", status="candidate", source="user", xz=at)
    r = c.post(f"/api/projects/{pid}/assembly/plans", json={"scope": "wall", "wall_id": "w1", "skus": [DW]}).json()
    for cand in r["candidates"]:
        assert all("공사 가능" not in n for n in cand["notes"])


# ---- 다시 받은 스펙 보완 ----
def _room_box(c, pid):
    room = c.get(f"/api/projects/{pid}/room").json()
    xs = [v for q in room["walls"] for v in (q["start"][0], q["end"][0])]
    zs = [v for q in room["walls"] for v in (q["start"][1], q["end"][1])]
    return min(xs), max(xs), min(zs), max(zs)


def test_pin_and_owned_place_record_space_and_zone(env):
    c, home, _ = env
    pid = home()
    x0, x1, z0, z1 = _room_box(c, pid)
    xm = (x0 + x1) / 2
    z = c.post(f"/api/projects/{pid}/zones", json={"purpose": "kitchen", "polygon_m": [[x0, z0], [xm, z0], [xm, z1], [x0, z1]]})
    assert z.status_code == 201, z.text
    zid = z.json()["zone_id"]
    a = pin(c, pid, kind="power", status="existing", xz=[x0 + 0.3, (z0 + z1) / 2], wall_id="w1")
    assert a["space"] == "kitchen" and a["zone_id"] == zid
    b = pin(c, pid, kind="power", status="existing", xz=[x1 - 0.3, (z0 + z1) / 2], space="living")
    assert b["space"] == "living" and b["zone_id"] is None
    n = pin(c, pid, kind="water", status="candidate", xz=[x1 - 0.3, z0 + 0.3])
    assert n["space"] is None  # 영역도 없고 알려 주지도 않았으면 모른다고 둔다
    moved = c.patch(f"/api/projects/{pid}/pins/{b['pin_id']}", json={"xz": [x0 + 0.4, (z0 + z1) / 2]}).json()["pin"]
    assert moved["zone_id"] == zid and moved["space"] == "kitchen"
    own, at, yaw = _own_fridge(c, pid, wid="w1")
    assert own["place"]["space"] in ("kitchen", None)
    r = c.patch(f"/api/projects/{pid}/owned/{own['id']}", json={"place": {"center_xz": [x0 + 0.5, (z0 + z1) / 2], "yaw_rad": yaw}})
    assert r.json()["item"]["place"]["zone_id"] == zid and r.json()["item"]["place"]["space"] == "kitchen"


def test_pin_rejects_unknown_space(env):
    c, home, _ = env
    pid = home()
    r = c.post(f"/api/projects/{pid}/pins", json={"kind": "power", "status": "existing", "xz": [1, 1], "space": "garage"})
    assert r.status_code == 422


def test_owned_in_furniture_cell_records_host(env):
    c, home, _ = env
    pid = home()
    at, yaw = wall_point(c, pid, "w2", 0.5, 0.35)
    cab = place(c, pid, "decor:basecab", at, yaw)
    c.put(f"/api/projects/{pid}/home/profile", json={"owned": [{"category": "dishwasher"}]})
    oid = get_home(c, pid)["owned"][0]["id"]
    r = c.patch(f"/api/projects/{pid}/owned/{oid}", json={"place": {"center_xz": at, "yaw_rad": yaw, "host_id": cab["placement_id"],
                                                                  "precision": "approx", "approx_label": "하부장 왼쪽 칸"}})
    assert r.status_code == 200, r.text
    assert r.json()["item"]["place"]["host_id"] == cab["placement_id"]
    bad = c.patch(f"/api/projects/{pid}/owned/{oid}", json={"place": {"center_xz": at, "yaw_rad": yaw, "host_id": "pl_none"}})
    assert bad.status_code == 422


def test_cell_with_kept_owned_appliance_is_not_empty_for_new_builtin(env):
    c, home, _ = env
    pid = home()
    at, yaw = wall_point(c, pid, "w2", 0.5, 0.35)
    place(c, pid, "decor:basecab", at, yaw)
    c.put(f"/api/projects/{pid}/home/profile", json={"owned": [{"category": "dishwasher"}]})
    oid = get_home(c, pid)["owned"][0]["id"]
    c.patch(f"/api/projects/{pid}/owned/{oid}", json={"place": {"center_xz": at, "yaw_rad": yaw}, "keep": True})
    x = place(c, pid, DW, at, yaw)
    assert x["verdict"] == "no_fit"
    assert any(r["code"] == "overlaps_placement" for r in x["reasons"])


def test_plan_cards_show_space_and_utility_per_appliance(env):
    c, home, _ = env
    pid = home()
    c.put(f"/api/projects/{pid}/home/profile", json={"spaces": {"kitchen": {"on": True, "sink": "keep", "utility": "consider"}}})
    r = c.post(f"/api/projects/{pid}/assembly/plans", json={"scope": "kitchen", "wall_id": "w1", "skus": [DW]}).json()
    cands = r["candidates"] + r["partial"]
    assert cands, r
    for cand in cands:
        lines = [n for n in cand["notes"] if n.startswith("식기세척기")]
        assert lines, cand["notes"]
        assert " · " in lines[0] and lines[0].split(": ", 1)[1].startswith("공간 배치")
        assert all("%" not in n for n in cand["notes"])


def test_plan_names_hose_extension_separately(env):
    c, home, svc = env
    pid = home()
    at, _ = wall_point(c, pid, "w1", 0.5, 0.05)
    for k in ("power", "water", "drain"):
        pin(c, pid, kind=k, status="existing", xz=at, wall_id="w1", route={"length_m": 9.0} if k != "power" else None)
    from recommender import utility as U
    real = U.judge
    U_judge = lambda prod, at, pins, hose_limit_mm=None: real(prod, at, pins, {"water": 1500, "drain": 1500})
    import core.service_home as SH
    old = SH.U.judge
    SH.U.judge = U_judge
    try:
        r = c.post(f"/api/projects/{pid}/assembly/plans", json={"scope": "kitchen", "wall_id": "w1", "skus": [DW]}).json()
    finally:
        SH.U.judge = old
    notes = [n for cand in r["candidates"] + r["partial"] + r["work_plans"] for n in cand["notes"]]
    assert any("별도 공사 검토안" in n and "호스 연결·연장" in n for n in notes), notes
    assert not any("급배수관" in n for n in notes if "별도 공사 검토안" in n)


def test_kept_owned_known_model_brings_official_side_gap(env):
    c, home, svc = env
    pid = home()
    c.put(f"/api/projects/{pid}/home/profile", json={"owned": [{"category": "refrigerator", "sku": FRIDGE}]})
    oid = get_home(c, pid)["owned"][0]["id"]
    at, yaw = wall_point(c, pid, "w1", 0.5, 0.4)
    c.patch(f"/api/projects/{pid}/owned/{oid}", json={"place": {"center_xz": at, "yaw_rad": yaw}, "keep": True})
    gap = [x for x in svc._gap_others(svc.get_project(pid)) if x.get("owned")]
    assert gap and gap[0]["side_mm"] == svc.catalog.get(FRIDGE).clearance_mm.side


def test_home_carries_needs_table_for_onboarding_questions(env):
    c, home, _ = env
    h = get_home(c, home())
    assert h["utility_needs"]["dishwasher"] == ["power", "water", "drain"]
    assert h["utility_needs"]["air_purifier"] == ["power"]
    assert "dishwasher" in h["space_cats"]["kitchen"] and "washer" in h["space_cats"]["veranda"]


def test_bathroom_basin_is_not_suggested_as_kitchen_sink(env):
    """도면 욕실에 놓인 개수대는 세면대다. 급배수 후보 문구·공간이 욕실 기준이고, 주방 싱크대로 세지 않는다."""
    from worker.plan_room import PlanOpening, PlanRead, PlanSpace, PlanWall
    c, _, svc = env
    walls = [PlanWall(x1=0, y1=0, x2=6000, y2=0), PlanWall(x1=6000, y1=0, x2=6000, y2=5000), PlanWall(x1=6000, y1=5000, x2=0, y2=5000),
             PlanWall(x1=0, y1=5000, x2=0, y2=0), PlanWall(x1=2000, y1=0, x2=2000, y2=1800, exterior=False),
             PlanWall(x1=4600, y1=0, x2=4600, y2=1800, exterior=False), PlanWall(x1=2000, y1=1800, x2=4600, y2=1800, exterior=False)]
    plan = PlanRead(readable=True, scale_from="dimensions", walls=walls, exact=True,
                    openings=[PlanOpening(type="door", wall=4, offset_mm=500, width_mm=800)],
                    spaces=[PlanSpace(names=["욕실"], x_mm=3300, y_mm=900), PlanSpace(names=["거실"], x_mm=1000, y_mm=4000)])
    pid = svc.create_project_from_plan(b"\x89PNG\r\n\x1a\n", "bath.png", name="bath", reader=lambda *a: plan)["project_id"]
    sink = next(o for o in svc.get_room(pid).objects if o.category == "sink")
    assert c.get(f"/api/projects/{pid}/rooms").json()["bath_sinks"] == [sink.object_id]
    pins = get_home(c, pid)["suggestions"]["pins"]
    assert {p["kind"] for p in pins} == {"water", "drain"}
    assert all(p["near"] == "욕실 세면대" and p["space"] == "other" and "싱크대" not in p["why"] for p in pins)
    assert svc._kitchen_sinks(pid, svc.get_room(pid)) == []


def test_bathroom_basin_is_drawn_as_a_washbasin_in_3d_and_render(env):
    """3D 파일·실사 렌더에 넘기는 스캔 가구 상자에서 욕실 개수대는 세면대 모양(basin)이다."""
    from worker.glb import boxes_for_room
    from worker.plan_room import PlanOpening, PlanRead, PlanSpace, PlanWall
    _, _, svc = env
    walls = [PlanWall(x1=0, y1=0, x2=6000, y2=0), PlanWall(x1=6000, y1=0, x2=6000, y2=5000), PlanWall(x1=6000, y1=5000, x2=0, y2=5000),
             PlanWall(x1=0, y1=5000, x2=0, y2=0), PlanWall(x1=2000, y1=0, x2=2000, y2=1800, exterior=False),
             PlanWall(x1=4600, y1=0, x2=4600, y2=1800, exterior=False), PlanWall(x1=2000, y1=1800, x2=4600, y2=1800, exterior=False)]
    plan = PlanRead(readable=True, scale_from="dimensions", walls=walls, exact=True,
                    openings=[PlanOpening(type="door", wall=4, offset_mm=500, width_mm=800)],
                    spaces=[PlanSpace(names=["욕실"], x_mm=3300, y_mm=900), PlanSpace(names=["거실"], x_mm=1000, y_mm=4000)])
    pid = svc.create_project_from_plan(b"\x89PNG\r\n\x1a\n", "bath.png", name="bath", reader=lambda *a: plan)["project_id"]
    room, _, state = svc._scene_inputs(pid)
    sink = next(o for o in room.objects if o.category == "sink")
    box = next(b for b in boxes_for_room(room, state) if b["name"] == sink.object_id)
    assert box["category"] == "basin"


# ---- 놓을 때 바로 보이는 설비 경고 (placement.utility_warn): 웹·하우니·MCP가 같은 배치 기록을 읽는다 ----
NO_POWER = "근처에 표시된 콘센트가 없어요"


def test_placing_appliance_without_outlet_pin_warns_and_marking_one_clears_it(env):
    c, home, svc = env
    pid = home()
    at, yaw = wall_point(c, pid, "w2", 0.5, 0.3)
    air = next(p.sku for p in svc.catalog.products if p.category == "air_purifier" and not getattr(p, "demo_only", False))
    x = place(c, pid, air, at, yaw)
    assert any(w.startswith(NO_POWER) for w in x["utility_warn"])
    pin(c, pid, kind="power", status="existing", source="user", xz=at)
    got = next(p for p in c.get(f"/api/projects/{pid}").json()["scene_state"]["placements"] if p["placement_id"] == x["placement_id"])
    assert "utility_warn" not in got  # 핀을 찍으면 바로 다시 계산된다


def test_sink_furniture_warns_water_and_drain(env):
    c, home, _ = env
    pid = home()
    r = c.post(f"/api/projects/{pid}/auto-place", json={"sku": "decor:sink"})
    assert r.status_code == 200, r.text
    assert r.json()["placement"]["utility_warn"] == [
        "근처에 표시된 급수·배수가 없어요. 영역·설비 창에서 찍어 두거나 현장에서 확인해 주세요"]


def test_plain_furniture_has_no_utility_warn(env):
    c, home, _ = env
    pid = home()
    r = c.post(f"/api/projects/{pid}/auto-place", json={"sku": "decor:sofa"})
    assert r.status_code == 200, r.text
    assert "utility_warn" not in r.json()["placement"]


def test_moved_scan_bathtub_warns_but_untouched_one_does_not(env):
    from core.models import BBox, RoomObject
    c, home, svc = env
    pid = home()
    p, room = svc.get_project(pid), svc.get_room(pid)
    tub = RoomObject(object_id="o_tub", category="bathtub", bbox_m=BBox(w=1.6, h=0.55, d=0.75), position=(1.0, 0.3, 1.0))
    room = room.model_copy(update={"objects": [*room.objects, tub]})
    svc._utility_sync(p, room)
    assert "object_warn" not in p["scene_state"]  # 그대로 둔 기존 욕조는 이미 연결돼 있다고 본다
    p["scene_state"]["object_poses"] = {"o_tub": {"center_xz": [1.0, 1.0], "yaw_rad": 0.0}}
    svc._utility_sync(p, room)
    assert p["scene_state"]["object_warn"]["o_tub"] == [
        "근처에 표시된 급수·배수가 없어요. 영역·설비 창에서 찍어 두거나 현장에서 확인해 주세요"]


def test_zone_place_product_also_warns(env):
    """영역에 놓기(MCP place_product)도 같은 경고를 남긴다."""
    c, home, svc = env
    pid = home("wide")
    z = svc.create_zone(pid, "kitchen", [[0, 0], [6, 0], [6, 4.5], [0, 4.5]])
    out = svc.place_product(pid, z["zone_id"], FRIDGE)
    x = next(q for q in out["scene_state"]["placements"] if q["sku"] == FRIDGE)
    assert any(w.startswith(NO_POWER) for w in x["utility_warn"])


# ---- 스캔에서 찾은 가전을 기존 가전으로 (영역·설비 '기존 가전' 탭) ----
def _with_scanned_oven(svc, pid):
    from core.models import BBox, RoomObject
    room = svc._load_room(pid)
    xs = [v for w in room.walls for v in (w.start[0], w.end[0])]
    zs = [v for w in room.walls for v in (w.start[1], w.end[1])]
    at = ((min(xs) + max(xs)) / 2, (min(zs) + max(zs)) / 2)
    room.objects.append(RoomObject(object_id="scan_oven", category="oven", bbox_m=BBox(w=0.6, h=0.6, d=0.55),
                                   position=(at[0], 0.9, at[1]), yaw_rad=0.0))
    svc._save_room(pid, room)
    return [round(at[0], 4), round(at[1], 4)]


def test_scanned_appliance_becomes_owned_where_it_stands(env):
    """설문을 뺀 뒤로 기존 가전 목록이 늘 비어 있었다. 스캔 오븐을 누르면 그 자리·크기 그대로 '기존 오븐'이 된다."""
    c, home, svc = env
    pid = home()
    at = _with_scanned_oven(svc, pid)
    assert [s["object_id"] for s in get_home(c, pid)["suggestions"]["owned"]] == ["scan_oven"]
    r = c.post(f"/api/projects/{pid}/owned/from-scan", json={"object_id": "scan_oven"})
    assert r.status_code == 201, r.text
    item = r.json()["item"]
    assert item["category"] == "oven" and item["keep"] is True and item["object_id"] == "scan_oven"
    assert item["place"]["center_xz"] == at and item["place"]["source"] == "scan" and item["place"]["precision"] == "exact"
    assert item["size_m"] == [0.6, 0.6, 0.55] and item["dims_known"] is True
    h = get_home(c, pid)
    assert [o["id"] for o in h["owned"]] == [item["id"]]
    assert h["suggestions"]["owned"] == []  # 한 번 고른 스캔 가전은 다시 후보로 안 뜬다
    again = c.post(f"/api/projects/{pid}/owned/from-scan", json={"object_id": "scan_oven"})
    assert again.status_code == 201 and again.json()["item"]["id"] == item["id"]  # 두 번 눌러도 하나
    assert c.post(f"/api/projects/{pid}/owned/from-scan", json={"object_id": "nope"}).status_code == 404


def test_owned_appliance_can_be_removed_and_scan_suggests_it_again(env):
    """기존 가전으로 잘못 고른 것은 지운다 (창의 되돌리기도 이 요청을 쓴다)."""
    c, home, svc = env
    pid = home()
    _with_scanned_oven(svc, pid)
    oid = c.post(f"/api/projects/{pid}/owned/from-scan", json={"object_id": "scan_oven"}).json()["item"]["id"]
    assert c.delete(f"/api/projects/{pid}/owned/{oid}").status_code == 200
    h = get_home(c, pid)
    assert h["owned"] == [] and [s["object_id"] for s in h["suggestions"]["owned"]] == ["scan_oven"]
    assert c.delete(f"/api/projects/{pid}/owned/{oid}").status_code == 404


# ---- 필요한 설비 핀이 없으면 설치 불가 (지예 12-22). 핀을 찍으면 원래 판정으로 돌아온다 ----
@pytest.fixture
def pin_block(monkeypatch):
    """운영처럼 '설비 핀 없으면 설치 불가'를 켠다 (tests/conftest.py는 끔)."""
    monkeypatch.setenv("UTILITY_PIN_BLOCK", "1")


def _pl(c, pid, plid):
    return next(p for p in c.get(f"/api/projects/{pid}").json()["scene_state"]["placements"] if p["placement_id"] == plid)


def test_missing_outlet_pin_makes_product_no_fit_and_pin_restores_it(env, pin_block):
    c, home, svc = env
    pid = home()
    at, yaw = wall_point(c, pid, "w2", 0.5, 0.3)
    air = next(p.sku for p in svc.catalog.products if p.category == "air_purifier" and not getattr(p, "demo_only", False))
    x = place(c, pid, air, at, yaw)
    space = x["space_verdict"]
    assert x["verdict"] == "no_fit" and space in ("fit", "conditional")
    why = [r for r in x["reasons"] if r["code"] == "utility_missing"]
    assert len(why) == 1 and why[0]["verdict"] == "no_fit" and "콘센트" in why[0]["label"]
    assert x.get("measure", {}).get("stage", "hold") == "hold"
    p = pin(c, pid, kind="power", status="existing", source="user", xz=at)
    got = _pl(c, pid, x["placement_id"])
    assert got["verdict"] == space and "space_verdict" not in got
    assert not any(r["code"] == "utility_missing" for r in got["reasons"])
    assert c.delete(f"/api/projects/{pid}/pins/{p['pin_id']}").status_code == 200
    got = _pl(c, pid, x["placement_id"])
    assert got["verdict"] == "no_fit" and got["space_verdict"] == space
    assert sum(r["code"] == "utility_missing" for r in got["reasons"]) == 1  # 두 번 돌려도 하나


def test_candidate_pin_only_is_not_no_fit(env, pin_block):
    c, home, svc = env
    pid = home()
    at, yaw = wall_point(c, pid, "w2", 0.5, 0.3)
    pin(c, pid, kind="power", status="candidate", source="user", xz=at)
    air = next(p.sku for p in svc.catalog.products if p.category == "air_purifier" and not getattr(p, "demo_only", False))
    x = place(c, pid, air, at, yaw)
    assert x["verdict"] != "no_fit" and "space_verdict" not in x
    assert x["utility_warn"] == ["근처 콘센트는 신설·이설 후보뿐이라 공사가 필요해요"]


def test_sink_furniture_keeps_warning_only(env, pin_block):
    c, home, _ = env
    pid = home()
    x = c.post(f"/api/projects/{pid}/auto-place", json={"sku": "decor:sink"}).json()["placement"]
    assert x["utility_warn"] and "space_verdict" not in x
    assert not any(r["code"] == "utility_missing" for r in x.get("reasons") or [])


def test_utility_check_headline_keeps_space_verdict(env, pin_block):
    c, home, svc = env
    pid = home()
    at, yaw = wall_point(c, pid, "w2", 0.5, 0.3)
    air = next(p.sku for p in svc.catalog.products if p.category == "air_purifier" and not getattr(p, "demo_only", False))
    x = place(c, pid, air, at, yaw)
    it, _ = items_of(check(c, pid), x["placement_id"])
    assert it["verdict"] == "no_fit" and it["headline"].startswith("공간 배치 가능")
