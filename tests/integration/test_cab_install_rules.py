"""제품 맞춤장은 놓기·붙이기·맞추기·크기 바꾸기 어디서든 그 제품 설치 규격을 지킨다 (지예 12-19)."""
import importlib.util
import math
from pathlib import Path

import pytest

from recommender.cabinet import interior
from recommender.cabinet_fit import _need, borrow_need

_spec = importlib.util.spec_from_file_location("home_utility_fixture_rules", Path(__file__).with_name("test_home_utility.py"))
_home = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_home)
env = _home.env
YAW = math.pi / 2
STYLER, TOWER, WASHER = "SC5GMR80S", "W2520WZNM", "FX23GNGR"


def at(s, d=1.2):  # 벽 w1(z=0)을 따라 s, 방 안쪽으로 d. 장 정면은 방 안쪽
    return [s, d]


def put(c, pid, kind, s=1.9, **kw):
    r = c.post(f"/api/projects/{pid}/cabinets", json={"kind": kind, "center_xz": at(s), "yaw_rad": YAW, "snap": False, **kw})
    assert r.status_code == 200, r.text
    return r.json()["placement"]


def pls(c, pid):
    return {x["placement_id"]: x for x in c.get(f"/api/projects/{pid}").json()["scene_state"]["placements"]}


def app_in(c, pid, cab):
    return next(x for x in pls(c, pid).values() if x.get("in_cab") == cab["placement_id"])


def why(x):
    return [r["label"] for r in x["reasons"] if r.get("verdict") == "no_fit"]


def holds(svc, cab, sku):
    """장 안쪽이 그 제품 몸체 + 설치 여유보다 작지 않다."""
    prod, inside = svc.catalog.get(sku), interior(cab["cab"])
    need = borrow_need(prod, svc.catalog.products) or _need(prod)[0]
    return all(inside[a] >= need[a] - 0.5 for a in "whd")


@pytest.mark.parametrize("sku", [STYLER, TOWER, WASHER])
@pytest.mark.parametrize("host", ["tall", "base"])
def test_attached_appliance_cabinet_is_sized_for_its_product(env, sku, host):
    c, home, svc = env
    pid = home()
    h = put(c, pid, host, 1.3)
    r = c.post(f"/api/projects/{pid}/cabinets/{h['placement_id']}/beside", json={"kind": "appliance_tall", "side": 1, "sku": sku})
    assert r.status_code == 200, r.text
    cab = r.json()["placement"]
    assert holds(svc, cab, sku), interior(cab["cab"])
    assert app_in(c, pid, cab)["verdict"] != "no_fit", why(app_in(c, pid, cab))


@pytest.mark.parametrize("sku", [STYLER, TOWER])
def test_elevation_drop_with_only_the_outer_size_still_holds_the_product(env, sku):
    """정면도에 끌어 놓기: 화면은 미리 보기 장의 겉 크기와 제품만 보낸다."""
    c, home, svc = env
    pid = home()
    h = put(c, pid, "tall", 1.0)
    outer = c.get(f"/api/cabinet/fit?kind=appliance_tall&sku={sku}").json()["outer_mm"]
    cab = put(c, pid, "appliance_tall", 2.0, sku=sku, outer_mm=outer, join=h["placement_id"])
    assert cab["cab"]["outer_mm"] == outer and holds(svc, cab, sku)
    assert app_in(c, pid, cab)["verdict"] != "no_fit"


def test_every_listed_washer_gets_a_cabinet(env):
    """키 낮은 세탁기는 위 수납장이 한도(1200)를 넘어 장이 아예 안 만들어졌다."""
    c, _, svc = env
    for sku in (WASHER, "F17NTPR", "FH25KA", "FX4WC"):
        r = c.get(f"/api/cabinet/fit?kind=appliance_tall&sku={sku}")
        assert r.status_code == 200, r.text
        need = borrow_need(svc.catalog.get(sku), svc.catalog.products) or _need(svc.catalog.get(sku))[0]
        assert r.json()["inside_mm"]["h"] == need["h"]


