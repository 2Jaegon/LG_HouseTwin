"""TV site checks reach preview, stored verdicts and install-check without approving unknowns."""
import importlib.util
import math
from pathlib import Path

import pytest

spec=importlib.util.spec_from_file_location("tv_site_fixture",Path(__file__).with_name("test_catalog_strict.py"))
fixture=importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)
env=fixture.env


def place(c,pid,sku="65QNED65BBA",**extra):
    out=c.post(f"/api/projects/{pid}/placements",json={"sku":sku,"center_xz":[3.,3.],"yaw_rad":math.pi/2,"snap":False,"slot":False,**extra})
    assert out.status_code==200,out.text
    return out.json()["placement"]


def item(c,pid,tv):
    out=c.get(f"/api/projects/{pid}/install-check")
    assert out.status_code==200,out.text
    return next(x for x in out.json()["items"] if x["placement_id"]==tv["placement_id"])


def check(result,key):
    return next(x for x in result["site"]["checks"] if x["type"]==key)


def answer(c,pid,tv,key,**extra):
    return c.put(f"/api/projects/{pid}/placements/{tv['placement_id']}/install-answer",json={"condition_type":key,**extra})


def trust(svc,pid,tv):
    p=svc.get_project(pid)
    for value in p["install_answers"][tv["placement_id"]].values():
        value["verified_by"]="technician"
    svc.db.put("project",pid,p)


def setup_stand(c,svc,pid):
    p=svc.get_project(pid)
    p["scene_state"]["placements"]=[{"placement_id":"tv-support","sku":"decor:tvstand","center_xz":[3.,3.],"yaw_rad":math.pi/2,"size_m":[1.2,.5,.4],"base_m":0}]
    svc._save_project(p)
    return place(c,pid)


def test_stand_conditions_surface_in_preview_install_check_and_reload(env):
    c,svc,pid=env
    tv=setup_stand(c,svc,pid)
    assert tv["size_m"]==[1.447,.901,.269] and tv["on"]=="tv-support"
    assert any(x["code"]=="appliance_site_pending" for x in tv["reasons"])
    result=item(c,pid,tv)
    assert result["site"]["supported"] is True
    assert check(result,"tv_installation_mode")["input"]=="stand"
    assert check(result,"tv_support_load")["required"]==14.1
    assert check(result,"tv_support_load")["status"]=="pending"
    assert result["feasibility"]["final_approval"] is False
    assert next(x for x in result["feasibility"]["checks"] if x["type"]=="tv_support_load")["status"]=="pending"
    restored=next(x for x in c.get(f"/api/projects/{pid}").json()["scene_state"]["placements"] if x["placement_id"]==tv["placement_id"])
    assert any(x["code"]=="appliance_site_pending" for x in restored["reasons"])


def test_customer_load_is_pending_and_verified_load_is_fit_without_final_approval(env):
    c,svc,pid=env
    tv=setup_stand(c,svc,pid)
    assert answer(c,pid,tv,"tv_support_load",value=20).status_code==200
    assert answer(c,pid,tv,"tv_stand_fixing",confirmed=True).status_code==200
    before=item(c,pid,tv)
    assert check(before,"tv_support_load")["status"]=="pending"
    assert check(before,"tv_stand_fixing")["status"]=="pending"
    trust(svc,pid,tv)
    result=item(c,pid,tv)
    assert check(result,"tv_support_load")["status"]=="fit"
    assert check(result,"tv_stand_fixing")["status"]=="fit"
    assert check(result,"tv_ventilation_service")["status"]=="pending"
    assert result["feasibility"]["final_approval"] is False


def test_insufficient_load_blocks_saved_placement_and_install_check(env):
    c,svc,pid=env
    tv=setup_stand(c,svc,pid)
    assert answer(c,pid,tv,"tv_support_load",value=14).status_code==200
    result=item(c,pid,tv)
    assert check(result,"tv_support_load")["status"]=="no_fit"
    assert result["feasibility"]["verdict"]=="부적격"
    saved=next(x for x in svc.get_project(pid)["scene_state"]["placements"] if x["placement_id"]==tv["placement_id"])
    assert saved["verdict"]=="no_fit"
    assert any(x["code"]=="appliance_site_tv_support_load" for x in saved["reasons"])


