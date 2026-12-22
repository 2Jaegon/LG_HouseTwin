"""하우니 맞춤장 짜기 (지예 12-21). 포인터로 고른 벽에 '냉장고를 포함한 맞춤장 설계해 줘'라고 하면

1) 벽의 어느 쪽(주방·방)인지: 누른 쪽 점(toward) → 말한 공간('주방 쪽에') → 한쪽만 영역이면 그쪽 → 그래도 모르면 묻는다.
2) 정할 것만 하나씩 묻는다 (_cab_agent): 넣을 가전 모델, 더 넣을 가전, 남은 벽 채우기, 문 색, 가전 칸 자리. 말한 것은 묻지 않는다.
3) 답으로 장을 계산한다 (cab_plan): 가전 칸을 빈 벽 한쪽 끝에 붙이고 남은 폭을 고른 장으로 채운다(recommender.runs.pack_wall).
   주방 벽의 기본 '주방 한 줄'은 공간 꾸미기·빌트인 자동 채움과 같은 엔진(recommender.autofill, _asm_plan)으로
   가전 칸 → 첫 작업대 → 싱크 → 조리대 → 인덕션 칸 → 수납, 위에 상부장·후드장을 짠다 (지예 12-22 '냉장고에 키큰 장만 나열').
   놓아 보고(미리보기) '안 됨'인 수납장은 뺀다. 저장은 하지 않는다. 화면이 맞춤장 편집기에 띄우고 고객이 저장한다.
4) 만든 뒤 '상부장 빼 줘'·'우드로'·'다른 냉장고'·'저장해 줘' 같은 말로 이어서 고친다 (_cab_followup).

질문·추천·치수·판정은 모두 코드가 계산한다. 말 읽기는 규칙(core/cab_talk.py)이다.
"""
from __future__ import annotations

import copy
import re

from recommender import bay
from recommender.areas import PURPOSES, SIDE_RANK, is_dress, room_for, wall_side, wall_sides
from recommender.cabinet import UPPER_BAYS, palette
from recommender.pose import _thick, inside_room
from recommender.runs import TIERS, _gaps, band, frame, josa, layout, pack_wall, presets, to_s

from .ai_products import CATEGORY_KO
from .cab_talk import read_cab, says_anything
from .service_runs import _cut

# 가전 종류 → 그 가전을 넣는 장 (cabinet_presets.json)
BAY_FOR = {"refrigerator": "bay_fridge", "kimchi_refrigerator": "bay_fridge", "freezer": "bay_fridge",
           "oven": "bay_oven", "microwave": "bay_oven", "dishwasher": "bay_dishwasher", "cooktop": "bay_cooktop",
           "styler": "bay_styler", "shoe_care": "bay_shoecare",
           "wash_tower": "bay_laundry", "washer": "bay_laundry", "dryer": "bay_laundry", "washer_dryer": "bay_laundry"}
# 그 방에서 같이 넣자고 권할 가전 (앞의 것이 추천)
ROOM_APPS = {"kitchen": ["refrigerator", "kimchi_refrigerator", "oven", "dishwasher"], "bedroom": ["styler"],
             "utility": ["wash_tower", "washer", "dryer"], "entrance": ["shoe_care"], "living": []}
OTHER_APPS = ["refrigerator", "kimchi_refrigerator", "oven", "dishwasher", "styler"]
# 남은 벽 채우기: 늘리는 장(폭 옵션으로 채움) + 그 위 상부장
FILLS = {
    "kitchen": {"label": "주방 한 줄", "stretch": [], "upper": "wall_door", "sub": "싱크·조리대·서랍장, 위에 상부장과 후드장"},
    "tall": {"label": "키큰 수납장", "stretch": ["tall_pantry"], "upper": None, "sub": "가전 칸 옆을 천장까지 팬트리로"},
    "base_wall": {"label": "하부장 + 상부장", "stretch": ["base_door", "base_drawer3"], "upper": "wall_door", "sub": "상판 있는 하부장과 그 위 상부장"},
    "base": {"label": "하부장만", "stretch": ["base_door", "base_drawer3"], "upper": None, "sub": "위는 비워 두기"},
    "none": {"label": "가전 칸만", "stretch": [], "upper": None, "sub": "수납장 없이 가전 칸만"},
    "wardrobe": {"label": "붙박이장", "stretch": ["wardrobe_hang", "wardrobe_double", "wardrobe_shelf"], "upper": None},
    "dressroom": {"label": "드레스룸", "stretch": ["dress_rail", "dress_rail2", "dress_shelf"], "upper": None},
    "shoes": {"label": "신발장", "stretch": ["shoe_tall"], "upper": None},
    "laundry": {"label": "세탁실 키큰장", "stretch": ["laundry_tall"], "upper": None},
    "storage": {"label": "수납 벽면", "stretch": ["living_tall_door", "living_bookshelf", "living_glass"], "upper": None},
}
ROOM_FILLS = {"kitchen": ["kitchen", "tall", "base_wall", "base", "none"], "bedroom": ["wardrobe", "dressroom", "none"],
              "entrance": ["shoes", "none"], "utility": ["laundry", "none"], "living": ["storage", "tall", "none"],
              None: ["tall", "base_wall", "base", "none"]}
FINISHES = ["warmwhite_matte", "greige_matte", "lightoak", "walnut", "charcoal_matte"]
LOW_BAYS = ("bay_dishwasher", "bay_cooktop")  # 상판 높이 가전 칸 (부엌이면 하부장과 같이 두는 편이 맞다)
LINE_APPS = {"bay_fridge": "fridges", "bay_oven": "oven", "bay_dishwasher": "dishwasher", "bay_cooktop": "cooktop"}  # 주방 한 줄이 맡는 가전 칸
MAX_APPS = 3
MAX_MODELS = 3
MAX_TRIES = 4  # 걸린 자리를 빼고 다시 짜는 횟수
SEG_TOUCH_MM, SEG_REACH_MM, SEG_END_MM = 150, 300, 150  # 긴 벽을 나누는 방 사이 벽: 벽 면에서 이만큼 안에 닿고 이만큼 넘게 뻗음, 끝 모서리 벽은 뺌
THING_TOP_MM = 2000  # 벽 앞 물건 중 이보다 낮게 시작하는 것만 장 자리를 막는다 (벽걸이 TV 위쪽 등은 안 막음)


