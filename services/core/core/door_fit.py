"""문 모델의 공간 개폐 범위. 브라우저 판정값을 신뢰하지 않는 Python 판정.

카탈로그의 moving 상자는 GLB LeafGeom의 실제 부품 외곽이다. 슬라이딩은
연속 평행 이동, 여닫이는 각 구간의 볼록 껍질과 원호 오차 상한으로 검사한다.
값은 공간상 한계일 뿐 제조사 최대 이동거리/하중/시공 승인을 뜻하지 않는다.
room 좌표 m, 카탈로그 mm. apps/web/js/doorfit.js와 같은 좌표/맞춤 규약.
"""
from __future__ import annotations

import hashlib
import json
import math

from recommender.collide import body as placement_body

EPS = 1e-4
MM = .001
BASEBOARD_H, BASEBOARD_PROJ = .08, .012
CASING_W, CASING_PROJ = .05, .02
ROOM_H = 100


def _sub(a, b):
    return [a[0] - b[0], a[1] - b[1]]


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1]


def wall_axes(wall):
    v = _sub(wall["end"], wall["start"])
    length = math.hypot(*v)
    if length < 1e-8:
        raise ValueError("벽 길이가 없어요")
    d = [v[0] / length, v[1] / length]
    return d, length, [d[1], -d[0]], float(wall.get("thickness_m") or .1)


def frame_of(wall, opening, install, model):
    d, length, left, thick = wall_axes(wall)
    n = [-left[0], -left[1]] if install["face"] == "right" else left
    uc = opening["offset_m"] + opening["width_m"] / 2
    origin = [wall["start"][i] + d[i] * uc + n[i] * thick / 2 for i in (0, 1)]
    right = [n[1], -n[0]]
    if install["operation"] == "swing":
        k = (1 if model["swing"]["hinge_side"] == "+x" else -1) * (1 if install["hinge"] == "end" else -1)
    else:
        k = -1 if install["open_to"] == "start" else 1
    mirror = _dot(right, d) * k < 0
    ex = [-right[0], -right[1]] if mirror else right
    return {"wall": wall, "opening": opening, "d": d, "L": length, "T": thick, "n": n,
            "ex": ex, "ez": n, "origin": origin, "uc": uc, "mirror": mirror,
            "sill": float(opening.get("sill_m") or 0)}


def to_local(frame, p):
    q = _sub(p, frame["origin"])
    return [_dot(q, frame["ex"]), _dot(q, frame["ez"])]


def to_world(frame, p):
    return [frame["origin"][i] + frame["ex"][i] * p[0] + frame["ez"][i] * p[1] for i in (0, 1)]


