"""고른 제품에 맞춘 맞춤장: 공식 기준이 없는 모델도 몸체 + LG 설치가이드 여유가 들어가게 장 크기를 잡는다.
판정은 그대로 (공식 기준이 없으면 '판정 불가'). 장 크기만 제품에 맞춘다."""
import json
from pathlib import Path

import pytest
from core.models import Product
from recommender.cabinet import interior, normalize
from recommender.cabinet_fit import size_bay
from recommender.runs import preset_cfg

ITEMS = json.loads((Path(__file__).resolve().parents[2] / "data/catalog/products.json").read_text(encoding="utf-8"))["products"]


def prod(sku, **dims):
    p = Product.model_validate(next(x for x in ITEMS if x["sku"] == sku))
    return p.model_copy(update={"product_dims_mm": p.product_dims_mm.model_copy(update=dims)}) if dims else p


def inside(cab):
    return {a: interior(cab)[a] for a in "whd"}


def test_fridge_cabinet_takes_the_fridge_width_and_depth():
    cab = size_bay(normalize(preset_cfg("bay_fridge")), prod("G646GBB031"))  # 914×1860×709, 옆 4·위 9
    assert inside(cab)["w"] == 922 and inside(cab)["d"] == 709 and inside(cab)["h"] >= 1869
    assert cab["outer_mm"]["w"] == 958 and cab["outer_mm"]["h"] == 2300  # 높이는 위 수납장을 줄여 맞춘다


def test_microwave_cabinet_niche_fits_body_plus_clearance():
    cab = size_bay(normalize(preset_cfg("bay_oven")), prod("MW23FDI"))  # 476×272×369 + 옆 100·위 200·뒤 100
    got = inside(cab)
    assert got["w"] == 676 and got["h"] >= 472 and got["d"] >= 469
    assert cab["outer_mm"]["d"] == 600  # 키큰장 줄 깊이는 줄이지 않는다


def test_dishwasher_cabinet_keeps_counter_height_and_depth():
    cab = size_bay(normalize(preset_cfg("bay_dishwasher")), prod("DUE6BGE"))  # 598×815×567
    assert inside(cab)["w"] == 598
    assert cab["outer_mm"]["h"] == 910 and cab["outer_mm"]["d"] == 600  # 하부장 줄 높이·깊이는 그대로


def test_tv_wall_grows_only_when_the_tv_is_bigger():
    small = size_bay(normalize(preset_cfg("tvwall")), prod("OLED65C5ENA"))
    assert small["outer_mm"] == normalize(preset_cfg("tvwall"))["outer_mm"]
    big = size_bay(normalize(preset_cfg("tvwall")), prod("OLED65C5ENA", w=2100, h=1700))
    assert inside(big)["w"] >= 2100 and inside(big)["h"] >= 1700


def test_cooktop_base_is_left_to_the_official_cutout():
    base = normalize(preset_cfg("bay_cooktop"))
    sku = next(x["sku"] for x in ITEMS if x["category"] == "cooktop" and x.get("product_dims_mm", {}).get("w"))
    assert size_bay(base, prod(sku)) == base


def test_unknown_body_size_leaves_the_cabinet_alone():
    base = normalize(preset_cfg("bay_oven"))
    assert size_bay(base, prod("MW23FDI", w=None)) == base


def test_new_cabinet_with_a_ruleless_product_is_sized_to_it(env):
    c, home, s = env
    pid = home()
    r = c.post(f"/api/projects/{pid}/cabinets", json={"kind": "oven_tall", "sku": "MW23FDI", "center_xz": [2.0, 2.0]})
    assert r.status_code == 200, r.text
    cab = r.json()["placement"]
    assert inside(cab["cab"])["w"] == 676
    pls = c.get(f"/api/projects/{pid}").json()["scene_state"]["placements"]
    assert any(x.get("in_cab") == cab["placement_id"] and x["sku"] == "MW23FDI" for x in pls)


