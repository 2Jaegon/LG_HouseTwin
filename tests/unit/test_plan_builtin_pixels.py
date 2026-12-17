"""명시 후보만 기존 픽셀 선에 연결한다. 치수 숫자는 고정 입력, AI 호출은 하지 않는다."""
import json
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from core import plan_read
from worker import plan_builtins
from worker.plan_room import PlanBuiltinCandidate, room_from_plan
from worker.plan_vector import vectorize


FIXTURES = Path(__file__).parents[1] / "fixtures" / "plan_builtins"


def test_actual_ai_candidate_uses_unique_connected_strokes_without_moving_walls():
    image = Image.open(FIXTURES / "dimensioned.png")
    values = json.loads((FIXTURES / "dimensioned.read.json").read_text(encoding="utf-8"))["dim_values"]
    res = vectorize(image, values)
    before = res.plan.model_dump()
    # 2026-12-17 실제 AI 공간 읽기에서 잘못 답한 좌표. 정답 좌표로 바꾸어 fixture를 통과시키지 않는다.
    candidate = PlanBuiltinCandidate(outline_mm=[(59.7, -76.1), (1728.8, -76.1), (1728.8, 695.3), (59.7, 695.3)],
                                     frontline_mm=[(59.7, 695.3), (1728.8, 695.3)], anchor_mm=(573.3, 364.3), door_count=4)
    result = plan_read._refine_builtin(candidate, image, res)
    assert result.outline_mm == [(100, 100), (1900, 100), (1900, 700), (100, 700)]
    assert result.frontline_mm == [(100, 700), (1900, 700)]
    assert "pixel_outline" in result.evidence
    assert res.plan.model_dump() == before
    room = room_from_plan(res.plan.model_copy(update={"builtins": [result]}))
    assert len([ob for ob in room.objects if ob.plan_builtin]) == 1
    assert "pixel_outline" in next(ob for ob in room.objects if ob.plan_builtin).plan_builtin.evidence
    assert room.plan_builtin_reviews == []


def drawn(rectangles):
    image = Image.new("RGB", (320, 180), "white")
    draw = ImageDraw.Draw(image)
    for rect in rectangles:
        draw.rectangle(rect, outline="black", width=1)
    return image


def test_pixel_outline_does_not_invent_geometry_for_label_only_or_missing_front():
    image = drawn([(40, 30, 220, 90)])
    assert plan_builtins.pixel_outline(image, [], [], [], 10) is None
    assert plan_builtins.pixel_outline(image, [(40, 30), (220, 30), (220, 90), (40, 90)], [], [], 10) is None


@pytest.mark.parametrize("kind", ["missing", "ambiguous", "distant"])
def test_pixel_outline_rejects_incomplete_ambiguous_or_distant_strokes(kind):
    image = drawn([(40, 30, 220, 90)])
    if kind == "missing":
        ImageDraw.Draw(image).line([(70, 90), (190, 90)], fill="white", width=3)
    elif kind == "ambiguous":
        ImageDraw.Draw(image).rectangle((43, 33, 217, 87), outline="black", width=1)
    else:
        image = drawn([(80, 70, 260, 130)])
    assert plan_builtins.pixel_outline(image, [(40, 30), (220, 30), (220, 90), (40, 90)],
                                       [(40, 90), (220, 90)], [], 10) is None


def test_pixel_outline_reuses_only_the_candidate_neighbourhood():
    image = drawn([(40, 30, 220, 90), (260, 30, 300, 90)])
    got = plan_builtins.pixel_outline(image, [(39, 29), (219, 29), (219, 89), (39, 89)],
                                      [(39, 89), (219, 89)], [], 10)
    assert got == ([(40, 30), (220, 30), (220, 90), (40, 90)], [(40, 90), (220, 90)])
