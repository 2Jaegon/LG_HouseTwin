"""거실 레퍼런스 가구용 타일 텍스처를 만든다 (numpy + Pillow, 외부 이미지 없음).

모든 무늬는 이 스크립트가 시드로 만든 노이즈라서 팀 밖으로 배포해도 된다.
사진 픽셀을 쓰지 않으므로 사진의 조명·그림자가 텍스처에 들어가지 않는다.

    python make_textures.py <출력 폴더>

색 텍스처(*_color.jpg, sRGB)와 노멀 맵(*_normal.png, OpenGL +Y)을 만든다.
무늬 방향: 나뭇결·띠 무늬는 이미지 가로(U) 방향으로 흐른다.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image

N = 1024


def hexrgb(h: str) -> np.ndarray:
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], float) / 255.0


def noise(seed: int, beta: float, aniso=(1.0, 1.0), n: int = N) -> np.ndarray:
    """주기 경계(타일 가능) 1/f^beta 노이즈, 평균 0·표준편차 1. aniso[0]이 크면 가로(U)로 길게 늘어진다."""
    rng = np.random.default_rng(seed)
    F = np.fft.fft2(rng.standard_normal((n, n)))
    fy = np.fft.fftfreq(n)[:, None] * aniso[1]
    fx = np.fft.fftfreq(n)[None, :] * aniso[0]
    f = np.sqrt(fx ** 2 + fy ** 2)
    f[0, 0] = 1.0
    F *= f ** (-beta)
    F[0, 0] = 0
    r = np.real(np.fft.ifft2(F))
    return (r - r.mean()) / r.std()


def bandpass(seed: int, f0: float, bw: float, aniso=(1.0, 1.0), n: int = N) -> np.ndarray:
    """f0(주기/픽셀) 근처만 남긴 노이즈. 고리·주름 같은 같은 크기 무늬에 쓴다."""
    rng = np.random.default_rng(seed)
    F = np.fft.fft2(rng.standard_normal((n, n)))
    fy = np.fft.fftfreq(n)[:, None] * aniso[1]
    fx = np.fft.fftfreq(n)[None, :] * aniso[0]
    f = np.sqrt(fx ** 2 + fy ** 2)
    F *= np.exp(-((f - f0) / bw) ** 2)
    F[0, 0] = 0
    r = np.real(np.fft.ifft2(F))
    return (r - r.mean()) / r.std()


def norm01(a: np.ndarray) -> np.ndarray:
    return (a - a.min()) / (a.max() - a.min() + 1e-9)


def lerp(a, b, t):
    return a + (b - a) * t[..., None]


def save_color(rgb: np.ndarray, path: Path) -> None:
    Image.fromarray((np.clip(rgb, 0, 1) * 255 + 0.5).astype(np.uint8)).save(path, quality=90, subsampling=0)


def save_normal(h: np.ndarray, strength: float, path: Path, size: int = 512) -> None:
    dx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5 * strength
    dy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5 * strength
    n = np.dstack([-dx, dy, np.ones_like(h)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    img = Image.fromarray(((n * 0.5 + 0.5) * 255 + 0.5).astype(np.uint8))
    if size != h.shape[0]:
        img = img.resize((size, size), Image.LANCZOS)
    img.save(path, optimize=True)


# ---------- 재질별 무늬 ----------

def wood(seed, dark, mid, light, rings=22, warp=1.0, contrast=0.40):
    """나뭇결(무늬목): 가로(U)로 흐르는 가는 늦재 선이 굽이치며 아치를 그리고, 섬유 결과 물관 자국이 겹친다."""
    y = np.arange(N)[:, None] / N
    arch = noise(seed, 2.9, (2.5, 1))                           # 큰 굽이 (판재의 무늬 아치)
    drift = noise(seed + 1, 2.2, (9, 1))                        # 결 따라 완만한 흔들림
    space = noise(seed + 7, 1.6, (40, 1))                      # 결 간격이 고르지 않게 (가로로 길게 늘인 노이즈 = 세로로만 변함)
    phase = rings * y + warp * (0.35 * arch + 0.12 * drift) + 1.6 * space   # 무늬목 판재처럼 거의 곧은 결, 간격은 들쭉날쭉
    fr = phase - np.floor(phase)
    width = 0.10 + 0.05 * (noise(seed + 5, 2.0, (6, 1)) * 0.5 + 0.5)
    late = np.exp(-((fr - 0.5) / width) ** 2) * (0.55 + 0.45 * norm01(noise(seed + 8, 2.2, (8, 1))))  # 가는 늦재 선, 진하기도 들쭉날쭉
    soft = np.sin(2 * np.pi * phase) * 0.5 + 0.5                # 이른재·늦재 사이 넓은 톤
    streak = norm01(noise(seed + 2, 0.75, (28, 1)))             # 섬유 결 (가로로 아주 길게)
    pores = (bandpass(seed + 3, 0.2, 0.07, (16, 1)) > 1.7).astype(float)
    broad = noise(seed + 4, 2.8) * 0.5 + 0.5                    # 판재마다 다른 큰 얼룩
    t = np.clip(contrast * (0.65 * late + 0.35 * soft) + 0.45 * (streak - 0.5) + 0.2 * (broad - 0.5) + 0.3, 0, 1)
    col = lerp(lerp(light, mid, np.clip(t * 1.5, 0, 1)), dark, np.clip(t * 1.6 - 0.65, 0, 1))
    col *= (1 - 0.16 * pores)[..., None]
    h = 0.7 * streak - 0.9 * pores + 0.15 * late
    return col, h


def boucle(seed, base, var=0.06, loop_px=18.0, depth=0.28):
    """부클레: 작은 고리 실이 엉긴 면. 고리 크기 loop_px 픽셀."""
    f0 = 1.0 / loop_px
    r1 = 1 - np.abs(bandpass(seed, f0, f0 * 0.35))
    r2 = 1 - np.abs(bandpass(seed + 1, f0 * 1.9, f0 * 0.6))
    h = norm01(0.65 * r1 + 0.35 * r2)
    tone = noise(seed + 2, 2.2) * var
    shade = 1 - depth + depth * h                                 # 고리 사이 틈이 조금 어둡다 (실 자체의 음영)
    col = base[None, None, :] * (shade * (1 + tone))[..., None]
    return col, h


def leather(seed, base, var=0.028):
    """가죽: 작은 오돌토돌한 결 + 넓은 주름 + 얼룩."""
    pebble = 1 - np.abs(bandpass(seed, 1 / 9.0, 1 / 30.0))
    wrinkle = 1 - np.abs(bandpass(seed + 1, 1 / 70.0, 1 / 160.0, (1.4, 1)))
    mott = noise(seed + 2, 2.4)
    h = norm01(0.7 * pebble + 0.3 * wrinkle)
    col = base[None, None, :] * (1 + var * mott + 0.06 * (h - 0.5))[..., None]
    return col, h


def fabric(seed, base, var=0.025, grain_px=5.0):
    """고운 패브릭(마이크로화이버·셔닐): 가는 실 결 + 약한 얼룩."""
    fine = bandpass(seed, 1 / grain_px, 1 / (grain_px * 3))
    weave = np.sin(2 * np.pi * np.arange(N)[None, :] / 6.0) * np.sin(2 * np.pi * np.arange(N)[:, None] / 6.0)
    mott = noise(seed + 1, 1.4)                                  # 작은 얼룩만 (큰 얼룩은 타일마다 반복돼 줄지어 보인다)
    h = norm01(0.7 * fine + 0.3 * weave)
    col = base[None, None, :] * (1 + var * mott + 0.05 * (h - 0.5))[..., None]
    return col, h


def plaster(seed, base, var=0.035):
    """마이크로시멘트·도장 면: 아주 약한 얼룩과 잔점."""
    mott = noise(seed, 2.0)
    speck = noise(seed + 1, 0.2)
    h = norm01(0.5 * noise(seed + 2, 1.2) + 0.2 * speck)
    col = base[None, None, :] * (1 + var * mott + 0.012 * speck)[..., None]
    return col, h


def travertine(seed, dark, mid, light):
    """회색 트래버틴·마블: 가로로 흐르는 층 띠 + 가는 결 + 작은 구멍."""
    y = np.arange(N)[:, None] / N
    w = noise(seed, 2.6, (3, 1))
    phase = 7 * y + 0.8 * w
    band = (np.sin(2 * np.pi * phase) * 0.5 + 0.5) * 0.6 + 0.4 * (np.sin(2 * np.pi * 3.0 * phase) * 0.5 + 0.5)
    fine = norm01(noise(seed + 1, 1.0, (30, 1)))               # 층을 따라 흐르는 가는 결
    fr = (23 * y + 2.2 * w + 0.15 * noise(seed + 2, 1.8, (12, 1)))
    fr = fr - np.floor(fr)
    vein = np.exp(-((fr - 0.5) / 0.035) ** 2) * (noise(seed + 6, 2.0, (4, 1)) > -0.3)
    pits = (bandpass(seed + 3, 0.12, 0.04, (8, 1)) > 2.3).astype(float)
    t = np.clip(0.45 * band + 0.75 * (fine - 0.5) + 0.25, 0, 1)
    col = lerp(lerp(light, mid, t), dark, 0.75 * vein)
    col *= (1 - 0.22 * pits)[..., None]
    h = 0.25 * fine - 1.0 * pits
    return col, h


# (이름, 함수, 노멀 세기) — 색은 사진 픽셀이 아니라 조명을 감안해 정한 원색(sRGB)
TEXTURES = {
    "leather_cognac": (lambda: leather(11, hexrgb("#8A5435")), 1.2),
    "plaster_cream": (lambda: plaster(21, hexrgb("#BFB7A8")), 0.6),
    "fabric_grey": (lambda: fabric(31, hexrgb("#7D766E"), var=0.02, grain_px=4.0), 1.0),
    "oak_natural": (lambda: wood(41, hexrgb("#5E4632"), hexrgb("#7A5E45"), hexrgb("#94775A"), rings=12, contrast=0.32), 1.2),
    "velvet_sand": (lambda: fabric(51, hexrgb("#937E62"), var=0.02, grain_px=3.0), 0.8),
    "walnut_espresso": (lambda: wood(61, hexrgb("#1F130D"), hexrgb("#331F16"), hexrgb("#462C20"), rings=16, contrast=0.32), 1.2),
    "boucle_white": (lambda: boucle(71, hexrgb("#E6E3DD"), loop_px=16.0, depth=0.30), 3.2),
    "walnut_mid": (lambda: wood(81, hexrgb("#3A2418"), hexrgb("#5A3B29"), hexrgb("#7A5640"), rings=18), 1.2),
    "walnut_warm": (lambda: wood(91, hexrgb("#3F2414"), hexrgb("#6A4128"), hexrgb("#8C5C3B"), rings=20), 1.2),
    "travertine_grey": (lambda: travertine(101, hexrgb("#4A4744"), hexrgb("#6C6863"), hexrgb("#8C8882")), 1.0),
    "boucle_brown": (lambda: boucle(111, hexrgb("#4D3D36"), loop_px=14.0, depth=0.30), 3.0),
}


def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for name, (make, strength) in TEXTURES.items():
        col, h = make()
        save_color(col, out / f"{name}_color.jpg")
        save_normal(h, strength, out / f"{name}_normal.png")
        print(name, (out / f"{name}_color.jpg").stat().st_size // 1024, "KB +", (out / f"{name}_normal.png").stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "textures"))
