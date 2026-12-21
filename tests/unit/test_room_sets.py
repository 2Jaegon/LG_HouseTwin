"""방마다 벽면 맞춤가구 세트: 침실 붙박이장·드레스룸, 현관 신발장, 세탁실, 거실 (docs/specs/wall-run.md '방마다 세트')."""
import pytest

from recommender.areas import room_for, wall_side
from recommender.cabinet import KINDS, interior, normalize
from recommender.runs import fit_set, layout, preset_cfg, presets, sets_for

WALL = {"wall_id": "w0", "start": (0.0, 0.0), "end": (3.0, 0.0), "thickness_m": 0.1, "inward_hint": (1.5, 1.5), "openings": []}


def empty_lay(wall=WALL):
    return layout(wall, {"start_mm": {"base": 0, "wall": 0}, "rows": {"base": [], "wall": []}}, {})


def widths(out):
    return [m["outer_mm"]["w"] for m in out["rows"]["base"]]


# ---- 프리셋·종류 ----

def test_room_presets_use_public_ikea_sizes_and_say_where_they_came_from():
    data = presets()
    assert data["sources"]["ikea_pax"]["url"].startswith("https://www.ikea.com/")
    by = data["by_id"]
    rooms = {p["room"] for p in data["presets"]}
    assert {"bedroom", "entrance", "utility"} <= rooms
    hang = by["wardrobe_hang"]
    assert hang["source"] == "ikea_pax" and hang["body_mm"] == {"w": 1000, "d": 580, "h": 2010}
    assert hang["options"]["w"] == [500, 750, 1000] and hang["options"]["h"] == [2010, 2360]
    shoe = by["shoe_tall"]
    assert shoe["source"] == "ikea_pax" and shoe["body_mm"]["d"] == 350
    assert by["laundry_tall"]["source"] == "ikea_metod" and by["laundry_tall"]["body_mm"] == {"w": 600, "d": 600, "h": 2000}


def test_pax_frames_stand_on_the_floor_so_the_body_is_the_whole_height():
    c = normalize(preset_cfg("wardrobe_hang"))
    assert c["outer_mm"] == {"w": 1000, "h": 2010, "d": 580}
    assert c["parts"]["toe_kick"] == 0


@pytest.mark.parametrize("style", ["hanger", "hanger2", "shoe", "rail", "rail2"])
def test_tall_takes_wardrobe_and_shoe_styles(style):
    c = normalize({"kind": "tall", "parts": {"style": style}})
    assert c["parts"]["style"] == style


def test_appliance_tall_hosts_laundry_styler_and_shoe_care_with_storage_above():
    k = KINDS["appliance_tall"]
    assert set(k["host"]) == {"wash_tower", "washer", "dryer", "washer_dryer", "styler", "shoe_care"}
    assert k["band"] == "tall"
    c = normalize({"kind": "appliance_tall", "outer_mm": {"w": 800, "h": 2300, "d": 900}, "parts": {"upper_h": 350}})
    assert interior(c) == {"w": 764, "h": 1950, "d": 891, "source": "designed"}


def test_every_room_set_uses_known_presets():
    data = presets()
    for s in data["starters"]:
        assert s["room"] in {"kitchen", "living", "bedroom", "entrance", "utility"}
        for it in s["items"]:
            for pid in it["stretch"] if isinstance(it, dict) else [it]:
                assert pid in data["by_id"], (s["id"], pid)
    assert [s["id"] for s in sets_for("bedroom")][0] == "wardrobe"
    assert {s["id"] for s in sets_for("bedroom")} >= {"wardrobe", "dressroom", "wardrobe_styler"}
    assert sets_for("utility")[0]["id"] == "laundry"
    assert sets_for("entrance")[0]["id"] == "shoes"
    assert sets_for("kitchen") == []  # 주방은 배치안·자동 채우기로


# ---- 세트 맞추기 ----

def test_wardrobe_fills_the_wall_with_pax_widths():
    out = fit_set(empty_lay(), "wardrobe", ceiling_mm=None)
    assert widths(out) == [1000, 1000, 1000]
    assert [m["s_mm"] for m in out["rows"]["base"]] == [0, 1000, 2000]
    assert all(m["outer_mm"]["h"] == 2010 for m in out["rows"]["base"])  # 천장을 모르면 낮은 프레임
    assert out["rows"]["wall"] == [] and out["reason"] is None
    # 같은 모양만 늘어놓지 않는다 (옷봉·2단 옷봉·서랍을 돌려 가며)
    assert len({m["preset"] for m in out["rows"]["base"]}) == 3


