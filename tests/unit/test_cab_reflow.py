"""세트 안 장 하나를 넓히거나 줄이면 같은 줄 옆 장이 비켜 선다 (지예 12-17)."""
import importlib.util
import math
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "home_utility_fixture_reflow", Path(__file__).resolve().parents[1] / "integration/test_home_utility.py")
_home = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_home)
env = _home.env


def _row(c, home):
    """가운데 냉장고 장 + 왼쪽·오른쪽 서랍장 한 세트."""
    pid = home()
    walls = c.get(f"/api/projects/{pid}/room").json()["walls"]
    mid = [sum(v for w in walls for v in (w["start"][i], w["end"][i])) / (2 * len(walls)) for i in (0, 1)]
    fr = c.post(f"/api/projects/{pid}/cabinets", json={"kind": "fridge", "center_xz": mid, "yaw_rad": math.pi / 2, "snap": False}).json()["placement"]
    left = c.post(f"/api/projects/{pid}/cabinets/{fr['placement_id']}/beside", json={"kind": "drawer", "side": -1}).json()["placement"]
    right = c.post(f"/api/projects/{pid}/cabinets/{fr['placement_id']}/beside", json={"kind": "drawer", "side": 1}).json()["placement"]
    return pid, fr, left, right


def _along(x, origin, yaw):
    u = (math.cos(yaw - math.pi / 2), math.sin(yaw - math.pi / 2))
    return sum((x["center_xz"][i] - origin[i]) * u[i] for i in (0, 1))


def _pls(c, pid):
    return {x["placement_id"]: x for x in c.get(f"/api/projects/{pid}").json()["scene_state"]["placements"]}


def test_widening_the_middle_cabinet_pushes_both_sides_out_by_half(env):
    c, home, _ = env
    pid, fr, left, right = _row(c, home)
    o, yaw = fr["center_xz"], fr["yaw_rad"]
    a0, b0 = _along(left, o, yaw), _along(right, o, yaw)
    w = fr["cab"]["outer_mm"]["w"]
    r = c.patch(f"/api/projects/{pid}/cabinets/{fr['placement_id']}", json={"outer_mm": {"w": w + 100}})
    assert r.status_code == 200, r.text
    now = _pls(c, pid)
    assert abs(_along(now[fr["placement_id"]], o, yaw)) < 1e-6  # 가운데 장은 제자리에서 양쪽으로
    assert abs(_along(now[left["placement_id"]], o, yaw) - (a0 - 0.05)) < 1e-6
    assert abs(_along(now[right["placement_id"]], o, yaw) - (b0 + 0.05)) < 1e-6
    assert all(now[i].get("verdict") != "no_fit" for i in (left["placement_id"], right["placement_id"]))


def test_narrowing_pulls_the_sides_back_in(env):
    c, home, _ = env
    pid, fr, left, right = _row(c, home)
    o, yaw = fr["center_xz"], fr["yaw_rad"]
    a0, b0 = _along(left, o, yaw), _along(right, o, yaw)
    w = fr["cab"]["outer_mm"]["w"]
    c.patch(f"/api/projects/{pid}/cabinets/{fr['placement_id']}", json={"outer_mm": {"w": w - 60}})
    now = _pls(c, pid)
    assert abs(_along(now[left["placement_id"]], o, yaw) - (a0 + 0.03)) < 1e-6
    assert abs(_along(now[right["placement_id"]], o, yaw) - (b0 - 0.03)) < 1e-6


def test_a_cabinet_outside_the_set_does_not_move(env):
    c, home, _ = env
    pid, fr, left, right = _row(c, home)
    g = c.get(f"/api/projects/{pid}").json()["scene_state"]["groups"]
    gid = next(x["group_id"] for x in g if fr["placement_id"] in x["ids"])
    c.delete(f"/api/projects/{pid}/groups/{gid}")
    before = _pls(c, pid)[right["placement_id"]]["center_xz"]
    c.patch(f"/api/projects/{pid}/cabinets/{fr['placement_id']}", json={"outer_mm": {"w": fr["cab"]["outer_mm"]["w"] + 100}})
    assert _pls(c, pid)[right["placement_id"]]["center_xz"] == before


def _put(c, pid, kind, at, yaw, **kw):
    r = c.post(f"/api/projects/{pid}/cabinets", json={"kind": kind, "center_xz": at, "yaw_rad": yaw, "snap": False, **kw})
    assert r.status_code == 200, r.text
    return r.json()["placement"]


