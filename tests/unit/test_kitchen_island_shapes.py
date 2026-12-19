"""실제 다각형·선택 가전·예약 식탁으로 여러 아일랜드 외곽을 만든다."""
from collections import Counter
from copy import deepcopy
import math

import pytest

from core.models import Room


def options(polygon,**kw):
    from core.island_shapes import variant_options
    return variant_options(polygon,**kw)


def test_large_zone_offers_multiple_real_sizes_and_shapes_without_using_home_area_as_kitchen_area():
    polygon=[[0,0],[8,0],[8,7],[0,7]]
    got=options(polygon,house_area_m2=66)
    assert {x["island_shape"] for x in got}=={"rectangle","waterfall","l_return","dining_recess","peninsula"}
    assert {x["island_variant"] for x in got}=={"compact","standard","generous"}
    assert max(x["island_size_mm"][0] for x in got)>=3000
    assert len({tuple(x["island_size_mm"]) for x in got})>=3
    assert got==options(polygon,house_area_m2=149)


def test_equal_area_different_proportions_give_different_size_options_and_shape_filter_is_explicit():
    narrow=options([[0,0],[12,0],[12,3.5],[0,3.5]])
    wide=options([[0,0],[7,0],[7,6],[0,6]])
    assert narrow!=wide
    assert not any(x["island_shape"]=="l_return" for x in narrow)
    only=options([[0,0],[8,0],[8,7],[0,7]],shapes=["waterfall"])
    assert only and all(x["island_shape"]=="waterfall" for x in only)


def test_target_growth_changes_storage_instead_of_selected_appliances():
    from core.kitchen_design import island_program
    items={"sink":{"w":800,"d":600},"dishwasher":{"w":615,"d":620,"h":880,"sku":"DW"},
           "cooktop":{"w":780,"d":600,"h":910,"sku":"LG"}}
    before=deepcopy(items)
    compact=island_program("mixed",items,shape="rectangle",target_size_mm=[2000,900])
    generous=island_program("mixed",items,shape="rectangle",target_size_mm=[4200,1200])
    assert generous["w"]>compact["w"] and generous["w"]>=4200
    for program in (compact,generous):
        assert Counter(m["sku"] for m in program["modules"] if m.get("sku"))==Counter(["DW","LG"])
        assert next(m for m in program["modules"] if m.get("sku")=="DW")["w"]==615
        assert next(m for m in program["modules"] if m.get("sku")=="LG")["w"]==780
        assert all(m["w"]<=900 for m in program["modules"] if not m.get("sku") and m["role"]!="sink")
    assert items==before


def test_new_dining_recess_reserves_real_knee_depth_and_individual_seat_width():
    from core.kitchen_design import island_program
    got=island_program("storage",{},seating=4,shape="dining_recess",target_size_mm=[3000,1200])
    assert got["w"]>=4*610 and got["knee_depth_mm"]>=381
    assert got["seating_clearance_mm"]>=1118 and got["seating"]==4


@pytest.fixture
def island_env(tmp_path):
    from core.service import Service
    room=Room.model_validate({"walls":[{"wall_id":"w1","start":[0,0],"end":[8,0],"thickness_m":.1,
                                       "scanned":{"length_m":8,"height_m":2.7}}],
                              "floor":[[0,0],[8,0],[8,7],[0,7]]})
    return Service(storage=tmp_path/"st"),room,{"scene_state":{"placements":[]}},("w1",{"finishes":{"countertops":[]}})


def build(env,shape="rectangle",size=(2400,1000),**kw):
    from core.kitchen_island import build as generate
    service,room,project,wall_plan=env
    apps=kw.pop("apps",{})
    spec={"island_function":"storage","island_shape":shape,"island_variant":"standard","island_size_mm":list(size),
          "scope":"kitchen","zone_id":"z","area":[room.floor],**kw}
    return generate(service,room,project,spec,apps,wall_plan)


@pytest.mark.parametrize("shape",["rectangle","waterfall","l_return","dining_recess"])
def test_build_generates_actual_shape_geometry_and_reports_actual_outer_size(island_env,shape):
    result=build(island_env,shape,size=(3000,1800) if shape=="l_return" else (3000,1100),island_seating=2 if shape=="dining_recess" else 0)
    assert result is not None
    assert result["shape"]==shape and result["variant"]=="standard"
    assert result["actual_size_mm"][0]>=3000
    placed=[x for x in island_env[2]["scene_state"]["placements"] if x.get("cab")]
    assert placed and all(x["cab"]["parts"].get("island") for x in placed)
    assert result["outline_m"]
    if shape=="waterfall":
        parts=[p for x in placed for p in x["cab"].get("worktop_extension_parts",[]) if p["name"].startswith("waterfall")]
        assert len(parts)==2 and all(p["box"][1]==0 and p["box"][4]>=880 for p in parts)
    elif shape=="l_return":
        assert len({round(x["yaw_rad"]%math.pi,3) for x in placed})>=2
        from core.kitchen_area import poly_area
        xs,zs=zip(*result["outline_m"])
        assert poly_area(result["outline_m"])<(max(xs)-min(xs))*(max(zs)-min(zs))*.9
    elif shape=="dining_recess":
        assert len(result["seating_bays"])==2
        assert all(b["depth_mm"]>=381 and b["width_mm"]>=610 and b["clear_height_mm"]>=686 for b in result["seating_bays"])