def test_leftover_is_the_smallest_the_widths_allow():
    lay = empty_lay({**WALL, "end": (2.6, 0.0)})
    out = fit_set(lay, "wardrobe", ceiling_mm=None)
    assert sum(widths(out)) == 2500 and all(w in (500, 750, 1000) for w in widths(out))


def test_tall_frame_only_when_the_ceiling_has_room():
    assert fit_set(empty_lay(), "wardrobe", ceiling_mm=2369)["rows"]["base"][0]["outer_mm"]["h"] == 2010
    assert fit_set(empty_lay(), "wardrobe", ceiling_mm=2370)["rows"]["base"][0]["outer_mm"]["h"] == 2360


def test_low_ceiling_shortens_the_storage_above_an_appliance_bay():
    """천장이 낮으면 가전 칸 위 수납장을 줄인다 (가전 자리 높이는 그대로)."""
    bay = fit_set(empty_lay(), "laundry", ceiling_mm=2250)["rows"]["base"][0]
    assert bay["preset"] == "bay_laundry"
    assert bay["outer_mm"]["h"] == 2240 and bay["parts"] == {"upper_h": 290}
    assert "parts" not in fit_set(empty_lay(), "laundry", ceiling_mm=2400)["rows"]["base"][0]


def test_bay_that_cannot_shrink_enough_keeps_its_size():
    bay = fit_set(empty_lay(), "laundry", ceiling_mm=1900)["rows"]["base"][0]
    assert bay["outer_mm"]["h"] == 2300 and "parts" not in bay


def test_set_does_not_cross_a_door_and_takes_the_longer_side():
    wall = {**WALL, "end": (4.0, 0.0), "openings": [{"opening_id": "d1", "type": "door", "wall_id": "w0", "offset_m": 1.0,
                                                    "width_m": 0.9, "height_m": 2.1}]}
    out = fit_set(empty_lay(wall), "wardrobe", ceiling_mm=None)
    mods = out["rows"]["base"]
    assert mods and all(m["s_mm"] >= 1900 for m in mods)
    assert sum(widths(out)) == 2000


def test_too_short_wall_makes_no_set_and_says_why():
    out = fit_set(empty_lay({**WALL, "end": (0.4, 0.0)}), "wardrobe", ceiling_mm=None)
    assert out["rows"] == {"base": [], "wall": []} and "짧" in out["reason"]


def test_fixed_module_keeps_its_size_and_storage_fills_the_rest():
    out = fit_set(empty_lay(), "laundry", ceiling_mm=None)
    mods = out["rows"]["base"]
    assert mods[0]["preset"] == "bay_laundry"
    assert all(m["preset"] == "laundry_tall" for m in mods[1:]) and len(mods) >= 2
    assert sum(widths(out)) <= 3000


def test_tv_wall_keeps_the_tv_base_in_the_middle():
    lay = empty_lay({**WALL, "end": (4.0, 0.0)})
    out = fit_set(lay, "tvwall", ceiling_mm=None)
    mods = out["rows"]["base"]
    tv = next(m for m in mods if m["preset"] == "tv_base_1800")
    centre = tv["s_mm"] + tv["outer_mm"]["w"] / 2
    assert abs(centre - 2000) <= 60
    assert any(m["s_mm"] < tv["s_mm"] for m in mods) and any(m["s_mm"] > tv["s_mm"] for m in mods)


def test_unknown_set_is_rejected():
    with pytest.raises(ValueError):
        fit_set(empty_lay(), "nope", ceiling_mm=None)


# ---- 벽이 어느 방인지 ----

BED = {"zone_id": "z1", "purpose": "bedroom", "name": "안방", "polygon_m": [[0, 0], [3, 0], [3, 3], [0, 3]]}
HALL = {"zone_id": "z2", "purpose": "living", "name": "거실", "polygon_m": [[0, -4], [3, -4], [3, 0], [0, 0]]}


def test_wall_side_finds_the_zone_and_faces_into_it():
    side = wall_side((0.0, 0.0), (3.0, 0.0), [BED])
    assert side["purpose"] == "bedroom" and side["zone_id"] == "z1"
    assert side["inward"][1] > 0
    below = wall_side((0.0, 0.0), (3.0, 0.0), [HALL])
    assert below["purpose"] == "living" and below["inward"][1] < 0


