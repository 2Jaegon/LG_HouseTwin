"""그림에서 찾은 벽·눈금(픽셀)과 AI가 읽은 치수 숫자로 mm 평면을 만든다. 순수 계산.

1. 변마다 AI가 읽은 숫자 줄을 그림에서 찾은 치수선과 짝짓는다. 숫자 비율로 눈금 자리를 예상하고
   가장 가까운 눈금 후보를 고른다 (JPEG 얼룩 후보는 여기서 걸러진다).
2. 축(가로·세로)마다 (눈금 px, mm) 쌍을 모은다. 긴 줄부터 기준으로 삼고, 다른 줄은 겹치는 눈금으로 자리를 정한다.
   같은 눈금인데 숫자가 다르면(나눠 적은 합 ≠ 전체) 긴 줄(전체)을 지키고 알린다.
3. 눈금에 닿는 벽은 그 숫자 자리에 그대로 둔다(10 mm 안). 눈금 사이 벽은 그림 비율로 늘이거나 줄인다.
4. 벽이 끊긴 자리는 문·창이 된다 (창 선이 지나가면 창, 아니면 문). 열리는 호가 있으면 창 선이 지나가도 문이고,
   다른 벽에 바로 붙은 문도 호로 찾는다. 나란한 두 벽의 같은 자리 창은 발코니 창이다 (worker/plan_doors.py).
5. 욕조·변기·세면대 기호를 찾아 mm 상자로 남긴다 (worker/plan_symbols.py). 여러 짝 문 뒤 얕은 칸은 붙박이장 상자.
"""
from __future__ import annotations

import bisect
import math
from dataclasses import dataclass, field

import numpy as np
from PIL import Image

from worker.plan_doors import balcony, closet_back, closet_leaves, door_swing, end_closets, end_doors, ink_mask, is_door, split_at_walls
from worker.plan_faces import face_widths, width_classes
from worker.plan_pixels import PxWall, dark_mask, find_walls, straighten
from worker.plan_room import PlanOpening, PlanRead, PlanSymbol, PlanWall
from worker.plan_symbols import counter_parts, drop_counter_lines, find_counters, find_symbols
from worker.plan_ticks import PxChain, find_chains, house_box

FIT_TOL = 0.03       # 예상 눈금 자리에서 줄 길이의 이만큼 안에 있는 후보만 고른다
FIT_TOL_PX = 3
MAX_MISS = 0.34      # 줄의 눈금 중 이만큼 넘게 못 찾으면 그 줄과는 짝이 아니다
SHARE_PX = 2.5       # 다른 줄의 눈금과 이만큼 안이면 같은 보조선
SAME_MM = 10
MISCLOSE = 0.05      # 나눠 적은 합과 전체가 이만큼 안에서 다르면 같은 구간을 잰 것이다 (차이를 칸마다 나눈다)
END_PX = 1.0         # 벽 끝이 만나는 벽 면에서 이만큼 벗어나 있어도 그 벽에 닿은 것
ONE_LINE_PX = 1.0    # 위·아래(왼쪽·오른쪽) 눈금이 그림에서 이 안이면 같은 벽을 가리킨다
TICK_TO_WALL = 0.75  # 벽 두께의 이만큼(최소 3 px) 안에 눈금이 있으면 그 벽의 치수다
TICK_TO_WALL_PX = 3
TICK_TO_WALL_MM = 150  # 그린 사람이 눈금을 벽 중심에서 이만큼까지 비껴 그린다 (집도면 실측 ±4 px)
SCALE_DRIFT = 0.05   # 가로·세로 축척이 이만큼 넘게 다르면 알린다
EXTERIOR = 0.75      # 가장 두꺼운 벽 두께의 이만큼 넘으면 바깥벽
SLIDING_MIN_MM = 1500  # 안쪽 벽의 창 자리가 이만큼 넓으면 발코니로 나가는 유리문
BALCONY_MM = (700, 2600)  # 창 난 나란한 두 벽이 이만큼 떨어져 있으면 그 사이가 발코니
JOG_MM = 400         # 나란한 두 벽 끝이 이만큼 안에서 비껴 있으면 짧은 벽으로 잇는다
UNIT_M_BELOW = 100    # 가장 긴 줄 합이 이보다 작으면 m로 적은 도면 (집은 수 m~수십 m)
UNIT_CM_BELOW = 2500  # 이보다 작으면 cm로 적은 도면 (mm라면 2.5 m보다 작은 집이 된다)
REVERSED = 0.3       # 거꾸로 읽은 차례로 맞출 때 더하는 값 (바로 읽은 쪽을 조금 더 믿는다)

SIDE_AXIS = {"top": "x", "bottom": "x", "left": "y", "right": "y"}
LO_SIDES, HI_SIDES = ("top", "left"), ("bottom", "right")
SIDE_LINE_MIN = 3    # 한 변의 눈금이 이만큼은 있어야 그 변 눈금만으로 사이를 늘이고 줄인다 (전체 치수 한 줄뿐이면 두 변을 같이 쓴다)
SAME_LINE = 0.5      # 끝을 맞대고 이어 그린 두 벽이 두꺼운 쪽 두께의 이만큼 안에서 비껴 있으면 한 줄이다


