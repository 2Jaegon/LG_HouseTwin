"""하우니 스타일·사진 → 상세 가구 조합·교체 (docs/hauni-furniture-style/PLAN.md).

말로 꾸미기와 하우니와 설계하기가 같은 길을 쓴다: assist → _furniture_turn → 제안(ops) → 미리 보기 / 적용.
- 후보는 사용자가 만든 상세 가구(furniture2 특징표)뿐이다. 예전 늘이는 가구, LG 가전은 더하지도 바꾸지도 않는다.
- 선택한 영역 안의 움직일 수 있는 가구만 바꾼다. 고정한 것, '그대로'라고 한 것, 상세 모델이 없는 종류는 까닭과 함께 둔다.
- 후보 순서: ① 영역 안·벽·겹침 판정(_judge) ② 문·서랍·앉는 앞 공간과 통로 ③ 사진·요청과 비슷한 정도. 모델을 줄이지 않는다.
- 미리 보기는 저장하지 않는다. 적용은 최신 장면으로 다시 확인한 뒤 한 번에 저장하고 되돌리기 한 번(asm_history)으로 돌아간다.
"""
from __future__ import annotations

import copy
import json
from collections import Counter
import math
import re
from functools import lru_cache

from recommender import furniture_style as fs
from recommender.areas import PURPOSES, kind_of
from recommender.furniture_request import read as read_ask
from recommender.light_policy import _circle, _shape as light_shape
from recommender.pendant import canopy_points
from recommender.pose import Pose, can_sit, inside_room, overlaps, rect
from recommender.styles import STYLES

from .accounts import Conflict
from .ai_products import categories_requested
from .combos import detect_purpose
from .decor import DECOR, PREFIX, decor_product, is_flat
from .furniture2 import CATALOG as F2_CATALOG
from .kitchen_area import foot, in_poly, polygon_inside, room_outlines
from .service_area_design import object_placement
from .service_furniture_review import apply_review, review_items

# 바꾸고 더하는 차례: 기준 가구(소파·식탁·아일랜드)를 먼저 놓아야 테이블·의자 자리를 정한다
ORDER = ("sofa", "dining_table", "island", "coffee_table", "armchair", "chair", "tv_console", "storage")
ANCHORS = {"sofa", "dining_table", "island"}
SINGLE = {"sofa", "coffee_table", "tv_console", "dining_table", "island"}  # 한 영역에 하나: 기존 것을 둔 채 새것을 더하지 않는다
CATEGORY_KO = fs.CATEGORY_KO
SCAN_TO = {"sofa": "sofa", "chair": "chair", "seat": "armchair", "storage": "storage", "shelf": "storage",
           "bookcase": "storage", "dresser": "storage", "cabinet": "storage", "tvstand": "tv_console"}
OLD_TO = {"sofa": "sofa", "coffee": "coffee_table", "table": "dining_table", "chair": "chair", "tvstand": "tv_console",
          "storage": "storage", "shelf": "storage", "dresser": "storage", "islandtable": "dining_table"}
NO_MODEL = {"bed": "침대", "desk": "책상", "wardrobe": "장롱", "tallcab": "키큰장"}
KITCHEN_FIXED = {"cabinet", "storage", "sink", "stove", "oven", "dishwasher", "refrigerator", "washer", "dryer"}  # 주방 영역의 스캔 장·설비 (RoomPlan은 하부장도 storage)
SEEN_NO_MODEL = {"pendant": "펜던트 조명"}
DEFAULT_ADDS = {"living": ("sofa", "coffee_table", "armchair"), "dining": ("dining_table", "chair")}
EMPTY_ROOM = "__empty_room__"
EMPTY_ROOM_ADDS = {**DEFAULT_ADDS, "kitchen": DEFAULT_ADDS["dining"],
                   "bedroom": ("storage",), "study": ("storage", "armchair")}
DINING_PENDANTS = {"nordic": "globe1", "modern": "linear1", "hotel": "pebble6",
                   "french_classic": "bell2", "minimal": "saucer1"}
LOW_STORAGE_M = .75     # 이보다 낮고 넓은 스캔 수납장은 거실장(TV장)으로 본다
COFFEE_MAX_H_M = .55    # 스캔 테이블: 이보다 낮으면 소파 테이블, 높으면 식탁
USE_FRONT_M = {"sofa": .6, "armchair": .45, "dining_table": .6, "island": .9, "tv_console": .3, "storage": .3}
DOOR_FRONT_M = .6       # 문·서랍이 있는 장 앞 (카탈로그 clearanceGuideMm.front가 더 크면 그 값)
TABLE_GAP_M = (.40, .45, .35, .50)  # 소파 앞 낮은 테이블과 소파 사이
SIDE_GAP_M = .30        # 암체어와 테이블 사이
SHIFTS_M = (0, .1, -.1, .2, -.2, .3, -.3, .45, -.45, .6, -.6)  # 기존 자리에서 벽을 따라 비켜 보기
PASSAGE_M = (.9, 1.0, 1.1, 1.2)  # 아일랜드와 장 줄 사이 통로
PARTNERS = {"sofa": {"coffee_table", "armchair"}, "armchair": {"coffee_table", "sofa"}, "dining_table": {"chair"}}
ALL_WORDS = re.compile(r"가구\s*(까지|도|를\s*(다|전부|모두)|전부|모두|다\s)")
TRIES = 6               # 분류마다 볼 후보 모양 수


@lru_cache(maxsize=1)
def _assets() -> dict[str, dict]:
    """카탈로그에서 sku → 문 열림 앞 공간(clearanceGuideMm.front, m)과 카드 썸네일(웹 경로)."""
    try:
        assets = json.loads(F2_CATALOG.read_text(encoding="utf-8")).get("assets") or []
    except (OSError, ValueError):
        return {}
    return {f"{PREFIX}{a['id']}": {"front": float((a.get("clearanceGuideMm") or {}).get("front") or 0) / 1000,
                                   "thumb": f"models/furniture2/{a['thumbnail']}" if a.get("thumbnail") else None}
            for a in assets}


def _front(yaw: float) -> tuple[float, float]:
    return math.cos(yaw), math.sin(yaw)


def _side(yaw: float) -> tuple[float, float]:
    return math.sin(yaw), -math.cos(yaw)


def _strip(c, yaw, w, d, depth, back=False):
    """본체 앞(뒤) depth m 띠."""
    nx, nz = _front(yaw)
    k = -1 if back else 1
    m = d / 2 + depth / 2
    return rect((c[0] + k * nx * m, c[1] + k * nz * m), yaw - math.pi / 2, w, depth)


