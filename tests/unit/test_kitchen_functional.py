"""설치→실제 이동→미관 순위와 기능별 가변 아일랜드 계약."""
import copy
import math
import pytest


def engine():
    from core import kitchen_design
    return kitchen_design


@pytest.mark.parametrize("function,roles",[("storage",["landing","prep","landing"]),
    ("sink",["landing","sink","dishwasher","prep","landing"]),
    ("cooktop",["landing","prep","cooktop","landing"]),
    ("mixed",["landing","sink","dishwasher","prep","cooktop","landing"])])
def test_island_functions_allocate_exact_models_without_scaling(function, roles):
    items={"sink":{"w":800,"d":600},"dishwasher":{"w":615,"d":620,"sku":"DW"},
           "cooktop":{"w":780,"d":600,"sku":"LG"}}
    original=copy.deepcopy(items)
    got=engine().island_program(function,items,seating=2)
    assert [m["role"] for m in got["modules"]] == roles
    assert got["w"] == sum(m["w"] for m in got["modules"])
    assert got["d"] >= (920 if function in ("sink","mixed") else 900)
    assert got["seating_clearance_mm"] >= 1100
    assert items == original
    assert [m["sku"] for m in got["modules"] if m.get("sku")] == (["DW"] if function=="sink" else ["LG"] if function=="cooktop" else ["DW","LG"] if function=="mixed" else [])


def test_island_width_tracks_actual_module_sizes():
    k=engine()
    small=k.island_program("mixed",{"sink":{"w":800,"d":600},"cooktop":{"w":600,"d":600}})
    large=k.island_program("mixed",{"sink":{"w":800,"d":600},"cooktop":{"w":900,"d":600}})
    assert large["w"]-small["w"] == 300


def test_seating_count_expands_storage_modules_instead_of_appliance_sizes():
    got=engine().island_program("storage",{},seating=6)
    assert got["w"]>=3600
    assert all(m["w"]<=900 for m in got["modules"])


def test_installation_then_movement_then_aesthetics_is_lexicographic():
    k=engine()
    def rank(status,bad,path,pretty):
        return k.rank_key({"status":status,"checks":[]},
             {"unreachable":bad,"narrow_count":0,"sequence_penalty":0,"length_m":path}, {"score":pretty})
    assert rank("pass",0,20,0)<rank("check",0,1,100000)
    assert rank("check",0,20,0)<rank("blocked",0,1,100000)
    assert rank("pass",0,20,0)<rank("pass",1,1,100000)
    assert rank("pass",0,5,0)<rank("pass",0,8,100000)


def test_route_goes_around_furniture_and_reports_missing_entrance():
    from core.models import Room
    raw={"walls":[{"wall_id":"a","start":[0,0],"end":[6,0]},
        {"wall_id":"b","start":[6,0],"end":[6,5]},
        {"wall_id":"c","start":[6,5],"end":[0,5]},
        {"wall_id":"d","start":[0,5],"end":[0,0]}],"floor":[[0,0],[6,0],[6,5],[0,5]]}
    for w in raw["walls"]:
        w["scanned"]={"length_m":math.dist(w["start"],w["end"]),"height_m":2.4}
    room=Room.model_validate(raw)
    obstacle={"center_xz":[3,2.5],"size_m":[2,1,1],"yaw_rad":0,"base_m":0}
    got=engine().movement_review(room,[obstacle],{"sink":[1,2.5],"cooktop":[5,2.5]},hidden=[])
    assert got["entrance_status"]=="check"
    route=got["work_routes"][0]
    assert route["reachable"] and route["length_m"] > 4.4
    assert all(not (2.5<x<3.5 and 1.5<z<3.5) for x,z in route["path"])
    assert max(x for x,z in route["path"]) <= 6


def test_astar_cannot_cut_between_two_touching_obstacles():
    from sim.flow import _astar, FlowConfig
    class G:
        clear=[[1.,1.],[1.,1.]]
    ok=lambda p:p in {(0,0),(1,1)}
    assert _astar(G(),(0,0),(1,1),FlowConfig(),ok) is None


def test_unassigned_door_keeps_a_candidate_in_review_instead_of_crashing(tmp_path):
    from core.models import Room
    from core.service import Service
    from core.kitchen_island import build
    room=Room.model_validate({"walls":[{"wall_id":"w1","start":[0,0],"end":[6,0],"scanned":{"length_m":6,"height_m":2.4}}],
        "floor":[[0,0],[6,0],[6,5],[0,5]],"openings":[{"opening_id":"unknown-door","type":"door","wall_id":None,"offset_m":1,"width_m":.9,"height_m":2}]})
    svc=Service(storage=tmp_path)
    p={"scene_state":{"placements":[]}}
    result=build(svc,room,p,{"island_function":"storage","area":[room.floor]}, {},("w1",{"finishes":{"countertops":[]}}))
    assert result is not None


@pytest.mark.parametrize("bad_key",[(1,0,0,0,1,0),(0,2,0,0,1,0)])
def test_reference_cannot_override_installation_or_blocked_routes(bad_key):
    from recommender import style_ref
    ref=style_ref.builtin()[0]
    def candidate(ident,layout,key):
        return {"id":ident,"layout":layout,"island":False,"score":{"total":100},
                "spec":{"walls":[{"wall_id":"w1","roles":["tall"]}]},
                "assessment":{"rank_key":list(key),"installation":{"status":"check" if key[0] else "pass"}}}
    bad=candidate("bad",ref.layoutPreferences.primary,bad_key)
    good=candidate("good","straight",(0,0,0,0,20,0))
    assert style_ref.match(ref,[bad,good])[0]["id"]=="good"
