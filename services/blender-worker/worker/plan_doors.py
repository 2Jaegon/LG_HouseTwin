"""도면 그림에서 문을 가린다. 문은 열리는 호(부채꼴)로 그린다. 순수 계산 (numpy).

벽이 끊긴 자리에 가는 선이 지나가면 창으로 보는데(worker/plan_pixels.py), 집도면의 거실·현관 양개문처럼
문짝을 가는 선으로 그린 문도 그렇게 보인다. 그래서 끊긴 자리 옆에 호가 있으면 문으로 바로잡는다.
- 외문: 끊긴 자리 한쪽 끝이 경첩, 반지름은 끊긴 폭. 양개문: 양쪽 끝이 경첩, 반지름은 폭의 반.
- 방문이 다른 벽에 바로 붙어 있으면 벽 조각이 그 벽까지 가지 않고 끝나서 끊긴 자리로 잡히지 않는다.
  벽 끝과 앞의 벽 사이가 문 폭만큼 비어 있고 거기에 호가 있으면 벽을 이어 문 자리로 남긴다.
- 다른 벽이 가로지르는 끊긴 자리(양개문과 방문이 그 벽을 사이에 두고 붙은 곳)는 그 벽에서 나눈다.
- 나란한 두 벽에 거의 같은 자리로 난 창 둘은 발코니다. 바깥쪽이 발코니 바깥 창.
- 창 줄처럼 그렸어도 구분선이 셋 넘게(여러 짝) 있고 바로 뒤에 얕은 칸이 있으면 붙박이장 문이다 (서랍장, 지예 2026-12-04).
좌표는 그림 픽셀 (발코니만 mm). 벽은 plan_pixels.PxWall.
"""
from __future__ import annotations

import math

import numpy as np
from PIL import Image

from worker.plan_pixels import PxWall, solid_cols

INK_LUM, INK_SAT = 200, 60   # 호는 회색·검정 가는 선이다. 칠한 바닥(채도), 연한 타일 줄눈(밝음)은 빠진다
ARC_DEG = (15.0, 75.0)       # 호에서 이 각도만 본다 (벽·문짝 선과 겹치는 양 끝은 뺀다)
ARC_N = 24
ARC_HIT = 0.5                # 호 위에 선이 있는 비율이 호 안팎보다 이만큼 넘게 크면 문
RING = (0.7, 1.3)            # 호 안팎은 반지름의 이만큼 자리. 벽처럼 넓게 칠한 곳은 안팎도 칠해져 있어 호가 아니다
SINGLE_MM, DOUBLE_MM = 1300.0, 2400.0  # 외문·양개문 폭이 이보다 넓으면 문이 아니다 (발코니 큰 창)
RADII = (0.85, 1.0, 1.15)    # 끊긴 폭은 벽 끝에서 재서 문짝 길이와 몇 px 다르다
ARC_FULL, ARC_BLANK = 0.75, 0.2  # 문으로 정해진 자리의 방향 읽기: 호 선이 이만큼 이어지고 호 안쪽이 이만큼만 차 있으면 호
DOOR_MM = (550.0, 1300.0)    # 벽 끝과 앞 벽 사이가 이만큼이면 문 자리일 수 있다
OVERLAP = 0.5                # 발코니 두 창이 좁은 쪽 폭의 이만큼 넘게 겹쳐야 짝이다
CLOSET_MM = 1200.0           # 붙박이장 깊이: 문 줄 뒤 나란한 벽까지 이만큼 안
CLOSET_SPLITS = 3            # 문 줄에 구분선이 이만큼 넘게 있으면 여러 짝 (창은 두 짝, 구분선 하나)
SPLIT_COVER = 0.7            # 벽 띠를 이만큼 넘게 가로지른 선이 구분선
LEAF_MID = 0.15              # 두 짝 문 구분선은 문 줄 한가운데에서 폭의 이만큼 안


def ink_mask(img: Image.Image) -> np.ndarray:
    a = np.asarray(img.convert("RGB")).astype(np.int16)
    lum = 0.299 * a[..., 0] + 0.587 * a[..., 1] + 0.114 * a[..., 2]
    sat = a.max(axis=2) - a.min(axis=2)
    return (lum < INK_LUM) & (sat < INK_SAT)


