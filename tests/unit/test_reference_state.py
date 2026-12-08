"""사진 부재는 설계한 영역/벽에 속한다. 활성 보고와 보존 부재를 구분한다."""
from copy import deepcopy
import math

import pytest


def part(name,wall=None):
    return {"name":name,"kind":"reference_backsplash" if wall else "reference_floor",
            "extras":{"reference_part":True,**({"wall_id":wall} if wall else {})}}


def design(zone,ref="photo_a",parts=None):
    return {"reference_id":ref,"zone_id":zone,"parts":parts or [part("floor"),part("wall","w1")],
            "checks":[{"code":"reference_lighting","status":"check"}],
            "report":{"applied":[ref],"changed":[],"excluded":[],"unknown":["현장확인"],
                      "furniture":[{"placement_id":"old_cab"}]}}


def replace(assembly,spec,new_design=None,reference=None):
    from core.reference_state import replace_reference_state
    return replace_reference_state(assembly,spec,new_design,reference)


def test_basic_regeneration_removes_previous_single_zone_photo_geometry_and_metadata():
    assembly={"runs":[{"run_id":"new_run"}],"reference_design":design("a"),"reference":{"id":"photo_a"}}
    returned=replace(assembly,{"scope":"kitchen","zone_id":"a","walls":[{"wall_id":"w1"}]})
    assert returned is assembly and assembly["runs"]==[{"run_id":"new_run"}]
    assert not assembly.get("reference_designs")
    assert "reference_design" not in assembly and "reference" not in assembly


def test_basic_regeneration_preserves_other_zone_without_claiming_its_manifest_as_active():
    other=design("b","photo_b",[part("other_floor"),part("other_wall","w2")])
    assembly={"reference_designs":{"zone:a":design("a"),"zone:b":deepcopy(other)},
              "reference_design":design("a"),"reference":{"id":"photo_a"}}
    replace(assembly,{"scope":"kitchen","zone_id":"a","walls":[{"wall_id":"w1"}]})
    assert assembly["reference_designs"]=={"zone:b":other}
    active=assembly["reference_design"]
    assert active["parts"]==other["parts"] and active["reference_id"] is None
    assert not active["report"].get("applied") and not active["report"].get("furniture")
    assert active["checks"]==[] and "reference" not in assembly


def test_applying_second_zone_keeps_first_and_repeating_does_not_duplicate_parts():
    first=design("a",parts=[part("a_floor")]);second=design("b","photo_b",[part("b_wall","w2")])
    assembly={"reference_design":deepcopy(first),"reference":{"id":"photo_a"}}
    before=deepcopy(second);reference={"id":"photo_b","title":"다른 영역"}
    spec={"scope":"kitchen","zone_id":"b","walls":[{"wall_id":"w2"}]}
    replace(assembly,spec,second,reference)
    assert assembly["reference_designs"]["zone:a"]==first
    assert {p["name"] for p in assembly["reference_design"]["parts"]}=={"a_floor","b_wall"}
    assert assembly["reference_design"]["report"]==second["report"]
    assert assembly["reference"]==reference
    replace(assembly,spec,second,reference)
    assert len(assembly["reference_design"]["parts"])==2
    assert second==before and reference=={"id":"photo_b","title":"다른 영역"}


def test_wall_basic_removes_only_that_wall_preserving_floor_and_other_wall():
    old=design("a",parts=[part("floor"),part("remove","w1"),part("keep","w2")])
    assembly={"reference_design":old,"reference":{"id":"photo_a"}}
    replace(assembly,{"scope":"wall","walls":[{"wall_id":"w1"}]})
    assert {p["name"] for p in assembly["reference_design"]["parts"]}=={"floor","keep"}
    assert not assembly["reference_design"]["report"].get("furniture")
    assert "reference" not in assembly
    assert not assembly["reference_designs"]["zone:a"]["report"].get("furniture")


def test_wall_photo_replaces_that_wall_keeps_other_parts_and_reports_only_new_work():
    old=design("a",parts=[part("floor"),part("old","w1"),part("keep","w2")])
    new=design(None,"new_photo",[part("new","w1")]);assembly={"reference_design":old}
    replace(assembly,{"scope":"wall","walls":[{"wall_id":"w1"}]},new,{"id":"new_photo"})
    assert {p["name"] for p in assembly["reference_design"]["parts"]}=={"floor","keep","new"}
    assert assembly["reference_design"]["report"]==new["report"]
    assert assembly["reference"]["id"]=="new_photo"


def test_legacy_wall_only_design_is_migrated_and_merged_wall_members_are_respected():
    assembly={"reference_design":design(None,parts=[part("remove","segment"),part("keep","other")]),
              "reference":{"id":"photo_a"}}
    replace(assembly,{"scope":"wall","walls":[{"wall_id":"canonical","wall_ids":["canonical","segment"]}]})
    assert [p["name"] for p in assembly["reference_design"]["parts"]]==["keep"]


