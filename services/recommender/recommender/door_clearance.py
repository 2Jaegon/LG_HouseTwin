"""공식 제품 앞면의 문 열림 확보량. 사람 통행 폭과 3D rig 추정값은 쓰지 않는다.

규칙은 호출자가 exact catalog SKU로 조회해 주입한다. geometry는 m, 규칙·결과는 mm.
front_checked는 호출자가 넘긴 장애물 집합에 대한 계산이며 현장 설치 승인이 아니다.
"""
from __future__ import annotations

from collections.abc import Mapping
from datetime import date
import math
from urllib.parse import urlsplit


def _get(product, key):
    return product.get(key) if isinstance(product, Mapping) else getattr(product, key, None)


def _num(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _source(source):
    if (not isinstance(source, dict) or not source.get("title")
            or source.get("kind") not in ("official_install_guide", "official_installation_manual")):
        return False
    try:
        parsed = urlsplit(source.get("url") or "")
        date.fromisoformat(source.get("checked_at") or "")
    except (TypeError, ValueError):
        return False
    host = parsed.hostname or ""
    return parsed.scheme == "https" and (host == "lge.co.kr" or host.endswith(".lge.co.kr") or host.endswith(".lge.com"))


def door_front_requirement(product, rule: dict | None) -> dict:
    """Product 또는 {sku,category}와 exact rule → {mm,confirmed,source}. I/O·SKU 추론 없음."""
    unknown = {"mm": None, "confirmed": False, "source": None}
    sku = _get(product, "sku")
    if _get(product, "category") != "dishwasher" or not isinstance(rule, dict) or sku not in (rule.get("applies_to") or []):
        return unknown
    if rule.get("schema") == 2:
        door = ((rule.get("product") or {}).get("door") or {})
        mm = door.get("front_clear_mm")
        original = (rule.get("sources") or {}).get(door.get("src"))
        source = {"kind": "official_install_guide", **original} if isinstance(original, dict) else None
        confirmed, plane = True, "product_front"
    else:
        descriptor = rule.get("door_front") or {}
        if not isinstance(descriptor, dict):
            return unknown
        mm, source = descriptor.get("mm"), descriptor.get("source")
        confirmed = descriptor.get("confirmed") is True
        plane = (source or {}).get("reference_plane") if isinstance(source, dict) else None
    if not confirmed or not _num(mm) or mm <= 0 or plane != "product_front" or not _source(source):
        return unknown
    return {"mm": mm, "confirmed": True, "source": {**source, "rule_id": rule.get("id"), "reference_plane": plane}}


def _pose(x):
    at, size, yaw, base = x.get("center_xz"), x.get("size_m"), x.get("yaw_rad"), x.get("base_m", 0)
    if (not isinstance(at, (tuple, list)) or len(at) != 2 or not all(_num(v) for v in at)
            or not isinstance(size, (tuple, list)) or len(size) != 3 or not all(_num(v) and v > 0 for v in size)
            or not _num(yaw) or not _num(base)):
        return None
    return at, size, (math.sin(yaw), -math.cos(yaw)), (math.cos(yaw), math.sin(yaw)), base


def _polygon(ob):
    if "poly" in ob:
        p = ob["poly"]
        if isinstance(p, (tuple, list)) and len(p) >= 3 and all(isinstance(q, (tuple, list)) and len(q) == 2 and all(_num(v) for v in q) for q in p):
            y0, y1 = ob.get("y0", -math.inf), ob.get("y1", math.inf)
            if all(isinstance(v, (int, float)) and not isinstance(v, bool) and not math.isnan(v) for v in (y0, y1)) and y1 > y0:
                return p, y0, y1
        return None
    pose = _pose(ob)
    if pose is None:
        return None
    at, size, u, f, base = pose
    env = ob.get("env_m") or {}
    left, right = -size[0]/2-(env.get("left") or 0), size[0]/2+(env.get("right") or 0)
    back, front = -size[2]/2, size[2]/2+(env.get("front") or 0)
    poly = [[at[i]+u[i]*a+f[i]*b for i in (0, 1)] for a, b in ((left, back), (right, back), (right, front), (left, front))]
    return poly, base, base+size[1]


def _clip(poly, axis, value, sign):
    out = []
    for a, b in zip(poly, poly[1:]+poly[:1]):
        ai, bi = sign*(a[axis]-value) >= -1e-10, sign*(b[axis]-value) >= -1e-10
        if ai:
            out.append(a)
        if ai != bi:
            t = (value-a[axis])/(b[axis]-a[axis])
            out.append([a[i]+t*(b[i]-a[i]) for i in (0, 1)])
    return out


def door_front_context(app: dict, obstacles: list[dict], exclude_ids=()) -> dict:
    """실제 가전 폭의 전면 strip과 회전 장애물의 교집합 거리. walls/scan도 호출자가 포함한다.

    장애물은 placement 형식 또는 {id,label,poly:[[x,z],...],y0,y1}다.
    가전 자신/호스트를 제외하며, geometry가 누락된 물체가 있으면 clear를 확정하지 않는다.
    """
    pose = _pose(app)
    if pose is None:
        return {"front": [], "front_checked": False}
    at, size, u, f, base = pose
    skip = set(exclude_ids) | {app.get("placement_id"), app.get("in_cab"), app.get("on")}
    skip.discard(None)
    front, complete = [], True
    for ob in obstacles:
        ident = ob.get("placement_id") or ob.get("id") or ob.get("object_id") or ob.get("wall_id")
        if ident in skip or ob.get("sku") in ("decor:rug", "decor:window"):
            continue
        shape = _polygon(ob)
        if shape is None:
            complete = False
            continue
        poly, y0, y1 = shape
        if y0 >= base+size[1]-1e-6 or y1 <= base+1e-6:
            continue
        local = [[(p[0]-at[0])*v[0]+(p[1]-at[1])*v[1] for v in (u, f)] for p in poly]
        for axis, value, sign in ((0, -size[0]/2, 1), (0, size[0]/2, -1), (1, size[2]/2, 1)):
            local = _clip(local, axis, value, sign) if local else []
        area = abs(sum(a[0]*b[1]-b[0]*a[1] for a, b in zip(local, local[1:]+local[:1]))) / 2
        if area <= 1e-10:
            continue
        distance = max(0., (min(p[1] for p in local)-size[2]/2)*1000)
        front.append({"id": ident, "label": ob.get("label") or ob.get("name") or ob.get("sku") or "장애물", "dist_mm": round(distance, 6)})
    return {"front": sorted(front, key=lambda x: (x["dist_mm"], str(x["id"]))), "front_checked": complete}


def door_front_check(product, rule, context):
    """legacy cabinet_fit의 한 항목. 알려진 위반은 다른 미확인 항목이 있어도 blocked다."""
    requirement = door_front_requirement(product, rule)
    raw = context.get("front")
    items = raw if isinstance(raw, list) else []
    known = [x for x in items if _num(x.get("dist_mm")) and x["dist_mm"] >= 0]
    have = min((x["dist_mm"] for x in known), default=None)
    out = {"code": "door_front", "label": "문 내림 공간 (제품 앞면부터)", "status": "check",
           "need_mm": requirement["mm"], "have_mm": have, "source": requirement["source"],
           "detail": "공식 문 열림 확보량 또는 실제 전면 장애물 확인이 필요해요"}
    if not requirement["confirmed"]:
        return out
    if have is not None and have+1e-6 < requirement["mm"]:
        return {**out, "status": "blocked", "detail": f"문 앞 {have:g} mm로 공식 {requirement['mm']:g} mm보다 부족해요"}
    if context.get("front_checked") is True and isinstance(raw, list) and len(known) == len(items):
        return {**out, "status": "ok", "detail": f"공식 문 앞 확보량 {requirement['mm']:g} mm 안에 장애물이 없어요. 사람 통행은 별도로 확인해요"}
    return out


def wall_solid_obstacles(room, hidden_walls=(), hidden_openings=()) -> list[dict]:
    """벽의 실제 s/y 구간에서 문·창·열린 개구부를 뺀 solid만 반환한다. 단위 m."""
    out, hidden, gone = [], set(hidden_walls), set(hidden_openings)
    for wall in _get(room, "walls") or []:
        wid = _get(wall, "wall_id")
        if wid in hidden:
            continue
        a, b = _get(wall, "start"), _get(wall, "end")
        length = math.dist(a, b)
        height = _get(_get(wall, "measured"), "height_m") or _get(_get(wall, "scanned"), "height_m")
        if length <= 1e-9 or not _num(height) or height <= 0:
            out.append({"id": wid, "label": "벽 치수 확인 필요"})
            continue
        thickness = _get(wall, "thickness_m") or .1  # 기존 Room 렌더의 벽 두께 기본값과 동일
        u = ((b[0]-a[0])/length, (b[1]-a[1])/length)
        normal = (-u[1], u[0])
        holes, ss, yy = [], {0., length}, {0., height}
        for opening in _get(room, "openings") or []:
            if _get(opening, "wall_id") != wid or _get(opening, "opening_id") in gone:
                continue
            s0 = max(0., _get(opening, "offset_m"))
            s1 = min(length, _get(opening, "offset_m")+_get(opening, "width_m"))
            y0 = max(0., _get(opening, "sill_m") or 0.)
            y1 = min(height, y0+_get(opening, "height_m"))
            if s1 > s0 and y1 > y0:
                holes.append((s0, s1, y0, y1)); ss.update((s0, s1)); yy.update((y0, y1))
        ss, yy = sorted(ss), sorted(yy)
        for s0, s1 in zip(ss, ss[1:]):
            for y0, y1 in zip(yy, yy[1:]):
                s, y = (s0+s1)/2, (y0+y1)/2
                if any(lo <= s <= hi and low <= y <= high for lo, hi, low, high in holes):
                    continue
                poly = [[a[i]+u[i]*s+normal[i]*off for i in (0, 1)] for s, off in (
                    (s0, -thickness/2), (s1, -thickness/2), (s1, thickness/2), (s0, thickness/2))]
                out.append({"id": wid, "label": "벽", "poly": poly, "y0": y0, "y1": y1})
    return out
