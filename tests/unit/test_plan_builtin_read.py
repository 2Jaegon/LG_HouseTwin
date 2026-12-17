"""AI는 붙박이장 글자와 그려진 근거를 읽고, 좌표와 생성 여부는 코드가 정한다."""
from types import SimpleNamespace
from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from core import plan_read
from worker.plan_room import PlanRead, PlanWall, room_from_plan


def test_whole_image_schema_requests_builtin_evidence_and_does_not_guess_from_text():
    schema = PlanRead.model_json_schema()
    assert "builtins" in schema["properties"]
    assert "붙박이" in plan_read.SYSTEM and "frontline" in plan_read.SYSTEM and "outline" in plan_read.SYSTEM
    assert "붙박이" in plan_read.SPACE_SYSTEM


def test_space_reader_maps_crop_geometry_to_plan_mm_and_keeps_text_only_as_review(monkeypatch):
    walls = [PlanWall(x1=0, y1=0, x2=5000, y2=0), PlanWall(x1=5000, y1=0, x2=5000, y2=4000),
             PlanWall(x1=5000, y1=4000, x2=0, y2=4000), PlanWall(x1=0, y1=4000, x2=0, y2=0)]
    plan = PlanRead(readable=True, scale_from="dimensions", walls=walls, exact=True)
    res = SimpleNamespace(plan=plan, knots={"x": [SimpleNamespace(px=0, mm=0), SimpleNamespace(px=500, mm=5000)],
                                           "y": [SimpleNamespace(px=0, mm=0), SimpleNamespace(px=400, mm=4000)]})
    # Crop origin + normalized coords produce the visible 1800 x 600 mm outline, front facing +y.
    crop = Image.new("RGB", (500, 400), "white")
    ImageDraw.Draw(crop).rectangle((10, 10, 190, 70), outline="black")
    def crops(*args, **kwargs):
        result = ([crop], [(2.5, 2.0)])
        return (*result, [{"box": (0, 0, 500, 400), "scale": 1.0}]) if kwargs.get("include_transforms") else result
    monkeypatch.setattr(plan_read, "space_crops", crops)
    got = plan_read.SpaceRead.model_validate({"cells": [{"n": 1, "names": ["침실", "붙박이 장"], "builtins": [
        {"label": "붙박이장", "outline": [[.02, .025], [.38, .025], [.38, .175], [.02, .175]],
         "frontline": [[.02, .175], [.38, .175]], "anchor": [.2, .1], "door_count": 4},
        {"label": "붙박이 장", "anchor": [.8, .8]}]}]})
    monkeypatch.setattr(plan_read, "_ask", lambda *args, **kwargs: got)
    candidates = []
    spaces = plan_read._read_spaces(crop, res, "plan.png", object(), "openai", builtins=candidates)
    assert [s.names for s in spaces] == [["침실"]]
    assert len(candidates) == 2
    assert candidates[0].outline_mm == [(100, 100), (1900, 100), (1900, 700), (100, 700)]
    room = room_from_plan(plan.model_copy(update={"spaces": spaces, "builtins": candidates}))
    assert len([o for o in room.objects if o.plan_builtin]) == 1
    assert len(room.plan_builtin_reviews) == 1


def test_space_schema_does_not_turn_general_storage_into_a_builtin():
    got = plan_read.SpaceRead.model_validate({"cells": [{"n": 1, "names": ["드레스룸", "수납장"]}]})
    assert got.cells[0].builtins == []


def test_optional_review_sketch_shows_builtin_outline_and_frontline_separately():
    fixture = Path(__file__).parents[1] / "fixtures" / "plan_builtins" / "explicit.read.json"
    reading = PlanRead.model_validate_json(fixture.read_text(encoding="utf-8"))
    image = Image.open(BytesIO(plan_read.plan_sketch(reading)))
    colours = {colour for _, colour in image.getcolors(image.width * image.height)}
    assert (125, 60, 152) in colours and (0, 128, 90) in colours
    assert "붙박이장" in plan_read.REVIEW and "전면선" in plan_read.REVIEW and "원점" in plan_read.REVIEW


def test_optional_review_does_not_draw_a_guessed_box_for_text_only():
    fixture = Path(__file__).parents[1] / "fixtures" / "plan_builtins" / "label_only.read.json"
    reading = PlanRead.model_validate_json(fixture.read_text(encoding="utf-8"))
    image = Image.open(BytesIO(plan_read.plan_sketch(reading)))
    colours = {colour for _, colour in image.getcolors(image.width * image.height)}
    assert (160, 110, 0) in colours
    assert (125, 60, 152) not in colours and (0, 128, 90) not in colours
