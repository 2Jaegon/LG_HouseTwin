"""도면 붙박이장: 근거가 있는 장 하나는 객체 하나, 글자만 있으면 확인 필요."""
import math
from pathlib import Path

import pytest

from core.models import Beam, MeasuredDims, Room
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
    assert (unit.bbox_m.w, unit.bbox_m.d, unit.bbox_m.h) == (1.8, 0.6, 2.4)
    assert unit.position == pytest.approx((1.0, 1.2, 0.4))
    assert (-math.sin(unit.yaw_rad), math.cos(unit.yaw_rad)) == pytest.approx((0, 1), abs=1e-3)
    assert unit.plan_builtin.label == "붙박이장" and unit.plan_builtin.door_count == 4
    assert unit.plan_builtin.estimated_fields == ["width", "depth", "height"]
    assert {"outline", "frontline", "text", "scaled_outline"} <= set(unit.plan_builtin.evidence)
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
    assert unit.plan_builtin.estimated_fields == ["width", "depth", *estimated]


@pytest.mark.parametrize("changes", [
    {"outline_mm": []}, {"frontline_mm": []},
    {"outline_mm": [(100, 100), (1900, 100), (1900, 100), (100, 100)]},
    {"frontline_mm": [(100, 400), (1900, 400)]},
    {"outline_mm": [(-100, 100), (1900, 100), (1900, 700), (-100, 700)]},
    {"height_mm": 3500}, {"height_mm": -1}, {"low": True, "height_mm": 2200},
    {"door_count": 0}, {"door_count": 65}, {"height_mm": float("nan")},
    {"outline_mm": [(100, 100), (1900, 100), (1800, 700), (100, 700)]},
    {"outline_mm": [(100, 100), (1900, 100), (1900, float("inf")), (100, 700)]},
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


def test_repeated_candidate_is_one_object():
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


def test_unknown_height_follows_local_measured_ceiling_and_lower_beam():
    from worker.plan_builtins import attach_builtins
    reading = plan([candidate()])
    room = room_from_plan(plan())
    walls = [w.model_copy(update={"measured": MeasuredDims(height_m=2.1 if w.wall_id == "w1" else 2.8)}) for w in room.walls]
    lower = room.model_copy(update={"walls": walls})
    unit, = builtins(attach_builtins(lower, reading, 0, 0, {}))
    assert unit.bbox_m.h == 2.1 and "height" in unit.plan_builtin.estimated_fields
    beam = Beam(beam_id="b1", start=(0, .5), end=(2, .5), thickness_m=.2, bottom_m=1.9, top_m=2.4)
    lower = lower.model_copy(update={"beams": [beam]})
    unit, = builtins(attach_builtins(lower, reading, 0, 0, {}))
    assert unit.bbox_m.h == 1.9
    blocked = attach_builtins(lower, plan([candidate(height_mm=2300)]), 0, 0, {})
    assert not builtins(blocked) and len(blocked.plan_builtin_reviews) == 1


def test_window_projection_and_door_swing_are_reviewed_but_low_cabinet_under_window_is_kept():
    window = PlanOpening(type="window", wall=0, offset_mm=100, width_mm=1800)
    blocked = room_from_plan(plan([candidate()], openings=[window]))
    assert not builtins(blocked) and len(blocked.plan_builtin_reviews) == 1
    low = room_from_plan(plan([candidate(height_mm=800, low=True)], openings=[window]))
    assert len(builtins(low)) == 1 and not low.plan_builtin_reviews
    door = PlanOpening(type="door", wall=0, offset_mm=100, width_mm=900, hinge="start", swing="left")
    near = candidate(outline_mm=[(100, 500), (900, 500), (900, 1100), (100, 1100)],
                     frontline_mm=[(100, 1100), (900, 1100)])
    blocked = room_from_plan(plan([near], openings=[door]))
    assert not builtins(blocked) and len(blocked.plan_builtin_reviews) == 1


def test_only_new_pixel_closet_front_is_raised_with_its_cabinet_to_the_ceiling():
    walls = WALLS + [PlanWall(x1=4060, y1=0, x2=4060, y2=4000, exterior=False)]
    room = room_from_plan(plan(walls=walls,
        openings=[PlanOpening(type="sliding_door", wall=4, offset_mm=300, width_mm=3400, closet=True, leaves=8),
                  PlanOpening(type="door", wall=0, offset_mm=500, width_mm=900)],
        symbols=[PlanSymbol(kind="closet", x1=4110, y1=300, x2=4900, y2=3700)]))
    unit, = builtins(room)
    assert unit.bbox_m.h == 2.4 and unit.position[1] == 1.2
    assert [(o.height_m, o.closet) for o in room.openings] == [(2.4, True), (2.1, False)]
    assert all(w.scanned.height_m == 2.4 for w in room.walls)


def test_orphan_pixel_symbol_without_a_front_is_reviewed_and_does_not_hide_a_room():
    room = room_from_plan(plan(symbols=[PlanSymbol(kind="closet", x1=100, y1=100, x2=1900, y2=700)]))
    assert not builtins(room) and len(room.plan_builtin_reviews) == 1
    assert not any(l.text == "붙박이장" for l in room.labels)


def test_existing_bounded_closet_cell_keeps_its_name_when_the_front_needs_review():
    walls = WALLS + [PlanWall(x1=4000, y1=0, x2=4000, y2=4000, exterior=False)]
    room = room_from_plan(plan(walls=walls, symbols=[PlanSymbol(kind="closet", x1=4100, y1=100, x2=4900, y2=3900)]))
    assert not builtins(room) and len(room.plan_builtin_reviews) == 1
    assert any(l.text == "붙박이장" for l in room.labels)


def test_pixel_geometry_can_supply_missing_outline_for_an_explicit_low_height_label():
    walls = WALLS + [PlanWall(x1=4060, y1=0, x2=4060, y2=4000, exterior=False)]
    room = room_from_plan(plan([{"label": "붙박이장", "anchor_mm": (4500, 2000), "height_mm": 900, "low": True}],
        walls=walls, openings=[PlanOpening(type="sliding_door", wall=4, offset_mm=300, width_mm=3400, closet=True, leaves=8)],
        symbols=[PlanSymbol(kind="closet", x1=4110, y1=300, x2=4900, y2=3700)]))
    unit, = builtins(room)
    assert unit.bbox_m.h == .9 and unit.plan_builtin.door_count == 8
    assert "height" not in unit.plan_builtin.estimated_fields and not room.plan_builtin_reviews
    assert room.openings[0].height_m == .9


def test_conflicting_door_count_does_not_override_the_pixel_evidence():
    walls = WALLS + [PlanWall(x1=4060, y1=0, x2=4060, y2=4000, exterior=False)]
    explicit = candidate(outline_mm=[(4110, 300), (4900, 300), (4900, 3700), (4110, 3700)],
                         frontline_mm=[(4110, 300), (4110, 3700)], door_count=4)
    room = room_from_plan(plan([explicit], walls=walls,
        openings=[PlanOpening(type="sliding_door", wall=4, offset_mm=300, width_mm=3400, closet=True, leaves=8)],
        symbols=[PlanSymbol(kind="closet", x1=4110, y1=300, x2=4900, y2=3700)]))
    unit, = builtins(room)
    assert unit.plan_builtin.door_count == 8 and len(room.plan_builtin_reviews) == 1


def test_whole_image_builtin_coordinates_follow_the_same_dimension_transform_as_walls():
    walls = [w.model_copy(update={k: getattr(w, k) + 300 for k in ('x1', 'y1', 'x2', 'y2')}) for w in WALLS]
    dims = [{"side": "top", "ticks": [300, 5300], "values": [5000]},
            {"side": "right", "ticks": [300, 4300], "values": [4000]}]
    shifted = candidate(outline_mm=[(400, 400), (2200, 400), (2200, 1000), (400, 1000)],
                        frontline_mm=[(400, 1000), (2200, 1000)], anchor_mm=(1300, 700))
    room = room_from_plan(plan([shifted], walls=walls, dims=dims, exact=False))
    unit, = builtins(room)
    assert unit.position == pytest.approx((1, 1.2, .4))
    assert unit.plan_builtin.source_id == builtins(room_from_plan(plan([candidate()])))[0].plan_builtin.source_id


def test_real_ai_coordinate_conflict_with_the_top_wall_is_reviewed_after_dimension_transform():
    # 합성 fixture를 실제 AI가 읽은 답의 좌표: 벽 원점300,300 / 장은 y300부터라 벽을 침범한다.
    walls = [w.model_copy(update={k: getattr(w, k) + 300 for k in ('x1', 'y1', 'x2', 'y2')}) for w in WALLS]
    dims = [{"side": "top", "ticks": [300, 5300], "values": [5000]},
            {"side": "right", "ticks": [300, 4300], "values": [4000]}]
    approximate = candidate(outline_mm=[(500, 300), (2300, 300), (2300, 900), (500, 900)],
                            frontline_mm=[(500, 900), (2300, 900)], anchor_mm=(1400, 600))
    room = room_from_plan(plan([approximate], walls=walls, dims=dims, exact=False))
    assert not builtins(room) and len(room.plan_builtin_reviews) == 1
    assert "벽" in room.plan_builtin_reviews[0].message


@pytest.mark.parametrize("name,count,review_count,ordinary", [("explicit", 1, 0, 2), ("dimensioned", 1, 0, 2),
                                                           ("label_only", 0, 1, 2), ("generic", 0, 0, 4)])
def test_synthetic_fixture_keeps_the_independent_builtin_and_ordinary_storage_separate(name, count, review_count, ordinary):
    path = Path(__file__).parents[1] / "fixtures" / "plan_builtins" / f"{name}.read.json"
    room = room_from_plan(PlanRead.model_validate_json(path.read_text(encoding="utf-8")))
    assert len(builtins(room)) == count and len(room.plan_builtin_reviews) == review_count
    assert len([o for o in room.objects if o.category == "storage" and o.plan_builtin is None]) == ordinary
    assert [label.text for label in room.labels] == ["침실"]


def test_rotated_outline_and_closed_polygon_preserve_drawn_dimensions_and_front():
    angle = math.pi / 6
    def rotate(p):
        x, y = p[0] - 1000, p[1] - 400
        return 2500 + math.cos(angle) * x - math.sin(angle) * y, 2000 + math.sin(angle) * x + math.cos(angle) * y
    c = candidate()
    outline = [rotate(p) for p in c["outline_mm"]]
    room = room_from_plan(plan([candidate(outline_mm=outline + [outline[0]], frontline_mm=[rotate(p) for p in c["frontline_mm"]])]))
    unit, = builtins(room)
    assert (unit.bbox_m.w, unit.bbox_m.d) == (1.8, .6)
    assert unit.yaw_rad == pytest.approx(angle, abs=.0001)


def test_outline_beyond_the_house_is_reviewed_without_clipping_or_new_walls():
    room = room_from_plan(plan([candidate(outline_mm=[(6000, 1000), (7800, 1000), (7800, 1600), (6000, 1600)],
                                         frontline_mm=[(6000, 1600), (7800, 1600)])]))
    assert not builtins(room) and "집 안쪽" in room.plan_builtin_reviews[0].message
    assert room.walls == room_from_plan(plan()).walls


def test_door_swing_beyond_the_passage_strip_respects_the_drawn_swing_side():
    c = candidate(outline_mm=[(100, 800), (900, 800), (900, 1400), (100, 1400)],
                  frontline_mm=[(100, 1400), (900, 1400)])
    door = PlanOpening(type="door", wall=0, offset_mm=100, width_mm=1800, hinge="start", swing="left")
    blocked = room_from_plan(plan([c], openings=[door]))
    assert not builtins(blocked) and "여는 범위" in blocked.plan_builtin_reviews[0].message
    clear = room_from_plan(plan([c], openings=[door.model_copy(update={"swing": "right"})]))
    assert len(builtins(clear)) == 1
    sliding = room_from_plan(plan([c], openings=[door.model_copy(update={"operation": "sliding"})]))
    assert len(builtins(sliding)) == 1
