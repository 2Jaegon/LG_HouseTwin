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


# 지예(2026-12-15): "도면과 생성된 벽이 일치하지 않는 문제" (드레스룸 위·아래 벽이 그림보다 벽 두께만큼 아래).
# 벽은 적힌 치수대로 섰고, 그림은 칸마다 축척이 조금씩 다르게 그려졌다 (집도면 왼쪽 4,500 칸이 5% 짧다).
# 한 비율로 깔면 안 맞으니 그림을 만든 벽 자리에 맞춰 칸마다 늘이고 줄인다. 왼쪽·오른쪽 날개가 서로 다르게 틀려도 각자 맞는다
K, O = 25.0, 40.0
LEFT, RIGHT = [(4.0, +4.0), (8.5, -3.0)], [(3.0, -4.0), (7.0, +3.0)]  # (만든 벽 y m, 그림에서 비껴 그린 px)


def _wings():
    full = [((0.0, 0.0), (10.0, 0.0)), ((0.0, 12.0), (10.0, 12.0)), ((0.0, 0.0), (0.0, 12.0)), ((5.0, 0.0), (5.0, 12.0)), ((10.0, 0.0), (10.0, 12.0))]
    inner = [((0.0, y), (5.0, y)) for y, _ in LEFT] + [((5.0, y), (10.0, y)) for y, _ in RIGHT]
    return [types.SimpleNamespace(start=a, end=b, thickness_m=0.2) for a, b in full + inner]


def _drawn_off(w):
    (x1, y1), (x2, y2) = w.start, w.end
    if y1 != y2:
        return 0.0
    return dict(LEFT if x2 <= 5.0 else RIGHT if x1 >= 5.0 else []).get(y1, 0.0)


def test_picture_drawn_off_scale_is_stretched_so_every_drawn_wall_sits_on_its_built_wall():
    from core.plan_underlay import fit_picture
    from worker.plan_pixels import find_walls

    im = Image.new("RGB", (340, 400), "white")
    d = ImageDraw.Draw(im)
    for w in _wings():
        (x1, y1), (x2, y2), off = w.start, w.end, _drawn_off(w)
        d.rectangle([O + x1 * K - 3, O + y1 * K - 3 + off, O + x2 * K + 3, O + y2 * K + 3 + off], fill="black")
    drawn = find_walls(im)
    out = fit_picture(im, drawn, _wings(), (K, O), (K, O))
    got = find_walls(out)
    for w in _wings():
        (x1, y1), (x2, y2) = w.start, w.end
        horiz = y1 == y2
        want, a, b = (O + y1 * K, O + min(x1, x2) * K, O + max(x1, x2) * K) if horiz else (O + x1 * K, O + min(y1, y2) * K, O + max(y1, y2) * K)
        hit = [g for g in got if g.horiz == horiz and min(g.b, b) - max(g.a, a) > 0.5 * (b - a)]
        assert hit and min(abs(g.pos - want) for g in hit) <= 1.0, (w.start, w.end, [round(g.pos, 1) for g in hit])
