"""도면 둘레 치수선과 눈금을 그림 픽셀에서 찾는 규칙. 숫자는 AI가 읽고, 눈금 자리는 코드가 찾는다."""
import io

import pytest
from PIL import Image, ImageDraw

from plan_synth import draw_plan
from worker.plan_pixels import find_walls
from worker.plan_ticks import find_chains, row_crop, row_span, text_side

pytestmark = pytest.mark.slow  # 도면 이미지를 그려서 읽어 오래 걸린다

TOL = 1.5


def run(name, **kw):
    data, truth = draw_plan(name, **kw)
    im = Image.open(io.BytesIO(data))
    return find_chains(im, find_walls(im)), truth


CASES = [("a", {}), ("b", {}), ("c", {}), ("c", dict(k=0.03, jpeg=60, floor=(205, 140, 70), watermark=True))]


@pytest.fixture(params=["font", "no_font"])
def fonts(request, monkeypatch):
    # 글꼴이 없는 환경(리눅스 CI)에서는 기본 글꼴로 그린다. 글자 크기·자리가 달라도 결과가 같아야 한다
    if request.param == "no_font":
        import plan_synth

        monkeypatch.setattr(plan_synth, "FONT", "no-such-font.ttf")
    return request.param


@pytest.mark.parametrize("name,kw", CASES)
def test_every_dimension_row_and_tick_is_found(name, kw, fonts):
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


def _setup(name, **kw):
    data, truth = draw_plan(name, **kw)
    im = Image.open(io.BytesIO(data))
    walls = find_walls(im)
    return im, walls, find_chains(im, walls), truth


def test_side_the_numbers_are_written_on_is_found():
    # 합성 도면은 숫자를 선 위(왼쪽·오른쪽 줄은 선 왼쪽), 곧 자리가 작은 쪽에 적는다
    im, walls, chains, _ = _setup("c")
    assert text_side(im, chains, walls) == {"top": -1, "bottom": -1, "left": -1, "right": -1}


def _text_band(side, ri, truth):
    """합성 도면에서 ri번째 줄 숫자가 놓인 자리 (선과 직각 방향, px)"""
    k, pad = truth["k"], truth["pad"]
    gap = 1000 + 700 * ri
    pos = {"top": -gap, "left": -gap, "bottom": truth["H"] + gap, "right": truth["W"] + gap}[side]
    return (pos - 260 + pad) * k, (pos - 140 + pad) * k


@pytest.mark.parametrize("name,kw", [("c", {}), ("c", dict(k=0.03, jpeg=60, floor=(205, 140, 70), watermark=True)), ("a", {})])
def test_each_row_crop_holds_its_own_numbers_and_not_the_neighbours(name, kw):
    im, walls, chains, truth = _setup(name, **kw)
    for side in ("top", "bottom", "left", "right"):
        got = [c for c in chains if c.side == side]
        for ri, c in enumerate(got):
            a, b = row_span(im, c, chains, walls)
            lo, hi = _text_band(side, ri, truth)
            assert a <= lo and hi <= b, (side, ri, (a, b), (lo, hi))
            assert a <= c.pos <= b
            for rj in range(len(got)):
                if rj != ri:
                    olo, ohi = _text_band(side, rj, truth)
                    assert ohi <= a or b <= olo, (side, ri, rj, (a, b), (olo, ohi))


def test_row_crop_is_enlarged_and_left_right_rows_are_turned_upright():
    im, walls, chains, _ = _setup("c", k=0.03)
    for c in chains:
        out = row_crop(im, c, chains, walls)
        assert max(out.size) >= 1400 and out.width > out.height
