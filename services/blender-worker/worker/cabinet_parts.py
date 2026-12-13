"""Pure local-mm kitchen cabinet body parts, matching web cabinet.js.

These are design geometry, never manufacturer installation evidence. Separate
ceiling/rear/seat finishes remain in glb.py. Special corner/TV/island-storage
shapes explicitly return None and retain the legacy export fallback.
"""
from __future__ import annotations

import math

PANEL, DOOR, GAP, OVERHANG = 18, 18, 2, 20
SUPPORTED = frozenset({"counter", "filler", "end_panel", "fridge", "appliance_tall", "dishwasher", "sink", "drawer", "pantry",
                       "glass_wall", "base", "wall", "tall", "glass_tall", "low", "low_wall", "oven_tall",
                       "cooktop_base", "hood_cab"})
RAILS, HAT_MM, ROD_DROP, ROD = {"hanger", "hanger2", "rail", "rail2"}, 300, 60, 24  # 옷장 안 (시안 값, 제작 규격 아님)
NEW = frozenset({"base", "wall", "tall", "glass_tall", "low", "low_wall", "oven_tall", "cooktop_base", "hood_cab"})


def _bx(name, role, box, **meta):
    # JS Math.round, including negative half ties; Python round uses ties-to-even.
    return {"name": name, "role": role, "box": [math.floor(v * 10 + .5) / 10 for v in box], **meta}


def _frame(cab, out, y0, y1, zb, zf):
    p, w = cab.get("parts", {}), cab["outer_mm"]["w"]
    ends = []
    for side, sign in (("l", 1), ("r", -1)):
        x = -w / 2 if sign == 1 else w / 2
        for name in ("filler", "end", "side"):
            t = p.get(f"{name}_{side}", 0)
            if t > 0:
                a, b = (x, x + t) if sign == 1 else (x - t, x)
                out.append(_bx(f"{name}_{side}", "body", [a, y0, zf - 20 if name == "filler" else zb, b, y1, zf]))
                x += sign * t
        ends.append(x)
    return ends


GROOVE, GROOVE_RECESS = 30, 15  # 홈 손잡이 높이(폭)·문 앞면에서 들어간 깊이. 기획 추정 (사진 비례), 폭을 바꿔도 그대로


def _r(v):
    return math.floor(v * 10 + .5) / 10


def _groove(out, name, x, y):
    """홈 손잡이: 앞판 한 모서리를 GROOVE만큼 줄이고 그 자리에 들어간 프로파일을 둔다.
    앞판이 1200보다 높으면 손잡이 쪽 세로 모서리(J 홈), 아니면 손잡이에 가까운 가로 모서리. 유리문은 홈 없음."""
    front = name[:-len("_handle")]
    f = next((q for q in reversed(out) if q["name"] == front and q["role"] == "front"), None)
    if f is None:
        return
    x0, y0, z0, x1, y1, z1 = f["box"]
    za, zb = (z0, z1 - GROOVE_RECESS) if f.get("dir", 1) > 0 else (z0 + GROOVE_RECESS, z1)
    if y1 - y0 > 1200:
        if x >= (x0 + x1) / 2:
            f["box"][3], box = _r(x1 - GROOVE), [x1 - GROOVE, y0, za, x1, y1, zb]
        else:
            f["box"][0], box = _r(x0 + GROOVE), [x0, y0, za, x0 + GROOVE, y1, zb]
    elif y >= (y0 + y1) / 2:
        f["box"][4], box = _r(y1 - GROOVE), [x0, y1 - GROOVE, za, x1, y1, zb]
    else:
        f["box"][1], box = _r(y0 + GROOVE), [x0, y0, za, x1, y0 + GROOVE, zb]
    out.append(_bx(front + "_groove", "handle", box))


def _grip(cab, out, name, x, y, z, vertical, direction=1):
    handle = cab.get("finish", {}).get("handle")
    if handle == "push":
        return
    if str(handle or "").startswith("groove_"):
        _groove(out, name, x, y)
        return
    z0, z1 = (z, z + 30) if direction > 0 else (z - 30, z)
    out.append(_bx(name, "handle", [x - (6 if vertical else 80), y - (80 if vertical else 6), z0,
                                     x + (6 if vertical else 80), y + (80 if vertical else 6), z1]))


