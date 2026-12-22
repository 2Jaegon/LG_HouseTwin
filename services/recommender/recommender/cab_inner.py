"""맞춤장 안쪽 칸 나누기 (docs/specs/builtin-kitchen.md '안쪽 칸'). 웹 apps/web/js/cabinner.js와 같은 계산이다.

장 하나에 나눌 수 있는 자리(region)가 있고, 자리는 먼저 큰 칸(line)으로, 큰 칸은 다시 작은 칸(cell)으로 나눈다.
- 선반 자리(shelf): line = 세로판으로 나눈 세로 줄 (왼쪽부터, mm = 너비), cell = 선반으로 나눈 칸 (위부터, mm = 높이)
- 서랍 자리(drawer): line = 서랍 단 (위부터, mm = 앞판 높이), cell = 그 단을 좌우로 나눈 서랍 (왼쪽부터, mm = 너비)
mm가 None이면 남는 치수를 똑같이 나눠 갖는다. d는 칸 깊이(앞에서부터), None이면 끝까지.
직접 넣은 값(parts.inner)은 그대로 저장하고 그릴 때 장 크기에 맞춘다. 장 바깥 크기는 여기서 바꾸지 않는다.
"""
from __future__ import annotations

import math

PANEL, DOOR, GAP, OVERHANG, BACK = 18, 18, 2, 20, 9
MIN_MM = 50                 # 손으로 정하는 칸의 가장 작은 치수
MAX_LINES, MAX_CELLS = 6, 9  # 선반 자리: 세로 줄 6, 한 줄에 칸 9 (선반 8). 서랍은 단 6, 한 단에 6
RAILS = frozenset({"hanger", "hanger2", "rail", "rail2"})
HAT_MM, ROD_DROP, ROD = 300, 51, 24  # 모자 선반 가운데 높이(천판 아래), 칸 윗면에서 옷봉까지, 옷봉 지름 (시안 값)
ROD_MIN, ROD2_MIN = 600, 1000  # 직접 나눈 옷장: 이보다 높은 칸에만 옷봉 하나·둘
BOWL_DEEP = 200
NONE = frozenset({"dishwasher", "hood_cab", "counter", "filler", "end_panel"})  # 가전 자리이거나 속이 없다
KEYS = frozenset({"main", "drawers", "niche", "low", "up", "l", "r", "m", "u", "front", "back"})
# 선반·서랍 개수만 새로 받으면 직접 나눈 칸은 버린다
COUNT_KEYS = {"shelves": ("main", "l", "r"), "drawers": ("drawers", "low", "front", "back"), "niche_dividers": ("niche",)}


def _even(n):
    return [{"mm": None} for _ in range(int(n))]


def _shelf(box, n=0, pre=""):
    return {"type": "shelf", "box": box, "pre": pre, "lines": [{"mm": None, "cells": _even(n + 1)}]}


def _drawer(box, zf, n, pre="", cols=1, two=.4, dir=1, by_col=False):
    """맨 위 서랍은 낮게 (두 단이면 40%, 셋부터 24%)."""
    h = box[4] - box[1]
    first = h * (.24 if n >= 3 else two) if n > 1 else None
    return {"type": "drawer", "box": box, "pre": pre, "zf": zf, "dir": dir, "by_col": by_col,
            "lines": [{"mm": first if i == 0 else None, "cells": _even(cols)} for i in range(int(n))]}