def test_island_links_the_existing_dishwasher_selected_for_reuse(island_env):
    sku = "DUB61TBE"
    apps = {"dishwasher": {"sku": sku}}
    assert build(island_env, size=(3000, 1050), island_function="sink", apps=apps)
    scene = island_env[2]["scene_state"]
    original = next(x for x in scene["placements"] if x["sku"] == sku)
    original.pop("in_cab")
    original["cab_made"] = False
    original["center_xz"] = [1.0, 5.0]
    scene["placements"] = [original]
    result = build(island_env, size=(3000, 1050), island_function="sink", apps=apps,
                   reuse_ids=[original["placement_id"]])
    assert result
    units = [x for x in scene["placements"] if x["sku"] == sku]
    assert units == [original]
    assert original["in_cab"] in result["placement_ids"]


def test_generous_variant_is_physically_larger_than_compact(island_env):
    service,room,_,wall_plan=island_env
    a=(service,room,{"scene_state":{"placements":[]}},wall_plan)
    b=(service,room,{"scene_state":{"placements":[]}},wall_plan)
    small=build(a,size=(1500,700),island_variant="compact")
    large=build(b,size=(3300,1200),island_variant="generous")
    assert small and large
    assert large["actual_size_mm"][0]>small["actual_size_mm"][0]+1500
    assert large["actual_size_mm"][1]>small["actual_size_mm"][1]+300


def test_reserved_separate_table_and_pullout_space_are_never_occupied(island_env):
    service,room,project,wall_plan=island_env
    before=deepcopy(project)
    reserved={"table_polygon_m":[[0,0],[8,0],[8,7],[0,7]],"clearance_polygons_m":[]}
    assert build(island_env,dining_reservation=reserved) is None
    assert project==before


def test_peninsula_shape_without_a_real_connection_is_rejected(island_env):
    assert build(island_env,"peninsula") is None


def test_cooktop_and_dishwasher_models_keep_dimensions_and_working_aisle(island_env):
    service,room,project,wall_plan=island_env
    apps={"dishwasher":{"sku":"DUE5BGL2E"},"cooktop":{"sku":"BEI3HRBLE"}}
    result=build(island_env,"rectangle",size=(4200,1100),island_function="mixed",apps=apps)
    assert result is not None
    products=[x for x in project["scene_state"]["placements"] if x.get("in_cab")]
    assert Counter(x["sku"] for x in products)==Counter(["DUE5BGL2E","BEI3HRBLE"])
    for product in products:
        dims=service.catalog.get(product["sku"]).product_dims_mm
        assert product["size_m"]==[getattr(dims,a)/1000 for a in "whd"]
    assert result["aisle_mm"]>=1190
    assert all(x.get("utility_moved") for x in products if x["sku"]=="DUE5BGL2E")


@pytest.mark.parametrize("shape",["dining_recess","l_return"])
def test_seat_knee_void_and_chair_pullout_do_not_intersect_actual_island_parts(island_env,shape):
    from worker.glb import boxes_for_room
    from recommender.pose import overlaps,rect
    result=build(island_env,shape,size=(3000,2000) if shape=="l_return" else (3000,1100),island_seating=4)
    assert result is not None
    service,room,project,_=island_env
    bodies=boxes_for_room(room,project["scene_state"])
    actual=[b for b in bodies if b.get("extras",{}).get("placement_id") in result["placement_ids"]]
    assert actual
    for bay in result["seating_bays"]:
        assert bay["chair_clearance_polygon_m"]
        for b in actual:
            if b["center"][1]-b["size"][1]/2>=.686 or b["center"][1]+b["size"][1]/2<=0:
                continue
            poly=rect((b["center"][0],b["center"][2]),b["yaw"],b["size"][0],b["size"][2])
            assert not overlaps(poly,bay["polygon_m"]),(shape,b["name"],bay)
            assert not overlaps(poly,bay["chair_clearance_polygon_m"]),(shape,b["name"],bay)


