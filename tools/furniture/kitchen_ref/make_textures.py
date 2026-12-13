"""절차 텍스처: 마감 무늬(대리석 결·트래버틴·미장·나무 결·석재 알갱이)를 numpy로 만든다. 사진 픽셀을 쓰지 않는다.

- 1024 px 한 장이 0.6 m 반복 (bl_modules.py의 박스 UV와 같은 값). 주파수가 정수라 끝이 이어진다.
- 색은 마감 목록(cabinet_finishes.json) hex 기준. 밝기 변화는 재질 무늬뿐이고 조명·그림자는 굽지 않는다.
- 나무: 결 방향 grain=h이면 가로, 아니면 세로 (도어 정면 기준).

실행: uv run python tools/furniture/kitchen_ref/make_textures.py --out <폴더>/textures
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
FINISHES = ROOT / "data" / "finishes" / "cabinet_finishes.json"
PX, REPEAT_M = 1024, 0.6
PATTERNED = {"wood", "stone", "stone_veined", "travertine", "plaster"}


def _rgb(h: str) -> np.ndarray:
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], dtype=np.float64) / 255


def _noise(rng, scale: float, n: int = PX) -> np.ndarray:
    """끝이 이어지는(주기) 잡음: 흰 잡음을 주파수 영역에서 걸러 낸다. scale이 클수록 큰 얼룩. 값 −1~1."""
    f = np.fft.fftfreq(n)
    k = np.sqrt(f[:, None] ** 2 + f[None, :] ** 2)
    filt = np.exp(-(k * scale) ** 2)
    out = np.real(np.fft.ifft2(np.fft.fft2(rng.standard_normal((n, n))) * filt))
    return out / (np.abs(out).max() or 1)


def _fbm(rng, scales=(160, 60, 22, 8), weights=(1, .5, .25, .12)) -> np.ndarray:
    v = sum(w * _noise(rng, s) for s, w in zip(scales, weights))
    return v / (np.abs(v).max() or 1)


def _aniso(rng, along: float, across: float, angle_deg: float) -> np.ndarray:
    """한 방향으로 길게 늘어난 주기 잡음 (결·줄무늬). angle 90 = 세로(이미지 위아래), 0 = 가로. 값 −1~1."""
    f = np.fft.fftfreq(PX)
    fy, fx = np.meshgrid(f, f, indexing="ij")  # 행 = 세로(y), 열 = 가로(x)
    a = np.radians(angle_deg)
    u = fx * np.cos(a) + fy * np.sin(a)    # 결 방향 주파수 (작아야 길다)
    v = -fx * np.sin(a) + fy * np.cos(a)   # 결을 가로지르는 주파수
    filt = np.exp(-(u * along) ** 2 - (v * across) ** 2)
    out = np.real(np.fft.ifft2(np.fft.fft2(rng.standard_normal((PX, PX))) * filt))
    return out / (np.abs(out).max() or 1)


def _veins(rng, a: int, b: int, warp: float, width: float, fade: float) -> np.ndarray:
    """비스듬한 결 한 묶음: 정수 방향(a, b)의 줄을 낮은 주파수 잡음으로 휘게 하고, 군데군데 옅어지게 한다. 값 0~1.
    a·b가 정수라 끝이 이어진다. 잡음 전체의 0선을 결로 쓰면 지렁이 무늬가 되어 줄 수를 정해 둔다."""
    y, x = np.mgrid[0:PX, 0:PX] / PX
    bend = warp * (_noise(rng, 230) + .18 * _noise(rng, 70) + .04 * _noise(rng, 14))
    phase = 2 * np.pi * (a * x + b * y) + bend
    w = width * (1 + .5 * _noise(rng, 90))
    line = np.exp(-(1 - np.cos(phase)) / np.maximum(w, width * .2))
    mask = np.clip(.55 + fade * _noise(rng, 160), 0, 1)
    halo = np.exp(-(1 - np.cos(phase)) / (width * 14)) * .22
    return np.clip(line * mask + halo * mask, 0, 1)


def marble(base: str, vein: str, rng) -> np.ndarray:
    """흰 바탕에 한쪽(비스듬히)으로 길게 흐르는 결 + 결 방향으로 번진 옅은 회색 띠 + 옅은 구름.
    휨(warp)을 작게 둔다: 크면 결이 고리·소용돌이로 말려 사진(K1 아일랜드)의 길게 흐르는 결과 달라진다."""
    v = np.clip(.85 * _veins(rng, 1, 1, .55, .004, .9) + .45 * _veins(rng, 2, 1, .7, .0013, 1.1)
                + .22 * _veins(rng, 3, 2, .9, .0005, 1.3), 0, 1)
    wash = np.clip(_aniso(rng, 240, 60, -45), 0, 1) ** 1.5 * .22   # (1, 1) 결과 같은 방향
    cloud = .03 * _noise(rng, 140)
    b, c = _rgb(base), _rgb(vein)
    t = np.clip(v + wash * (1 - v), 0, 1)
    return np.clip(b[None, None] * (1 + cloud[..., None]) * (1 - t[..., None]) + c[None, None] * t[..., None], 0, 1)


def marble_bold(base: str, vein: str, rng) -> np.ndarray:
    """굵은 결 대리석 (vein_style bold): 가장자리가 또렷한 굵은 결 + 결 둘레에 모인 짙은 얼룩 + 가는 결가지.
    사진(K2 상판)처럼 검은 결이 빽빽하다. 가는 결 대리석(marble)은 그대로 둔다."""
    main = np.clip((_veins(rng, 1, 1, .8, .05, .5) - .3) * 2.2, 0, 1)
    v = np.clip(main + .9 * _veins(rng, 2, 1, 1.0, .012, .8)
                + .7 * _veins(rng, 3, 2, 1.2, .004, 1.0) + .5 * _veins(rng, 5, 3, 1.4, .0012, 1.2), 0, 1)
    near = np.clip(_veins(rng, 1, 1, .8, .45, .4) * 1.5, 0, 1)
    patch = np.clip((_fbm(rng, (150, 55, 20, 7), (1, .6, .35, .2)) * near + .02) * 6, 0, 1)
    t = np.clip(np.maximum(v, patch), 0, 1)
    b, c = _rgb(base), _rgb(vein)
    cloud = .03 * _noise(rng, 140)
    return np.clip(b[None, None] * (1 + cloud[..., None]) * (1 - t[..., None]) + c[None, None] * t[..., None], 0, 1)


def wood(base: str, rng, horizontal: bool) -> np.ndarray:
    """곧은 결(쪽 붙임 오크): 결 방향으로 긴 가는 줄 + 굵은 줄 + 판마다 다른 옅은 색 차이."""
    ang = 0 if horizontal else 90
    fine = _aniso(rng, 500, 2.5, ang)
    mid = _aniso(rng, 420, 9, ang)
    patch = _aniso(rng, 160, 60, ang)
    tone = .09 * fine + .07 * mid + .04 * patch
    return np.clip(_rgb(base)[None, None] * (1 + tone[..., None]), 0, 1)


def travertine(base: str, rng) -> np.ndarray:
    """가로로 긴 띠 결 + 작은 구멍 (약하게)."""
    bands = _aniso(rng, 600, 14, 0)
    fine = _aniso(rng, 300, 3, 0)
    pits = (_aniso(rng, 6, 2.5, 0) > .62).astype(float) * .10
    tone = .06 * bands + .03 * fine - pits
    return np.clip(_rgb(base)[None, None] * (1 + tone[..., None]), 0, 1)


def plaster(base: str, rng) -> np.ndarray:
    """미장 얼룩 (약하게)."""
    tone = .045 * _fbm(rng, (260, 110, 40, 12)) + .015 * _noise(rng, 2)
    return np.clip(_rgb(base)[None, None] * (1 + tone[..., None]), 0, 1)


def stone(base: str, rng) -> np.ndarray:
    """잔 알갱이 석재."""
    tone = .04 * _noise(rng, 3) + .03 * _noise(rng, 60)
    return np.clip(_rgb(base)[None, None] * (1 + tone[..., None]), 0, 1)


def texture_for(f: dict, seed: int) -> np.ndarray | None:
    rng = np.random.default_rng(seed)
    kind = f.get("kind")
    if kind == "stone_veined":
        draw = marble_bold if f.get("vein_style") == "bold" else marble
        return draw(f["hex"], f.get("vein_hex") or "#8E8984", rng)
    if kind == "wood":
        return wood(f["hex"], rng, f.get("grain") == "h")
    if kind == "travertine":
        return travertine(f["hex"], rng)
    if kind == "plaster":
        return plaster(f["hex"], rng)
    if kind == "stone":
        return stone(f["hex"], rng)
    return None


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", required=True)
    ap.add_argument("--ids", nargs="*", help="이 마감만 (기본: 무늬 있는 마감 전부)")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    data = json.loads(FINISHES.read_text(encoding="utf-8"))
    index = []
    for g, group in enumerate(("panel", "top", "handle")):  # handle: 나무 홈 손잡이(groove_oak)도 결이 있다
        for i, f in enumerate(data[group]):
            if f.get("kind") not in PATTERNED or (args.ids and f["id"] not in args.ids):
                continue
            img = texture_for(f, seed=1000 + i + 500 * g)
            path = out / f"{f['id']}.png"
            Image.fromarray((img * 255 + .5).astype(np.uint8)).save(path, optimize=True)
            index.append({"id": f["id"], "group": group, "kind": f["kind"], "file": path.name, "px": PX, "repeat_m": REPEAT_M,
                          "source": "numpy 절차 생성 (사진 픽셀 없음)", "tone_basis": f.get("tone_basis", "catalog")})
    (out / "textures.json").write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"텍스처 {len(index)}장 → {out}")


if __name__ == "__main__":
    main()