def _hits(ink: np.ndarray, xs: np.ndarray, ys: np.ndarray) -> np.ndarray:
    """점마다 둘레 3×3 안에 선이 있는지"""
    h, w = ink.shape
    out = np.zeros(len(xs), dtype=bool)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            x, y = np.rint(xs).astype(int) + dx, np.rint(ys).astype(int) + dy
            ok = (x >= 0) & (x < w) & (y >= 0) & (y < h)
            out[ok] |= ink[y[ok], x[ok]]
    return out


def _ring(ink: np.ndarray, w: PxWall, hinges, base: float, side: int, k: float) -> float:
    t = np.radians(np.linspace(*ARC_DEG, ARC_N))
    got = []
    for h, d, r in hinges:
        u = h + d * r * k * np.cos(t)
        v = base + side * r * k * np.sin(t)
        got.append(_hits(ink, u, v) if w.horiz else _hits(ink, v, u))
    return float(np.concatenate(got).mean())


def _arcs(w: PxWall, a: float, b: float, mm_per_px: float | None):
    """벽 w의 [a, b] 자리에 있을 수 있는 호: (열리는 쪽, 호 중심 줄, 경첩 "a"·"b"·"both", 경첩들)"""
    L = b - a
    if L <= 2:
        return
    configs = [("a", ((a, 1, L),)), ("b", ((b, -1, L),)), ("both", ((a, 1, L / 2), (b, -1, L / 2)))]
    if mm_per_px:
        configs = [c for c in configs if L * mm_per_px <= (SINGLE_MM if len(c[1]) == 1 else DOUBLE_MM)]
    for side in (1, -1):
        for base in (w.pos, w.pos + side * w.thick / 2):  # 호 중심을 벽 가운데에 그리기도, 벽 면에 그리기도 한다
            for hinge, hinges in configs:
                yield side, base, hinge, hinges


def _best_arc(ink: np.ndarray, w: PxWall, a: float, b: float, mm_per_px: float | None = None):
    """벽 w의 [a, b] 자리 옆 호 가운데 가장 잘 맞는 것 → (점수, 경첩 "a"·"b"·"both", 열리는 쪽 +1·-1).
    점수 = 호 위에 선이 있는 비율 - 호 안팎에 있는 비율 (-1~1). 열리는 쪽은 벽 중심선 자리(pos)가 커지는 쪽이 +1"""
    best = (0.0, None, 0)
    for side, base, hinge, hinges in _arcs(w, a, b, mm_per_px):
        off = max(_ring(ink, w, hinges, base, side, q) for q in RING)
        for k in RADII:
            got = _ring(ink, w, hinges, base, side, k) - off
            if got > best[0]:
                best = (got, hinge, side)
    return best


def _full_arc(ink: np.ndarray, w: PxWall, a: float, b: float, mm_per_px: float | None = None):
    """호 바깥은 보지 않고 찾는다 → (경첩, 열리는 쪽) 또는 None. 문틀 안쪽에서 시작한 호는 바깥 비교 원에,
    좁은 칸의 문은 옆 벽에 걸려 점수가 깎인다 (우리 집 주방 옆 발코니 문). 문인지 가리는 데는 쓰지 않는다"""
    best, how = 0.0, None
    for side, base, hinge, hinges in _arcs(w, a, b, mm_per_px):
        inside = _ring(ink, w, hinges, base, side, RING[0])
        if inside > ARC_BLANK:
            continue
        for k in RADII:
            on = _ring(ink, w, hinges, base, side, k)
            if on >= ARC_FULL and on - inside > best:
                best, how = on - inside, (hinge, side)
    return how


def arc_score(ink: np.ndarray, w: PxWall, a: float, b: float, mm_per_px: float | None = None) -> float:
    """벽 w의 [a, b] 자리 옆에 문이 열리는 호가 있는 정도 (-1~1). 외문·양개문, 벽 양쪽 중 가장 잘 맞는 것.
    mm_per_px를 주면 문이 될 수 없는 폭은 뺀다"""
    return _best_arc(ink, w, a, b, mm_per_px)[0]