def test_wall_cabinets_between_two_tall_ones_fill_the_gap_evenly(env):
    """키큰장 둘 사이 상부장 셋을 골라 너비 맞추기: 사이를 같은 너비로 채운다 (지예 12-17)."""
    c, home, _ = env
    pid = home()
    walls = c.get(f"/api/projects/{pid}/room").json()["walls"]
    mid = [sum(v for w in walls for v in (w["start"][i], w["end"][i])) / (2 * len(walls)) for i in (0, 1)]
    yaw = math.pi / 2
    u = (math.cos(yaw - math.pi / 2), math.sin(yaw - math.pi / 2))
    at = lambda s: [mid[i] + u[i] * s for i in (0, 1)]  # noqa: E731
    t1 = _put(c, pid, "tall", at(-1.2), yaw)  # 600 폭: 오른쪽 끝 -0.9
    t2 = _put(c, pid, "tall", at(1.2), yaw)   # 왼쪽 끝 0.9 → 사이 1.8 m
    ws = [_put(c, pid, "wall", at(s), yaw) for s in (-0.5, 0.1, 0.5)]  # 폭 800: 양 끝 -0.9 ~ 0.9, 서로 겹침
    r = c.post(f"/api/projects/{pid}/cabinets/even", json={"ids": [w["placement_id"] for w in ws], "what": "w"})
    assert r.status_code == 200, r.text
    now = _pls(c, pid)
    got = sorted((_along(now[w["placement_id"]], mid, yaw), now[w["placement_id"]]["size_m"][0]) for w in ws)
    assert [round(w, 4) for _, w in got] == [0.6, 0.6, 0.6]
    assert [round(a, 4) for a, _ in got] == [-0.6, 0.0, 0.6]
    assert now[t1["placement_id"]]["center_xz"] == t1["center_xz"] and now[t2["placement_id"]]["center_xz"] == t2["center_xz"]


def test_low_cabinets_take_the_tallest_low_height_but_tall_ones_are_left_out(env):
    c, home, _ = env
    pid = home()
    walls = c.get(f"/api/projects/{pid}/room").json()["walls"]
    mid = [sum(v for w in walls for v in (w["start"][i], w["end"][i])) / (2 * len(walls)) for i in (0, 1)]
    yaw = math.pi / 2
    u = (math.cos(yaw - math.pi / 2), math.sin(yaw - math.pi / 2))
    at = lambda s: [mid[i] + u[i] * s for i in (0, 1)]  # noqa: E731
    sink = _put(c, pid, "sink", at(0.0), yaw)          # 900 × 850
    base = _put(c, pid, "base", at(0.75), yaw)         # 600 × 910, 바로 옆
    tall = _put(c, pid, "tall", at(-0.75), yaw)        # 600 × 2280, 바로 옆 (빠진다)
    r = c.post(f"/api/projects/{pid}/cabinets/even", json={"ids": [sink["placement_id"], base["placement_id"], tall["placement_id"]], "what": "h"})
    assert r.status_code == 200, r.text
    now = _pls(c, pid)
    assert now[sink["placement_id"]]["cab"]["outer_mm"]["h"] == 910
    assert now[tall["placement_id"]]["cab"]["outer_mm"]["h"] == 2280


def test_heights_match_only_for_cabinets_that_touch(env):
    c, home, _ = env
    pid = home()
    walls = c.get(f"/api/projects/{pid}/room").json()["walls"]
    mid = [sum(v for w in walls for v in (w["start"][i], w["end"][i])) / (2 * len(walls)) for i in (0, 1)]
    yaw = math.pi / 2
    u = (math.cos(yaw - math.pi / 2), math.sin(yaw - math.pi / 2))
    a = _put(c, pid, "sink", [mid[i] for i in (0, 1)], yaw)
    b = _put(c, pid, "base", [mid[i] + u[i] * 1.2 for i in (0, 1)], yaw)  # 45 cm 떨어짐
    r = c.post(f"/api/projects/{pid}/cabinets/even", json={"ids": [a["placement_id"], b["placement_id"]], "what": "h"})
    assert r.status_code in (400, 422) and "붙어" in r.text


