"""room.json + 씬 상태 → glTF 2.0 바이너리(.glb). Blender가 없는 PC용 폴백 (plan.md ADR-3).

치수 기반 박스로 벽·개구부·오브젝트·배치 제품을 만든다. 노드 이름 = 요소 id (웹에서 강조용).
좌표: glTF Y-up. 평면 (x, z) = room.json (x, y).
"""
from __future__ import annotations

import json
import math
import re
import struct
from pathlib import Path
from typing import Iterable

from core.models import Room
from core.store import atomic_write_bytes
from recommender.ceiling_finish import surface_for_state
from recommender.cabinet import finish_tint, palette

from .outline import floor_outline
from .cabinet_parts import cabinet_layout, counter_holes
from .closet_design import object_design
from .plan_builtin_parts import builtin_parts
from .wall_gaps import corner_fill, end_grow, slab_of_placement, slabs_of_walls

# 벽 상자 규칙(꼭짓점 메우기 등)을 바꾸면 올린다. 예전 규칙으로 만든 집의 scene.glb는 열 때 다시 만든다 (Service.scene_file)
RULES = 2

DEFAULT_COLORS = {
    "wall": "#EDEBE7", "floor": "#C9B8A0", "door": "#8A6A4F", "window": "#9EC9E6",
    "opening": "#DDDDDD", "object": "#B9BEC4", "product": "#F4F4F2",
}

# 단위 큐브 (-0.5..0.5), 면마다 법선을 가진 24 정점
_FACES = [
    ((1, 0, 0), [(.5, -.5, -.5), (.5, .5, -.5), (.5, .5, .5), (.5, -.5, .5)]),
    ((-1, 0, 0), [(-.5, -.5, .5), (-.5, .5, .5), (-.5, .5, -.5), (-.5, -.5, -.5)]),
    ((0, 1, 0), [(-.5, .5, -.5), (-.5, .5, .5), (.5, .5, .5), (.5, .5, -.5)]),
    ((0, -1, 0), [(-.5, -.5, .5), (-.5, -.5, -.5), (.5, -.5, -.5), (.5, -.5, .5)]),
    ((0, 0, 1), [(.5, -.5, .5), (.5, .5, .5), (-.5, .5, .5), (-.5, -.5, .5)]),
    ((0, 0, -1), [(-.5, -.5, -.5), (-.5, .5, -.5), (.5, .5, -.5), (.5, -.5, -.5)]),
]


def hex_rgba(h: str, a: float = 1.0) -> list[float]:
    h = h.lstrip("#")
    srgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb]
    return lin + [a]


def _quat_y(yaw: float) -> list[float]:
    # 평면 yaw(x→z 방향 각)는 glTF에서 Y축 기준 -yaw 회전
    return [0.0, math.sin(-yaw / 2), 0.0, math.cos(-yaw / 2)]


SCAN_FLOOR_SHARE = 0.8  # 스캔 바닥 넓이가 벽 모양 바닥의 이만큼은 돼야 스캔 바닥을 쓴다 (방 하나만 잡힌 바닥으로 집이 비지 않게)


def _area(r) -> float:
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(r, list(r[1:]) + [r[0]]))) / 2


def _square_box(r) -> bool:
    """축에 맞춘 네모: 바닥 상자 그대로 깔아도 되는 모양 (모서리 넷. 기둥 자리처럼 작게 들어간 곳이 있으면 아니다)"""
    return len(r) == 4 and all(abs(a[0] - b[0]) < 1e-3 or abs(a[1] - b[1]) < 1e-3 for a, b in zip(r, list(r[1:]) + [r[0]]))


def floor_rings(room: Room) -> list[list[tuple[float, float]]]:
    """바닥이 따라갈 모양들. 스캔 바닥이 있으면 그것이 정답이다 (벽 가운데 선을 이으면 벽 끝이 어긋난 곳에서
    모서리가 비틀어진다). 방마다 바닥이 따로면 모두. 다만 스캔 바닥이 벽이 닫는 집보다 훨씬 작으면 벽 모양을 쓴다."""
    scan = [[tuple(p) for p in r] for r in (room.floors or ([room.floor] if room.floor else [])) if len(r) >= 3]
    walls = floor_outline(room.walls)
    if scan and (walls is None or sum(_area(r) for r in scan) >= SCAN_FLOOR_SHARE * _area(walls)):
        return scan
    return [walls] if walls else []


