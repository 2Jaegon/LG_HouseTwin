"""도면 붙박이장: 근거가 있는 장 하나는 객체 하나, 글자만 있으면 확인 필요."""
import math

import pytest

from core.models import Room
from worker.plan_room import PlanOpening, PlanRead, PlanSpace, PlanSymbol, PlanWall, room_from_plan


WALLS = [PlanWall(x1=0, y1=0, x2=5000, y2=0), PlanWall(x1=5000, y1=0, x2=5000, y2=4000),
         PlanWall(x1=5000, y1=4000, x2=0, y2=4000), PlanWall(x1=0, y1=4000, x2=0, y2=0)]


def candidate(**changes):
    return {"label": "붙박이장", "outline_mm": [(100, 100), (1900, 100), (1900, 700), (100, 700)],
            "frontline_mm": [(100, 700), (1900, 700)], "door_count": 4, **changes}


def plan(builtins=(), **changes):
    return PlanRead.model_validate({"readable": True, "scale_from": "dimensions", "walls": WALLS,
                                    "exact": True, "builtins": list(builtins), **changes})


def builtins(room):
    return [o for o in room.objects if getattr(o, "plan_builtin", None)]


def test_outline_and_frontline_make_one_independent_builtin_with_assumed_height():
    before = room_from_plan(plan())
    room = room_from_plan(plan([candidate()]))
    unit, = builtins(room)
    assert unit.category == "storage"
    assert (unit.bbox_m.w, unit.bbox_m.d, unit.bbox_m.h) == (1.8, 0.6, 2.2)
    assert unit.position == pytest.approx((1.0, 1.1, 0.4))
    assert (-math.sin(unit.yaw_rad), math.cos(unit.yaw_rad)) == pytest.approx((0, 1), abs=1e-3)
    assert unit.plan_builtin.label == "붙박이장" and unit.plan_builtin.door_count == 4
    assert unit.plan_builtin.estimated_fields == ["height"]
    assert {"outline", "frontline", "text"} <= set(unit.plan_builtin.evidence)
    assert room.walls == before.walls and room.openings == before.openings
    assert not room.plan_builtin_reviews
    assert Room.model_validate_json(room.model_dump_json()) == room


@pytest.mark.parametrize("label", ["붙박이장", "붙박이 장", " 붙박이\n장 "])
def test_text_only_is_reviewed_without_hiding_the_bedroom_or_filling_its_wall(label):
    spaces = [PlanSpace(names=["침실", label], x_mm=2500, y_mm=2000)]
    before = room_from_plan(plan(spaces=[PlanSpace(names=["침실"], x_mm=2500, y_mm=2000)]))
    room = room_from_plan(plan(spaces=spaces))
    assert room.objects == []
    assert [s.text for s in room.labels] == ["침실"]
    review, = room.plan_builtin_reviews
    assert review.label == "붙박이장" and "확인" in review.message
    assert room.walls == before.walls and room.openings == before.openings


@pytest.mark.parametrize("label", ["수납장", "옷장", "드레스룸"])
def test_other_storage_and_dressing_room_labels_are_not_converted(label):
    room = room_from_plan(plan([candidate(label=label)], spaces=[PlanSpace(names=[label], x_mm=2500, y_mm=2000)]))
    assert not builtins(room) and not room.plan_builtin_reviews
    assert [s.text for s in room.labels] == [label]


@pytest.mark.parametrize("changes,expected,estimated", [
    ({"height_mm": 900, "low": True}, 0.9, []),
    ({"height_mm": 1850}, 1.85, []),
    ({"low": True}, 0.9, ["height"]),
])
def test_explicit_height_and_low_cabinet_are_not_promoted_to_ceiling(changes, expected, estimated):
    unit, = builtins(room_from_plan(plan([candidate(**changes)])))
    assert unit.bbox_m.h == expected and unit.position[1] == expected / 2
    assert unit.plan_builtin.estimated_fields == estimated