def test_chest_kimchi_fridge_cabinet_leaves_room_to_open_the_lid(env):
    """뚜껑형 김치냉장고는 뚜껑을 열 높이까지 비워야 한다."""
    c, home, svc = env
    pid = home()
    cab = put(c, pid, "fridge", sku="K135LW123")
    assert interior(cab["cab"])["h"] >= svc.catalog.get("K135LW123").install_mm["lid_open_height"]
    assert cab["cab_check"]["verdict"] != "no_fit", cab["cab_check"]["summary"]


def test_product_with_different_left_and_right_clearance_keeps_both(env):
    """스타일러는 왼쪽 30·오른쪽 40 mm. 칸 가운데에 두면 35·35라 오른쪽이 모자랐다."""
    c, home, _ = env
    pid = home()
    app = app_in(c, pid, put(c, pid, "appliance_tall", sku=STYLER))
    assert app["verdict"] != "no_fit", why(app)


@pytest.mark.parametrize("body", [{"outer_mm": {"w": 700}}, {"outer_mm": {"d": 500}}, {"parts": {"side_l": 40}},
                                  {"parts": {"upper_h": 900}}, {"inside_mm": {"w": 600}}, {"inside_mm": {"h": 1500}}, {"outer_mm": {"h": 1700}}])
def test_changing_the_size_never_eats_the_install_clearance(env, body):
    c, home, svc = env
    pid = home()
    cab = put(c, pid, "appliance_tall", sku=TOWER)
    r = c.patch(f"/api/projects/{pid}/cabinets/{cab['placement_id']}", json=body)
    assert r.status_code == 200, r.text
    assert holds(svc, r.json()["placement"], TOWER), interior(r.json()["placement"]["cab"])
    assert r.json()["held"]  # 화면이 왜 덜 줄었는지 알린다
    assert app_in(c, pid, cab)["verdict"] != "no_fit"


def test_growing_or_an_empty_cabinet_is_left_as_asked(env):
    c, home, _ = env
    pid = home()
    cab = put(c, pid, "appliance_tall", sku=TOWER)
    r = c.patch(f"/api/projects/{pid}/cabinets/{cab['placement_id']}", json={"outer_mm": {"w": 900}}).json()
    assert r["placement"]["cab"]["outer_mm"]["w"] == 900 and not r["held"]
    c.put(f"/api/projects/{pid}/cabinets/{cab['placement_id']}/appliance", json={"sku": None})
    r = c.patch(f"/api/projects/{pid}/cabinets/{cab['placement_id']}", json={"outer_mm": {"w": 500}}).json()
    assert r["placement"]["cab"]["outer_mm"]["w"] == 500 and not r["held"]


def test_dishwasher_bay_is_not_stretched_past_the_official_width(env):
    c, home, _ = env
    pid = home()
    cab = put(c, pid, "dishwasher", sku="DUE6BGE")
    r = c.patch(f"/api/projects/{pid}/cabinets/{cab['placement_id']}", json={"outer_mm": {"w": 700}}).json()
    assert interior(r["placement"]["cab"])["w"] == 605 and r["held"]
    assert app_in(c, pid, cab)["verdict"] != "no_fit"


@pytest.mark.parametrize("sign", [-1, 1])
def test_dragging_one_end_too_far_stops_at_the_clearance_with_the_other_end_fixed(env, sign):
    c, home, svc = env
    pid = home()
    cab = put(c, pid, "appliance_tall", sku=TOWER)
    w0, x0 = cab["size_m"][0], cab["center_xz"][0]
    fixed = x0 - sign * w0 / 2                                   # 잡지 않은 끝
    r = c.patch(f"/api/projects/{pid}/cabinets/{cab['placement_id']}",
                json={"outer_mm": {"w": 600}, "center_xz": [fixed + sign * 0.3, cab["center_xz"][1]]}).json()["placement"]
    assert holds(svc, r, TOWER)
    assert r["center_xz"][0] - sign * r["size_m"][0] / 2 == pytest.approx(fixed, abs=1e-6)