@dataclass
class Knot:
    px: float
    mm: float
    side: str
    span: float  # 이 눈금을 낸 줄의 전체 길이 (긴 줄이 우선)


@dataclass
class Vectorized:
    plan: PlanRead
    warnings: list[str] = field(default_factory=list)
    knots: dict[str, list[Knot]] = field(default_factory=dict)
    axes: dict[str, "_Axis"] = field(default_factory=dict)  # 벽 줄에 맞춘 줄자 (그림 px ↔ mm, 점검·겹쳐 보기용)


def _mm(v: float) -> str:
    return f"{round(v):,} mm"


def fit_row(cands: list[float], values: list[float]) -> tuple[list[float], float] | None:
    """숫자 줄에 맞는 눈금 자리(px)를 후보에서 고른다. (눈금들, 어긋난 정도) 또는 None"""
    n = len(values)
    total = sum(values)
    if n == 0 or total <= 0 or len(cands) < 2:
        return None
    cum = np.cumsum([0.0] + list(values)) / total
    best = None
    for i in range(len(cands)):
        for j in range(len(cands) - 1, i, -1):
            a, b = cands[i], cands[j]
            span = b - a
            tol = max(FIT_TOL_PX, FIT_TOL * span)
            ticks, cost, miss = [a], 0.0, 0
            for f in cum[1:-1]:
                p = a + f * span
                near = min((c for c in cands[i + 1:j]), key=lambda c: abs(c - p), default=None)
                if near is not None and abs(near - p) <= tol:
                    ticks.append(near)
                    cost += abs(near - p) / tol
                else:
                    ticks.append(p)
                    cost += 1.5
                    miss += 1
            ticks.append(b)
            if n > 1 and miss > MAX_MISS * (n - 1):
                continue
            if any(q <= p for p, q in zip(ticks, ticks[1:])):
                continue
            # 긴 줄을 고른다: 집 테두리 끝까지 가는 후보가 맞다 (짧게 잡으면 우연히 비율이 맞을 수 있다)
            score = cost - 2.0 * span / (cands[-1] - cands[0] or 1)
            if best is None or score < best[1]:
                best = (ticks, score)
    return best


def _pair(chains: list[PxChain], values: dict[str, list[list[float]]], warn: list[str]):
    """변마다 숫자 줄과 치수선을 짝짓는다. [(변, 눈금 px, 숫자)]"""
    out = []
    for side, rows in values.items():
        if side not in SIDE_AXIS:
            continue
        cand = [c for c in chains if c.side == side]
        used: set[int] = set()
        for ri, vals in enumerate(rows):
            vals = [float(v) for v in vals if v and v > 0]
            if not vals:
                continue
            best = None
            for ci, c in enumerate(cand):
                if ci in used:
                    continue
                # 거꾸로 읽어 온 줄(돌려서 읽은 왼쪽·오른쪽 줄)도 맞춰 본다. 바로 읽은 쪽을 조금 더 좋아한다
                for order, extra in ((vals, 0.0), (vals[::-1], REVERSED)):
                    fit = fit_row(c.ticks, order)
                    if fit is None:
                        continue
                    score = fit[1] + extra + (0.0 if ci == ri else 0.5)  # 같은 차례 줄을 조금 더 좋아한다
                    if best is None or score < best[0]:
                        best = (score, ci, fit[0], order)
            if best is None:
                warn.append(f"{_side_ko(side)} 치수 {'/'.join(f'{round(v):,}' for v in vals)}에 맞는 치수선을 그림에서 찾지 못했어요")
                continue
            used.add(best[1])
            out.append((side, best[2], best[3]))
    return out


def _side_ko(side: str) -> str:
    return {"top": "위", "bottom": "아래", "left": "왼쪽", "right": "오른쪽"}[side]