def _shelves(out, n, x0, x1, y0, y1, zb, zf, pre=""):
    for i in range(1, int(n) + 1):
        y = y0 + (y1 - y0) * i / (n + 1)
        out.append(_bx(f"{pre}shelf{i}", "shelf", [x0, y - 9, zb, x1, y + 9, zf]))


def _framed_leaf(cab, out, name, a, b, y0, y1, za, zb, meta, glass):
    # 웹 framedLeaf와 같은 시안 값. 전체 문 두께 18mm 안에서 중앙판만 들어간다.
    shaker = cab.get("parts", {}).get("door_profile") == "shaker"
    if not glass and not shaker:
        return False
    rw = min(50, (b-a)/4, (y1-y0)/4) if shaker else cab.get("parts", {}).get("frame_w", 22)
    role, half, mid = ("front" if shaker else "frame"), (3 if shaker else 2), (za+zb)/2
    for suffix, box in (("l", [a,y0,za,a+rw,y1,zb]), ("r", [b-rw,y0,za,b,y1,zb]),
                        ("b", [a+rw,y0,za,b-rw,y0+rw,zb]), ("t", [a+rw,y1-rw,za,b-rw,y1,zb])):
        out.append(_bx(name+"_frame_"+suffix, role, box, **meta))
    out.append(_bx(name+("_panel" if shaker else "_glass"), "front" if shaker else "glass",
                   [a+rw,y0+rw,mid-half,b-rw,y1-rw,mid+half], **meta))
    return True


def _fronts(cab, out, style, x0, x1, y0, y1, zf, *, pre="", n=1, drawers=3,
            handle_low=False, glass=False, legacy=False, direction=1, horizontal_handle=False):
    za, zb, zh = (zf - DOOR, zf, zf) if direction > 0 else (zf, zf + DOOR, zf + DOOR)
    if style == "open":
        return
    if style == "drawer":
        k = max(1, int(drawers))
        fraction = .24 if legacy or k >= 3 else .4
        first = (y1 - y0) * fraction if k > 1 else y1 - y0
        rest, y = (y1 - y0 - first) / (k - 1) if k > 1 else 0, y1
        for i in range(k):
            h, name = first if i == 0 else rest, f"{pre}drawer{i + 1}"
            meta = {"door": True} if legacy else {"door": True, "open": "drawer", "dir": direction}
            out.append(_bx(name, "front", [x0, y - h + 1, za, x1, y - 1, zb], **meta))
            _grip(cab, out, name + "_handle", (x0 + x1) / 2, y - min(60, h / 2), zh, False, direction)
            y -= h
        return
    if style in {"pullout", "flap"}:
        out.append(_bx(pre + "door1", "front", [x0 + 1, y0, za, x1 - 1, y1, zb],
                       door=True, open=style, dir=direction))
        _grip(cab, out, pre + "door1_handle", (x0 + x1) / 2, y0 + 50 if style == "flap" else y1 - 60,
              zh, False, direction)
        return
    k = max(1, int(n))
    for i in range(k):
        a, b = x0 + i * (x1 - x0) / k + 1, x0 + (i + 1) * (x1 - x0) / k - 1
        name = f"{pre}door{i + 1}"
        side = ("l" if cab.get("parts", {}).get("hinge") == "l" else "r") if k == 1 else ("l" if i < k / 2 else "r")
        meta = {"door": True} if legacy else {"door": True, "open": "door", "hinge": side, "dir": direction}
        if not _framed_leaf(cab, out, name, a, b, y0, y1, za, zb, meta, glass):
            out.append(_bx(name, "front", [a, y0, za, b, y1, zb], **meta))
        right = (k == 1 or i < k / 2) if legacy else side == "l"
        hx = (a + b) / 2 if horizontal_handle else b - 40 if right else a + 40
        high = (k == 1 if legacy else True) and y1 - y0 > 1200
        hy = y0 + min(50, (y1 - y0) / 2) if horizontal_handle else y0 + 120 if handle_low else y0 + min(1000, (y1 - y0) / 2) if high else y1 - 120
        _grip(cab, out, name + "_handle", hx, hy, zh, not horizontal_handle, direction)


