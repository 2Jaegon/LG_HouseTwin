"""Installation geometry must not inherit photo-rig assumptions."""
import math

import pytest

from core.models import Clearance, Dims, Product, Room, ScannedDims, Wall
from recommender.cabinet import normalize
from recommender.cabinet_fit import judge
from recommender.fit import FitConfig, front_space
from recommender.pose import Pose, check_pose


def product(**extra):
    return Product(sku="T873MEE111", name="검증용 냉장고", category="refrigerator", zone_fit=["kitchen"],
                   install_type="freestanding", product_dims_mm=Dims(w=914, h=1787, d=918),
                   clearance_mm=Clearance(side=50, top=20, back=50), source_url=None,
                   source_checked_at=None, demo_only=True, **extra)


def cabinet(w=1100, h=1900, d=1000):
    return normalize({"kind": "fridge", "mode": "existing", "measured_mm": {"w": w, "h": h, "d": d}})


@pytest.mark.parametrize("axis,value", [("w", 1013), ("h", 1806), ("d", 967)])
def test_general_fridge_checks_each_measured_cavity_axis(axis, value):
    dims = dict(w=1100, h=1900, d=1000)
    dims[axis] = value
    result = judge(product(), cabinet(**dims), None)
    assert result["verdict"] == "no_fit"
    assert next(a for a in result["axes"] if a["axis"] == axis)["verdict"] == "no_fit"


def test_cavity_size_alone_does_not_certify_hinge_and_drawer_paths():
    result = judge(product(), cabinet(), None)
    assert result["verdict"] == "unknown"
    assert len(result["axes"]) == 3
    assert {c["code"] for c in result["checks"]} >= {"hinge_axis", "door_sweep", "drawer_pull"}
    assert all(c["status"] != "ok" for c in result["checks"])


def room():
    corners = [(0, 0), (4, 0), (4, 4), (0, 4)]
    return Room(walls=[Wall(wall_id=str(i), start=a, end=b, thickness_m=.1,
                            scanned=ScannedDims(length_m=4, height_m=2.4))
                       for i, (a, b) in enumerate(zip(corners, corners[1:]+corners[:1]))], objects=[], openings=[])


def lid():
    return Product(sku="K135LW123", name="검증용 뚜껑형", category="kimchi_refrigerator", zone_fit=["kitchen"],
                   install_type="freestanding", product_dims_mm=Dims(w=666, h=900, d=612),
                   clearance_mm=Clearance(side=100, top=0, back=100), install_mm={"lid_open_height": 1448},
                   source_url=None, source_checked_at=None, demo_only=True)


def shelf(bottom, *, z=1):
    return {"placement_id": "shelf", "sku": "decor:cab_wall", "center_xz": [2, z],
            "yaw_rad": math.pi/2, "size_m": [1, .1, .7], "base_m": bottom}


def test_top_lid_does_not_invent_a_front_swing():
    assert front_space(lid(), FitConfig()) == (None, False)


def test_lid_open_height_is_blocked_by_shelf_50mm_above_body():
    result = check_pose(room(), lid(), Pose((2, 1), math.pi/2), others=[shelf(.95)])
    assert result.verdict.value == "no_fit"
    reason = next(r for r in result.reasons if r["code"] == "lid_open_height" and r["ref"] == "shelf")
    assert (reason["have_mm"], reason["need_mm"], reason["short_mm"], reason["basis"]) == (950, 1448, 498, "official")


def test_low_furniture_in_front_does_not_block_upward_lid():
    low = {"placement_id": "low", "sku": "decor:table", "center_xz": [2, 1.956],
           "yaw_rad": math.pi/2, "size_m": [1, .5, .3]}
    result = check_pose(room(), lid(), Pose((2, 1), math.pi/2), others=[low])
    assert result.verdict.value != "no_fit"
    assert not any(r["code"] in ("front_blocked", "front_space_assumed") for r in result.reasons)


@pytest.mark.parametrize("bottom,blocked", [(1.447, True), (1.448, False), (1.449, False)])
def test_lid_open_height_boundary(bottom, blocked):
    result = check_pose(room(), lid(), Pose((2, 1), math.pi/2), others=[shelf(bottom)])
    assert any(r["code"] == "lid_open_height" for r in result.reasons) == blocked


def small_fridge():
    return Product(sku="B053S14", name="검증용 소형", category="refrigerator", zone_fit=["kitchen"],
                   install_type="freestanding", product_dims_mm=Dims(w=443, h=501, d=450),
                   clearance_mm=Clearance(side=0, top=0, back=0),
                   install_mm={"open_width":850, "open_depth":850, "opening_right":1},
                   source_url=None, source_checked_at=None, demo_only=True)


def test_opened_depth_is_from_rear_and_not_added_wholesale_to_front():
    assert front_space(small_fridge(), FitConfig()) == (400, False)


def test_full_opened_width_detects_obstacle_outside_closed_body():
    side = {"placement_id":"side", "sku":"decor:cab_tall", "center_xz":[2.5,1.3],
            "yaw_rad":math.pi/2, "size_m":[.1,1,.1]}
    result = check_pose(room(), small_fridge(), Pose((2,1),math.pi/2), others=[side])
    reason = next(r for r in result.reasons if r["code"] == "open_envelope" and r["ref"] == "side")
    assert (reason["direction"], reason["have_mm"], reason["need_mm"], reason["short_mm"]) == ("right", 228.5, 407, 178.5)
    assert result.verdict.value == "no_fit"


def test_opened_envelope_remains_unverified_for_other_model():
    result = check_pose(room(), small_fridge().model_copy(update={"install_mm":{}}), Pose((2,1),math.pi/2))
    assert any(r["code"] == "front_space_assumed" for r in result.reasons)