def boxes_for_room(room: Room, state: dict | None = None) -> list[dict]:
    state = state or {}
    colors = {**DEFAULT_COLORS, **(state.get("materials") or {})}
    boxes: list[dict] = []
    rings = floor_rings(room)
    pts = [p for r in rings for p in r] or [p for w in room.walls for p in (w.start, w.end)] or [(0, 0)]
    xs, zs = [p[0] for p in pts], [p[1] for p in pts]
    boxes.append({"name": "floor", "kind": "floor", "center": [(min(xs) + max(xs)) / 2, -0.01, (min(zs) + max(zs)) / 2],
                  "size": [max(xs) - min(xs), 0.02, max(zs) - min(zs)], "yaw": 0.0, "color": colors["floor"]})
    if rings and not (len(rings) == 1 and _square_box(rings[0])):  # 상자는 그대로 두고 바닥이 따라갈 선을 같이 준다
        boxes[0]["outline"] = [[round(x, 3), round(z, 3)] for x, z in rings[0]]
        if len(rings) > 1:
            boxes[0]["outlines"] = [[[round(x, 3), round(z, 3)] for x, z in r] for r in rings]
    grow = corner_fill(slabs_of_walls(room.walls))  # ㄱ자 모서리 바깥 귀퉁이를 메운다 (room.json 벽 길이는 그대로)
    for w in room.walls:
        dx, dz = w.end[0] - w.start[0], w.end[1] - w.start[1]
        L = math.hypot(dx, dz)
        h = (w.measured.height_m if w.measured and w.measured.height_m else None) or w.scanned.height_m
        g0, g1 = grow.get(w.wall_id, (0.0, 0.0))
        ux, uz = (dx / L, dz / L) if L else (0.0, 0.0)
        mx, mz = (w.start[0] + w.end[0]) / 2 + ux * (g1 - g0) / 2, (w.start[1] + w.end[1]) / 2 + uz * (g1 - g0) / 2
        boxes.append({"name": w.wall_id, "kind": "wall", "center": [mx, h / 2, mz],
                      "size": [L + g0 + g1, h, w.thickness_m or 0.1], "yaw": math.atan2(dz, dx),
                      "color": (state.get("wall_colors") or {}).get(w.wall_id, colors["wall"])})
    for b in room.beams or []:  # 보: 벽이 아니라 천장 밑에 뜬 상자 (밑은 통로)
        dx, dz = b.end[0] - b.start[0], b.end[1] - b.start[1]
        boxes.append({"name": b.beam_id, "kind": "beam", "center": [(b.start[0] + b.end[0]) / 2, (b.bottom_m + b.top_m) / 2, (b.start[1] + b.end[1]) / 2],
                      "size": [math.hypot(dx, dz), b.top_m - b.bottom_m, b.thickness_m], "yaw": math.atan2(dz, dx), "color": colors["wall"]})
    walls = {w.wall_id: w for w in room.walls}
    for o in room.openings:
        w = walls.get(o.wall_id)
        if not w:
            continue
        dx, dz = w.end[0] - w.start[0], w.end[1] - w.start[1]
        L = math.hypot(dx, dz) or 1
        u = o.offset_m + o.width_m / 2
        cx, cz = w.start[0] + dx / L * u, w.start[1] + dz / L * u
        boxes.append({"name": o.opening_id, "kind": o.type, "center": [cx, o.sill_m + o.height_m / 2, cz],
                      "size": [o.width_m, o.height_m, (w.thickness_m or 0.1) + 0.02], "yaw": math.atan2(dz, dx),
                      "color": colors.get(o.type, colors["opening"]),
                      **({"extras": extras} if (extras := _door_extras(o, L, room.openings)) else {})})
    basins = set(state.get("bath_sinks") or ())  # 욕실 개수대는 세면대 모양으로 (worker/rooms.py bath_sinks)
    # 룸스캔이 맞붙었다고 한 상자 묶음: 웹이 한 장으로 그린다 (room3d.furnish)
    joined = {oid: {"band": g.band, "group": i, "top_m": g.top_m} for i, g in enumerate(room.joined_groups) for oid in g.object_ids}
    for ob in room.objects:
        builtin = getattr(ob, "plan_builtin", None)
        design = object_design(ob, state) if builtin else None
        extras = {**({"plan_builtin": builtin.model_dump(), "builtin_design": design,
                      "builtin_parts": builtin_parts((ob.bbox_m.w, ob.bbox_m.h, ob.bbox_m.d), design["doors"], design)} if builtin else {}),
                  **({"joined": joined[ob.object_id]} if ob.object_id in joined else {})}
        boxes.append({"name": ob.object_id, "kind": "object", "center": list(ob.position),
                      "size": [ob.bbox_m.w, ob.bbox_m.h, ob.bbox_m.d], "yaw": ob.yaw_rad, "color": colors["object"],
                      "category": "basin" if ob.object_id in basins else ob.category,
                      **({"extras": extras} if extras else {})})
    drawn = [slab_of_placement(pl) for pl in state.get("placements") or [] if pl.get("sku") == "decor:wall" and pl.get("size_m")]
    meet = slabs_of_walls(room.walls) + drawn  # 직접 그린 벽 끝이 다른 벽 몸 안이면 그 벽 먼 쪽 면까지 상자만 늘인다 (꼭짓점)
    for pl in state.get("placements") or []:
        w_, h_, d_ = pl["size_m"]
        cx, cz = pl["center_xz"]
        if pl.get("sku") == "decor:wall":
            s = slab_of_placement(pl)
            g0, g1 = end_grow(s, [o for o in meet if o is not s and o != s])
            w_, cx, cz = w_ + g0 + g1, cx + s.ux * (g1 - g0) / 2, cz + s.uy * (g1 - g0) / 2
        body = cabinet_layout(pl["cab"]) if pl.get("cab") else None
        if body is not None:
            boxes.extend(_cabinet_part_boxes(pl, body["parts"], "cabinet", {}))
        else:
            boxes.append({"name": f"product:{pl['sku']}", "kind": "product",
                      "center": [cx, (pl.get("base_m") or 0.0) + h_ / 2, cz], "size": [w_, h_, d_],
                      # placement yaw는 벽 안쪽 법선 방향 → 제품 정면 축과 맞추기 위해 90° 보정
                      "yaw": pl["yaw_rad"] - math.pi / 2, "color": pl.get("hex") or colors["product"],
                      **({"extras": {"cabinet_fallback": True, "placement_id": pl.get("placement_id")}} if pl.get("cab") else {})})
        boxes.extend(cover_boxes(pl))
        boxes.extend(ceiling_finish_boxes(pl))
        boxes.extend(worktop_extension_boxes(pl))
        boxes.extend(rear_finish_boxes(pl))
    boxes.extend(assembly_finish_boxes(state))
    boxes.extend((state.get("kitchen_assembly") or {}).get("reference_design",{}).get("parts") or [])
    surface = surface_for_state(state)
    if surface:
        xs, zs = zip(*surface["polygon_m"])
        boxes.append({"name": f"kitchen_ceiling:{surface['zone_id']}", "kind": "ceiling", "skip": True,
                      "center": [(min(xs)+max(xs))/2, surface["height_m"], (min(zs)+max(zs))/2],
                      "size": [max(xs)-min(xs), .001, max(zs)-min(zs)], "yaw": 0, "color": "#F6F6F3",
                      "extras": {"ceiling_surface": surface}})
    return boxes


