"""개발 편집기의 가전 개폐 경로와 현재 장면의 고정 장애물을 비교한다."""
from __future__ import annotations

from functools import lru_cache
import gzip
import hashlib
import json
import math

from core.config import ROOT

from .collide import body
from .door_clearance import wall_solid_obstacles
from .fit import DOOR_CATEGORIES
from .geometry import dot, sub
from .pose import rect

CATALOG = ROOT / "data/catalog/appliance_motion.json.gz"
PRODUCT_INDEX = ROOT / "apps/web/models/products/index.json"
WALL_SKUS = {"decor:wall", "decor:partition"}
OPENING_SKUS = {"decor:door", "decor:glassdoor", "decor:glassdoor4", "decor:window", "decor:window4"}
DIRECTIONS = {"left": "왼쪽", "right": "오른쪽", "front": "앞", "back": "뒤"}
FURNITURE_CONTACT_MM = 1.0
SERVICE_MOTION_CATEGORIES = {"water_purifier", "humidifier"}
OBJECT_LABELS = {"storage": "스캔 수납장", "cabinet": "스캔 장", "refrigerator": "스캔 냉장고",
                 "oven": "스캔 오븐", "dishwasher": "스캔 식기세척기", "table": "스캔 테이블"}


def motion_applicable(product, row=None):
    """알려진 개폐부와 탱크·필터·출수부 조작 가능 범위. 미등록 경로는 확인이 필요하다."""
    return bool(row or product.category in DOOR_CATEGORIES | SERVICE_MOTION_CATEGORIES)


@lru_cache(maxsize=256)
def _digests(path):
    """파일 해시. 리그(.json)는 글 파일이라 체크아웃마다 줄 끝이 다르다(Windows CRLF, 리눅스 LF): 어느 쪽으로 적혔어도 같은 파일로 본다."""
    try:
        data = path.read_bytes()
    except OSError:
        return frozenset()
    if path.suffix == ".json":
        lf = data.replace(b"\r\n", b"\n")
        return frozenset(hashlib.sha256(x).hexdigest() for x in (lf, lf.replace(b"\n", b"\r\n")))
    return frozenset({hashlib.sha256(data).hexdigest()})


def _verified_row(sku, row, index):
    packet = index.get(sku, {})
    hashes = row.get("sha256") or {}
    for key in ("file", "rig"):
        name = row.get(key)
        if not name or packet.get(key) != name or not hashes.get(key):
            return False
        root = PRODUCT_INDEX.parent.resolve()
        asset = (root / name).resolve()
        if not asset.is_relative_to(root) or hashes[key] not in _digests(asset):
            return False
    return True


@lru_cache(maxsize=1)
def models():
    try:
        with gzip.open(CATALOG, "rt", encoding="utf-8") as stream:
            data = json.load(stream)
        index = json.loads(PRODUCT_INDEX.read_text(encoding="utf-8"))["models"]
    except (OSError, ValueError, KeyError):
        return {}
    if (data.get("schema"), data.get("units")) != (1, "mm"):
        return {}
    good = {sku: row for sku, row in data["models"].items() if _verified_row(sku, row, index)}
    for row in good.values():
        for part in row["parts"]:
            frames = part["frames"]
            part["height"] = (min(f[2] for f in frames), max(f[3] for f in frames))
            part["furniture_bounds"] = [_box(f[5][2] if len(f) > 5 else f[4]) for f in frames]
    return good


