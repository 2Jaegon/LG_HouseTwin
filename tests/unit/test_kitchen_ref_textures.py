"""주방 레퍼런스 절차 텍스처 (tools/furniture/kitchen_ref/make_textures.py).

대리석 결은 사진(K1 아일랜드)처럼 한쪽으로 길게 흐른다. 결이 고리·소용돌이로 말리면 방향이 흩어져
구조 텐서 일관도(coherence)가 낮아진다. 끝이 이어져 0.6 m마다 반복해도 이음매가 없다.
"""
import importlib.util
from pathlib import Path

import numpy as np
import pytest

TOOL = Path(__file__).resolve().parents[2] / "tools" / "furniture" / "kitchen_ref" / "make_textures.py"


def _mt():
    spec = importlib.util.spec_from_file_location("make_textures", TOOL)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _lum(img):
    return img @ np.array([0.2126, 0.7152, 0.0722])


def _coherence(img) -> float:
    """밝기 기울기의 방향 일관도 0~1 (1 = 모든 결이 한 방향). 기울기 크기로 가중."""
    g = _lum(img)
    gy, gx = np.gradient(g)
    jxx, jyy, jxy = (gx * gx).sum(), (gy * gy).sum(), (gx * gy).sum()
    return float(np.sqrt((jxx - jyy) ** 2 + 4 * jxy ** 2) / (jxx + jyy))


@pytest.mark.slow  # 1024 px 텍스처를 FFT로 만든다 (몇 초)
def test_marble_veins_flow_one_way_without_loops():
    mt = _mt()
    for seed in (1000, 1001, 1002):
        img = mt.marble("#ECE8E1", "#8E8984", np.random.default_rng(seed))
        assert _coherence(img) >= 0.45, seed


@pytest.mark.slow  # 1024 px 텍스처를 FFT로 만든다 (몇 초)
def test_marble_tiles_without_a_seam():
    mt = _mt()
    lum = _lum(mt.marble("#ECE8E1", "#8E8984", np.random.default_rng(1000)))
    inner = np.abs(np.diff(lum, axis=1)).mean()
    seam = np.abs(lum[:, 0] - lum[:, -1]).mean()
    assert seam <= 3 * inner
    inner_v = np.abs(np.diff(lum, axis=0)).mean()
    assert np.abs(lum[0] - lum[-1]).mean() <= 3 * inner_v


@pytest.mark.slow  # 1024 px 텍스처를 FFT로 만든다 (몇 초)
def test_marble_stays_light_with_visible_veins():
    """바탕은 마감 hex 근처로 밝게, 결은 보이게 (너무 옅거나 온통 회색이 되지 않게)."""
    mt = _mt()
    lum = _lum(mt.marble("#ECE8E1", "#8E8984", np.random.default_rng(1000)))
    assert np.median(lum) > 0.82
    assert np.percentile(lum, 1) < 0.72


def _dark_share(img) -> float:
    """결·얼룩으로 덮인 비율: 밝은 바탕(95 백분위)의 0.45배보다 어두운 픽셀."""
    lum = _lum(img)
    return float((lum < 0.45 * np.percentile(lum, 95)).mean())


def _finish(fid):
    import json
    data = json.loads((Path(__file__).resolve().parents[2] / "data/finishes/cabinet_finishes.json").read_text(encoding="utf-8"))
    return next(f for g in ("panel", "top") for f in data[g] if f["id"] == fid)


@pytest.mark.slow  # 1024 px 텍스처를 FFT로 만든다 (몇 초)
def test_bold_dark_vein_marble_is_covered_like_the_photo():
    """K2(사진 3) 상판은 굵은 검은 결·얼룩이 빽빽하다 (사진 어두운 비율 약 0.4, 반사 포함).
    가는 결 대리석(K1)은 그대로 옅게 둔다."""
    mt = _mt()
    bold = mt.texture_for(_finish("marble_darkvein"), seed=1003)
    assert _dark_share(bold) >= 0.12
    assert _dark_share(mt.texture_for(_finish("marble_white_panel"), seed=1019)) < 0.05
    lum = _lum(bold)
    assert np.abs(lum[:, 0] - lum[:, -1]).mean() <= 3 * np.abs(np.diff(lum, axis=1)).mean()
    assert np.abs(lum[0] - lum[-1]).mean() <= 3 * np.abs(np.diff(lum, axis=0)).mean()
