"""식탁 예약 우선순위를 보존하면서 아일랜드의 예약 무관 계산을 재사용한다."""
from copy import deepcopy

from .test_kitchen_island_shapes import island_env,build


def fresh(env):
    service,room,project,plan=env
    return service,room,deepcopy(project),plan


def geometry(env):
    return [(p["sku"],p["center_xz"],p["yaw_rad"],p["size_m"],p.get("cab")) for p in env[2]["scene_state"]["placements"]]


def reservation(ident,clearance=()):
    return {"hint_id":ident,"table_polygon_m":[[20,20],[21,20],[21,21],[20,21]],"clearance_polygons_m":list(clearance)}


def test_joint_keeps_reservation_first_even_if_a_later_reservation_accepts_an_earlier_pose(island_env,monkeypatch):
    first=reservation("priority-first",[[[1.82,1.4],[1.88,1.4],[1.88,1.5],[1.82,1.5]]])
    later=reservation("later-free")
    expected=fresh(island_env);single=build(expected,dining_reservation=first)
    unreserved=fresh(island_env);build(unreserved)
    assert single is not None and geometry(expected)!=geometry(unreserved)
    calls={"cfg":0,"judge":0};service=island_env[0]
    configure,judge=service._run_cfg,service._rejudge_all
    def cfg(*args,**kw):calls["cfg"]+=1;return configure(*args,**kw)
    def rejudge(*args,**kw):calls["judge"]+=1;return judge(*args,**kw)
    monkeypatch.setattr(service,"_run_cfg",cfg);monkeypatch.setattr(service,"_rejudge_all",rejudge)
    actual=fresh(island_env);result=build(actual,dining_reservations=[first,later])
    assert result["dining_hint_id"]=="priority-first"
    assert geometry(actual)==geometry(expected)
    assert calls=={"cfg":len(single["modules"]),"judge":1}


def test_all_reservations_blocked_do_not_mutate_scene_or_rejudge(island_env,monkeypatch):
    before=deepcopy(island_env[2]);called=[]
    monkeypatch.setattr(island_env[0],"_rejudge_all",lambda *a:called.append(a))
    blocked=[reservation(f"blocked-{i}",[island_env[1].floor]) for i in range(16)]
    assert build(island_env,dining_reservations=blocked) is None
    assert island_env[2]==before and not called


def test_base_geometry_is_evaluated_once_regardless_of_number_of_blocked_reservations(island_env,monkeypatch):
    from core import kitchen_area
    original=kitchen_area.polygon_inside;calls=[]
    def inside(*args,**kw):calls.append(1);return original(*args,**kw)
    monkeypatch.setattr(kitchen_area,"polygon_inside",inside)
    blocked=reservation("blocked",[island_env[1].floor])
    assert build(fresh(island_env),dining_reservations=[blocked]) is None
    once=len(calls);assert once>0
    calls.clear()
    assert build(fresh(island_env),dining_reservations=[blocked]*16) is None
    assert len(calls)==once


def test_absent_and_single_reservation_keep_legacy_geometry_and_selected_id(island_env):
    original=fresh(island_env);base=build(original)
    joint=fresh(island_env);got=build(joint,dining_reservations=[None])
    assert geometry(joint)==geometry(original) and got["actual_size_mm"]==base["actual_size_mm"]
    assert got["dining_hint_id"] is None
    single=fresh(island_env);got=build(single,dining_reservation=reservation("single"))
    assert got["dining_hint_id"]=="single" and geometry(single)==geometry(original)


def test_explicit_empty_reservation_options_fail_closed(island_env):
    before=deepcopy(island_env[2])
    assert build(island_env,dining_reservations=[]) is None
    assert island_env[2]==before


def test_joint_is_deterministic_and_does_not_mutate_requested_reservations(island_env):
    options=[reservation("all-blocked",[island_env[1].floor]),reservation("valid")];before=deepcopy(options)
    a,b=fresh(island_env),fresh(island_env)
    ra=build(a,dining_reservations=options);rb=build(b,dining_reservations=options)
    assert ra["dining_hint_id"]==rb["dining_hint_id"]=="valid"
    assert ra==rb and geometry(a)==geometry(b) and options==before