def test_wall_between_two_zones_faces_the_bedroom():
    assert wall_side((0.0, 0.0), (3.0, 0.0), [HALL, BED])["purpose"] == "bedroom"


def test_wall_with_no_zone_has_no_side():
    assert wall_side((0.0, 10.0), (3.0, 10.0), [BED, HALL]) is None


@pytest.mark.parametrize("purpose,name,room", [("bedroom", "안방", "bedroom"), ("utility", "다용도실", "utility"),
                                               ("veranda", "앞 베란다", "utility"), ("entrance", "현관", "entrance"),
                                               ("living", "거실", "living"), ("kitchen", "주방", "kitchen"),
                                               ("other", "드레스룸", "bedroom"), ("other", "욕실", None),
                                               ("room", "작은방", "bedroom"), ("dressroom", "드레스룸", "bedroom"),
                                               ("laundry", "세탁실", "utility"), ("dining", "식당", "kitchen"),
                                               ("bathroom", "욕실", None)])
def test_room_for_zone(purpose, name, room):
    assert room_for(purpose, name) == room


# ---- 3D 부재 (웹 cabinet.js와 worker가 같은지는 test_worker_cabinet_parts가 본다) ----

def parts_of(cfg):
    from worker.cabinet_parts import cabinet_layout
    return cabinet_layout(normalize(cfg))


def roles(res, role):
    return [p for p in res["parts"] if p["role"] == role]


def test_wardrobe_has_a_rail_under_the_hat_shelf_behind_doors():
    res = parts_of(preset_cfg("wardrobe_hang"))
    (rod,), (shelf,) = roles(res, "rod"), roles(res, "shelf")
    assert rod["box"][4] < shelf["box"][1]  # 옷봉은 선반 아래
    assert rod["box"][0] < -450 and rod["box"][3] > 450  # 안쪽 폭 전체
    assert len(roles(res, "front")) == 2 and len(roles(res, "handle")) == 2  # 100 cm 폭은 두 짝
    narrow = parts_of({**preset_cfg("wardrobe_hang"), "outer_mm": {"w": 500, "h": 2010, "d": 580}})
    assert len(roles(narrow, "front")) == 1


def test_double_rail_and_open_dressroom():
    assert len(roles(parts_of(preset_cfg("wardrobe_double")), "rod")) == 2
    open_ = parts_of(preset_cfg("dress_rail2"))
    assert len(roles(open_, "rod")) == 2 and roles(open_, "front") == [] and roles(open_, "handle") == []


def test_shoe_cabinet_has_many_shelves_behind_doors():
    res = parts_of(preset_cfg("shoe_tall"))
    assert len(roles(res, "shelf")) == 7 and len(roles(res, "front")) == 2


def test_appliance_bay_is_open_below_with_doors_above():
    res = parts_of(preset_cfg("bay_laundry"))
    assert res["cavity"][4] == 2300 - 350 and res["cavity"][1] == 0
    assert {p["name"] for p in roles(res, "front")} == {"upper_door1", "upper_door2"}


# ---- 가전 칸: LG 빌트인 공식 기준이 없어 몸체 + 설치가이드 여유로만 본다 ----

def prod(sku):
    import json
    from pathlib import Path
    from core.models import Product
    items = json.loads((Path(__file__).resolve().parents[2] / "data/catalog/products.json").read_text(encoding="utf-8"))["products"]
    return Product.model_validate(next(p for p in items if p["sku"] == sku))


def test_bay_is_sized_from_body_plus_lg_guide_clearance_but_not_called_fit():
    from recommender.cabinet_fit import judge, size_bay
    wt = prod("W2520WZNM")  # 700×1890×830, 옆 50·위 110·뒤 50
    cab = size_bay(normalize(preset_cfg("bay_laundry")), wt)
    assert {a: interior(cab)[a] for a in "whd"} == {"w": 800, "h": 2000, "d": 880}
    assert cab["outer_mm"]["h"] == 2300 and cab["parts"]["upper_h"] == 300
    r = judge(wt, cab, None)
    assert r["verdict"] == "unknown"  # 빌트인 매입은 LG 공식 기준이 없다
    assert r["clearance"] == {"need_mm": {"w": 800, "h": 2000, "d": 880}, "known": True, "fits": True}
    assert "설치가이드" in r["summary"]


