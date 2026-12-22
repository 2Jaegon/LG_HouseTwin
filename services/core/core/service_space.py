"""하우니로 공간 꾸미기 (지예 12-22).

포인터로 벽을 고르고 "주방 꾸며 줘"라고 하면, 그 벽 하나에 맞춤장을 묻는 대신 주방 전체를 꾸민다.
1) 스타일: 말에 있으면 그대로, '추천대로'면 추천 스타일, 아니면 카드로 하나 고르게 한다 (_space_turn)
2) 치우기: '제거·치워'라고 했으면 그 벽이 든 주방 영역(없으면 그 벽 앞과 ㄱ자 팔)의 가구·가전·맞춤장과 스캔 가구를 치운다
3) 꾸미기: 하우니 설계안(service_design)을 그 벽으로 만들어 장·마감을 깐다. 가전 칸은 '추천대로'면 추천 가전을 넣고,
   아니면 비워 둔다. 빈 칸마다 넣을 가전 후보를 돌려줘 하우니 카드에서 바로 넣게 한다 (PUT /cabinets/{id}/appliance)
치우기와 꾸미기는 되돌리기 한 번에 되돌린다. 꾸미지 못하면 치운 것도 되돌리고 까닭만 알린다.
판정·크기는 설계안 엔진과 맞춤장 규칙이 계산한다 (여기서 바꾸지 않는다).
"""
from __future__ import annotations

import copy
import math

from recommender import style_ref
from recommender.assembly import rule
from recommender.cabinet import KINDS
from recommender.layout_score import triangle
from recommender.styles import STYLES, interpret, pick_reference

from .hauni_intent import read_space
from .service_design import style_tags
from .kitchen_area import near_or_in
from .service_area import FRONT_M, _box, _seg_box_dist
from .service_groups import OBJECT_KO
from .service_home import KITCHEN_CATS
from .service_kitchen import ARM_M, SLOTS

SPACE_STYLES = ("modern", "natural", "white", "dark")  # 카드에 보여 줄 스타일 (말로는 다른 스타일도 된다)
FIXTURES = {"stairs", "fireplace", "toilet", "bathtub"}
BAY_SLOTS = {"fridge": ("refrigerator", "kimchi"), "dishwasher": ("dishwasher",), "cooktop_base": ("cooktop",)}
MAX_OPTIONS = 4
ZONE_TOL_M = 0.3  # 벽 가운데가 영역 테두리에서 이만큼 안이면 그 영역의 벽 (벽 두께 반 + 그린 오차)



def _face(x: dict) -> list[float]:
    """커서가 누를 자리: 장 앞면 가운데 (3 cm 안쪽). 몸 가운데는 위에서 보면 상판·옆 장에 가린다. 앞 = (cos yaw, sin yaw)"""
    a, d = x.get("yaw_rad") or 0.0, x["size_m"][2] / 2 - 0.03
    return [round(x["center_xz"][0] + math.cos(a) * d, 4), round(x["center_xz"][1] + math.sin(a) * d, 4)]

TALL_BLOCK = {"fridge", "appliance_tall", "oven_tall", "tall", "filler"}  # 키큰장 블록과 그 끝 틈막이판 (RULES.md tall_block_at_end)


def _mm(v: float) -> str:
    return f"{round(v):,} mm"


def _m(v_mm: float) -> str:
    return f"{v_mm / 1000:.1f} m"


def _stand(x: dict) -> tuple[float, float]:
    """작업 삼각형 꼭짓점: 장 앞 450 mm에 선 자리 (설계안 동선 검토 service_plans의 작업 자리와 같게)"""
    a, d = x.get("yaw_rad") or 0.0, x["size_m"][2] / 2 + 0.45
    return x["center_xz"][0] + math.cos(a) * d, x["center_xz"][1] + math.sin(a) * d