def test_swapping_the_product_resizes_to_its_spec_and_the_set_follows(env):
    """장 안 가전을 바꾸면 그 제품 설치 규격대로 장을 다시 잡고, 세트 옆 장도 따라 붙는다 (지예 12-17)."""
    c, home, _ = env
    pid = home()
    walls = c.get(f"/api/projects/{pid}/room").json()["walls"]
    mid = [sum(v for w in walls for v in (w["start"][i], w["end"][i])) / (2 * len(walls)) for i in (0, 1)]
    fr = c.post(f"/api/projects/{pid}/cabinets", json={"kind": "fridge", "sku": "G646GBB031", "center_xz": mid, "yaw_rad": math.pi / 2, "snap": False}).json()["placement"]
    left = c.post(f"/api/projects/{pid}/cabinets/{fr['placement_id']}/beside", json={"kind": "drawer", "side": -1}).json()["placement"]
    right = c.post(f"/api/projects/{pid}/cabinets/{fr['placement_id']}/beside", json={"kind": "drawer", "side": 1}).json()["placement"]
    o, yaw = fr["center_xz"], fr["yaw_rad"]
    a0, b0 = _along(left, o, yaw), _along(right, o, yaw)
    fit = c.get("/api/cabinet/fit?kind=fridge&sku=Z386GBB281").json()["outer_mm"]
    r = c.put(f"/api/projects/{pid}/cabinets/{fr['placement_id']}/appliance", json={"sku": "Z386GBB281", "resize": True})
    assert r.status_code == 200, r.text
    now = _pls(c, pid)
    assert now[fr["placement_id"]]["cab"]["outer_mm"] == fit
    half = (fr["cab"]["outer_mm"]["w"] - fit["w"]) / 2000
    assert abs(_along(now[left["placement_id"]], o, yaw) - (a0 + half)) < 1e-6
    assert abs(_along(now[right["placement_id"]], o, yaw) - (b0 - half)) < 1e-6
    app = next(q for q in now.values() if q.get("in_cab") == fr["placement_id"])
    assert app["verdict"] == "fit"


def test_oven_cabinet_inside_can_be_edited_and_too_big_is_refused(env):
    c, home, _ = env
    pid = home()
    walls = c.get(f"/api/projects/{pid}/room").json()["walls"]
    mid = [sum(v for w in walls for v in (w["start"][i], w["end"][i])) / (2 * len(walls)) for i in (0, 1)]
    ov = c.post(f"/api/projects/{pid}/cabinets", json={"kind": "oven_tall", "center_xz": mid, "yaw_rad": math.pi / 2, "snap": False}).json()["placement"]
    r = c.patch(f"/api/projects/{pid}/cabinets/{ov['placement_id']}", json={"inside_mm": {"w": 600, "h": 620}})
    assert r.status_code == 200, r.text
    cab = _pls(c, pid)[ov["placement_id"]]["cab"]
    assert cab["outer_mm"]["w"] == 636 and cab["parts"]["niche_h"] == 620 and cab["outer_mm"]["h"] == ov["cab"]["outer_mm"]["h"]
    r = c.patch(f"/api/projects/{pid}/cabinets/{ov['placement_id']}", json={"inside_mm": {"h": 5000}})
    assert r.status_code in (400, 422)


def test_matching_heights_never_breaks_the_install_spec_of_the_product_inside(env):
    c, home, _ = env
    pid = home()
    walls = c.get(f"/api/projects/{pid}/room").json()["walls"]
    mid = [sum(v for w in walls for v in (w["start"][i], w["end"][i])) / (2 * len(walls)) for i in (0, 1)]
    yaw = math.pi / 2
    dw = _put(c, pid, "dishwasher", mid, yaw, sku="DUE6BGE")
    tall = c.post(f"/api/projects/{pid}/cabinets/{dw['placement_id']}/beside", json={"kind": "base", "side": 1}).json()["placement"]
    c.patch(f"/api/projects/{pid}/cabinets/{tall['placement_id']}", json={"outer_mm": {"h": 1000}})
    r = c.post(f"/api/projects/{pid}/cabinets/even", json={"ids": [dw["placement_id"], tall["placement_id"]], "what": "h"})
    assert r.status_code == 200, r.text
    now = _pls(c, pid)
    app = next(q for q in now.values() if q.get("in_cab") == dw["placement_id"])
    assert app["verdict"] != "no_fit"
    if now[dw["placement_id"]]["cab"]["outer_mm"]["h"] != 1000:
        assert dw["placement_id"] in r.json()["kept"]