def test_fit_size_preview_matches_the_placed_cabinet(env):
    c, home, s = env
    pid = home()
    size = c.get("/api/cabinet/fit", params={"kind": "fridge", "sku": "G646GBB031"})
    assert size.status_code == 200, size.text
    placed = c.post(f"/api/projects/{pid}/cabinets", json={"kind": "fridge", "sku": "G646GBB031", "center_xz": [2.0, 2.0]}).json()["placement"]
    assert size.json()["outer_mm"] == placed["cab"]["outer_mm"]


def test_fit_size_refuses_a_product_that_does_not_go_in_that_cabinet(env):
    c, _home, _s = env
    assert c.get("/api/cabinet/fit", params={"kind": "fridge", "sku": "MW23FDI"}).status_code == 422


def test_deleting_only_the_cabinet_leaves_the_product_standing(env):
    c, home, s = env
    pid = home()
    cab = c.post(f"/api/projects/{pid}/cabinets", json={"kind": "oven_tall", "sku": "MW23FDI", "center_xz": [2.0, 2.0]}).json()["placement"]
    app = next(x for x in c.get(f"/api/projects/{pid}").json()["scene_state"]["placements"] if x.get("in_cab") == cab["placement_id"])
    r = c.delete(f"/api/projects/{pid}/placements/{cab['placement_id']}", params={"keep_inside": True})
    assert r.status_code == 200, r.text
    pls = c.get(f"/api/projects/{pid}").json()["scene_state"]["placements"]
    left = next(x for x in pls if x["placement_id"] == app["placement_id"])
    assert "in_cab" not in left and not any(x.get("cab") for x in pls)


def test_deleting_the_cabinet_without_the_flag_still_takes_its_product(env):
    c, home, s = env
    pid = home()
    cab = c.post(f"/api/projects/{pid}/cabinets", json={"kind": "oven_tall", "sku": "MW23FDI", "center_xz": [2.0, 2.0]}).json()["placement"]
    c.delete(f"/api/projects/{pid}/placements/{cab['placement_id']}")
    assert not c.get(f"/api/projects/{pid}").json()["scene_state"]["placements"]


def test_emptied_cabinet_keeps_its_size_when_another_product_goes_in(env):
    c, home, s = env
    pid = home()
    cab = c.post(f"/api/projects/{pid}/cabinets", json={"kind": "oven_tall", "sku": "MW23FDI", "center_xz": [2.0, 2.0]}).json()["placement"]
    cid = cab["placement_id"]
    c.put(f"/api/projects/{pid}/cabinets/{cid}/appliance", json={"sku": None, "resize": False})
    c.patch(f"/api/projects/{pid}/cabinets/{cid}", json={"outer_mm": {"w": 720}})
    r = c.put(f"/api/projects/{pid}/cabinets/{cid}/appliance", json={"sku": "MLJ32ERS", "resize": False})
    assert r.status_code == 200, r.text
    now = next(x for x in c.get(f"/api/projects/{pid}").json()["scene_state"]["placements"] if x["placement_id"] == cid)
    assert now["cab"]["outer_mm"]["w"] == 720
    r = c.put(f"/api/projects/{pid}/cabinets/{cid}/appliance", json={"sku": "MLJ32ERS", "resize": True})
    now = next(x for x in c.get(f"/api/projects/{pid}").json()["scene_state"]["placements"] if x["placement_id"] == cid)
    assert inside(now["cab"])["w"] == 727  # 527 + 옆 100 × 2: '이 제품에 맞추기'를 누르면 그 제품 크기로


_spec = __import__("importlib.util").util.spec_from_file_location(
    "home_utility_fixture", Path(__file__).resolve().parents[1] / "integration/test_home_utility.py")
_home = __import__("importlib.util").util.module_from_spec(_spec)
_spec.loader.exec_module(_home)
env = _home.env


