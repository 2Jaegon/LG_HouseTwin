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
    assert any(r["code"] == "lid_open_height" and r["ref"] == "shelf" for r in result.reasons)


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
    assert any(r["code"] == "open_envelope" and r["ref"] == "side" for r in result.reasons)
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