def door_swing(ink: np.ndarray, w: PxWall, a: float, b: float, mm_per_px: float | None = None) -> tuple[str, int] | None:
    """문이 어떻게 열리는지: (경첩 "start"(a 쪽)·"end"(b 쪽)·"both"(양개문), 열리는 쪽 +1·-1). 호가 없으면 None.
    a-b는 이미 문으로 정해진 자리다. 구분선이 있는 두 짝 문(미닫이)은 뚜렷한 호만 본다"""
    score, hinge, side = _best_arc(ink, w, a, b, mm_per_px)
    if score < ARC_HIT or hinge is None:
        full = _full_arc(ink, w, a, b, mm_per_px) if closet_leaves(ink, w, a, b) < 2 else None
        if full is None:
            return None
        hinge, side = full
    return {"a": "start", "b": "end"}.get(hinge, hinge), side


def is_door(ink: np.ndarray, w: PxWall, a: float, b: float, mm_per_px: float | None = None) -> bool:
    return arc_score(ink, w, a, b, mm_per_px) >= ARC_HIT


def _crosses(p: PxWall, w: PxWall) -> bool:
    """벽 p가 벽 w의 줄에 닿거나 그 줄을 가로지르는지"""
    return p.horiz != w.horiz and p.a - w.thick / 2 - 2 <= w.pos <= p.b + w.thick / 2 + 2


def split_at_walls(walls: list[PxWall]) -> None:
    """다른 벽이 지나가는 끊긴 자리를 그 벽 양쪽 둘로 나눈다"""
    for w in walls:
        out = []
        for g0, g1, glazed in w.gaps:
            s = g0
            for p in sorted((p for p in walls if _crosses(p, w) and g0 < p.pos < g1), key=lambda p: p.pos):
                if p.pos - p.thick / 2 > s:
                    out.append((s, p.pos - p.thick / 2, glazed))
                s = max(s, p.pos + p.thick / 2)
            if g1 > s:
                out.append((s, g1, glazed))
        w.gaps = out


def _touched(w: PxWall, e: float, walls: list[PxWall]) -> bool:
    return any(_crosses(p, w) and abs(p.pos - e) <= max(p.thick, w.thick) / 2 + 2 for p in walls)


def end_doors(ink: np.ndarray, walls: list[PxWall], mm_per_px: float, dark: np.ndarray | None = None) -> int:
    """다른 벽에 바로 붙은 문(외문·양개문): 벽 끝과 앞 벽 사이 빈자리에 호가 있으면 벽을 앞 벽까지 잇고 그 자리를 끊긴 자리로 남긴다.
    이은 수를 돌려준다. dark(벽 마스크)를 주면 벽이 그대로 이어 칠해진 자리(같은 벽의 다른 조각)는 문으로 보지 않는다"""
    lo, hi = DOOR_MM[0] / mm_per_px, DOUBLE_MM / mm_per_px  # 현관 양개문처럼 두 짝 문도 (닫아야 현관 밖 공용 로비가 집과 나뉜다)
    n = 0
    for w in walls:
        for end, d in (("a", -1), ("b", 1)):
            e = getattr(w, end)
            if _touched(w, e, walls):
                continue
            ahead = [p for p in walls if _crosses(p, w) and lo <= (p.pos - e) * d - p.thick / 2 <= hi]
            if not ahead:
                continue
            p = min(ahead, key=lambda p: (p.pos - e) * d)
            g0, g1 = sorted((e, p.pos - d * p.thick / 2))
            if any(q is not p and _crosses(q, w) and g0 < q.pos < g1 for q in walls):
                continue
            if dark is not None and solid_cols(dark if w.horiz else dark.T, w, g0, g1).mean() > 0.5:
                continue
            if not is_door(ink, w, g0, g1, mm_per_px):
                continue
            setattr(w, end, p.pos)
            w.gaps = sorted(w.gaps + [(g0, g1, False)])
            n += 1
    return n