def _along(room, x: dict) -> tuple[str | None, float, float]:
    """장이 붙은 벽과 그 벽 시작점에서 잰 장의 좌우 끝 (m)"""
    wid = ((x.get("cab") or {}).get("run") or {}).get("wall_ids", [None])[0]
    w = next((q for q in room.walls if q.wall_id == wid), None)
    if w is None:
        return None, 0.0, 0.0
    dx, dz = w.end[0] - w.start[0], w.end[1] - w.start[1]
    n = math.hypot(dx, dz) or 1.0
    t = ((x["center_xz"][0] - w.start[0]) * dx + (x["center_xz"][1] - w.start[1]) * dz) / n
    return wid, t - x["size_m"][0] / 2, t + x["size_m"][0] / 2


def _covered_windows(room, x: dict) -> list:
    """이 장이 앞을 가리는 창 (벽을 따라 겹치고 높이도 겹치는 것)"""
    wid, a, b = _along(room, x)
    y0 = x.get("base_m") or 0.0
    y1 = y0 + x["size_m"][1]
    return [o for o in room.openings if o.type == "window" and o.wall_id == wid
            and min(b, o.offset_m + o.width_m) - max(a, o.offset_m) > 0.01
            and min(y1, (o.sill_m or 0) + (o.height_m or 0)) - max(y0, o.sill_m or 0) > 0.01]


def _seg_dist(p, a, b) -> float:
    dx, dz = b[0] - a[0], b[1] - a[1]
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dz) / ((dx * dx + dz * dz) or 1.0)))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dz)