def hood_parts(cab):
    """모델 미지정 후드 시안. 중앙 덕트가 빈 실제 커버/필터 부재이며 설치 증거가 아니다."""
    p, o, out = cab.get("parts", {}), cab["outer_mm"], []
    w,h,d = (o[a] for a in "whd")
    zb,zf = -d/2,d/2
    chimney = p.get("hood_style") == "chimney"
    half, depth = min(128,w/3),min(238,d-18)
    for name,b in (("l",[-half,32,zb,-half+8,h,zb+depth]),("r",[half-8,32,zb,half,h,zb+depth]),
                   ("front",[-half+8,32,zb+depth-8,half-8,h,zb+depth])):
        out.append(_bx("hood_duct_"+name,"handle",b))
    out.append(_bx("hood_canopy","handle",[-w/2,10,zb,w/2,32,zf]))
    for i in range(6):
        z=zb+15+(d-30)*i/6
        out.append(_bx(f"hood_filter{i}","gap",[-w/2+20,0,z,w/2-20,10,z+min(18,(d-30)/8)]))
    if not chimney:
        out.extend([_bx("side_l","body",[-w/2,32,zb,-w/2+18,h,zf-18]),
                    _bx("side_r","body",[w/2-18,32,zb,w/2,h,zf-18])])
        # 덕트가 지나갈 중앙 위쪽은 판으로 막지 않는다.
        for name,b in (("l",[-w/2+18,h-18,zb,-half,h,zf-18]),("r",[half,h-18,zb,w/2-18,h,zf-18]),
                       ("front",[-half,h-18,zb+depth,half,h,zf-18])):
            if all(b[i+3]>b[i] for i in range(3)):
                out.append(_bx("hood_top_"+name,"body",b))
        _fronts(cab,out,"door",-w/2+1,w/2-1,34,h-2,zf,n=p.get("doors") or 1,handle_low=True)
    return {"parts":out,"cavity":[-half+8,32,zb,half-8,h,zb+depth-8]}


def slab_parts(w, h, d, holes=()):
    hs = [[max(x0, -w / 2), max(z0, -d / 2), min(x1, w / 2), min(z1, d / 2)] for x0, z0, x1, z1 in holes or []]
    hs = [r for r in hs if r[2] - r[0] > 1 and r[3] - r[1] > 1]
    if not hs:
        return [_bx("counter", "top", [-w / 2, 0, -d / 2, w / 2, h, d / 2])]
    xs, out = sorted({-w / 2, w / 2, *(x for r in hs for x in (r[0], r[2]))}), []
    for a, b in zip(xs, xs[1:]):
        cut = sorted((r[1], r[3]) for r in hs if r[0] <= a + 1 and r[2] >= b - 1)
        z = -d / 2
        for z0, z1 in cut:
            if z0 > z + 1:
                out.append(_bx(f"counter{len(out) + 1}", "top", [a, 0, z, b, h, z0]))
            z = max(z, z1)
        if d / 2 > z + 1:
            out.append(_bx(f"counter{len(out) + 1}", "top", [a, 0, z, b, h, d / 2]))
    return out


def sink_bowl(cab):
    w, d = cab["outer_mm"]["w"], cab["outer_mm"]["d"]
    bw, bd = min(w - 160, 760), min(d - 160, 440)
    return [-bw / 2, 10 - bd / 2, bw / 2, 10 + bd / 2]