STONE_HEX, CABINET_HEX = "#E8E4DC", "#F2F2F0"


def finish_role(cab: dict, role: str, part_name: str = "") -> tuple[str, str | None]:
    """부재 역할 → (마감 그룹, 마감 id). 웹 cabinetfinish.js finishRole과 같은 규칙.
    걸레받이(kick)는 포인트 마감(accent)이 있으면 그것, 없으면 몸통 마감."""
    fin = cab.get("finish") or {}
    if fin.get("side") and (part_name == "end_panel" or re.search(r"(?:^|_)(?:side|end)_[lr](?:_void\d+)?$", part_name)
                            or part_name.startswith("waterfall_")):
        return "side", fin["side"]
    if role == "glass":
        return "glass", cab.get("glass", "clear")
    if role in {"handle", "frame"}:
        return "handle", "steel" if fin.get("handle") == "push" else fin.get("handle")
    if role == "top":
        return "top", fin.get("top")
    if role == "front":
        return "panel", fin.get("front")
    if role == "kick":
        return "panel", fin.get("accent") or fin.get("body")
    return "panel", fin.get("body")


def _cabinet_material(cab, role, part_name=""):
    """Palette role rules match cabinet3d.matFor; glass stays transparent."""
    if role == "light":
        return {"color":"#FFD6A0", "material":{"opacity":1, "roughness":.4,
                "metallic":0, "emissive":"#FFD6A0"}}
    if role == "frame" and (cab.get("parts") or {}).get("display"):
        f = {"hex":"#1F1F1F", "kind":"metal", "id":"black"}
    elif role in {"bowl", "faucet", "rod"}:
        f = {"hex": "#C9CBCC", "kind": "metal", "id": "steel"}
    elif role in {"gap", "cable"}:
        f = {"hex": "#2B2A28", "kind": "matte"}
    else:
        group, selected = finish_role(cab, role, part_name)
        choices = palette()[group]
        f = next((f for f in choices if f["id"] == selected), choices[0])
        slot = ("front" if role == "front" else "body" if role != "kick" or not cab.get("finish", {}).get("accent") else "kick") if group == "panel" else group
        if tone := finish_tint(cab, slot):
            tint = cab["finish_tints"][slot]
            f = {**f, "hex": tone, **({"sampled": True} if f["kind"] == "metal" else {}),
                 **{k: tint[k] for k in ("grain", "pattern") if tint.get(k)}}
            if tint.get("detail_hex"):
                if f["kind"] == "wood":
                    f["grain_hex"] = tint["detail_hex"]
                elif f["kind"] == "stone_veined":
                    f["vein_hex"] = tint["detail_hex"]
    kind = f["kind"]
    rough = {"gloss": .16, "wood": .62, "stone": .5 if f.get("id") == "ceramic_dark" else .28, "stone_veined": .3,
             "travertine": .55, "metal": .45 if f.get("id") == "black" else .28, "glass": .04, "glass_ribbed": .35}.get(kind, .88)
    brushed_reference = f.get("sampled") and kind == "metal" and "brushed" in f.get("id", "")
    return {"color": f["hex"], "appearance": f, "material": {"opacity": f.get("opacity", 1),
            "roughness": .34 if brushed_reference else rough,
            "metallic": .8 if brushed_reference else (.4 if f.get("id") == "black" else .95) if kind == "metal" else 0,
            "glass": role == "glass"}}


