"""공식 개방 치수와 주변 공간 비교. 리그의 사진 각도·이동량은 입력으로 쓰지 않는다."""
from __future__ import annotations

import math

from . import geometry as g
from .collide import env, span
from .fit import opens_upward


def check_motion_space(room, product, pose, *, others=(), hidden=(), base=0.0):
    from .pose import EPS, _nearest_wall, _wall_height, overlaps, product_size, rect

    size = product_size(product)
    if size is None:
        return []
    w, h, d = size
    values = product.install_mm
    checks = []
    if values.get("installation_profile_unconfirmed") == 1:
        checks.append({"code": "installation_profile_unconfirmed", "verdict": "conditional",
                       "label": "설치가이드와 일반 설명서의 적용 프로필·기준면을 현장에서 확인해 주세요"})
    lid = values.get("lid_open_height")
    lid = lid if lid is not None and math.isfinite(lid) and lid > h*1000 else None
    if lid is None and opens_upward(product):
        checks.append({"code": "lid_path_unknown", "verdict": "conditional",
                       "label": "뚜껑 개방 높이와 힌지·인출 경로는 확인이 필요해요"})
    ow, od = values.get("open_width"), values.get("open_depth")
    envelope = all(v is not None and math.isfinite(v) and v > 0 for v in (ow, od))
    if lid is None and not envelope:
        return checks
    target = base+lid/1000 if lid else None
    footprint = rect(pose.center_xz, pose.yaw_rad-math.pi/2, w, d)
    hidden = set(hidden)

    def block(ref, height):
        have = round(max(0, height-base)*1000, 1)
        short = round(lid-have, 1)
        checks.append({"code": "lid_open_height", "ref": ref, "verdict": "no_fit",
                       "need_mm": lid, "have_mm": have, "short_mm": short,
                       "direction": "top", "basis": "official",
                       "label": f"뚜껑을 열 위 공간이 {short:g} mm 부족해요 (현재 {have:g} / 필요 {lid:g} mm)"})

    visible = room.model_copy(update={"walls": [x for x in room.walls if x.wall_id not in hidden]})
    if visible.walls and lid:
        wall, _ = _nearest_wall(visible, pose.center_xz)
        if _wall_height(wall) > 0 and _wall_height(wall) < target-EPS:
            block(wall.wall_id, _wall_height(wall))
    obstacles = []
    from .door_clearance import wall_solid_obstacles
    obstacles.extend(wall_solid_obstacles(room, hidden))
    for ob in room.objects:
        if ob.object_id in hidden:
            continue
        lo, hi = ob.position[1]-ob.bbox_m.h/2, ob.position[1]+ob.bbox_m.h/2
        poly = rect((ob.position[0], ob.position[2]), ob.yaw_rad, ob.bbox_m.w, ob.bbox_m.d)
        obstacles.append({"id": ob.object_id, "poly": poly, "y0": lo, "y1": hi})
        if lid and hi > base+h-EPS and lo < target-EPS and overlaps(footprint, poly):
            block(ob.object_id, lo)
    for ob in others:
        ref = ob.get("placement_id") or ob.get("sku")
        if ref in hidden:
            continue
        lo, hi = span(ob, outer=True)
        e = env(ob)
        poly = rect(tuple(ob["center_xz"]), ob.get("yaw_rad", 0)-math.pi/2,
                    ob["size_m"][0], ob["size_m"][2], left=e["left"], right=e["right"], front=e["front"])
        obstacles.append({"id": ref, "poly": poly, "y0": lo, "y1": hi})
        if lid and hi > base+h-EPS and lo < target-EPS and overlaps(footprint, poly):
            block(ref, lo)
    # 개방 높이 도면만으로 숨은 힌지의 전체 회전 경로를 검증한 것으로 보지 않는다.
    if lid:
        checks.append({"code": "lid_path_unknown", "verdict": "conditional",
                       "label": "뚜껑 개방 높이는 검사했어요. 힌지 경로와 용기 인출은 현장 확인이 필요해요"})
    if envelope:
        right = values.get("opening_right")
        if right in (0, 1):
            from .gaps import _clip
            extra = max(0, ow/1000-w)
            forward = max(0, od/1000-d)
            angle = pose.yaw_rad
            u, f = (math.sin(angle), -math.cos(angle)), (math.cos(angle), math.sin(angle))
            opened = rect(pose.center_xz, angle-math.pi/2, w, d,
                          left=extra if right == 0 else 0, right=extra if right == 1 else 0, front=forward)
            for ob in obstacles:
                if any(key not in ob for key in ("y0", "y1", "poly")):
                    checks.append({"code": "open_geometry_unknown", "ref": ob.get("id"), "verdict": "conditional",
                                   "label": "벽·장애물 치수가 없어 개방 공간을 모두 확인할 수 없어요"})
                    continue
                if ob["y1"] > base+EPS and ob["y0"] < base+h-EPS and overlaps(opened, ob["poly"]):
                    check = {"code": "open_envelope", "ref": ob["id"], "verdict": "no_fit", "basis": "official",
                             "label": f"공식 열린 외곽 {ow:g} × {od:g} mm 확보 범위에 장애물이 있어요"}
                    local = [(g.dot(delta, u), g.dot(delta, f))
                             for delta in (g.sub(q, pose.center_xz) for q in ob["poly"])]
                    strip = _clip(local, 1, -d/2, d/2+forward)
                    sign = 1 if right else -1
                    lateral = [sign*q[0] for q in strip]
                    if extra > EPS and lateral and max(lateral) > w/2+EPS:
                        have = round(max(0, min(lateral)-w/2)*1000, 1)
                        need = round(extra*1000, 1)
                        if have < need:
                            short = round(need-have, 1)
                            direction, label = ("right", "오른쪽") if right else ("left", "왼쪽")
                            check.update(direction=direction, have_mm=have, need_mm=need, short_mm=short,
                                         label=f"문을 열 {label} 공간이 {short:g} mm 부족해요 (현재 {have:g} / 필요 {need:g} mm)")
                    checks.append(check)
        checks.append({"code": "open_path_unknown", "verdict": "conditional",
                       "label": "열린 전체 외곽과 숨은 힌지·서랍의 실제 이동 경로는 별도로 확인해 주세요"})
    return checks
