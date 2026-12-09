"""식탁 추천은 영역 안에서도 실제 벽·벽 두께·의자 인출 공간을 침범하지 않는다."""
import math

import pytest

from core.models import Room
from core.kitchen_dining import obstacles_for, overlap, reservations
from recommender.pose import rect


FLOOR = [[0, 0], [8, 0], [8, 6], [0, 6]]


def wall_room(start, end, thickness=.3, openings=()):
    return Room.model_validate({"walls": [{"wall_id": "barrier", "start": start, "end": end,
        "thickness_m": thickness, "scanned": {"length_m": math.dist(start, end), "height_m": 2.4}}],
        "floor": FLOOR, "openings": list(openings)})


def wall_footprint(room):
    w = room.walls[0]
    return rect([(w.start[i] + w.end[i])/2 for i in (0, 1)],
                math.atan2(w.end[1]-w.start[1], w.end[0]-w.start[0]),
                math.dist(w.start, w.end), w.thickness_m or .1)


@pytest.mark.parametrize("start,end,thickness", [
    ([.65, 0], [.65, 6], .4),
    ([.65, 6], [.65, 0], .4),
    ([0, 5.7], [8, 5.7], .3),
    ([.3, 1], [5.5, 5.7], .2),
    ([.03, 0], [.03, 6], None),
])
def test_table_and_chair_envelope_avoid_actual_wall_volume(start, end, thickness):
    room = wall_room(start, end, thickness)
    physical_wall = wall_footprint(room)
    choices = reservations(FLOOR, 4, obstacles_for(room, {}))
    assert choices, "벽을 피할 수 있는 다른 실제 공간은 계속 추천한다"
    assert all(not overlap(poly, physical_wall) for choice in choices
               for poly in [choice["table_polygon_m"], *choice["clearance_polygons_m"]])


def test_short_wall_inside_table_is_detected_even_when_table_corners_are_clear():
    old = reservations(FLOOR, 4)[0]
    points = old["table_polygon_m"]
    x, z = [sum(p[i] for p in points)/len(points) for i in (0, 1)]
    room = wall_room([x-.1, z], [x+.1, z], .1)
    physical_wall = wall_footprint(room)
    choices = reservations(FLOOR, 4, obstacles_for(room, {}))
    assert choices
    assert all(not overlap(poly, physical_wall) for choice in choices
               for poly in [choice["table_polygon_m"], *choice["clearance_polygons_m"]])


def test_wall_hitting_only_chair_pullout_also_excludes_that_position():
    old = reservations(FLOOR, 4)[0]
    points = old["table_polygon_m"]
    center = [sum(p[i] for p in points)/len(points) for i in (0, 1)]
    width,depth = old["dimensions_mm"][:2]
    along = [(points[1][i]-points[0][i])/(width/1000) for i in (0, 1)]
    across = [(points[3][i]-points[0][i])/(depth/1000) for i in (0, 1)]
    chair = [center[i]+across[i]*(depth/2000+.45) for i in (0, 1)]
    room = wall_room([chair[i]-.2*along[i] for i in (0, 1)],
                     [chair[i]+.2*along[i] for i in (0, 1)], .1)
    physical_wall = wall_footprint(room)
    assert not overlap(old["table_polygon_m"], physical_wall)
    assert overlap(old["clearance_polygons_m"][0], physical_wall)
    choices = reservations(FLOOR, 4, obstacles_for(room, {}))
    assert choices
    assert all(not overlap(poly, physical_wall) for choice in choices for poly in choice["clearance_polygons_m"])


def test_window_does_not_remove_the_wall_below_it_for_table_clearance():
    room = wall_room([.65, 0], [.65, 6], .4, [{"opening_id":"window", "type":"window", "wall_id":"barrier",
        "offset_m":0, "width_m":6, "height_m":1.2, "sill_m":.9}])
    choices = reservations(FLOOR, 4, obstacles_for(room, {}))
    assert choices
    assert all(not overlap(poly, wall_footprint(room)) for choice in choices for poly in choice["clearance_polygons_m"])


def test_no_usable_space_returns_no_table_hint_instead_of_one_through_walls():
    room = wall_room([0, 3], [8, 3], 6)
    assert reservations(FLOOR, 4, obstacles_for(room, {})) == []


def test_selected_zone_open_edges_are_not_invented_walls():
    room = Room.model_validate({"walls":[], "floor":FLOOR})
    assert obstacles_for(room, {}) == []
    assert reservations(FLOOR, 4, obstacles_for(room, {}))