def _axis(rows, warn: list[str]) -> list[Knot]:
    """한 축의 짝지은 줄들을 (px, mm) 쌍으로. 긴 줄부터 기준"""
    knots: list[Knot] = []
    for side, ticks, vals in sorted(rows, key=lambda r: -sum(r[2])):
        rel = np.concatenate(([0.0], np.cumsum(vals)))
        span = rel[-1]
        offset = None
        ends = [min((k for k in knots if k.side == side and abs(k.px - t) <= SHARE_PX), key=lambda k: abs(k.px - t), default=None)
                for t in (ticks[0], ticks[-1])]
        whole = ends[1].mm - ends[0].mm if ends[0] is not None and ends[1] is not None else 0.0
        if len(vals) > 1 and SAME_MM < abs(whole - span) < MISCLOSE * span:
            # 같은 두 끝을 재는 전체 치수와 나눠 적은 합이 다르다. 어느 칸이 틀렸는지 알 수 없으니 전체는 지키고
            # 차이를 한 칸에 몰지 않고 칸 길이에 비례해 나눈다 (우리 집 오른쪽 15,200 / 15,290: 칸마다 5 ~ 26 mm)
            rel = rel * (whole / span)
            worst = max(abs(v * (whole / span - 1)) for v in vals)
            warn.append(f"{_side_ko(side)} 치수가 서로 맞지 않아요: 나눠 적은 치수를 더하면 {_mm(span)}인데 전체는 {_mm(whole)}이에요. "
                        f"전체 치수에 맞추고 차이 {_mm(abs(whole - span))}는 칸 길이에 비례해 나눴어요 (가장 많이 바뀐 칸 {_mm(worst)})")
            offset = ends[0].mm - rel[0]
        if offset is not None:
            pass
        elif knots:
            shared = [(abs(k.px - t), k.mm - rel[j]) for j, t in enumerate(ticks) for k in knots if abs(k.px - t) <= SHARE_PX]
            if shared:
                # 겹치는 눈금 여럿이 말하는 자리 중 가장 많이 맞는 것 (70 mm 떨어진 다른 보조선 하나에 끌려가지 않게).
                # 표가 같으면 줄 눈금 전체가 이미 정한 축과 더 잘 맞는 쪽 (한 칸 숫자가 틀린 줄은 틀린 칸 반대쪽 끝에 맞춘다)
                mono = _monotone(knots)

                def misfit(o: float) -> float:
                    inside = [j for j, t in enumerate(ticks) if mono[0].px <= t <= mono[-1].px] if len(mono) > 1 else []
                    return sum(abs(_interp(mono, ticks[j]) - (o + rel[j])) for j in inside) / max(len(inside), 1)

                offset = max(shared, key=lambda s: (sum(abs(o - s[1]) <= SAME_MM for _, o in shared), -misfit(s[1]), -s[0]))[1]
            else:
                offset = _interp(_monotone(knots), ticks[0]) - rel[0]
        else:
            offset = 0.0
        for j, t in enumerate(ticks):
            mm = offset + rel[j]
            # 다른 변의 눈금은 가까워도 다른 보조선일 수 있다 (위 10,970 / 아래 10,900). 같은 자리면 하나로 둔다
            twin = [k for k in knots if abs(k.px - t) <= SHARE_PX and (k.side == side or abs(k.mm - mm) <= SAME_MM)]
            if twin:
                k = min(twin, key=lambda k: abs(k.px - t))
                if abs(k.mm - mm) > SAME_MM and abs(k.mm - mm) < 0.05 * span:
                    whole = k.span
                    warn.append(f"{_side_ko(side)} 치수가 서로 맞지 않아요: 나눠 적은 치수를 더하면 {_mm(span)}인데 "
                                f"전체는 {_mm(whole)}이에요. 전체 치수에 맞췄어요")
                continue
            knots.append(Knot(t, mm, side, span))
    return sorted(knots, key=lambda k: k.px)


def _monotone(knots: list[Knot]) -> list[Knot]:
    """늘이고 줄이는 데 쓸 쌍. px가 커지는데 mm가 줄거나 같은 px에 숫자가 둘인 쌍은 뺀다 (긴 줄을 지킨다).

    빠진 쌍도 벽에 숫자를 붙일 때는 쓴다: 위 14,520과 아래 14,700이 그림에서 같은 자리여도 위쪽 벽과 아래쪽 벽은 다르다.
    """
    keep: list[Knot] = []
    for k in sorted(knots, key=lambda k: -k.span):
        if all((k.px - o.px) * (k.mm - o.mm) > 0 for o in keep):
            keep.append(k)
    return sorted(keep, key=lambda k: k.px)


def _scale(knots: list[Knot]) -> float | None:
    if len(knots) < 2 or knots[-1].px == knots[0].px:
        return None
    return (knots[-1].mm - knots[0].mm) / (knots[-1].px - knots[0].px)


def _interp(knots: list[Knot], px: float, scale: float | None = None) -> float:
    if not knots:
        return px * (scale or 1.0)
    if len(knots) == 1:
        return knots[0].mm + (px - knots[0].px) * (scale or 1.0)
    pxs = [k.px for k in knots]
    i = min(max(bisect.bisect_left(pxs, px), 1), len(knots) - 1)
    a, b = knots[i - 1], knots[i]
    if px < a.px or px > b.px:  # 바깥은 전체 축척으로
        s = scale or _scale(knots)
        ref = a if px < a.px else b
        return ref.mm + (px - ref.px) * s
    return a.mm + (px - a.px) * (b.mm - a.mm) / (b.px - a.px)


