"""Continuous wall faces, independent of the scan/floorplan segment identifiers.

Only touching/overlapping segments on the same straight line and with matching
height/thickness join. The original walls remain the collision geometry.
Keep tolerances and ordering in sync with apps/web/js/wallspan.js.
"""
from __future__ import annotations

import math

LINE_M = 0.025
JOIN_M = 0.03
ANGLE_SIN = math.sin(math.radians(1))


def wall_chains(walls: list[dict]) -> list[dict]:
    remaining = list(walls)
    out = []
    while remaining:
        root = remaining.pop(0)
        a, b = root["start"], root["end"]
        length = math.dist(a, b)
        u = ((b[0] - a[0]) / length, (b[1] - a[1]) / length) if length else (1, 0)
        lo, hi = 0.0, length
        members = [root]

        def along(p):
            return (p[0] - a[0]) * u[0] + (p[1] - a[1]) * u[1]

        def same_line(w):
            c, d = w["start"], w["end"]
            size = math.dist(c, d)
            if not length or not size:
                return False
            cross = abs(u[0] * (d[1] - c[1]) - u[1] * (d[0] - c[0])) / size
            distance = max(abs(u[0] * (p[1] - a[1]) - u[1] * (p[0] - a[0])) for p in (c, d))
            height = lambda x: (x.get("measured") or {}).get("height_m") or (x.get("scanned") or {}).get("height_m", 0)
            return (cross <= ANGLE_SIN and distance <= LINE_M
                    and abs((w.get("thickness_m") or .1) - (root.get("thickness_m") or .1)) <= .02
                    and abs(height(w) - height(root)) <= .05)

        changed = True
        while changed:
            changed = False
            for w in remaining[:]:
                if not same_line(w):
                    continue
                x, y = sorted((along(w["start"]), along(w["end"])))
                if x > hi + JOIN_M or y < lo - JOIN_M:
                    continue
                lo, hi = min(lo, x), max(hi, y)
                members.append(w)
                remaining.remove(w)
                changed = True
        ids = {w["wall_id"] for w in members}
        out.append({"wall_id": root["wall_id"], "wall_ids": [w["wall_id"] for w in walls if w["wall_id"] in ids],
                    "start": [a[0] + lo * u[0], a[1] + lo * u[1]],
                    "end": [a[0] + hi * u[0], a[1] + hi * u[1]]})
    return out


# 벽면을 나누는 벽: 벽면에서 이만큼 안에 닿고, 이만큼 넘게 뻗어 나온 벽. 양 끝 이만큼 안은 모서리 벽 (service_cabagent._cab_segment와 같은 값)
FACE_TOUCH_M = 0.15
FACE_REACH_M = 0.3
FACE_END_M = 0.15


def face_span(span: dict, walls: list[dict], toward) -> dict:
    """span 가운데 누른 쪽 점(toward)이 든 벽면. 그 쪽으로 뻗어 나온 다른 벽(주방·발코니 사이 벽 등)이 벽면을 나눈다.
    뒤쪽(반대편 방)에만 붙은 벽은 나누지 않는다. toward가 없거나 나누는 벽이 없으면 span 그대로"""
    a, b = span["start"], span["end"]
    length = math.dist(a, b)
    if toward is None or length < 1e-9:
        return span
    u = ((b[0] - a[0]) / length, (b[1] - a[1]) / length)
    along = lambda p: (p[0] - a[0]) * u[0] + (p[1] - a[1]) * u[1]
    off = lambda p: u[0] * (p[1] - a[1]) - u[1] * (p[0] - a[0])
    side = 1 if off(toward) > 0 else -1 if off(toward) < 0 else 0
    if not side:
        return span
    ids = set(span["wall_ids"])
    half = max((w.get("thickness_m") or .1) for w in walls if w["wall_id"] in ids) / 2
    touch, reach = half + FACE_TOUCH_M, half + FACE_REACH_M
    cuts = []
    for w in walls:
        if w["wall_id"] in ids:
            continue
        (s0, d0), (s1, d1) = [(along(q), side * off(q)) for q in (w["start"], w["end"])]
        if min(d0, d1) > touch or max(d0, d1) < reach:  # 이 벽면에 닿아 누른 쪽으로 뻗은 벽만
            continue
        if abs(d1 - d0) > 1e-6:  # 벽면 앞 띠(0 ~ reach) 안에서 차지하는 자리
            ss = [s0 + (s1 - s0) * (min(max(d, min(d0, d1)), max(d0, d1)) - d0) / (d1 - d0) for d in (0.0, reach)]
        else:
            ss = [s0, s1]
        h = (w.get("thickness_m") or .1) / 2
        lo, hi = min(ss) - h, max(ss) + h
        if hi > FACE_END_M and lo < length - FACE_END_M:
            cuts.append((lo, hi))
    if not cuts:
        return span
    sc = min(max(along(toward), 0.0), length)
    for lo, hi in cuts:  # 나누는 벽 두께 안을 눌렀으면 가까운 쪽
        if lo < sc < hi:
            sc = lo - 1e-6 if sc - lo < hi - sc else hi + 1e-6
    # 끝은 나누는 벽 가운데 선: 모서리 벽과 같게 그 벽 두께 반은 _wall_info의 inset이 뺀다
    lo = max(((x + y) / 2 for x, y in cuts if y <= sc), default=0.0)
    hi = min(((x + y) / 2 for x, y in cuts if x >= sc), default=length)
    by_id = {w["wall_id"]: w for w in walls}
    members = [i for i in span["wall_ids"]
               if min(max(along(by_id[i]["start"]), along(by_id[i]["end"])), hi)
               - max(min(along(by_id[i]["start"]), along(by_id[i]["end"])), lo) > 0.01]
    if not members or hi - lo < 0.01:
        return span
    return {"wall_id": members[0], "wall_ids": members,
            "start": [a[0] + lo * u[0], a[1] + lo * u[1]], "end": [a[0] + hi * u[0], a[1] + hi * u[1]]}


def span_openings(span: dict, walls: list[dict], openings: list[dict]) -> list[dict]:
    """Project member openings onto the full span without moving their world positions."""
    by_id = {w["wall_id"]: w for w in walls}
    a, b = span["start"], span["end"]
    length = math.dist(a, b) or 1e-9
    u = ((b[0] - a[0]) / length, (b[1] - a[1]) / length)
    result = []
    for op in openings:
        if op.get("wall_id") not in span["wall_ids"]:
            continue
        w = by_id[op["wall_id"]]
        size = math.dist(w["start"], w["end"]) or 1e-9
        v = tuple((w["end"][i] - w["start"][i]) / size for i in (0, 1))
        origin = sum((w["start"][i] - a[i]) * u[i] for i in (0, 1))
        direction = sum(v[i] * u[i] for i in (0, 1))
        x, y = sorted(origin + direction * t for t in (op["offset_m"], op["offset_m"] + op["width_m"]))
        item = {**op, "wall_id": span["wall_id"], "offset_m": x, "width_m": y - x}
        if direction < 0:
            if item.get("hinge") in ("start", "end"):
                item["hinge"] = "end" if item["hinge"] == "start" else "start"
            if item.get("swing") in ("left", "right"):
                item["swing"] = "right" if item["swing"] == "left" else "left"
        result.append(item)
    return result