def _span(w, o) -> tuple[bool, float, float, float] | None:
    """가로·세로 벽 위 문·창의 (가로벽인지, 벽 줄 자리, 시작, 끝) mm"""
    horiz = abs(w.y1 - w.y2) < 1
    if not horiz and abs(w.x1 - w.x2) >= 1:
        return None
    p1, p2 = (w.x1, w.x2) if horiz else (w.y1, w.y2)
    d = 1.0 if p2 >= p1 else -1.0
    s, e = p1 + d * o.offset_mm, p1 + d * (o.offset_mm + o.width_mm)
    return horiz, (w.y1 if horiz else w.x1), min(s, e), max(s, e)


def balcony(walls, openings, center: tuple[float, float], depth_mm: tuple[float, float]) -> tuple[set[int], set[int]]:
    """발코니 (바깥 창, 방과 발코니 사이 창)의 번호들. walls는 mm PlanWall, openings는 PlanOpening.
    나란한 두 벽(depth_mm만큼 떨어진)에 거의 같은 자리로 난 창 둘 중 집 가운데서 먼 쪽이 바깥 창"""
    glass = []
    for i, o in enumerate(openings):
        if o.type != "door" and not o.closet and 0 <= o.wall < len(walls) and (sp := _span(walls[o.wall], o)) is not None:
            glass.append((i, *sp))
    outer, inner = set(), set()
    for i, h, pos, s, e in glass:
        c = center[1] if h else center[0]
        for j, h2, pos2, s2, e2 in glass:
            if h2 == h and depth_mm[0] <= abs(pos2 - pos) <= depth_mm[1] and \
                    min(e, e2) - max(s, s2) >= OVERLAP * min(e - s, e2 - s2) and abs(pos - c) > abs(pos2 - c):
                outer.add(i)
                inner.add(j)
    return outer, inner - outer


def _splits(ink: np.ndarray, w: PxWall, a: float, b: float) -> int:
    """끊긴 자리 [a, b]에서 벽 띠를 가로지르는 구분선 수 (양 끝 벽 토막은 뺀다)"""
    lo, hi = int(np.floor(w.pos - w.thick / 2)), int(np.ceil(w.pos + w.thick / 2))
    t0, t1 = int(np.ceil(a)) + 2, int(np.floor(b)) - 2
    if t1 <= t0:
        return 0
    band = ink[max(lo, 0):hi + 1, t0:t1] if w.horiz else ink[t0:t1, max(lo, 0):hi + 1].T
    cross = band.mean(axis=0) >= SPLIT_COVER
    return int(np.count_nonzero(np.diff(np.concatenate(([0], cross.astype(np.int8)))) == 1))


def closet_leaves(ink: np.ndarray, w: PxWall, a: float, b: float) -> int:
    """붙박이장 문 짝 수: 문 줄을 가로지르는 구분선 + 1"""
    return _splits(ink, w, a, b) + 1


def _two_leaf(ink: np.ndarray, w: PxWall, a: float, b: float) -> bool:
    """문 두 짝 기호: 벽 띠 양쪽 가에 문 줄을 따라 그은 선 둘, 그 사이 한가운데에 구분선 하나"""
    lo, hi = int(np.floor(w.pos - w.thick / 2)), int(np.ceil(w.pos + w.thick / 2))
    t0, t1 = int(np.ceil(a)) + 2, int(np.floor(b)) - 2
    if t1 - t0 < 4:
        return False
    band = ink[max(lo, 0):hi + 1, t0:t1] if w.horiz else ink[t0:t1, max(lo, 0):hi + 1].T
    rows = np.flatnonzero(band.mean(axis=1) >= SPLIT_COVER)
    if len(rows) < 2 or rows[-1] - rows[0] < 2:
        return False
    cols = np.flatnonzero(band[rows[0] + 1:rows[-1]].mean(axis=0) >= SPLIT_COVER)
    n = band.shape[1]
    return len(cols) > 0 and cols[-1] - cols[0] <= 2 and abs(cols.mean() - (n - 1) / 2) <= LEAF_MID * n