def _cabinet_part_boxes(pl,parts,prefix,extras,*,default_role="top",part=None):
    """웹과 같은 로컬 mm 상자 부재의 공통 좌표·재질 변환."""
    cab = pl.get("cab") or {}
    q,out = pl["yaw_rad"]-math.pi/2,[]
    for p in parts:
        b,role = p["box"],p.get("role",default_role)
        x,y,z = ((b[i]+b[i+3])/2000 for i in range(3))
        out.append({"name":f"{prefix}:{pl.get('placement_id',pl['sku'])}:{p['name']}","kind":"product","part":part or role,
                    "center":[pl["center_xz"][0]+math.cos(q)*x-math.sin(q)*z,(pl.get("base_m") or 0)+y,
                              pl["center_xz"][1]+math.sin(q)*x+math.cos(q)*z],
                    "size":[(b[i+3]-b[i])/1000 for i in range(3)],"yaw":q,**_cabinet_material(cab,role,p["name"]),
                    "extras":{"placement_id":pl.get("placement_id"),**extras,
                              **({"cabinet_role":role,**{k:p[k] for k in ("door","open","hinge","dir") if k in p}}
                                 if prefix=="cabinet" else {})}})
    return out


def _plinth_finish(kind, finish):
    """설계안 연속 걸레받이는 아래 장의 포인트 마감(accent)을 몸통 자리에 쓴다. 상판은 그대로."""
    return {**finish, "body": finish.get("accent") or finish.get("body")} if kind == "filler" else finish