def _back(x):
    import math
    fx, fz = math.cos(x["yaw_rad"]), math.sin(x["yaw_rad"])  # 장 정면 방향 (service_cabinet._uf)
    return [round(x["center_xz"][0] - fx * x["size_m"][2] / 2, 3), round(x["center_xz"][1] - fz * x["size_m"][2] / 2, 3)]


def test_changing_cabinet_depth_keeps_its_back_on_the_wall(env):
    c, home, s = env
    pid = home()
    cab = c.post(f"/api/projects/{pid}/cabinets", json={"kind": "appliance_tall", "sku": "W2520WZNM", "center_xz": [2.0, 2.0], "yaw_rad": 1.2}).json()["placement"]
    cid, back = cab["placement_id"], _back(cab)
    c.put(f"/api/projects/{pid}/cabinets/{cid}/appliance", json={"sku": "SC5GMR80S", "resize": True})
    now = next(x for x in c.get(f"/api/projects/{pid}").json()["scene_state"]["placements"] if x["placement_id"] == cid)
    assert now["size_m"][2] < cab["size_m"][2] and _back(now) == back
    c.patch(f"/api/projects/{pid}/cabinets/{cid}", json={"outer_mm": {"d": 950}})
    now = next(x for x in c.get(f"/api/projects/{pid}").json()["scene_state"]["placements"] if x["placement_id"] == cid)
    assert now["size_m"][2] == 0.95 and _back(now) == back


# 지예 12-17: 이 모델에 설치 여유 값이 없으면 장 안에 딱 붙어 보였다. 같은 몸체 LG 모델의 공식 여유를 빌려 쓴다
def test_model_without_clearance_borrows_it_from_the_same_body_model():
    from recommender.cabinet_fit import borrow_need
    peers = [prod(x["sku"]) for x in ITEMS if x["category"] == "wash_tower"]
    need = borrow_need(prod("WL2521EGNR"), peers)  # 700×1890×830, 여유 정보 없음
    assert need == {"w": 800, "h": 2000, "d": 880}  # W2520WZNM(같은 몸체)의 LG 설치 공간


def test_model_with_its_own_clearance_keeps_it():
    from recommender.cabinet_fit import borrow_need
    assert borrow_need(prod("W2520WZNM"), []) is None


def test_without_a_same_body_model_the_smallest_clearance_of_its_kind_is_used():
    from recommender.cabinet_fit import borrow_need
    peers = [prod("W2520WZNM"), prod("WL2521EGNR")]
    need = borrow_need(prod("WL2521EGNR", w=690), peers)  # 같은 몸체가 없으면 같은 종류에서 가장 작은 여유
    assert need == {"w": 790, "h": 2000, "d": 880}


def test_cabinet_for_a_model_without_clearance_leaves_room_around_it(env):
    c, home, s = env
    pid = home()
    size = c.get("/api/cabinet/fit", params={"kind": "appliance_tall", "sku": "WL2521EGNR"}).json()
    assert size["inside_mm"] == {"w": 800, "h": 2000, "d": 880}


def test_product_sits_off_the_cabinet_back_by_its_back_clearance(env):
    import math
    c, home, s = env
    pid = home()
    cab = c.post(f"/api/projects/{pid}/cabinets", json={"kind": "appliance_tall", "sku": "WL2521EGNR", "center_xz": [2.0, 2.0], "yaw_rad": 0.0}).json()["placement"]
    app = next(x for x in c.get(f"/api/projects/{pid}").json()["scene_state"]["placements"] if x.get("in_cab") == cab["placement_id"])
    inner_back = cab["center_xz"][0] - cab["size_m"][2] / 2 + cab["cab"]["parts"].get("back", 0) / 1000
    app_back = app["center_xz"][0] - app["size_m"][2] / 2
    assert math.isclose(app_back - inner_back, 0.05, abs_tol=1e-6)  # 뒤 여유 50 mm (880 - 830)