def _side(w: PxWall, e: float, walls: list[PxWall]) -> PxWall | None:
    """벽 w 줄의 e 자리 바로 옆에 와 닿는 벽 (문 줄 끝의 벽 토막만큼은 떨어져 있어도 된다)"""
    return next((p for p in walls if _crosses(p, w) and abs(p.pos - e) <= p.thick / 2 + w.thick), None)


def closet_back(ink: np.ndarray, w: PxWall, a: float, b: float, walls: list[PxWall], mm_per_px: float) -> PxWall | None:
    """끊긴 자리가 붙박이장 문이면 그 뒤 벽, 아니면 None.
    여러 짝(구분선 CLOSET_SPLITS 넘게)이거나, 두 짝이어도 옆벽에서 옆벽까지 칸 앞을 다 막은 문(문 두 짝 폭 안)이면 붙박이장"""
    sides = (_side(w, a, walls), _side(w, b, walls))
    pair = None not in sides and (b - a) * mm_per_px <= DOUBLE_MM and _two_leaf(ink, w, a, b)
    if _splits(ink, w, a, b) < CLOSET_SPLITS and not pair:
        return None
    best = None
    for q in walls:
        if q is w or q.horiz != w.horiz:
            continue
        d = abs(q.pos - w.pos)
        if d <= (q.thick + w.thick) / 2 or d * mm_per_px > CLOSET_MM:
            continue
        if min(q.b, b) - max(q.a, a) < 0.8 * (b - a):
            continue
        if pair and not all(p.a - 2 <= min(q.pos, w.pos) and max(q.pos, w.pos) <= p.b + 2 for p in sides):
            continue  # 옆벽이 뒤 벽까지 가야 닫힌 칸이다
        if best is None or d < abs(best.pos - w.pos):
            best = q
    return best


def end_closets(ink: np.ndarray, walls: list[PxWall], mm_per_px: float, dark: np.ndarray) -> int:
    """벽 없이 문 두 짝 기호만으로 앞을 막은 얕은 칸(복도·방 옆 수납장): 문 줄이 벽으로 잡히지 않아 빈 칸으로 남는다.
    벽 끝에 닿은 옆벽 너머가 그런 칸이면 벽을 칸 건너편 벽까지 잇고 문 자리를 끊긴 자리(창 선 있음)로 남긴다. 이은 수를 돌려준다"""
    lo, hi = DOOR_MM[0] / mm_per_px, DOUBLE_MM / mm_per_px
    n = 0
    for w in walls:
        for end, d in (("a", -1), ("b", 1)):
            near = next((p for p in walls if _crosses(p, w) and abs(p.pos - getattr(w, end)) <= max(p.thick, w.thick) / 2 + 2), None)
            if near is None:
                continue
            ahead = [p for p in walls if _crosses(p, w) and lo <= (p.pos - near.pos) * d - (p.thick + near.thick) / 2 <= hi]
            if not ahead:
                continue
            far = min(ahead, key=lambda p: (p.pos - near.pos) * d)
            g0, g1 = sorted((near.pos + d * near.thick / 2, far.pos - d * far.thick / 2))
            if any(q is not w and q.horiz == w.horiz and abs(q.pos - w.pos) <= (q.thick + w.thick) / 2 and q.a < g1 and q.b > g0
                   for q in walls):
                continue  # 그 자리에 이미 벽이 있다
            open_ = np.flatnonzero(~solid_cols(dark if w.horiz else dark.T, w, g0, g1))  # 양 끝 벽 토막은 문 자리가 아니다
            if len(open_) == 0:
                continue
            c0 = int(np.ceil(g0))
            g0, g1 = max(g0, c0 + open_[0] - 0.5), min(g1, c0 + open_[-1] + 0.5)
            if not _two_leaf(ink, w, g0, g1) or closet_back(ink, w, g0, g1, walls, mm_per_px) is None:
                continue
            setattr(w, end, far.pos)
            w.gaps = sorted(w.gaps + [(g0, g1, True)])
            n += 1
    return n