def _ko(cat: str) -> str:
    return CATEGORY_KO.get(cat, "가전")


def _side_room(s: dict) -> str | None:
    return room_for(s["purpose"], s["name"]) if s.get("zone_id") else None


def _zone_ko(side: dict) -> str:
    """영역 이름 (이름을 안 붙인 영역은 용도 id가 이름이라 우리말 용도로)"""
    nm = side.get("name")
    return nm if nm and nm != side.get("purpose") else PURPOSES.get(side.get("purpose"), "공간")


def _where(side: dict | None) -> str:
    return f"{_zone_ko(side)} 쪽" if side and side.get("zone_id") else "이 벽"


class CabAgentMixin:
    # ---- 공간: 벽·쪽·빈 자리 ----
    def _cab_space(self, room, p: dict, wall_id: str, toward) -> dict:
        """벽 정보·쪽·방·장 정면 점·빈 자리(layout). 이미 세트가 있는 벽은 그 세트 쪽 그대로 (한 벽에 세트 하나)."""
        wall = self._wall_info(room, wall_id, p)
        run = next((r for r in self._runs(p) if wall["wall_id"] in r.get("wall_ids", [r["wall_id"]])), None)
        zones = self.list_zones(p["project_id"])
        if run is not None and run.get("inward_xz"):
            toward = run["inward_xz"]
        side = wall_side(wall["start"], wall["end"], zones, toward)
        if side and not side.get("zone_id") and not inside_room(room, tuple(side["inward"])):
            # 바깥벽 바깥 면을 누름 (위에서 볼 때): 집 안쪽으로 (예전엔 방 밖에 짜서 '방 밖'인 채로 저장했다)
            side = next(({k: x[k] for k in ("zone_id", "purpose", "name", "inward")} for x in wall_sides(wall["start"], wall["end"], zones)
                         if inside_room(room, tuple(x["inward"]))), None)
        inward = list(side["inward"]) if side else [round(v, 4) for v in wall["inward_hint"]]
        wall["inward_hint"] = tuple(inward)
        fr = frame(wall)
        seg = self._cab_segment(room, wall, fr, toward) if toward is not None else None
        if seg:  # 방 사이 벽이 가로막은 긴 벽: 누른 방 구간만. 영역·장 정면도 그 구간으로 다시 본다
            a, b = seg
            at = lambda s_mm, d=0.0: [round(fr["origin"][i] + fr["r"][i] * s_mm / 1000 + fr["v"][i] * (fr["face"] + d), 4) for i in (0, 1)]  # noqa: E731
            sub = wall_side(at(a), at(b), zones, at(min(max(to_s(fr, toward)[0], a), b), 0.4))
            if sub:
                side, inward = sub, list(sub["inward"])
        lay = layout(wall, {"start_mm": {"base": 0, "wall": 0}, "rows": {"base": [], "wall": []}}, {})
        if seg:
            for t in TIERS:
                lay["usage"][t]["free"] = [(max(x, seg[0]), min(y, seg[1])) for x, y in lay["usage"][t]["free"] if min(y, seg[1]) - max(x, seg[0]) > 1]
        skip = {m["id"] for t in TIERS for m in run["rows"][t]} if run else set()
        skip |= {y["placement_id"] for y in p["scene_state"]["placements"] if y.get("in_cab") in skip}
        for x in self._wall_things(p, fr, lay, skip):  # 벽 앞 가구·가전은 자리를 차지한다
            if x["y0"] < THING_TOP_MM:
                for t in TIERS:
                    lay["usage"][t]["free"] = [seg for a, b in lay["usage"][t]["free"] for seg in _cut((a, b), (x["s0"], x["s1"]))]
        gaps = _gaps(lay, "tall")
        return {"wall": wall, "run": run, "side": side, "room": _side_room(side) if side else None, "inward": inward,
                "lay": lay, "ceiling": (wall.get("ceiling") or {}).get("mm"), "gap": max((b - a for a, b in gaps), default=0.0),
                "seg": seg, "skip": skip}

    @staticmethod
    def _cab_segment(room, wall: dict, fr: dict, toward) -> tuple[float, float] | None:
        """누른 자리(toward)가 든 벽 구간 [a, b] mm. 장 쪽으로 뻗은 다른 벽(방 사이 벽, T자)이 긴 벽을 나눈다.
        양 끝 모서리 벽은 inset이 이미 뺐으니 보지 않는다. 나누는 벽이 없으면 None"""
        L = fr["L"] * 1000
        cuts = []
        for o in room.walls:
            if o.wall_id in wall["wall_ids"]:
                continue
            (s0, d0), (s1, d1) = to_s(fr, tuple(o.start)), to_s(fr, tuple(o.end))
            if min(d0, d1) > SEG_TOUCH_MM or max(d0, d1) < SEG_REACH_MM:  # 이 벽에 닿아 장 쪽으로 뻗은 벽만
                continue
            if abs(d1 - d0) > 1:  # 장 깊이 띠(0 ~ SEG_REACH) 안에서 차지하는 자리
                ss = [s0 + (s1 - s0) * (min(max(d, min(d0, d1)), max(d0, d1)) - d0) / (d1 - d0) for d in (0.0, SEG_REACH_MM)]
            else:
                ss = [s0, s1]
            half = _thick(o) * 500
            lo, hi = min(ss) - half, max(ss) + half
            if hi > SEG_END_MM and lo < L - SEG_END_MM:
                cuts.append((lo, hi))
        if not cuts:
            return None
        sc = to_s(fr, toward)[0]
        for lo, hi in cuts:  # 그 벽 두께 안을 눌렀으면 가까운 쪽 방으로
            if lo < sc < hi:
                sc = lo - 1 if sc - lo < hi - sc else hi + 1
        a = max((hi for lo, hi in cuts if hi <= sc), default=0.0)
        b = min((lo for lo, hi in cuts if lo >= sc), default=L)
        return (max(a, 0.0), min(b, L)) if b > a else None

    # ---- 모델 ----
    def _cab_bay(self, sku: str) -> dict | None:
        """모델 → {preset, w, h, rule}: 그 모델을 넣는 장 칸 크기 (공식 설치 기준이 있으면 그 치수, 없으면 몸체 + 설치 여유)"""
        prod = self.catalog.get(sku)
        pre = BAY_FOR.get(prod.category)
        if not pre:
            return None
        try:
            cfg = self._run_cfg({"preset": pre, "app": {"sku": sku}}, None)
        except Exception:  # noqa: BLE001 - 이 장에 못 넣는 모델 (종류·치수 정보 없음)
            return None
        o = cfg.get("outer_mm") or {}
        if not o.get("w"):
            return None
        return {"preset": pre, "w": float(o["w"]), "h": float(o.get("h") or 0), "d": float(o.get("d") or 0), "low": band(cfg) == "base",
                "kind": cfg["kind"], "upper_h": float(cfg["parts"].get("upper_h") or 0),
                "rule": bay.is_bay_rule(self.cab_rules.get(sku))}

    def _cab_models(self, cat: str, sp: dict, memo: dict | None = None) -> list[dict]:
        """이 벽 빈 자리에 칸이 들어가는 모델 (MAX_MODELS개, 첫 번째가 추천). 빌트인이 있는 종류는 빌트인만 (편집기 목록과 같은 규칙)."""
        if memo is not None and cat in memo:
            return memo[cat]
        live = [p for p in self.catalog.products if p.category == cat and p.on_sale and not p.demo_only and p.product_dims_mm.w]
        if not live:  # 가상 데이터만 있는 종류 (시험 카탈로그)
            live = [p for p in self.catalog.products if p.category == cat and p.on_sale and p.product_dims_mm.w]
        built = [p for p in live if (p.install_type or "").startswith("built_in")]
        out = []
        for prod in built or live:
            b = self._cab_bay(prod.sku)
            if b is None or b["w"] > sp["gap"] + 0.5 or (sp["ceiling"] and b["h"] > sp["ceiling"]):
                continue
            out.append({"id": prod.sku, "sku": prod.sku, "label": re.sub(r"^LG\s*", "", prod.name), "width_mm": round(b["w"]),
                        "rule": b["rule"], "price_krw": prod.price_krw,
                        # 칩에는 숫자만, 모델 코드·설치 기준은 툴팁
                        "meta": " · ".join(x for x in (f"칸 폭 {round(b['w']):,}",
                                                       f"{prod.price_krw // 10_000:,}만 원" if prod.price_krw else None) if x),
                        "sub": f"{prod.sku} · {'LG 설치 기준 있음' if b['rule'] else '설치 기준 확인 필요'}"})
        out.sort(key=lambda c: not c["rule"])  # 공식 설치 기준이 있는 모델 먼저 (그 안에서는 카탈로그 순서)
        out = out[:MAX_MODELS]
        for i, c in enumerate(out):
            c["recommended"] = i == 0
        if memo is not None:
            memo[cat] = out
        return out

    def _cab_model_q(self, cat: str, models: list[dict], when: dict | None = None) -> dict:
        q = {"key": f"model:{cat}", "category": cat, "question": f"{josa(_ko(cat), '은는')} 어떤 모델로 넣을까요?",
             "choices": models, "one": "이 벽에 들어가는 모델이 하나예요"}
        return {**q, "when": when} if when else q

    # ---- 1차: 묻기 ----
    def _cab_agent(self, pid: str, wall_id: str, prompt: str, toward=None, label: str = "") -> dict:
        """맞춤장을 짜기 전에 정할 것만 하나씩 묻는다. 돌려줌: {type: agent, action: cabinet, message, cab, questions}"""
        room, p = self.get_room(pid), self.get_project(pid)
        said = read_cab(prompt)
        wall = self._wall_info(room, wall_id, p)
        has_run = any(wall["wall_id"] in r.get("wall_ids", [r["wall_id"]]) for r in self._runs(p))
        if toward is None and not has_run:
            zoned = [s for s in wall_sides(wall["start"], wall["end"], self.list_zones(pid)) if s["zone_id"]]
            named = [s for s in zoned if _side_room(s) in said["spaces"]]
            if len(named) == 1:
                toward = named[0]["inward"]
            elif len(zoned) == 2 and zoned[0]["zone_id"] != zoned[1]["zone_id"]:
                return self._cab_side_q(wall, zoned, said, prompt, label)
        sp = self._cab_space(room, p, wall_id, toward)
        kind, memo = sp["room"], {}
        if kind is None and "kitchen" in said["spaces"]:  # 영역이 없는 집에서 '주방 벽에…': 주방으로 짠다
            kind = "kitchen"
        hostable = [c for c in said["apps"] if c in BAY_FOR][:MAX_APPS]
        notes = [f"{josa(_ko(c), '은는')} 장에 넣는 칸이 없어 뺐어요." for c in said["apps"] if c not in BAY_FOR]
        questions, apps_said = [], []
        for c in hostable:
            models = self._cab_models(c, sp, memo)
            if models:
                apps_said.append(c)
                questions.append(self._cab_model_q(c, models))
            else:
                notes.append(f"이 벽 빈 자리({round(sp['gap']):,} mm)에 들어가는 {josa(_ko(c), '이가')} 없어요.")
        offer = [c for c in (ROOM_APPS.get(kind, OTHER_APPS) if kind else OTHER_APPS)
                 if c not in apps_said and c not in said["drop"] and self._cab_models(c, sp, memo)]
        none = {"id": "none", "label": "없어요" if apps_said else "장만 짜기", "recommended": False}
        key = "more" if apps_said else "apps"
        if offer:
            choices = [{"id": c, "label": _ko(c), "recommended": False} for c in offer] + [none]
            (none if apps_said or kind != "kitchen" else choices[0])["recommended"] = True
            questions.append({"key": key, "question": "같이 넣을 가전이 더 있나요?" if apps_said else "장에 넣을 가전이 있나요?",
                              "choices": choices})
            questions += [self._cab_model_q(c, self._cab_models(c, sp, memo), {key: [c]}) for c in offer]
        fills = ROOM_FILLS.get(kind, ROOM_FILLS[None])
        fill = said["fill"] if said["fill"] in FILLS else None
        rec = self._cab_default_fill(kind, sp, [BAY_FOR[c] for c in apps_said])
        fill_q = {"key": "fill", "question": "가전 칸 옆 남은 벽은 어떻게 채울까요?" if apps_said or offer else "남은 벽은 어떻게 채울까요?",
                  "choices": [{"id": f, "label": FILLS[f]["label"], "sub": FILLS[f].get("sub"), "recommended": f == rec} for f in fills]}
        pal = {x["id"]: x for x in palette()["panel"]}
        finish_q = {"key": "finish", "question": "문 색은 어떻게 할까요?",
                    "choices": [{"id": f, "label": pal[f]["label"], "hex": pal[f]["hex"], "recommended": i == 0} for i, f in enumerate(FINISHES)]}
        if fill is None:
            questions.append(fill_q)
        if said["finish"] is None:
            questions.append(finish_q)
        if said["at"] is None and (apps_said or offer):
            q = {"key": "at", "question": "가전 칸은 어느 끝에 둘까요? (벽을 바라볼 때)",
                 "choices": [{"id": "left", "label": "왼쪽 끝", "recommended": True}, {"id": "right", "label": "오른쪽 끝", "recommended": False}]}
            questions.append(q if apps_said else {**q, "when": {"apps": offer}})
        if sp["run"] is not None:
            notes.append("이 벽에 있던 맞춤장은 저장할 때 새 안으로 바뀌어요.")
        side = sp["side"]
        cab = {"wall_id": sp["wall"]["wall_id"], "toward_xz": sp["inward"], "room": kind, "label": label, "prompt": prompt,
               "zone": {k: side[k] for k in ("zone_id", "purpose", "name")} if side and side.get("zone_id") else None,
               "said": {"apps": apps_said, "fill": fill, "finish": said["finish"], "at": said["at"]},
               "answers": {"apps": [], "fill": fill, "finish": said["finish"], "at": said["at"]}}
        what = f"{'·'.join(_ko(c) for c in apps_said)} 칸을 넣고 " if apps_said else ""
        spot = _where(side) if not label else f"{label}의 {_where(side)}" if side and side.get("zone_id") else label
        head = f"{spot}에 맞춤장을 짤게요. {what}빈 벽 {round(sp['gap']):,} mm를 채워요."
        ask = " 정할 것만 하나씩 물을게요." if questions else ""
        # 띄운 뒤 고치기 칩이 다시 묻는 질문 (채우기·문 색)과 더 넣을 수 있는 가전
        options = {"fill": fill_q, "finish": finish_q, "more": [{"id": c, "label": _ko(c)} for c in offer]}
        return {"type": "agent", "action": "cabinet", "step": "ask", "cab": cab, "questions": questions, "options": options,
                "message": " ".join([head + ask, *notes])}

    def _cab_side_q(self, wall: dict, zoned: list[dict], said: dict, prompt: str, label: str) -> dict:
        """벽 양쪽이 다 공간이고 누른 쪽도 말한 공간도 없으면: 어느 쪽에 짤지 먼저 묻는다 (답하면 그 쪽으로 다시 묻기 시작)"""
        want = {c for c in said["apps"]}
        rank = lambda s: (not (want & set(ROOM_APPS.get(_side_room(s)) or [])),  # noqa: E731 - 말한 가전을 두는 방 먼저
                          SIDE_RANK.index(r) if (r := _side_room(s)) in SIDE_RANK else len(SIDE_RANK))
        sides = sorted(zoned, key=rank)
        choices = [{"id": f"side{s['sign']}", "label": _zone_ko(s), "purpose": s["purpose"],
                    "toward_xz": s["inward"], "recommended": i == 0} for i, s in enumerate(sides)]
        cab = {"wall_id": wall["wall_id"], "toward_xz": None, "room": None, "label": label, "prompt": prompt, "zone": None,
               "said": {"apps": [], "fill": None, "finish": None, "at": None}, "answers": {}}
        return {"type": "agent", "action": "cabinet", "step": "side", "cab": cab,
                "questions": [{"key": "side", "question": "벽 양쪽이 다 공간이에요. 어느 쪽에 짤까요?", "choices": choices}],
                "message": f"{label + ' ' if label else ''}벽은 {' · '.join(c['label'] for c in choices)} 사이에 있어요."}

    def _cab_default_fill(self, kind: str | None, sp: dict, bays: list[str], line: bool = True) -> str:
        fills = ROOM_FILLS.get(kind, ROOM_FILLS[None])
        if kind == "bedroom" and sp["side"] and is_dress(sp["side"].get("name")):
            return "dressroom"
        if "kitchen" in fills and line:
            return "kitchen"
        if "base_wall" in fills and any(b in LOW_BAYS for b in bays):
            return "base_wall"
        return next(f for f in fills if f != "kitchen")

    # ---- 2차: 계산 ----
    def cab_plan(self, pid: str, wall_id: str, toward, answers: dict | None) -> dict:
        """답으로 맞춤장 안을 계산한다 (저장 안 함). 가전 칸은 빈 벽 한쪽 끝, 남은 폭은 고른 장, 문 색은 모든 장 앞면에.
        놓아 보고 '안 됨'인 수납장은 뺀다 (가전 칸은 남기고 판정을 알린다).
        돌려줌: {wall_id, room, zone, inward_xz, run_id, rows: {base, wall}, answers, summary: [줄], message}"""
        from .service import Invalid

        room, p = self.get_room(pid), self.get_project(pid)
        sp = self._cab_space(room, p, wall_id, toward)
        a = dict(answers or {})
        fixed, tall = [], {}
        for sku in list(dict.fromkeys(a.get("apps") or []))[:MAX_APPS]:
            b = self._cab_bay(sku)
            if b is None:
                raise Invalid(f"{sku}는 맞춤장 칸에 넣을 수 없는 제품이에요")
            fixed.append({"preset": b["preset"], "w": b["w"], "app": {"sku": sku}, "_low": b["low"]})
            if not b["low"]:
                tall[sku] = b
        # 키큰 가전 칸(냉장고·김치냉장고장)과 옆 키큰장은 가장 깊은·높은 칸에 맞춘다: 앞면·윗면·천장 마감이 한 줄
        # (지예 12-22 '옆 장 문이 120 mm 뒤', '김치냉장고가 냉장고보다 튀어나온다'). 높이는 위 수납장으로만 맞춰 가전 칸 안쪽은 그대로
        line = (max(b["h"] for b in tall.values()), max(b["d"] for b in tall.values())) if tall else None
        kind = sp["room"]
        fill = a.get("fill") if a.get("fill") in FILLS else self._cab_default_fill(kind, sp, [f["preset"] for f in fixed])
        pal = {x["id"]: x for x in palette()["panel"]}
        finish = a.get("finish") if a.get("finish") in pal else None
        at = a.get("at") if a.get("at") in ("left", "right") else "left"
        a.update(fill=fill, finish=finish, at=at, apps=[f["app"]["sku"] for f in fixed])
        side = sp["side"]
        out = {"wall_id": sp["wall"]["wall_id"], "room": kind, "inward_xz": sp["inward"], "run_id": (sp["run"] or {}).get("run_id"),
               "zone": {k: side[k] for k in ("zone_id", "purpose", "name")} if side and side.get("zone_id") else None,
               "answers": a, "rows": {"base": [], "wall": []}, "summary": [], "message": "", "blockers": [],
               # more_models: 이 벽에 들어가는 다른 모델이 있나 (없으면 화면이 '다른 OO' 칩을 안 띄운다)
               "apps_info": [{"sku": f["app"]["sku"], "category": c, "label": _ko(c), "more_models": len(self._cab_models(c, sp)) > 1}
                             for f in fixed if (c := self._cat(f["app"]["sku"]))]}

        def paint(rows):
            if finish:
                for t in TIERS:
                    for m in rows[t]:
                        m["finish"] = {"front": finish}

        notes = []
        if fill == "kitchen":
            got = self._cab_line(room, p, sp, kind, fixed, at, a.get("uppers") is not False, paint)
            if got.get("rows") is not None:
                rows, rep = got["rows"], got["rep"]
                out.update(room=kind or "kitchen", rows=rows, spots=self._cab_spots(rep, rows),
                           summary=self._cab_summary(rep, rows, fill, pal.get(finish), got["dropped"]) + got["notes"])
                by = presets()["by_id"]
                tall = lambda m: m.get("preset") in by and band(by[m["preset"]]) == "tall"  # noqa: E731
                n_app = sum(1 for m in rows["base"] if m.get("app"))
                n_tall = sum(1 for m in rows["base"] if not m.get("app") and tall(m))
                n_low = sum(1 for m in rows["base"] if not m.get("app") and m.get("kind") != "filler" and not tall(m))
                n_up = sum(1 for m in rows["wall"] if m.get("kind") != "filler" and m.get("preset") != "bay_hood")
                hood = any(m.get("preset") == "bay_hood" for m in rows["wall"])
                bits = [f"가전 칸 {n_app}개" if n_app else None, f"키큰장 {n_tall}칸" if n_tall else None,
                        f"싱크·하부장 {n_low}칸" if n_low else None, f"상부장 {n_up}칸" if n_up else None,
                        "후드장" if hood and not n_up else None]  # 상부장을 뺐으면 인덕션 위 후드장만
                out["message"] = f"{_where(side)}에 {josa(' + '.join(b for b in bits if b), ('으로', '로'))} 짰어요."
                return out
            # 주방 한 줄이 안 들어가는 벽 (짧거나 문·창이 막음): 예전 채우기로 짜고 까닭을 남긴다
            fill = self._cab_default_fill(kind, sp, [f["preset"] for f in fixed], line=False)
            a["fill"] = fill
            notes.append(f"싱크까지 든 주방 한 줄은 못 놓아 {FILLS[fill]['label']}으로 짰어요. {got['why']}".strip())

        def attempt(lay, fx):
            res = pack_wall(lay, fx, FILLS[fill]["stretch"], sp["ceiling"], at, FILLS[fill]["upper"])
            if not res["rows"]["base"] and not res["rows"]["wall"]:
                return res, None, [], 0
            ws = {f["app"]["sku"]: f["w"] for f in fx}
            for m in res["rows"]["base"] if line else []:
                b = tall.get((m.get("app") or {}).get("sku"))
                if b and b["kind"] in UPPER_BAYS and (b["h"], b["d"]) != line:
                    m["outer_mm"] = {"w": ws[m["app"]["sku"]], "h": line[0], "d": line[1]}
                    m["parts"] = {**(m.get("parts") or {}), "upper_h": b["upper_h"] + line[0] - b["h"]}
                elif not m.get("app") and band(presets()["by_id"][m["preset"]]) == "tall":
                    m["outer_mm"] = {**m["outer_mm"], "h": line[0], "d": line[1]}
            paint(res["rows"])
            rep, cuts, dropped = self._cab_try(room, p, sp, kind, res["rows"])
            return res, rep, cuts, dropped

        # 놓아 보고 '안 됨'(가구·제품·벽·문 열림·방 밖)인 자리는 빈 자리에서 빼고 다시 짠다. 가전 칸이 들어갈 자리가 없으면 짜지 않는다 (지예 12-22
        # '설치가 불가능한데 그냥 설치'). 가전 칸의 문이 110° 열리다 옆 벽이나 옆 장 손잡이에 걸리면 그쪽에 틈막이판을 넣는다 (bay.py door_l·door_r).
        # 빈 틈으로 띄우면 냉장고 옆면이 드러나고 장이 벽과 어긋나 보인다 (지예 12-22). 한 장짜리 냉장고장의 _cab_mate_rules와 같은 방식
        lay, why, blockers, pads = copy.deepcopy(sp["lay"]), None, {}, {}
        for _ in range(MAX_TRIES):
            res, rep, cuts, dropped = attempt(lay, fixed)
            if rep is None:
                break
            pads = self._cab_door_pads(rep)
            if pads:
                padded = [{**f, "w": f["w"] + sum(mm for mm, _ in pads[k].values()), "parts": {s: mm for s, (mm, _) in pads[k].items()}}
                          if (k := f["app"]["sku"]) in pads else f for f in fixed]
                res2, rep2, cuts2, dropped2 = attempt(lay, padded)
                if rep2 is None:
                    pads = {}
                else:
                    res, rep, cuts, dropped = res2, rep2, cuts2, dropped2
            why = next((c for c in cuts if c["app"]), None) or why or next(iter(cuts), None)  # 말할 까닭: 가전 칸 것이 먼저
            for c in cuts:
                blockers.update({r: None for r in c["refs"]})
            if not any(c["app"] for c in cuts):
                break
            if stuck := next((c for c in cuts if c["app"] and not c["moves"]), None):  # 어디로 옮겨도 안 된다
                why, rep = stuck, None
                break
            for c in cuts:  # 걸린 자리는 빈 자리에서 빼고 다시
                for t in TIERS:
                    lay["usage"][t]["free"] = [seg for a0, b0 in lay["usage"][t]["free"] for seg in _cut((a0, b0), (c["s0"], c["s1"]))]
        else:
            res, rep = {"rows": {"base": [], "wall": []}, "reason": None}, None
        rows = res["rows"]
        known = {o.object_id for o in room.objects}
        out["blockers"] = [{"id": r, "label": self._thing(room, p, r)["label"]} for r in blockers if r in known]
        if rep is None or not (rows["base"] or rows["wall"]) or (fixed and not any(m.get("app") for m in rows["base"])):
            names = "·".join(dict.fromkeys(_ko(self._cat(f["app"]["sku"])) for f in fixed))
            # 까닭 첫 문장만: 치우기·다른 벽은 대화 칩이 맡는다
            because = (self.AUTO_WHY.get(why["code"], "").split(". ")[0] or why["label"]) if why else res["reason"] or ""
            out["rows"] = {"base": [], "wall": []}  # 장만 남은 안도 띄우지 않는다 (말한 가전이 빠진 안)
            out["message"] = f"이 벽에는 {f'{names} 칸을' if names else '장을'} 둘 자리가 없어요. {because}".strip(" .") + "."
            out["blocked"] = {"code": why["code"] if why else None}
            return out
        out["rows"] = rows
        out["summary"] = self._cab_summary(rep, rows, fill, pal.get(finish), dropped) + notes
        out["spots"] = self._cab_spots(rep, rows)
        for mm, what in sorted({v for x in pads.values() for v in x.values()}, reverse=True):
            out["summary"].insert(1, f"문이 열리게 {what} 쪽에 틈막이판 {mm:,} mm")
        n_app = sum(1 for m in rows["base"] if m.get("app"))
        n_cab = len(rows["base"]) - n_app + len(rows["wall"])
        bits = [f"가전 칸 {n_app}개" if n_app else None, f"{FILLS[fill]['label']} {n_cab}칸" if n_cab else None]
        out["message"] = f"{_where(side)}에 {josa(' + '.join(b for b in bits if b), ('으로', '로'))} 짰어요."  # 끝이 '칸'·'개'라 ㄹ 받침은 없다
        return out

    def _cab_line(self, room, p: dict, sp: dict, kind: str | None, fixed: list[dict], at: str, uppers: bool, paint) -> dict:
        """주방 한 줄: 공간 꾸미기·빌트인 자동 채움 엔진(_asm_plan → recommender.autofill.fill_wall)으로 짜고 맞춤장 판정으로 놓아 본다.
        가전 칸 크기는 그 엔진이 모델 공식 기준으로 잰 것 그대로 (줄이거나 판정을 끄지 않는다).
        고르지 않은 인덕션은 빈 인덕션 칸으로 두고, 벽이 짧아 안 들어가면 그 칸만 빼고 알린다. 고른 가전은 빼지 않는다.
        돌려줌: {rows, rep, dropped, notes} | {rows: None, why}"""
        apps: dict = {"fridges": []}
        for f in fixed:
            key = LINE_APPS.get(f["preset"])
            if key is None or (key != "fridges" and apps.get(key)):
                return {"rows": None, "why": f"{josa(_ko(self._cat(f['app']['sku'])), '은는')} 주방 한 줄에 넣는 칸이 없어요."}
            if key == "fridges":
                apps["fridges"].append({"sku": f["app"]["sku"]})
            else:
                apps[key] = {"sku": f["app"]["sku"]}
        # 방 사이 벽이 나눈 긴 벽: 누른 방 구간만. 구간 끝은 그 방 사이 벽이라 '벽' 끝 (가전 칸 문이 열리게 틈막이판)
        seg, L = sp.get("seg"), frame(sp["wall"])["L"] * 1000
        spec = {"limit": [round(v, 1) for v in seg], "limit_wall": [s for s, inner in (("l", seg[0] > 5), ("r", seg[1] < L - 5)) if inner]} \
            if seg else None
        want = "r" if at == "right" else "l"  # 가전 칸 끝 (벽을 바라볼 때 왼쪽 = 벽 s 작은 쪽, pack_wall과 같다)
        tall = bool(apps["fridges"] or apps.get("oven"))
        sides = [want, "l" if want == "r" else "r"] if tall else [want]
        # 인덕션 칸 > 팬트리 > 고른 끝. 팬트리: 냉장고 칸 바로 옆에 하부장을 두면 그 문이 냉장고 문보다 140 mm쯤 뒤로 들어가
        # 설치 판정이 '확인 필요'(front_l·front_r)가 된다. 냉장고 칸 깊이·높이에 맞춘 키큰장을 사이에 둔다 (공간 꾸미기 안과 같다)
        # 고른 끝에 창이 있어 키큰 가전 칸이 안 서면 반대 끝, 그래도 안 되면 고르지 않은 인덕션 칸만 뺀다
        tries = [(c, pt, sd) for c in ([apps.get("cooktop")] if apps.get("cooktop") else [{"sku": None}, None])
                 for pt in ([True, False] if apps["fridges"] else [False]) for sd in sides]
        why = None  # 말할 까닭: 처음 안이 안 된 까닭 (가전 칸 판정이 먼저)
        for cook, pt, sd in tries:
            plan, _ = self._asm_plan(room, p, sp["wall"]["wall_id"], {**apps, "cooktop": cook, "pantry": pt}, sd, set(sp["skip"]),
                                     spec, sp["wall"])
            if not plan["ok"]:
                why = why or next((x["label"] for x in plan["issues"] if x.get("level") == "no"), "")
                continue
            rows = self._asm_rows(plan, {}, {})
            self._cab_line_up(rows, fixed)
            if not uppers:  # '상부장 빼 줘': 인덕션 위 후드장만 남긴다
                rows["wall"] = [r for r in rows["wall"] if r.get("preset") == "bay_hood"]
            paint(rows)
            rep, cuts, dropped = self._cab_try(room, p, sp, kind or "kitchen", rows)
            bad = next((c for c in cuts if c["app"]), None)
            if bad or not (rows["base"] or rows["wall"]):  # 가전 칸이 놓자마자 안 됨(문이 벽에 걸림 등): 다음 안으로
                why = (self.AUTO_WHY.get(bad["code"], "").split(". ")[0] or bad["label"]).strip(" .") + "." if bad else why
                continue
            notes = (["벽이 짧아 인덕션 칸은 뺐어요"] if cook is None else []) + \
                ([f"{'왼' if want == 'l' else '오른'}쪽 끝은 창·물건·문 때문에 가전 칸을 {'오른' if want == 'l' else '왼'}쪽 끝에 뒀어요"]
                 if sd != want else [])
            return {"rows": rows, "rep": rep, "dropped": dropped, "notes": notes}
        return {"rows": None, "why": why or ""}

    def _cab_line_up(self, rows: dict, fixed: list[dict]) -> None:
        """주방 한 줄의 키큰장 블록(냉장고·김치냉장고 칸, 옆 키큰장)을 가장 깊은·높은 칸에 맞춘다. 예전 채우기(cab_plan attempt)와 같은 규칙:
        깊이가 다른 두 냉장고 칸을 나란히 두면 얕은 쪽 문 앞면이 들어가고 그 문이 옆 칸에 걸린다 (지예 12-22 '김치냉장고가 튀어나온다').
        높이는 위 수납장(upper_h)으로만 맞춰 가전 칸 안쪽은 그대로"""
        tall = {f["app"]["sku"]: b for f in fixed if not f["_low"] and (b := self._cab_bay(f["app"]["sku"]))}
        if not tall:
            return
        line = (max(b["h"] for b in tall.values()), max(b["d"] for b in tall.values()))
        by = presets()["by_id"]
        for m in rows["base"]:
            b = tall.get((m.get("app") or {}).get("sku"))
            if b and b["kind"] in UPPER_BAYS and (b["h"], b["d"]) != line:
                m["outer_mm"] = {"w": (m.get("outer_mm") or {}).get("w") or b["w"], "h": line[0], "d": line[1]}
                m["parts"] = {**(m.get("parts") or {}), "upper_h": b["upper_h"] + line[0] - b["h"]}
            elif not m.get("app") and (m.get("preset") in by and band(by[m["preset"]]) == "tall"
                                       or m.get("kind") == "filler" and (m.get("outer_mm") or {}).get("h", 0) > 1200):  # 키큰장 옆 틈막이판도
                m["outer_mm"] = {**(m.get("outer_mm") or {}), "h": line[0], "d": line[1]}

    def _cab_spots(self, rep: dict, rows: dict) -> list[dict]:
        """하우니 커서가 장을 하나씩 놓을 3D 자리: 장 줄 순서(하부 → 상부)대로 {tier, xz, y(m), label}"""
        out = []
        for t in TIERS:
            for r in rows[t]:
                m = next((m for m in rep["modules"] if m["tier"] == t and abs(m["s0"] - r["s_mm"]) < 1), None)
                if m is None:
                    continue
                sku = (r.get("app") or {}).get("sku")
                out.append({"tier": t, "xz": m["center_xz"], "y": round(m["y0"] / 1000 + 0.45, 2),
                            "label": f"{_ko(self._cat(sku))} 칸" if sku else m["label"]})
        return out

    @staticmethod
    def _cab_door_pads(rep: dict) -> dict[str, dict[str, tuple[int, str]]]:
        """가전 칸 문이 110° 열리다 옆 벽·옆 장(앞으로 나온 몸·손잡이)에 걸리면 그쪽에 더 넣을 틈막이판.
        돌려줌: {가전 sku: {"filler_l"|"filler_r": (mm, "벽"|"옆 장")}}. 판정은 bay.py가 한 것 그대로"""
        out: dict = {}
        for m in rep["modules"]:
            sku = (m.get("app") or {}).get("sku")
            if m.get("tier", "base") != "base" or not sku:
                continue
            for i in (i for g in (m.get("bay") or {}).get("groups", []) for i in g["items"]):
                if i["code"] in ("door_l", "door_r") and i["verdict"] == "no_fit" and i.get("need_mm") is not None \
                        and i.get("have_mm") is not None:
                    what = "벽" if "벽에" in (i.get("note") or "") else "옆 장"
                    out.setdefault(sku, {})[f"filler_{i['code'][-1]}"] = (int(-(-(i["need_mm"] - i["have_mm"]) // 1)), what)
        return out

    def _cab_try(self, room, p: dict, sp: dict, kind: str | None, rows: dict) -> tuple[dict, list[dict], int]:
        """사본에 놓아 본다. '안 됨'인 수납장(가전 칸 말고)은 빼고 한 번 더 놓아 본다.
        돌려줌: (보고, 걸린 자리 [{s0, s1, code, label, refs(겹친 것 id), app(가전 칸인가), moves(옮기면 풀릴 수 있나)}], 뺀 칸 수).
        가전 칸: 놓자마자 '불가'가 되는 까닭(AUTO_HARD: 가구·제품·벽·문 열림·방 밖)이나 칸 판정 '불가'는 옮기면 풀릴 수 있다.
        그 밖의 '안 됨'(천장보다 높음 등)은 어디로 옮겨도 같다."""
        spec = {"wall_id": sp["wall"]["wall_id"], "absolute": True, "room": kind, "inward_xz": sp["inward"], "rows": rows}
        if sp["run"] is not None:
            spec["run_id"] = sp["run"]["run_id"]
        rep = self._run_apply(room, copy.deepcopy(p), spec, commit=False)
        mods = {m["id"]: m for m in rep["modules"]}
        cuts = []
        for i in rep["issues"]:
            m = mods.get(i.get("id"))
            if i["level"] != "no" or m is None:
                continue
            refs = [r["ref"] for r in m.get("reasons") or [] if r.get("code") in ("overlaps_object", "overlaps_placement") and r.get("ref")]
            cuts.append({"s0": m["s0"], "s1": m["s1"], "code": i["code"], "label": i.get("label") or "", "refs": refs,
                         "app": bool(m.get("app")), "moves": i["code"] in self.AUTO_HARD})
        for f in rep["fit"]:  # 가전 칸 판정 '불가' (문이 옆 장·벽에 걸림 등)
            m = mods.get(f["id"])
            if f["verdict"] == "no_fit" and m is not None and m.get("app"):
                cuts.append({"s0": m["s0"], "s1": m["s1"], "code": "bay_no_fit", "label": f"{f['label']}: {f['summary']}", "refs": [],
                             "app": True, "moves": True})
        bad = {(i["tier"], round(i["s_mm"])) for i in rep["issues"] if i["level"] == "no" and i.get("tier") and i.get("s_mm") is not None}
        dropped = 0
        for t in TIERS:
            keep = [m for m in rows[t] if m.get("app") or (t, round(m["s_mm"])) not in bad]
            dropped += len(rows[t]) - len(keep)
            rows[t][:] = keep
        if dropped:
            rep = self._run_apply(room, copy.deepcopy(p), spec, commit=False)
        return rep, cuts, dropped

    def _cab_summary(self, rep: dict, rows: dict, fill: str, fin: dict | None, dropped: int) -> list[str]:
        """대화에 남길 줄: 숫자·판정만 (자세한 이유는 편집기·툴팁에서)"""
        lines = []
        mods = {m["id"]: m for m in rep["modules"]}
        wide = {(m["tier"], round(m["s0"])): m["s1"] - m["s0"] for m in rep["modules"]}  # 놓아 본 폭 (줄에 폭이 없는 싱크·후드장도)

        def mm(ms):
            return round(sum((m.get("outer_mm") or {}).get("w") or wide.get((t, round(m["s_mm"])), 0) for t, m in ms))

        for f in rep["fit"]:
            m = mods.get(f["id"]) or {}
            sku = (m.get("app") or {}).get("sku")
            name = _ko(self._cat(sku)) if sku else f["label"]
            w = m.get("w") or (m.get("s1", 0) - m.get("s0", 0))
            lines.append(f"{name} 칸 · 폭 {round(w):,} mm · {f['verdict_ko']}")
        by = presets()["by_id"]
        talls = [m for m in rows["base"] if fill == "kitchen" and not m.get("app") and m.get("preset") in by and band(by[m["preset"]]) == "tall"]
        if talls:
            lines.append(f"키큰장 {len(talls)}칸 · {mm(('base', m) for m in talls):,} mm")
        base = [m for m in rows["base"] if not m.get("app") and m.get("kind") != "filler" and m not in talls]
        if base:
            name = "싱크·하부장" if fill == "kitchen" else "하부장" if FILLS[fill]["upper"] else FILLS[fill]["label"]  # 상부장은 아래 줄에 따로
            lines.append(f"{name} {len(base)}칸 · {mm(('base', m) for m in base):,} mm")
        ups = [m for m in rows["wall"] if m.get("kind") != "filler" and m.get("preset") != "bay_hood"]
        if ups:
            lines.append(f"상부장 {len(ups)}칸 · {mm(('wall', m) for m in ups):,} mm"
                         + (" · 인덕션 위 후드장" if any(m.get("preset") == "bay_hood" for m in rows["wall"]) else ""))
        if fin:
            lines.append(f"문 색 {fin['label']}")
        if dropped:
            lines.append(f"놓을 수 없는 장 {dropped}칸은 뺐어요")
        no = [i for i in rep["issues"] if i["level"] == "no"]
        lines += [f"안 됨: {i['label']}" for i in no[:2]]
        return lines

    # ---- 만든 뒤: 이어서 고치기 ----
    def _cab_followup(self, pid: str, prompt: str, cab: dict) -> dict | None:
        """맞춤장 대화 중 말. 맞춤장과 상관없는 말이면 None (예전 하우니 길).
        step: save(지금 안 저장) | ask(새 가전·다른 모델 묻기) | edit(답 바꿔 다시 계산) | ask(처음부터, restart)"""
        said = read_cab(prompt)
        if not says_anything(said):
            return None
        base = {"type": "agent", "action": "cabinet"}
        if said["restart"]:
            again = self._cab_agent(pid, cab["wall_id"], cab.get("prompt") or prompt, cab.get("toward_xz"), cab.get("label") or "")
            return {**again, "restart": True}
        ans = dict(cab.get("answers") or {})
        skus = list(ans.get("apps") or [])
        cats = {s: self._cat(s) for s in skus}
        changed = []
        if said["drop"]:
            gone = [s for s in skus if cats[s] in said["drop"]]
            skus = [s for s in skus if s not in gone]
            changed += [f"{josa(_ko(cats[s]), '을를')} 뺐어요" for s in gone]
        for k, word in (("fill", "채우기"), ("finish", "문 색"), ("at", "가전 칸 자리")):
            if k == "fill" and ans.get("fill") == "kitchen" and said[k] in ("base", "base_wall"):
                # 주방 한 줄에서 '상부장 빼 줘'·'상부장 달아 줘': 싱크·하부장은 두고 상부장만 (하부장만 채우기로 바꾸면 싱크가 빠진다)
                ans["uppers"] = said[k] == "base_wall"
                changed.append("상부장을 달았어요" if ans["uppers"] else "상부장을 뺐어요")
                continue
            if said[k] is not None and (k != "fill" or said[k] in FILLS):
                ans[k] = said[k]
                changed.append(f"{josa(word, '을를')} 바꿨어요")
        ans["apps"] = skus
        cab = {**cab, "answers": ans}
        new = [c for c in said["apps"] if c in BAY_FOR and c not in cats.values()]
        other = said["other_model"]
        if other == "any":
            other = next((cats[s] for s in skus if cats[s]), None)
        ask = list(dict.fromkeys(([other] if other else []) + new))
        if ask:
            room, p = self.get_room(pid), self.get_project(pid)
            sp = self._cab_space(room, p, cab["wall_id"], cab.get("toward_xz"))
            qs, none = [], []
            for c in ask:
                models = self._cab_models(c, sp)
                if c == other:  # 다른 모델: 지금 것은 빼고 보여 준다
                    models = [m for m in models if m["sku"] not in skus]
                    for i, m in enumerate(models):
                        m["recommended"] = i == 0
                if models:
                    qs.append({**self._cab_model_q(c, models), "replace": [s for s in skus if cats.get(s) == c]})
                else:
                    none.append(f"이 벽에 들어가는 {'다른 ' if c == other else ''}{_ko(c)} 모델이 없어요.")
            if qs:
                return {**base, "step": "ask", "cab": cab, "answers": ans, "questions": qs,
                        "message": " ".join(changed + none + ["어떤 모델로 넣을지 골라 주세요." if not changed else "이어서 모델을 골라 주세요."])}
            if not changed:  # 바꿀 것이 없다: 지금 안 그대로, 말로만 알린다 (빈 질문을 띄우지 않게)
                return {"type": "message", "message": " ".join(none)}
            return {**base, "step": "edit", "cab": cab, "answers": ans, "message": " ".join(changed + none)}
        if changed:
            return {**base, "step": "edit", "cab": cab, "answers": ans, "message": " ".join(changed)}
        if said["save"]:
            return {**base, "step": "save", "cab": cab, "answers": ans, "message": "지금 안으로 저장할게요."}
        return None