def fit_door(model, opening, operation, wall_t):
    width, height = opening["width_m"] / MM, opening["height_m"] / MM
    nominal, leaf, pivot = model["nominal"], model["leaf"], model["pivot"]
    native_top = leaf["floor_gap"] + leaf["h"]
    fit = {"operation": operation, "W": width * MM, "H": height * MM}
    if operation == "wall_slide":
        ws = model["wall_slide"]
        leaf_w, top = width + 2 * ws["ovl"], height + ws["ovl_top"]
        sx, sy = leaf_w / leaf["w"], top / native_top
        pos = [pivot[0], 0, pivot[2]]
        def move(b):
            return {"x": [pivot[0] + (v - pivot[0]) * sx for v in b["x"]],
                    "y": [v * sy for v in b["y"]], "z": b["z"]}
        rail_y, rb = top + ws["rail"]["y0"] - native_top, ws["rail_box"]
        fit.update(travel=(width + ws["ovl"]) * MM, passage=[-width / 2 * MM, width / 2 * MM], leafRight=leaf_w / 2 * MM,
                   rail={"x0": (-leaf_w / 2 - ws["rail"]["pre"]) * MM, "pre": ws["rail"]["pre"] * MM,
                         "ext": ws["rail"]["ext"] * MM, "y": [(rail_y + v - ws["rail"]["y0"]) * MM for v in rb["y"]],
                         "z": [v * MM for v in rb["z"]]})
    elif operation == "pocket":
        pk = model["pocket"]
        leaf_w, x0 = width - 2 * pk["frame_t"] + pk["lap"], -width / 2 + pk["frame_t"]
        sx, sy = leaf_w / leaf["w"], (height + pk["head_in"]) / native_top
        zc = -wall_t / MM / 2
        pos = [x0 + leaf_w / 2, 0, zc]
        def move(b):
            return {"x": [pos[0] + (v - pivot[0]) * sx for v in b["x"]], "y": [v * sy for v in b["y"]],
                    "z": [zc + v - pivot[2] for v in b["z"]]}
        fit.update(travel=(width - 2 * pk["frame_t"]) * MM, passage=[x0 * MM, (width / 2 - pk["frame_t"]) * MM],
                   leafRight=(x0 + leaf_w) * MM,
                   pocket={"slot": pk["slot_w"] * MM, "entry": (width / 2 - pk["frame_t"]) * MM,
                           "edge": width / 2 * MM, "leafZ": [(zc - leaf["t"] / 2) * MM, (zc + leaf["t"] / 2) * MM]})
    else:
        sw = model["swing"]
        sx, sy = width / nominal["op_w"], height / nominal["op_h"]
        pos = [sw["hinge_x"] * sx, 0, 0]
        def move(b):
            return {"x": [pos[0] + (v - sw["hinge_x"]) * sx for v in b["x"]], "y": [v * sy for v in b["y"]], "z": b["z"]}
        fit.update(hinge=[pos[0] * MM, 0], lambda_=1 if sw["hinge_side"] == "-x" else -1,
                   passage=[v * sx * MM for v in sw["passage"]], travel=math.pi)
    fit["moving"] = [{"name": b["name"], **{k: [v * MM for v in vals] for k, vals in move(b).items()}} for b in model["moving"]]
    fit["leafScale"], fit["leafPos"] = [sx, sy, 1], [v * MM for v in pos]
    fr = model["fit_range"]
    fit["fits"] = fr["w"][0] - 1e-9 <= sx <= fr["w"][1] + 1e-9 and fr["h"][0] - 1e-9 <= sy <= fr["h"][1] + 1e-9
    fit["leaf_mm"] = {"w": round(leaf["w"] * sx), "h": round(leaf["h"] * sy), "t": leaf["t"]}
    return fit


def _clip(poly, fn):
    out = []
    for a, b in zip(poly, poly[1:] + poly[:1]):
        fa, fb = fn(a), fn(b)
        if fa >= 0:
            out.append(a)
        if (fa >= 0) != (fb >= 0):
            t = fa / (fa - fb)
            out.append([a[i] + (b[i] - a[i]) * t for i in (0, 1)])
    return out


def band_extent(poly, z0, z1):
    if min(max(p[1] for p in poly), z1) - max(min(p[1] for p in poly), z0) <= EPS:
        return None
    pts = _clip(_clip(poly, lambda p: p[1] - z0), lambda p: z1 - p[1])
    if len(pts) < 3:
        return None
    a, b = min(p[0] for p in pts), max(p[0] for p in pts)
    return [a, b] if b - a > EPS else None