def regions(cab: dict) -> dict[str, dict]:
    """그 장에서 나눌 수 있는 자리들 (장 좌표 mm). 가전이 들어가는 칸·후드장·마감판에는 없다."""
    kind, p, o = cab["kind"], cab.get("parts") or {}, cab["outer_mm"]
    w, h, d = o["w"], o["h"], o["d"]
    zb, back = -d / 2, p.get("back", 0)
    xl = -w / 2 + sum(p.get(k, 0) for k in ("filler_l", "end_l", "side_l"))
    xr = w / 2 - sum(p.get(k, 0) for k in ("filler_r", "end_r", "side_r"))
    fx0, fx1 = -w / 2 + p.get("filler_l", 0) + p.get("end_l", 0) + 1, w / 2 - p.get("filler_r", 0) - p.get("end_r", 0) - 1
    if kind in NONE:
        return {}
    if kind in ("fridge", "appliance_tall", "furniture"):
        uh = p.get("upper_h", 0)
        return {"up": _shelf([xl, h - uh + PANEL, zb + BACK, xr, h - PANEL, d / 2 - DOOR - 4], 0, "upper_")} if uh > 2 * PANEL else {}
    counter = kind in ("base", "cooktop_base", "corner", "sink", "drawer", "island_storage")
    top = h - (p.get("counter", 0) if counter else 0)
    if kind == "island_storage":
        st, oh, dr = p.get("storage") or "front", p.get("overhang", 0), p.get("drawers") or 3
        zf0 = zb + (oh if st == "front" else OVERHANG)
        zf1 = d / 2 - (oh if st == "back" else OVERHANG)
        x0, x1 = -w / 2 + (20 if p.get("attach_wall") else 0), w / 2
        cols = max(1, math.floor((x1 - x0) / 600 + .5))
        box = [x0 + PANEL + 1, p.get("toe_kick", 0) + GAP, zf0 + DOOR, x1 - PANEL - 1, top - GAP, zf1 - DOOR]
        out, fb, bb = {}, list(box), list(box)
        if st == "both":  # 앞뒤 서랍이 속에서 부딪히지 않게 가운데에서 나눈다
            fb[2] = bb[5] = (box[2] + box[5]) / 2
        if st != "back":
            out["front"] = _drawer(fb, zf1, dr, "f", cols, by_col=True)
        if st != "front":
            out["back"] = _drawer(bb, zf0, dr, "b", cols, dir=-1, by_col=True)
        return out
    if kind == "tvwall":
        sw, mh, uh, n = p.get("side_w", 0), p.get("media_h", 0), p.get("upper_h", 0), p.get("shelves", 0)
        cx0, cx1, z0, z1 = -w / 2 + sw, w / 2 - sw, zb + back, d / 2 - DOOR - 4
        out = {}
        if sw >= 2 * PANEL + 10:
            out["l"] = _shelf([-w / 2 + PANEL, PANEL, z0, cx0 - PANEL, h - PANEL, z1], n, "l_")
        if uh > 2 * PANEL:
            out["u"] = _shelf([cx0 + PANEL, h - uh + PANEL, z0, cx1 - PANEL, h - PANEL, z1], 0, "u_")
        if mh > 2 * GAP:
            out["m"] = _drawer([cx0 + 1, GAP, z0, cx1 - 1, mh - GAP, d / 2 - DOOR], d / 2, 1, "m_")
        if sw >= 2 * PANEL + 10:
            out["r"] = _shelf([cx1 + PANEL, PANEL, z0, w / 2 - PANEL, h - PANEL, z1], n, "r_")
        return out
    tk = 0 if kind in ("wall", "glass_wall", "low_wall") else p.get("toe_kick", 0)
    zf, n, dr = d / 2 - (OVERHANG if counter else 0), p.get("shelves", 0), p.get("drawers", 0)
    y0, y1, z0, z1 = tk + PANEL, top - (0 if counter else PANEL), zb + back, zf - DOOR - 4
    fronts = [fx0, tk + GAP, z0, fx1, top - GAP, zf - DOOR]
    if kind == "corner":  # 이 벽 쪽 칸만. 꺾인 쪽 속은 문이 닿지 않는 자리라 나누지 않는다
        a, b = -w / 2 + PANEL, w / 2 - d - PANEL
        return {"main": _shelf([-b, y0, z0, -a, y1, z1] if p.get("corner") == "l" else [a, y0, z0, b, y1, z1], n, "a_")}
    if kind == "sink":
        return {"main": _shelf([xl, y0, z0, xr, h - BOWL_DEEP if p.get("bowl") else y1, z1])}
    if kind == "drawer":
        return {"drawers": _drawer(fronts, zf, dr or 3, two=.24)}  # 예전 서랍장은 두 단도 24%
    if kind == "cooktop_base":
        return {"drawers": _drawer(fronts, zf, dr or 2)}
    style = "door" if kind in ("glass_tall", "glass_wall", "pantry") else p.get("style") or ("drawer" if kind == "low_wall" else "door")
    if style == "drawer":
        return {"drawers": _drawer(fronts, zf, dr or 3)}
    nh = p.get("niche_h", 0)
    if kind == "wall" and style == "niche" and nh > 0 and top - nh - 54 >= 120:
        niche = _shelf([xl, PANEL, z0, xr, PANEL + nh, zf - DOOR], 0, "niche_")
        niche["lines"] = [{"mm": None, "cells": _even(1)} for _ in range(int(p.get("niche_dividers", 0)) + 1)]
        return {"main": _shelf([xl, nh + 2 * PANEL, z0, xr, y1, z1], n, "upper_"), "niche": niche}
    if kind == "oven_tall" or style == "homecafe":
        ny = max(tk + PANEL, p.get("niche_y", 0))
        nh = min(nh, top - PANEL - ny)
        out = {}
        if top - PANEL - (ny + nh + PANEL) > 60:
            out["up"] = _shelf([xl, ny + nh + PANEL, z0, xr, y1, z1], 1, "up_")
        if kind == "oven_tall":
            out["low"] = _drawer([fx0, tk + GAP, z0, fx1, ny - PANEL - GAP, zf - DOOR], zf, dr or 2, "low_")
        else:
            out["niche"] = _shelf([xl, ny, z0, xr, ny + nh, z1], 0, "niche_")
            out["low"] = _shelf([xl, y0, z0, xr, ny - PANEL, z1], 1, "low_")
        return {k: r for k, r in out.items() if r["box"][4] - r["box"][1] > 0}
    r = _shelf([xl, y0, z0, xr, y1, z1], n)
    if kind == "tall" and style in RAILS:
        r["rods"] = 2 if style in ("hanger2", "rail2") else 1
        r["lines"] = [{"mm": None, "cells": [{"mm": HAT_MM - PANEL / 2}, {"mm": None}] if n > 0 else _even(1)}]
    return {"main": r}