def _body(cab):
    kind, p, outer = cab["kind"], cab.get("parts", {}), cab["outer_mm"]
    w, h, d = (outer[a] for a in "whd")
    out, cavity, zb = [], None, -d / 2
    if kind == "counter":
        return {"parts": slab_parts(w, h, d, p.get("holes")), "cavity": None}
    if kind in {"filler", "end_panel"}:
        return {"parts": [_bx(kind, "body", [-w / 2, 0, zb, w / 2, h, d / 2])], "cavity": None}
    if kind == "hood_cab":
        return hood_parts(cab)
    if kind in {"fridge", "dishwasher", "appliance_tall"}:  # 바닥부터 열린 가전 칸 (냉장고장·가전 키큰장은 위 수납장)
        fridge, uh, ct, back = kind != "dishwasher", p.get("upper_h", 0), p.get("counter", 0), p.get("back", 0)
        xl, xr = _frame(cab, out, 0, h if fridge else h - ct, zb, d / 2)
        if not fridge and ct > 0:
            out.append(_bx("counter", "top", [-w / 2, h - ct, zb, w / 2, h, d / 2]))
        if back > 0:
            out.append(_bx("back", "body", [xl, 0, zb, xr, h - (uh if fridge else ct), zb + back]))
        if fridge and uh > 0:
            y0 = h - uh
            out.extend([_bx("upper_bottom", "body", [xl, y0, zb, xr, y0 + PANEL, d / 2 - DOOR]),
                        _bx("upper_top", "body", [xl, h - PANEL, zb, xr, h, d / 2 - DOOR]),
                        _bx("upper_back", "body", [xl, y0 + PANEL, zb, xr, h - PANEL, zb + 9])])
            _fronts(cab, out, "door", xl + 1, xr - 1, y0 + GAP, h - GAP, d / 2,
                    n=p.get("doors") or 2, handle_low=True, legacy=True)
            for part in out:
                if part["name"].startswith("door"):
                    part["name"] = "upper_" + part["name"]
        if not fridge and p.get("kick_across"):
            rc = p.get("toe_recess", 50) + OVERHANG
            out.append(_bx("kick", "kick", [xl, 0, d / 2 - rc - PANEL, xr, p.get("toe_kick", 0), d / 2 - rc]))
        return {"parts": out, "cavity": [xl, 0, zb + back, xr, h - (uh if fridge else ct), d / 2]}
    new = kind in NEW
    base = kind in ({"base", "cooktop_base"} if new else {"sink", "drawer"})
    hung = kind in {"wall", "hood_cab", "low_wall", "glass_wall"}
    ct, tk, back = p.get("counter", 0) if base else 0, 0 if hung else p.get("toe_kick", 0), p.get("back", 0)
    zf, top = d / 2 - (OVERHANG if base else 0), h - ct
    xl, xr = _frame(cab, out, 0, top, zb, zf - DOOR)
    out.append(_bx("bottom", "body", [xl, tk, zb + back, xr, tk + PANEL, zf - DOOR]))
    if not base:
        out.append(_bx("top_panel", "body", [xl, top - PANEL, zb + back, xr, top, zf - DOOR]))
    if back > 0:
        out.append(_bx("back", "body", [xl, tk, zb, xr, top, zb + back]))
    if tk > 0:
        r = p.get("toe_recess") or 50
        out.append(_bx("kick", "kick", [xl, 0, zf - r - PANEL, xr, tk, zf - r]))
    fx0, fx1 = -w / 2 + p.get("filler_l", 0) + p.get("end_l", 0) + 1, w / 2 - p.get("filler_r", 0) - p.get("end_r", 0) - 1
    fy0, fy1, inz = tk + GAP, top - GAP, zf - DOOR - 4
    style = p.get("style") or ("drawer" if kind == "low_wall" else "door")
    def count(width):
        return p.get("doors") or (2 if width > 650 else 1)
    if kind == "wall" and style == "niche" and p.get("niche_h", 0) > 0 and top - p["niche_h"] - 54 >= 120:
        ny, split = PANEL + p["niche_h"], p.get("niche_dividers", 0)
        out.append(_bx("niche_separator", "body", [xl, ny, zb + back, xr, ny + PANEL, zf - DOOR]))
        for i in range(1, int(split) + 1):
            x = xl + (xr - xl) * i / (split + 1)
            out.append(_bx(f"niche_divider{i}", "body", [x - PANEL / 2, PANEL, zb + back, x + PANEL / 2, ny, zf - DOOR]))
        _shelves(out, p.get("shelves", 0), xl, xr, ny + PANEL, top - PANEL, zb + back, inz, "upper_")
        _fronts(cab, out, "door", fx0, fx1, ny + PANEL + GAP, fy1, zf, pre="upper_", n=count(fx1 - fx0), horizontal_handle=True)
        cavity = [xl, PANEL, zb + back, xr, ny, zf - DOOR]
    elif new and (kind == "oven_tall" or (kind == "tall" and style == "homecafe")):
        ny = max(tk + PANEL, p.get("niche_y", 0))
        nh = min(p.get("niche_h", 0), top - PANEL - ny)
        out.extend([_bx("niche_bottom", "body", [xl, ny - PANEL, zb + back, xr, ny, zf - DOOR]),
                    _bx("niche_top", "body", [xl, ny + nh, zb + back, xr, ny + nh + PANEL, zf - DOOR])])
        _fronts(cab, out, "drawer" if kind == "oven_tall" else "door", fx0, fx1, fy0, ny - PANEL - GAP, zf,
                pre="low_", drawers=p.get("drawers") or 2, n=count(w))
        if kind != "oven_tall":
            _shelves(out, 1, xl, xr, tk + PANEL, ny - PANEL, zb + back, inz, "low_")
        if top - PANEL - (ny + nh + PANEL) > 60:
            _fronts(cab, out, "door", fx0, fx1, ny + nh + PANEL + GAP, fy1, zf, pre="up_", n=count(w), handle_low=True)
            _shelves(out, 1, xl, xr, ny + nh + PANEL, top - PANEL, zb + back, inz, "up_")
        if kind == "oven_tall":
            cavity = [xl, ny, zb + back, xr, ny + nh, zf]
    elif new and kind == "tall" and style in RAILS:
        # 옷장: 모자 선반 아래 옷봉, 2단은 아래 옷봉 하나 더. rail·rail2는 문 없는 드레스룸 (웹 cabinet.js와 같다)
        zb2, y0, y1 = zb + back, tk + PANEL, top - PANEL
        hat = y1 - HAT_MM if p.get("shelves", 0) > 0 else y1
        if hat < y1:
            out.append(_bx("shelf1", "shelf", [xl, hat - PANEL / 2, zb2, xr, hat + PANEL / 2, inz]))
        zc = (zb2 + inz) / 2
        ys = [hat - ROD_DROP, y0 + (hat - y0) / 2 - ROD_DROP] if style in {"hanger2", "rail2"} else [hat - ROD_DROP]
        for i, y in enumerate(ys):
            out.append(_bx(f"rod{i + 1}", "rod", [xl, y - ROD / 2, zc - ROD / 2, xr, y + ROD / 2, zc + ROD / 2]))
        _fronts(cab, out, "open" if style.startswith("rail") else "door", fx0, fx1, fy0, fy1, zf, n=count(fx1 - fx0))
    elif kind == "cooktop_base" or kind == "drawer":
        _fronts(cab, out, "drawer", fx0, fx1, fy0, fy1, zf, drawers=p.get("drawers") or (2 if new else 3), legacy=not new)
    else:
        st = ("door" if kind in {"glass_tall", "hood_cab"} else style) if new else "door"
        if st != "drawer":
            _shelves(out, 0 if kind == "hood_cab" else p.get("shelves", 0), xl, xr, tk + PANEL,
                     top - (PANEL if new or not base else 0), zb + back, inz)
        _fronts(cab, out, st, fx0, fx1, fy0, fy1, zf, n=count(fx1 - fx0) if new else p.get("doors") or 1,
                drawers=p.get("drawers") or 3, handle_low=kind in {"wall", "glass_wall", "hood_cab"},
                glass=kind in {"glass_wall", "glass_tall"}, legacy=not new)
        if kind == "glass_tall" and p.get("display") and p.get("internal_light"):
            for side,x in (("l",xl+5),("r",xr-11)):
                out.append(_bx("display_light_"+side,"light",[x,tk+30,zf-55,x+6,top-30,zf-49]))
    if ct > 0:
        sink = kind == "sink" and p.get("bowl")
        cw, cd = p.get("cutout_w", 0), p.get("cutout_d", 0)
        cut = kind == "cooktop_base" and 0 < cw < w - 40 and 0 < cd < d - 40
        if sink or cut:
            a, c, b, e = sink_bowl(cab) if sink else [-cw / 2, 20 - cd / 2, cw / 2, 20 + cd / 2]
            for name, box in (("back", [-w / 2, top, zb, w / 2, h, c]), ("front", [-w / 2, top, e, w / 2, h, d / 2]),
                              ("l", [-w / 2, top, c, a, h, e]), ("r", [b, top, c, w / 2, h, e])):
                out.append(_bx("counter_" + name, "top", box))
            if sink:
                for name, box in (("bottom", [a, h - 200, c, b, h - 198, e]), ("back", [a, h - 200, c, b, h, c + 2]),
                                  ("front", [a, h - 200, e - 2, b, h, e]), ("l", [a, h - 200, c, a + 2, h, e]),
                                  ("r", [b - 2, h - 200, c, b, h, e])):
                    out.append(_bx("bowl_" + name, "bowl", box))
                out.extend([_bx("faucet_post", "faucet", [-15, h, c - 60, 15, h + 300, c - 30]),
                            _bx("faucet_spout", "faucet", [-11, h + 270, c - 45, 11, h + 300, c + 185])])
            else:
                cavity = [a, top, c, b, h, e]
        else:
            out.append(_bx("counter", "top", [-w / 2, top, zb, w / 2, h, d / 2]))
    return {"parts": out, "cavity": cavity}


