"""선택 영역의 실면적·가구 인원·식탁 예약을 먼저 계산하는 계약."""
import copy
import math

import pytest

from core.models import Room, Product


def room():
    return Room.model_validate({"walls": [{"wall_id": "w1", "start": [0, 0], "end": [8, 0],
                                          "scanned": {"length_m": 8, "height_m": 2.4}}],
                               "floor": [[0, 0], [8, 0], [8, 6], [0, 6]]})


def context(people="unknown", area=None, polygon=None):
    from core.kitchen_context import planning_context
    profile = {"people": people}
    if area is not None:
        profile["area_m2"] = area
    return planning_context(room(), {"scene_state": {"home": {"profile": profile}}},
                            {"zone_id": "chosen", "polygon_m": polygon or room().floor})


def test_actual_concave_kitchen_area_is_not_its_bounding_box_or_other_zones():
    c = context("3인", 84, [[0, 0], [6, 0], [6, 2], [2, 2], [2, 5], [0, 5]])
    assert c["kitchen"]["area_m2"] == 18
    assert c["kitchen"]["pyeong"] == pytest.approx(18 / 3.305785124, abs=.01)
    assert c["house"]["area_m2"] == 84 and c["house"]["source"] == "user"
    assert c["house"]["confirmed"] is True
    assert c["household"]["people_count"] == 3


def test_scan_floor_area_and_four_plus_are_not_confirmed_exact_values():
    c = context("4인 이상")
    assert c["house"]["source"] == "room_floor" and c["house"]["confirmed"] is False
    assert c["household"]["people_count"] is None
    assert c["household"]["minimum_people"] == 4
    assert c["household"]["confirmed_count"] is False
    assert context()["household"]["minimum_people"] is None
    r = room().model_copy(update={"floor": [], "floors": []})
    from core.kitchen_context import planning_context
    assert planning_context(r, {}, None)["house"]["area_m2"] is None


def product(sku, liters, width=700, status="ACTIVE", demo=False):
    return Product.model_validate({"sku": sku, "name": f"냉장고 {liters}L", "category": "refrigerator", "zone_fit": ["kitchen"],
        "install_type": "freestanding", "product_dims_mm": {"w": width, "h": 1800, "d": 700},
        "source_url": "https://www.lge.co.kr/refrigerators/" + sku, "source_checked_at": "2026-12-08",
        "sale_status": status, "demo_only": demo})


def test_family_recommendations_are_deterministic_fit_first_and_never_mutate_models():
    from core.kitchen_context import recommend_appliances
    products = [product("small", 350), product("family", 650), product("wide", 850, 6000),
                product("old", 700, status="DISCONTINUED"), product("fake", 700, demo=True)]
    before = copy.deepcopy(products)
    c = context("4인 이상", 84)
    got = recommend_appliances(products, c, [{"ranges_mm": [[0, 2400]]}])
    assert got[0]["sku"] == "family"
    assert got[0]["label"] == "인원수 기반 추천"
    assert {x["sku"] for x in got} == {"small", "family"}
    assert all(x["status"] == "check" and x["reasons"] for x in got)
    assert products == before
    assert recommend_appliances(products[:2], context(), [{"ranges_mm": [[0, 2400]]}])[0]["label"] == "공간 기준 추천"


def test_table_reservation_contains_full_chair_clearance_and_avoids_concave_gaps():
    from core.kitchen_dining import reservations
    from core.kitchen_area import polygon_inside
    poly = [[0, 0], [8, 0], [8, 3], [4, 3], [4, 6], [0, 6]]
    got = reservations(poly, 4)
    assert got
    assert all(polygon_inside(p, poly, tol=0) for r in got for p in [r["table_polygon_m"], *r["clearance_polygons_m"]])
    assert all(r["source"] == "planning_default" and r["confirmed"] is False for r in got)
    assert not reservations([[0, 0], [1, 0], [1, 1], [0, 1]], 4)


def test_table_reservation_never_overlaps_body_or_its_operation_space():
    from core.kitchen_dining import reservations, overlap
    obstacle = [[0, 0], [5, 0], [5, 3.1], [0, 3.1]]
    got = reservations(room().floor, 4, obstacles=[obstacle])
    assert got
    assert all(not overlap(p, obstacle) for r in got for p in [r["table_polygon_m"], *r["clearance_polygons_m"]])


def test_walking_paths_route_around_virtual_dining_reservation():
    from core.kitchen_design import movement_review
    table = [[3, 1], [5, 1], [5, 4], [3, 4]]
    result = movement_review(room(), [], {"sink": [1, 2.5], "cooktop": [7, 2.5]}, extra_obstacles=[table])
    route = result["work_routes"][0]
    assert route["reachable"] and route["length_m"] > 6
    from core.kitchen_area import in_poly
    assert not any(in_poly(p, table) for p in route["path"])