# 지예 12-17: 3D에서 장 끝을 끌어 폭·깊이를 바꾸면 잡지 않은 쪽은 그대로다. 그래서 치수와 함께 새 가운데를 보낸다
def test_dragging_a_cabinet_end_sends_size_and_center_together(env):
    c, home, s = env
    pid = home()
    cab = c.post(f"/api/projects/{pid}/cabinets", json={"kind": "appliance_tall", "sku": "W2520WZNM", "center_xz": [2.0, 2.0], "yaw_rad": 0.0}).json()["placement"]
    cid = cab["placement_id"]
    r = c.patch(f"/api/projects/{pid}/cabinets/{cid}", json={"outer_mm": {"w": 936}, "center_xz": [2.0, 2.05]})
    assert r.status_code == 200, r.text
    pls = c.get(f"/api/projects/{pid}").json()["scene_state"]["placements"]
    now = next(x for x in pls if x["placement_id"] == cid)
    app = next(x for x in pls if x.get("in_cab") == cid)
    assert now["cab"]["outer_mm"]["w"] == 936 and now["center_xz"] == [2.0, 2.05]
    assert abs(app["center_xz"][1] - 2.05) < 1e-6  # 장 안 가전도 장 가운데를 따라간다


# 지예 12-17: 냉장고 장 옆에 서랍장·키큰장 같은 장을 붙여 한 세트로 (그룹으로 묶여 같이 움직인다)
def test_cabinet_beside_lines_up_and_joins_one_set(env):
    import math
    c, home, s = env
    pid = home()
    walls = c.get(f"/api/projects/{pid}/room").json()["walls"]
    mid = [sum(v for w in walls for v in (w["start"][i], w["end"][i])) / (2 * len(walls)) for i in (0, 1)]  # 집 가운데쯤
    fr = c.post(f"/api/projects/{pid}/cabinets", json={"kind": "fridge", "center_xz": mid, "yaw_rad": 0.0, "snap": False}).json()["placement"]
    fid = fr["placement_id"]
    r = c.post(f"/api/projects/{pid}/cabinets/{fid}/beside", json={"kind": "tall", "side": 1})
    assert r.status_code == 200, r.text
    tall = r.json()["placement"]
    # 키큰장은 냉장고 장과 높이·깊이를 맞추고, 오른쪽(폭 축 +)에 딱 붙는다
    assert tall["cab"]["outer_mm"]["h"] == fr["cab"]["outer_mm"]["h"] and tall["cab"]["outer_mm"]["d"] == fr["cab"]["outer_mm"]["d"]
    u = (math.cos(-math.pi / 2), math.sin(-math.pi / 2))
    gap = (tall["center_xz"][0] - fr["center_xz"][0]) * u[0] + (tall["center_xz"][1] - fr["center_xz"][1]) * u[1]
    assert abs(gap - (fr["size_m"][0] + tall["size_m"][0]) / 2) < 1e-6
    # 서랍장(하부)은 깊이가 달라도 뒷면을 맞춘다. 같은 세트에 들어간다
    r2 = c.post(f"/api/projects/{pid}/cabinets/{fid}/beside", json={"kind": "drawer", "side": -1})
    assert r2.status_code == 200, r2.text
    dr = r2.json()["placement"]
    f = (1.0, 0.0)  # yaw 0: 정면이 +x, 뒷면은 그 반대쪽
    back = lambda x: (x["center_xz"][0] * f[0] + x["center_xz"][1] * f[1]) - x["size_m"][2] / 2
    assert abs(back(dr) - back(fr)) < 1e-6
    assert dr["cab"]["outer_mm"]["d"] == fr["cab"]["outer_mm"]["d"]  # 붙인 장은 깊이(앞면)도 맞춘다 (지예 12-17)
    wall = c.post(f"/api/projects/{pid}/cabinets/{fid}/beside", json={"kind": "wall", "side": -1}).json()["placement"]
    # 상부장도 기준 장 깊이를 따르고 뒷면을 맞춘다: 앞면이 기준 장과 한 줄 (지예 12-17)
    assert wall["cab"]["outer_mm"]["d"] == fr["cab"]["outer_mm"]["d"] and abs(back(wall) - back(fr)) < 1e-6
    from recommender.cabinet import KINDS
    lone = c.post(f"/api/projects/{pid}/cabinets", json={"kind": "wall"}).json()  # 빈 자리를 서버가 고른다
    assert "placement" in lone, lone
    lone = lone["placement"]
    under = c.post(f"/api/projects/{pid}/cabinets/{lone['placement_id']}/beside", json={"kind": "drawer", "side": 1}).json()
    assert "placement" in under, under
    under = under["placement"]
    assert under["cab"]["outer_mm"]["d"] == KINDS["drawer"]["outer"][2]  # 따로 단 상부장 옆 바닥 장은 상부장 얕은 깊이를 따르지 않는다
    groups = c.get(f"/api/projects/{pid}").json()["scene_state"]["groups"]
    sets = sorted(sorted(g["ids"]) for g in groups)
    assert sets == sorted([sorted([fid, tall["placement_id"], dr["placement_id"], wall["placement_id"]]), sorted([lone["placement_id"], under["placement_id"]])])