class _Axis:
    def __init__(self, knots: list[Knot], scale: float):
        self.knots, self.line, self.scale = knots, _monotone(knots), scale
        # 변마다 따로: 위·아래(왼쪽·오른쪽) 줄은 서로 다른 벽을 잰다. 한 줄로 섞으면 두 줄의 눈금 사이 몇 px 구간이
        # 엉뚱한 배율이 되어(우리 집 32 ~ 73 mm/px, 실제 41) 눈금 없는 벽과 문 폭이 늘거나 준다
        self.settle({})

    def settle(self, at: dict[int, float]) -> None:
        """눈금 사이를 늘이고 줄이는 줄자를 다시 맞춘다. at = {눈금 차례: 그 눈금이 가리키는 벽 줄 px}.
        눈금은 벽 가운데에서 몇 px 비껴 그려지므로, 치수를 받은 벽은 눈금 자리가 아니라 벽 줄이 그 숫자다"""
        moved = [Knot(at.get(i, k.px), k.mm, k.side, k.span) for i, k in enumerate(self.knots)]
        self.line = _monotone(moved)
        self.sides = {lo: _monotone([k for k in moved if (k.side in LO_SIDES) == lo]) for lo in (True, False)}

    def free(self, px: float, near_lo: bool | None = None) -> float:
        """눈금이 닿지 않는 자리의 mm. near_lo를 주면 그쪽 변의 눈금만으로 (그 변에 나눠 적은 치수가 있을 때)"""
        line = self.sides[near_lo] if near_lo is not None else self.line
        if len(line) < SIDE_LINE_MIN:
            line = self.line
        return _interp(line, px, self.scale)

    def reach(self, thick: float) -> float:
        return max(TICK_TO_WALL_PX, TICK_TO_WALL * thick, TICK_TO_WALL_MM / self.scale)

    def touches(self, px: float, w: PxWall) -> bool:
        """눈금 px가 벽 w의 치수일 수 있는지: 가운데에서 reach 안이거나, 가까운 면에서 그린 사람이 비껴 긋는 만큼 안.
        면으로만 닿는 두꺼운 벽은 그 벽에 더 가까운 눈금이 없을 때만 (집도면 오른쪽 800 눈금은 공용부 윗벽 면 2.5 px 위에 그었다.
        다른 눈금이 바로 그 벽을 재고 있으면 몇 px 떨어진 눈금은 그 벽이 아니다)"""
        off = abs(w.pos - px)
        if off <= self.reach(w.thick):
            return True
        return (off - w.thick / 2 <= max(TICK_TO_WALL_PX, TICK_TO_WALL_MM / self.scale)
                and all(abs(w.pos - k.px) >= off for k in self.knots))

    def hits(self, px: float, thick: float) -> list[Knot]:
        reach = self.reach(thick)
        return [k for k in self.knots if abs(k.px - px) <= reach]


def _near_lo(w: PxWall, box) -> bool:
    """벽이 위·왼쪽 치수 줄에 더 가까운지 (가로벽은 왼쪽·오른쪽, 세로벽은 위·아래를 견준다)"""
    lo, hi = (box[0], box[2]) if w.horiz else (box[1], box[3])
    return (w.a - lo) <= (hi - w.b)


def wall_lines(walls: list[PxWall], ax: _Axis, ay: _Axis, box) -> list[float]:
    """벽마다 가운데 줄이 서는 자리(mm). 가로벽은 y, 세로벽은 x.

    눈금 하나는 제 변에서 들어가며 처음 만나는 벽(과 같은 줄 벽)의 치수다. 가까이 있다고 집 건너편 벽까지 그 숫자를 받지 않는다.
    눈금을 못 받은 벽은 가까운 변의 눈금 사이 비율로 선다. 긴 벽 끝에 이어 그린 짧은 벽은 긴 벽과 한 줄이다.
    """
    pos: list[float] = [0.0] * len(walls)
    for horiz in (True, False):
        axis = ay if horiz else ax
        idx = [i for i, w in enumerate(walls) if w.horiz == horiz]
        bound: dict[int, list[Knot]] = {}
        at: dict[int, float] = {}
        for n, k in enumerate(axis.knots):
            cands = [i for i in idx if axis.touches(k.px, walls[i])]
            if not cands:
                continue
            lo = k.side in LO_SIDES
            first = min(cands, key=lambda i: (walls[i].a if lo else -walls[i].b, abs(walls[i].pos - k.px)))
            at[n] = walls[first].pos
            for i in cands:
                if i == first or abs(walls[i].pos - walls[first].pos) <= ONE_LINE_PX:
                    bound.setdefault(i, []).append(k)
        axis.settle(at)
        for i in idx:
            w, near = walls[i], _near_lo(walls[i], box)
            hits = bound.get(i)
            if hits:
                prefer = LO_SIDES if near else HI_SIDES
                pos[i] = min(hits, key=lambda k: (k.side not in prefer, abs(k.px - w.pos))).mm
            else:
                pos[i] = axis.free(w.pos, near)
        for i in sorted(idx, key=lambda i: walls[i].b - walls[i].a):  # 짧은 벽부터: 끝을 맞댄 더 긴 벽의 줄에 선다
            w = walls[i]
            joined = [j for j in idx if j != i and walls[j].b - walls[j].a > w.b - w.a
                      and abs(walls[j].pos - w.pos) <= SAME_LINE * max(walls[j].thick, w.thick)
                      and min(abs(walls[j].b - w.a), abs(walls[j].a - w.b)) <= END_PX
                      and not (w.apart and walls[j].apart)]  # 곧게 그린 한 줄을 치수가 달라 나눈 두 조각은 제 숫자대로
            if joined:
                pos[i] = pos[max(joined, key=lambda j: walls[j].b - walls[j].a)]
    return pos


THICK_MM = (80.0, 350.0)  # 벽 두께로 볼 수 있는 범위. 벗어나면 이 끝값으로
THICK_STEP_MM = 10.0      # 잰 두께를 이 단위로


