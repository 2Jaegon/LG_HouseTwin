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