def _placed_wall_pieces(placements):
    openings = [x for x in placements if x["sku"] in OPENING_SKUS and x.get("size_m")]
    for wall in placements:
        if wall["sku"] not in WALL_SKUS or not wall.get("size_m"):
            continue
        w, h, d = wall["size_m"]
        if min(w, h, d) <= 0:
            continue
        center = wall["center_xz"]
        yaw = wall["yaw_rad"] - math.pi / 2
        along, normal = (math.cos(yaw), math.sin(yaw)), (-math.sin(yaw), math.cos(yaw))
        start, end = ([center[i] + sign * w / 2 * along[i] for i in (0, 1)] for sign in (-1, 1))
        base = wall.get("base_m") or 0
        wid = wall["placement_id"]
        holes = []
        if wall["sku"] == "decor:wall":
            for item in openings:
                delta = sub(item["center_xz"], center)
                u = dot(delta, along)
                if abs(dot(delta, normal)) > d / 2 + .15 or abs(u) > w / 2 or abs(math.cos(item["yaw_rad"] - wall["yaw_rad"])) < .95:
                    continue
                lo = (item.get("base_m") or 0) - base
                lo_clipped = max(0, lo)
                holes.append({"opening_id": item["placement_id"], "wall_id": wid,
                              "offset_m": w / 2 + u - item["size_m"][0] / 2, "width_m": item["size_m"][0],
                              "sill_m": lo_clipped, "height_m": lo + item["size_m"][1] - lo_clipped})
        posed = {"wall_id": wid, "start": start, "end": end, "thickness_m": d, "measured": {"height_m": h}}
        for piece in wall_solid_obstacles({"walls": [posed], "openings": holes}):
            yield {**piece, "label": "가벽" if wall["sku"] == "decor:partition" else "추가한 벽",
                   "y0": piece["y0"] + base, "y1": piece["y1"] + base}


def scene_walls(room, scene):
    walls = wall_solid_obstacles(room, scene.get("hidden_walls") or (), scene.get("hidden_openings") or ())
    return [{"kind": "wall", **wall} for wall in [*walls, *_placed_wall_pieces(scene.get("placements") or ())]]


def _scene_box(box, owner, kind, label, component=None, changed_by=None):
    w, h, d = box["size"]
    if min(w, h, d) <= 0:
        return None
    x, y, z = box["center"]
    poly = rect((x, z), box["yaw"], w, d)
    return {"id": owner, "kind": kind, "label": label, "component": component, "changed_by": changed_by or owner,
            "poly": poly, "box": _box(poly), "y0": y - h/2, "y1": y + h/2}


def scene_obstacles(room, scene, label_of, category_of, *, hidden=(), flat=(), owned=()):
    """장 본체·마감·연속 상판은 편집기와 공유하는 부재로, 다른 가전은 닫힌 외곽으로 만든다."""
    from worker.cabinet_parts import cabinet_layout
    from worker.closet_design import object_design
    from worker.glb import (_cabinet_part_boxes, assembly_finish_boxes, ceiling_finish_boxes, cover_boxes,
                            rear_finish_boxes, worktop_extension_boxes)
    from worker.plan_builtin_parts import builtin_parts

    hidden, flat = set(hidden), set(flat)
    placements = [p for p in scene.get("placements") or () if p["placement_id"] not in hidden]
    obstacles = scene_walls(room, {**scene, "placements": placements})
    placed_ids = {p["placement_id"] for p in placements}
    asm = scene.get("kitchen_assembly") or {}
    island = asm.get("island") or {}
    island_ids = set(island.get("placement_ids") or [island.get("placement_id")])

    def add(box, owner, kind, name, component=None, changed_by=None, direction_poly=None):
        solid = _scene_box(box, owner, kind, name, component, changed_by)
        if solid:
            if direction_poly:
                solid["direction_poly"] = direction_poly
            obstacles.append(solid)

    for p in [*placements, *(item for item in owned if item["placement_id"] not in placed_ids)]:
        sku, pid = p["sku"], p["placement_id"]
        if sku in WALL_SKUS or sku in flat or not p.get("size_m") or pid in hidden:
            continue
        cab = p.get("cab")
        appliance = bool(p.get("owned") or category_of(sku))
        is_island = (cab or not appliance) and (pid in island_ids or p.get("island") or
                                                sku in ("decor:island", "decor:islandtable", "decor:cab_island_storage"))
        if p.get("owned"):
            exact = p.get("model_sku")
            name = label_of({**p, "sku": exact}) if exact else "보유 가전"
        else:
            name = "아일랜드" if is_island else label_of(p)
        if cab and (layout := cabinet_layout(cab)) is not None:
            w, _, d = p["size_m"]
            footprint = rect(p["center_xz"], p["yaw_rad"] - math.pi/2, w, d)
            geom = _cabinet_part_boxes(p, layout["parts"], "cabinet", {})
            geom += [*cover_boxes(p), *ceiling_finish_boxes(p), *rear_finish_boxes(p), *worktop_extension_boxes(p)]
            for part in geom:
                add(part, pid, "island" if is_island else "cabinet", name, part["name"].split(":", 2)[-1],
                    direction_poly=footprint)
        else:
            clipped = body(p)
            x, z = clipped["xz"]
            y0, y1 = clipped["y0"], clipped["y1"]
            bounds = {"center": (x,(y0+y1)/2,z), "yaw": clipped["yaw"] - math.pi/2,
                      "size": (clipped["w"],y1-y0,clipped["d"])}
            add(bounds, pid, "island" if is_island else "cabinet" if cab else
                "appliance" if appliance else "furniture", name)
            for part in cover_boxes(p):
                add(part, pid, "cabinet", "가전장 마감판", part["part"])
    for part in assembly_finish_boxes({**scene, "placements":placements}):
        pid = part["extras"]["placement_id"]
        kind = part["extras"]["assembly_finish"]
        add(part, pid, "cabinet", "연속 상판" if kind == "counter" else "걸레받이",
            part["name"], pid.rsplit(":", 1)[0])
    object_poses = scene.get("object_poses") or {}
    for obj in room.objects:
        if obj.object_id in hidden or obj.object_id in placed_ids or obj.category in ("rug", "carpet"):
            continue
        obj = obj.posed(object_poses.get(obj.object_id))
        dims = obj.bbox_m
        size = dims.w, dims.h, dims.d
        if obj.plan_builtin:
            design = object_design(obj, scene)
            exact_parts = builtin_parts(size, design["doors"], design)
            if exact_parts:
                x, y, z = obj.position
                angle = obj.yaw_rad
                c, s = math.cos(angle), math.sin(angle)
                footprint = rect((x,z), angle, dims.w, dims.d)
                for part in exact_parts:
                    if part["material"] == "gap":
                        continue
                    u, h, v = part["center"]
                    center = (x + c*u-s*v, y-dims.h/2+h, z+s*u+c*v)
                    add({"center": center, "size": part["size"], "yaw": angle}, obj.object_id, "cabinet",
                        "기존 붙박이장", part["key"], direction_poly=footprint)
                continue
        label = OBJECT_LABELS.get(obj.category, "스캔 가구")
        add({"center": obj.position, "size": size, "yaw": obj.yaw_rad}, obj.object_id, "scanned", label)
    return obstacles