def wall_faces(img, walls: list[PxWall], ax: _Axis, ay: _Axis, box, ext: float) -> list[list[tuple[float, float, float]]]:
    """벽마다 [(시작 px, 끝 px, 두께 mm)]: 그림에서 잰 두 면 사이(worker/plan_faces.py)를 그 도면이 그린 벽 종류의 두께로.
    중심선은 그대로 두고 두께만 정한다. 잰 폭은 같은 종류 벽끼리도 ±0.5 px 흔들리고 치수 칸마다 mm/px도 달라서,
    잰 값을 그대로 쓰면 같은 벽이 250 ~ 340 mm로 들쭉날쭉 선다. 종류(width_classes)마다 한 값으로 맞춘다.
    두 면이 또렷하지 않은 구간은 그림에서 찾은 띠 두께에 가까운 종류로"""
    rows = face_widths(img, walls)
    kinds = width_classes([(px, p1 - p0) for row in rows for p0, p1, px in row if px is not None]) or sorted({w.thick for w in walls})
    scale = (ax.scale + ay.scale) / 2  # 두께는 집 전체 한 배율로: 칸마다 다른 배율을 쓰면 같은 폭이 다른 mm가 된다
    mm = {k: min(max(round(k * scale / THICK_STEP_MM) * THICK_STEP_MM, THICK_MM[0]), THICK_MM[1]) for k in kinds}
    return [[(p0, p1, mm[min(kinds, key=lambda k: abs(k - (w.thick if px is None else px)))]) for p0, p1, px in row]
            for w, row in zip(walls, rows)]


def along_wall(anchors: list[tuple[float, float]], px: float, scale: float) -> float:
    """벽을 따라 px 자리의 mm. anchors = 그 벽의 두 끝과 닿는 벽들의 (px, 선 자리 mm).
    문·창은 양옆 벽 사이에서 그림에 그린 비율 그대로 선다. 맨 끝 밖은 전체 축척으로"""
    pts = [anchors[0]] if anchors else []
    for a in anchors[1:]:
        if a[0] > pts[-1][0] and a[1] > pts[-1][1]:
            pts.append(a)
    if not pts:
        return px * scale
    if len(pts) == 1 or px <= pts[0][0]:
        return pts[0][1] + (px - pts[0][0]) * scale
    if px >= pts[-1][0]:
        return pts[-1][1] + (px - pts[-1][0]) * scale
    i = next(i for i in range(1, len(pts)) if px <= pts[i][0])
    (p0, m0), (p1, m1) = pts[i - 1], pts[i]
    return m0 + (px - p0) * (m1 - m0) / (p1 - p0)


def _split_conflicts(walls: list[PxWall], ax: _Axis, ay: _Axis, warn: list[str] | None = None) -> list[PxWall]:
    """그림에서 한 줄로 이어진 벽인데 위·아래(왼쪽·오른쪽) 치수가 서로 다른 자리를 말하면, 가장 큰 끊긴 자리에서 나눈다.

    두 눈금이 그림에서도 떨어져 있을 때만이다 (벽 두께 안에서 조금 비낀 두 벽을 한 줄로 찾은 것).
    집도면처럼 위 14,520 · 아래 14,700 눈금이 그림에서 같은 자리면 곧은 한 벽이라 나누지 않고 알린다 (지예, 2026-12-08).
    끊긴 자리는 뒤 조각 머리에 문·창으로 남긴다 (버리면 문이 사라져 두 방이 그냥 트인다).
    """
    out = []
    for w in walls:
        axis = ay if w.horiz else ax
        hits = axis.hits(w.pos, w.thick)
        lo = [k for k in hits if k.side in ("top", "left")]
        hi = [k for k in hits if k.side in ("bottom", "right")]
        if w.gaps and lo and hi and min(abs(p.mm - q.mm) for p in lo for q in hi) > SAME_MM:
            g = max(w.gaps, key=lambda g: g[1] - g[0])
            cut, half = g[0], 0.0
            if min(abs(p.px - q.px) for p in lo for q in hi) <= ONE_LINE_PX:
                # 두 눈금이 그림에서 같은 자리다: 그림은 곧은 한 벽이고 숫자만 서로 다르다. 문 자리에서 나누면 방 안에서 벽이
                # 꺾여 보인다 (2026-12-08). 양쪽에서 벽이 와 닿는 자리(네 칸이 만나는 모서리)에서 나누면 두 숫자를 다 지키고
                # 어느 방에서 봐도 벽 면은 곧다 (2026-12-14). 그런 자리가 없으면 곧은 한 벽으로 두고 알린다
                cut, half = _crossing(w, walls, (g[0] + g[1]) / 2) or (None, 0.0)
                if warn is not None:
                    p, q = min(((p, q) for p in lo for q in hi), key=lambda pq: abs(pq[0].px - pq[1].px))
                    start = "맨 위 치수선 시작에서" if w.horiz else "왼쪽 바깥선에서"
                    warn.append(f"{start} 같은 벽까지 거리를 {_side_ko(p.side)} 치수줄은 {_mm(p.mm)}, {_side_ko(q.side)} 치수줄은 {_mm(q.mm)}로 "
                                "다르게 적었어요 (벽 길이가 아니라 그 벽이 선 자리예요). "
                                + ("그림에는 곧은 한 벽이라 가까운 쪽 치수 하나에 맞췄어요" if cut is None else
                                   "그림에는 곧은 한 벽이라 벽 넷이 만나는 모서리에서 나눠 두 치수를 다 지켰어요 (방마다 벽 면은 곧아요)"))
                if cut is None:
                    out.append(w)
                    continue
            # 가로지르는 벽이 지나는 끊긴 자리(양쪽 문 둘이 한 자리로 찾힌 것)는 그 벽 두께를 빼고 둘로 나눈다
            apart = half > 0  # 모서리에서 나눈 조각 (문 자리에서 나눈 것은 그림에서도 비껴 있어 원래대로)
            out.append(PxWall(w.horiz, w.pos, w.a, cut, w.thick,
                              [x if x[1] <= cut else (x[0], cut - half, *x[2:]) for x in w.gaps if x[0] < cut - half], apart))
            out.append(PxWall(w.horiz, w.pos, cut, w.b, w.thick,
                              [x if x[0] >= cut else (cut + half, *x[1:]) for x in w.gaps if x[1] > cut + half], apart))
        else:
            out.append(w)
    return out


