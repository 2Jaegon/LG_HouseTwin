"""식세기 작업점과 열린 문을 우회하는 실제 세척 동선."""
import math
import copy
import pytest
from core.models import Room
from core.kitchen_design import movement_review, rank_key


@pytest.fixture
def space():
    floor=[[0,0],[8,0],[8,6],[0,6]]
    room=Room.model_validate({"floor":floor,"walls":[{"wall_id":f"w{i}","start":a,"end":b,
        "scanned":{"length_m":math.dist(a,b),"height_m":2.7}} for i,(a,b) in enumerate(zip(floor,floor[1:]+floor[:1]))]})
    island={"placement_id":"island","center_xz":[4,3],"size_m":[2.4,.91,.6],"yaw_rad":-math.pi/2,"base_m":0}
    wall={"placement_id":"wall","center_xz":[4,.35],"size_m":[4,.91,.6],"yaw_rad":math.pi/2,"base_m":0}
    dishwasher={"placement_id":"DW","center_xz":[4.7,3],"size_m":[.6,.815,.6],"yaw_rad":-math.pi/2,"base_m":0,"in_cab":"island"}
    return room,[island,wall,dishwasher],{"sink":[3.5,2.2],"prep":[5.5,2.2],"cooktop":[4,1.1],"dishwasher":[4.7,2.2]},dishwasher


def washing(result):
    return next(r for r in result["work_routes"] if r["label"]=="sink → dishwasher")


def test_sink_to_dishwasher_is_a_real_work_route_not_an_omitted_appliance(space):
    room,placements,points,_=space
    result=movement_review(room,placements,points)
    assert washing(result)["reachable"]
    assert washing(result)["length_m"]>=1.1


def test_facing_the_work_aisle_beats_walking_around_the_island(space):
    room,placements,points,_=space
    correct=movement_review(room,placements,points)
    wrong=movement_review(room,placements,{**points,"dishwasher":[4.7,3.8]})
    assert washing(wrong)["length_m"]>washing(correct)["length_m"]+1
    assert rank_key({"status":"check"},correct,{"score":0})<rank_key({"status":"check"},wrong,{"score":100000})


def test_open_dishwasher_door_is_an_obstacle_and_loading_space_is_reachable(space):
    room,placements,points,dishwasher=space
    original=copy.deepcopy(placements)
    result=movement_review(room,placements,points,door_spaces=[{"placement":dishwasher,"projection_m":.59,"confirmed":True,"source":{"url":"https://www.lge.co.kr/story/user-guide/dishwashers-install-guide"}}])
    assert result["operating_status"]=="pass"
    assert result["operation_routes"]
    load=next(r for r in result["operation_routes"] if r["label"]=="sink → dishwasher")
    assert load["reachable"] and load["mode"]=="door_open"
    for route in result["operation_routes"]:
        for x,z in route["path"]:
            assert not (4.4<x<5 and 2.11<z<2.7),"열린 문을 가로질러 걷지 않는다"
    assert placements==original


@pytest.mark.parametrize("confirmed,projection",[(False,.59),(True,None),(False,None)])
def test_unknown_door_space_stays_check_and_is_not_installation_proof(space,confirmed,projection):
    room,placements,points,dishwasher=space
    result=movement_review(room,placements,points,door_spaces=[{"placement":dishwasher,"projection_m":projection,"confirmed":confirmed}])
    assert result["operating_status"]=="check"
    assert result["operation_routes"]==[]
    assert any("식기세척기" in c and "확인" in c for c in result["checks"])


def test_door_blockage_cannot_be_outweighed_by_aesthetic_score():
    good={"unreachable":0,"narrow_count":0,"sequence_penalty":0,"length_m":20,"operation_unreachable":0,"operation_narrow_count":0}
    bad={**good,"length_m":1,"operation_unreachable":1}
    assert rank_key({"status":"pass"},good,{"score":0})<rank_key({"status":"pass"},bad,{"score":100000})
    assert rank_key({"status":"pass"},bad,{"score":0})<rank_key({"status":"check"},good,{"score":100000}),"설치 우선순위는 유지한다"


def test_missing_sink_in_one_wall_scope_is_check_not_a_confirmed_blocked_route(space):
    room,placements,points,dishwasher=space
    result=movement_review(room,placements,{"dishwasher":points["dishwasher"]},
        door_spaces=[{"placement":dishwasher,"projection_m":.59,"confirmed":True,"source":{"url":"official"}}])
    assert result["operating_status"]=="check"
    assert result["operation_unreachable"]==0
    assert any("싱크" in c and "확인" in c for c in result["checks"])


def test_prep_station_is_chosen_by_accessible_routes_not_first_or_straight_distance(space):
    room,placements,points,_=space
    blocked=[3.8,3]
    reachable=[5.5,2.2]
    result=movement_review(room,placements,{**points,"prep":blocked},work_options={"prep":[blocked,reachable]})
    assert result["work_points"]["prep"]==reachable
    assert all(r["reachable"] for r in result["work_routes"])


def test_open_door_cannot_report_usable_when_it_disconnects_the_entrance():
    floor=[[0,0],[1.6,0],[1.6,5],[0,5]]
    room=Room.model_validate({"floor":floor,"walls":[{"wall_id":f"w{i}","start":a,"end":b,
        "scanned":{"length_m":math.dist(a,b),"height_m":2.7}} for i,(a,b) in enumerate(zip(floor,floor[1:]+floor[:1]))],
        "openings":[{"opening_id":"entry","type":"door","wall_id":"w0","offset_m":.35,"width_m":.9,"height_m":2.1}]})
    host={"placement_id":"host","center_xz":[.3,2.5],"size_m":[.6,.91,.6],"yaw_rad":0}
    dw={**host,"placement_id":"DW","size_m":[.6,.815,.6],"in_cab":"host"}
    result=movement_review(room,[host,dw],{"sink":[1.1,4],"cooktop":[1.1,4.5],"dishwasher":[1.05,2.5]},
        door_spaces=[{"placement":dw,"projection_m":.59,"confirmed":True}])
    assert result["unreachable"]==0
    assert result["operating_status"]=="blocked"
    assert any(r["label"].startswith("entry → ") and not r["reachable"] for r in result["operation_routes"])