def assembly_finish_boxes(state):
    """viewer.setAssembly: continuous top/plinth, with the same actual holes."""
    by_id = {p.get("placement_id"):p for p in state.get("placements") or []}
    result = []
    for index, run in enumerate((state.get("kitchen_assembly") or {}).get("runs") or []):
        under = [by_id[q["placement_id"]] for q in run.get("cabinets") or [] if by_id.get(q.get("placement_id"),{}).get("cab")]
        for group, kind in (("countertops","counter"),("plinths","filler")):
            for n, finish in enumerate((run.get("finishes") or {}).get(group) or []):
                box = finish.get("box")
                if not box:
                    continue
                row = next((q for q in run.get("cabinets") or [] if q.get("tier")=="base" and
                            q.get("s0",0)>=finish["s0"]-.5 and q.get("s0",0)<finish["s1"]-.5 and
                            by_id.get(q.get("placement_id"),{}).get("cab")),{})
                source = by_id.get(row.get("placement_id"), {}).get("cab") or {}
                cfg = {"kind":kind,"outer_mm":dict(zip("whd",(s*1000 for s in box["size_m"]))),
                       "parts":{"holes":counter_holes(box,under)} if kind=="counter" else {},
                       "finish":_plinth_finish(kind, source.get("finish") or {})}
                if kind == "counter" and (tone := finish_tint(source, "top")):
                    cfg["finish_tints"] = {"top": {**source["finish_tints"]["top"], "hex": tone}}
                proxy = {**box,"yaw_rad":box.get("yaw_rad",math.pi/2),"sku":"assembly",
                         "placement_id":f"{run.get('run_id',index)}:{'counter' if kind=='counter' else 'plinth'}{n}","cab":cfg}
                result.extend(_cabinet_part_boxes(proxy,cabinet_layout(cfg)["parts"],"assembly",{"assembly_finish":kind}))
    return result


def rear_finish_boxes(pl):
    return _cabinet_part_boxes(pl,((pl.get("cab") or {}).get("rear_finish") or {}).get("parts") or [],"rear",
                              {"rear_finish":True,"installation_verified":False},default_role="body")


def worktop_extension_boxes(pl: dict) -> list[dict]:
    """좌석 쪽 돌출 상판의 공통 local-mm 부재. 몸체/가전 치수와 기존 타공은 그대로다."""
    cab = pl.get("cab") or {}
    parts = cab.get("worktop_extension_parts") or []
    if not parts:
        return []
    return _cabinet_part_boxes(pl,parts,"worktop",{"worktop_extension":True})


def ceiling_finish_boxes(pl: dict) -> list[dict]:
    """cabinet.js와 같은 로컬 부재를 월드 좌표로 옮긴다. 제품/가구 몸체는 늘리지 않는다."""
    cab = pl.get("cab") or {}
    if not cab or (cab.get("parts") or {}).get("island") or pl.get("island") or cab.get("kind") == "island_storage":
        return []
    finish = cab.get("ceiling_finish")
    if finish is not None:
        parts = finish.get("parts") or []
    elif (cab.get("top_fill_mm") or 0) > 0:  # 이전 저장본도 웹과 같은 모양
        w, h, d = (cab["outer_mm"][a] for a in "whd")
        parts = [{"name": "top_fill", "box": [-w/2, h, d/2-18, w/2, h+cab["top_fill_mm"], d/2]}]
    else:
        return []
    return _cabinet_part_boxes(pl,parts,"ceiling",{"ceiling_finish":True,"ceiling":(finish or {}).get("ceiling"),
                                                     "installation_verified":False},default_role="front",part="ceiling_finish")