def test_bay_smaller_than_body_plus_clearance_is_no_fit():
    from recommender.cabinet_fit import judge
    r = judge(prod("W2520WZNM"), normalize(preset_cfg("bay_laundry")), None)
    assert r["verdict"] == "no_fit" and r["clearance"]["fits"] is False
    assert "폭" in r["summary"] and "36" in r["summary"]


def test_styler_verified_directional_clearance_sizes_bay_without_approving_enclosure():
    from recommender.cabinet_fit import judge, size_bay
    st = prod("SC5GMR80S")
    cab = size_bay(normalize(preset_cfg("bay_styler")), st)
    assert {a: interior(cab)[a] for a in "whd"} == {"w": 670, "h": 1990, "d": 670}
    r = judge(st, cab, None)
    assert r["verdict"] == "unknown"  # clearance evidence is not built-in enclosure approval
    assert r["clearance"] == {"need_mm": {"w": 670, "h": 1990, "d": 670}, "known": True, "fits": True}


def test_styler_without_clearance_says_to_check_on_site():
    from core.models import Clearance
    from recommender.cabinet_fit import judge, size_bay
    st = prod("SC5GMR80S").model_copy(update={"clearance_mm": Clearance()})
    cab = size_bay(normalize(preset_cfg("bay_styler")), st)
    assert {a: interior(cab)[a] for a in "whd"} == {"w": 600, "h": 1965, "d": 620}
    r = judge(st, cab, None)
    assert r["verdict"] == "unknown" and r["clearance"]["known"] is False
    assert "설치 여유" in r["summary"] and "확인" in r["summary"]


def test_bay_without_public_dims_does_not_say_it_fits():
    from recommender.cabinet_fit import judge, size_bay
    wt = prod("W2520WZNM")
    wt = wt.model_copy(update={"product_dims_mm": wt.product_dims_mm.model_copy(update={"w": None})})
    r = judge(wt, size_bay(normalize(preset_cfg("bay_laundry")), prod("W2520WZNM")), None)
    assert r["verdict"] == "unknown" and r["clearance"]["fits"] is None
    assert "들어가요" not in r["summary"] and "치수" in r["summary"]


def test_wall_between_hall_and_small_room_faces_the_room():
    room = {**BED, "zone_id": "z9", "purpose": "room", "name": "작은방"}
    assert wall_side((0.0, 0.0), (3.0, 0.0), [HALL, room])["zone_id"] == "z9"


# ---- 누른 쪽 (하우니 포인터·맞춤가구 벽 고르기, 지예 12-21 '주방에서 골랐는데 방 벽으로') ----

KIT = {"zone_id": "z3", "purpose": "kitchen", "name": "주방", "polygon_m": [[0, -4], [3, -4], [3, 0], [0, 0]]}


def test_wall_between_kitchen_and_room_takes_the_side_that_was_clicked():
    assert wall_side((0.0, 0.0), (3.0, 0.0), [BED, KIT])["purpose"] == "bedroom"  # 모르면 예전 순위
    kit = wall_side((0.0, 0.0), (3.0, 0.0), [BED, KIT], toward=(1.5, -0.25))
    assert kit["zone_id"] == "z3" and kit["inward"][1] < 0
    bed = wall_side((3.0, 0.0), (0.0, 0.0), [BED, KIT], toward=(1.5, 0.25))  # 벽 방향이 거꾸로여도
    assert bed["zone_id"] == "z1" and bed["inward"][1] > 0


def test_clicked_side_without_a_zone_still_faces_that_way():
    side = wall_side((0.0, 0.0), (3.0, 0.0), [BED], toward=(1.5, -0.25))
    assert side["zone_id"] is None and side["purpose"] is None and side["inward"][1] < 0


def test_point_on_the_wall_line_does_not_pick_a_side():
    assert wall_side((0.0, 0.0), (3.0, 0.0), [BED, KIT], toward=(1.5, 0.005))["purpose"] == "bedroom"


# ---- 하우니 맞춤장: 가전 칸을 한쪽 끝에, 남은 벽은 고른 장으로 (pack_wall) ----

LONG = {**WALL, "end": (4.0, 0.0)}


