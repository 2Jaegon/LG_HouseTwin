"""기준 벽: 줄자로 잰 벽 길이로 집 전체 배율을 구한다. 순수 계산.

폰 라이다는 집 전체를 같은 비율로 크게·작게 잡는 일이 많다. 벽 하나를 재면 잰 길이 ÷ 스캔 길이를
집 전체 배율로 쓴다(스캔 1 m → 실제 1.7 m면 1.7배). 여러 벽을 재면 길이로 무게를 둔 평균.
다른 벽은 모두 같은 오차율로 고친다 (집을 통째로 늘리고 줄여서 닫힌 모양·각도·평행이 그대로).
잰 벽이 여럿이면 평균 배율로는 각 벽이 잰 값과 조금씩 다르다. fit_taped가 그 벽 끝에 닿은 벽을 옮겨 딱 맞춘다.
규칙은 docs/specs/fit-rules.md '기준 벽'과 같아야 한다.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field


MEASURED_BY = ("technician", "customer")
ESTIMATED_BY = "reference"


@dataclass
class Estimate:
    scale: float = 1.0
    lengths: dict[str, float] = field(default_factory=dict)  # 바로잡은 벽 {wall_id: 길이 m}. 잰 벽·도면 벽은 없다
    used: list[str] = field(default_factory=list)            # 배율에 쓴 잰 벽
    skipped: list[str] = field(default_factory=list)         # 스캔과 너무 달라 그 벽만 고친 벽


def is_measured(wall) -> bool:
    m = wall.measured
    return m is not None and m.length_m is not None and m.by in MEASURED_BY


CONFIRM_RATIO = 0.30   # 스캔과 이만큼 넘게 다르면 벽을 제대로 골랐는지 한 번 묻는다
REFUSE_RATIO = 3.0     # 세 배 넘게(또는 1/3 아래로) 다르면 받지 않는다
OUTLIER_RATIO = 0.05   # 잰 벽이 둘 이상일 때 배율 가운데값에서 이만큼 넘게 벗어난 벽은 그 벽만 고친다
SAME_RATIO = 0.0005    # 1 m에 0.5 mm보다 작게 다르면 배율 1로 본다


def needs_confirm(scan_m: float, measured_m: float) -> bool:
    return round(abs(measured_m / scan_m - 1), 6) > CONFIRM_RATIO


def refused(scan_m: float, measured_m: float) -> bool:
    r = measured_m / scan_m
    return r > REFUSE_RATIO or r < 1 / REFUSE_RATIO


def _refs(measured):
    """배율 가운데값에서 크게 벗어난 벽은 뺀다 (그 벽만 스캔이 잘못 잡았다)"""
    if len(measured) < 2:
        return list(measured)
    ratios = sorted(w.measured.length_m / w.scanned.length_m for w in measured)
    mid = ratios[(len(ratios) - 1) // 2]
    return [w for w in measured if abs(w.measured.length_m / w.scanned.length_m - mid) <= OUTLIER_RATIO * mid]


def estimate(walls, plan: bool = False) -> Estimate:
    """plan은 예전 호출과 맞추려고 받는다: 도면 집도 같은 비율을 쓴다"""
    out = Estimate()
    measured = [w for w in walls if is_measured(w)]
    refs = _refs(measured)
    out.used = [w.wall_id for w in refs]
    out.skipped = [w.wall_id for w in measured if w.wall_id not in out.used]
    if not refs:
        return out
    out.scale = round(sum(w.measured.length_m for w in refs) / sum(w.scanned.length_m for w in refs), 5)
    if abs(out.scale - 1) < SAME_RATIO:  # 줄자로도 못 가르는 차이: 스캔이 맞은 것
        out.scale = 1.0
    for w in walls:
        m = w.measured
        if m is not None and m.length_m is not None and m.by != ESTIMATED_BY:
            continue  # 잰 벽, 도면으로 맞춘 벽은 그대로
        # 맞은편 벽도 잰 값을 베끼지 않는다: 3D는 배율대로 늘리니 글자도 같은 배율이어야 어긋나지 않는다
        out.lengths[w.wall_id] = round(w.scanned.length_m * out.scale, 3)
    return out


FIT_MAX_M, FIT_MAX_RATIO = 0.3, 0.15  # 배율로 늘린 길이와 이보다 크게 다르면 끝 벽을 옮겨 맞추지 않는다


def taped_gaps(walls) -> dict[str, float]:
    """잰 벽이 둘 이상이면 잰 벽마다 평균 배율로 늘린 길이와 남은 차이 {wall_id: 잰 값 − 스캔 × 배율 (m)}.
    잰 벽이 하나면 배율이 곧 그 벽 비율이라 남은 차이가 없다."""
    taped = [w for w in walls if is_measured(w)]
    if len(taped) < 2:
        return {}
    k = estimate(walls).scale
    return {w.wall_id: w.measured.length_m - w.scanned.length_m * k for w in taped}


def fit_taped(room, need: dict[str, float], keep=()):
    """need {wall_id: 늘이거나 줄일 3D 길이 m}만큼, 그 벽 끝에 닿은 벽을 벽 방향으로 옮겨 맞춘다.

    옮긴 벽에 닿은 벽 끝은 제 줄을 따라 늘거나 줄어서(recommender.site._move) 모서리가 붙어 있고 각도·평행·두께가 그대로다.
    keep(다른 잰 벽) 길이까지 바뀌는 옮기기는 하지 않는다: 네모 방 맞은편 두 벽을 다르게 잰 것처럼 닫힌 모양으로
    맞출 수 없는 값은 그대로 둔다. 스캔 값·길이 글자는 건드리지 않는다 (서비스가 grow로 고친다).
    → (새 Room, 실제로 바꾼 {wall_id: m}, 이번에 늘거나 준 모든 벽 길이 {wall_id: m})"""
    from worker.tidy import tidy_openings

    from .site import SiteError, _move, _seg_dist, _t, _unit

    walls = {w.wall_id: w for w in room.walls}
    openings = list(room.openings)
    glen = lambda ws, wid: math.dist(ws[wid].start, ws[wid].end)  # noqa: E731
    keep = set(keep)
    done: dict[str, float] = {}
    for wid, d in need.items():
        if wid not in walls or abs(d) < 1e-4 or abs(d) > max(FIT_MAX_M, FIT_MAX_RATIO * glen(walls, wid)):
            continue
        u, _ = _unit(walls[wid])
        for end, sign in (("end", 1.0), ("start", -1.0)):
            p = getattr(walls[wid], end)
            nbr = next((x for x in walls.values() if x.wall_id != wid
                        and _seg_dist(p, x.start, x.end) <= _t(x) / 2 + 0.05
                        and abs(_unit(x)[0][0] * u[0] + _unit(x)[0][1] * u[1]) < 0.5), None)
            if nbr is None:
                continue
            trial = dict(walls), list(openings)
            try:
                _move(trial[0], trial[1], nbr.wall_id, (u[0] * d * sign, u[1] * d * sign))
            except SiteError:
                continue
            if abs(glen(trial[0], wid) - glen(walls, wid) - d) > 1e-4:
                continue  # 옮긴 벽이 이 벽 끝을 제대로 밀지 못했다
            if any(abs(glen(trial[0], t) - glen(walls, t)) > 1e-6 for t in keep - {wid} if t in walls):
                continue
            walls, openings = trial
            done[wid] = d
            break
    grow = {w.wall_id: glen(walls, w.wall_id) - math.dist(w.start, w.end) for w in room.walls}
    out = [walls[w.wall_id].model_copy(update={"scanned": w.scanned, "measured": w.measured}) for w in room.walls]
    return (tidy_openings(room.model_copy(update={"walls": out, "openings": openings})), done,
            {k: v for k, v in grow.items() if abs(v) > 1e-7})