def test_display_frames_and_internal_lights_share_export_materials():
    from worker.glb import _cabinet_material
    cab = {"parts": {"display": True, "internal_light": True}, "finish": {"handle": "steel"}}
    assert _cabinet_material(cab, "frame")["color"] == "#1F1F1F"
    assert _cabinet_material(cab, "light")["material"]["emissive"] == "#FFD6A0"


def test_distinct_island_geometry_survives_dedup_and_function_representatives():
    from core.service_plans import PlanMixin
    from recommender.layout_score import signature
    candidates=[]
    walls=[{"wall_id":"w1","roles":["tall","sink","cooktop"]}]
    for f,function in enumerate(("storage","sink","cooktop","mixed")):
        for shape in ("rectangle","waterfall","l_return"):
            for i,variant in enumerate(("compact","standard","generous")):
                candidates.append({"id":f"{function}-{shape}-{variant}","layout":"island","walls":walls,
                    "spec":{"island_function":function,"island_shape":shape,"island_variant":variant},
                    "island":{"shape":shape,"actual_size_mm":[1500+i*900,1000]},
                    "assessment":{"rank_key":[1,0,0,0,f*10+i,0],"installation":{"status":"check"}}})
    assert len({signature(c) for c in candidates})==36
    chosen=PlanMixin._plan_pick(candidates)
    assert len(chosen)<=24
    assert {(c["spec"]["island_shape"],c["spec"]["island_function"]) for c in chosen} == {
        (s,f) for s in ("rectangle","waterfall","l_return") for f in ("storage","sink","cooktop","mixed")}
    assert any(c["spec"]["island_variant"]=="generous" for c in chosen)


def test_plan_budget_checks_every_shape_function_and_size_before_extra_walls():
    from core.service_plans import PlanMixin, MAX_PLAN_ATTEMPTS
    from core.island_shapes import variant_options
    planner=PlanMixin()
    polygon=[[0,0],[8,0],[8,7],[0,7]]
    shapes=["rectangle","waterfall","l_return","peninsula"]
    functions=["storage","sink","cooktop","mixed"]
    base=[{"layout":"straight","walls":[{"wall_id":"w1","roles":["sink"]}]}]
    got=planner._functional_specs(None,{},base,["w1","w2","w3","w4"],
        {"fridges":[{"sku":"FRIDGE"}],"dishwasher":{"sku":"DW"},"cooktop":{"sku":"COOK"}},functions,0,
        polygon=polygon,shapes=shapes,context={"kitchen":{"area_m2":56}},dining_mode="separate")
    expected={(o["island_shape"],f,o["island_variant"]) for o in variant_options(polygon,shapes=shapes)
              for f in (["storage"] if o["island_shape"]=="peninsula" else functions)}
    actual={(s["island_shape"],s["island_function"],s["island_variant"]) for s in got if s.get("island_shape")}
    assert actual==expected
    assert len(got)<=MAX_PLAN_ATTEMPTS


@pytest.mark.parametrize("reverse,swing",[(False,"right"),(True,"left"),(False,None)])
def test_dining_keeps_door_sweep_on_the_correct_side_for_either_wall_direction(reverse,swing):
    from core.kitchen_dining import obstacles_for,reservations,overlap
    raw=room().model_dump()
    raw["floor"]=[[0,0],[4,0],[4,4],[0,4]]
    raw["walls"][0].update(start=[0,4] if reverse else [0,0],end=[0,0] if reverse else [0,4])
    raw["openings"]=[{"opening_id":"entry","type":"door","wall_id":"w1","offset_m":.2 if reverse else 2.8,
        "width_m":1,"height_m":2.1,"swing":swing}]
    r=Room.model_validate(raw)
    sweep=[[0,2.8],[1,2.8],[1,3.8],[0,3.8]]
    obstacles=obstacles_for(r,{"placements":[]})
    assert any(overlap(p,sweep) for p in obstacles)
    got=reservations(r.floor,4,obstacles=obstacles)
    assert got
    assert all(not overlap(p,sweep) for d in got for p in d["clearance_polygons_m"])


def test_non_island_layout_is_rejected_before_building_when_island_dining_requested():
    from core.service_layouts import LayoutMixin
    result,project=LayoutMixin._try_spec(object(),None,{},
        {"scope":"kitchen","dining_mode":"island","layout":"straight","walls":[{"wall_id":"w1","roles":[]}]},{})
    assert not result["ok"] and project is None
    assert result["issues"][0]["code"]=="dining_seating"


def test_dining_reserves_model_door_projection_beyond_the_generic_work_aisle():
    from core.kitchen_dining import obstacles_for
    from core.kitchen_area import in_poly
    model=product("FR",650).model_copy(update={"door_swing_mm":1200})
    p={"sku":"FR","placement_id":"app","center_xz":[3,.35],"size_m":[.7,1.8,.7],"yaw_rad":math.pi/2,"base_m":0}
    obstacles=obstacles_for(room(),{"placements":[p]},product_lookup=lambda sku:model)
    assert any(in_poly([3,1.6],o) for o in obstacles)
