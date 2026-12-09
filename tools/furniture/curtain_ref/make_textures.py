"""이중 커튼 직조 텍스처를 노이즈로 만든다 (사진 픽셀을 쓰지 않는다. 이음매 없이 반복).

    uv run python tools/furniture/curtain_ref/make_textures.py <OUT>/textures

- inner_weave.png  1024² RGBA: 흰 실 + 알파 0.55~0.75 (실이 겹친 곳이 더 불투명). 색은 GLB 재질 계수(아이보리 고정).
- outer_weave.png  1024² 흑백: 2×2 바스켓 직조 + 굵기 얼룩. 평균 밝기 ≥ 0.92 (겉 색은 재질 계수로만 바꾼다).
- outer_normal.png 512² 직조 높이에서 만든 노멀 (OpenGL, +Y 위).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

N = 1024


def tile_noise(n: int, sx: float, sy: float, seed: int) -> np.ndarray:
    """반복되는 부드러운 노이즈 (평균 0, 표준편차 1). sx·sy = 가로·세로 덩어리 크기(px)."""
    rng = np.random.default_rng(seed)
    f = np.fft.fft2(rng.standard_normal((n, n)))
    ky, kx = np.fft.fftfreq(n)[:, None], np.fft.fftfreq(n)[None, :]
    g = np.exp(-2 * (np.pi ** 2) * ((kx * sx) ** 2 + (ky * sy) ** 2))
    a = np.real(np.fft.ifft2(f * g))
    return (a - a.mean()) / (a.std() + 1e-12)


def weave_height(n: int, period: int, basket: int, seed: int) -> np.ndarray:
    """실 높이 0~1. period = 실 간격(px), basket = 같이 넘는 실 수(1 평직, 2 바스켓)."""
    y, x = np.mgrid[0:n, 0:n]
    u, v = (x % period) / period, (y % period) / period
    warp, weft = np.sin(np.pi * u), np.sin(np.pi * v)          # 세로실 단면, 가로실 단면
    cell = ((x // period) // basket + (y // period) // basket) % 2
    slub_w = 1 + 0.18 * tile_noise(n, 1.2, 40, seed)          # 세로실 굵기 얼룩 (세로로 긴 덩어리)
    slub_h = 1 + 0.18 * tile_noise(n, 40, 1.2, seed + 1)
    h = np.where(cell == 0, warp * slub_w, weft * slub_h)
    return np.clip(h, 0, None) / max(h.max(), 1e-6)


def normal_from_height(h: np.ndarray, strength: float) -> np.ndarray:
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / 2
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / 2
    nv = np.dstack([-strength * dx, strength * dy, np.ones_like(h)])
    nv /= np.linalg.norm(nv, axis=2, keepdims=True)
    return ((nv + 1) / 2 * 255).round().astype(np.uint8)


def make(out: Path) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    # 속: 실 간격 16 px. 실 위는 덜 비치고 실 사이는 더 비친다.
    hi = weave_height(N, 16, 1, 11)
    alpha = np.clip(0.555 + 0.19 * hi ** 0.8 + 0.01 * tile_noise(N, 30, 30, 12), 0.553, 0.749)  # 8비트로 반올림해도 0.55~0.75
    rgb = np.clip(0.97 + 0.03 * hi, 0, 1)
    inner = np.dstack([rgb, rgb, rgb, alpha])
    Image.fromarray((inner * 255).round().astype(np.uint8), "RGBA").save(out / "inner_weave.png", optimize=True)
    # 겉: 실 간격 12 px, 2×2 바스켓. 무채색, 밝게 (색 계수가 실제 색)
    ho = weave_height(N, 12, 2, 21)
    grey = np.clip(0.905 + 0.085 * ho + 0.012 * tile_noise(N, 60, 60, 22), 0.82, 1.0)
    Image.fromarray((grey * 255).round().astype(np.uint8), "L").convert("RGB").save(out / "outer_weave.png", optimize=True)
    small = np.asarray(Image.fromarray((ho * 255).astype(np.uint8)).resize((512, 512), Image.LANCZOS), dtype=float) / 255
    Image.fromarray(normal_from_height(small, 2.5), "RGB").save(out / "outer_normal.png", optimize=True)
    a8 = np.asarray(Image.open(out / "inner_weave.png"))[..., 3] / 255
    g8 = np.asarray(Image.open(out / "outer_weave.png").convert("L")) / 255
    return {"inner_alpha": [round(float(a8.min()), 3), round(float(a8.max()), 3)], "outer_mean": round(float(g8.mean()), 4),
            "bytes": {p.name: p.stat().st_size for p in sorted(out.glob("*.png"))}}


if __name__ == "__main__":
    print(json.dumps(make(Path(sys.argv[1])), indent=1))