def cover_boxes(pl: dict) -> list[dict]:
    """장 칸에 끼운 빌트인 위로 이어지는 상판(키큰장 줄이면 가림판)과, 제품 뒤가 비는 깊은 장의 뒤 막음판.
    웹 3D(viewer.js coverParts)와 같은 모양. 웹은 직접 그리므로 kind는 product (화면에서 숨긴다)."""
    c = pl.get("slot")
    if not c:
        return []
    w, h, d = pl["size_m"]
    yaw = pl["yaw_rad"]
    ux, uz, fx, fz = math.cos(yaw - math.pi / 2), math.sin(yaw - math.pi / 2), math.cos(yaw), math.sin(yaw)
    wide, tall, lx = w + c["left_m"] + c["right_m"], c["top_m"] - h, (c["right_m"] - c["left_m"]) / 2
    base = pl.get("base_m") or 0.0

    def at(lz: float, y: float) -> list[float]:
        return [pl["center_xz"][0] + ux * lx + fx * lz, base + y, pl["center_xz"][1] + uz * lx + fz * lz]

    body = c.get("hex") or CABINET_HEX
    out = [{"name": f"cover:{pl['sku']}", "kind": "product", "part": "top", "center": at(c["off_m"], h + tall / 2),
            "size": [wide, tall, c["depth_m"]], "yaw": yaw - math.pi / 2, "color": body if c["look"] == "tallcab" else STONE_HEX}]
    back = c["off_m"] - c["depth_m"] / 2 + (c.get("back_m") or 0.0)
    gap = -d / 2 - back
    if gap > 0.03:
        out.append({"name": f"cover:{pl['sku']}:back", "kind": "product", "part": "body", "center": at(back + gap / 2, h / 2),
                    "size": [wide, h, gap], "yaw": yaw - math.pi / 2, "color": body})
    return out


