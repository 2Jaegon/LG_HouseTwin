"""Portable supports and microwave door geometry must use distinct installation rules."""
import json
import math
from pathlib import Path

from core.models import BBox, Product, Room, RoomObject, ScannedDims, Wall
from recommender.fit import FitConfig, Verdict, front_space
from recommender.pose import Pose, can_sit, check_pose, needs_counter


def product(sku):
    rows = json.loads((Path(__file__).resolve().parents[2] / "data/catalog/products.json").read_text(encoding="utf8"))["products"]
    return Product.model_validate(next(p for p in rows if p["sku"] == sku))


def room(objects=()):
    points = [(0, 0), (5, 0), (5, 5), (0, 5)]
    return Room(walls=[Wall(wall_id=f"w{i}", start=a, end=points[(i+1)%4], thickness_m=.1,
                           scanned=ScannedDims(length_m=5, height_m=2.8)) for i, a in enumerate(points)], objects=list(objects))


POSE = Pose((2., 2.), math.pi/2)
HOST = {"id": "table", "center_xz": [2., 2.], "yaw_rad": 0., "w": 2., "d": 1., "top_m": .85}


def test_portable_cooktop_does_not_require_recessed_counter_but_builtin_does():
    assert needs_counter(product("HEI1V9E")) is False
    assert needs_counter(product("BEI3ANBLE")) is True
    assert can_sit(product("HEI1V9E")) is True


def test_portable_without_support_cannot_be_approved_on_floor():
    out = check_pose(room(), product("HEI1V9E"), POSE)
    assert out.verdict == Verdict.NO_FIT
    assert any(r["code"] == "needs_support_surface" for r in out.reasons)


def test_portable_on_actual_table_keeps_unknown_conditions():
    out = check_pose(room(), product("HEI1V9E"), POSE, host=HOST)
    assert out.on == "table" and out.base_m == .85
    assert out.verdict == Verdict.CONDITIONAL
    assert not any(r["code"] in ("needs_counter", "needs_support_surface") for r in out.reasons)


def test_microwave_missing_opening_measurement_is_explicit_assumption():
    p = product("MW23FDI")
    assert front_space(p, FitConfig(front_default_mm=600)) == (600, True)
    out = check_pose(room(), p, POSE, host=HOST)
    assert out.verdict == Verdict.CONDITIONAL
    assert any(r["code"] == "front_space_assumed" for r in out.reasons)


def test_microwave_obstacle_40mm_in_front_is_blocked():
    p = product("MW23FDI")
    obstruction = RoomObject(object_id="front40", category="storage", bbox_m=BBox(w=.6, h=1.5, d=.2),
                             position=(2., .75, 2.+p.product_dims_mm.d/2000+.04+.1))
    out = check_pose(room([obstruction]), p, POSE, host=HOST)
    assert out.verdict == Verdict.NO_FIT
    assert any(r["code"] == "front_blocked" and r["ref"] == "front40" for r in out.reasons)
    assert any(r["code"] == "front_space_assumed" for r in out.reasons)


def test_microwave_front_obstacle_below_support_does_not_block_door():
    p = product("MW23FDI")
    low = RoomObject(object_id="low", category="table", bbox_m=BBox(w=.6, h=.4, d=.2),
                     position=(2., .2, 2.+p.product_dims_mm.d/2000+.04+.1))
    out = check_pose(room([low]), p, POSE, host=HOST)
    assert out.verdict == Verdict.CONDITIONAL
    assert not any(r["code"] == "front_blocked" for r in out.reasons)


def test_builtin_microwave_does_not_inherit_freestanding_assumption():
    p = product("MW23FDI").model_copy(update={"install_type": "built_in"})
    assert front_space(p, FitConfig()) == (None, False)