def split(total: float, sizes: list, gap: float) -> list[float]:
    """칸 치수 풀기: 정한 값은 그대로, 나머지는 똑같이. 안 들어가면 정한 값들을 같은 비율로 줄이고, 모두 정했으면 꽉 차게 맞춘다."""
    avail = max(0.0, total - gap * (len(sizes) - 1))
    fixed, autos = sum(s for s in sizes if s is not None), sum(s is None for s in sizes)
    floor = min(MIN_MM, avail / len(sizes))
    if not autos or fixed > avail - floor * autos:
        k, rest = (avail - floor * autos) / fixed if fixed else 0, floor
    else:
        k, rest = 1, (avail - fixed) / autos
    return [rest if s is None else s * k for s in sizes]


def lines_of(cab: dict, key: str, region: dict) -> list[dict]:
    """직접 나눈 칸, 없으면 장 종류의 기본 칸."""
    return ((cab.get("parts") or {}).get("inner") or {}).get(key) or region["lines"]


def cells(region: dict, lines: list[dict]) -> list[dict]:
    """칸마다 {line, cell, x0, y0, x1, y1, w, h, d}. 선반 자리는 세로 줄마다 위에서 아래로, 서랍은 단마다 왼쪽에서 오른쪽으로."""
    x0, y0, z0, x1, y1, z1 = region["box"]
    shelf, full, out = region["type"] == "shelf", z1 - z0, []
    gap = PANEL if shelf else 0
    at = x0 if shelf else y1
    for i, (ln, big) in enumerate(zip(lines, split(x1 - x0 if shelf else y1 - y0, [q.get("mm") for q in lines], gap))):
        pos = y1 if shelf else x0
        for j, (c, small) in enumerate(zip(ln["cells"], split(y1 - y0 if shelf else x1 - x0, [q.get("mm") for q in ln["cells"]], gap))):
            box = (at, pos - small, at + big, pos) if shelf else (pos, at - big, pos + small, at)
            depth = c.get("d")
            out.append({"line": i, "cell": j, "x0": box[0], "y0": box[1], "x1": box[2], "y1": box[3], "w": box[2] - box[0], "h": box[3] - box[1],
                        "d": depth if depth is not None and depth < full - BACK else full})
            pos += -(small + gap) if shelf else small + gap
        at += big + gap if shelf else -big
    return out


