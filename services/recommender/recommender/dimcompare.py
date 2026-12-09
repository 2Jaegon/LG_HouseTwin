"""도면에 적힌 치수 숫자와 만든 집의 같은 구간 길이를 나란히 놓는다. 순수 계산.

도면 치수는 벽 가운데선 사이 거리다. 치수 줄마다 눈금 자리(앞에서부터 더한 값)를 놓고, 그 줄과 같은 쪽 절반에 있는
벽 가운데선과 가장 잘 겹치는 시작점을 찾은 뒤 눈금마다 벽 하나를 짝짓는다 (docs/plan-dims/bench와 같은 재는 법).
"""
from __future__ import annotations

import math

TOL_MM = 30        # 이 안이면 OK
MATCH_MM = 250     # 눈금에서 이보다 먼 벽은 그 눈금의 벽이 아니다 (계단·엘리베이터처럼 집에 없는 선을 다른 벽에 짝짓지 않게)
CONFLICT_MM = (10, 300)  # 마주 보는 두 치수줄이 같은 벽을 이만큼 다르게 적었으면 알린다
SAME_MM = 5        # 이 안의 벽 가운데선은 같은 줄
STRAIGHT = math.tan(math.radians(2))

SIDES = ("top", "bottom", "left", "right")
PAIRS = (("x", "top", "bottom"), ("y", "left", "right"))


def _turned(walls, rot_deg: float):
    """집 좌표 → 도면 방향 mm: [(wall_id, (x1, y1), (x2, y2))]"""
    r = math.radians(rot_deg)
    c, s = math.cos(r), math.sin(r)
    f = lambda p: (1000 * (c * p[0] - s * p[1]), 1000 * (s * p[0] + c * p[1]))  # noqa: E731
    return [(w.wall_id, f(w.start), f(w.end)) for w in walls]


def _lines(walls, side: str, whole: bool = False) -> list[tuple[float, str]]:
    """그 변의 치수가 가리킬 수 있는 벽 줄: [(가운데선 자리 mm, 그 줄에서 가장 긴 벽 id)], 자리 순.

    위·아래 줄은 세로벽의 x, 왼쪽·오른쪽 줄은 가로벽의 y. 그 변 쪽 절반에 닿는 벽만 (whole이면 모든 벽).
    """
    along = 1 if side in ("top", "bottom") else 0  # 벽이 뻗는 축
    across = 1 - along
    ends = [p for _, a, b in walls for p in (a, b)]
    if not ends:
        return []
    mid = (min(p[along] for p in ends) + max(p[along] for p in ends)) / 2
    low = side in ("top", "left")
    found = []
    for wid, a, b in walls:
        run = abs(b[along] - a[along])
        if run <= 0 or abs(b[across] - a[across]) > run * STRAIGHT:
            continue
        near = min(a[along], b[along]) if low else max(a[along], b[along])
        if whole or ((near < mid) if low else (near > mid)):
            found.append(((a[across] + b[across]) / 2, run, wid))
    out: list[list] = []
    for at, run, wid in sorted(found):
        if out and at - out[-1][0] <= SAME_MM:
            if run > out[-1][1]:
                out[-1][1:] = [run, wid]
        else:
            out.append([at, run, wid])
    return [(at, wid) for at, _, wid in out]


def _on_line(walls, axis: str, at: float) -> list[str]:
    """그 자리에 선 벽 전부 (위·왼쪽부터). axis x = 세로줄, y = 가로줄"""
    across = 0 if axis == "x" else 1
    along = 1 - across
    hit = [(min(a[along], b[along]), wid) for wid, a, b in walls
           if abs(b[across] - a[across]) <= abs(b[along] - a[along]) * STRAIGHT and abs((a[across] + b[across]) / 2 - at) <= SAME_MM]
    return [wid for _, wid in sorted(hit)]


