"""Existing cabinet dimensions and body rejection survive sync/reload without auto-resizing."""
import importlib.util
from pathlib import Path

import pytest

spec=importlib.util.spec_from_file_location("cab_body_fixture",Path(__file__).with_name("test_catalog_strict.py"))
fixture=importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)
env=fixture.env


@pytest.mark.parametrize("axis,value",[("w",900),("h",1859),("d",708)])
def test_ruleless_body_oversize_survives_cabinet_sync_reload_and_install_check(env,axis,value):
    c,svc,pid=env
    measured={"w":914,"h":1860,"d":709,axis:value}
    out=c.post(f"/api/projects/{pid}/cabinets",json={"kind":"fridge","mode":"existing","sku":"D646GBB021",
        "center_xz":[3.,3.],"outer_mm":{"w":1000,"h":2300,"d":800},"measured_mm":measured})
    assert out.status_code==200,out.text
    cab=out.json()["placement"]
    assert cab["cab_check"]["outline"][axis]["fits"] is False
    assert cab["cab_check"]["verdict"]=="no_fit",cab["cab_check"]
    saved=c.get(f"/api/projects/{pid}").json()["scene_state"]["placements"]
    app=next(x for x in saved if x.get("in_cab")==cab["placement_id"])
    assert app["size_m"]==[.914,1.86,.709] and app["verdict"]=="no_fit"
    current=next(x for x in saved if x["placement_id"]==cab["placement_id"])
    assert current["cab"]["measured_mm"]==measured
    checked=c.get(f"/api/projects/{pid}/install-check").json()
    item=next(x for x in checked["items"] if x["placement_id"]==app["placement_id"])
    assert item["feasibility"]["verdict"]=="부적격"
    restored=c.patch(f"/api/projects/{pid}/cabinets/{cab['placement_id']}",json={"measured_mm":{"w":914,"h":1860,"d":709}})
    assert restored.status_code==200,restored.text
    assert restored.json()["placement"]["cab_check"]["verdict"]=="unknown"
    again=c.get(f"/api/projects/{pid}").json()["scene_state"]["placements"]
    same=next(x for x in again if x["placement_id"]==app["placement_id"])
    assert same["size_m"]==app["size_m"] and same["verdict"] in ("unknown","conditional")
