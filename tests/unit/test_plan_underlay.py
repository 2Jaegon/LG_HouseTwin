"""도면 그림을 만든 집 밑에 까는 자리: 그림 속 벽 줄에 만든 벽 줄을 맞춘다 (가로·세로 따로)."""
import types

import pytest
from PIL import Image, ImageDraw

from core.plan_underlay import refit
from core.service import Service
from worker.plan_pixels import PxWall

KX, KY, OX, OY = 25.0, 24.5, 60.0, 40.0  # 그림이 가로·세로로 조금 다르게 늘어난 도면 (px/m)
XS, YS = [0.0, 5.0, 10.9, 14.5, 19.8], [0.0, 4.1, 8.6, 12.4, 15.5]


def _walls():
    out = [((x, YS[0]), (x, YS[-1])) for x in XS] + [((XS[0], y), (XS[-1], y)) for y in YS]
    return [types.SimpleNamespace(start=a, end=b, thickness_m=0.3) for a, b in out]


def _px_walls(dx=0.0):
    v = [PxWall(False, OX + x * KX + dx, OY + YS[0] * KY, OY + YS[-1] * KY, 7) for x in XS]
    h = [PxWall(True, OY + y * KY, OX + XS[0] * KX, OX + XS[-1] * KX, 7) for y in YS]
    return v + h


def test_refit_finds_each_axis_scale_from_a_rough_start():
    (kx, ox), (ky, oy) = refit(_px_walls(), _walls(), 24.6, 63.0, 37.0)
    assert (kx, ky) == pytest.approx((KX, KY), rel=0.002)
    assert (ox, oy) == pytest.approx((OX, OY), abs=0.5)


def test_refit_keeps_the_start_when_the_picture_shows_too_few_walls():
    assert refit(_px_walls()[:2], _walls(), 24.6, 63.0, 37.0) is None


def test_refit_never_pairs_a_wall_with_a_line_far_from_it():
    far = [PxWall(False, 300.0, 40.0, 400.0, 7)] * 6 + [PxWall(True, 111.0, 60.0, 500.0, 7)] * 6
    assert refit(far, _walls(), 24.6, 63.0, 37.0) is None


def test_plan_image_sits_every_wall_on_its_drawn_line(tmp_path):
    im = Image.new("RGB", (640, 480), "white")
    d = ImageDraw.Draw(im)
    for w in _walls():
        (x1, y1), (x2, y2) = w.start, w.end
        d.rectangle([OX + x1 * KX - 3, OY + y1 * KY - 3, OX + x2 * KX + 3, OY + y2 * KY + 3], fill="black")
    im.save(tmp_path / "plan.png")
    got = Service._plan_image(types.SimpleNamespace(root=tmp_path), {"content_type": "image/png", "file": "plan.png"},
                              types.SimpleNamespace(walls=_walls()))
    (kx, ox), (ky, oy) = got["x"], got["y"]
    for x in XS:
        assert ox + x * kx == pytest.approx(OX + x * KX, abs=1.0)
    for y in YS:
        assert oy + y * ky == pytest.approx(OY + y * KY, abs=1.0)
    # 한 배율만 쓰는 화면: 집 가운데를 맞추고 두 배율의 가운데 값
    assert got["px_per_m"] == pytest.approx((KX + KY) / 2, rel=0.004)
    assert got["ox"] + XS[-1] / 2 * got["px_per_m"] == pytest.approx(OX + XS[-1] / 2 * KX, abs=1.0)
    assert got["oy"] + YS[-1] / 2 * got["px_per_m"] == pytest.approx(OY + YS[-1] / 2 * KY, abs=1.0)