def _crossing(w: PxWall, walls: list[PxWall], near: float) -> tuple[float, float] | None:
    """벽 w를 따라 양쪽에서 벽이 와 닿는 자리 중 near에 가장 가까운 곳: (자리 px, 그 벽 두께 반 px). 두 끝은 뺀다.
    문·창 자리는 w를 꿰뚫고 지나는 벽만 (두 문 사이를 지나는 벽을 그림에서 한 끊긴 자리로 찾는다). 없으면 None"""
    reach = w.thick / 2 + END_PX + 1
    sides: tuple[list[PxWall], list[PxWall]] = ([], [])
    for q in walls:
        if q.horiz == w.horiz or not (w.a + w.thick < q.pos < w.b - w.thick) or not (q.a - reach <= w.pos <= q.b + reach):
            continue
        through = q.a < w.pos - reach and q.b > w.pos + reach
        if not through and any(g0 < q.pos < g1 for g0, g1, *_ in w.gaps):  # 문·창 바로 옆 모서리는 된다
            continue
        if q.a < w.pos - reach:
            sides[0].append(q)
        if q.b > w.pos + reach:
            sides[1].append(q)
    cuts = [((p.pos + q.pos) / 2, max(p.thick, q.thick) / 2) for p in sides[0] for q in sides[1]
            if abs(p.pos - q.pos) <= max(p.thick, q.thick) / 2 + 1]
    return min(cuts, key=lambda c: abs(c[0] - near), default=None)


def _exterior(walls: list[PxWall]) -> float:
    return float(np.percentile([w.thick for w in walls], 90)) * EXTERIOR


def _jogs(out: list[PlanWall]) -> list[PlanWall]:
    """나란한 두 벽의 끝이 조금 비껴 끊겨 있으면(70 mm 꺾임 같은 것) 짧은 벽으로 잇는다"""
    extra = []
    ends = []
    for i, w in enumerate(out):
        for e in (1, 2):
            ends.append((i, e))
    for i, ei in ends:
        for j, ej in ends:
            if j <= i:
                continue
            a, b = out[i], out[j]
            ha, hb = a.y1 == a.y2, b.y1 == b.y2
            if ha != hb:
                continue
            pa = (getattr(a, f"x{ei}"), getattr(a, f"y{ei}"))
            pb = (getattr(b, f"x{ej}"), getattr(b, f"y{ej}"))
            if pa == pb:
                continue
            along, across = (abs(pa[0] - pb[0]), abs(pa[1] - pb[1])) if ha else (abs(pa[1] - pb[1]), abs(pa[0] - pb[0]))
            if across == 0 or along > JOG_MM or across > JOG_MM:
                continue
            if _touches(out, pa, i) or _touches(out, pb, j):
                continue
            mid = (pa[1 if not ha else 0] + pb[1 if not ha else 0]) / 2  # 비껴 있는 축의 가운데
            if ha:
                setattr(a, f"x{ei}", mid)
                setattr(b, f"x{ej}", mid)
                extra.append(PlanWall(x1=mid, y1=pa[1], x2=mid, y2=pb[1], exterior=a.exterior))
            else:
                setattr(a, f"y{ei}", mid)
                setattr(b, f"y{ej}", mid)
                extra.append(PlanWall(x1=pa[0], y1=mid, x2=pb[0], y2=mid, exterior=a.exterior))
    return out + extra


def _touches(out: list[PlanWall], p: tuple[float, float], skip: int) -> bool:
    for k, w in enumerate(out):
        if k == skip:
            continue
        if min(w.x1, w.x2) - 1 <= p[0] <= max(w.x1, w.x2) + 1 and min(w.y1, w.y2) - 1 <= p[1] <= max(w.y1, w.y2) + 1:
            return True
    return False