class FurnitureStyleMixin:
    def design_furniture_targets(self, pid: str, zone_id: str) -> list[dict]:
        from .hauni_scoped_furniture import targets
        return targets(self, self.get_room(pid), self.get_project(pid), self.get_zone(pid, zone_id))

    def design_furniture_plan(self, pid: str, zone_id: str, operations: list[dict], style: str | None = None,
                              *, finishes: dict | None = None, alternative: bool = False) -> dict:
        from .hauni_scoped_furniture import plan
        return plan(self, pid, zone_id, operations, style, finishes, alternative)

    # ---- 대화에서 들어오는 길 ----
    def _furniture_turn(self, pid: str, prompt: str, photo: tuple | None, design: dict | None) -> dict | None:
        """가구를 고르거나 바꾸는 말이면 제안을, 아니면 None (예전 길). 색·마감만은 늘 예전 길."""
        if "#" in (prompt or ""):
            return None  # '#번호'로 콕 집은 대상은 _target_turn
        ask = read_ask(prompt)
        if ask["scope"] == "finish":
            return None
        d = design or {}
        zone = self._fs_zone(pid, d.get("zone_id"))
        kitchen = (zone or {}).get("purpose") == "kitchen" or (zone is None and d.get("scope") == "kitchen")
        styled = bool(ask["style"]["words"])
        if photo is None and d.get("area_first") and not (ask["furniture"] or ask["only"]):
            if kitchen or not d.get("zone_id") or not styled:
                return None  # 일반 영역 선택과 주방 스타일 요청은 설계 초안에서 처리한다.
        whole = ask["furniture"] and not ask["only"] and ALL_WORDS.search(prompt or "") is not None
        empty_fill = False
        mood_request = styled and re.search(r"분위기|느낌|스타일|톤", prompt) and re.search(r"해\s*줘|하고 싶|원해|좋겠", prompt)
        if photo is None and (ask["decorate"] or ask["furniture"] or mood_request) and not categories_requested(prompt):
            room, project = self.get_room(pid), self.get_project(pid)
            if zone is None and not d.get("zone_id"):
                zones = self.list_zones(pid)
                purpose = ("dining" if re.search(r"다이닝|식당|식탁", prompt) else
                           detect_purpose(prompt, [], []))
                named = [z for z in zones if z.get("name") and z["name"] in prompt]
                matching = [z for z in zones if z.get("purpose") == purpose]
                if len(named) == 1:
                    zone = named[0]
                elif re.search(r"거실|소파|쇼파|주방|부엌|키친|식당|식탁|다이닝|침실|서재", prompt) and len(matching) == 1:
                    zone = matching[0]
                elif len(zones) == 1:
                    zone = zones[0]
                elif not zones:
                    zone = self._fs_whole_room(room, purpose)
            empty_fill = bool(zone and self._fs_empty(room, project, zone["polygon_m"]))
            if not empty_fill and not d.get("zone_id"):
                zone = None  # leave ordinary requests to their original route
        if not empty_fill:
            if ask["only"] == ["light"]:
                return None
            if photo is not None:
                if not d.get("area_first"):
                    return None
                if not (ask["furniture"] or (ask["decorate"] and not kitchen)):
                    if ask["scope"] is None and zone is not None and not kitchen:
                        return self._fs_needs_scope(zone)
                    return None
            elif design is None:
                if not (ask["only"] or (ask["furniture"] and styled)):
                    return None
            else:
                if kitchen and not ask["furniture"]:
                    return None  # 주방 스타일 말은 주방 마감·설계 흐름
                if not (ask["only"] or whole or (styled and (ask["decorate"] or ask["furniture"]))):
                    return None
        if zone is None:
            return {"type": "furniture_style", "status": "needs_zone",
                    "message": "3D 화면에서 꾸밀 영역을 눌러 주세요. 고르면 이어서 만들게요."}
        seen, note = None, ""
        if photo is not None:
            seen = self._read_furniture_photo(photo, prompt)
            if seen is None:
                if not styled:
                    return {"type": "furniture_style", "status": "unreadable", "zone_id": zone["zone_id"],
                            "message": "사진을 읽지 못했어요. 잠시 뒤 다시 보내거나 원하는 스타일을 말로 적어 주세요."}
                note = "사진을 읽지 못해 말씀하신 스타일로 골랐어요. "
            elif (want := self._fs_other_room(zone, seen)) is not None:
                return self._fs_needs_room(pid, zone, want)
        out = self.furniture_style_plan(pid, zone["zone_id"], ask, seen, zone=zone, empty_fill=empty_fill)
        out["message"] = note + out["message"]
        return {"type": "furniture_style", "status": "ready" if out["proposals"] else "none", **out}

    def _fs_zone(self, pid: str, zid: str | None) -> dict | None:
        if not zid:
            return None
        from .service import NotFound
        try:
            return self.get_zone(pid, zid)
        except NotFound:
            return None

    @staticmethod
    def _fs_whole_room(room, purpose="living"):
        floors = room.floors or ([room.floor] if room.floor else [])
        if len(floors) == 1 and len(floors[0]) >= 3:
            return {"zone_id": EMPTY_ROOM, "purpose": purpose, "polygon_m": floors[0]}
        return None

    @staticmethod
    def _fs_empty(room, project, poly):
        ss = project["scene_state"]
        hidden = set(ss.get("hidden_objects") or ())
        if any(o.object_id not in hidden and o.category not in {"wall", "floor", "ceiling", "door", "window"}
               and in_poly((o.position[0], o.position[2]), poly) for o in room.objects):
            return False
        return not any(x.get("center_xz") and in_poly(tuple(x["center_xz"]), poly) for x in ss["placements"])

    @staticmethod
    def _fs_other_room(zone: dict, seen: dict) -> str | None:
        """주방 사진을 주방이 아닌 영역에(또는 거실 사진을 주방 영역에) 보냈으면 사진의 방. 거실에 아일랜드를 넣지 않게."""
        want, have = seen.get("room"), kind_of(zone.get("purpose"))
        if want not in ("kitchen", "living") or have in (None, "other") or (want == "kitchen") == (have == "kitchen"):
            return None
        return want

    def _fs_needs_room(self, pid: str, zone: dict, want: str) -> dict:
        ko = PURPOSES[want]
        has = any(kind_of(z.get("purpose")) == kind_of(want) for z in self.list_zones(pid))
        return {"type": "furniture_style", "status": "needs_zone", "zone_id": zone["zone_id"], "want": want,
                "message": f"{ko} 사진이에요. 3D 화면에서 {ko} 영역을 눌러 주세요. 고르면 이어서 만들게요."
                           + ("" if has else f" {ko} 영역이 없으면 '영역·설비'에서 먼저 만들어 주세요.")}

    @staticmethod
    def _fs_needs_scope(zone: dict) -> dict:
        return {"type": "furniture_style", "status": "needs_scope", "zone_id": zone["zone_id"],
                "message": "사진에서 색만 가져올까요, 가구까지 바꿀까요?",
                "choices": [{"label": "색만 바꾸기", "say": "사진처럼 색만 바꿔줘"},
                            {"label": "가구까지 바꾸기", "say": "사진처럼 가구까지 바꿔줘"}]}

    def _read_furniture_photo(self, photo: tuple, prompt: str | None) -> dict | None:
        import base64
        from . import ai_furniture
        mime, b64 = photo
        try:
            return ai_furniture.validate(ai_furniture.observe(base64.b64decode(b64), mime, request=prompt))
        except (ai_furniture.FurnitureAIUnavailable, ai_furniture.FurnitureAIFailed, ValueError):
            return None

    # ---- 제안 만들기 ----
    def furniture_style_plan(self, pid: str, zone_id: str, ask: dict, seen: dict | None = None,
                             *, zone: dict | None = None, empty_fill: bool = False) -> dict:
        room, p = self.get_room(pid), self.get_project(pid)
        zone = zone or self.get_zone(pid, zone_id)
        if empty_fill and not self._fs_empty(room, p, zone["polygon_m"]):
            raise Conflict("그 사이 공간에 가구나 가전이 생겼어요. 다시 요청해 주세요")
        poly, purpose = zone["polygon_m"], zone.get("purpose")
        traits = fs.load()
        targets, kept = self._fs_targets(room, p, poly, purpose)
        slots, skipped = self._fs_slots(room, p, poly, targets, purpose, ask, seen, empty_fill)
        kept += skipped
        proposals, keys, not_changed = [], set(), None
        for look in self._fs_looks(ask, seen):
            prop = self._fs_compose(room, p, poly, slots, targets, look, seen, traits, ask, empty_fill)
            changed = {o.get("object_id") or o.get("placement_id") for o in prop["ops"] if o["op"] in ("hide", "remove")}
            not_changed = prop["kept"] if not_changed is None else [k for k in not_changed if k["id"] not in changed]
            if prop["ops"] and prop["key"] not in keys:
                keys.add(prop["key"])
                proposals.append(prop)
        seen_ids = {k["id"] for k in kept}
        kept += [k for k in (not_changed or []) if k["id"] not in seen_ids and all(
            k["id"] not in {o.get("object_id") or o.get("placement_id") for o in pr["ops"]} for pr in proposals)]
        missing = [f"{SEEN_NO_MODEL[k]}: 상세 모델이 없어 넣지 않았어요"
                   for k in dict.fromkeys(o["kind"] for o in (seen or {}).get("objects") or []) if k in SEEN_NO_MODEL]
        for pr in proposals:
            pr.pop("key", None)
            pr["left_out"] += missing
        return {"zone_id": zone_id, "proposals": proposals, "kept": kept, "seen": self._fs_seen_text(seen),
                "message": self._fs_message(ask, seen, proposals, kept, empty_fill),
                "unknowns": list((seen or {}).get("unknowns") or [])}

    def _fs_movable(self, room, p: dict, poly) -> dict:
        """영역 안 움직일 수 있는 가구 (review_items의 거르기 그대로). 영역은 손으로 그린 것이라 가운데가 영역 안이면
        그 영역 것으로 본다: 뒷면이 영역 변에 딱 붙은 소파를 '영역 밖'으로 보면 기존 소파를 둔 채 하나를 더 넣게 된다."""
        pts = [tuple(q) for w in room.walls for q in (w.start, w.end)] + [tuple(q) for q in poly]
        x0, x1 = min(q[0] for q in pts) - 5, max(q[0] for q in pts) + 5
        z0, z1 = min(q[1] for q in pts) - 5, max(q[1] for q in pts) + 5
        items = review_items(self, room, p, [[x0, z0], [x1, z0], [x1, z1], [x0, z1]])
        return {i: it for i, it in items.items()
                if in_poly(tuple(it["source"]["center_xz"] if it["placement"] else object_placement(it["source"])["center_xz"]), poly)}

    def _fs_counts(self, room, scene: dict, poly) -> Counter:
        """영역 안에 보이는 가구 분류별 개수 (고정한 것 포함, 가운데 기준)."""
        ss = scene["scene_state"]
        hidden = set(ss.get("hidden_objects") or [])
        out = Counter(self._fs_scan_cat(o) for o in room.objects
                      if o.object_id not in hidden and in_poly(tuple(object_placement(o)["center_xz"]), poly))
        out.update(self._fs_placement_cat(x) for x in ss["placements"] if x.get("center_xz") and in_poly(tuple(x["center_xz"]), poly))
        out.pop(None, None)
        return out

    def _fs_present(self, room, scene: dict, poly) -> set[str]:
        return set(self._fs_counts(room, scene, poly))

    def _fs_targets(self, room, p: dict, poly, purpose: str | None = None) -> tuple[list[dict], list[dict]]:
        """영역 안 가구: 바꿀 수 있는 것(targets)과 고정이라 두는 것(kept). 주방의 스캔 장·설비는 주방 설계 몫이라 둔다."""
        ss = p["scene_state"]
        movable = self._fs_movable(room, p, poly)
        targets, kept = [], []
        for i, it in movable.items():
            src = it["source"]
            if purpose == "kitchen" and not it["placement"] and src.category.lower() in KITCHEN_FIXED:
                kept.append({"id": i, "label": "주방 장·설비", "reason": "주방 장·설비는 주방 설계에서 바꿔요"})
                continue
            if it["placement"]:
                cat, variant = self._fs_placement_cat(src), fs.variant_of(fs.load(), src.get("sku"))
                c, size, yaw = src["center_xz"], src["size_m"], src.get("yaw_rad") or 0.0
                raw = {"center_xz": list(c), "yaw_rad": yaw}
            else:
                cat, variant = self._fs_scan_cat(src), None
                q = object_placement(src)
                c, size, yaw = q["center_xz"], q["size_m"], q["yaw_rad"]
                raw = {"center_xz": [round(c[0], 4), round(c[1], 4)], "yaw_rad": round(yaw, 6)}
                yaw = self._fs_facing(room, c, yaw, size[2])
            targets.append({"id": i, "placement": it["placement"], "category": cat, "label": CATEGORY_KO.get(cat) or it["label"],
                            "variant": variant, "center_xz": list(c), "yaw_rad": yaw, "size_m": list(size), "expect": raw,
                            "no_model": self._fs_no_model(src, it["placement"])})
        locked = set(ss.get("locked") or ())
        for entry in (ss.get("home") or {}).get("owned") or []:
            if entry.get("keep") or entry.get("locked"):
                locked.update(entry[k] for k in ("object_id", "placement_id") if entry.get(k))
        for o in room.objects:
            if o.object_id in locked and o.object_id not in movable and self._fs_scan_cat(o) \
                    and in_poly(tuple(object_placement(o)["center_xz"]), poly):
                kept.append({"id": o.object_id, "label": self._thing(room, p, o.object_id)["label"], "reason": "고정해 둔 가구라 그대로 둬요"})
        for x in ss["placements"]:
            if x["placement_id"] in locked and self._fs_placement_cat(x) and x.get("size_m") \
                    and in_poly(tuple(x["center_xz"]), poly):
                kept.append({"id": x["placement_id"], "label": DECOR.get((x.get("sku") or "").removeprefix(PREFIX), {}).get("label", "가구"),
                             "reason": "고정해 둔 가구라 그대로 둬요"})
        return targets, kept

    @staticmethod
    def _fs_scan_cat(o) -> str | None:
        c = o.category.lower()
        if c == "table":
            return "coffee_table" if o.bbox_m.h < COFFEE_MAX_H_M else "dining_table"
        if c == "storage" and o.bbox_m.h <= LOW_STORAGE_M and o.bbox_m.w >= 1.0:
            return "tv_console"
        return SCAN_TO.get(c)

    @staticmethod
    def _fs_placement_cat(x: dict) -> str | None:
        sku = x.get("sku") or ""
        if not sku.startswith(PREFIX):
            return None
        kind = sku.removeprefix(PREFIX)
        d = DECOR.get(kind) or {}
        return d.get("v2_category") if d.get("line") == "v2" else OLD_TO.get(kind)

    @staticmethod
    def _fs_no_model(src, placement: bool) -> str | None:
        kind = (src.get("sku") or "").removeprefix(PREFIX) if placement else src.category.lower()
        return NO_MODEL.get(kind)

    @staticmethod
    def _fs_facing(room, c, yaw: float, d: float) -> float:
        """스캔 가구 앞쪽: 등이 가까운 벽을 향하게 (스캔 방향이 뒤집혀 있으면 돌린다)."""
        from recommender import geometry as g
        nx, nz = _front(yaw)
        segs = [(tuple(w.start), tuple(w.end)) for w in room.walls]
        if not segs:
            return yaw
        near = lambda q: min(g.point_segment_distance(q, a, b) for a, b in segs)  # noqa: E731
        back, front = near((c[0] - nx * d / 2, c[1] - nz * d / 2)), near((c[0] + nx * d / 2, c[1] + nz * d / 2))
        return yaw + math.pi if front + .05 < back else yaw

    def _fs_slots(self, room, p, poly, targets, purpose, ask, seen, empty_fill=False) -> tuple[list[dict], list[dict]]:
        """바꿀 자리(replace)와 더할 자리(add). 더하는 것은 사진에 보인 것, 사진이 없으면 그 공간의 기본 몇 가지."""
        slots, kept = [], []
        seen_kinds = [o["kind"] for o in (seen or {}).get("objects") or [] if o["kind"] in ORDER]
        keep, only = set(ask["keep"]), set(ask["only"])
        if "table" in keep:
            keep |= {"coffee_table", "dining_table"}
        if "table" in only:
            only |= {"coffee_table"} if purpose == "living" else {"dining_table"}
        for t in targets:
            cat = t["category"]
            why = None
            if t["no_model"]:
                why = f"{t['no_model']}은 상세 모델이 없어 그대로 둬요"
            elif cat is None:
                why = "바꿀 상세 모델이 없는 종류라 그대로 둬요"
            elif cat in keep:
                why = "말씀대로 그대로 둬요"
            elif only and cat not in only:
                why = "말씀하신 가구만 바꿔요"
            elif seen is not None and not only and cat not in seen_kinds:
                why = "사진에 없는 가구라 그대로 둬요"
            if why:
                kept.append({"id": t["id"], "label": t["label"], "reason": why})
            elif cat == "chair" and (group := next((s for s in slots if s["cat"] == "chair" and s["mode"] == "replace"), None)):
                group["group"].append(t)  # 의자는 식탁 둘레에 한꺼번에 다시 놓는다 (하나씩 바꾸면 남은 옛 의자와 겹친다)
            else:
                slots.append({"mode": "replace", "cat": cat, "target": t, "group": [t]})
        if empty_fill or not only:
            have = {t["category"] for t in targets} | (self._fs_present(room, p, poly) & SINGLE)
            if empty_fill:
                wanted = [cat for cat in ORDER if cat in only] if only else EMPTY_ROOM_ADDS.get(purpose, ())
            else:
                wanted = seen_kinds if seen is not None else DEFAULT_ADDS.get(purpose, ())
            if purpose == "kitchen" and any(x.get("island") and x.get("cab") and polygon_inside(foot(x), poly, tol=.05)
                                            for x in p["scene_state"]["placements"]):
                wanted = [c for c in wanted if c != "island"]  # 주방 설계에 아일랜드가 이미 있다
            for cat in dict.fromkeys(wanted):
                if cat not in have and cat not in keep:
                    slots.append({"mode": "add", "cat": cat})
        slots.sort(key=lambda s: ORDER.index(s["cat"]))
        return slots, kept

    @staticmethod
    def _fs_looks(ask: dict, seen: dict | None) -> list[dict]:
        """안마다 볼 스타일. 유럽풍처럼 넓은 말은 하위 스타일 하나씩, 한 스타일·사진은 1순위와 다른 안."""
        st = ask["style"]
        one = st["axes"][0] if st["words"] and not st["spread"] else None
        if seen is not None:
            return [{"style": one, "title": "사진 느낌", "alt": 0}, {"style": one, "title": "사진 느낌 · 다른 안", "alt": 1}]
        if st["words"] and st["spread"]:
            return [{"style": a, "title": STYLES[a]["label"], "alt": 0} for a in st["axes"]]
        if one:
            label = STYLES[one]["label"]
            return [{"style": one, "title": label, "alt": 0}, {"style": one, "title": f"{label} · 다른 안", "alt": 1}]
        return [{"style": None, "title": "비슷한 크기", "alt": 0}, {"style": None, "title": "다른 모양", "alt": 1}]

    @staticmethod
    def _fs_seen_for(seen: dict | None, cat: str) -> dict | None:
        return next((o for o in (seen or {}).get("objects") or [] if o["kind"] == cat), None)

    def _fs_compose(self, room, p, poly, slots, targets, look, seen, traits, ask, empty_fill=False) -> dict:
        scene = copy.deepcopy(p)
        ss = scene["scene_state"]
        ss.setdefault("hidden_objects", [])
        ops, lines, kept, left = [], [], [], []
        anchors = {}  # 분류 → 지금 자리 (새 모델 또는 그대로 둔 기존 가구)
        for t in targets:
            if t["category"]:
                anchors.setdefault(t["category"], t)
        reserved: list[tuple[list, str]] = []
        n = 0
        for slot in slots:
            cat, t = slot["cat"], slot.get("target")
            w = fs.want(style=look["style"], seen=self._fs_seen_for(seen, cat))
            ranked = fs.rank(traits, cat, w, exclude={t["variant"]} if t and t.get("variant") else ())
            if product_id := slot.get("product_id"):
                ranked = [r for r in ranked if any(s["sku"] == product_id for s in fs.sizes(traits, r["variant"]))]
            if empty_fill and w["style"] and not ranked:
                candidates = fs.rank(traits, cat, fs.want(), exclude=())
                for r in candidates:
                    r["score"] = fs.score(traits["variants"][r["variant"]], w)[0]
                    r["reasons"] = ["등록 모델 중 분위기가 가까운 후보"]
                ranked = sorted((r for r in candidates if r["score"] > 0), key=lambda r: -r["score"])
            if t and not w["style"] and not w["photo"]:  # 단서가 없으면 기존 가구와 폭·깊이가 비슷한 모델부터
                ranked.sort(key=lambda r_: min(abs(s_["size_m"][0] - t["size_m"][0]) + abs(s_["size_m"][2] - t["size_m"][2])
                                               for s_ in fs.sizes(traits, r_["variant"])))
            if look["alt"] and len(ranked) > 1 and (cat in ANCHORS or (cat == "coffee_table" and seen is None)):
                fam = lambda v: re.sub(r"_(left|right)$", "", v)  # noqa: E731  좌·우만 다른 것은 같은 모양
                k = next((i for i, r_ in enumerate(ranked) if fam(r_["variant"]) != fam(ranked[0]["variant"])), 1)
                ranked = ranked[k:] + ranked[:k]
            if not ranked:
                if "failures" in ask:
                    ask["failures"]["no_candidate"] += 1
                if t:
                    kept += [{"id": g["id"], "label": g["label"], "reason": "비슷한 상세 모델이 없어 그대로 둬요"} for g in slot["group"]]
                else:
                    left.append(f"{CATEGORY_KO[cat]}: 비슷한 상세 모델이 없어요")
                continue
            group = slot.get("group") or []
            removed = [(g, self._fs_take_out(ss, g)) for g in group]
            got = self._fs_find(room, scene, poly, slot, ranked, traits, anchors, reserved, ask)
            if got is None:
                for g, out in removed:
                    self._fs_put_back(ss, g, out)
                    kept.append({"id": g["id"], "label": g["label"], "reason": "새 모델이 이 자리에 들어가지 않아 그대로 둬요"})
                if not t and cat == "island":
                    left.append(f"아일랜드: 장 앞과 뒤에 통로 {PASSAGE_M[0]:.1f} m를 남길 자리가 없어 넣지 않았어요")
                elif not t:
                    left.append(f"{CATEGORY_KO[cat]}: 영역 안에 놓을 자리가 없어 넣지 않았어요")
                continue
            for r, size, c, yaw, res in got:
                n += 1
                x = self._fs_new(f"fs-{n}", size, c, yaw, res)
                ss["placements"].append(x)
                reserved += [(s, cat) for s in self._fs_strips(cat, size, c, yaw)]
                anchors[cat] = {"center_xz": x["center_xz"], "yaw_rad": yaw, "size_m": x["size_m"]}
                ops.append({"op": "add", "category": cat, "sku": size["sku"], "variant": r["variant"], "label": r["label"],
                            "size": size["size"], "glb": size["glb"], "thumb": (_assets().get(size["sku"]) or {}).get("thumb"),
                            "center_xz": x["center_xz"], "yaw_rad": x["yaw_rad"],
                            "size_m": x["size_m"], "verdict": x["verdict"], "why": r["reasons"], "replaces": t["id"] if t else None})
            r = got[0][0]
            if len(group) > 1:
                for g in group:
                    ops.insert(len(ops) - len(got), {"op": "remove", "placement_id": g["id"], "expect": g["expect"]} if g["placement"]
                               else {"op": "hide", "object_id": g["id"], "expect": g["expect"]})
                lines.append(f"기존 {CATEGORY_KO[cat]} {len(group)}개 → {r['label']} {len(got)}개")
            elif t:
                ops.insert(len(ops) - len(got), {"op": "remove", "placement_id": t["id"], "expect": t["expect"]} if t["placement"]
                           else {"op": "hide", "object_id": t["id"], "expect": t["expect"]})
                moved = math.dist(got[0][2], self._fs_back_line(t, got[0][1]["size_m"][2])) > .05
                lines.append(f"기존 {CATEGORY_KO[cat]} → {r['label']}" + (" (자리 조정)" if moved else ""))
            else:
                lines.append(self._fs_add_line(cat, r, len(got), anchors))
        if empty_fill and "light" not in ask["keep"] and (not ask["only"] or "light" in ask["only"]):
            light = self._fs_light_proposal(room, scene, poly, reserved, look["style"])
            if light:
                ops.append(light)
                lines.append(light["label"])
            else:
                left.append("조명: 가구·문·통로를 피해서 놓을 자리가 없어요")
        changed = {o.get("object_id") or o.get("placement_id") for o in ops}
        same: dict[str, int] = {}  # 같은 가구 여럿(의자 넷)은 '의자 4개 유지' 한 줄로
        for t in targets:
            if t["id"] not in changed:
                k = next((k for k in kept if k["id"] == t["id"]), None)
                if k is None:
                    kept.append({"id": t["id"], "label": t["label"], "reason": "그대로 둬요"})
                same[t["label"]] = same.get(t["label"], 0) + 1
        lines += [f"{label} {n}개 유지" if n > 1 else f"{label} 유지" for label, n in same.items()]
        key = json.dumps(sorted((o.get("sku") or o.get("model") or o.get("object_id") or o.get("placement_id"), *[round(v, 2) for v in o.get("center_xz", [])])
                                for o in ops), ensure_ascii=False)
        return {"proposal_id": f"fs-{abs(hash(key)) % 10**8}", "title": look["title"], "style": look["style"],
                "summary": " / ".join(lines), "ops": ops, "kept": kept, "left_out": left, "key": key}

    @staticmethod
    def _fs_take_out(ss: dict, t: dict) -> dict | None:
        """판정을 보려고 기존 가구를 장면에서 뺀다. 놓은 가구면 뺀 항목을 돌려준다 (못 바꾸면 되살린다)."""
        if not t["placement"]:
            ss["hidden_objects"].append(t["id"])
            return None
        out = next(x for x in ss["placements"] if x["placement_id"] == t["id"])
        ss["placements"] = [x for x in ss["placements"] if x["placement_id"] != t["id"]]
        return out

    @staticmethod
    def _fs_put_back(ss: dict, t: dict, removed: dict | None) -> None:
        if removed is not None:
            ss["placements"].append(removed)
        else:
            ss["hidden_objects"].remove(t["id"])

    @staticmethod
    def _fs_back_line(t: dict, d: float) -> tuple[float, float]:
        (cx, cz), yaw, d0 = t["center_xz"], t["yaw_rad"], t["size_m"][2]
        nx, nz = _front(yaw)
        return cx - nx * d0 / 2 + nx * d / 2, cz - nz * d0 / 2 + nz * d / 2

    def _fs_find(self, room, scene, poly, slot, ranked, traits, anchors, reserved, ask):
        """비슷한 순으로 모양·크기·자리를 보고 처음 맞는 것. 의자는 식탁 둘레 여러 개. 없으면 None."""
        cat, t = slot["cat"], slot.get("target")
        for r in ranked[:None if ask.get("alternative") else TRIES]:
            sizes = self._fs_size_order(traits, r["variant"], t)
            if ask.get("alternative"):
                sizes.sort(key=lambda s: s["size_m"][0] * s["size_m"][2])
            for size in sizes:
                if slot.get("product_id") and size["sku"] != slot["product_id"]:
                    continue
                if cat == "chair":
                    seats = self._fs_chairs(room, scene, poly, size, anchors.get("dining_table"), reserved)
                    if ask.get("scoped") and seats:
                        return [(r, size, *seats[0])]
                    if len(seats) >= 2:
                        return [(r, size, c, yaw, res) for c, yaw, res in seats]
                    if "failures" in ask:
                        ask["failures"]["seat_space"] += 1
                    continue
                maybe = None  # 스캔 여유가 빠듯한(conditional) 자리는 맞는(fit) 자리가 없을 때만
                for c, yaw in self._fs_poses(room, scene, poly, cat, t, size, anchors, ask):
                    res = self._fs_fits(room, scene, poly, cat, size, c, yaw, reserved, ask.get("failures"))
                    if res is not None and res.verdict.value == "fit":
                        return [(r, size, c, yaw, res)]
                    if res is not None and maybe is None:
                        maybe = [(r, size, c, yaw, res)]
                if maybe:
                    return maybe
        return None

    @staticmethod
    def _fs_size_order(traits: dict, variant: str, t: dict | None) -> list[dict]:
        sz = fs.sizes(traits, variant)
        if t:  # 바꾸기: 기존 가구 폭에 가까운 크기부터
            return sorted(sz, key=lambda s: abs(s["size_m"][0] - t["size_m"][0]))
        mid = {"m": 0, "s": 1, "l": 2}
        return sorted(sz, key=lambda s: mid.get(s.get("size"), 3))

    def _fs_poses(self, room, scene, poly, cat, t, size, anchors, ask):
        w, _h, d = size["size_m"]
        margin = self.fit_cfg.margin_scanned_mm / 1000 + .005
        if t:
            bx, bz = self._fs_back_line(t, d)
            ux, uz = _side(t["yaw_rad"])
            nx, nz = _front(t["yaw_rad"])
            for s in SHIFTS_M:
                for push in (0.0, margin):
                    yield (bx + ux * s + nx * push, bz + uz * s + nz * push), t["yaw_rad"]
            if ask["rearrange"]:
                yield from self._fs_wall_poses(room, scene, poly, w, d, self._fs_face_point(cat, anchors), margin)
            return
        if cat == "coffee_table" and anchors.get("sofa"):
            a = anchors["sofa"]
            nx, nz = _front(a["yaw_rad"])
            for gap in TABLE_GAP_M:
                m = a["size_m"][2] / 2 + gap + d / 2
                yield (a["center_xz"][0] + nx * m, a["center_xz"][1] + nz * m), a["yaw_rad"]
            return
        if cat == "armchair" and (anchors.get("coffee_table") or anchors.get("sofa")):
            a = anchors.get("coffee_table") or anchors["sofa"]
            ux, uz = _side(a["yaw_rad"])
            for k in (1, -1):
                m = a["size_m"][0] / 2 + SIDE_GAP_M + d / 2
                c = (a["center_xz"][0] + ux * k * m, a["center_xz"][1] + uz * k * m)
                yield c, math.atan2(a["center_xz"][1] - c[1], a["center_xz"][0] - c[0])
            return
        if cat == "island":
            yield from self._fs_island_poses(room, scene, poly, d)
            return
        if cat in ("dining_table", "coffee_table", "armchair"):
            yield from self._fs_middle_poses(poly)
            return
        yield from self._fs_wall_poses(room, scene, poly, w, d, self._fs_face_point(cat, anchors), margin)

    @staticmethod
    def _fs_face_point(cat: str, anchors: dict):
        """소파는 TV장(없으면 방 가운데)을, TV장은 소파를 보게."""
        other = {"sofa": "tv_console", "tv_console": "sofa"}.get(cat)
        a = anchors.get(other) if other else None
        return tuple(a["center_xz"]) if a else None

    @staticmethod
    def _fs_wall_poses(room, scene, poly, w, d, face=None, margin=.035, step=.25):
        gone = set(scene["scene_state"].get("hidden_walls") or [])
        out = []
        for wl in room.walls:
            if wl.wall_id in gone:
                continue
            (ax, az), (bx, bz) = wl.start, wl.end
            L = math.hypot(bx - ax, bz - az)
            if L < w:
                continue
            ux, uz = (bx - ax) / L, (bz - az) / L
            nx, nz = -uz, ux
            mx, mz = (ax + bx) / 2, (az + bz) / 2
            if not inside_room(room, (mx + nx * .3, mz + nz * .3)):
                nx, nz = -nx, -nz
            off = (wl.thickness_m or .1) / 2 + d / 2 + margin
            yaw = math.atan2(nz, nx)
            k = int((L - w) / step)
            for i in range(k + 1):
                t_ = w / 2 + i * step
                c = (ax + ux * t_ + nx * off, az + uz * t_ + nz * off)
                if not in_poly(c, poly):
                    continue
                look = 0.0
                if face is not None:
                    fx, fz = face[0] - c[0], face[1] - c[1]
                    look = (fx * nx + fz * nz) / (math.hypot(fx, fz) or 1)
                out.append((-look, -L, abs(t_ - L / 2), c, yaw))
        for *_k, c, yaw in sorted(out, key=lambda q: q[:3]):
            yield c, yaw

    @staticmethod
    def _fs_middle_poses(poly, step=.25):
        xs, zs = [q[0] for q in poly], [q[1] for q in poly]
        cx, cz = sum(xs) / len(xs), sum(zs) / len(zs)
        long_x = (max(xs) - min(xs)) >= (max(zs) - min(zs))
        yaws = (math.pi / 2, 0.0) if long_x else (0.0, math.pi / 2)  # 긴 쪽으로 폭을 둔다
        cands = sorted(((cx + i * step, cz + j * step) for i in range(-10, 11) for j in range(-10, 11)),
                       key=lambda q: (q[0] - cx) ** 2 + (q[1] - cz) ** 2)
        for c in cands:
            if in_poly(c, poly):
                for yaw in yaws:
                    yield c, yaw

    def _fs_island_poses(self, room, scene, poly, d):
        """주방 장 줄(하부장) 앞에 통로를 두고 나란히. 장 줄이 없으면 영역 가운데."""
        runs: dict[float, list[dict]] = {}
        for x in scene["scene_state"]["placements"]:
            if x.get("cab") and not x.get("island") and not x.get("hung") and (x.get("base_m") or 0) < .2 \
                    and polygon_inside(foot(x), poly, tol=.1):
                runs.setdefault(round((x.get("yaw_rad") or 0) % (2 * math.pi), 1), []).append(x)
        if not runs:  # 맞춤장이 없으면 스캔한 주방 장·설비 줄
            hidden = set(scene["scene_state"].get("hidden_objects") or [])
            for o in room.objects:
                if o.category.lower() in KITCHEN_FIXED and o.object_id not in hidden:
                    x = object_placement(o)
                    x["yaw_rad"] = self._fs_facing(room, x["center_xz"], x["yaw_rad"], x["size_m"][2])
                    if polygon_inside(foot(x), poly, tol=.1):
                        runs.setdefault(round(x["yaw_rad"] % (2 * math.pi), 1), []).append(x)
        if runs:
            row = max(runs.values(), key=lambda xs: sum(x["size_m"][0] for x in xs))
            yaw = row[0].get("yaw_rad") or 0.0
            nx, nz = _front(yaw)
            ux, uz = _side(yaw)
            ox, oz = row[0]["center_xz"]
            front = max((x["center_xz"][0] - ox) * nx + (x["center_xz"][1] - oz) * nz + x["size_m"][2] / 2 for x in row)
            along = sum((x["center_xz"][0] - ox) * ux + (x["center_xz"][1] - oz) * uz for x in row) / len(row)
            for passage in PASSAGE_M:
                m = front + passage + d / 2
                yield (ox + ux * along + nx * m, oz + uz * along + nz * m), yaw + math.pi
            return
        yield from self._fs_middle_poses(poly)

    def _fs_chairs(self, room, scene, poly, size, table, reserved) -> list:
        """식탁 긴 쪽 둘레 의자 자리 (식탁을 보게). 들어가는 자리만, 둘 이상일 때만 쓴다."""
        if not table:
            return []
        w, _h, d = size["size_m"]
        tw, td = table["size_m"][0], table["size_m"][2]
        nx, nz = _front(table["yaw_rad"])
        ux, uz = _side(table["yaw_rad"])
        offsets = (-tw / 4, tw / 4) if tw >= 1.4 else (0.0,)
        out, tmp = [], copy.deepcopy(scene)
        for k in (1, -1):
            m = td / 2 + .05 + d / 2
            for s in offsets:
                c = (table["center_xz"][0] + nx * k * m + ux * s, table["center_xz"][1] + nz * k * m + uz * s)
                yaw = math.atan2(-nz * k, -nx * k)  # 식탁 긴 변을 똑바로 본다 (가운데 점을 보면 옆자리 의자가 비스듬해 모서리에 걸린다)
                res = self._fs_fits(room, tmp, poly, "chair", size, c, yaw, reserved)
                if res is not None:
                    out.append((c, yaw, res))
                    tmp["scene_state"]["placements"].append(self._fs_new("fs-chair", size, c, yaw, res))
        return out

    def _fs_strips(self, cat: str, size: dict, c, yaw: float) -> list[list]:
        """쓰는 공간: 앉는 앞, 문·서랍 여는 앞, 아일랜드 양쪽 통로, 식탁 양쪽 의자 빼는 자리."""
        w, _h, d = size["size_m"]
        front = USE_FRONT_M.get(cat, 0.0)
        if cat in ("storage", "tv_console", "island"):
            forms = set((fs.load()["variants"].get(fs.variant_of(fs.load(), size["sku"]) or "") or {}).get("forms") or ())
            if forms & {"doors", "drawers"}:
                front = max(front, DOOR_FRONT_M, (_assets().get(size["sku"]) or {}).get("front", 0.0))
        out = [_strip(c, yaw, w, d, front)] if front else []
        if cat in ("island", "dining_table"):
            out.append(_strip(c, yaw, w, d, USE_FRONT_M[cat], back=True))
        return out

    def _fs_obstacles(self, room, scene, allow=()) -> list[list]:
        ss = scene["scene_state"]
        hidden = set(ss.get("hidden_objects") or [])
        out = []
        for o in room.objects:
            if o.object_id in hidden or o.position[1] - o.bbox_m.h / 2 > 1.2:  # 벽에 높이 단 것은 바닥 공간을 막지 않는다
                continue
            if allow and self._fs_scan_cat(o) in allow:
                continue
            out.append(foot(object_placement(o)))
        for x in ss["placements"]:
            if not x.get("size_m") or is_flat(x.get("sku")) or x.get("hung") or (x.get("base_m") or 0) > 1.2:
                continue
            if allow and self._fs_placement_cat(x) in allow:
                continue
            out.append(foot(x))
        return out

    def _fs_fits(self, room, scene, poly, cat, size, c, yaw, reserved, failures=None):
        """① 영역 안 ② 남이 쓰는 공간을 막지 않고 내 쓰는 공간이 비어 있음 ③ 벽·겹침·문 판정(_judge). 맞으면 판정 결과."""
        w, h, d = size["size_m"]
        x = {"center_xz": [c[0], c[1]], "size_m": [w, h, d], "yaw_rad": yaw}
        body = foot(x)
        if not polygon_inside(body, poly, tol=.02, interior_tol=.02):
            if failures is not None:
                failures["area_boundary"] += 1
            return None
        if failures is not None and any(overlaps(body, lane) for lane in scene["scene_state"].get("walkway_polygons_m") or ()):
            failures["walkway"] += 1
            return None
        for strip, owner in reserved:
            if cat not in PARTNERS.get(owner, ()) and overlaps(body, strip):
                if failures is not None:
                    failures["use_space"] += 1
                return None
        strips = self._fs_strips(cat, size, c, yaw)
        if strips:
            outlines = room_outlines(room)
            blocks = self._fs_obstacles(room, scene, PARTNERS.get(cat, ()))
            for s in strips:
                if outlines and not any(polygon_inside(s, o, tol=.02) for o in outlines):
                    if failures is not None:
                        failures["use_space"] += 1
                    return None
                if any(overlaps(s, b) for b in blocks):
                    if failures is not None:
                        failures["use_space"] += 1
                    return None
        res = self._judge(room, scene, decor_product(size["sku"], size["size_m"]), Pose((c[0], c[1]), yaw))
        if failures is not None:
            failures.update((r["code"], r["label"]) for r in res.reasons if r["verdict"] == "no_fit")
        return res if res.verdict.value in ("fit", "conditional") else None

    @staticmethod
    def _fs_new(pid: str, size: dict, c, yaw: float, res) -> dict:
        prod = decor_product(size["sku"], size["size_m"])
        return {"placement_id": pid, "sku": size["sku"], "zone_id": None,
                "center_xz": [round(c[0], 4), round(c[1], 4)], "yaw_rad": round(yaw, 6),
                "size_m": [round(v, 4) for v in (res.size_m or size["size_m"])], "wall_id": None, "color": None, "hex": None,
                "verdict": res.verdict.value, "reasons": res.reasons, "base_m": round(res.base_m or 0.0, 3), "on": res.on,
                "tabletop": can_sit(prod), "kind": "decor"}

    @staticmethod
    def _fs_add_line(cat: str, r: dict, count: int, anchors: dict) -> str:
        if cat == "coffee_table" and anchors.get("sofa"):
            return f"소파 앞에 {r['label']} 배치"
        if cat == "chair":
            return f"식탁 둘레에 {r['label']} {count}개"
        if cat == "armchair":
            return f"테이블 옆에 {r['label']}"
        return f"{r['label']} 추가"

    @staticmethod
    def _fs_seen_text(seen: dict | None) -> str | None:
        if not seen:
            return None
        parts = []
        for o in seen.get("objects") or []:
            if o["kind"] not in CATEGORY_KO:
                continue
            words = [fs.KO.get(f) for f in o.get("forms") or []][:2] + [fs.KO.get(m) for m in o.get("materials") or []][:1]
            parts.append(" ".join(x for x in words if x) + f" {CATEGORY_KO[o['kind']]}")
        return ", ".join(p.strip() for p in parts) or None

    def _fs_light_proposal(self, room, scene, poly, reserved, style):
        ss = scene["scene_state"]
        if any(in_poly(tuple(light["center_xz"]), poly) for light in ss.get("ceiling_lights") or []):
            return None
        table = next((x for x in ss["placements"] if self._fs_placement_cat(x) in ("dining_table", "island")
                      and in_poly(tuple(x["center_xz"]), poly)), None)
        trials = []
        if table:
            row = table["yaw_rad"] - math.pi / 2
            keys = dict.fromkeys((DINING_PENDANTS.get(style, "dome1"), "dome1"))
            trials.extend((key, table["center_xz"], row) for key in keys)
        lamp = self._light_model("floor1")
        w, _, d = (v / 1000 for v in lamp["bbox_glb_mm"]["size"])
        trials.extend(("floor1", c, yaw) for c, yaw in self._fs_wall_poses(room, scene, poly, w, d, margin=.10))
        for model, center, yaw in trials:
            op = {"op": "light", "category": "light", "model": model, "center_xz": list(center), "yaw_rad": yaw}
            if self._fs_light_at(room, scene, poly, op, reserved) is not None:
                asset = self._light_model(model)
                return {**op, "label": asset["name"], "thumb": asset["thumb"], "glb": asset["glb"]}
        return None

    def _fs_light_at(self, room, scene, poly, op, reserved, light_id="fs-preview-light", *, verified=False, failures=None):
        model = self._light_model(op["model"])
        c, yaw = tuple(op["center_xz"]), op.get("yaw_rad") or 0
        if not all(math.isfinite(x) for x in (*c, yaw)) or not in_poly(c, poly):
            if failures is not None:
                failures["area_boundary"] += 1
            return None
        ss = scene["scene_state"]
        if not verified and any(in_poly(tuple(light["center_xz"]), poly) for light in ss.get("ceiling_lights") or []):
            return None
        light = {"light_id": light_id, "model": model["key"], "place": model["place"], "center_xz": list(c),
                 "row_rad": yaw, "on": True}
        if model["place"] == "pendant":
            table = next((x for x in ss["placements"] if self._fs_placement_cat(x) in ("dining_table", "island")
                          and math.dist(x["center_xz"], c) < .001), None)
            if table is None and not verified:
                return None
            if table is not None:
                light.update(table_id=table["placement_id"], follow=True)
        else:
            w, _, d = (v / 1000 for v in model["bbox_glb_mm"]["size"])
            footprint = rect(c, yaw, w, d)
            walkways = ss.get("walkway_polygons_m") or ()
            if not polygon_inside(footprint, poly):
                if failures is not None:
                    failures["area_boundary"] += 1
                return None
            if (any(overlaps(footprint, border) for border, _ in reserved)
                    or any(overlaps(footprint, border) for border in walkways)):
                if failures is not None:
                    failures["walkway"] += 1
                return None
        result = self._solve_light(scene, room, light)
        if not result["can_place"]:
            if failures is not None:
                failures.update((i["code"], i["label"]) for i in result["issues"] if i["level"] == "no")
            return None
        if verified and model["place"] == "pendant":
            for lamp in result["lamps"]:
                anchor = tuple(lamp["anchor_xz"])
                shapes = [light_shape(model, anchor, yaw)]
                shapes.extend(_circle(point, model["canopy_d_mm"] / 2000)
                              for point in canopy_points(model, anchor, yaw))
                if any(not polygon_inside(shape, poly, tol=.002) for shape in shapes):
                    if failures is not None:
                        failures["area_boundary"] += 1
                    return None
        self._apply_light(light, result)
        return light

    def _fs_message(self, ask, seen, proposals, kept, empty_fill=False) -> str:
        st = ask["style"]
        if seen is not None:
            head = f"사진에서 본 {self._fs_seen_text(seen) or '가구'}에 맞춰"
        elif st["words"] and st["spread"]:
            head = f"‘{st['words'][0]}’을 {' · '.join(STYLES[a]['label'] for a in st['axes'])}로 나눠"
        elif st["words"]:
            head = f"{STYLES[st['axes'][0]]['label']} 느낌으로"
        else:
            head = "공간 크기와 용도에 맞춰" if empty_fill else "지금 가구와 비슷한 크기로"
        if proposals:
            msg = f"{head} 이 영역에 맞는 상세 가구 조합 {len(proposals)}안을 만들었어요. 카드를 누르면 지금 집 3D에 미리 보여요."
        else:
            msg = "이 공간에 들어가는 가구 조합을 찾지 못했어요." if empty_fill else "바꿀 수 있는 상세 가구 조합을 만들지 못했어요."
            if kept:
                msg += " " + " / ".join(f"{k['label']}: {k['reason']}" for k in kept[:3])
        if seen is not None:
            msg += " 정확한 치수·가려진 부분은 사진만으로 정하지 않았어요."
        return msg

    # ---- 미리 보기 · 적용 ----
    def _fs_build_zone(self, pid, zone_id, room, project):
        if zone_id != EMPTY_ROOM:
            return self.get_zone(pid, zone_id)
        zone = self._fs_whole_room(room)
        if not zone or self.list_zones(pid) or not self._fs_empty(room, project, zone["polygon_m"]):
            raise Conflict("그 사이 빈 공간 조건이 바뀌었어요. 다시 요청해 주세요")
        return zone

    def furniture_style_preview(self, pid: str, zone_id: str, ops: list[dict], *, verified=False,
                                expected_version=None) -> dict:
        room, p = self.get_room(pid), self.get_project(pid)
        if verified and expected_version is not None and p["version"] != expected_version:
            raise Conflict("그 사이 집이 바뀌었어요. 제안을 다시 만들어 주세요")
        zone = self._fs_build_zone(pid, zone_id, room, p)
        scene = self._fs_build(room, p, zone, ops, final=False, verified=verified)
        out = {"ok": True, "zone_id": zone_id, "scene_state": scene["scene_state"]}
        if verified:
            from .hauni_scoped_furniture import unknowns_for
            out["unknowns"] = unknowns_for(self, room, p, scene, ops)
        return out

    def furniture_style_apply(self, pid: str, zone_id: str, ops: list[dict], *, verified=False,
                              expected_version=None) -> dict:
        room, p = self.get_room(pid), self.get_project(pid)
        if verified and expected_version is not None and p["version"] != expected_version:
            raise Conflict("그 사이 집이 바뀌었어요. 제안을 다시 만들어 주세요")
        zone = self._fs_build_zone(pid, zone_id, room, p)
        before = copy.deepcopy(p)
        scene = self._fs_build(room, p, zone, ops, final=True, verified=verified)
        if verified:
            self._asm_remember(before, scene, finishes=any(op["op"] == "finish" for op in ops),
                               replace_lights=any(op["op"] == "light" and op.get("light_id") for op in ops))
        else:
            self._asm_remember(before, scene)
        if verified and self.get_zone(pid, zone_id) != zone:
            raise Conflict("그 사이 영역이 바뀌었어요. 제안을 다시 만들어 주세요")
        saved = self._save_project(scene, expected_version=expected_version) if verified else self._save_project(scene)
        out = self._rebuild(pid)
        # 새로 고친 화면도 되돌리기 한 번을 내주게: 저장 번호를 적어 둔다. 그 뒤 무엇이든 저장하면 번호가 달라져 내주지 않는다
        p = self.db.get("project", pid)
        if not verified or p["version"] == saved["version"] + 1:
            version = p["version"]
            p["scene_state"]["asm_undo_at"] = version + 1
            try:
                p = self._save_project(p, expected_version=version) if verified else self._save_project(p)
            except Conflict:
                p = self.get_project(pid)  # 다른 작업이 저장됐으므로 예전 제안에 되돌리기 표시를 붙이지 않는다
        if verified:
            from .hauni_scoped_furniture import unknowns_for
            out["unknowns"] = unknowns_for(self, room, before, saved, ops)
        return {**out, "scene_state": p["scene_state"], "version": p["version"]}

    def _fs_build(self, room, p: dict, zone: dict, ops: list[dict], final: bool, *, verified=False) -> dict:
        """ops를 최신 장면에 다시 맞춰 본다. 바꿀 가구가 그 사이 움직였거나 새 자리가 막혔으면 거절 (저장하지 않음)."""
        from .service import Invalid
        traits, poly = fs.load(), zone["polygon_m"]
        if not ops or len(ops) > 24:
            raise Invalid("바꿀 내용이 없어요")
        scene = copy.deepcopy(p)
        ss = scene["scene_state"]
        ss.setdefault("hidden_objects", [])
        movable = self._fs_movable(room, p, poly)
        extra = {"finish", "move", "appliance"} if verified else set()
        # 제안이 바꿀 수 있었던 가구만 (바꿀 상세 모델이 있는 종류, 주방 장·설비와 고정한 가구는 빼고)
        open_ = {t["id"] for t in self._fs_targets(room, p, poly, zone.get("purpose"))[0] if t["category"] and not t["no_model"]}
        done, taken = set(), Counter()
        for op in ops:
            kind = op.get("op")
            if kind not in {"hide", "remove", "add", "light"} | extra:
                raise Invalid("알 수 없는 바꾸기")
            if kind in {"add", "light"} | extra:
                continue
            i = op.get("object_id") if kind == "hide" else op.get("placement_id")
            if i in done:
                raise Invalid("같은 가구를 두 번 바꿀 수 없어요")
            done.add(i)
            it = movable.get(i)
            if it is None or i not in open_ or it["placement"] != (kind == "remove"):
                raise Conflict("바꿀 가구가 그 사이 바뀌었거나 이 영역에서 바꿀 수 없어요. 제안을 다시 만들어 주세요")
            now = it["source"] if it["placement"] else object_placement(it["source"])
            exp = op.get("expect") or {}
            if not isinstance(exp.get("center_xz"), (list, tuple)) or len(exp["center_xz"]) != 2:
                raise Invalid("바꿀 가구의 지금 자리(expect)가 필요해요")
            try:
                off = math.dist(now["center_xz"], [float(v) for v in exp["center_xz"]])
                turn = abs((now.get("yaw_rad") or 0) - float(exp.get("yaw_rad") if exp.get("yaw_rad") is not None else now.get("yaw_rad") or 0))
            except (TypeError, ValueError):
                raise Invalid("바꿀 가구의 지금 자리(expect)가 올바르지 않아요") from None
            if off > .01 or turn > .01:
                raise Conflict("바꿀 가구가 그 사이 옮겨졌어요. 제안을 다시 만들어 주세요")
            taken[self._fs_placement_cat(it["source"]) if it["placement"] else self._fs_scan_cat(it["source"])] += 1
            if kind == "hide":
                ss["hidden_objects"].append(i)
            else:
                ss["placements"] = [x for x in ss["placements"] if x["placement_id"] != i]
        # 한 영역에 하나인 종류(소파·테이블·TV장·식탁·아일랜드)는 뺀 만큼만, 없던 것은 하나만 더한다
        left = self._fs_counts(room, scene, poly)
        adding = Counter((traits["variants"].get(fs.variant_of(traits, op.get("sku")) or "") or {}).get("category")
                         for op in ops if op["op"] == "add")
        for cat, n in adding.items():
            if cat in SINGLE and n > (taken[cat] if left[cat] else max(taken[cat], 1)):
                ko = CATEGORY_KO[cat]
                raise Conflict(f"기존 {ko}를 그대로 두고 새 {ko}를 더할 수 없어요. 제안을 다시 만들어 주세요")
        reserved: list[tuple[list, str]] = []
        if verified:
            moves = [op for op in ops if op["op"] == "move"]
            if done.intersection(op["object_id"] for op in moves):
                raise Invalid("같은 가구를 두 번 바꿀 수 없어요")
            if moves:
                room, problem = apply_review(self, room, scene, {"area": [poly], "furniture_moves": moves})
                if problem:
                    raise Conflict(problem)
            for op in ops:
                if op["op"] == "finish":
                    self._area_design_finishes(scene, zone, op["finishes"], room)
        n = 0
        for op in ops:
            if op["op"] != "add":
                continue
            size = fs.size_of(traits, op.get("sku"))
            if size is None:
                raise Invalid("상세 가구 후보만 놓을 수 있어요 (가전·기본 가구는 이 길로 더하지 않아요)")
            cat = traits["variants"][fs.variant_of(traits, op["sku"])]["category"]
            try:
                c = (float(op["center_xz"][0]), float(op["center_xz"][1]))
                yaw = float(op.get("yaw_rad") or 0.0)
            except (KeyError, TypeError, ValueError, IndexError):
                raise Invalid("자리 값이 올바르지 않아요") from None
            if not all(math.isfinite(v) for v in (*c, yaw)):
                raise Invalid("자리 값이 올바르지 않아요")
            res = self._fs_fits(room, scene, poly, cat, size, c, yaw, reserved, Counter() if verified else None)
            if res is None:
                raise Conflict(f"{size.get('sku', '').removeprefix(PREFIX)} 자리에 그 사이 다른 물건이 생겼거나 영역을 벗어나요. 제안을 다시 만들어 주세요")
            n += 1
            ss["placements"].append(self._fs_new(self.db.next_id("pl") if final else f"fs-preview-{n}", size, c, yaw, res))
            reserved += [(s, cat) for s in self._fs_strips(cat, size, c, yaw)]
        lights = [op for op in ops if op["op"] == "light"]
        if verified:
            from .hauni_scoped_furniture import apply_appliance, apply_light, validate_survivors
            for i, op in enumerate(o for o in ops if o["op"] == "appliance"):
                apply_appliance(self, room, scene, zone, op, self.db.next_id("pl") if final else f"fs-app-preview-{i}")
            for i, op in enumerate(lights):
                apply_light(self, room, scene, zone, op, reserved, self.db.next_id("lt") if final else f"fs-light-preview-{i}")
        elif lights:
            if len(lights) != 1 or lights[0].get("model") not in {"floor1", "dome1", *DINING_PENDANTS.values()}:
                raise Invalid("가구 배치에 사용할 조명 한 개를 골라 주세요")
            if not self._fs_empty(room, p, poly) or len(ss.get("ceiling_lights") or []) >= 40:
                raise Conflict("그 사이 조명을 추가할 조건이 바뀌었어요. 다시 요청해 주세요")
            if not isinstance(lights[0].get("center_xz"), (list, tuple)) or len(lights[0]["center_xz"]) != 2:
                raise Invalid("조명 위치를 확인해 주세요")
            light = self._fs_light_at(room, scene, poly, lights[0], reserved,
                                      self.db.next_id("lt") if final else "fs-preview-light")
            if light is None:
                raise Conflict("조명이 가구 또는 통로와 겹치거나 영역 밖이에요. 다시 요청해 주세요")
            ss.setdefault("ceiling_lights", []).append(light)
        self._rejudge_all(room, scene)
        if verified:
            validate_survivors(p, scene, ops)
        return scene