def write_glb(boxes: Iterable[dict], out: str | Path) -> Path:
    boxes = list(boxes)
    pos, nrm, idx = bytearray(), bytearray(), bytearray()
    for n, quad in _FACES:
        for v in quad:
            pos += struct.pack("<3f", *v)
            nrm += struct.pack("<3f", *n)
    base = 0
    for _ in _FACES:
        idx += struct.pack("<6H", base, base + 1, base + 2, base, base + 2, base + 3)
        base += 4
    bin_ = bytearray(pos + nrm + idx)
    views = [{"buffer": 0, "byteOffset": 0, "byteLength": len(pos), "target": 34962},
             {"buffer": 0, "byteOffset": len(pos), "byteLength": len(nrm), "target": 34962},
             {"buffer": 0, "byteOffset": len(pos)+len(nrm), "byteLength": len(idx), "target": 34963}]
    accessors = [{"bufferView": 0, "componentType": 5126, "count": 24, "type": "VEC3", "min": [-.5,-.5,-.5], "max": [.5,.5,.5]},
                 {"bufferView": 1, "componentType": 5126, "count": 24, "type": "VEC3"},
                 {"bufferView": 2, "componentType": 5123, "count": 36, "type": "SCALAR"}]

    def add_accessor(values, vec=False):
        bin_.extend(b"\0" * (-len(bin_) % 4))
        payload = b"".join(struct.pack("<3f", *v) if vec else struct.pack("<I", v) for v in values)
        views.append({"buffer": 0, "byteOffset": len(bin_), "byteLength": len(payload), "target": 34962 if vec else 34963})
        bin_.extend(payload)
        a = {"bufferView": len(views)-1, "componentType": 5126 if vec else 5125,
             "count": len(values), "type": "VEC3" if vec else "SCALAR"}
        if vec:
            a.update(min=[min(v[i] for v in values) for i in range(3)], max=[max(v[i] for v in values) for i in range(3)])
        accessors.append(a)
        return len(accessors)-1
    materials, mat_index, meshes, nodes = [], {}, [], []
    for b in boxes:
        color, mat = b["color"].upper(), b.get("material") or {}
        alpha = mat.get("opacity", .55 if b["kind"]=="window" else 1)
        rough, metal = mat.get("roughness",.8), mat.get("metallic",0)
        emissive=mat.get("emissive")
        key = (color,alpha,rough,metal,emissive)
        if key not in mat_index:
            mat_index[key] = len(materials)
            m = {"name": color, "pbrMetallicRoughness": {"baseColorFactor": hex_rgba(color,alpha), "metallicFactor": metal,
                                                        "roughnessFactor": rough}}
            if alpha < 1:
                m["alphaMode"] = "BLEND"
            if mat.get("glass"):
                m["doubleSided"] = True
            if emissive:
                m["emissiveFactor"]=hex_rgba(emissive)[:3]
            materials.append(m)
        is_floor_surface=bool(b.get("extras",{}).get("reference_surface"))
        sf = b.get("extras", {}).get("ceiling_surface") or b.get("extras",{}).get("reference_surface")
        if sf:
            vertices = [[x,sf["height_m"],z] for x,z in sf["polygon_m"]]
            attrs = {"POSITION": add_accessor(vertices, True), "NORMAL": add_accessor([[0,1 if is_floor_surface else -1,0]]*len(vertices), True)}
            indices = add_accessor([i for tri in sf["triangles"] for i in (list(reversed(tri)) if is_floor_surface else tri)])
            materials[mat_index[key]]["doubleSided"] = True
        else:
            attrs, indices = {"POSITION": 0, "NORMAL": 1}, 2
        meshes.append({"name": b["name"], "primitives": [{"attributes": attrs, "indices": indices, "material": mat_index[key]}]})
        nodes.append({"name": b["name"], "mesh": len(meshes) - 1, "translation": [float(c) for c in b["center"]],
                      "rotation": _quat_y(b["yaw"]), "scale": [max(float(s), 1e-4) for s in b["size"]],
                      "extras": {"kind": b["kind"], **({"category": b["category"]} if b.get("category") else {}),
                                 **{k: b[k] for k in ("outline", "outlines") if b.get(k)}, **b.get("extras", {})}})
        if sf:
            nodes[-1].update(translation=[0,0,0], rotation=[0,0,0,1], scale=[1,1,1])
    gltf = {
        "asset": {"version": "2.0", "generator": "lg-ax-builtin glb fallback"},
        "scene": 0, "scenes": [{"nodes": list(range(len(nodes)))}], "nodes": nodes, "meshes": meshes,
        "materials": materials,
        "buffers": [{"byteLength": len(bin_)}],
        "bufferViews": views, "accessors": accessors,
    }
    js = json.dumps(gltf, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    bn = bin_ + b"\0" * (-len(bin_) % 4)
    total = 12 + 8 + len(js) + 8 + len(bn)
    out = Path(out)
    payload = (
        struct.pack("<4sII", b"glTF", 2, total)
        + struct.pack("<I4s", len(js), b"JSON")
        + js
        + struct.pack("<I4s", len(bn), b"BIN\0")
        + bn
    )
    return atomic_write_bytes(out, payload)


def _door_extras(o, wall_len: float, openings) -> dict:
    """웹 3D가 문짝을 다는 데 쓰는 값: 경첩·열리는 쪽(도면에서 읽은 문), 미닫이면 여는 방식과
    문짝이 비켜날 수 있는 길이(slide_room = 벽 시작 쪽·끝 쪽에 남은 벽. 벽 끝이나 같은 벽의 다음 문·창까지)"""
    out = {k: v for k, v in (("hinge", o.hinge), ("swing", o.swing)) if v} if o.hinge else {}
    if o.closet:
        out["closet"] = True  # 붙박이장 앞면: 웹은 이 상자를 고르지 않는다 (누르면 뒤 수납장이 잡히게)
    if o.style:
        out["style"] = o.style
    if o.operation != "sliding":
        return out
    a, b = o.offset_m, o.offset_m + o.width_m
    same = [p for p in openings if p.wall_id == o.wall_id and p.opening_id != o.opening_id]
    lo = max([p.offset_m + p.width_m for p in same if p.offset_m + p.width_m <= a + 1e-6], default=0.0)
    hi = min([p.offset_m for p in same if p.offset_m >= b - 1e-6], default=wall_len)
    return {**out, "operation": o.operation, "slide_room": [round(max(0.0, a - lo), 3), round(max(0.0, hi - b), 3)]}


def room_to_glb(room: Room, out: str | Path, state: dict | None = None) -> Path:
    return write_glb(boxes_for_room(room, state), out)
