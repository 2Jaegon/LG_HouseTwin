"""도면에 그려진 벽 두께: 벽을 가로지르는 줄마다 두 면(어두운 띠의 양 끝) 사이를 잰다.

벽 자리(중심선)는 치수 눈금이 정하고(worker/plan_vector.py), 여기서는 두께만 잰다. 단위는 그림 px.
한 줄로 그린 벽이 중간에 두께가 바뀌면(바깥벽이 안벽으로 이어지는 줄) 다른 벽이 만나는 자리에서 나눈다.
"""
from __future__ import annotations

import numpy as np
from PIL import Image

from .plan_pixels import PxWall

MIN_DARK = 40        # 벽 띠가 바탕보다 이만큼은 어두워야 잰다 (0 ~ 255)
MIN_SAMPLES = 4      # 잰 줄이 이보다 적으면 모르는 것으로 둔다
CLEAR_PX = 0.6       # 잰 값 절반이 이 폭 안에 모여야 두 면이 또렷한 것이다 (벽에 붙여 그린 가구·글자는 값이 흩어진다)
STEP_PX = 0.75       # 이어진 두 구간 두께가 이만큼 넘게 다르면 다른 벽이다


def _width(prof: np.ndarray, pos: float, thick: float) -> float | None:
    """벽을 가로지른 한 줄(prof = 어두운 정도)에서 pos 둘레 어두운 띠의 폭: 가장 어두운 값의 절반이 되는 두 자리 사이"""
    c = pos - 0.5  # 픽셀 i는 [i, i + 1)을 덮는다
    lo, hi = max(0, int(np.floor(c - thick / 2))), min(len(prof), int(np.ceil(c + thick / 2)) + 1)
    if hi <= lo:
        return None
    j = lo + int(prof[lo:hi].argmax())
    half = prof[j] / 2
    if prof[j] < MIN_DARK:
        return None
    left = right = j
    while left > 0 and prof[left - 1] >= half:
        left -= 1
    while right < len(prof) - 1 and prof[right + 1] >= half:
        right += 1
    if left == 0 or right == len(prof) - 1:
        return None
    a = left - (prof[left] - half) / (prof[left] - prof[left - 1])
    b = right + (prof[right] - half) / (prof[right] - prof[right + 1])
    return float(b - a)


def _typical(vals: list[float]) -> float | None:
    """잰 값들이 가장 촘촘히 모인 절반의 가운데 값. 모이지 않으면 None"""
    if len(vals) < MIN_SAMPLES:
        return None
    v = np.sort(np.array(vals))
    h = (len(v) + 1) // 2
    spans = v[h - 1:] - v[:len(v) - h + 1]
    i = int(spans.argmin())
    return float(np.median(v[i:i + h])) if spans[i] <= CLEAR_PX else None


def face_widths(img: Image.Image, walls: list[PxWall]) -> list[list[tuple[float, float, float | None]]]:
    """벽마다 [(시작 px, 끝 px, 두께 px 또는 None)]. 두께가 한결같은 벽은 한 구간이고, 바뀌는 벽은 다른 벽이 만나는 자리에서 나뉜다"""
    dark = 255.0 - np.asarray(img.convert("L"), dtype=float)
    out = []
    for w in walls:
        meet = [q for q in walls if q.horiz != w.horiz and w.a - q.thick / 2 - 2 <= q.pos <= w.b + q.thick / 2 + 2
                and q.a - max(q.thick, w.thick) / 2 - 2 <= w.pos <= q.b + max(q.thick, w.thick) / 2 + 2]
        in_gap = lambda t: any(g[0] - 1 <= t <= g[1] + 1 for g in w.gaps)  # noqa: E731
        cuts = sorted({q.pos for q in meet if w.a + w.thick < q.pos < w.b - w.thick and not in_gap(q.pos)})
        edges = [w.a, *cuts, w.b]
        samples: list[list[float]] = [[] for _ in edges[1:]]
        for ti in range(int(np.ceil(w.a)) + 1, int(np.floor(w.b)) - 1):
            t = ti + 0.5
            if in_gap(t) or any(abs(t - q.pos) <= q.thick / 2 + 1.5 for q in meet):
                continue
            got = _width(dark[:, ti] if w.horiz else dark[ti, :], w.pos, w.thick)
            if got is not None:
                samples[max(i for i, e in enumerate(edges[:-1]) if e <= t)].append(got)
        parts: list[tuple[float, float, list[float]]] = []
        for a, b, vals in zip(edges, edges[1:], samples):
            prev = _typical(parts[-1][2]) if parts else None
            now = _typical(vals)
            if parts and (prev is None or now is None or abs(prev - now) < STEP_PX):
                parts[-1] = (parts[-1][0], b, parts[-1][2] + vals if prev is not None and now is not None
                             else (parts[-1][2] if now is None else vals))
            else:
                parts.append((a, b, vals))
        out.append([(a, b, _typical(vals)) for a, b, vals in parts])
    return out


KIND_GAP_PX = 1.2   # 두 종류의 가운데 폭이 이만큼(그리고 얇은 쪽의 KIND_GAP만큼)은 달라야 다른 종류다. 그 안은 그림의 흔들림
KIND_GAP = 0.2
MAX_KINDS = 3


def _median(rows: list[tuple[float, float]]) -> float:
    """길이로 무게를 준 가운데 값. rows = [(폭 px, 길이 px)] (폭 차례)"""
    half, run = sum(n for _, n in rows) / 2, 0.0
    for v, n in rows:
        run += n
        if run >= half:
            return v
    return rows[-1][0]


def width_classes(parts: list[tuple[float, float]]) -> list[float]:
    """잰 폭들 [(폭 px, 그 구간 길이 px)] → 그림이 그린 벽 종류마다 가운데 폭 (얇은 것부터).
    같은 종류 벽도 잰 폭이 ±0.5 px 흔들린다. 또렷이 갈리는 만큼만 종류를 나눈다"""
    rows = sorted((v, n) for v, n in parts if n > 0)
    if not rows:
        return []
    for k in range(MAX_KINDS, 1, -1):
        cuts = [_median(rows[len(rows) * i // k: len(rows) * (i + 1) // k] or rows) for i in range(k)]
        for _ in range(20):  # 가까운 가운데 폭으로 모으고 가운데를 다시 잡기를 되풀이
            groups = [[r for r in rows if min(range(k), key=lambda j: abs(r[0] - cuts[j])) == i] for i in range(k)]
            new = [_median(g) if g else c for g, c in zip(groups, cuts)]
            if new == cuts:
                break
            cuts = new
        if all(groups) and all(b - a >= max(KIND_GAP_PX, KIND_GAP * a) for a, b in zip(cuts, cuts[1:])):
            return cuts
    return [_median(rows)]