# 지예 12-17: 장 없이 벽에 붙여도 설치 여유만큼 띄운다. 값이 없는 모델은 같은 몸체·같은 종류 LG 모델 값을 빌려 자리만 잡는다
def test_borrowed_clearance_fills_only_the_missing_sides():
    from recommender.cabinet_fit import borrowed_clearances
    got = borrowed_clearances([prod(x["sku"]) for x in ITEMS if x["category"] == "wash_tower"])
    assert "WL2521EGNR" in got and got["WL2521EGNR"]["back"] > 0
    known = next(x["sku"] for x in ITEMS if x["category"] == "wash_tower" and (x.get("clearance_mm") or {}).get("back"))
    assert known not in got  # LG가 값을 낸 모델은 그대로


@pytest.mark.parametrize("sku", ["WL2521EGNR", "S834MEE111", "Z323MEF"])  # 세탁류 50 mm · 값 없는 프리스탠딩 냉장고 · 값 없는 빌트인 김치
def test_snapping_to_a_wall_leaves_the_placement_back_gap(env, sku):
    import math
    c, home, s = env
    pid = home()
    walls = c.get(f"/api/projects/{pid}/room").json()["walls"]
    w = max(walls, key=lambda q: math.dist(q["start"], q["end"]))
    mid = [(w["start"][i] + w["end"][i]) / 2 for i in (0, 1)]
    allw = [v for q in walls for v in (q["start"], q["end"])]
    cen = [sum(p[i] for p in allw) / len(allw) for i in (0, 1)]
    at = [mid[i] + (cen[i] - mid[i]) * 0.15 for i in (0, 1)]  # 벽 가까이
    pl = c.post(f"/api/projects/{pid}/placements", json={"sku": sku, "center_xz": at, "yaw_rad": 0.0}).json()["placement"]
    item = next(x for x in c.get("/api/catalog", params={"q": sku}).json() if x["sku"] == sku)
    gap = item["place_clearance_mm"]["back"]
    assert gap > 0 and item["clearance_mm"]["back"] in (None, 0) or item["clearance_mm"]["back"] < gap  # 카탈로그 값은 그대로
    ax = (w["end"][0] - w["start"][0], w["end"][1] - w["start"][1])
    dist = abs((pl["center_xz"][0] - w["start"][0]) * ax[1] - (pl["center_xz"][1] - w["start"][1]) * ax[0]) / math.hypot(*ax)
    assert dist - pl["size_m"][2] / 2 - (w.get("thickness_m") or 0.1) / 2 >= gap / 1000 - 1e-6


