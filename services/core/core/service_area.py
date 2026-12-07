"""주방 전체 영역: 쓸 벽 고르기와 그 앞 스캔 가구 '유지/치우기' (docs/builtin-layout/PROGRESS.md 2026-12-04 ①).

- 기본은 스캔 가구를 그대로 두고 계산한다 (service_plans). 거기서 서로 다른 형태가 3개가 안 되면,
  치울 수 있는 스캔 가구를 모두 숨긴 사본에서 다시 해 보고, 된 안이 실제로 겹치는 가구만 '치울 것'으로 짚는다.
  짚은 것만 숨겨서 한 번 더 판정해 통과한 안만 clear_plans로 준다 (어림값으로 된다고 말하지 않는다).
- 치우기는 숨기기다: spec.clear_objects → _try_spec이 사본의 hidden_objects에 넣는다. 적용하면 그대로 저장, 되돌리기는 '가구 치우기'.
- 놓아 둔 가구·가전(placements)과 계속 쓰는 기존 가전은 치우기 대상이 아니다 (지금처럼 겹침으로 막힌다).
"""
from __future__ import annotations

import copy
import math

from .service_groups import OBJECT_KO

FRONT_M = 1.2            # 벽에서 이 거리 안에 걸친 스캔 가구를 '주방 벽 앞' 목록에 올린다
CLEAR_MARGINS = (0.0, 0.6, 1.2)  # 새 장·가전 둘레를 이만큼 넓혀 겹치는 가구를 짚고, 짚은 것만 숨겨 다시 판정한다
MAX_CLEAR_TRIES = 48     # 치우면 되는 안을 찾는 판정 횟수 상한
KITCHENISH = {"storage", "refrigerator", "stove", "sink", "oven", "dishwasher"}  # 주방에 있던 스캔 가구 (마지막에 되돌려 본다)
MAX_SHAPES = 3           # 보여 줄 서로 다른 형태 수 (기본 안 + 치우면 되는 안)


def _box(cx: float, cz: float, w: float, d: float, yaw: float, pad: float = 0.0) -> tuple[float, float, float, float]:
    c, s = abs(math.cos(yaw)), abs(math.sin(yaw))
    hx, hz = c * w / 2 + s * d / 2 + pad, s * w / 2 + c * d / 2 + pad
    return cx - hx, cz - hz, cx + hx, cz + hz


def _hit(a, b) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def _seg_box_dist(p, q, b) -> float:
    """선분 pq와 상자 b 사이 거리 (벽 길이를 잘게 나눠 잰다. 목록 고르기용이라 이 정도면 된다)."""
    best = math.inf
    for i in range(41):
        t = i / 40
        x, z = p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t
        dx, dz = max(b[0] - x, 0, x - b[2]), max(b[1] - z, 0, z - b[3])
        best = min(best, math.hypot(dx, dz))
    return best


class AreaMixin:
    def _obj_box(self, o, pad: float = 0.0):
        return _box(o.position[0], o.position[2], o.bbox_m.w, o.bbox_m.d, o.yaw_rad, pad)

    def _area_check_clear(self, room, clear: list[str]) -> None:
        from .service import NotFound
        known = {o.object_id for o in room.objects}
        miss = [i for i in clear if i not in known]
        if miss:
            raise NotFound(f"가구 없음: {', '.join(miss)}")

    def _area_walls(self, room, picked: list[str] | None, wall_id: str) -> list[str]:
        ids = {w.wall_id for w in room.walls}
        return sorted((set(picked or []) & ids) | {wall_id})

    def _area_free(self, room, p0: dict, clear: list[str]) -> list:
        hidden = set(p0["scene_state"].get("hidden_objects") or [])
        return [o for o in room.objects if o.object_id not in hidden and o.object_id not in clear]

    def _new_boxes(self, p0: dict, q: dict, pad: float) -> list:
        old = {x["placement_id"] for x in p0["scene_state"]["placements"]}
        out = []
        for x in q["scene_state"]["placements"]:
            if x["placement_id"] in old or not x.get("size_m") or not x.get("center_xz"):
                continue
            w, _, d = x["size_m"]
            # 장·가전은 yaw가 벽 yaw(벽이 x축이면 π/2)일 때 폭이 벽을 따른다. 스캔 가구(yaw 0 = 폭이 x축)와 π/2 차이
            out.append(_box(x["center_xz"][0], x["center_xz"][1], w, d, (x.get("yaw_rad") or 0.0) - math.pi / 2, pad))
        return out

    def _clear_plans(self, room, p0: dict, failed: list[dict], apps: dict, clear: list[str], have: set[str], try_plan):
        """막힌 배치안 중 스캔 가구를 치우면 되는 안. 돌려줌: [(got, 치울 가구 목록)] (형태마다 하나, 치울 것이 적은 것 먼저).
        1) 다 숨기고 되는지 본다 2) 새 장·가전과 겹치는 가구만 짚는다 3) 짚은 것 중 남겨 둬도 되는 것은 하나씩 되돌린다
        (다 숨기면 장이 벽 끝까지 이어져 거실장까지 치우라고 하게 된다. 남겨 두면 장이 그 앞에서 멈춘다)."""
        free = self._area_free(room, p0, clear)
        if not free or len(have) >= MAX_SHAPES:
            return []
        out, tries = {}, [0]

        def ok(spec, objs):
            if tries[0] >= MAX_CLEAR_TRIES:
                return None
            tries[0] += 1
            got, _ = try_plan(room, p0, {**copy.deepcopy(spec), "clear_objects": clear + [o.object_id for o in objs]}, apps)
            return got

        for spec in failed:
            if spec["layout"] in have or spec["layout"] in out or len(have) + len(out) >= MAX_SHAPES:
                continue
            wide = ok(spec, free)
            if not wide:
                continue
            for pad in CLEAR_MARGINS:
                boxes = self._new_boxes(p0, wide["q"], pad)
                need = [o for o in free if any(_hit(self._obj_box(o), b) for b in boxes)]
                got = ok(spec, need) if need else None
                if got:
                    break
            if not got:
                continue
            # 주방 가구가 아닌 것(거실장·소파 등)부터 남겨 둘 수 있는지 본다
            for o in sorted(need, key=lambda o: (o.category in KITCHENISH, o.object_id)):
                rest = [x for x in need if x is not o]
                again = ok(spec, rest) if rest else None
                if again:
                    need, got = rest, again
            out[spec["layout"]] = (got, need)
        return sorted(out.values(), key=lambda g: len(g[1]))

    def _area_items(self, room, p0: dict, walls: list[str], clear: list[str], blocks: dict[str, int]) -> list[dict]:
        """주방 벽 앞(FRONT_M 안)에 있거나 배치안을 막는 스캔 가구, 그리고 이미 치우기로 고른 가구."""
        segs = [(w.start, w.end) for w in room.walls if w.wall_id in walls]
        hidden = set(p0["scene_state"].get("hidden_objects") or [])
        out = []
        for o in room.objects:
            if o.object_id in hidden and o.object_id not in clear:
                continue  # 이미 '가구 치우기'로 숨긴 것
            near = any(_seg_box_dist(a, b, self._obj_box(o)) <= FRONT_M for a, b in segs)
            n = blocks.get(o.object_id, 0)
            if near or n or o.object_id in clear:
                out.append({"id": o.object_id, "category": o.category, "label": OBJECT_KO.get(o.category, o.category),
                            "cleared": o.object_id in clear, "blocks": n})
        return sorted(out, key=lambda i: (-i["blocks"], i["id"]))