def test_even_width_keeps_the_product_bay_and_shares_the_rest(env):
    """너비 맞추기: 제품 장은 설치 규격 폭을 지키고 남은 폭을 다른 장이 똑같이 나눈다."""
    c, home, svc = env
    pid = home()
    a = put(c, pid, "base", 0.9)                                  # 0.6 ~ 1.2
    b = put(c, pid, "dishwasher", 1.6, sku="DUE6BGE")             # 636 폭
    d = put(c, pid, "base", 2.2)                                  # ~ 2.5
    r = c.post(f"/api/projects/{pid}/cabinets/even", json={"ids": [x["placement_id"] for x in (a, b, d)], "what": "w"})
    assert r.status_code == 200, r.text
    now = pls(c, pid)
    w = {k: now[x["placement_id"]]["size_m"][0] for k, x in zip("abd", (a, b, d))}
    assert w["a"] == pytest.approx(w["d"]) and w["a"] + w["b"] + w["d"] == pytest.approx(1.9, abs=2e-3)
    assert app_in(c, pid, b)["verdict"] != "no_fit" and interior(now[b["placement_id"]]["cab"])["w"] <= 605
    ends = sorted((now[x["placement_id"]]["center_xz"][0] - now[x["placement_id"]]["size_m"][0] / 2,
                   now[x["placement_id"]]["center_xz"][0] + now[x["placement_id"]]["size_m"][0] / 2) for x in (a, b, d))
    assert ends[0][0] == pytest.approx(0.6, abs=2e-3) and all(p[1] == pytest.approx(q[0], abs=2e-3) for p, q in zip(ends, ends[1:]))
    assert b["placement_id"] in r.json()["kept"]


@pytest.mark.parametrize("kind", ["base", "tall", "pantry"])
@pytest.mark.parametrize("side", [-1, 1])
def test_cabinet_attached_to_a_fridge_bay_leaves_room_for_the_door(env, kind, side):
    """G646GBB341은 문을 110° 열 때 옆 135 mm가 비어야 한다. 옆 장 손잡이가 그 안에 오면 안 된다."""
    c, home, _ = env
    pid = home()
    fr = put(c, pid, "fridge", sku="G646GBB341")
    r = c.post(f"/api/projects/{pid}/cabinets/{fr['placement_id']}/beside", json={"kind": kind, "side": side})
    assert r.status_code == 200, r.text
    app = app_in(c, pid, fr)
    assert app["verdict"] != "no_fit", why(app)


@pytest.mark.parametrize("first", ["dishwasher", "base"])
def test_toe_kick_next_to_a_dishwasher_follows_its_rule(env, first):
    """DUE6BGL1E는 걸레받이 121~150 mm용. 하부장 기본 80 mm가 옆에 오면 문이 걸렸다."""
    c, home, _ = env
    pid = home()
    if first == "dishwasher":
        dw = put(c, pid, "dishwasher", 1.6, sku="DUE6BGL1E")
        c.post(f"/api/projects/{pid}/cabinets/{dw['placement_id']}/beside", json={"kind": "base", "side": 1})
    else:
        b = put(c, pid, "base", 1.3)
        dw = c.post(f"/api/projects/{pid}/cabinets/{b['placement_id']}/beside", json={"kind": "dishwasher", "side": 1, "sku": "DUE6BGL1E"}).json()["placement"]
    app = app_in(c, pid, dw)
    assert app["verdict"] != "no_fit", why(app)


