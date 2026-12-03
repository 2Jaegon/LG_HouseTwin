"""그림 픽셀에서 벽(두꺼운 가로·세로 선)을 찾는 규칙. AI 없이 코드가 찾는다.

정답은 합성 도면(plan_synth)에서 온다. 벽 중심선 자리가 1.5 px 안이어야 한다.
"""
import io

import pytest
from PIL import Image

from plan_synth import draw_plan
from worker.plan_pixels import find_walls

TOL = 1.5


def px(truth, v):
    return (v + truth["pad"]) * truth["k"]


def truth_px(truth):
    out = []
    for w in truth["walls"]:
        horiz = w["y1"] == w["y2"]
        if horiz:
            out.append((True, px(truth, w["y1"]), px(truth, min(w["x1"], w["x2"])), px(truth, max(w["x1"], w["x2"]))))
        else:
            out.append((False, px(truth, w["x1"]), px(truth, min(w["y1"], w["y2"])), px(truth, max(w["y1"], w["y2"]))))
    return out


def covered(seg_list, horiz, pos, a, b, tol=TOL):
    """정답 벽 (pos, a~b)을 찾은 벽들이 얼마나 덮는지 (0~1)"""
    L = b - a
    got = 0.0
    for s in seg_list:
        if s.horiz == horiz and abs(s.pos - pos) <= tol:
            got += max(0.0, min(b, s.b) - max(a, s.a))
    return got / L


def run(name, **kw):
    data, truth = draw_plan(name, **kw)
    return find_walls(Image.open(io.BytesIO(data))), truth


CASES = [
    ("a", {}),
    ("b", {}),
    ("c", {}),
    ("c", dict(floor=(205, 140, 70), watermark=True, furniture=True)),
    ("c", dict(k=0.03, jpeg=60, floor=(205, 140, 70), watermark=True)),
    ("a", dict(wall="gray")),
    ("b", dict(furniture=True, jpeg=70)),
]


@pytest.mark.parametrize("name,kw", CASES)
def test_every_wall_is_found_at_its_centerline(name, kw):
    walls, truth = run(name, **kw)
    for horiz, pos, a, b in truth_px(truth):
        if (b - a) / truth["k"] < 250:  # 70 mm 꺾임 같은 아주 짧은 벽은 그림에서 몇 px뿐이다 (합치기에서 잇는다)
            continue
        assert covered(walls, horiz, pos, a, b) >= 0.9, (horiz, pos, a, b)


@pytest.mark.parametrize("name,kw", CASES)
def test_nothing_else_is_taken_for_a_wall(name, kw):
    walls, truth = run(name, **kw)
    tw = truth_px(truth)
    for s in walls:
        hit = any(h == s.horiz and abs(p - s.pos) <= TOL and min(b, s.b) - max(a, s.a) > 0 for h, p, a, b in tw)
        assert hit, s


def test_wall_ends_meet_the_crossing_wall_centerline():
    walls, truth = run("a")
    for horiz, pos, a, b in truth_px(truth):
        segs = [s for s in walls if s.horiz == horiz and abs(s.pos - pos) <= TOL]
        assert abs(min(s.a for s in segs) - a) <= TOL and abs(max(s.b for s in segs) - b) <= TOL


def test_door_and_window_gaps_are_bridged_and_kept_as_gaps():
    walls, truth = run("a")
    left = [s for s in walls if not s.horiz and abs(s.pos - px(truth, 0)) <= TOL]
    assert len(left) == 1  # 창 자리에서 끊기지 않고 한 벽
    gaps = left[0].gaps
    assert len(gaps) == 1 and abs(gaps[0][0] - px(truth, 900)) <= 2 and abs(gaps[0][1] - px(truth, 3300)) <= 2


def test_thickness_tells_exterior_from_interior():
    walls, truth = run("a")
    ext = [s for s in walls if s.horiz and abs(s.pos - px(truth, 0)) <= TOL][0]
    inner = [s for s in walls if s.horiz and abs(s.pos - px(truth, 4200)) <= TOL][0]
    assert ext.thick > inner.thick * 1.5


def test_blank_or_text_only_picture_has_no_walls():
    assert find_walls(Image.new("RGB", (400, 300), "white")) == []
