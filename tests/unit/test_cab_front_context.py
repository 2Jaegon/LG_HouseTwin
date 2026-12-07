"""전면 설치 검사에 실제 벽 solid, scan, 다른 가전을 빠짐없이 전달한다."""
import pytest
from core.models import Room, RoomObject, BBox, Opening, Wall, ScannedDims
from core.service import Service


@pytest.fixture
def svc(tmp_path):
    return Service(storage=tmp_path / "st")


def setup():
    host = {"placement_id": "host", "sku": "decor:cab_dishwasher", "size_m": [.636, .85, .6], "center_xz": [2, 2], "yaw_rad": 0}
    app = {"placement_id": "app", "sku": "DUE5BGL2E", "in_cab": "host", "center_xz": [2, 2], "size_m": [.598, .815, .567], "base_m": 0, "yaw_rad": 0}
    p = {"scene_state": {"placements": [host, app]}}
    return p, host, app


def room(opening=None):
    return Room(walls=[Wall(wall_id="wall", start=(2.4, 1), end=(2.4, 3), thickness_m=.1,
                           scanned=ScannedDims(length_m=2, height_m=2.4))], openings=[opening] if opening else [])


def opening(kind="door", sill=0, offset=.5, width=1):
    return Opening(opening_id="opening", type=kind, wall_id="wall", offset_m=offset, width_m=width, height_m=1.8, sill_m=sill)


def test_wall_solid_blocks_but_real_door_opening_does_not(svc):
    p, host, app = setup()
    solid = svc._cab_front_context(p, host, app, room())
    assert solid["front_checked"] and solid["front"][0]["dist_mm"] == pytest.approx(66.5)
    hole = svc._cab_front_context(p, host, app, room(opening()))
    assert hole["front_checked"] and hole["front"] == []


def test_model_envelope_in_front_of_dishwasher_is_checked_before_the_nominal_body(svc):
    p,host,app=setup()
    # Body begins 816.5mm away, but its real reverse-facing front projects 300mm into that space.
    p["scene_state"]["placements"].append({"placement_id":"oversize","sku":"decor:basecab",
        "center_xz":[3.2,2],"yaw_rad":3.141592653589793,"size_m":[.6,1,.2],"env_m":{"front":.3}})
    got=svc._cab_front_context(p,host,app,Room(walls=[]))
    assert got["front_checked"]
    assert next(x for x in got["front"] if x["id"]=="oversize")["dist_mm"]==pytest.approx(516.5)


def test_partial_opening_leaves_real_side_wall_in_front_strip(svc):
    p, host, app = setup()
    got = svc._cab_front_context(p, host, app, room(opening(offset=.5, width=.5)))
    assert got["front"]


def test_window_height_is_subtracted_instead_of_blocking_the_whole_wall(svc):
    p, host, app = setup(); app["base_m"] = .3
    assert svc._cab_front_context(p, host, app, room(opening("window", sill=.2)))["front"] == []
    assert svc._cab_front_context(p, host, app, room(opening("window", sill=1.3)))["front"]


def test_hidden_wall_and_scan_are_omitted_but_scan_width_axis_is_preserved(svc):
    p, host, app = setup()
    scanned = RoomObject(object_id="scan", category="cabinet", bbox_m=BBox(w=1, h=1, d=.1), position=(3, .5, 2), yaw_rad=0)
    r = Room(walls=[], objects=[scanned])
    got = svc._cab_front_context(p, host, app, r)
    assert got["front"][0]["dist_mm"] == pytest.approx(216.5)
    p["scene_state"]["hidden_objects"] = ["scan"]
    assert svc._cab_front_context(p, host, app, r)["front"] == []
    p["scene_state"]["hidden_walls"] = ["wall"]
    assert svc._cab_front_context(p, host, app, room())["front"] == []


def test_only_own_host_and_child_are_excluded_other_hosted_appliance_still_blocks(svc):
    p, host, app = setup()
    other = {"placement_id": "other_app", "in_cab": "other_host", "sku": "DUE5BGL2E", "center_xz": [2.7, 2],
             "yaw_rad": 0, "size_m": [.598, .815, .2], "base_m": 0}
    p["scene_state"]["placements"].append(other)
    got = svc._cab_front_context(p, host, app, Room(walls=[]))
    assert {x["id"] for x in got["front"]} == {"other_app"}


def test_missing_room_keeps_geometry_confirmation_unknown(svc):
    p, host, app = setup()
    assert not svc._cab_front_context(p, host, app)["front_checked"]
