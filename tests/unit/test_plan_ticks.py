"""도면 둘레 치수선과 눈금을 그림 픽셀에서 찾는 규칙. 숫자는 AI가 읽고, 눈금 자리는 코드가 찾는다."""
import io

import pytest
from PIL import Image, ImageDraw

from plan_synth import draw_plan
from worker.plan_pixels import find_walls
from worker.plan_ticks import find_chains

TOL = 1.5


def run(name, **kw):
    data, truth = draw_plan(name, **kw)
    im = Image.open(io.BytesIO(data))
    return find_chains(im, find_walls(im)), truth


CASES = [("a", {}), ("b", {}), ("c", {}), ("c", dict(k=0.03, jpeg=60, floor=(205, 140, 70), watermark=True))]


@pytest.mark.parametrize("name,kw", CASES)
def test_every_dimension_row_and_tick_is_found(name, kw):
    chains, truth = run(name, **kw)
    k, pad = truth["k"], truth["pad"]
    for side, rows in truth["dims"].items():
        got = [c for c in chains if c.side == side]
        assert len(got) == len(rows), side
        for c, ticks in zip(got, rows):  # 집에 가까운 줄부터
            want = [(t + pad) * k for t in ticks]
            # 진짜 눈금은 모두 후보에 있어야 한다. JPEG 얼룩으로 생긴 후보는 숫자와 짝지을 때 걸러진다(plan_vector)
            assert all(min(abs(a - b) for a in c.ticks) <= TOL for b in want), (side, c.ticks, want)
            assert len(c.ticks) <= 2 * len(want), (side, c.ticks, want)


def test_numbers_above_the_line_are_not_ticks():
    # 숫자는 치수선 한쪽에만 있다. 눈금은 선을 가로지른다
    chains, truth = run("a")
    top = [c for c in chains if c.side == "top"][0]
    assert len(top.ticks) == 3


def test_slash_ticks_are_found_too():
    im = Image.new("RGB", (800, 600), "white")
    d = ImageDraw.Draw(im)
    d.rectangle([200, 200, 600, 210], fill=(30, 30, 30))   # 위 벽
    d.rectangle([200, 200, 210, 500], fill=(30, 30, 30))
    d.rectangle([590, 200, 600, 500], fill=(30, 30, 30))
    d.rectangle([200, 490, 600, 500], fill=(30, 30, 30))
    d.line([(205, 120), (595, 120)], fill=(60, 60, 60), width=1)
    for x in (205, 400, 595):
        d.line([(x - 4, 124), (x + 4, 116)], fill=(60, 60, 60), width=1)  # 빗금 눈금
    chains = find_chains(im, find_walls(im))
    top = [c for c in chains if c.side == "top"][0]
    assert all(abs(a - b) <= 1 for a, b in zip(top.ticks, [205.5, 400.5, 595.5])) and len(top.ticks) == 3


def test_no_dimension_lines_means_no_chains():
    im = Image.new("RGB", (600, 500), "white")
    ImageDraw.Draw(im).rectangle([100, 100, 500, 400], outline=(30, 30, 30), width=8)
    assert find_chains(im, find_walls(im)) == []