def test_catalog_has_exact_sourced_installation_values(tmp_path):
    from core.service import Service
    catalog = Service(storage=tmp_path).catalog
    t = catalog.get("T873MEE111")
    assert (t.clearance_mm.side, t.clearance_mm.back, t.clearance_mm.top) == (50,50,20)
    assert (t.required_space_mm.h, t.required_space_mm.d) == (1807,968)
    assert catalog.get("K135LW123").install_mm["lid_open_height"] == 1448
    assert catalog.get("B053S14").install_mm["open_width"] == 850
    assert catalog.get("B053S14").install_mm["open_depth"] == 850


def test_unknown_wall_height_does_not_crash_or_mean_zero_ceiling():
    r=Room(walls=[Wall(wall_id='unknown',start=(0,0),end=(4,0),
        scanned=ScannedDims(length_m=4,height_m=0))],floor=[(0,0),(4,0),(4,4),(0,4)],openings=[],objects=[])
    result=check_pose(r,small_fridge(),Pose((2,2),math.pi/2))
    assert result.verdict.value=='conditional'
    assert not any(x['code']=='ceiling_low' for x in result.reasons)
    assert any(x['code']=='open_geometry_unknown' for x in result.reasons)


def test_unknown_wall_does_not_hide_a_known_open_envelope_obstacle():
    r=Room(walls=[Wall(wall_id='unknown',start=(0,0),end=(4,0),
        scanned=ScannedDims(length_m=4,height_m=0))],floor=[(0,0),(4,0),(4,4),(0,4)],openings=[],objects=[])
    ob={'placement_id':'side','sku':'decor:cab_tall','center_xz':[2.5,2.3],
        'yaw_rad':math.pi/2,'size_m':[.1,1,.1]}
    result=check_pose(r,small_fridge(),Pose((2,2),math.pi/2),others=[ob])
    assert result.verdict.value=='no_fit'
    assert any(x['code']=='open_envelope' for x in result.reasons)


def test_cabinet_sync_cannot_erase_known_open_envelope_violation(tmp_path):
    from core.service import Service
    svc=Service(storage=tmp_path)
    cfg=cabinet(w=1000,h=1500,d=800)
    host={'placement_id':'host','sku':'decor:cab_fridge','center_xz':[2,2],'yaw_rad':math.pi/2,
          'size_m':[cfg['outer_mm'][a]/1000 for a in 'whd'],'base_m':0,'cab':cfg}
    at,yaw=svc._cab_slot(host,[.443,.501,.450],'B053S14')
    app={'placement_id':'rf','sku':'B053S14','center_xz':at,'yaw_rad':yaw,'size_m':[.443,.501,.450],
         'base_m':0,'in_cab':'host','verdict':'no_fit','reasons':[{'code':'open_envelope','verdict':'no_fit','label':'확보 공간 부족'}]}
    ob={'placement_id':'side','sku':'decor:table','center_xz':[at[0]+.58,at[1]+.5],
        'yaw_rad':math.pi/2,'size_m':[.1,.5,.1]}
    project={'scene_state':{'placements':[host,app,ob]}}
    svc._cabinets_sync(project,room())
    assert app['verdict']=='no_fit'
    assert any(c['code']=='open_envelope' and c['status']=='blocked' for c in host['cab_check']['checks'])


@pytest.mark.parametrize('hidden',[False,True])
def test_cabinet_sync_uses_same_hidden_openings_as_pose_check(tmp_path,hidden):
    from core.models import Opening
    from core.service import Service
    svc=Service(storage=tmp_path)
    wall=Wall(wall_id='side',start=(2.58,1),end=(2.58,3),thickness_m=.1,
              scanned=ScannedDims(length_m=2,height_m=2.4))
    r=Room(walls=[wall],floor=[(0,0),(6,0),(6,6),(0,6)],objects=[],
           openings=[Opening(opening_id='hidden-window',wall_id='side',type='window',
                             offset_m=0,width_m=2,height_m=2.4,sill_m=0)])
    cfg=cabinet(w=2000,h=1500,d=450)
    host={'placement_id':'host','sku':'decor:cab_fridge','center_xz':[2,2],'yaw_rad':math.pi/2,
          'size_m':[cfg['outer_mm'][a]/1000 for a in 'whd'],'base_m':0,'cab':cfg}
    at,yaw=svc._cab_slot(host,[.443,.501,.450],'B053S14')
    app={'placement_id':'rf','sku':'B053S14','center_xz':at,'yaw_rad':yaw,'size_m':[.443,.501,.450],
         'base_m':0,'in_cab':'host','verdict':'unknown','reasons':[]}
    project={'scene_state':{'placements':[host,app],
                            'hidden_openings':['hidden-window'] if hidden else []}}
    before=svc._judge(r,project,svc.catalog.get(app['sku']),Pose(tuple(at),yaw),'rf')
    assert any(c['code']=='open_envelope' for c in before.reasons) is hidden
    svc._cabinets_sync(project,r)
    checks=host['cab_check']['checks']
    assert any(c['code']=='open_envelope' and c['status']=='blocked' for c in checks) is hidden
    if hidden:
        assert app['verdict']=='no_fit'


@pytest.mark.parametrize('gap',[19.5,19.6,19.9])
def test_reported_top_gap_cannot_approve_less_than_official20mm(gap):
    from recommender.gaps import measure
    p=product()
    upper=shelf((p.product_dims_mm.h+gap)/1000)
    result=measure(room(),p,Pose((2,1),math.pi/2),others=[upper])
    assert result['top']['mm']==pytest.approx(gap,abs=.01)
    assert result['top']['ok'] is False
