"""하우니로 공간 꾸미기 (지예 12-22).

포인터로 벽을 고르고 "주방 꾸며 줘"라고 하면, 그 벽 하나에 맞춤장을 묻는 대신 주방 전체를 꾸민다.
1) 스타일: 말에 있으면 그대로, '추천대로'면 추천 스타일, 아니면 카드로 하나 고르게 한다 (_space_turn)
2) 치우기: '제거·치워'라고 했으면 그 벽 앞에 놓인 가전·가구와 스캔 가구를 치운다
3) 꾸미기: 하우니 설계안(service_design)을 그 벽으로 만들어 장·마감을 깐다. 가전 칸은 '추천대로'면 추천 가전을 넣고,
   아니면 비워 둔다. 빈 칸마다 넣을 가전 후보를 돌려줘 하우니 카드에서 바로 넣게 한다 (PUT /cabinets/{id}/appliance)
치우기와 꾸미기는 되돌리기 한 번에 되돌린다. 꾸미지 못하면 치운 것도 되돌리고 까닭만 알린다.
판정·크기는 설계안 엔진과 맞춤장 규칙이 계산한다 (여기서 바꾸지 않는다).
"""
from __future__ import annotations

import copy

from recommender import style_ref
from recommender.cabinet import KINDS
from recommender.styles import STYLES, interpret, pick_reference

from .hauni_intent import read_space
from .service_design import style_tags
from .service_area import FRONT_M, _box, _seg_box_dist
from .service_groups import OBJECT_KO
from .service_kitchen import SLOTS

SPACE_STYLES = ("modern", "natural", "white", "dark")  # 카드에 보여 줄 스타일 (말로는 다른 스타일도 된다)
FIXTURES = {"stairs", "fireplace", "toilet", "bathtub"}
BAY_SLOTS = {"fridge": ("refrigerator", "kimchi"), "dishwasher": ("dishwasher",), "cooktop_base": ("cooktop",)}
MAX_OPTIONS = 4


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
        out = {"type": "space_design", "intent": intent, "targets": targets}
        if style:
            return {**out, "step": "build", "style": self._style_card(style, True),
                    "message": f"{STYLES[style]['label']} 스타일로 주방을 꾸밀게요"}
        rec = interpret([])["axes"][0]
        return {**out, "step": "style", "message": "어떤 스타일로 꾸밀까요?",
                "styles": [self._style_card(s, s == rec) for s in SPACE_STYLES]}

    def _style_card(self, style: str, recommended: bool) -> dict:
        st = STYLES[style]
        ref = pick_reference(style, [], style_tags(), set())
        img = style_ref.describe(self._ref(ref, None)).get("image") if ref else None
        return {"id": style, "label": st["label"], "palette": list(st["palette"][:4]), "image": img, "recommended": recommended}

    # ---- 치울 것: 고른 벽 앞(FRONT_M)에 놓인 가전·가구, 스캔 가구 (맞춤장·벽·문은 그대로) ----
    def _space_clear_list(self, room, p: dict, wall_id: str) -> list[dict]:
        info = self._wall_info(room, wall_id, p)
        near = lambda b: _seg_box_dist(info["start"], info["end"], b) <= FRONT_M  # noqa: E731
        keep = self.FLOOR_STRUCTURES | {"decor:partition"}
        out = []
        for x in p["scene_state"]["placements"]:
            if x.get("sku") in keep or x.get("cab") or x.get("in_cab") or x.get("host_of"):
                continue  # 장은 설계안이 그 벽 세트를 통째로 바꾼다
            if near(_box(x["center_xz"][0], x["center_xz"][1], x["size_m"][0], x["size_m"][2], x["yaw_rad"])):
                out.append({"kind": "placement", "id": x["placement_id"], "label": self._thing_label(x),
                            "xz": list(x["center_xz"]), "y": round(x["size_m"][1] / 2 + (x.get("base_m") or 0), 3)})
        hidden = set(self._blocked_off(p))
        for o in room.objects:
            if o.object_id in hidden or o.category in FIXTURES:
                continue
            if near(self._obj_box(o)) or o in self._clear_objs(room, p, wall_id):
                out.append({"kind": "object", "id": o.object_id, "label": OBJECT_KO.get(o.category, "기존 가구"),
                            "xz": [o.position[0], o.position[2]], "y": round(o.bbox_m.h / 2, 3)})
        return out

    @staticmethod
    def _space_cleared(p: dict, items: list[dict]) -> dict:
        q = copy.deepcopy(p)
        gone = {i["id"] for i in items if i["kind"] == "placement"}
        q["scene_state"]["placements"] = [x for x in q["scene_state"]["placements"] if x["placement_id"] not in gone]
        hid = q["scene_state"].setdefault("hidden_objects", [])
        hid.extend(i["id"] for i in items if i["kind"] == "object" and i["id"] not in hid)
        if "locked" in q["scene_state"]:
            q["scene_state"]["locked"] = [i for i in q["scene_state"]["locked"] if i not in gone]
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
        cleared = [i for i in self._space_clear_list(room, p0, wall_id) if i["id"] not in locked] if clear else []
        if cleared:
            self._save_project(self._space_cleared(p0, cleared))
        try:
            d = self.design_request(pid, {"spaces": ["kitchen"], "style_words": [STYLES[style]["label"]], "wall_id": wall_id})
            plan = next((pl for pl in d["plans"] if pl.get("can_apply") and pl["style"] == style), None) \
                or next((pl for pl in d["plans"] if pl.get("can_apply")), None)
            if plan is None:
                if cleared:
                    self._space_restore(pid, p0)
                why = list(dict.fromkeys(x for pl in d["plans"] for x in pl.get("left_out") or []))[:3]
                return {"ok": False, "reasons": why or ["이 벽에는 주방을 놓을 자리를 찾지 못했어요"],
                        "would_clear": [] if clear else [i["label"] for i in self._space_clear_list(room, p0, wall_id)][:4]}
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
        fin = plan.get("finishes") or {}
        summary = [{"k": "배치", "v": f"{k['layout_ko']} · {', '.join(self._space_wall_name(room, w) for w in k['walls'])}"},
                   {"k": "스타일", "v": STYLES[plan["style"]]["label"]},
                   *([{"k": "마감", "v": " · ".join(f"{'벽지' if kk == 'wall' else '바닥'} {v['tone_name']}" for kk, v in fin.items())}]
                     if fin else []),
                   {"k": "가전 칸", "v": " · ".join(f"{b['label']} {b['sku'] or '빈 칸'}" for b in bays)
                    or "없음"}]
        return {"ok": True, "cleared": cleared, "style": self._style_card(plan["style"], True), "plan_id": plan["plan_id"],
                "layout_ko": k["layout_ko"], "walls": k["walls"], "summary": summary, "bays": bays,
                "modules": [{"id": x["placement_id"], "label": self._thing_label(x), "xz": list(x["center_xz"]),
                             "y": round(x["size_m"][1] / 2 + (x.get("base_m") or 0), 3)}
                            for x in sorted(mods, key=lambda x: ((x.get("base_m") or 0) > 0.5, x["placement_id"]))],
                "notes": [n for n in [k.get("bent"), *(plan.get("left_out") or [])] if n][:3],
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
                        "options": opts[:MAX_OPTIONS], "xz": list(x["center_xz"]),
                        "y": round(x["size_m"][1] / 2 + (x.get("base_m") or 0), 3)})
        return out
