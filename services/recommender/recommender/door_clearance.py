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


def dishwasher_installation_checks(product, cab: dict, rule: dict | None, context: dict | None = None) -> list[dict]:
    """DE 저상 가이드의 다리·내고를 검사하고 미확인 시공은 별도 site로 남긴다.

    기존 legacy judge가 반환 checks를 합치면 된다. 사진 rig 각도는 쓰지 않는다.
    context의 toe/leg_lift_mm는 현재 설계/실측 값이고, hose/fixation/toe_clearance는
    {confirmed, verified_by:'technician'} 현장 확인이다. 공사 의향은 확인 근거가 아니다.
    """
    if (_get(product, "category") != "dishwasher" or not isinstance(rule, dict)
            or _get(product, "sku") not in (rule.get("applies_to") or [])):
        return []
    policy = rule.get("dishwasher_site")
    if not isinstance(policy, dict) or not _source(policy.get("guide_source")):
        return []
    from .cabinet import interior
    ctx, parts, inside = context or {}, cab.get("parts") or {}, interior(cab)
    guide = policy["guide_source"]
    manual = policy.get("manual_source")
    toe_ctx = ctx.get("toe") if isinstance(ctx.get("toe"), dict) else None
    toe = toe_ctx.get("h") if toe_ctx is not None else parts.get("toe_kick")
    recess = toe_ctx.get("recess") if toe_ctx is not None else parts.get("toe_recess")
    height, depth = inside.get("h"), inside.get("d")
    nominal, maximum = policy["nominal_toe_mm"], policy["max_toe_mm"]
    base, leg_max = policy["base_height_mm"], policy["leg_max_mm"]
    valid_toe = _num(toe) and toe >= 0
    in_scope = valid_toe and toe <= maximum
    required_lift = max(0, toe-nominal) if in_scope else None
    required_height = base+required_lift if required_lift is not None else None
    out = []

    def emit(code, label, status, need, have, detail, source=None):
        out.append({"code": code, "label": label, "status": status, "need_mm": need,
                    "have_mm": have, "source": source or guide, "detail": detail})

    emit("dw_toe_height", "저상 걸레받이 높이", "ok" if in_scope and toe <= nominal else "check", maximum,
         toe if valid_toe else None,
         "저상 가이드 범위 안이에요. 실제 문·걸레받이 경로는 별도로 확인해요" if in_scope else
         "걸레받이 높이가 없거나 DE 저상 가이드(120mm 이하) 범위 밖이에요. 시공 조건을 다시 확인해요")
    room_status = "check" if required_height is None or not _num(height) else "blocked" if height+1e-6 < required_height else "ok"
    emit("dw_leg_height", "다리 조절 후 필요한 장 내고", room_status, required_height,
         height if _num(height) else None,
         "걸레받이 높이만큼 다리를 올릴 장 내고가 부족해요" if room_status == "blocked" else
         "100mm 초과 걸레받이는 초과량만큼 다리를 올려요. 120mm이면 다리20mm·장 내고835mm 이상이에요")
    actual_lift = ctx.get("leg_lift_mm")
    actual_valid = _num(actual_lift) and actual_lift >= 0
    if required_lift is None or (not actual_valid and required_lift > 0):
        lift_status = "check"
    elif actual_valid and (actual_lift+1e-6 < required_lift or actual_lift > leg_max
                          or (_num(height) and base+actual_lift > height+1e-6)):
        lift_status = "blocked"
    else:
        lift_status = "ok"
    emit("dw_leg_adjustment", "실제 다리 올림", lift_status, required_lift,
         actual_lift if actual_valid else None,
         "공간에 여유가 있다는 이유만으로 실제 다리 조절이 끝난 것으로 보지 않아요. 다리는 본체 치수와 별개예요")
    standard = policy.get("manual_standard_opening_mm") or {}
    known = all(_num(inside.get(a)) for a in standard)
    within = known and all(inside[a] >= bounds.get("min", 0) and (bounds.get("max") is None or inside[a] <= bounds["max"]) for a,bounds in standard.items())
    emit("dw_manual_standard", "정확 모델 설명서의 표준 설치 공간", "ok" if within else "check", None, None,
         "정확 설명서의 표준 설치 공간 안이에요" if within else
         "정확 설명서의 표준 범위와 계열 가이드의 대체시공 범위가 달라요. 대체시공 승인·현재 설치 조건을 확인해요", manual)

    def confirmed(key):
        row = ctx.get(key)
        if isinstance(row, dict) and row.get("verified_by") == "technician":
            return row.get("confirmed")
        return None

    toe_ok = confirmed("toe_clearance")
    emit("dw_toe_recess", "걸레받이 후퇴량·문 경로", "blocked" if toe_ok is False else "ok" if toe_ok is True else "site", None,
         recess if _num(recess) and recess >= 0 else None,
         "저상 일반/높이조절 도면과 실제 문·걸레받이 경로를 확인해요. 다른 모델의 후퇴량 기준을 복사하지 않아요")
    hose_ok = confirmed("hose")
    hose_status = "blocked" if hose_ok is False else "check" if _num(depth) and depth < 600 else "ok" if hose_ok is True else "site"
    emit("dw_hose_space", "급·배수 호스 눌림·연결", hose_status, 600, depth if _num(depth) else None,
         "600mm는 표준 권장 깊이예요. 567~600mm는 호스 눌림 확인, 더 얕은 가이드 대안은 전면 돌출·사전 동의와 정확 모델 시공 확인이 필요해요")
    fixation = confirmed("fixation")
    emit("dw_fixation", "측면·상판 고정 시공", "blocked" if fixation is False else "ok" if fixation is True else "site", None, None,
         "고정할 측판이 보여도 실제 나사 고정·상판 지지 가능 여부는 현장에서 확인해요", manual)
    return out
