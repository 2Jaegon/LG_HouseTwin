"""도면 치수선 숫자로 벽 좌표를 맞춘다. 순수 계산.

AI는 치수선마다 눈금(치수 보조선)이 어디 있는지와 눈금 사이에 적힌 숫자만 읽는다.
눈금 자리는 AI가 어림한 좌표라 조금씩 어긋나지만 숫자는 도면에 적힌 그대로다.
그래서 눈금마다 (읽은 자리, 숫자로 계산한 자리) 쌍을 만들고, 벽 좌표를 그 쌍 사이에서 늘이거나 줄인 뒤
눈금 가까이 있는 벽은 숫자로 계산한 자리에 그대로 붙인다. 치수가 적힌 벽은 숫자와 같아진다.

한 변에 치수선이 여러 줄이면(나눠 적은 줄 + 전체 줄) 끝 눈금이 같은 자리다.
나눠 적은 숫자의 합이 전체와 다르면 전체 치수를 지키고 알린다.
"""
from __future__ import annotations

import bisect
from typing import Callable, Literal

from pydantic import BaseModel, Field

SNAP_MM = 200        # 늘이고 줄인 뒤 눈금에서 이만큼 안에 있는 벽은 눈금 자리에 붙인다
MATCH_MM = 400       # 다른 줄의 눈금과 읽은 자리가 이만큼 가까우면 같은 보조선으로 본다
MATCH_RATIO = 0.03   # 집이 크면 어림 오차도 크다: 줄 길이의 3%까지
SAME_MM = 10         # 숫자로 계산한 자리가 이만큼 안이면 같은 자리로 본다
MAX_GAP_RATIO = 0.05  # 같은 끝 눈금인데 숫자가 이보다 더 다르면 잘못 읽은 줄로 보고 알리지도 않는다

X_SIDES, Y_SIDES = ("top", "bottom"), ("left", "right")


class DimChain(BaseModel):
    side: Literal["top", "bottom", "left", "right"] = Field(description="치수선이 도면의 어느 쪽에 있는지")
    ticks: list[float] = Field(description="눈금(치수 보조선) 자리. 위·아래 줄은 x, 왼쪽·오른쪽 줄은 y. walls와 같은 mm 좌표")
    values: list[float] = Field(description="눈금 사이에 적힌 숫자(mm) 차례대로. ticks보다 하나 적다")


Knot = tuple[float, float]  # (읽은 자리, 숫자로 계산한 자리)


def _ok(c: DimChain) -> bool:
    return len(c.values) >= 1 and len(c.ticks) == len(c.values) + 1 and all(v > 0 for v in c.values)


def _mm(v: float) -> str:
    return f"{round(v):,} mm"


def axis_knots(chains: list[DimChain]) -> tuple[list[Knot], list[str]]:
    """한 축(가로 또는 세로)의 치수선들을 (읽은 자리, 숫자 자리) 쌍으로 바꾼다. 긴 줄부터 기준으로 삼는다."""
    warn: list[str] = []
    knots: list[Knot] = []
    ends: set[int] = set()  # knots 안에서 줄 끝 눈금인 것의 번호
    for c in sorted((c for c in chains if _ok(c)), key=lambda c: -sum(c.values)):
        rel = [0.0]
        for v in c.values:
            rel.append(rel[-1] + v)
        span, last = rel[-1], len(rel) - 1
        reach = max(MATCH_MM, span * MATCH_RATIO)
        # 이미 정한 눈금과 읽은 자리가 가장 가까운 눈금 하나로 이 줄의 자리를 정한다. 처음 줄은 0에서 시작
        best = min(((abs(c.ticks[j] - r), t - rel[j]) for j in range(len(rel)) for r, t in knots
                    if abs(c.ticks[j] - r) <= reach), default=None)
        offset = best[1] if best else (c.ticks[0] - knots[0][0] + knots[0][1] if knots else 0.0)
        for j, r in enumerate(c.ticks):
            t = offset + rel[j]
            if any(abs(t - kt) <= SAME_MM for _, kt in knots):
                continue
            is_end = j in (0, last)
            twin = [i for i in ends if abs(knots[i][0] - r) <= reach] if is_end else []
            if twin:
                # 같은 끝 보조선인데 숫자가 다르다: 먼저 정한(더 긴) 줄을 지킨다
                kt = knots[twin[0]][1]
                if abs(t - kt) <= span * MAX_GAP_RATIO:
                    whole = abs(kt - (offset if j == last else offset + span))
                    warn.append(f"도면 치수가 서로 맞지 않아요: 전체는 {_mm(whole)}인데 나눠 적은 치수를 더하면 "
                                f"{_mm(span)}이에요. 전체 치수에 맞췄어요")
                continue
            if is_end:
                ends.add(len(knots))
            knots.append((r, t))
    return sorted(knots, key=lambda k: k[1]), warn


def _monotone(knots: list[Knot]) -> list[Knot]:
    """읽은 자리 순서와 숫자 자리 순서가 엇갈리는 쌍은 늘이기에 쓰지 않는다 (먼저 들어온 것을 지킨다)."""
    out: list[Knot] = []
    for r, t in knots:
        if all((r - a) * (t - b) > 0 for a, b in out):
            out.append((r, t))
    return sorted(out)


def fit_axis(knots: list[Knot], snap: bool = True) -> Callable[[float], float]:
    """읽은 좌표 → 치수에 맞춘 좌표. 눈금 사이는 비율대로, 바깥은 가장 가까운 구간의 비율로."""
    pts = _monotone(knots)
    reads = [r for r, _ in pts]
    targets = sorted(t for _, t in knots)

    def f(v: float) -> float:
        if not pts:
            out = v
        elif len(pts) == 1:
            out = v + pts[0][1] - pts[0][0]
        else:
            i = min(max(bisect.bisect_left(reads, v), 1), len(pts) - 1)
            (r0, t0), (r1, t1) = pts[i - 1], pts[i]
            out = t0 + (v - r0) * (t1 - t0) / (r1 - r0)
        if snap and targets:
            near = min(targets, key=lambda t: abs(t - out))
            if abs(near - out) <= SNAP_MM:
                return near
        return out

    return f


def plan_knots(dims: list[DimChain]) -> tuple[list[Knot], list[Knot], list[str]]:
    """가로(x)·세로(y) 축의 쌍과 치수가 서로 안 맞는 곳 안내."""
    kx, wx = axis_knots([c for c in dims if c.side in X_SIDES])
    ky, wy = axis_knots([c for c in dims if c.side in Y_SIDES])
    return kx, ky, wx + wy