def _hull(pts):
    pts = sorted(set(tuple(p) for p in pts))
    if len(pts) < 3:
        return pts
    def cross(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    halves = []
    for seq in (pts, list(reversed(pts))):
        half = []
        for p in seq:
            while len(half) >= 2 and cross(half[-2], half[-1], p) <= 0:
                half.pop()
            half.append(p)
        halves.append(half[:-1])
    return halves[0] + halves[1]


def _overlaps(a, b, pad=0):
    for poly in (a, b):
        for p, q in zip(poly, poly[1:] + poly[:1]):
            axis = [q[1] - p[1], p[0] - q[0]]
            length = math.hypot(*axis)
            if length < 1e-12:
                continue
            pa, pb = [_dot(v, axis) / length for v in a], [_dot(v, axis) / length for v in b]
            if min(max(pa) + pad, max(pb)) - max(min(pa) - pad, min(pb)) <= EPS:
                return False
    return True


def _y_overlap(a, b):
    return min(a[1], b[1]) - max(a[0], b[0]) > EPS


def _obb(center, yaw, width, depth):
    u = [math.sin(yaw) * width / 2, -math.cos(yaw) * width / 2]
    v = [math.cos(yaw) * depth / 2, math.sin(yaw) * depth / 2]
    return [[center[i] + a * u[i] + b * v[i] for i in (0, 1)] for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


def _rect_along(wall, u0, u1, n0, n1):
    d, _, left, _ = wall_axes(wall)
    return [[wall["start"][i] + d[i] * u + left[i] * n for i in (0, 1)] for u, n in ((u0, n0), (u1, n0), (u1, n1), (u0, n1))]


def _runs(wall, openings):
    _, length, _, _ = wall_axes(wall)
    cuts = sorted((o["offset_m"], o["offset_m"] + o["width_m"]) for o in openings if o["wall_id"] == wall["wall_id"] and
                  (o["type"] in ("door", "opening") or float(o.get("sill_m") or 0) < BASEBOARD_H + .02))
    out, cur = [], 0
    for a, b in cuts:
        if a > cur + EPS:
            out.append([cur, min(a, length)])
        cur = max(cur, b)
    if length > cur + EPS:
        out.append([cur, length])
    return out


def _collinear(frame, wall):
    if wall["wall_id"] == frame["wall"]["wall_id"]:
        return True
    d, _, _, thick = wall_axes(wall)
    if abs(d[0] * frame["d"][1] - d[1] * frame["d"][0]) > .01 or abs(thick - frame["T"]) > .01:
        return False
    left = wall_axes(frame["wall"])[2]
    return all(abs(_dot(_sub(p, frame["wall"]["start"]), left)) < .01 for p in (wall["start"], wall["end"]))


def obstacles(frame, room, scene):
    out, hidden, shut = [], set(scene.get("hidden") or []), set(scene.get("hiddenOpenings") or [])
    def add(key, kind, label, poly, y0, y1, local=False):
        out.append({"id": key, "kind": kind, "label": label, "poly": poly if local else [to_local(frame, p) for p in poly],
                    "y": [y0 - frame["sill"], y1 - frame["sill"]]})
    ops = [o for o in room.get("openings", []) if o["opening_id"] not in shut]
    for wall in room.get("walls", []):
        if wall["wall_id"] in hidden:
            continue
        _, _, _, thick = wall_axes(wall)
        for a, b in _runs(wall, ops):
            key = f"{wall['wall_id']}:{a:.3f}"
            add(key, "wall", "벽 (문 옆)" if wall["wall_id"] == frame["wall"]["wall_id"] else "벽", _rect_along(wall, a, b, -thick / 2, thick / 2), 0, ROOM_H)
            add(key + ":bb", "baseboard", "걸레받이", _rect_along(wall, a, b, -thick / 2 - BASEBOARD_PROJ, thick / 2 + BASEBOARD_PROJ), 0, BASEBOARD_H)
    walls = {w["wall_id"]: w for w in room.get("walls", [])}
    for op in ops:
        if op["opening_id"] == frame["opening"]["opening_id"]:
            continue
        wall = walls.get(op["wall_id"])
        if not wall or wall["wall_id"] in hidden:
            continue
        _, _, _, thick = wall_axes(wall)
        a, b, y0 = op["offset_m"], op["offset_m"] + op["width_m"], float(op.get("sill_m") or 0)
        y1 = y0 + op["height_m"]
        cw = 0 if op["type"] == "opening" else CASING_W
        if _collinear(frame, wall):
            add(op["opening_id"] + ":hole", "hole", "창 (벽 속)" if op["type"] == "window" else "다른 출입구 (벽 속)", _rect_along(wall, a, b, -thick / 2, thick / 2), y0, y1)
            if op["type"] != "window":
                add(op["opening_id"] + ":doorway", "doorway", "다른 출입구 (문선 포함)", _rect_along(wall, a - cw, b + cw, -thick / 2 - .3, thick / 2 + .3), 0, y1 + cw)
        if op["type"] != "opening":
            add(op["opening_id"] + ":casing", "casing", "창틀" if op["type"] == "window" else "문선", _rect_along(wall, a - cw, b + cw, -thick / 2 - CASING_PROJ, thick / 2 + CASING_PROJ), y0 - cw, y1 + cw)
    flat = {"decor:rug", *(scene.get("flat") or [])}
    for x in scene.get("placements") or []:
        if not x.get("size_m") or x.get("sku") in flat or x.get("in_cab") or x.get("placement_id") in hidden:
            continue
        b = placement_body(x)
        add(x["placement_id"], "placement", x.get("label") or x.get("name") or x.get("sku") or "가구", _obb(b["xz"], b["yaw"], b["w"], b["d"]), b["y0"], b["y1"])
    for obj in room.get("objects") or []:
        if obj["object_id"] in hidden:
            continue
        bb, p = obj["bbox_m"], obj["position"]
        add(obj["object_id"], "object", f"스캔 가구 ({obj['category']})", _obb([p[0], p[2]], float(obj.get("yaw_rad") or 0) + math.pi / 2, bb["w"], bb["d"]), p[1] - bb["h"] / 2, p[1] + bb["h"] / 2)
    for door in scene.get("doorShapes") or []:
        for part in door["parts"]:
            add(f"{door['id']}:{part['name']}", "door", f"다른 문 ({door['label']})", part["poly"], *part["y"])
    ceiling = scene.get("ceiling") or {}
    height = ceiling.get("height_m") or (frame["wall"].get("measured") or {}).get("height_m") or (frame["wall"].get("scanned") or {}).get("height_m")
    if height:
        add("ceiling", "ceiling", "천장" if ceiling.get("height_m") else "천장 (벽 높이 스캔값 기준)", [[-50, -50], [50, -50], [50, 50], [-50, 50]], height, ROOM_H, True)
    for z in ceiling.get("zones") or []:
        if z.get("polygon_m") and z.get("height_m") and z["kind"] in ("beam", "ceiling"):
            add(f"ceil:{z['id']}", z["kind"], z.get("label") or ("보" if z["kind"] == "beam" else "단차 천장"), z["polygon_m"], z["height_m"], ROOM_H)
    for beam in room.get("beams") or []:
        add(beam["beam_id"], "beam", "보", _rect_along({**beam, "wall_id": beam["beam_id"]}, 0, math.dist(beam["start"], beam["end"]), -beam["thickness_m"] / 2, beam["thickness_m"] / 2), beam["bottom_m"], beam["top_m"])
    return out


def _hit(part, ob):
    return {"part": part, **{k: ob[k] for k in ("id", "kind", "label")}}


def sweep_slide(parts, obs, max_s):
    best, hit = max_s, None
    for part in parts:
        for ob in obs:
            if not _y_overlap(part["y"], ob["y"]):
                continue
            extent = band_extent(ob["poly"], *part["z"])
            if not extent:
                continue
            if extent[0] < part["x"][1] - EPS and extent[1] > part["x"][0] + EPS:
                distance = 0
            elif extent[0] >= part["x"][1] - EPS:
                distance = max(0, extent[0] - part["x"][1])
            else:
                continue
            if distance < best - 1e-9:
                best, hit = distance, _hit(part["name"], ob)
    return {"limit": best, "hit": hit}


def free_width(passage, intervals):
    ivs = sorted([max(a, passage[0]), min(b, passage[1])] for a, b in intervals if min(b, passage[1]) > max(a, passage[0]))
    best, cur = 0, passage[0]
    for a, b in ivs:
        best, cur = max(best, a - cur), max(cur, b)
    return max(best, passage[1] - cur)


def _wall_slide(frame, fit, obs, room, hidden):
    rail = fit["rail"]
    parts = [*fit["moving"], {"name": "rail", "x": [rail["x0"], fit["leafRight"] + rail["ext"]], "y": rail["y"], "z": rail["z"]}]
    result = sweep_slide(parts, obs, fit["travel"])
    ivs = sorted(sorted([to_local(frame, w["start"])[0], to_local(frame, w["end"])[0]]) for w in room["walls"] if w["wall_id"] not in hidden and _collinear(frame, w))
    mounts = []
    for a, b in ivs:
        if mounts and a <= mounts[-1][1] + .02:
            mounts[-1][1] = max(mounts[-1][1], b)
        else:
            mounts.append([a, b])
    mount = next((iv for iv in mounts if iv[0] <= rail["x0"] + EPS and iv[1] >= fit["leafRight"] + rail["ext"] - EPS), None)
    remaining = max(0, mount[1] - fit["leafRight"] - rail["ext"]) if mount else 0
    if not mount or remaining < result["limit"] - 1e-9:
        result = {"limit": remaining, "hit": {"part": "rail", "id": "mount", "kind": "wall_end", "label": "벽 끝 (레일을 더 걸 벽면 없음)"}}
    result["railLen"] = rail["pre"] + fit["leafRight"] * 2 + result["limit"] + rail["ext"]
    return result


def _pocket_slide(frame, fit, obs, pocket):
    # 확인하지 않은 포켓은 길이·안쪽 폭을 안 보고 열어 본다 (지예 12-15). 확인 필요는 안내로 (웹 doorfit.js pocketSlide와 같게)
    known = bool(pocket and pocket.get("confirmed"))
    pk, lead = fit["pocket"], max(p["x"][1] for p in fit["moving"])
    result = {"limit": fit["travel"], "hit": None, "unverified": not known}
    def limit(value, key, kind, label, part="Leaf_Body"):
        if value < result["limit"] - 1e-9:
            result.update(limit=max(0, value), hit={"part": part, "id": key, "kind": kind, "label": label})
    if known:
        if pocket["depth_mm"] * MM < pk["slot"] - EPS:
            limit(0, "pocket", "pocket_depth", "포켓 안쪽 폭이 문짝 길보다 좁음")
        limit(pk["edge"] + pocket["length_mm"] * MM - lead, "pocket", "pocket_len", "확인한 포켓 길이")
    host_end = max(to_local(frame, frame["wall"]["start"])[0], to_local(frame, frame["wall"]["end"])[0])
    limit(host_end - lead, "wall_end", "wall_end", "벽 끝 (포켓을 둘 벽 길이 모자람)")
    ys = [0, max(p["y"][1] for p in fit["moving"])]
    for ob in obs:
        if ob["kind"] not in ("wall", "hole", "doorway") or ob["id"].startswith(frame["wall"]["wall_id"] + ":") or not _y_overlap(ys, ob["y"]):
            continue
        extent = band_extent(ob["poly"], -frame["T"] + EPS, -EPS)
        if extent and extent[1] > pk["edge"] + EPS:
            limit(max(0, extent[0] - lead), ob["id"], ob["kind"], "포켓 구간 안 " + ob["label"])
    for part in fit["moving"]:
        if part["z"][0] < pk["leafZ"][0] - .0005 or part["z"][1] > pk["leafZ"][1] + .0005:
            limit(pk["entry"] - part["x"][1], "pocket_entry", "pocket_entry", "포켓 입구 (손잡이가 문짝 밖으로 나와 있음)", part["name"])
    return result


def swing_poly(fit, part, angle):
    hx, hz = fit["hinge"]
    t = fit["lambda_"] * angle
    c, s = math.cos(t), math.sin(t)
    return _hull([[hx + (x - hx) * c - (z - hz) * s, hz + (x - hx) * s + (z - hz) * c] for x in part["x"] for z in part["z"]])


def _swing_hit(fit, obs, a0, a1):
    for part in fit["moving"]:
        poly = swing_poly(fit, part, a0)
        pad = 0
        if a1 != a0:
            poly = _hull([*poly, *swing_poly(fit, part, a1)])
            radius = max(math.hypot(x - fit["hinge"][0], z - fit["hinge"][1]) for x in part["x"] for z in part["z"])
            pad = radius * (1 - math.cos((a1 - a0) / 2))
        for ob in obs:
            if _y_overlap(part["y"], ob["y"]) and _overlaps(poly, ob["poly"], pad):
                return _hit(part["name"], ob)
    return None


def sweep_swing(fit, obs, max_a=math.pi):
    initial = _swing_hit(fit, obs, 0, 0)
    if initial:
        return {"limit": 0, "hit": initial}
    angle, step = 0, math.pi / 180
    while angle < max_a - 1e-12:
        end = min(max_a, angle + step)
        if _swing_hit(fit, obs, angle, end):
            lo, hi = angle, end
            for _ in range(24):
                mid = (lo + hi) / 2
                if _swing_hit(fit, obs, lo, mid):
                    hi = mid
                else:
                    lo = mid
            return {"limit": lo, "hit": _swing_hit(fit, obs, lo, hi) or _swing_hit(fit, obs, hi, hi)}
        angle = end
    return {"limit": max_a, "hit": None}


def clear_at(fit, value):
    parts = [p for p in fit["moving"] if p["y"][0] < fit["H"] - EPS]
    if fit["operation"] == "swing":
        intervals = []
        for part in parts:
            xs = [p[0] for p in swing_poly(fit, part, math.radians(value))]
            intervals.append([min(xs), max(xs)])
    else:
        intervals = [[p["x"][0] + value * MM, p["x"][1] + value * MM] for p in parts]
    return math.floor(free_width(fit["passage"], intervals) / MM + 1e-6)


def evaluate(model, install, room, scene=None):
    scene = scene or {}
    unit = "deg" if install["operation"] == "swing" else "mm"
    base = {"door_id": model["id"], "operation": install["operation"], "unit": unit}
    def invalid(reason):
        return {**base, "status": "invalid", "reason": reason}
    opening = next((o for o in room.get("openings", []) if o["opening_id"] == install["opening_id"]), None)
    if not opening:
        return invalid("개구부를 찾을 수 없어요")
    if opening["type"] not in ("door", "opening"):
        return invalid("문은 문·트인 곳 자리에만 달 수 있어요")
    if opening.get("closet"):
        return invalid("붙박이장 자리에는 문을 달 수 없어요")
    wall = next((w for w in room["walls"] if w["wall_id"] == opening["wall_id"]), None)
    if not wall:
        return invalid("개구부가 걸린 벽을 찾을 수 없어요")
    if install["operation"] not in model["operations"]:
        return invalid("이 문 모델에 없는 작동 방식이에요")
    frame = frame_of(wall, opening, install, model)
    fit = fit_door(model, opening, install["operation"], frame["T"])
    if not fit["fits"]:
        return invalid("이 문 모델은 현재 개구부 크기에 맞출 수 없어요")
    obs = obstacles(frame, room, scene)
    if install["operation"] == "swing":
        result = sweep_swing(fit, obs)
    elif install["operation"] == "pocket":
        result = _pocket_slide(frame, fit, obs, install.get("pocket"))
    else:
        result = _wall_slide(frame, fit, obs, room, set(scene.get("hidden") or []))
    convert = (lambda v: math.floor(math.degrees(v) * 10 + 1e-6) / 10) if unit == "deg" else (lambda v: math.floor(v / MM + 1e-6))
    value, design = convert(result["limit"]), convert(fit["travel"])
    out = {**base, "limit": value, "design": design, "hit": result["hit"], "leaf_mm": fit["leaf_mm"], "fit": fit,
           "frame": frame, "railLen": round(result["railLen"] / MM) if result.get("railLen") else None,
           "notes": ["공간상 작동 범위예요. 실제 하드웨어 최대값·고정·하중은 현장 확인이 필요해요."], "warns": []}
    if result.get("unverified"):
        out["notes"].append("포켓 공간 현장 확인 필요 — 벽 속 빈 공간·길이·깊이·벽 내부 설비를 확인하지 않고 열어 본 모양이에요")
    out["status"] = "blocked" if result["limit"] <= EPS else "full" if result["limit"] >= fit["travel"] - 1e-6 else "partial"
    out["clear"] = clear_at(fit, value)
    configuration = {k: install.get(k) for k in ("operation", "face", "open_to", "hinge", "pocket")}
    encoded = json.dumps([model["id"], configuration, opening, wall, obs], sort_keys=True, ensure_ascii=False, default=str)
    out["basis"] = hashlib.sha256(encoded.encode()).hexdigest()[:32]
    return out


def door_shapes(installs, models, room, skip_id=None):
    out, by_model = [], {m["id"]: m for m in models}
    for it in installs:
        if it.get("install_id") == skip_id or it.get("status") != "installed":
            continue
        model = by_model.get(it.get("door_id"))
        op = next((o for o in room.get("openings", []) if o["opening_id"] == it["opening_id"] and o["type"] in ("door", "opening")), None)
        wall = next((w for w in room["walls"] if op and w["wall_id"] == op["wall_id"]), None)
        if not model or not wall or it["operation"] not in model["operations"]:
            continue
        frame, parts = frame_of(wall, op, it, model), []
        fit = fit_door(model, op, it["operation"], frame["T"])
        value = float((it.get("state") or {}).get("value") or 0)
        for part in fit["moving"]:
            poly = swing_poly(fit, part, math.radians(value)) if it["operation"] == "swing" else [[x + value * MM, z] for x, z in ((part["x"][0], part["z"][0]), (part["x"][1], part["z"][0]), (part["x"][1], part["z"][1]), (part["x"][0], part["z"][1]))]
            parts.append({"name": part["name"], "poly": [to_world(frame, p) for p in poly], "y": [v + frame["sill"] for v in part["y"]]})
        if it["operation"] == "wall_slide":
            rail = fit["rail"]
            end = fit["leafRight"] + rail["ext"] + float((it.get("limit") or {}).get("value") or 0) * MM
            parts.append({"name": "rail", "poly": [to_world(frame, [x, z]) for x, z in ((rail["x0"], rail["z"][0]), (end, rail["z"][0]), (end, rail["z"][1]), (rail["x0"], rail["z"][1]))], "y": [v + frame["sill"] for v in rail["y"]]})
        out.append({"id": it["install_id"], "label": model["name"], "parts": parts})
    return out