def test_known_tv_mode_and_unknown_official_conditions_cannot_be_overridden(env):
    c,svc,pid=env
    tv=setup_stand(c,svc,pid)
    before=svc.get_project(pid).get("install_answers")
    for key,value in [("tv_installation_mode","wall"),("tv_ventilation_service",None)]:
        out=answer(c,pid,tv,key,value=value,confirmed=True)
        assert out.status_code in (400,422),out.text
    assert svc.get_project(pid).get("install_answers")==before
    assert check(item(c,pid,tv),"tv_installation_mode")["input"]=="stand"


def test_tv_move_invalidates_answers_but_preserves_measurements(env):
    c,svc,pid=env
    tv=setup_stand(c,svc,pid)
    assert answer(c,pid,tv,"tv_support_load",value=20).status_code==200
    trust(svc,pid,tv)
    assert check(item(c,pid,tv),"tv_support_load")["status"]=="fit"
    out=c.patch(f"/api/projects/{pid}/placements/{tv['placement_id']}",json={"center_xz":[3.001,3.],"snap":False,"slot":False})
    assert out.status_code==200,out.text
    result=item(c,pid,tv)
    assert result["site"]["answers_current"] is False
    assert check(result,"tv_support_load")["status"]=="pending"
    assert result["answers"]["tv_support_load"]["value"]==20
    assert result["answers"]["tv_support_load"]["verified_by"]=="technician"


def test_wall_bracket_mismatch_and_verified_fixing_failure_are_persisted(env):
    c,svc,pid=env
    tv=place(c,pid,"OLED65C5ENA")
    assert answer(c,pid,tv,"tv_bracket_vesa_w",value=400).status_code==200
    assert answer(c,pid,tv,"tv_bracket_load",value=10).status_code==200
    assert answer(c,pid,tv,"tv_wall_fixing",confirmed=False).status_code==200
    trust(svc,pid,tv)
    result=item(c,pid,tv)
    assert check(result,"tv_installation_mode")["input"]=="wall"
    assert check(result,"tv_bracket_vesa_w")["status"]=="no_fit"
    assert check(result,"tv_bracket_load")["status"]=="no_fit"
    assert check(result,"tv_wall_fixing")["status"]=="no_fit"
    assert result["feasibility"]["verdict"]=="부적격"


def test_unknown_tv_can_record_mode_but_not_assume_its_hardware(env):
    c,svc,pid=env
    p=svc.catalog.get("65QNED65BBA").model_copy(update={"sku":"UNKNOWN-TV-SITE"})
    svc.catalog.products.append(p)
    tv=place(c,pid,p.sku)
    result=item(c,pid,tv)
    assert result["site"]["supported"] is True
    assert check(result,"tv_installation_mode")["status"]=="pending"
    assert answer(c,pid,tv,"tv_installation_mode",value="stand").status_code==200
    result=item(c,pid,tv)
    assert check(result,"tv_installation_mode")["input"]=="stand"
    assert check(result,"tv_installation_mode")["status"]=="pending"
    assert check(result,"tv_model_configuration")["status"]=="pending"
    assert not any(x["type"]=="tv_support_load" for x in result["site"]["checks"])


def test_preview_keeps_screen_collision_outside_verified_stand(env):
    c,svc,pid=env
    setup_stand(c,svc,pid)
    p=svc.get_project(pid)
    p["scene_state"]["placements"]=[x for x in p["scene_state"]["placements"] if x["sku"]=="decor:tvstand"]
    p["scene_state"]["placements"].append({"placement_id":"screen-wing","sku":"decor:cabinet","center_xz":[3.68,3.],"yaw_rad":math.pi/2,"size_m":[.06,1.8,.2],"base_m":0})
    svc._save_project(p)
    out=c.post(f"/api/projects/{pid}/pose-check",json={"sku":"65QNED65BBA","center_xz":[3.,3.],"yaw_rad":math.pi/2,"base_m":.5,"strict":True,"snap":False,"slot":False,"installation_surface":{"kind":"countertop","id":"tv-support"}})
    assert out.status_code==200,out.text
    assert out.json()["verdict"]=="no_fit",out.json()
    assert any(x["code"]=="overlaps_placement" and x["ref"]=="screen-wing" for x in out.json()["reasons"])
    assert not any(x["code"]=="surface_overhang" for x in out.json()["reasons"])