def cabinet_layout(cab):
    """Body only: common ceiling/rear/seat parts are appended once by glb.py."""
    if cab.get("kind") not in SUPPORTED:
        return None
    result = _body(cab)
    if cab.get("kind") == "hood_cab" and cab.get("installation_voids_mm"):
        from recommender.ceiling_finish import _subtract
        clipped = []
        for part in result["parts"]:
            pieces = [part["box"]]
            for void in cab["installation_voids_mm"]:
                pieces = [a for b in pieces for a in _subtract(b, void)]
            clipped.extend({**part,"name":part["name"] if len(pieces)==1 else part["name"]+f"_void{i}","box":b} for i,b in enumerate(pieces))
        result["parts"] = clipped
    asm = cab.get("asm") or {}
    result["parts"] = [p for p in result["parts"] if not (asm.get("counter") and p["role"] == "top")
                       and not (asm.get("plinth") and p["role"] == "kick")]
    return result


def counter_holes(box, cabs=()):
    """Same shared sink assumption / known cooktop cutouts as web counterHoles."""
    r, out = -(box.get("yaw_rad", math.pi / 2) - math.pi / 2), []
    for placement in cabs:
        cab = placement.get("cab") or {}
        p, rect = cab.get("parts") or {}, None
        if cab.get("kind") == "sink" and p.get("bowl"):
            rect = sink_bowl(cab)
        elif cab.get("kind") == "cooktop_base" and p.get("cutout_w", 0) > 0 and p.get("cutout_d", 0) > 0:
            w, d = p["cutout_w"], p["cutout_d"]
            rect = [-w / 2, -d / 2, w / 2, d / 2]
        if rect is None:
            continue
        dx, dz = ((placement["center_xz"][i] - box["center_xz"][i]) * 1000 for i in range(2))
        ox, oz = dx * math.cos(r) - dz * math.sin(r), dx * math.sin(r) + dz * math.cos(r)
        t = -(placement.get("yaw_rad", math.pi / 2) - math.pi / 2) - r
        points = [(ox + x * math.cos(t) + z * math.sin(t), oz - x * math.sin(t) + z * math.cos(t))
                  for x, z in ((rect[0], rect[1]), (rect[2], rect[1]), (rect[0], rect[3]), (rect[2], rect[3]))]
        xs, zs = zip(*points)
        hole, length = [min(xs), min(zs), max(xs), max(zs)], box["size_m"][0] * 500
        if hole[2] > -length and hole[0] < length:
            out.append(hole)
    return out