def boards(cab: dict, key: str, region: dict | None = None) -> list[dict]:
    """선반 자리에 넣을 판: 세로판 → 선반(줄마다 아래부터) → 얕은 칸 뒤판 → 옷봉. 서랍 앞판은 drawer_fronts."""
    region = region or regions(cab)[key]
    if region["type"] != "shelf":
        return []
    lines, pre, (_, by0, z0, _, by1, z1) = lines_of(cab, key, region), region["pre"], region["box"]
    got = cells(region, lines)
    out, n = [], 0
    for i in range(1, len(lines)):
        x = next(c for c in got if c["line"] == i)["x0"]
        out.append({"name": f"{pre}divider{i}", "role": "body", "box": [x - PANEL, by0, z0, x, by1, z1]})
    for i in range(len(lines)):
        for c in reversed([c for c in got if c["line"] == i][:-1]):
            n += 1
            out.append({"name": f"{pre}shelf{n}", "role": "shelf", "box": [c["x0"], c["y0"] - PANEL, z0, c["x1"], c["y0"], z1]})
    for c in got:
        if c["d"] < z1 - z0:
            out.append({"name": f"{pre}cellback{c['line'] + 1}_{c['cell'] + 1}", "role": "body",
                        "box": [c["x0"], c["y0"], z1 - c["d"] - BACK, c["x1"], c["y1"], z1 - c["d"]]})
    rods, own, k = region.get("rods", 0), lines is not region["lines"], 0
    for c in got if rods else ():
        if own and c["h"] < ROD_MIN or not own and c["cell"] < len(lines[c["line"]]["cells"]) - 1:
            continue
        zc = (z1 - c["d"] + z1) / 2
        for y in [c["y1"] - ROD_DROP] + ([c["y0"] + c["h"] / 2 - ROD_DROP] if rods == 2 and (not own or c["h"] >= ROD2_MIN) else []):
            k += 1
            out.append({"name": f"{pre}rod{k}", "role": "rod", "box": [c["x0"], y - ROD / 2, zc - ROD / 2, c["x1"], y + ROD / 2, zc + ROD / 2]})
    return out


def drawer_fronts(cab: dict, key: str, region: dict | None = None) -> list[dict]:
    """서랍 자리의 앞판들 {name, box, h, d}. 뒤쪽 수납은 뒤에서 본 왼쪽부터라 좌우를 뒤집는다."""
    region = region or regions(cab)[key]
    lines, zf, pre, m = lines_of(cab, key, region), region["zf"], region["pre"], region["box"][0] + region["box"][3]
    za, zb = (zf - DOOR, zf) if region["dir"] > 0 else (zf, zf + DOOR)
    out = []
    for c in cells(region, lines):
        n = len(lines[c["line"]]["cells"])
        a, b = c["x0"] + (GAP / 2 if c["cell"] else 0), c["x1"] - (GAP / 2 if c["cell"] < n - 1 else 0)
        name = f"{pre}{c['cell'] + 1}_drawer{c['line'] + 1}" if region["by_col"] else f"{pre}drawer{c['line'] + 1}" + (f"_{c['cell'] + 1}" if n > 1 else "")
        out.append({"name": name, "h": c["h"], "d": c["d"],
                    "box": [a if region["dir"] > 0 else m - b, c["y0"] + GAP / 2, za, b if region["dir"] > 0 else m - a, c["y1"] - GAP / 2, zb]})
    return out