def _box(poly):
    xs, zs = zip(*poly)
    return min(xs), max(xs), min(zs), max(zs)


def _apart(a, b):
    return a[1] <= b[0] or b[1] <= a[0] or a[3] <= b[2] or b[3] <= a[2]


def _direction(box, size, front_offset):
    def distance(lo, hi, center):
        return lo-center if lo > center else hi-center if hi < center else 0

    x, z = distance(*box[:2], 0), distance(*box[2:], -front_offset)
    if abs(x) / size[0] > abs(z) / size[2]:
        return "left" if x < 0 else "right"
    return "front" if z >= 0 else "back"


def _penetration(poly, swept, height_overlap):
    """샘플에 겹친 두 고체를 분리하는 최소 거리(mm)."""
    depth = height_overlap
    if depth <= 0:
        return 0.
    for border in (poly, swept):
        for p, q in zip(border, [*border[1:], border[0]]):
            nx, nz = q[1]-p[1], p[0]-q[0]
            length = math.hypot(nx, nz)
            if not length:
                continue
            axis = (nx/length, nz/length)
            a, b = [dot(axis, v) for v in poly], [dot(axis, v) for v in swept]
            depth = min(depth, max(a)-min(b), max(b)-min(a))
            if depth <= 0:
                return 0.
    return depth


