
import math
from types import SimpleNamespace

import pytest

from recommender.appliance_motion import motion_applicable, motion_checks
from recommender.appliance_operation import operation_checks

APP={"sku":"QA-MOTION", "placement_id":"product", "center_xz":(0,0), "yaw_rad":math.pi/2, "size_m":(.6,.8,.6)}
ROOM=[[( -3.,-3.),(3.,-3.),(3.,3.),(-3.,3.)]]
PART={"id":"door", "kind":"door","label":"문", "height":(0,800), "bounds":[-400,400,300,800],
      "frames":[(0,90,0,800,[[-400,300],[400,300],[400,800],[-400,800]])],
      "furniture_bounds":[(-400,400,300,800)], "opened":[(0,800,[[-400,300],[400,300],[400,800],[-400,800]])]}
MODEL={"parts":[PART],"errors":[]}

def box(id,kind,x1,x2,z1,z2):
    return {"id":id,"label":id,"kind":kind,"y0":0,"y1":1.,"poly":[(x1,z1),(x2,z1),(x2,z2),(x1,z2)]}

@pytest.mark.parametrize("kind",["wall","cabinet","appliance","island"])
@pytest.mark.parametrize("turn,sign",[(0,1),(math.pi,-1)])
def test_clipping_has_sampled_depth_and_product_direction(kind,turn,sign):
    app={**APP,"yaw_rad":APP["yaw_rad"]+turn}
    xs=sorted((.375*sign,.475*sign))
    zs=sorted((.3*sign,.6*sign))
    checks=motion_checks(app,SimpleNamespace(category="refrigerator"),[box("side-target",kind,*xs,*zs)],MODEL)
    [row]=checks
    assert row["obstacle_id"]=="side-target" and row["direction"]=="right" and row["sample_range"]==[0,90]
    assert row["status"]=="blocked" and row["overlap_mm"]==25.

def test_open_passage_and_work_keep_numeric_deficit_and_obstacle():
    island=box("island","island",-.9,.9,1.1,1.6)
    for turn in (0,math.pi):
        direction=1 if turn==0 else -1
        placed=box("island","island",-.9,.9,*sorted((1.1*direction,1.6*direction)))
        rows=operation_checks({**APP,"yaw_rad":APP["yaw_rad"]+turn},MODEL,[placed],ROOM,600)
        by_code={x["code"]:x for x in rows}
        assert set(by_code)=={"appliance_work_space","appliance_open_passage"}
        assert all(row["short_mm"]==300 and row["obstacle_id"]==island["id"] for row in rows)

def test_open_passage_begins_at_the_side_wall_instead_of_extending_through_it():
    floor = [[(-.42, -3.), (3., -3.), (3., 3.), (-.42, 3.)]]
    assert operation_checks(APP, MODEL, [], floor, 600) == []
    island = box("island", "island", -.42, .95, 1.1, 1.6)
    checks = operation_checks(APP, MODEL, [island], floor, 600)
    assert {check["code"] for check in checks} == {"appliance_work_space", "appliance_open_passage"}

def test_open_passage_stops_at_the_side_wall_when_the_floor_extends_under_it():
    floor = [[(-.5, -3.), (3., -3.), (3., 3.), (-.5, 3.)]]
    side = box("side", "wall", -.5, -.42, -3., 3.)
    assert operation_checks(APP, MODEL, [side], floor, 600) == []
    opposing = box("opposing", "wall", -.42, 3., 1.1, 1.2)
    checks = operation_checks(APP, MODEL, [side, opposing], floor, 600)
    assert {check["code"] for check in checks} == {"appliance_work_space", "appliance_open_passage"}


def test_unmeasured_door_or_lid_has_pending_setup_and_never_a_made_up_distance():
    for category in ("dishwasher","wine_cellar","microwave","styler","shoe_care","humidifier","water_purifier"):
        product=SimpleNamespace(category=category)
        assert motion_applicable(product)
        [row]=motion_checks(APP,product,[],None)
        assert row["status"]=="check" and row["code"]=="appliance_motion_unconfirmed"
        assert "need_mm" not in row
    assert not motion_applicable(SimpleNamespace(category="cooktop"))



def test_fixed_side_obstacle_changes_product_direction_after_a_half_turn():
    obstacle=box("fixed-wall","wall",.375,.475,-1,1)
    before=motion_checks(APP,SimpleNamespace(category="refrigerator"),[obstacle],MODEL)[0]
    after=motion_checks({**APP,"yaw_rad":APP["yaw_rad"]+math.pi},
                        SimpleNamespace(category="refrigerator"),[obstacle],MODEL)[0]
    assert (before["direction"],after["direction"])==("right","left")
    assert before["part_label"]==after["part_label"]=="문"

def test_scanned_cabinet_uses_edited_coordinates_instead_of_scan_pose():
    from core.models import Room
    from recommender.appliance_motion import scene_obstacles

    room=Room.model_validate({"walls":[],"floor":ROOM[0],"objects":[
        {"object_id":"changed-cab","category":"storage","bbox_m":{"w":.10,"h":1,"d":.30},
         "position":[2.,.5,2.],"yaw_rad":0}
    ]})
    scene={"object_poses":{"changed-cab":{"center_xz":[.425,.45],"yaw_rad":math.pi}}}
    obstacles=scene_obstacles(room,scene,lambda item:item["sku"],lambda _:None)
    checks=motion_checks(APP,SimpleNamespace(category="refrigerator"),obstacles,MODEL)
    assert [(r["obstacle_id"],r["obstacle_name"],r["direction"],r["overlap_mm"]) for r in checks]==[
        ("changed-cab","스캔 수납장","right",25.)
    ]