def met_wall(w: PxWall, e: float, walls: list[PxWall]) -> PxWall | None:
    """벽 w의 끝 e가 가 닿은 벽 (끝이 그 벽 두께 안). 그 벽이 w의 줄까지 와 있어야 한다:
    그림에서 한 줄인 벽이 위·아래 치수가 달라 둘로 나뉘면(_split_conflicts) 두 조각이 같은 px에 다른 mm로 선다.
    w가 닿지도 않는 조각의 숫자를 받으면 벽 끝이 실제로 만나는 조각에 못 미치거나 뚫고 나간다"""
    def off(p: PxWall) -> float:  # w의 줄이 p의 구간 밖으로 벗어난 px
        return max(p.a - w.pos, w.pos - p.b, 0.0)

    near = [p for p in walls if p.horiz != w.horiz and abs(p.pos - e) <= p.thick / 2 + END_PX
            and off(p) <= max(p.thick, w.thick) / 2 + 2]
    return min(near, key=lambda p: (off(p), abs(p.pos - e)), default=None)


def to_mm(values: dict[str, list[list[float]]], warn: list[str]) -> dict[str, list[list[float]]]:
    """cm나 m로 적은 치수를 mm로. 가장 긴 줄 합으로 가린다"""
    longest = max((sum(r) for rows in values.values() for r in rows), default=0.0)
    unit = 1000 if 0 < longest < UNIT_M_BELOW else (10 if 0 < longest < UNIT_CM_BELOW else 1)
    if unit == 1:
        return values
    warn.append(f"치수가 {'m' if unit == 1000 else 'cm'}로 적혀 있어 mm로 바꿨어요")
    return {s: [[v * unit for v in r] for r in rows] for s, rows in values.items()}