def motion_checks(app, product, obstacles, row, *, against=None):
    """충돌 부위와 제품 정면 기준 방향을 계산한다. 남기는 가전은 설계안이 바꾸는 장애물만 검사할 수 있다."""
    if not motion_applicable(product, row):
        return []
    sku = app["sku"]
    details = {"sku": sku, "placement_id": app["placement_id"], "basis": "editor_rig_mesh_sweep"}
    checks = []

    def unknown(reason):
        checks.append({**details, "code": "appliance_motion_unconfirmed", "status": "check",
                       "reason": reason, "label": f"{sku} · {reason}"})

    if not row or not row["parts"] or not app.get("size_m") or min(app["size_m"]) <= 0:
        if against is None:
            unknown("해당 모델의 문·서랍·뚜껑 또는 보충부 이동을 확인할 자료가 없어요")
        return checks
    if row["errors"] and against is None:
        unknown("일부 개폐 부위의 동작 경로를 확인하지 못했어요")
    if against is None and any("poly" not in obstacle for obstacle in obstacles):
        unknown("높이와 두께를 확인할 벽이 있어요")

    yaw = app["yaw_rad"]
    right, front = (math.sin(yaw), -math.cos(yaw)), (math.cos(yaw), math.sin(yaw))
    center, base = app["center_xz"], app.get("base_m") or 0
    front_offset = ((app.get("env_m") or {}).get("front") or 0) / 2
    size = [d * 1000 for d in app["size_m"]]
    reach = max(max(abs(x) for x in p["bounds"]) for p in row["parts"]) / 1000 + abs(front_offset)
    # 정사각형을 기울여도 루트에서 이 반경을 벗어난 장애물은 개폐 경로와 만나지 않는다.
    broad = reach * math.sqrt(2)
    broad_box = (center[0]-broad, center[0]+broad, center[1]-broad, center[1]+broad)
    seen = set()

    def local(poly):
        return [(dot(sub(p, center), right)*1000, (dot(sub(p, center), front)-front_offset)*1000) for p in poly]

    for obstacle in obstacles:
        oid, kind = obstacle["id"], obstacle.get("kind", "wall")
        if ("poly" not in obstacle or (oid == app["placement_id"] and kind == "appliance")
                or (against is not None and obstacle.get("changed_by", oid) not in against)
                or _apart(broad_box, obstacle.get("box") or _box(obstacle["poly"]))):
            continue
        poly = local(obstacle["poly"])
        limits = _box(poly)
        low, high = (obstacle["y0"]-base)*1000, (obstacle["y1"]-base)*1000
        own_fitting = oid in (app.get("in_cab"), app.get("on"), app["placement_id"])
        direction = None
        for part in row["parts"]:
            key = (oid, part["id"])
            if key in seen or _apart(limits, part["bounds"]) or part["height"][0] >= high or part["height"][1] <= low:
                continue
            tolerance = FURNITURE_CONTACT_MM
            if own_fitting and kind != "wall" and part.get("rest"):
                a, b, resting = part["rest"]
                # 닫힌 상태에서 모델끼리 이미 맞물리는 부분을 빼고 열면서 더 파고드는 경우만 본다.
                tolerance += _penetration(poly, resting, min(b, high) - max(a, low))
            if kind == "wall":
                tolerance = 1e-7
            peak = None
            for frame, furniture_bounds in zip(part["frames"], part["furniture_bounds"]):
                start, end, y0, y1, swept, *raw = frame
                if kind != "wall" and raw:
                    # 벽용 샘플 여유까지 장 틈을 차지하면 맞닿는 장 부재를 오탐한다.
                    y0, y1, swept = raw[0]
                vertical = min(y1, high) - max(y0, low)
                if vertical <= tolerance or _apart(limits, _box(swept) if kind == "wall" else furniture_bounds):
                    continue
                overlap = _penetration(poly, swept, vertical)
                if overlap > tolerance and (peak is None or overlap > peak[0]):
                    peak = overlap, start, end
            if peak is None:
                continue
            if direction is None:
                footprint = obstacle.get("direction_poly") if not own_fitting else None
                direction = _direction(_box(local(footprint)) if footprint else limits, size, front_offset*1000)
            overlap, start, end = peak
            overlap_mm = round(overlap, 1)
            label = (f"{sku} · {part['label']} 개폐 경로가 제품 정면 기준 {DIRECTIONS[direction]} "
                     f"{obstacle['label']}에 걸려요 (개폐 경로 최대 겹침 {overlap_mm:g} mm)")
            shift = {"left": limits[1] - part["bounds"][0], "right": part["bounds"][1] - limits[0]}.get(direction)
            checks.append({**details, "code": "appliance_motion_wall" if kind == "wall" else "appliance_motion_obstacle",
                           "status": "blocked", "label": label, "obstacle_kind": kind,
                           "part_id": part["id"], "part_label": part["label"], "direction": direction, "obstacle_id": oid,
                           "obstacle_name": obstacle["label"], "obstacle_part": obstacle.get("component"),
                           "sample_range": [start, end], "overlap_mm": overlap_mm,
                           "sample_unit": "deg" if part["kind"] == "door" else "fraction",
                           **({"trial_shift_mm": math.ceil(shift) + 1} if kind == "wall" and shift and shift > 0 else {})})
            seen.add(key)
    return checks