def test_builtin_appliance_cabinet_attaches_empty_and_takes_a_product(env):
    """붙이기 탭의 빌트인 장(지예 12-17): 빈 가전 장으로 붙고, 거기에 식기세척기를 넣을 수 있다."""
    c, home, s = env
    pid = home()
    walls = c.get(f"/api/projects/{pid}/room").json()["walls"]
    allw = [v for q in walls for v in (q["start"], q["end"])]
    mid = [sum(p[i] for p in allw) / len(allw) for i in (0, 1)]
    fr = c.post(f"/api/projects/{pid}/cabinets", json={"kind": "fridge", "center_xz": mid}).json()["placement"]
    r = c.post(f"/api/projects/{pid}/cabinets/{fr['placement_id']}/beside", json={"kind": "dishwasher", "side": 1})
    assert r.status_code == 200, r.text
    dw = r.json()["placement"]
    assert dw["cab"]["kind"] == "dishwasher" and not dw["cab"].get("sku")
    assert dw["cab"]["outer_mm"]["d"] == fr["cab"]["outer_mm"]["d"]
    sku = next(x["sku"] for x in ITEMS if x["category"] == "dishwasher" and "built" in (x.get("install_type") or ""))
    put = c.put(f"/api/projects/{pid}/cabinets/{dw['placement_id']}/appliance", json={"sku": sku, "resize": True})
    assert put.status_code == 200, put.text


def test_new_wall_cabinet_takes_its_height_on_create(env):
    """정면도에서 높이를 정해 놓는 상부장 (지예 12-17): 만들 때 밑면 높이를 받는다. 바닥 장은 높이를 받지 않는다."""
    c, home, s = env
    pid = home()
    walls = c.get(f"/api/projects/{pid}/room").json()["walls"]
    allw = [v for q in walls for v in (q["start"], q["end"])]
    mid = [sum(p[i] for p in allw) / len(allw) for i in (0, 1)]
    r = c.post(f"/api/projects/{pid}/cabinets", json={"kind": "wall", "center_xz": mid, "base_mm": 1600, "snap": False})
    assert r.status_code == 200, r.text
    pl = r.json()["placement"]
    assert pl["cab"]["base_mm"] == 1600 and abs(pl["base_m"] - 1.6) < 1e-6
    r = c.post(f"/api/projects/{pid}/cabinets", json={"kind": "drawer", "center_xz": mid, "base_mm": 500, "snap": False})
    assert r.status_code == 422


# 지예 12-17: 같은 쪽에 두 번 붙이면 겹쳤다. 이미 붙은 장 다음으로 간다. 문 없는 오픈 칸도 붙인다
def test_attaching_twice_on_one_side_goes_past_the_first(env):
    import math
    c, home, _ = env
    pid = home()
    walls = c.get(f"/api/projects/{pid}/room").json()["walls"]
    mid = [sum(v for w in walls for v in (w["start"][i], w["end"][i])) / (2 * len(walls)) for i in (0, 1)]  # 집 가운데쯤
    fr = c.post(f"/api/projects/{pid}/cabinets", json={"kind": "fridge", "center_xz": mid, "yaw_rad": math.pi / 2, "snap": False}).json()["placement"]
    a = c.post(f"/api/projects/{pid}/cabinets/{fr['placement_id']}/beside", json={"kind": "drawer", "side": -1}).json()["placement"]
    b = c.post(f"/api/projects/{pid}/cabinets/{fr['placement_id']}/beside", json={"kind": "base", "side": -1, "parts": {"style": "open"}}).json()
    assert "placement" in b, (b, fr["center_xz"], fr["size_m"], a["center_xz"], a["size_m"])
    b = b["placement"]
    u = (math.cos(fr["yaw_rad"] - math.pi / 2), math.sin(fr["yaw_rad"] - math.pi / 2))
    at = lambda x: x["center_xz"][0] * u[0] + x["center_xz"][1] * u[1]
    assert abs((at(a) - at(b)) - (a["size_m"][0] + b["size_m"][0]) / 2) < 1e-6  # 서랍장 왼쪽에 딱 붙는다
    assert b["cab"]["parts"]["style"] == "open" and b["cab"]["outer_mm"]["d"] == fr["cab"]["outer_mm"]["d"]