def test_unrelated_wall_change_preserves_other_zone_copy_and_empty_assembly_stays_empty():
    old=design("a",parts=[part("floor"),part("other","w2")]);assembly={"reference_design":deepcopy(old)}
    replace(assembly,{"scope":"wall","walls":[{"wall_id":"w1"}]})
    assert assembly["reference_designs"]["zone:a"]==old
    empty={"runs":[]}
    replace(empty,{"scope":"wall","walls":[{"wall_id":"w1"}]})
    assert empty=={"runs":[]}


def test_no_mutable_aliases_between_stored_design_active_aggregate_and_caller():
    new=design("a");assembly={}
    replace(assembly,{"scope":"kitchen","zone_id":"a"},new,{"id":"photo_a"})
    assembly["reference_design"]["parts"][0]["name"]="mutated"
    assembly["reference_design"]["report"]["applied"].append("mutated")
    assert assembly["reference_designs"]["zone:a"]["parts"][0]["name"]=="floor"
    assert assembly["reference_designs"]["zone:a"]["report"]["applied"]==["photo_a"]
    assert new["parts"][0]["name"]=="floor" and new["report"]["applied"]==["photo_a"]


def ranged_part(name,interval):
    value=part(name,"w1");value["extras"]["wall_range_mm"]=interval
    return value


def test_partial_wall_clear_preserves_same_wall_outside_range_and_other_zone_floor():
    other=design("b","photo_b",[part("b_floor"),ranged_part("b_wall",[1000,2000])])
    assembly={"reference_designs":{"zone:a":design("a",parts=[part("a_floor"),ranged_part("a_wall",[0,900])]),
                                    "zone:b":deepcopy(other)}}
    replace(assembly,{"scope":"wall","walls":[{"wall_id":"w1"}],"wall_range_mm":[100,800]})
    assert assembly["reference_designs"]["zone:b"]==other
    assert {p["name"] for p in assembly["reference_design"]["parts"]}=={"a_floor","b_floor","b_wall"}
    assert assembly["reference_design"]["report"]["applied"]==[]


def test_touching_ranges_are_not_overlap_and_new_partial_style_is_not_duplicated():
    old=design(None,parts=[ranged_part("left",[0,500]),ranged_part("right",[1000,1500])])
    new=design(None,"new",[ranged_part("middle",[500,1000])]);assembly={"reference_design":old}
    spec={"scope":"wall","walls":[{"wall_id":"w1"}],"wall_range_mm":[500,1000]}
    replace(assembly,spec,new,{"id":"new"});replace(assembly,spec,new,{"id":"new"})
    assert {p["name"] for p in assembly["reference_design"]["parts"]}=={"left","middle","right"}
    assert len(assembly["reference_design"]["parts"])==3


def test_legacy_wall_interval_missing_is_removed_conservatively():
    assembly={"reference_design":design(None,parts=[part("unknown_interval","w1"),part("floor")])}
    replace(assembly,{"scope":"wall","walls":[{"wall_id":"w1"}],"wall_range_mm":[500,1000]})
    assert [p["name"] for p in assembly["reference_design"]["parts"]]==["floor"]


@pytest.mark.parametrize("yaw",[0,math.pi/2,.37])
def test_partial_overlap_clips_box_parts_to_both_remaining_wall_intervals(yaw):
    old=ranged_part("wide_strip",[0,1000])
    old.update(center=[2,1.4,3],size=[1,.008,.012],yaw=yaw,color="#fff0ce",material={"emissive":"#ffe8bb"})
    old["extras"]["proposal"]=True
    original=deepcopy(old)
    assembly={"reference_design":design("a",parts=[old])}
    replace(assembly,{"scope":"wall","walls":[{"wall_id":"w1"}],"wall_range_mm":[200,800]})
    kept=assembly["reference_design"]["parts"]
    assert len(kept)==2
    for actual,span,shift in zip(kept,([0,200],[800,1000]),(-.4,.4)):
        assert actual["extras"]["wall_range_mm"]==span
        assert actual["size"]==pytest.approx([.2,.008,.012])
        assert actual["center"]==pytest.approx([2+math.cos(yaw)*shift,1.4,3+math.sin(yaw)*shift])
        assert actual["yaw"]==yaw and actual["color"]==original["color"]
        assert actual["material"]==original["material"] and actual["extras"]["proposal"] is True
    assert kept[0]["name"]!=kept[1]["name"]
    assert not assembly["reference_design"]["report"]["furniture"]