def test_waterfall_stone_sides_are_exported_as_real_full_height_parts(island_env):
    from worker.glb import boxes_for_room
    result=build(island_env,"waterfall",size=(3000,1000))
    assert result
    boxes=boxes_for_room(island_env[1],island_env[2]["scene_state"])
    sides=[b for b in boxes if "waterfall" in b["name"]]
    assert len(sides)==2
    assert all(b["size"][1]>=.88 and b["center"][1]-b["size"][1]/2==pytest.approx(0) for b in sides)


def test_only_reserved_chair_pullout_can_reject_a_separate_table(island_env):
    from recommender.pose import overlaps
    first=build(island_env,"rectangle",size=(2400,1000))
    assert first
    # 실제 table body는 영역 밖에 있고, 요청받은 의자 인출/통행 예약만 선택 영역 전체를 차지한다.
    service,room,_project,wall_plan=island_env
    env=(service,room,{"scene_state":{"placements":[]}},wall_plan)
    reservation={"table_polygon_m":[[20,20],[21,20],[21,21],[20,21]],"clearance_polygons_m":[room.floor]}
    assert build(env,dining_reservation=reservation) is None


def test_module_manifest_reports_actual_created_storage_depth(island_env):
    result=build(island_env,"rectangle",size=(3000,1200))
    assert result
    cabinets=[p for p in island_env[2]["scene_state"]["placements"] if p.get("island") and p.get("cab")]
    assert len(result["modules"])==len(cabinets)
    for module,cabinet in zip(result["modules"],cabinets):
        assert [module[k] for k in "whd"]==[cabinet["cab"]["outer_mm"][k] for k in "whd"]


@pytest.mark.parametrize("side",["l","r"])
def test_peninsula_actual_top_connects_to_the_wall_kitchen_without_changing_body_models(island_env,side):
    from recommender.runs import frame,from_s
    from core.kitchen_area import _seg_dist
    from recommender.pose import rect
    from worker.glb import boxes_for_room
    service,room,project,wall_plan=island_env
    cfg=service._run_cfg({"preset":"base_drawer3"},None,None)
    fr=frame(service._wall_info(room,"w1",project))
    start=1710 if side=="l" else 8000-1710-600
    x={"placement_id":"wall_existing","sku":"decor:cab_base","cab":cfg,
       "center_xz":from_s(fr,start+300,314),"yaw_rad":fr["yaw"],"size_m":[.6,.91,.6],"base_m":0,
       "wall_id":"w1","kind":"decor","verdict":"unknown","reasons":[]}
    project["scene_state"]["placements"].append(x)
    before=deepcopy(x)
    result=build(island_env,"peninsula",size=(1800,700),peninsula={"side":side,"len":1800})
    assert result is not None and result["peninsula"]
    assert next(p for p in project["scene_state"]["placements"] if p["placement_id"]=="wall_existing")["size_m"]==before["size_m"]
    boxes=boxes_for_room(room,project["scene_state"])
    def top_polygons(ids):
        return [rect((b["center"][0],b["center"][2]),b["yaw"],b["size"][0],b["size"][2]) for b in boxes
                if b.get("extras",{}).get("placement_id") in ids and
                   (b.get("extras",{}).get("cabinet_role")=="top" or b.get("extras",{}).get("worktop_extension"))]
    wall=top_polygons({"wall_existing"});pen=top_polygons(set(result["placement_ids"]))
    assert wall and pen
    distance=min(_seg_dist(p,b[i],b[(i+1)%len(b)]) for a in pen for b in wall for p in a for i in range(len(b)))
    assert distance<1e-6, distance


def test_real_l_shape_fits_concave_zone_even_when_its_bounding_rectangle_does_not(island_env):
    from core.kitchen_area import foot,polygon_inside,near_or_in
    polygon=[[1.49,0],[6.51,0],[6.51,3.43],[4.18,3.43],[4.18,4.57],[1.49,4.57]]
    result=build(island_env,"l_return",size=(3000,1800),area=[polygon])
    assert result is not None
    for p in island_env[2]["scene_state"]["placements"]:
        assert polygon_inside(foot(p),polygon)
    xs,zs=zip(*result["outline_m"])
    assert not all(near_or_in(p,polygon,0) for p in ((min(xs),min(zs)),(max(xs),min(zs)),(max(xs),max(zs)),(min(xs),max(zs))))


def test_real_internal_wall_cannot_be_ignored_by_the_island_walkway(island_env):
    service,room,project,wall_plan=island_env
    raw=room.model_dump(mode="json")
    raw["walls"].append({"wall_id":"partition","start":[0,3],"end":[8,3],"thickness_m":.1,
                          "scanned":{"length_m":8,"height_m":2.4}})
    env=(service,Room.model_validate(raw),project,wall_plan)
    assert build(env,"rectangle",size=(2400,1000)) is None