def space_reasons(room, placements: list[dict], runs: list[dict], tri: dict | None = None) -> tuple[dict[str, str], list[dict]]:
    """장마다 놓은 근거 한 줄과 주방 전체 근거 (모두 코드가 잰 숫자. 기준값은 data/rules/builtin_layout.json).
    tri: 설계안을 고른 점수의 작업 삼각형 {legs_mm}. 없으면(예전에 저장해 둔 안) 같은 계산(layout_score.triangle)으로 잰다"""
    cabs = [x for x in placements if x.get("cab")]
    kind = lambda x: x["cab"].get("kind")
    first = lambda k: next((x for x in cabs if kind(x) == k), None)
    fridge, sink, cook = first("fridge"), first("sink"), first("cooktop_base")
    by = {x["placement_id"]: x for x in cabs}
    row_of = {row["id"]: (r["run_id"], i, len(t)) for r in runs for tier, t in (r.get("rows") or {}).items() if tier == "base"
              for i, row in enumerate(t)}
    lo, hi, tot = rule("triangle_leg_min"), rule("triangle_leg_max"), rule("triangle_total_max")
    leg_txt = f"작업 삼각형 한 변 {lo / 1000:g}~{hi / 1000:g} m"
    basis, why = [], {}
    if fridge and sink and cook and not tri:
        tri = triangle({"fridge": [v * 1000 for v in _stand(fridge)], "sink": [v * 1000 for v in _stand(sink)], "cooktop": [v * 1000 for v in _stand(cook)]})
    leg = dict(zip(("fridge_sink", "sink_cook", "cook_fridge"), tri["legs_mm"])) if tri else {}
    if leg:
        names = (("냉장고", "싱크", "fridge_sink"), ("싱크", "인덕션", "sink_cook"), ("인덕션", "냉장고", "cook_fridge"))
        basis.append({"id": "triangle", "label": f"작업 삼각형 (한 변 {lo / 1000:g}~{hi / 1000:g} m, 합 {tot / 1000:g} m 이하)",
                      "value": " · ".join(f"{a}–{b} {_m(leg[k])}" for a, b, k in names),
                      "ok": all(lo <= d <= hi for d in leg.values()) and sum(leg.values()) <= tot, "kind": "권장"})
    prep = None
    if sink and cook and row_of.get(sink["placement_id"], (0,))[0] == row_of.get(cook["placement_id"], (1,))[0]:
        gap = math.hypot(sink["center_xz"][0] - cook["center_xz"][0], sink["center_xz"][1] - cook["center_xz"][1]) \
            - (sink["size_m"][0] + cook["size_m"][0]) / 2
        prep = gap * 1000
        basis.append({"id": "prep", "label": f"싱크와 인덕션 사이 손질 작업대 ({_mm(rule('prep_min_w'))} 이상)",
                      "value": _mm(prep), "ok": prep >= rule("prep_min_w") - 1, "kind": "권장"})
    at_end = None
    if fridge and fridge["placement_id"] in row_of:
        rid, i, _ = row_of[fridge["placement_id"]]
        row = [kind(by[r["id"]]) if r["id"] in by else None for r in next(r for r in runs if r["run_id"] == rid)["rows"]["base"]]
        # 줄 끝까지 키큰 블록(키큰장·가전 키큰장)과 틈막이판만 있으면 끝 (냉장고 옆 팬트리, 옆 벽 틈막이판)
        at_end = any(all(k in TALL_BLOCK for k in side) for side in (row[:i], row[i + 1:]))
        basis.append({"id": "tall_end", "label": "키큰 가전장은 줄 끝 (작업대가 끊기지 않게)", "value": "끝" if at_end else "가운데",
                      "ok": at_end, "kind": "권장"})
    uppers = [x for x in cabs if (x["cab"].get("run") or {}).get("tier") == "wall"]
    if uppers:
        bad = [x for x in uppers if _covered_windows(room, x)]
        wins = {o.opening_id for o in room.openings if o.type == "window"
                and o.wall_id in {(x["cab"].get("run") or {}).get("wall_ids", [None])[0] for x in uppers}}
        basis.append({"id": "upper_window", "label": "창을 가리는 상부장 없음",
                      "value": f"창 {len(wins)}곳 앞 비움" if wins and not bad else "가리는 장 없음" if not bad else f"{len(bad)}개가 창을 가림",
                      "ok": not bad, "kind": "제약"})
    side_walls = [(w.start, w.end) for w in room.walls]
    for x in cabs:
        k, o = kind(x), x["cab"].get("outer_mm") or {}
        w, h = o.get("w") or x["size_m"][0] * 1000, o.get("h") or x["size_m"][1] * 1000
        if k == "sink":
            near = [f"{b} {_m(leg[key])}" for b, key in (("인덕션", "sink_cook"), ("냉장고", "fridge_sink")) if key in leg]
            t = ("창 앞 · " if any(o2.type == "window" and o2.wall_id == _along(room, x)[0] and
                                   min(_along(room, x)[2], o2.offset_m + o2.width_m) - max(_along(room, x)[1], o2.offset_m) > 0.05
                                   for o2 in room.openings) else "")
            why[x["placement_id"]] = t + (f"{' · '.join(near)} ({leg_txt})" if near else f"싱크 {_mm(w)}")
        elif k == "cooktop_base":
            why[x["placement_id"]] = (f"싱크와 사이 작업대 {_mm(prep)} (손질 작업대 {rule('prep_min_w'):,.0f} 이상)" if prep is not None
                                      else f"싱크 {_m(leg['sink_cook'])} ({leg_txt})" if leg else f"인덕션 칸 {_mm(w)}")
        elif k == "fridge":
            why[x["placement_id"]] = ("키큰 가전장은 줄 끝 · " if at_end else "") + f"칸 폭 {_mm(w)}"
        elif k == "filler" and fridge and w > rule("side_wall_filler_w") and x["placement_id"] in row_of \
                and row_of.get(fridge["placement_id"], (None,))[0] == row_of[x["placement_id"]][0] \
                and abs(row_of[x["placement_id"]][1] - row_of[fridge["placement_id"]][1]) == 1:
            why[x["placement_id"]] = f"냉장고 문이 열리게 {_mm(w)} 띄운 틈막이판"
        elif k == "filler":
            mine = _along(room, x)[0]
            wall_side = any(_seg_dist(x["center_xz"], a, b) <= x["size_m"][0] / 2 + 0.12
                            for (a, b), wq in zip(side_walls, room.walls) if wq.wall_id != mine)
            why[x["placement_id"]] = (f"옆 벽과 {_mm(w)} 틈막이판 (문·손잡이가 벽에 닿지 않게)" if wall_side
                                      else f"{_mm(w)} 틈막이판 (옆 장과 맞닿는 틈)")
        elif k == "hood_cab":
            below = cook and math.hypot(cook["center_xz"][0] - x["center_xz"][0], cook["center_xz"][1] - x["center_xz"][1]) < 0.15
            why[x["placement_id"]] = ("인덕션 바로 위 · " if below else "") + f"밑면 {_mm((x.get('base_m') or 0) * 1000)}"
        elif k == "wall":
            why[x["placement_id"]] = f"밑면 {_mm((x.get('base_m') or 0) * 1000)} · 높이 {_mm(h)}"
        elif k == "tall":
            nxt = fridge and fridge["placement_id"] in row_of and x["placement_id"] in row_of \
                and row_of[x["placement_id"]][0] == row_of[fridge["placement_id"]][0] \
                and abs(row_of[x["placement_id"]][1] - row_of[fridge["placement_id"]][1]) == 1
            why[x["placement_id"]] = ("냉장고 옆 키큰 수납 (냉장고와 붙임) · " if nxt else "") + f"폭 {_mm(w)}"
        elif k == "base":
            why[x["placement_id"]] = f"수납 {_mm(w)} ({rule('storage_min_w'):,.0f}~{rule('storage_max_w'):,.0f} mm 안)"
        else:
            why[x["placement_id"]] = f"폭 {_mm(w)}"
    return why, basis