@pytest.mark.parametrize("selected,wanted,center_x",[([0,400],[400,1000],2.2),([600,1000],[0,600],1.8)])
def test_partial_overlap_clips_one_remaining_side(selected,wanted,center_x):
    old=ranged_part("tile",[0,1000]);old.update(center=[2,1,3],size=[1,.2,.006],yaw=0)
    assembly={"reference_design":design("a",parts=[old])}
    replace(assembly,{"scope":"wall","walls":[{"wall_id":"w1"}],"wall_range_mm":selected})
    kept=assembly["reference_design"]["parts"]
    assert len(kept)==1 and kept[0]["extras"]["wall_range_mm"]==wanted
    assert kept[0]["center"]==pytest.approx([center_x,1,3])
    assert kept[0]["size"]==pytest.approx([(wanted[1]-wanted[0])/1000,.2,.006])


def world_polygon(points,center,yaw):
    return [[center[0]+math.cos(yaw)*x-math.sin(yaw)*z,
             center[2]+math.sin(yaw)*x+math.cos(yaw)*z] for x,z in points]


@pytest.mark.parametrize("yaw",[0,.43,math.pi/2])
def test_whole_zone_after_unzoned_wall_photo_clips_the_real_overlap(yaw):
    old=ranged_part("old_wall",[0,1000]);old.update(center=[2,1.3,3],size=[1,.2,.006],yaw=yaw)
    polygon=world_polygon([[-.2,-1],[.2,-1],[.2,1],[-.2,1]],old["center"],yaw)
    assembly={"reference_design":design(None,parts=[old])}
    replace(assembly,{"scope":"kitchen","zone_id":"selected","walls":[{"wall_id":"w1"}],"area":[polygon]})
    kept=assembly["reference_design"]["parts"]
    assert len(kept)==2
    for actual,wanted in zip(kept,([0,300],[700,1000])):
        assert actual["extras"]["wall_range_mm"]==pytest.approx(wanted)
    assert [p["size"][0] for p in kept]==pytest.approx([.3,.3])
    assert not assembly["reference_design"]["report"]["furniture"]


def test_whole_zone_does_not_erase_an_explicit_different_zone_even_if_it_overlaps():
    old=ranged_part("other_owner",[0,1000]);old.update(center=[2,1.3,3],size=[1,.2,.006],yaw=0)
    other=design("other",parts=[part("other_floor"),old]);assembly={"reference_design":deepcopy(other)}
    replace(assembly,{"scope":"kitchen","zone_id":"selected","walls":[{"wall_id":"w1"}],
                      "area":[[[1,2],[3,2],[3,4],[1,4]]]})
    assert assembly["reference_designs"]["zone:other"]==other


def test_unzoned_wall_polygon_cut_preserves_concave_gap_between_separate_selected_arms():
    old=ranged_part("crossing_wall",[0,4000]);old.update(center=[2,1.3,0],size=[4,.2,.02],yaw=0)
    polygon=[[0,-1],[1,-1],[1,1],[3,1],[3,-1],[4,-1],[4,2],[0,2]]
    assembly={"reference_design":design(None,parts=[old])}
    replace(assembly,{"scope":"kitchen","zone_id":"selected","walls":[{"wall_id":"w1"}],"area":[polygon]})
    kept=assembly["reference_design"]["parts"]
    assert len(kept)==1 and kept[0]["extras"]["wall_range_mm"]==pytest.approx([1000,3000])
    assert kept[0]["center"]==pytest.approx([2,1.3,0]) and kept[0]["size"][0]==pytest.approx(2)


def test_polygon_intersection_uses_depth_when_the_width_centerline_is_outside():
    old=ranged_part("thick_light",[0,1000]);old.update(center=[2,1.3,3],size=[1,.2,.2],yaw=0)
    assembly={"reference_design":design(None,parts=[old])}
    replace(assembly,{"scope":"kitchen","zone_id":"selected","walls":[{"wall_id":"w1"}],
                      "area":[[[1.8,3.06],[2.2,3.06],[2.2,3.2],[1.8,3.2]]]})
    kept=assembly["reference_design"]["parts"]
    assert len(kept)==2
    assert [p["size"][0] for p in kept]==pytest.approx([.3,.3])


def test_unzoned_wall_only_touching_polygon_boundary_remains_unchanged():
    old=ranged_part("touching",[0,1000]);old.update(center=[2,1.3,3],size=[1,.2,.2],yaw=0)
    value=design(None,parts=[old]);assembly={"reference_design":deepcopy(value)}
    replace(assembly,{"scope":"kitchen","zone_id":"selected","walls":[{"wall_id":"w1"}],
                      "area":[[[1.8,3.1],[2.2,3.1],[2.2,3.2],[1.8,3.2]]]})
    assert next(iter(assembly["reference_designs"].values()))==value