# ---- 저장 전 검사 ----
def _mm(v, what):
    if v is None:
        return None
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise ValueError(f"{what}는 숫자여야 해요")
    if not MIN_MM <= v <= 4000:
        raise ValueError(f"{what}는 {MIN_MM} mm부터 넣을 수 있어요")
    return int(v) if float(v).is_integer() else round(v, 1)


def clean(inner) -> dict:
    """parts.inner 모양 검사. 비어 있으면 {} (기본 칸으로)."""
    if not isinstance(inner, dict) or any(k not in KEYS for k in inner):
        raise ValueError("안쪽 칸 자리를 알 수 없어요")
    out = {}
    for key, lines in inner.items():
        if not isinstance(lines, list) or not 1 <= len(lines) <= MAX_LINES:
            raise ValueError(f"안쪽은 1~{MAX_LINES}줄로 나눌 수 있어요")
        out[key] = []
        for ln in lines:
            cs = ln.get("cells") if isinstance(ln, dict) else None
            if not isinstance(cs, list) or not 1 <= len(cs) <= MAX_CELLS or set(ln) - {"mm", "cells"}:
                raise ValueError(f"한 줄은 1~{MAX_CELLS}칸으로 나눌 수 있어요")
            if any(not isinstance(c, dict) or set(c) - {"mm", "d"} for c in cs):
                raise ValueError("칸에는 치수와 깊이만 넣을 수 있어요")
            out[key].append({"mm": _mm(ln.get("mm"), "칸 치수"),
                             "cells": [{"mm": _mm(c.get("mm"), "칸 치수"), **({"d": _mm(c["d"], "칸 깊이")} if c.get("d") is not None else {})} for c in cs]})
    return out


def merge_parts(cur: dict | None, new: dict) -> dict:
    """지금 부재에 새 값을 덮는다. 선반·서랍 개수만 새로 정하면 그 자리를 직접 나눈 칸은 푼다."""
    out = {**(cur or {}), **new}
    if out.get("inner") and "inner" not in new:
        drop = {r for k, rs in COUNT_KEYS.items() if k in new for r in rs}
        out["inner"] = {k: v for k, v in out["inner"].items() if k not in drop}
    return out


def check(cab: dict, keys) -> None:
    """방금 넣은 칸 치수가 장 안쪽에 그대로 들어가는지. 안 들어가면 ValueError."""
    for key, region in regions(cab).items():
        if key not in keys:
            continue
        lines, (x0, y0, z0, x1, y1, z1) = lines_of(cab, key, region), region["box"]
        shelf = region["type"] == "shelf"
        gap = PANEL if shelf else 0
        axes = [(("너비", x1 - x0) if shelf else ("높이", y1 - y0), [q.get("mm") for q in lines])]
        axes += [(("높이", y1 - y0) if shelf else ("너비", x1 - x0), [c.get("mm") for c in q["cells"]]) for q in lines]
        for (name, total), sizes in axes:
            got = split(total, sizes, gap)
            room = math.floor(total - gap * (len(sizes) - 1))
            if any(s is not None and abs(s - g) > .5 for s, g in zip(sizes, got)) or len(sizes) > 1 and min(got) < MIN_MM - .5:
                raise ValueError(f"칸 {name} 합이 안쪽 {room:,} mm와 맞지 않아요")
        for c in (c for q in lines for c in q["cells"]):
            if c.get("d") is not None and not c["d"] < z1 - z0 - BACK:
                raise ValueError(f"칸 깊이는 {math.floor(z1 - z0 - BACK)} mm보다 얕게 넣어 주세요")