def _aim_y(x: dict) -> float:
    """커서가 누를 높이: 몸 가운데. 바닥부터 열린 가전 칸(냉장고장·가전 키큰장)은 비어 있으면 가운데를 누르면 칸 너머 벽이 눌려서 위 수납장 가운데"""
    up = ((x.get("cab") or {}).get("parts") or {}).get("upper_h") if x.get("cab", {}).get("kind") in ("fridge", "appliance_tall", "furniture") else 0
    return (x.get("base_m") or 0) + (x["size_m"][1] - up / 2000 if up else x["size_m"][1] / 2)


class SpaceMixin:
    # ---- 하우니 한 마디 → 공간 꾸미기 카드 ----
    def _space_turn(self, pid: str, prompt: str, targets: list[dict]) -> dict | None:
        said = read_space(prompt)
        wall = next((t for t in targets if t["kind"] == "wall"), None)
        if said is None or wall is None:
            return None
        style = None
        if said["style_words"] or said["fill"]:
            style = interpret(said["style_words"])["axes"][0]
        intent = {"space": said["space"], "wall_id": wall["id"], "label": f"#{wall['hash']} {wall['label']}",
                  "clear": said["clear"], "fill": said["fill"]}
        rec = style or interpret([])["axes"][0]
        styles = [self._style_card(s, s == rec) for s in dict.fromkeys([*SPACE_STYLES, rec])]  # 다른 스타일로 다시 꾸밀 때도 쓴다
        out = {"type": "space_design", "intent": intent, "targets": targets, "styles": styles}
        if style:
            return {**out, "step": "build", "style": self._style_card(style, True),
                    "message": f"{STYLES[style]['label']} 스타일로 주방을 꾸밀게요"}
        return {**out, "step": "style", "message": "어떤 스타일로 꾸밀까요?"}

    def _style_card(self, style: str, recommended: bool) -> dict:
        st = STYLES[style]
        ref = pick_reference(style, [], style_tags(), set())
        img = style_ref.describe(self._ref(ref, None)).get("image") if ref else None
        return {"id": style, "label": st["label"], "palette": list(st["palette"][:4]), "image": img, "recommended": recommended}

    # ---- 치울 것: 고른 벽이 든 영역 안의 가구·가전·맞춤장(장 안 가전까지)과 스캔 가구. 벽·문·창·칸막이는 그대로 ----
    def _space_region(self, pid: str, room, p: dict, wall_id: str):
        """(영역, 안인지 보는 함수). 고른 벽이 든 영역(주방 영역 먼저). 영역이 없으면 그 벽 앞(FRONT_M)과
        ㄱ자 다른 팔(ARM_M 안 옆 벽 앞) — 철거 목록(_clear_objs)과 같은 기준"""
        info = self._wall_info(room, wall_id, p)
        mid = ((info["start"][0] + info["end"][0]) / 2, (info["start"][1] + info["end"][1]) / 2)
        zones = [z for z in self.list_zones(pid) if len(z.get("polygon_m") or []) >= 3 and near_or_in(mid, z["polygon_m"], ZONE_TOL_M)]
        zone = next((z for z in zones if z.get("purpose") == "kitchen"), zones[0] if zones else None)
        if zone:
            return zone, lambda b: near_or_in(((b[0] + b[2]) / 2, (b[1] + b[3]) / 2), zone["polygon_m"], ZONE_TOL_M)
        hidden = set(self._blocked_off(p))
        segs = [(w["start"], w["end"]) for w in (self._wall_info(room, x.wall_id, p) for x in room.walls if x.wall_id not in hidden)]

        def inside(b):
            d = _seg_box_dist(info["start"], info["end"], b)
            return d <= FRONT_M or (d <= ARM_M and any(_seg_box_dist(a, c, b) <= FRONT_M for a, c in segs))
        return None, inside

    def _space_clear_list(self, pid: str, room, p: dict, wall_id: str) -> list[dict]:
        zone, inside = self._space_region(pid, room, p, wall_id)
        ss = p["scene_state"]
        keep = self.FLOOR_STRUCTURES | {"decor:partition"}
        locked = set(ss.get("locked") or [])

        def kitchen_app(x):  # 영역이 없는 집은 주방 가전을 어디 있든 치운다 (새 주방과 냉장고가 둘이 되지 않게)
            prod = None if str(x.get("sku", "")).startswith("decor:") else self.catalog.get(x["sku"])
            return zone is None and prod is not None and prod.category in KITCHEN_CATS

        here = "새 주방 영역 안" if zone else "새 주방 자리 앞"
        why = {}
        for x in ss["placements"]:
            if x.get("sku") in keep or x.get("in_cab") or x.get("host_of") or x["placement_id"] in locked:
                continue
            if inside(_box(x["center_xz"][0], x["center_xz"][1], x["size_m"][0], x["size_m"][2], x["yaw_rad"])):
                why[x["placement_id"]] = here
            elif kitchen_app(x):
                why[x["placement_id"]] = "새 주방에 같은 가전이 둘이 되지 않게"
        pick = set(why)
        for r in self._runs(p):  # 세트는 통째로 (반쯤 남은 세트가 되지 않게)
            ids = {row["id"] for t in r.get("rows", {}).values() for row in t}
            if ids & pick and not ids & locked:
                why.update({i: "붙여 둔 세트째" for i in ids - pick})
                pick |= ids
        for x in ss["placements"]:
            if x.get("in_cab") in pick or x.get("host_of") in pick:
                pick.add(x["placement_id"])
                why[x["placement_id"]] = "장과 같이"
        out = [{"kind": "placement", "id": x["placement_id"], "label": self._thing_label(x), "xz": list(x["center_xz"]),
                "y": round(x["size_m"][1] / 2 + (x.get("base_m") or 0), 3), "inside": bool(x.get("in_cab") or x.get("host_of")),
                "why": why[x["placement_id"]]}
               for x in ss["placements"] if x["placement_id"] in pick]
        hidden = set(self._blocked_off(p))
        for o in room.objects:
            if o.object_id in hidden or o.object_id in locked or o.category in FIXTURES:
                continue
            if inside(self._obj_box(o)):
                out.append({"kind": "object", "id": o.object_id, "label": OBJECT_KO.get(o.category, "기존 가구"),
                            "xz": [o.position[0], o.position[2]], "y": round(o.bbox_m.h / 2, 3), "inside": False, "why": here})
        return out

    def _space_cleared(self, p: dict, items: list[dict]) -> dict:
        """치운 장면 (장 안 가전은 원래 자리로 되돌리지 않고 장과 같이 뺀다)"""
        q = copy.deepcopy(p)
        ss = q["scene_state"]
        gone = {i["id"] for i in items if i["kind"] == "placement"}
        ss["placements"] = [x for x in ss["placements"] if x["placement_id"] not in gone]
        runs = {r["run_id"] for r in self._runs(q) if {row["id"] for t in r.get("rows", {}).values() for row in t} & gone}
        ss["cab_runs"] = [r for r in self._runs(q) if r["run_id"] not in runs]
        if runs and ss.get("kitchen_assembly"):
            ss["kitchen_assembly"]["runs"] = [r for r in ss["kitchen_assembly"].get("runs", []) if r["run_id"] not in runs]
        hid = ss.setdefault("hidden_objects", [])
        hid.extend(i["id"] for i in items if i["kind"] == "object" and i["id"] not in hid)
        self._tidy_groups(q)
        return q

    def _space_restore(self, pid: str, p0: dict) -> None:
        back = copy.deepcopy(p0)
        back["version"] = self.get_project(pid)["version"]  # 웹이 다시 읽게 번호는 앞으로
        self._save_project(back)

    # ---- 꾸미기 ----
    def space_design(self, pid: str, body: dict) -> dict:
        from .service import Invalid
        wall_id, style = body.get("wall_id"), body.get("style")
        clear, fill = bool(body.get("clear")), bool(body.get("fill"))
        if (body.get("space") or "kitchen") != "kitchen":
            raise Invalid("지금은 주방만 꾸밀 수 있어요")
        if style not in STYLES:
            raise Invalid("스타일을 골라 주세요")
        room, p0 = self.get_room(pid), self.get_project(pid)
        if not any(w.wall_id == wall_id for w in room.walls):
            raise Invalid("고른 벽을 이 집에서 못 찾았어요. 벽을 다시 골라 주세요")
        locked = set(p0["scene_state"].get("locked") or [])
        cleared = [i for i in self._space_clear_list(pid, room, p0, wall_id) if i["id"] not in locked] if clear else []
        if cleared:
            self._save_project(self._space_cleared(p0, cleared))
        try:
            d = self.design_request(pid, {"spaces": ["kitchen"], "style_words": [STYLES[style]["label"]], "wall_id": wall_id,
                                          **({"clear_ids": []} if clear else {})})
            plan = next((pl for pl in d["plans"] if pl.get("can_apply") and pl["style"] == style), None) \
                or next((pl for pl in d["plans"] if pl.get("can_apply")), None)
            if plan is None:
                if cleared:
                    self._space_restore(pid, p0)
                why = list(dict.fromkeys(x for pl in d["plans"] for x in pl.get("left_out") or []))[:3]
                return {"ok": False, "reasons": why or ["이 벽에는 주방을 놓을 자리를 찾지 못했어요"],
                        "would_clear": [] if clear else [i["label"] for i in self._space_clear_list(pid, room, p0, wall_id)][:4]}
            self.design_apply(pid, plan["plan_id"], confirm=True, before=p0, empty_bays=not fill)
        except Exception:
            if cleared:
                self._space_restore(pid, p0)
            raise
        p = self.get_project(pid)
        k = next(x for x in plan["parts"] if x["space"] == "kitchen")
        bays = self._space_bays(p, {a["category"]: a["sku"] for a in k.get("apps") or []})
        ss = p["scene_state"]
        mods = [x for x in ss["placements"] if x.get("cab")]
        why, basis = space_reasons(room, ss["placements"], self._runs(p), k.get("triangle"))
        fin = plan.get("finishes") or {}
        summary = [{"k": "배치", "v": f"{k['layout_ko']} · {', '.join(self._space_wall_name(room, w) for w in k['walls'])}"},
                   {"k": "스타일", "v": STYLES[plan["style"]]["label"]},
                   *([{"k": "마감", "v": " · ".join(f"{'벽지' if kk == 'wall' else '바닥'} {v['tone_name']}" for kk, v in fin.items())}]
                     if fin else [])]  # 가전 칸은 카드 아래 칸 목록이 보여 준다 (고를 때마다 바뀐다)
        return {"ok": True, "cleared": cleared, "style": self._style_card(plan["style"], True), "plan_id": plan["plan_id"],
                "layout_ko": k["layout_ko"], "walls": k["walls"], "summary": summary, "bays": bays,
                "modules": [{"id": x["placement_id"], "label": self._thing_label(x), "xz": _face(x),
                             "front": [round(math.cos(x.get("yaw_rad") or 0.0), 4), round(math.sin(x.get("yaw_rad") or 0.0), 4)],
                             "y": round(_aim_y(x), 3),
                             "lane": "upper" if (x["cab"].get("run") or {}).get("tier") == "wall" else "base",
                             "why": why.get(x["placement_id"], ""),
                             "key": x["cab"].get("kind") not in ("base", "wall")}  # 설계 규칙으로 자리를 정한 장 (커서가 따로 세운다)
                            for x in sorted(mods, key=lambda x: ((x.get("base_m") or 0) > 0.5, x["placement_id"]))],
                "basis": basis,
                "notes": [k["bent"]] if k.get("bent") else [],  # 설계안이 뺀 팬트리 같은 건 여기서 안 물은 것이라 카드에 안 띄운다
                "scene_state": ss, "version": p["version"]}

    def _space_wall_name(self, room, wall_id: str) -> str:
        n = next((i for i, w in enumerate(room.walls, 1) if w.wall_id == wall_id), None)
        return f"벽 {n}" if n else wall_id

    def _space_bays(self, p: dict, picked: dict) -> list[dict]:
        """가전 칸마다: 지금 넣은 가전(없으면 None)과 넣을 후보 (설계안이 고른 모델이 추천, 공식 설치 기준 있는 모델 먼저)"""
        pls = p["scene_state"]["placements"]
        out = []
        for x in pls:
            kind = (x.get("cab") or {}).get("kind")
            if kind not in BAY_SLOTS or not KINDS.get(kind, {}).get("host"):
                continue
            app = next((y for y in pls if y.get("in_cab") == x["placement_id"]), None)
            slots = BAY_SLOTS[kind]
            cand = [c for s in slots for c in self._candidates(s)]
            rec = next((picked[c] for s in slots for c in SLOTS[s]["cats"] if picked.get(c)), None) or (cand[0]["sku"] if cand else None)
            seen, opts = set(), []
            for c in sorted(cand, key=lambda c: c["sku"] != rec):
                if c["sku"] in seen:
                    continue
                seen.add(c["sku"])
                opts.append({"sku": c["sku"], "name": c["name"], "slot": c["slot"], "price_krw": c["price_krw"], "hex": c["hex"],
                             "official": c["install"]["status"] == "official", "recommended": c["sku"] == rec})
            out.append({"id": x["placement_id"], "kind": kind, "slot": slots[0], "label": f"{SLOTS[slots[0]]['label']} 칸",
                        "w_mm": round(x["cab"]["outer_mm"]["w"]), "sku": app["sku"] if app else None,
                        "verdict": (app.get("verdict") or "unknown") if app else None,
                        "options": opts[:MAX_OPTIONS], "xz": list(x["center_xz"]),
                        "y": round(x["size_m"][1] / 2 + (x.get("base_m") or 0), 3)})
        return out