@pytest.mark.parametrize("changes", [
    {"outline_mm": []}, {"frontline_mm": []},
    {"outline_mm": [(100, 100), (1900, 100), (1900, 100), (100, 100)]},
    {"frontline_mm": [(100, 400), (1900, 400)]},
    {"outline_mm": [(-100, 100), (1900, 100), (1900, 700), (-100, 700)]},
    {"height_mm": 3500}, {"height_mm": -1}, {"low": True, "height_mm": 2200},
])
def test_incomplete_or_conflicting_geometry_requires_review_without_objects(changes):
    room = room_from_plan(plan([candidate(**changes)]))
    assert not builtins(room)
    assert len(room.plan_builtin_reviews) == 1


def test_builtin_crossing_a_real_wall_or_a_doorway_is_not_created():
    crossing = WALLS + [PlanWall(x1=1000, y1=0, x2=1000, y2=4000, exterior=False)]
    room = room_from_plan(plan([candidate()], walls=crossing))
    assert not builtins(room) and len(room.plan_builtin_reviews) == 1
    room = room_from_plan(plan([candidate()], openings=[PlanOpening(type="door", wall=0, offset_mm=600, width_mm=900)]))
    assert not builtins(room) and len(room.plan_builtin_reviews) == 1


def test_ids_do_not_depend_on_symbol_order_outline_order_or_plan_origin():
    a, b = candidate(), candidate(outline_mm=[(3100, 3300), (4900, 3300), (4900, 3900), (3100, 3900)],
                                  frontline_mm=[(3100, 3300), (4900, 3300)])
    first = room_from_plan(plan([a, b]))
    offset = (12300, -4500)
    walls = [w.model_copy(update={k: getattr(w, k) + offset[0 if k.startswith('x') else 1]
                                for k in ('x1', 'y1', 'x2', 'y2')}) for w in reversed(WALLS)]
    shifted = []
    for c in (b, a):
        shifted.append({**c, **{key: [(x + offset[0], y + offset[1]) for x, y in reversed(c[key])]
                                for key in ('outline_mm', 'frontline_mm')}})
    second = room_from_plan(plan(shifted, walls=walls))
    assert len(builtins(first)) == len(builtins(second)) == 2
    assert {o.object_id for o in builtins(first)} == {o.object_id for o in builtins(second)}
    assert {o.plan_builtin.source_id for o in builtins(first)} == {o.plan_builtin.source_id for o in builtins(second)}


def test_repeated_candidate_is_one_object_and_different_front_directions_remain_distinct():
    room = room_from_plan(plan([candidate(), candidate(outline_mm=list(reversed(candidate()["outline_mm"])))]))
    assert len(builtins(room)) == 1 and not room.plan_builtin_reviews


def test_legacy_pixel_closet_is_one_object_with_all_door_leaves_and_text_association():
    walls = WALLS + [PlanWall(x1=4060, y1=0, x2=4060, y2=4000, exterior=False)]
    kwargs = {"walls": walls, "openings": [PlanOpening(type="sliding_door", wall=4, offset_mm=300,
                                                       width_mm=3400, closet=True, leaves=8)],
              "symbols": [PlanSymbol(kind="closet", x1=4110, y1=300, x2=4900, y2=3700)],
              "spaces": [PlanSpace(names=["붙박이 장"], x_mm=4500, y_mm=2000)]}
    room = room_from_plan(plan(**kwargs))
    unit, = builtins(room)
    assert unit.bbox_m.w == 3.4 and unit.bbox_m.d == 0.79
    assert unit.plan_builtin.door_count == 8 and "door_symbol" in unit.plan_builtin.evidence
    assert not room.plan_builtin_reviews
    assert len(room.objects) == 1


def test_existing_saved_storage_objects_gain_no_builtin_metadata_on_validation():
    room = Room.model_validate({"walls": [], "objects": [{"object_id": "cl1a", "category": "storage",
        "bbox_m": {"w": .8, "h": 2.2, "d": .6}, "position": [1, 1.1, 1]}]})
    assert room.objects[0].plan_builtin is None and room.plan_builtin_reviews == []


def test_scale_from_door_width_is_not_reported_as_measured_builtin_geometry():
    unit, = builtins(room_from_plan(plan([candidate()], scale_from="door_width")))
    assert {"width", "depth", "position", "height"} <= set(unit.plan_builtin.estimated_fields)
