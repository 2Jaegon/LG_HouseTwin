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
