"""LLM이 고정 프로필 없이 작성한 새 조합과 안전한 장 적용 계약."""
import copy
import pytest
from recommender import cabinet


def design():
    return {"label":"올리브 셰이커와 따뜻한 석재","rationale":"유럽풍 프레임 도어와 황동 포인트를 공간에 맞춰 조합했어요.",
            "composition":{"lower":"doors","upper":"closed","pantry":"off","display_tall":"off","hood_style":"hidden"},
            "groups":{"lower":{"finish":{"front":"sage_matte","handle":"brass"},
                "finish_tints":{"front":{"hex":"#637653","grain":"v"}},"parts":{"door_profile":"shaker"}},
                "counter":{"finish":{"top":"travertine_beige"}}},"lighting":{"under_cabinet":False,"display_internal":False}}


def test_generated_design_is_a_new_combination_without_profile_and_rejects_unsafe_fields():
    from core.generated_kitchen_design import clean_design
    raw=design()
    result=clean_design(raw)
    assert result["groups"]["lower"]["finish_tints"]["front"]["hex"]=="#637653"
    assert "profile_id" not in result
    for patch in ({"requested_skus":["different"]},{"groups":{"lower":{"parts":{"back":0}}}},
                  {"groups":{"lower":{"finish":{"front":"invented_material"}}}}):
        with pytest.raises(ValueError):
            clean_design({**raw,**patch})


def test_generated_design_applies_real_door_handle_colour_and_preserves_other_cabinets():
    from core.generated_kitchen_design import apply_design
    class Service:
        _cab_cfg=staticmethod(cabinet.normalize)
        def _candidate_placements(self,q,spec):
            return [p for p in q["scene_state"]["placements"] if p["placement_id"]=="new_base"]
    own={"placement_id":"new_base","sku":"decor:cab_base","size_m":[.6,.91,.6],"center_xz":[1,1],"yaw_rad":0,
         "cab":cabinet.normalize({"kind":"base","parts":{"style":"door"}})}
    own["cab"]["ceiling_finish"]={"plan_finish":True,"parts":[{"name":"vent_rail","box":[0,900,0,600,920,20]}]}
    other={**copy.deepcopy(own),"placement_id":"other_area"}
    q={"scene_state":{"placements":[own,other],"kitchen_assembly":{"runs":[]}}}
    original=copy.deepcopy(q)
    report=apply_design(Service(),None,q,{"generated_design":design(),"zone_id":"k"})
    assert own["cab"]["parts"]["door_profile"]=="shaker"
    assert own["cab"]["finish"]["handle"]=="brass"
    assert own["cab"]["finish_tints"]["front"]["hex"]=="#637653"
    assert own["size_m"]==original["scene_state"]["placements"][0]["size_m"]
    assert own["cab"]["ceiling_finish"]==original["scene_state"]["placements"][0]["cab"]["ceiling_finish"]
    assert other==original["scene_state"]["placements"][1]
    assert report["applied"]


def test_generated_design_without_zone_cannot_delete_manual_lights():
    from core.generated_kitchen_design import apply_design
    class Service:
        def _candidate_placements(self,q,spec): return []
    q={"scene_state":{"placements":[],"ceiling_lights":[{"light_id":"manual"}],"kitchen_assembly":{"runs":[]}}}
    before=copy.deepcopy(q)
    with pytest.raises(ValueError):
        apply_design(Service(),object(),q,{"generated_design":design()})
    assert q==before


def test_upper_fillers_receive_upper_finish_and_preserved_custom_colours_survive():
    from core.generated_kitchen_design import apply_design
    from core.service_asm_edit import AsmEditMixin
    class Service:
        _cab_cfg=staticmethod(cabinet.normalize)
        _cab_set_finish=AsmEditMixin._cab_set_finish
        def _candidate_placements(self,q,spec): return q["scene_state"]["placements"]
        def _selected_kitchen_zone(self,q,zid): return {"zone_id":zid}
        def _profile_preserved_finishes(self,q,source,zone,ids,preserve):
            return {p["placement_id"]:copy.deepcopy(p["cab"]["finish"]) for p in source["scene_state"]["placements"]}
    upper={"placement_id":"new_upper_filler","cab":cabinet.normalize({"kind":"filler","run":{"id":"r","tier":"wall"}})}
    q={"scene_state":{"placements":[upper],"kitchen_assembly":{"runs":[]}}}
    raw=design();raw["groups"]["upper"]={"finish":{"front":"warmwhite_matte"}}
    apply_design(Service(),None,q,{"generated_design":raw,"zone_id":"k"})
    assert upper["cab"]["finish"]["front"]=="warmwhite_matte"
    upper["cab"]["finish_tints"]={"front":{"id":"warmwhite_matte","hex":"#234567"}}
    before=copy.deepcopy(q)
    apply_design(Service(),None,q,{"generated_design":raw,"zone_id":"k","preserve_finishes":["cabinet"]},source_project=before)
    assert upper["cab"]["finish_tints"]["front"]["hex"]=="#234567"


def test_under_cabinet_lights_never_attach_to_a_floor_counter_or_remove_manual_lights():
    from core.generated_kitchen_design import apply_design
    class Service:
        _cab_cfg=staticmethod(cabinet.normalize)
        def _candidate_placements(self,q,spec):return q["scene_state"]["placements"]
        def _light_env(self,q,room):return {"supports":[{"id":"counter","kind":"underside","c":[1,1],"yaw":0}]}
        def _solve_light(self,*args):raise AssertionError("상판은 상부장 하부등 호스트가 아님")
    q={"scene_state":{"placements":[{"placement_id":"counter","cab":cabinet.normalize({"kind":"counter"})}],
                      "ceiling_lights":[{"light_id":"manual"}],"kitchen_assembly":{"runs":[]}}}
    raw=design();raw["lighting"]["under_cabinet"]=True
    report=apply_design(Service(),object(),q,{"generated_design":raw,"zone_id":"k"})
    assert q["scene_state"]["ceiling_lights"]==[{"light_id":"manual"}]
    assert any("상부장" in note for note in report["unavailable"])
