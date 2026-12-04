"""도면 그림에서 문·창·발코니 창을 가리는 규칙 (집도면처럼 그린 합성 도면 "d").

지예 집도면에서 틀렸던 것:
- 문짝을 가는 선으로 그린 양개문(거실·현관)이 창이 됐다 → 열리는 호(부채꼴)가 있으면 문
- 다른 벽에 바로 붙은 방문이 아예 빠졌다 → 벽 끝과 다른 벽 사이 빈자리에 호가 있으면 문
- 벽에 붙은 주방 상판의 흰 칸(가스레인지·개수대)이 창이 됐다 → 벽 띠가 그대로 칠해져 있으면 벽
- 발코니 바깥 창을 방 창과 같게 만들었다 → 나란한 두 벽에 같은 자리 창이 있으면 바깥쪽이 발코니 창
  (지예 결정 2026-12-04: 발코니 바깥 창은 통창, 바닥 0.1 m 위부터 2.2 m까지)
"""
import io

import pytest
from PIL import Image

from plan_synth import draw_plan
from worker.plan_room import PlanOpening, PlanRead, PlanWall, room_from_plan
from worker.plan_vector import vectorize

TOL = 80  # mm. 합성 도면 1 px = 13 mm, 문 끝은 벽 끝·호 끝에서 몇 px 어긋날 수 있다


@pytest.fixture(scope="module")
def plan():
    data, truth = draw_plan("d")
    res = vectorize(Image.open(io.BytesIO(data)), truth["values"])
    assert res is not None
    return res.plan


def on_wall(plan, axis, at):
    """그 줄(x=at 세로벽 또는 y=at 가로벽) 위 문·창을 (종류, 시작, 끝) mm로. 시작·끝은 벽을 따라간 절대 좌표"""
    out = []
    for o in plan.openings:
        w = plan.walls[o.wall]
        if axis == "x" and abs(w.x1 - at) < 30 and abs(w.x2 - at) < 30:
            s = min(w.y1, w.y2) + o.offset_mm if w.y1 <= w.y2 else w.y1 - o.offset_mm - o.width_mm
        elif axis == "y" and abs(w.y1 - at) < 30 and abs(w.y2 - at) < 30:
            s = min(w.x1, w.x2) + o.offset_mm if w.x1 <= w.x2 else w.x1 - o.offset_mm - o.width_mm
        else:
            continue
        out.append((o.type, s, s + o.width_mm))
    return sorted(out, key=lambda t: t[1])


def near(found, kind, a, b):
    return any(k == kind and abs(s - a) <= TOL and abs(e - b) <= TOL for k, s, e in found)


def test_double_door_drawn_with_thin_leaf_lines_is_a_door(plan):
    assert near(on_wall(plan, "x", 5000), "door", 2000, 3600)


def test_plain_door_stays_a_door(plan):
    assert near(on_wall(plan, "x", 5000), "door", 5000, 5900)


def test_kitchen_counter_against_a_wall_is_not_a_window(plan):
    assert [o for o in on_wall(plan, "x", 5000) if o[0] != "door"] == []


def test_door_right_against_another_wall_is_found(plan):
    assert near(on_wall(plan, "y", 4000), "door", 4100, 4950)
    w = next(w for w in plan.walls if abs(w.y1 - 4000) < 30 and abs(w.y2 - 4000) < 30)
    assert max(w.x1, w.x2) == pytest.approx(5000, abs=30)  # 벽이 문 자리를 지나 옆 벽까지 간다


def test_balcony_outer_windows_are_balcony_windows(plan):
    outer = on_wall(plan, "y", 9000)
    assert near(outer, "balcony_window", 1000, 4000) and near(outer, "balcony_window", 6000, 11000)


def test_windows_between_rooms_and_balcony_are_glass_doors(plan):
    inner = on_wall(plan, "y", 7500)
    assert near(inner, "sliding_door", 1000, 4000) and near(inner, "sliding_door", 6000, 11000)


def test_outside_window_without_balcony_stays_a_window(plan):
    assert near(on_wall(plan, "x", 12000), "window", 1000, 3000)


def test_balcony_window_is_a_tall_window_in_3d():
    walls = [PlanWall(x1=0, y1=0, x2=6000, y2=0), PlanWall(x1=6000, y1=0, x2=6000, y2=4000),
             PlanWall(x1=6000, y1=4000, x2=0, y2=4000), PlanWall(x1=0, y1=4000, x2=0, y2=0)]
    plan = PlanRead(readable=True, scale_from="dimensions", walls=walls, exact=True,
                    openings=[PlanOpening(type="balcony_window", wall=0, offset_mm=1000, width_mm=4000)])
    o = room_from_plan(plan).openings[0]
    assert (o.type, o.sill_m, o.height_m) == ("window", 0.1, 2.1)