def test_pack_puts_the_appliance_bay_at_the_left_end_and_fills_the_rest():
    from recommender.runs import pack_wall
    out = pack_wall(empty_lay(LONG), [{"preset": "bay_fridge", "w": 958, "app": {"sku": "X"}}], ["tall_pantry"], 2400)
    base = out["rows"]["base"]
    assert base[0] == {"preset": "bay_fridge", "s_mm": 0.0, "app": {"sku": "X"}}  # 가전 칸 크기는 서버가 그 모델로 다시 잰다
    rest = base[1:]
    assert rest and all(m["preset"] == "tall_pantry" for m in rest)
    assert rest[0]["s_mm"] == 958 and sum(m["outer_mm"]["w"] for m in rest) <= 4000 - 958
    assert out["rows"]["wall"] == [] and out["reason"] is None


def test_pack_at_the_right_end_and_upper_cabinets_over_the_base_row():
    from recommender.runs import pack_wall
    out = pack_wall(empty_lay(LONG), [{"preset": "bay_fridge", "w": 958}], ["base_drawer3", "base_door"], 2400, at="right", upper="wall_door")
    base, wall = out["rows"]["base"], out["rows"]["wall"]
    fr = base[-1]
    assert fr["preset"] == "bay_fridge" and fr["s_mm"] == pytest.approx(4000 - 958)
    assert all(m["s_mm"] + m["outer_mm"]["w"] <= fr["s_mm"] + 0.5 for m in base[:-1])
    assert [(m["s_mm"], m["outer_mm"]["w"]) for m in wall] == [(m["s_mm"], m["outer_mm"]["w"]) for m in base[:-1]]
    assert all(m["preset"] == "wall_door" and 1500 + m["outer_mm"]["h"] + 10 <= 2400 for m in wall)


def test_pack_says_why_when_the_bays_do_not_fit():
    from recommender.runs import pack_wall
    out = pack_wall(empty_lay(), [{"preset": "bay_fridge", "w": 2000}, {"preset": "bay_oven", "w": 1200}], ["tall_pantry"], 2400)
    assert out["rows"]["base"] == [] and "3,200" in out["reason"]


def test_pack_with_nothing_to_fill_keeps_only_the_bays():
    from recommender.runs import pack_wall
    out = pack_wall(empty_lay(LONG), [{"preset": "bay_fridge", "w": 958}], [], 2400)
    assert [m["preset"] for m in out["rows"]["base"]] == ["bay_fridge"]


def test_pack_leaves_room_between_the_corner_and_the_bay_when_asked():
    # 냉장고 문이 110° 열리려면 옆 벽과 떨어져야 한다 (bay.py door_l·door_r). 그만큼 띄우고 남은 장을 줄인다
    from recommender.runs import pack_wall
    left = pack_wall(empty_lay(LONG), [{"preset": "bay_fridge", "w": 958}], ["tall_pantry"], 2400, pad=93)
    assert left["rows"]["base"][0]["s_mm"] == 93 and left["rows"]["base"][1]["s_mm"] == 93 + 958
    assert max(m["s_mm"] + m.get("outer_mm", {"w": 958})["w"] for m in left["rows"]["base"]) <= 4000 + 0.5
    right = pack_wall(empty_lay(LONG), [{"preset": "bay_fridge", "w": 958}], ["tall_pantry"], 2400, at="right", pad=93)
    assert right["rows"]["base"][-1]["s_mm"] == pytest.approx(4000 - 93 - 958)
    assert pack_wall(empty_lay(), [{"preset": "bay_fridge", "w": 2950}], [], 2400, pad=93)["reason"]  # 띄울 자리까지 모자라면 이유


def test_pack_puts_upper_cabinets_over_counter_height_bays_but_not_over_tall_ones():
    from recommender.runs import pack_wall
    out = pack_wall(empty_lay(LONG), [{"preset": "bay_fridge", "w": 958}, {"preset": "bay_dishwasher", "w": 600, "_low": True}],
                    ["base_door"], 2400, upper="wall_door")
    base, wall = out["rows"]["base"], out["rows"]["wall"]
    assert all("_low" not in m and "_up" not in m for m in base)
    dw = next(m for m in base if m["preset"] == "bay_dishwasher")
    assert any(w["s_mm"] == dw["s_mm"] for w in wall)  # 식기세척기 칸 위에는 상부장
    assert not any(w["s_mm"] == base[0]["s_mm"] for w in wall)  # 냉장고 칸 위에는 없다
