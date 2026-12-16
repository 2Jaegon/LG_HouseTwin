"""공식 개방 치수와 주변 공간 비교. 리그의 사진 각도·이동량은 입력으로 쓰지 않는다."""
from __future__ import annotations

import math

from .collide import env, span


def check_motion_space(room, product, pose, *, others=(), hidden=(), base=0.0):
    from .pose import EPS, _nearest_wall, _wall_height, overlaps, product_size, rect

    size = product_size(product)
    if size is None:
        return []
    w, h, d = size
    values = product.install_mm
    lid = values.get("lid_open_height")
    if lid is None or not math.isfinite(lid) or lid <= h*1000:
        return []
    target = base+lid/1000
    footprint = rect(pose.center_xz, pose.yaw_rad-math.pi/2, w, d)
    hidden = set(hidden)
    checks = []

    def block(ref, height):
        checks.append({"code": "lid_open_height", "ref": ref, "verdict": "no_fit",
                       "need_mm": lid, "have_mm": round((height-base)*1000, 1),
                       "label": f"뚜껑 개방 높이 {lid:g} mm를 확보할 수 없어요"})

    visible = room.model_copy(update={"walls": [x for x in room.walls if x.wall_id not in hidden]})
    if visible.walls:
        wall, _ = _nearest_wall(visible, pose.center_xz)
        if _wall_height(wall) < target-EPS:
            block(wall.wall_id, _wall_height(wall))
    for ob in room.objects:
        if ob.object_id in hidden:
            continue
        lo, hi = ob.position[1]-ob.bbox_m.h/2, ob.position[1]+ob.bbox_m.h/2
        poly = rect((ob.position[0], ob.position[2]), ob.yaw_rad, ob.bbox_m.w, ob.bbox_m.d)
        if hi > base+h-EPS and lo < target-EPS and overlaps(footprint, poly):
            block(ob.object_id, lo)
    for ob in others:
        ref = ob.get("placement_id") or ob.get("sku")
        if ref in hidden:
            continue
        lo, hi = span(ob, outer=True)
        e = env(ob)
        poly = rect(tuple(ob["center_xz"]), ob.get("yaw_rad", 0)-math.pi/2,
                    ob["size_m"][0], ob["size_m"][2], left=e["left"], right=e["right"], front=e["front"])
        if hi > base+h-EPS and lo < target-EPS and overlaps(footprint, poly):
            block(ref, lo)
    # 개방 높이 도면만으로 숨은 힌지의 전체 회전 경로를 검증한 것으로 보지 않는다.
    checks.append({"code": "lid_path_unknown", "verdict": "conditional",
                   "label": "뚜껑 개방 높이는 검사했어요. 힌지 경로와 용기 인출은 현장 확인이 필요해요"})
    return checks
