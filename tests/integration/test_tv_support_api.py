"""TV support uses verified feet; preview, save and full-body collisions stay consistent."""
import importlib.util
import math
from pathlib import Path

_spec=importlib.util.spec_from_file_location("tv_catalog_fixture",Path(__file__).with_name("test_catalog_strict.py"))
_module=importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_module)
env=_module.env


def test_tv_stand_preview_apply_reload_keeps_full_screen_and_real_support(env):
    c,svc,pid=env
    p=svc.get_project(pid)
    p["scene_state"]["placements"]=[{"placement_id":"tv-support","sku":"decor:tvstand","center_xz":[3.,3.],"yaw_rad":math.pi/2,"size_m":[1.2,.5,.4],"base_m":0}]
    svc._save_project(p)
    body={"sku":"65QNED65BBA","center_xz":[3.,3.],"yaw_rad":math.pi/2,"base_m":.5,"strict":True,"snap":False,"slot":False,
          "installation_surface":{"kind":"countertop","id":"tv-support"}}
    preview=c.post(f"/api/projects/{pid}/pose-check",json=body)
    assert preview.status_code==200,preview.text
    assert preview.json()["verdict"]=="conditional",preview.json()
    assert preview.json()["size_m"]==[1.447,.901,.269]
    assert len(svc.get_project(pid)["scene_state"]["placements"])==1
    applied=c.post(f"/api/projects/{pid}/placements",json=body)
    assert applied.status_code==200,applied.text
    placed=applied.json()["placement"]
    restored=c.get(f"/api/projects/{pid}").json()["scene_state"]["placements"]
    tv=next(x for x in restored if x["placement_id"]==placed["placement_id"])
    assert tv["size_m"]==[1.447,.901,.269] and tv["base_m"]==.5 and tv["on"]=="tv-support"


def test_existing_tabletop_snap_settles_feet_not_the_overhanging_screen(env):
    c,svc,pid=env
    p=svc.get_project(pid)
    p["scene_state"]["placements"]=[{"placement_id":"tv-support","sku":"decor:tvstand","center_xz":[3.,3.],"yaw_rad":math.pi/2,"size_m":[1.2,.5,.4],"base_m":0}]
    svc._save_project(p)
    body={"sku":"65QNED65BBA","center_xz":[3.05,3.],"yaw_rad":math.pi/2,"snap":True,"slot":False}
    out=c.post(f"/api/projects/{pid}/pose-check",json=body)
    assert out.status_code==200,out.text
    checked=out.json()
    assert checked["verdict"]=="conditional",checked
    assert abs(checked["pose"]["center_xz"][0]-3.)<=.0076
    assert checked["size_m"]==[1.447,.901,.269]