def vectorize(img: Image.Image, values: dict[str, list[list[float]]], walls: list[PxWall] | None = None) -> Vectorized | None:
    """그림 + 변마다 읽은 치수 숫자 → mm 평면. 벽이나 치수를 못 찾으면 None (AI가 좌표를 읽는 예전 방식으로)"""
    if walls is None:  # 벽을 따로 받지 않았으면 기운 도면부터 바로 세운다 (받았으면 그 그림 그대로)
        img = straighten(img)
        walls = find_walls(img)
    if len(walls) < 3 or not values:
        return None
    chains = find_chains(img, walls)
    warn: list[str] = []
    values = to_mm(values, warn)
    pairs = _pair(chains, values, warn)
    kx = _axis([p for p in pairs if SIDE_AXIS[p[0]] == "x"], warn)
    ky = _axis([p for p in pairs if SIDE_AXIS[p[0]] == "y"], warn)
    sx, sy = _scale(_monotone(kx)), _scale(_monotone(ky))
    if sx is None and sy is None:
        return None
    if sx and sy and abs(sx - sy) / max(sx, sy) > SCALE_DRIFT:
        warn.append(f"도면 가로·세로 축척이 서로 달라요 ({sx:.1f}, {sy:.1f} mm/px). 그림이 늘어났을 수 있어요")
    sx, sy = sx or sy, sy or sx
    counters = find_counters(img, walls, (sx + sy) / 2)
    walls = drop_counter_lines(walls, counters)  # 주방 상판 테두리·기호 선은 벽이 아니다
    box = house_box(walls)
    ax, ay = _Axis(kx, sx), _Axis(ky, sy)
    walls = _split_conflicts(walls, ax, ay, warn)
    ink = ink_mask(img)
    end_doors(ink, walls, (sx + sy) / 2, dark_mask(img))
    end_closets(ink, walls, (sx + sy) / 2, dark_mask(img))
    split_at_walls(walls)

    pos_mm = wall_lines(walls, ax, ay, box)

    def end_mm(w: PxWall, e: float) -> float:
        # 끝이 다른 벽 중심선에 붙어 있으면 그 벽의 mm를 그대로 쓴다 (모서리가 정확히 만난다)
        p = met_wall(w, e, walls)
        if p is not None:
            return next(m for q, m in zip(walls, pos_mm) if q is p)
        return (ax if w.horiz else ay).free(e, (w.pos - (box[1] if w.horiz else box[0])) <= ((box[3] if w.horiz else box[2]) - w.pos))

    def anchors(w: PxWall, a: float, b: float) -> list[tuple[float, float]]:
        """벽 w를 따라 자리를 아는 점들: 두 끝과, 이 벽에 닿거나 가로지르는 벽들의 줄"""
        reach = lambda q: max(q.thick, w.thick) / 2 + 2  # noqa: E731
        mid = [(q.pos, m) for q, m in zip(walls, pos_mm)
               if q.horiz != w.horiz and w.a < q.pos < w.b and q.a - reach(q) <= w.pos <= q.b + reach(q)]
        return sorted([(w.a, a), *mid, (w.b, b)])

    ext = _exterior(walls)
    out: list[PlanWall] = []
    openings: list[PlanOpening] = []
    closets: list[PlanSymbol] = []
    mmpx = (sx + sy) / 2
    faces = wall_faces(img, walls, ax, ay, box, ext)

    def half(w: PxWall, t: float) -> float:
        """벽 w의 t(px) 자리에서 중심선부터 면까지 (mm)"""
        parts = faces[next(i for i, q in enumerate(walls) if q is w)]
        return next((th for p0, p1, th in parts if p0 <= t <= p1), parts[-1][2]) / 2

    for w, m, parts in zip(walls, pos_mm, faces):
        a, b = end_mm(w, w.a), end_mm(w, w.b)
        exterior = w.thick >= ext
        known = anchors(w, a, b)
        first = len(out)
        for p0, p1, th in parts:  # 그린 두께가 바뀌는 줄은 구간마다 벽 하나 (끝은 그 자리에서 만나는 벽 줄)
            c0, c1 = (a if p0 == w.a else along_wall(known, p0, mmpx)), (b if p1 == w.b else along_wall(known, p1, mmpx))
            out.append(PlanWall(x1=c0, y1=m, x2=c1, y2=m, exterior=exterior, thickness_mm=th) if w.horiz
                       else PlanWall(x1=m, y1=c0, x2=m, y2=c1, exterior=exterior, thickness_mm=th))
        for g0, g1, glazed in w.gaps:
            s, e = along_wall(known, g0, mmpx), along_wall(known, g1, mmpx)
            part = next((i for i, p in enumerate(parts) if p[0] <= (g0 + g1) / 2 <= p[1]), 0)
            idx = first + part
            a = out[idx].x1 if w.horiz else out[idx].y1
            width = e - s
            back = None
            if glazed and not is_door(ink, w, g0, g1, mmpx):
                kind = "window" if exterior or width < SLIDING_MIN_MM else "sliding_door"
                back = closet_back(ink, w, g0, g1, walls, mmpx)
            else:
                kind = "door"
            if back is not None:  # 붙박이장 문: 뒤 칸을 수납장 상자로 (벽 면 사이, 끊긴 자리 폭)
                side = 1 if back.pos > w.pos else -1
                far = next(v for q, v in zip(walls, pos_mm) if q is back)  # 깊이는 3D에 서는 두 벽 자리(mm)에서 잰다
                c0, c1 = sorted((m + side * half(w, (g0 + g1) / 2), far - side * half(back, (g0 + g1) / 2)))
                (bx0, bx1), (by0, by1) = ((s, e), (c0, c1)) if w.horiz else ((c0, c1), (s, e))
                closets.append(PlanSymbol(kind="closet", x1=bx0, y1=by0, x2=bx1, y2=by1))
            how = door_swing(ink, w, g0, g1, (sx + sy) / 2) if kind == "door" else None
            leaves = closet_leaves(ink, w, g0, g1)
            swing = {}
            if how:  # pos가 커지는 쪽(+1): 가로벽(x+ 방향)은 y+ = 왼쪽, 세로벽(y+ 방향)은 x+ = 오른쪽
                swing = {"hinge": how[0], "swing": ("left" if how[1] > 0 else "right") if w.horiz else ("right" if how[1] > 0 else "left")}
            elif kind == "door" and back is None and leaves >= 2:  # 호 없이 구분선으로 그린 두 짝 문(드레스룸 등)은 미닫이
                swing = {"operation": "sliding"}
            if back is not None:
                swing = {"leaves": leaves}
            openings.append(PlanOpening(type=kind, wall=idx, offset_mm=s - a, width_mm=width, closet=back is not None,
                                        **({"leaves": leaves} if back is None and leaves >= 2 and "leaves" not in swing else {}), **swing))
    xs, ys = [v for w in out for v in (w.x1, w.x2)], [v for w in out for v in (w.y1, w.y2)]
    outer, inner = balcony(out, openings, ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2), BALCONY_MM)
    for i in outer:
        openings[i] = openings[i].model_copy(update={"type": "balcony_window"})
    for i in inner:  # 방과 발코니 사이 창: 바깥벽 두께로 그렸어도 폭으로만 가린다
        kind = "window" if openings[i].width_mm < SLIDING_MIN_MM else "sliding_door"
        openings[i] = openings[i].model_copy(update={"type": kind})
    out = _jogs(out)
    # 욕조·변기·세면대 기호 (욕실 칸에 놓는 일은 worker/plan_fixtures.py)
    mid_x, mid_y = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2

    def sym_mm(s) -> dict:  # 기호도 가까운 변의 눈금으로 (옆에 선 벽과 같은 비율)
        top, left = (s.y0 + s.y1) / 2 <= mid_y, (s.x0 + s.x1) / 2 <= mid_x
        return {"x1": ax.free(s.x0, top), "y1": ay.free(s.y0, left), "x2": ax.free(s.x1, top), "y2": ay.free(s.y1, left)}

    symbols = [PlanSymbol(kind=s.kind, **sym_mm(s))
               for s in find_symbols(img, walls, mmpx) + counters + counter_parts(img, counters, mmpx)] + closets  # 주방 상판과 그 안 가스레인지·개수대도
    plan = PlanRead(readable=True, scale_from="dimensions", walls=out, openings=openings, exact=True, symbols=symbols)
    return Vectorized(plan, warn, {"x": kx, "y": ky}, {"x": ax, "y": ay})