def _match(lines: list[tuple[float, str]], every: list[tuple[float, str]], values: list[float]):
    """눈금마다 벽 줄을 짝짓는다: (시작점, [(자리 mm, 벽 id) 또는 None])"""
    rel = [0.0]
    for v in values:
        rel.append(rel[-1] + v)
    best = None
    for at, _ in lines:
        for r in rel:
            o = at - r
            errs = [min(abs(x - (o + q)) for x, _ in lines) for q in rel]
            key = (-sum(e <= TOL_MM for e in errs), sum(min(e, MATCH_MM) for e in errs))
            if best is None or key < best[0]:
                best = (key, o)
    if best is None:
        return 0.0, [None] * len(rel)
    origin = best[1]
    ticks = []
    for q in rel:
        hit = min(lines, key=lambda ln: abs(ln[0] - (origin + q)))
        if abs(hit[0] - (origin + q)) > MATCH_MM:  # 그 변 쪽에 벽이 없으면 반대편 벽 가운데 딱 맞는 것만
            hit = min(every, key=lambda ln: abs(ln[0] - (origin + q)))
            if abs(hit[0] - (origin + q)) > TOL_MM:
                hit = None
        ticks.append(hit)
    for i in range(1, len(ticks)):  # 이웃한 두 눈금이 한 벽을 가리키면 가까운 눈금만 갖는다
        if ticks[i] is not None and ticks[i] == ticks[i - 1]:
            drop = i if abs(ticks[i][0] - origin - rel[i]) > abs(ticks[i][0] - origin - rel[i - 1]) else i - 1
            ticks[drop] = None
    return origin, ticks


def compare(walls, dim_values: dict[str, list[list[float]]], rot_deg: float = 0.0) -> dict:
    """walls(집 좌표, m)와 변마다 읽은 치수 숫자(mm) → 구간마다 도면·집 길이와 차이.

    rot_deg: 도면 방향 = R(rot_deg)·집 좌표 (스캔 + 도면 집. 도면만 올린 집은 0)
    """
    turned = _turned(walls, rot_deg)
    rows: list[dict] = []
    ticks_by_side: dict[str, list[tuple]] = {s: [] for s in SIDES}  # (도면 방향 자리, 적힌 누적값, 짝, 시작 짝, 시작점)
    for side in SIDES:
        lines, every = _lines(turned, side), _lines(turned, side, whole=True)
        for ri, raw in enumerate(dim_values.get(side) or []):
            values = [float(v) for v in raw if v and v > 0]
            if not values:
                continue
            origin, ticks = _match(lines, every, values)
            start = ticks[0][0] if ticks[0] else origin
            total = 0.0
            for i, v in enumerate(values):
                a, b = ticks[i], ticks[i + 1]
                total += v
                built = round(b[0] - a[0]) if a and b else None
                diff = built - round(v) if built is not None else None
                rows.append({"side": side, "row": ri, "index": i, "total": len(values) == 1,
                             "drawing_mm": round(v), "built_mm": built, "diff_mm": diff,
                             "status": "no_wall" if diff is None else "ok" if abs(diff) <= TOL_MM else "check",
                             "from_wall": a[1] if a else None, "to_wall": b[1] if b else None,
                             "sum_mm": round(total), "sum_built_mm": round(b[0] - start) if b else None})
                if len(values) > 1 and i + 1 < len(values):  # 줄 안쪽 눈금만: 두 줄이 같은 벽을 다르게 적었나 볼 것
                    ticks_by_side[side].append((origin + total, round(total), b, ticks[0], start))
    conflicts, seen = [], set()
    for axis, first, second in PAIRS:
        for at_a, mm_a, hit_a, from_a, start_a in ticks_by_side[first]:
            for at_b, mm_b, hit_b, _, _ in ticks_by_side[second]:
                hit = hit_a or hit_b
                if not hit or (hit_a and hit_b and abs(hit_a[0] - hit_b[0]) > SAME_MM):
                    continue  # 두 숫자대로 벽이 따로 섰으면 서로 다른 벽이다
                if not CONFLICT_MM[0] < abs(at_a - at_b) <= CONFLICT_MM[1] or (axis, mm_a, mm_b) in seen:
                    continue
                seen.add((axis, mm_a, mm_b))
                conflicts.append({"axis": axis, "a": {"side": first, "mm": mm_a}, "b": {"side": second, "mm": mm_b},
                                  "built_mm": round(hit[0] - start_a), "from_wall": from_a[1] if from_a else None,
                                  "wall_id": hit[1], "line_walls": _on_line(turned, axis, hit[0])})
    ok = sum(r["status"] == "ok" for r in rows)
    return {"rows": rows, "conflicts": conflicts, "ok": ok, "check": len(rows) - ok, "tolerance_mm": TOL_MM}