def test_fridge_bay_against_a_side_wall_gets_the_filler_the_guide_asks_for(env):
    c, home, _ = env
    pid = home()
    cab = put(c, pid, "fridge", 0.5, sku="G646GBB341")            # 왼쪽 벽(x=0)에서 2 cm
    app = app_in(c, pid, cab)
    assert app["verdict"] != "no_fit", why(app)
    now = pls(c, pid)[cab["placement_id"]]
    assert interior(now["cab"])["w"] == 925                      # 필러는 가전 칸 밖이라 안쪽은 그대로
    assert now["center_xz"][0] - now["size_m"][0] / 2 == pytest.approx(0.0195, abs=2e-3)  # 벽 쪽 끝은 그 자리 (0.5 − 겉 폭 961 / 2)


def test_resizing_through_the_placement_also_keeps_the_clearance(env):
    """크기 칸(placements PATCH size_m)으로 줄여도 같다."""
    c, home, svc = env
    pid = home()
    cab = put(c, pid, "appliance_tall", sku=TOWER)
    r = c.patch(f"/api/projects/{pid}/placements/{cab['placement_id']}", json={"size_m": [0.6, 2.3, 0.6], "snap": False})
    assert r.status_code == 200, r.text
    now = pls(c, pid)[cab["placement_id"]]
    assert holds(svc, now, TOWER) and now["size_m"][0] == now["cab"]["outer_mm"]["w"] / 1000


def test_dragging_a_base_next_to_a_dishwasher_matches_the_toe_kick(env):
    c, home, _ = env
    pid = home()
    dw = put(c, pid, "dishwasher", 1.0, sku="DUE6BGL1E")
    b = put(c, pid, "base", 2.6)
    assert b["cab"]["parts"]["toe_kick"] == 80
    x = dw["center_xz"][0] + (dw["size_m"][0] + b["size_m"][0]) / 2
    r = c.patch(f"/api/projects/{pid}/placements/{b['placement_id']}", json={"center_xz": [x, b["center_xz"][1]], "snap": False})
    assert r.status_code == 200, r.text
    assert pls(c, pid)[b["placement_id"]]["cab"]["parts"]["toe_kick"] == 150
    # 다시 80으로 낮추면 규칙대로 돌아가고, 화면에 이유를 알린다
    r = c.patch(f"/api/projects/{pid}/cabinets/{b['placement_id']}", json={"parts": {"toe_kick": 80}}).json()
    assert r["placement"]["cab"]["parts"]["toe_kick"] == 150 and "걸레받이" in r["held"]


def test_auto_cabinet_is_not_tighter_than_the_side_gap_check(env):
    """G646GBB341 장을 안쪽 919로 만들어 본체 양옆이 2.5 mm였다: 옆 틈 검사(4 mm)가 만들자마자 걸렸다 (태보 12-22)."""
    c, home, _ = env
    pid = home()
    app = app_in(c, pid, put(c, pid, "fridge", sku="G646GBB341"))
    check = c.post(f"/api/projects/{pid}/pose-check", json={
        **{key: app[key] for key in ("sku", "placement_id", "center_xz", "yaw_rad", "size_m")}, "snap": False}).json()
    assert not {side: g for side, g in check["gaps"].items() if g["ok"] is False}


def test_no_model_gets_an_auto_cabinet_narrower_than_its_side_clearance(env):
    """어떤 모델이든 자동으로 만든 장 안쪽 폭은 본체 + 왼쪽·오른쪽 설치 여유보다 좁지 않다."""
    from recommender.cabinet import KINDS
    _, _, svc = env
    tight = []
    for prod in svc.catalog.products:
        body, gap = prod.product_dims_mm.w, prod.clearance_mm
        sides = [gap.lateral(s) for s in ("left", "right")]
        if body is None or all(v is None for v in sides):
            continue
        for kind, spec in KINDS.items():
            if spec["stage"] != 1 or prod.category not in spec.get("host", ()):
                continue
            inside = svc.cabinet_fit_size(kind, prod.sku)["inside_mm"]["w"]
            if inside < body + sum(v or 0 for v in sides) - 0.05:
                tight.append((kind, prod.sku, inside))
    assert not tight
