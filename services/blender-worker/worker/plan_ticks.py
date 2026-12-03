"""도면 둘레의 치수선과 눈금(치수 보조선) 자리를 그림 픽셀에서 찾는다. 순수 계산 (numpy).

치수선은 집 바깥(위·아래·왼쪽·오른쪽)에 집과 나란히 그은 가늘고 긴 선이다. 눈금은 그 선을 가로지르는 짧은 표시
(세로 막대, 빗금, 점)다. 치수 숫자는 선 한쪽에만 있으므로, 선 위아래(또는 좌우) 양쪽에 다 잉크가 있는 곳만 눈금으로 본다.
숫자는 AI가 읽는다(core/plan_read.py). 눈금 자리와 숫자를 짝짓고 mm로 바꾸는 일은 worker/plan_vector.py가 한다.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from PIL import Image

from worker.plan_pixels import PxWall, _runs

INK_LUM = 232        # 치수선은 아주 옅게 그린 도면이 많다 (집도면은 170~215)
INK_SAT = 60
MIN_LINE = 0.1       # 집 길이의 이만큼 넘게 끊기지 않고 이어진 선만 치수선
MIN_LINE_PX = 20
GAP_FROM_HOUSE = 3   # 집 테두리에서 이만큼 떨어진 곳부터 본다
TICK_REACH = 3       # 선에서 이만큼 위아래까지 눈금 잉크를 본다
TICK_JOIN = 6        # 눈금끼리는 이만큼보다 떨어져 있다 (빗금 폭까지 넓힌 봉우리 하나를 둘로 세지 않게)
TICK_SLANT = 2       # 빗금 눈금: 선 위아래 잉크가 이만큼까지 엇갈려도 된다
TICK_DELTA = 12      # 바탕보다 이만큼 넘게 어두우면 눈금 잉크 (JPEG 얼룩은 이보다 옅다)


@dataclass
class PxChain:
    side: str            # top | bottom | left | right
    pos: float           # 치수선 자리 (위·아래 줄은 y, 왼쪽·오른쪽 줄은 x)
    ticks: list[float]   # 눈금 자리 (위·아래 줄은 x, 왼쪽·오른쪽 줄은 y), 작은 것부터


def gray_ink(img: Image.Image) -> np.ndarray:
    """무채색 잉크의 밝기. 색이 있는 곳(칠한 바닥)은 255(흰색)로 본다"""
    a = np.asarray(img.convert("RGB")).astype(np.int16)
    lum = 0.299 * a[..., 0] + 0.587 * a[..., 1] + 0.114 * a[..., 2]
    sat = a.max(axis=2) - a.min(axis=2)
    return np.where(sat < INK_SAT, lum, 255.0)


def house_box(walls: list[PxWall]) -> tuple[float, float, float, float] | None:
    """벽 바깥 면 기준 집 테두리 (x0, y0, x1, y1)"""
    if not walls:
        return None
    xs, ys = [], []
    for w in walls:
        h = w.thick / 2
        if w.horiz:
            ys += [w.pos - h, w.pos + h]
            xs += [w.a - h, w.b + h]
        else:
            xs += [w.pos - h, w.pos + h]
            ys += [w.a - h, w.b + h]
    return min(xs), min(ys), max(xs), max(ys)


def _lines(region: np.ndarray, min_len: int) -> list[tuple[float, int, int, int, int]]:
    """가로로 길게 이어진 가는 선. (중심 행, 첫 행, 끝 행, 시작 열, 끝 열)"""
    rows = []
    for r, row in enumerate(region):
        s, e = _runs(row)
        if len(s) and (e - s).max() >= min_len:
            k = int(np.argmax(e - s))
            rows.append((r, int(s[k]), int(e[k])))
    out, group = [], []
    for item in rows + [None]:
        if group and (item is None or item[0] - group[-1][0] > 1):
            r0, r1 = group[0][0], group[-1][0]
            out.append(((r0 + r1) / 2, r0, r1, min(g[1] for g in group), max(g[2] for g in group)))
            group = []
        if item is not None:
            group.append(item)
    return out


def _widen_max(v: np.ndarray, r: int) -> np.ndarray:
    out = v.copy()
    for d in range(1, r + 1):
        out[d:] = np.maximum(out[d:], v[:-d])
        out[:-d] = np.maximum(out[:-d], v[d:])
    return out


def _ticks(lum: np.ndarray, r0: int, r1: int, c0: int, c1: int) -> list[float]:
    """선(r0~r1행, c0~c1열)을 위아래로 가로지르는 짧은 표시의 가운데 열.

    옅은 도면은 눈금이 바탕보다 20~30 밝기만 어둡다. 그래서 선 바로 옆 행마다 바탕(그 행의 중앙값)보다
    얼마나 어두운지(대비)를 잰다. 숫자는 선 한쪽에만 있으니, 위아래 대비 중 작은 쪽이 큰 곳만 눈금이다.
    """
    h, w = lum.shape
    lo, hi = max(c0 - TICK_REACH, 0), min(c1 + TICK_REACH, w)

    def side(rows: range) -> np.ndarray:
        out = np.zeros(w)
        for r in rows:
            if 0 <= r < h:
                row = lum[r]
                out = np.maximum(out, np.median(row[lo:hi]) - row)
        return out

    # 빗금 눈금은 선 위와 아래가 몇 px 엇갈린다
    above = _widen_max(side(range(r0 - TICK_REACH, r0)), TICK_SLANT)
    below = _widen_max(side(range(r1 + 1, r1 + 1 + TICK_REACH)), TICK_SLANT)
    score = np.minimum(above, below)
    out = []
    for c in np.argsort(-score[lo:hi]) + lo:
        if score[c] < TICK_DELTA:
            break
        if all(abs(c - o) > TICK_JOIN for o in out):
            out.append(int(c))
    # 가장 센 열 둘레에서 대비가 반 넘는 열들의 가운데
    ticks = []
    for c in out:
        a = b = c
        while a - 1 >= lo and score[a - 1] >= score[c] / 2 and c - a < TICK_JOIN:
            a -= 1
        while b + 1 < hi and score[b + 1] >= score[c] / 2 and b - c < TICK_JOIN:
            b += 1
        ticks.append((a + b + 1) / 2)
    return sorted(ticks)


def _side(lum: np.ndarray, side: str, box, min_len: int) -> list[PxChain]:
    x0, y0, x1, y1 = box
    if side == "top":
        lo, hi, m, flip = 0, int(y0) - GAP_FROM_HOUSE, lum, True
    elif side == "bottom":
        lo, hi, m, flip = int(np.ceil(y1)) + GAP_FROM_HOUSE, lum.shape[0], lum, False
    elif side == "left":
        lo, hi, m, flip = 0, int(x0) - GAP_FROM_HOUSE, lum.T, True
    else:
        lo, hi, m, flip = int(np.ceil(x1)) + GAP_FROM_HOUSE, lum.shape[1], lum.T, False
    if hi - lo < 3:
        return []
    region = m[lo:hi]
    chains = []
    for mid, r0, r1, c0, c1 in _lines(region < INK_LUM, min_len):
        ticks = _ticks(region, r0, r1, c0, c1)
        if len(ticks) >= 2:
            chains.append(PxChain(side, lo + mid + 0.5, ticks))
    # 집에 가까운 줄부터
    chains.sort(key=lambda c: -c.pos if flip else c.pos)
    return chains


def find_chains(img: Image.Image, walls: list[PxWall]) -> list[PxChain]:
    box = house_box(walls)
    if box is None:
        return []
    lum = gray_ink(img)
    out = []
    for side in ("top", "bottom", "left", "right"):
        along = box[2] - box[0] if side in ("top", "bottom") else box[3] - box[1]
        out += _side(lum, side, box, max(MIN_LINE_PX, int(MIN_LINE * along)))
    return out