def test_new_cabinet_joins_the_set_in_one_save(env):
    """정면도에서 놓은 장: 만들기와 세트 넣기를 한 번에 (12-17 운영에서 일곱 번 중 두 번 세트에 안 들어갔다)"""
    import math
    c, home, _ = env
    pid = home()
    walls = c.get(f"/api/projects/{pid}/room").json()["walls"]
    mid = [sum(v for w in walls for v in (w["start"][i], w["end"][i])) / (2 * len(walls)) for i in (0, 1)]
    fr = c.post(f"/api/projects/{pid}/cabinets", json={"kind": "fridge", "center_xz": mid, "yaw_rad": math.pi / 2, "snap": False}).json()["placement"]
    a = c.post(f"/api/projects/{pid}/cabinets/{fr['placement_id']}/beside", json={"kind": "drawer", "side": -1}).json()["placement"]
    u = (math.cos(fr["yaw_rad"] - math.pi / 2), math.sin(fr["yaw_rad"] - math.pi / 2))
    at = [fr["center_xz"][i] + u[i] * (fr["size_m"][0] / 2 + 0.4) for i in (0, 1)]
    r = c.post(f"/api/projects/{pid}/cabinets", json={"kind": "wall", "center_xz": at, "yaw_rad": fr["yaw_rad"], "snap": False,
                                                     "join": fr["placement_id"]}).json()
    new = r["placement"]["placement_id"]
    groups = c.get(f"/api/projects/{pid}").json()["scene_state"]["groups"]
    assert any(set(g["ids"]) == {fr["placement_id"], a["placement_id"], new} for g in groups), groups


def test_wall_cabinet_beside_tall_one_lines_up_with_its_top(env):
    """상부장 위 끝은 세트에서 가장 높은 장 위 끝에 맞춘다 (지예 12-17)"""
    import math
    c, home, _ = env
    pid = home()
    walls = c.get(f"/api/projects/{pid}/room").json()["walls"]
    mid = [sum(v for w in walls for v in (w["start"][i], w["end"][i])) / (2 * len(walls)) for i in (0, 1)]
    fr = c.post(f"/api/projects/{pid}/cabinets", json={"kind": "fridge", "center_xz": mid, "yaw_rad": math.pi / 2, "snap": False}).json()["placement"]
    w = c.post(f"/api/projects/{pid}/cabinets/{fr['placement_id']}/beside", json={"kind": "wall", "side": -1}).json()["placement"]
    top = lambda x: (x["cab"].get("base_mm") or 0) + x["cab"]["outer_mm"]["h"]
    assert top(w) == top(fr), (top(w), top(fr))


def test_appliance_cabinet_beside_starts_from_the_product(env):
    """빌트인 가전 장을 붙일 때 넣을 제품을 주면 그 제품 설치 규격 크기로 만들고 넣는다 (지예 12-17)"""
    import math
    c, home, _ = env
    pid = home()
    walls = c.get(f"/api/projects/{pid}/room").json()["walls"]
    mid = [sum(v for w in walls for v in (w["start"][i], w["end"][i])) / (2 * len(walls)) for i in (0, 1)]
    fr = c.post(f"/api/projects/{pid}/cabinets", json={"kind": "fridge", "center_xz": mid, "yaw_rad": math.pi / 2, "snap": False}).json()["placement"]
    sku = next(x["sku"] for x in ITEMS if x["category"] == "dishwasher" and "built" in (x.get("install_type") or ""))
    fit = c.get(f"/api/cabinet/fit?kind=dishwasher&sku={sku}").json()["outer_mm"]
    r = c.post(f"/api/projects/{pid}/cabinets/{fr['placement_id']}/beside", json={"kind": "dishwasher", "side": -1, "sku": sku}).json()
    dw = r["placement"]
    assert dw["cab"]["outer_mm"] == fit
    pls = c.get(f"/api/projects/{pid}").json()["scene_state"]["placements"]
    assert any(q.get("in_cab") == dw["placement_id"] and q["sku"] == sku for q in pls)
