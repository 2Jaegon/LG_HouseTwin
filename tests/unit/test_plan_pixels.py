"""그림 픽셀에서 벽(두꺼운 가로·세로 선)을 찾는 규칙. AI 없이 코드가 찾는다.

정답은 합성 도면(plan_synth)에서 온다. 벽 중심선 자리가 1.5 px 안이어야 한다.
"""
import io

import pytest
from PIL import Image

from plan_synth import STAIRS, draw_plan
from worker.plan_pixels import find_walls

pytestmark = pytest.mark.slow  # 도면 이미지를 그려서 읽어 오래 걸린다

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


@pytest.mark.parametrize("kw", [{}, dict(floor=(205, 140, 70), jpeg=70), dict(wall="gray")])
def test_stair_treads_are_not_walls(kw):
    # 계단 디딤판은 가늘고 짧은 나란한 선이 고르게 늘어선 것이다. 3D 벽으로 세우지 않는다 (계단실 둘레 벽은 남는다)
    walls, truth = run("a", stairs=True, **kw)
    x0, x1 = px(truth, STAIRS["x"][0]), px(truth, STAIRS["x"][1])
    y0, y1 = px(truth, STAIRS["y"][0]), px(truth, STAIRS["y"][1])
    inside = [w for w in walls if w.horiz and y0 - 2 <= w.pos <= y1 + 2 and w.a >= x0 - 3 and w.b <= x1 + 3]
    assert inside == []
    for horiz, pos, a, b in truth_px(truth):
        assert covered(walls, horiz, pos, a, b) >= 0.6, (horiz, pos, a, b)


def test_big_picture_does_not_take_dimension_lines_for_walls():
    # 크게 키운 도면은 치수선도 2~3 px라 벽처럼 보인다. 벽 두께는 두꺼운 벽이 정한다
    walls, truth = run("c", scale_out=2.0)   # truth["k"]는 키운 뒤 축척
    house = px(truth, truth["W"])
    assert max(w.pos for w in walls if not w.horiz) <= house + 20
    for horiz, pos, a, b in truth_px(truth):
        if (b - a) / truth["k"] >= 250:  # 70 mm 꺾임은 합치기에서 잇는다
            assert covered(walls, horiz, pos, a, b) >= 0.9, (horiz, pos, a, b)


def test_short_strokes_touching_only_each_other_are_not_walls():
    # 방 이름 글자의 ㄴ 획처럼 짧은 조각 둘이 서로만 닿아 있으면 벽이 아니다 (집도면 '발코니' 글자)
    from PIL import ImageDraw

    data, truth = draw_plan("a")
    im = Image.open(io.BytesIO(data)).convert("RGB")
    d = ImageDraw.Draw(im)
    x, y = px(truth, 5550), px(truth, 6000)
    d.rectangle([x, y, x + 5, y + 30], fill=(35, 35, 35))
    d.rectangle([x, y + 25, x + 35, y + 30], fill=(35, 35, 35))
    walls = find_walls(im)
    near = [w for w in walls if abs(w.pos - (y + 27.5)) < 4 or abs(w.pos - (x + 2.5)) < 4]
    assert all(w.length > 60 for w in near), near


@pytest.mark.xfail(reason="빗금 벽은 아직 바깥 면 두 선으로 나온다 (치수 구간 좌표는 맞음). 창·모서리에서 테두리가 끊겨 짝짓기가 어렵다", strict=True)
@pytest.mark.parametrize("name,kw", [("a", dict(wall="hatch")), ("c", dict(wall="hatch")), ("b", dict(wall="hatch", jpeg=70))])
def test_hatched_wall_is_one_wall_at_its_centerline_not_two_outlines(name, kw):
    walls, truth = run(name, **kw)
    lines = truth_px(truth)
    for horiz, pos, a, b in lines:
        if (b - a) / truth["k"] >= 250:
            assert covered(walls, horiz, pos, a, b, tol=2) >= 0.9, (horiz, pos, a, b)
    # 찾은 벽은 모두 어느 정답 벽 중심선 위에 있다 (바깥 면 테두리 선을 따로 벽으로 세우지 않는다)
    for w in walls:
        assert any(h == w.horiz and abs(p - w.pos) <= 2 and a - 15 <= w.a and w.b <= b + 15 for h, p, a, b in lines), w


def test_two_parallel_walls_joined_by_a_thick_top_wall_are_both_found_to_the_top():
    # 집도면 위쪽 덕트(X 칸): 덕트 윗벽이 두껍게 칠해져 덕트 양쪽 벽이 한 덩어리가 된다.
    # 두꺼운 왼쪽 벽만 보고 오른쪽 벽 윗부분을 놓쳐서 테라스 바깥벽에 틈이 났다 (지예, 2026-12-04)
    from PIL import ImageDraw
    img = Image.new("RGB", (500, 300), "white")
    d = ImageDraw.Draw(img)
    for box in ((160, 71, 308, 77), (302, 54, 308, 77), (302, 54, 324, 63), (318, 54, 322, 240), (308, 74, 318, 77),
                (322, 59, 410, 65), (406, 59, 412, 240), (160, 71, 166, 240), (160, 236, 412, 242)):
        d.rectangle(box, fill="black")
    right = [w for w in find_walls(img) if not w.horiz and abs(w.pos - 320) < 1.5]
    assert right and min(w.a for w in right) < 64 and max(w.b for w in right) > 235
