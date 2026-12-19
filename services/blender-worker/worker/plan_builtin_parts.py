"""Construction display for a plan-built-in envelope (m, Y up, front +Z).

Parts are visual fabrication intent, not certified installation clearance.
One room object owns every part; both the browser and Blender use this list.

부재 재질(material): white 문·겉판 · niche 안쪽 · gap 문 뒤·문 사이 그림자 · shade 테두리 안쪽 그늘 · metal 손잡이·틀·레일 · mirror · glass
모양: ribs = 세로 살 개수, round = 둥근 손잡이. 없으면 상자다.
"""
import math

FRAME = {"slim": .025, "shaker": .07}
PROJECT = {"bar_long": .03, "bar_short": .03, "knob": .028, "edge": .012}  # 손잡이가 문 앞으로 나오는 길이
RELIEF, RIB = .007, .025
STILE, LAYER, RAIL_TOP, RAIL_BOTTOM = .025, .034, .042, .01


def builtin_parts(size, door_count=2, design=None):
    w, h, d = map(float, size)
    if not all(math.isfinite(v) and v > .08 for v in (w, h, d)):
        return []
    design = design or {"door": "flat", "open": "hinged", "handle": "bar_long"}
    style, handle, sliding = design["door"], design["handle"], design["open"] == "sliding"
    count = max(1, min(64, int(door_count or math.ceil(w / .6))))
    t = min(.018, w / 8, d / 8)
    side = min(.04, w / 12)
    trim = min(.02, h / 20)
    toe = min(.07, h / 8)
    inner = w - 2 * side
    cell = inner / count
    gap = min(.005, cell / 10)
    out = min(PROJECT.get(handle, 0), d / 8)
    face = d / 2 - out  # 문 앞면. 손잡이까지 장 자리 안에 든다
    layer = min(LAYER, d / 8) if sliding else 0
    behind = face - layer - t - .003
    parts = []

    def part(key, x, y, z, material="white", **more):
        """x·y·z = (시작, 끝)"""
        lo, hi = zip(x, y, z)
        parts.append({"key": key, "size": [round(b - a, 6) for a, b in zip(lo, hi)],
                      "center": [round((a + b) / 2, 6) for a, b in zip(lo, hi)], "material": material, **more})

    # Side/top finish remains inside the recognized envelope, including low cabinets.
    part("side_finish_l", (-w/2, -w/2+side), (0, h), (-d/2, face))
    part("side_finish_r", (w/2-side, w/2), (0, h), (-d/2, face))
    part("top_finish", (-inner/2, inner/2), (h-trim, h), (-d/2, face))
    part("back", (-inner/2, inner/2), (0, h-trim), (-d/2, -d/2+.008), "niche")
    part("bottom", (-inner/2, inner/2), (toe-t, toe), (-d/2+.008, behind), "niche")
    part("plinth", (-inner/2, inner/2), (0, toe), (behind-.04, behind-.04+t))

    low, high = toe + gap, h - trim - gap
    if sliding:
        back = behind + .002
        part("rail_top", (-inner/2, inner/2), (h-trim-RAIL_TOP, h-trim), (back, face), "metal")
        part("rail_bottom", (-inner/2, inner/2), (toe, toe+RAIL_BOTTOM), (back, face), "metal")
        low, high = toe + RAIL_BOTTOM, h - trim - RAIL_TOP
    if style == "glass":
        n = max(2, math.ceil((h - toe) / .45))
        for i in range(1, n):
            y = toe + (h - trim - toe) * i / n
            part(f"shelf_{i}", (-inner/2, inner/2), (y-t/2, y+t/2), (-d/2+.008, behind-.02), "niche")
    else:
        part("gap", (-inner/2, inner/2), (toe, h-trim), (behind, behind+.002), "gap")

    def leaf(i, x0, x1, z):
        """문 한 짝. z = 이 문의 앞면"""
        y, body, f = (low, high), (z-t, z), min(FRAME.get(style, .02), (x1-x0)/5, (high-low)/5)
        relief = min(RELIEF, t / 2)
        if style == "flat":
            part(f"door_{i}", (x0, x1), y, body)
        elif style == "rib":
            part(f"door_{i}", (x0, x1), y, (z-t, z-relief))
            part(f"rib_{i}", (x0, x1), y, (z-relief, z), ribs=max(2, round((x1-x0)/RIB)))
        else:
            solid = style in FRAME  # 테두리 문은 판 위에 테두리가 얹히고, 거울·유리는 금속 틀 안에 판이 든다
            rim, zs = ("white", (z-relief, z)) if solid else ("metal", body)
            part(f"frame_{i}_l", (x0, x0+f), y, zs, rim)
            part(f"frame_{i}_r", (x1-f, x1), y, zs, rim)
            part(f"frame_{i}_b", (x0+f, x1-f), (low, low+f), zs, rim)
            part(f"frame_{i}_t", (x0+f, x1-f), (high-f, high), zs, rim)
            if solid:
                part(f"door_{i}", (x0, x1), y, (z-t, z-relief))
                s, deep, (a, b), (c, e) = f * .12, (z-relief, z-relief+.0006), (x0+f, x1-f), (low+f, high-f)
                part(f"shade_{i}_l", (a, a+s), (c, e), deep, "shade")
                part(f"shade_{i}_r", (b-s, b), (c, e), deep, "shade")
                part(f"shade_{i}_t", (a+s, b-s), (e-s, e), deep, "shade")
                part(f"shade_{i}_b", (a+s, b-s), (c, c+s), deep, "shade")
            else:
                part(f"door_{i}", (x0+f, x1-f), (low+f, high-f), (z-t*.7, z-t*.4), style)

    def pull(i, x0, x1, to_right):
        """문을 여는 쪽 가장자리의 손잡이"""
        edge, way = (x1, -1) if to_right else (x0, 1)
        tall = high - low
        mid = min(1.0, high - min(.25, tall * .3))

        def across(a, b):
            return tuple(sorted((edge + way*a, edge + way*b)))
        if handle == "edge":
            part(f"handle_{i}", across(0, .014), (low, high), (face, face+out), "metal")
        elif handle == "knob":
            part(f"handle_{i}", across(.03, .06), (mid-.015, mid+.015), (face, face+out), "metal", round=True)
        elif handle in ("bar_long", "bar_short"):
            long = min(.838, tall * .6) if handle == "bar_long" else min(.32, tall * .4)
            at = across(.036, .048)
            part(f"handle_{i}", at, (mid-long/2, mid+long/2), (face+out*.6, face+out), "metal")
            for end, y in (("a", mid-long/2+.03), ("b", mid+long/2-.04)):
                part(f"handle_{i}_{end}", at, (y, y+.01), (face, face+out*.6), "metal")

    if not sliding:
        for n in range(count + 1):  # 문 사이 그림자 줄
            x = -inner/2 + cell*n
            part(f"line_{n}", (max(-inner/2, x-gap/2), min(inner/2, x+gap/2)), (low, high), (face-.0025, face-.0015), "gap")
    for n in range(count):
        i, x0 = n + 1, -inner/2 + cell*n
        x1 = x0 + cell
        if sliding:
            z = face - layer * (n % 2)
            x0, x1 = x0 - (STILE/2 if n else 0), x1 + (STILE/2 if i < count else 0)
            part(f"stile_{i}_l", (x0, x0+STILE), (low, high), (z-t, z), "metal")
            part(f"stile_{i}_r", (x1-STILE, x1), (low, high), (z-t, z), "metal")
            leaf(i, x0+STILE, x1-STILE, z - .002)
            continue
        x0, x1 = x0 + gap/2, x1 - gap/2
        paired = n % 2 == 1 or i < count
        to_right = n % 2 == 0 and (i < count or count == 1)  # 두 짝씩 마주 보고 연다
        if handle == "groove":
            part(f"handle_{i}", (x1-.014, x1) if to_right else (x0, x0+.014), (low, high), (face-t, face-t+.003), "metal")
            x0, x1 = (x0, x1-.014) if to_right else (x0+.014, x1)
        leaf(i, x0, x1, face)
        if handle not in (None, "push", "groove") and not (handle == "edge" and paired and to_right):
            pull(i, x0, x1, to_right)
    return parts
