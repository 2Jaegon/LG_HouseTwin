"""도면 벽 두께: 그림에 그려진 벽의 두 면 사이를 잰다 (2026-12-08, 1단계 마무리).

전에는 바깥벽 200 mm, 안벽 100 mm로 정해 두었다. 우리 집 도면은 바깥벽을 약 290 mm, 안벽을 약 200 mm로 그렸으니
3D 방이 도면보다 벽 면마다 5 cm쯤 넓었다. 중심선은 치수 눈금 자리 그대로, 두께만 그린 대로.
"""
import io

import pytest
from PIL import Image, ImageDraw, ImageFilter

from plan_synth import draw_plan
from worker.plan_faces import face_widths, width_classes
from worker.plan_pixels import PxWall
from worker.plan_room import room_from_plan
from worker.plan_vector import vectorize


def canvas():
    img = Image.new("L", (300, 200), 255)
    return img, ImageDraw.Draw(img)


def blur(img):
    return img.filter(ImageFilter.GaussianBlur(0.8)).convert("RGB")  # 스캔·JPEG처럼 가장자리가 번진 그림


def test_width_is_the_distance_between_the_two_drawn_faces():
    img, d = canvas()
    d.rectangle([20, 97, 279, 102], fill=0)   # 가로벽 6 px
    d.rectangle([148, 20, 151, 96], fill=0)   # 세로벽 4 px (가로벽에 닿는다)
    (a,), (b,) = face_widths(blur(img), [PxWall(True, 100, 20, 280, 6), PxWall(False, 150, 20, 97, 4)])
    assert a[:2] == (20, 280) and a[2] == pytest.approx(6, abs=0.3)
    assert b[2] == pytest.approx(4, abs=0.3)


def test_things_drawn_against_the_wall_do_not_thicken_it():
    img, d = canvas()
    d.rectangle([20, 97, 279, 102], fill=0)
    d.rectangle([60, 103, 110, 125], fill=0)  # 벽에 붙여 그린 가구
    (a,), = face_widths(blur(img), [PxWall(True, 100, 20, 280, 6)])
    assert a[2] == pytest.approx(6, abs=0.3)


def test_a_line_drawn_thick_then_thin_is_cut_where_another_wall_meets_it():
    img, d = canvas()
    d.rectangle([20, 96, 149, 103], fill=0)   # 8 px
    d.rectangle([150, 98, 279, 102], fill=0)  # 5 px, 같은 줄
    d.rectangle([148, 20, 152, 180], fill=0)  # 두께가 바뀌는 자리를 지나는 벽
    a, b = face_widths(blur(img), [PxWall(True, 100, 20, 280, 8), PxWall(False, 150.5, 20, 181, 5)])
    assert [(p[0], p[1]) for p in a] == [(20, 150.5), (150.5, 280)]
    assert a[0][2] == pytest.approx(8, abs=0.3) and a[1][2] == pytest.approx(5, abs=0.3)
    assert len(b) == 1 and b[0][2] == pytest.approx(5, abs=0.3)  # 두께가 같은 벽은 나누지 않는다


def test_a_wall_too_short_or_too_cluttered_to_measure_has_no_width():
    img, d = canvas()
    d.rectangle([20, 97, 24, 102], fill=0)
    (a,), = face_widths(blur(img), [PxWall(True, 100, 20, 25, 6)])
    assert a[2] is None


@pytest.mark.slow
@pytest.mark.parametrize("name,kw", [("a", {}), ("b", dict(furniture=True, jpeg=70)), ("a", dict(wall="gray"))])
def test_plan_walls_carry_the_drawn_thickness(name, kw):
    data, truth = draw_plan(name, **kw)
    out = vectorize(Image.open(io.BytesIO(data)), truth["values"])
    # 합성 도면은 벽 띠를 양 끝 픽셀까지 칠해 한 픽셀(13 mm)쯤 두껍다: 바깥벽 200 → 213, 안벽 100 → 107 ~ 120
    for w in out.plan.walls:
        assert (200 <= w.thickness_mm <= 220) if w.exterior else (100 <= w.thickness_mm <= 120), w
    assert len({w.thickness_mm for w in out.plan.walls}) == 2  # 종류마다 한 값: 같은 종류 벽이 서로 다른 두께로 서지 않는다
    room = room_from_plan(out.plan)
    assert all(0.2 <= w.thickness_m <= 0.22 or 0.1 <= w.thickness_m <= 0.12 for w in room.walls)


def test_plan_without_measured_thickness_keeps_the_old_default():
    from worker.plan_room import PlanRead, PlanWall
    plan = PlanRead(readable=True, scale_from="dimensions", exact=True, walls=[
        PlanWall(x1=0, y1=0, x2=4000, y2=0), PlanWall(x1=4000, y1=0, x2=4000, y2=3000), PlanWall(x1=4000, y1=3000, x2=0, y2=3000),
        PlanWall(x1=0, y1=3000, x2=0, y2=0), PlanWall(x1=2000, y1=0, x2=2000, y2=3000, exterior=False, thickness_mm=180)])
    room = room_from_plan(plan)
    assert sorted({w.thickness_m for w in room.walls}) == [0.18, 0.2]


# ---- 두께 종류: 그림에서 잰 폭은 같은 종류 벽끼리도 ±0.5 px 흔들린다. 종류마다 한 값으로 ----

def test_wobbling_widths_fall_into_the_two_drawn_kinds():
    thin = [(4.3, 80), (4.5, 300), (4.8, 400), (5.0, 500), (5.3, 400), (5.5, 250)]
    thick = [(6.0, 45), (6.4, 300), (6.5, 700), (6.8, 500), (7.1, 600), (8.1, 44)]
    kinds = width_classes(thin + thick)
    assert len(kinds) == 2
    assert kinds[0] == pytest.approx(4.9, abs=0.2) and kinds[1] == pytest.approx(6.7, abs=0.2)


def test_one_kind_of_wall_is_not_split_by_its_wobble():
    assert len(width_classes([(4.3, 80), (4.6, 300), (5.0, 500), (5.4, 400), (5.6, 100)])) == 1


def test_a_clearly_thinner_partition_is_its_own_kind():
    kinds = width_classes([(2.4, 200), (2.6, 300), (4.9, 600), (5.1, 500), (7.0, 700), (6.8, 600)])
    assert [round(k) for k in kinds] == [2, 5, 7] or [round(k, 1) for k in kinds] == pytest.approx([2.5, 5.0, 6.9], abs=0.2)


def test_no_measured_width_gives_no_kind():
    assert width_classes([]) == []
