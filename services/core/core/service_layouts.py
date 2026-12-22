"""주방 레이아웃 탐색·기본 조합 추천 (docs/builtin-layout/PLAN.md Phase 3). LLM 없이, 같은 집이면 같은 결과.

- 후보: 일자형(벽마다, 키큰장 양쪽) · ㄱ자(코너로 이어진 두 벽) · ㄷ자(코너 두 개로 이어진 세 벽) · 11자(마주 보는 두 벽) · 일자+아일랜드.
  방 가로·세로가 아니라 실제 벽·코너·문·창으로 판단한다 (벽마다 autofill.zones).
- 후보마다 사본에 실제로 채워 보고(AssemblyMixin._asm_fill) 판정·지표로 점수를 낸다(recommender.layout_score).
  설치 불가·막힘이 있는 후보는 추천에서 뺀다. 같은 구조(색만 다른 것 포함)는 하나만. 모자라면 있는 만큼만.
- 저장은 고른 후보를 적용할 때만 한다.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math

from recommender.assembly import RULES
from recommender.autofill import zones
from recommender.layout_score import pick, score
from recommender.runs import TIERS, WALL_GAP_MM, frame, from_s

CORNER_TOL_M = 0.3   # 두 벽 안쪽 모서리가 이만큼 안이면 코너로 잇는다
BASE_D_MM = 600      # 하부장 깊이 (프리셋)
STAND_MM = 300       # 작업 삼각형: 장 앞면에서 이만큼 앞에 선 자리
MIN_SPAN_MM = 1800   # 하부 빈 구간이 이보다 짧은 벽은 레이아웃 후보로 쓰지 않는다
LAYOUT_KO = {"straight": "일자형", "l": "ㄱ자형", "u": "ㄷ자형", "galley": "11자형", "island": "일자형 + 아일랜드",
             "peninsula": "반도형", "distributed": "여러 벽 분산형"}
ALL = ["tall", "sink", "dishwasher", "cooktop"]


def _d(key: str) -> float:
    return RULES["design_defaults"][key]["value"]


class LayoutMixin:
    def _clear_planned_zone(self,q,zone_id,keep_apps=False):
        """동일 영역의 이전 자동 설계만 교체한다. 다른 영역·수동 세트는 유지한다.
        keep_apps: 하우니와 설계하기에서는 그 장 안의 고객 가전을 지우지 않고 지금 자리에 세워 둔다 (_asm_free_apps)."""
        ss=q["scene_state"]
        asm=ss.get("kitchen_assembly") or {}
        owned=[r for r in asm.get("runs",[]) if (r.get("planning_zone_id") or (r.get("fill_spec") or {}).get("zone_id"))==zone_id]
        if any(c.get("locked") for r in owned for c in r.get("cabinets",[])):
            return False
        rids={r["run_id"] for r in owned}
        ids={row["id"] for r in self._runs(q) if r["run_id"] in rids for t in TIERS for row in r["rows"][t]}
        ids.update(p["placement_id"] for p in ss["placements"] if p.get("island") and p.get("cab") and p.get("planning_zone_id")==zone_id)
        island=asm.get("island") or {}
        if island.get("placement_id") in ids:
            asm.pop("island",None)
        if keep_apps:
            self._asm_free_apps(q,ids)
        self._drop_cabs(q,ids)
        ss["cab_runs"]=[r for r in self._runs(q) if r["run_id"] not in rids]
        if asm:
            asm["runs"]=[r for r in asm.get("runs",[]) if r["run_id"] not in rids]
        return True

    # ---- 벽 관계 ----
    def _walls_geo(self, room, p: dict) -> dict:
        out = {}
        for w in room.walls:
            info = self._wall_info(room, w.wall_id, p)
            if info["wall_id"] in out or w.wall_id in p["scene_state"].get("hidden_walls", []):
                continue
            fr = frame(info)
            L = fr["L"] * 1000
            out[info["wall_id"]] = {"fr": fr, "L": L, "ends": {"l": from_s(fr, 0, 0), "r": from_s(fr, L, 0)}}
        return out

    @staticmethod
    def _corners(geo: dict) -> list[tuple]:
        """(벽 A, A의 코너 쪽, 벽 B, B의 코너 쪽): 안쪽 모서리가 만나고 거의 직각인 두 벽."""
        out, ids = [], sorted(geo)
        for i, a in enumerate(ids):
            for b in ids[i + 1:]:
                ra, rb = geo[a]["fr"]["r"], geo[b]["fr"]["r"]
                if abs(ra[0] * rb[0] + ra[1] * rb[1]) > 0.3:
                    continue
                for sa in ("l", "r"):
                    for sb in ("l", "r"):
                        if math.dist(geo[a]["ends"][sa], geo[b]["ends"][sb]) < CORNER_TOL_M:
                            out.append((a, sa, b, sb))
        return out

    @staticmethod
    def _facing(geo: dict) -> list[tuple]:
        """(벽 A, 벽 B, 두 면 사이 거리 mm): 마주 보고(안쪽 방향이 반대) 길이가 겹치는 두 벽."""
        out, ids = [], sorted(geo)
        for i, a in enumerate(ids):
            for b in ids[i + 1:]:
                fa, fb = geo[a]["fr"], geo[b]["fr"]
                if fa["v"][0] * fb["v"][0] + fa["v"][1] * fb["v"][1] > -0.95:
                    continue
                pa, o = from_s(fa, 0, 0), from_s(fb, geo[b]["L"] / 2, 0)
                dist = ((o[0] - pa[0]) * fa["v"][0] + (o[1] - pa[1]) * fa["v"][1]) * 1000
                along = [((q[0] - pa[0]) * fa["r"][0] + (q[1] - pa[1]) * fa["r"][1]) * 1000 for q in geo[b]["ends"].values()]
                overlap = min(geo[a]["L"], max(along)) - max(0.0, min(along))
                if dist > 0 and overlap >= MIN_SPAN_MM:
                    out.append((a, b, round(dist)))
        return out

    def _span_ok(self, room, p: dict, wid: str) -> bool:
        ctx, _ = self._asm_ctx(room, p, wid, {"fridges": []}, None, set(), spec={"roles": ["none"]})
        return any(b - a >= MIN_SPAN_MM for a, b in zones(ctx)["base"])

    # ---- 후보 ----
    def _layout_specs(self, room, p: dict, *, include_galley_storage_wall: bool = False) -> list[dict]:
        geo = self._walls_geo(room, p)
        usable = {w for w in geo if self._span_ok(room, p, w)}
        res = round(WALL_GAP_MM + BASE_D_MM + _d("counter_overhang"))  # 옆 벽 장이 코너에서 차지하는 길이 (상판 앞 끝까지)
        other = {"l": "r", "r": "l"}
        specs = []
        for w in sorted(usable):
            for side in ("l", "r"):
                specs.append({"layout": "straight", "walls": [{"wall_id": w, "roles": ALL, "tall_side": side}]})
        corners = [c for c in self._corners(geo) if c[0] in usable and c[2] in usable]
        for a, sa, b, sb in corners:
            for x, sx, y, sy in ((a, sa, b, sb), (b, sb, a, sa)):  # x: 냉장고·싱크 벽(코너까지), y: 조리 벽(코너 자리 비우고 시작)
                specs.append({"layout": "l", "walls": [
                    {"wall_id": x, "roles": ["tall", "sink", "dishwasher"], "tall_side": other[sx], "corner": {sx: 0}},
                    {"wall_id": y, "roles": ["cooktop"], "tall_side": sy, "corner": {sy: res}, "lead": True}]})
        by_mid = {}
        for a, sa, b, sb in corners:  # ㄷ자: 가운데 벽이 양쪽 코너
            for x, sx, y, sy in ((a, sa, b, sb), (b, sb, a, sa)):
                by_mid.setdefault(y, {})[sy] = (x, sx)
        for mid, sides in sorted(by_mid.items()):
            if set(sides) != {"l", "r"} or sides["l"][0] == sides["r"][0]:
                continue
            (lw, ls), (rw, rs) = sides["l"], sides["r"]
            specs.append({"layout": "u", "walls": [
                {"wall_id": lw, "roles": ["tall"], "tall_side": other[ls], "corner": {ls: 0}},
                {"wall_id": mid, "roles": ["sink", "dishwasher"], "tall_side": "l", "corner": {"l": res, "r": res}, "lead": True},
                {"wall_id": rw, "roles": ["cooktop"], "tall_side": rs, "corner": {rs: res}, "lead": True}]})
        for a, b, dist in self._facing(geo):
            if a not in usable or b not in usable:
                continue
            aisle = dist - 2 * (BASE_D_MM + WALL_GAP_MM + _d("counter_overhang"))
            if aisle >= _d("galley_aisle_min"):
                specs.append({"layout": "galley", "aisle_mm": round(aisle), "walls": [
                    {"wall_id": a, "roles": ["tall", "sink", "dishwasher"], "tall_side": None},
                    {"wall_id": b, "roles": ["cooktop"], "tall_side": None, "lead": True}]})
                if include_galley_storage_wall:
                    # 한쪽에 세척·조리대를 이어 두고, 맞은편에 냉장고와 키큰 수납을 놓는 11자형.
                    for work_wall, storage_wall in ((a, b), (b, a)):
                        specs.append({"layout": "galley", "aisle_mm": round(aisle), "walls": [
                            {"wall_id": work_wall, "roles": ["sink", "dishwasher", "cooktop"], "tall_side": None},
                            {"wall_id": storage_wall, "roles": ["tall"], "tall_side": None},
                        ]})
            need = BASE_D_MM + WALL_GAP_MM + _d("counter_overhang") + 2 * _d("island_aisle_min") + _d("island_d")
            if dist >= need:
                for x in (a, b):
                    specs.append({"layout": "island", "island": True, "walls": [{"wall_id": x, "roles": ALL, "tall_side": None}]})
            pen = min(_d("island_w"), dist - _d("island_aisle_min") - WALL_GAP_MM)
            if pen >= _d("peninsula_min_len"):  # 반도형: 줄 한쪽 끝에서 방 안쪽으로 뻗는 작업대 (맞은편 벽까지 통로가 남을 때만)
                for x in (a, b):
                    for side in ("l", "r"):
                        specs.append({"layout": "peninsula", "peninsula": {"side": side, "len": round(pen)}, "walls": [
                            {"wall_id": x, "roles": ALL, "tall_side": "r" if side == "l" else "l", "reserve": {side: round(_d("island_d"))}}]})
        for s in [s for s in specs if s["layout"] in ("straight", "l")]:  # 수납 중심: 냉장고 옆에 키큰 팬트리를 더한 후보
            specs.append({**copy.deepcopy(s), "pantry": True})
        return specs

    def _asm_peninsula(self, room, q: dict, wid: str, pen: dict) -> dict | None:
        """반도형 작업대: 줄 끝 비워 둔 자리(island_d)에 벽에 붙여 방 안쪽으로 뻗는 수납형 작업대. 판정이 막히면 None."""
        fr = frame(self._wall_info(room, wid, q))
        L, d, ln = fr["L"] * 1000, _d("island_d"), pen["len"]
        s = d / 2 if pen["side"] == "l" else L - d / 2
        cfg = self._cab_cfg({"kind": "island_storage", "outer_mm": {"w": ln, "h": 900, "d": d}, "parts": {"attach_wall": True}})
        # 앞면(수납 쪽)이 줄 쪽을 보게: 왼쪽 끝이면 오른쪽(+r), 오른쪽 끝이면 왼쪽. r은 v를 −90° 돌린 방향
        yaw = fr["yaw"] + (-math.pi / 2 if pen["side"] == "l" else math.pi / 2)
        x = {"placement_id": "asm_island", "sku": "decor:cab_island_storage", "zone_id": None, "color": None, "hex": None,
             "verdict": "unknown", "reasons": [], "on": None, "tabletop": False, "kind": "decor",
             "center_xz": from_s(fr, s, WALL_GAP_MM + ln / 2), "yaw_rad": yaw, "wall_id": None,
             "size_m": [ln / 1000, 0.9, d / 1000], "base_m": 0.0, "cab": cfg}
        q["scene_state"]["placements"].append(x)
        self._rejudge_all(room, q)
        if x.get("verdict") == "no_fit":
            q["scene_state"]["placements"].remove(x)
            return None
        return {"placement_id": "asm_island", "w": ln, "d": d, "aisle_mm": _d("island_aisle_min"), "peninsula": True}

    @staticmethod
    def _take_extra_units(q, spec, extra):
        """이동을 허용한 제품만 사본에서 빼 두고, 배치가 끝나면 원래 ID로 돌려놓는다."""
        placements = q["scene_state"]["placements"]
        allow = spec.get("reuse_ids")
        zid = spec.get("zone_id")
        wid = spec["walls"][0]["wall_id"] if spec.get("scope") == "wall" else None
        def reusable(x):
            if x.get("locked") or x.get("cab") or x.get("in_cab") or x.get("stack_on") or x.get("zone_id"):
                return False
            if any(other.get("stack_on") == x["placement_id"] or other.get("on") == x["placement_id"] for other in placements):
                return False
            if allow is not None:
                return x["placement_id"] in allow
            return x.get("planned_extra") and ((zid and x.get("planning_zone_id") == zid)
                                               or (wid and x.get("planning_wall_id") == wid))

        units = []
        for a in extra:
            previous = next((x for x in placements if x["sku"] == a["sku"] and reusable(x)), None)
            if previous:
                placements.remove(previous)
            units.append({**a, "previous": previous})
        return units

    def _plan_extra_units(self, room, q, spec, extra):
        from .plan_appliances import place_extras
        placed, issues = place_extras(self, room, q, spec, extra)
        for x, unit in zip(placed, extra):
            x["planning_zone_id"] = spec.get("zone_id")
            x["planning_wall_id"] = spec["walls"][0]["wall_id"] if spec.get("scope") == "wall" else None
            previous = unit.get("previous")
            if previous:
                x["reuse_placement_id"] = previous["placement_id"]
                x["cab_made"] = False
                for key in ("color", "hex", "name", "appliance_site"):
                    if key in previous:
                        x[key] = previous[key]
        return issues

    def _try_spec(self, room, p0: dict, spec: dict, apps: dict) -> tuple[dict, dict | None]:
        """후보 하나를 사본에 채워 본다. 돌려줌: (결과, 사본 프로젝트 | 실패면 None). spec의 tall_side는 실제 고른 쪽으로 채운다.
        spec.scope(범위 → 벽 → 가전 흐름)가 있으면 이전 설계안을 통째로 빼지 않는다: 쓰는 벽의 세트만 새로 채우고 나머지 벽은 그대로."""
        from .kitchen_vision_geometry import authored_problem

        if spec.get("generated_design"):
            from .generated_kitchen_design import clean_design
            try:
                if (spec.get("scope") != "kitchen" or not spec.get("zone_id") or not spec.get("furniture_review")
                        or not spec.get("conditions_revision") or not self._selected_kitchen_zone(p0, spec["zone_id"])):
                    raise ValueError("생성 디자인은 선택한 주방의 검증된 배치안에만 적용할 수 있어요")
                if spec.get("design_profile_id"):
                    raise ValueError("생성 디자인과 수동 프로필은 함께 적용할 수 없어요")
                spec["generated_design"] = clean_design(spec["generated_design"])
                spec["composition"] = spec["generated_design"]["composition"]
            except ValueError as error:
                return {"ok": False, "issues": [{"code": "generated_design", "level": "no", "label": str(error)}]}, None
        problem = authored_problem(self, room, p0, spec, apps)
        if problem:
            return {"ok": False, "issues": [problem]}, None
        movement_advisory = spec.get("movement_priority") == "advisory"
        if spec.get("dining_mode")=="island" and not (spec.get("island") or spec.get("peninsula")):
            return {"ok":False,"issues":[{"code":"dining_seating","level":"no","label":"아일랜드에서 식사하려면 요청한 좌석을 갖춘 아일랜드·반도형 안이 필요해요"}]},None
        ref = None
        if spec.get("reference_id"):
            from recommender import style_ref
            ref = self._ref(spec["reference_id"],spec.get("reference"))
            if spec.get("reference_revision") and spec["reference_revision"] != style_ref.fingerprint(ref):
                return {"ok":False,"issues":[{"code":"reference_stale","level":"no","label":"사진 분석·가구 구성이 바뀌었어요. 미리보기를 다시 생성해 주세요"}]},None
        q = copy.deepcopy(p0)
        if spec.get("replace_appliance"):
            from .kitchen_appliance_choice import prepare_replacement
            if not prepare_replacement(self, q, spec):
                return {"ok": False, "issues": [{"code": "appliance_replace", "level": "no",
                         "label": "교체할 가전이나 설치 조건이 바뀌었어요. 배치안을 다시 만들어 주세요"}]}, None
        if spec.get("furniture_review"):
            from .service_furniture_review import apply_review
            room, invalid = apply_review(self, room, q, spec)
            if invalid:
                return {"ok": False, "issues": [{"code": "furniture_review", "level": "no", "label": invalid}]}, None
        released = set()
        if ref is not None and spec.get("photo_materials") is not None and spec.get("furniture_review") and spec.get("reuse_ids"):
            # The source cabinets stay in the scene. Release only the appliances the customer allowed to move.
            from .photo_object_changes import clear_assembly_slots
            state = q["scene_state"]
            reuse = set(spec["reuse_ids"])
            attached = [p for p in state["placements"] if p["placement_id"] in reuse and p.get("in_cab") and not p.get("cab")]
            released = {p["placement_id"] for p in attached}
            protected = set(state.get("locked") or ())
            protected.update(p.get(key) for p in state["placements"] for key in ("on", "stack_on"))
            if released & protected or any(p.get("locked") for p in attached):
                return {"ok": False, "issues": [{"code": "reuse_blocked", "level": "no",
                         "label": "잠겨 있거나 다른 물건을 받치는 가전은 옮길 수 없어요"}]}, None
            clear_assembly_slots(state, attached)
            for item in attached:
                item.pop("in_cab")
                item.pop("cab_home", None)
                item["cab_made"] = False
        apps = dict(apps)
        remaining = list(apps.pop("extra", None) or [])
        oven_wall = next((w["wall_id"] for w in spec["walls"] if "tall" in (w.get("roles") or ())), None)
        oven = next((a for a in remaining if self._built_in_oven(a)), None) if oven_wall else None
        if oven:
            remaining.remove(oven)
        extra = self._take_extra_units(q, spec, remaining)
        if spec.get("appliance_only"):
            if spec.get("clear_objects") and not spec.get("furniture_review"):
                self._area_check_clear(room, spec["clear_objects"])
                hidden = self._hidden(q)
                hidden.extend(i for i in spec["clear_objects"] if i not in hidden)
            issues = self._plan_extra_units(room, q, spec, extra)
            bad = [i for i in issues if i["level"] == "no"]
            if bad:
                return {"ok": False, "issues": bad}, None
            res = {"ok": True, "plans": [], "reports": [{"issues": issues, "fit": []}],
                   "blocking": [], "island": None}
            res["assessment"] = self._candidate_assessment(room, q, spec, res)
            res["blocking"] = res["assessment"]["installation"]["blocked_reasons"]
            return res, q
        # 새 후보가 기존 아일랜드를 이어 쓰거나 중복 생성하지 않게 소유 부재만 교체한다.
        if spec.get("furniture_review"):
            if (spec.get("island") or spec.get("peninsula")) and (q["scene_state"].get("kitchen_assembly") or {}).get("island"):
                return {"ok": False, "issues": [{"code": "kept_island", "level": "no",
                        "label": "기존에 설치된 아일랜드는 제자리에 유지해요"}]}, None
        elif spec.get("scope")=="kitchen" and spec.get("zone_id"):
            if not self._clear_planned_zone(q,spec["zone_id"],keep_apps=spec.get("reuse_ids") is not None):
                return {"ok":False,"issues":[{"code":"locked","level":"no","label":"선택 주방의 이전 설계에 잠근 장이 있어요. 잠금을 확인한 뒤 다시 설계해 주세요"}]},None
        elif spec.get("scope")=="kitchen":
            previous=(q["scene_state"].get("kitchen_assembly") or {}).pop("island",None)
            if previous:
                gone=set(previous.get("placement_ids") or [previous["placement_id"]])
                if spec.get("reuse_ids") is not None:
                    self._asm_free_apps(q,gone)
                self._drop_cabs(q,gone)
        if spec.get("clear_objects") and not spec.get("furniture_review"):  # 주방 영역에서 '치우기'로 고른 스캔 가구: 지우지 않고 숨긴다 (service_area)
            self._area_check_clear(room, spec["clear_objects"])
            hs = self._hidden(q)
            hs.extend(i for i in spec["clear_objects"] if i not in hs)
        if not spec.get("scope"):
            self._asm_clear(q)  # 지금 설계안(이전 조합)은 새 조합으로 바뀌니 빼고 본다. 손으로 만든 세트·가구는 그대로
        plans, reps = [], []
        areas = [a for a in spec.get("area") or [] if len(a) >= 3]  # 주방 영역 (service_plans가 넣는다)
        before = {x.get("placement_id") for x in q["scene_state"]["placements"]}
        protected_walls = {r["wall_id"] for r in self._runs(q)} if self._keep_existing_runs(spec) else set()
        for w in spec["walls"]:
            if w["wall_id"] in protected_walls:
                return {"ok": False, "issues": [{"code": "kept_run", "level": "no",
                        "label": "이 벽의 기존 맞춤가구를 유지해야 해서 새 장 세트를 추가할 수 없어요"}]}, None
            fs = {k: w[k] for k in ("roles", "corner", "lead", "reserve", "dw_first", "fridges", "cooktop_first", "base_order") if w.get(k) is not None}
            if spec.get("appliance_first"):
                fs.update(essential_only=True, extra_storage_mm=w.get("extra_storage_mm", 0),
                          optional_uppers=w.get("optional_uppers", False))
            if spec.get("composition") is not None:
                fs["composition"] = copy.deepcopy(spec["composition"])
            if spec.get("reuse_ids") is not None:
                fs["reuse_ids"] = list(spec["reuse_ids"])
            if spec.get("wall_range_mm") is not None:
                fs["limit"] = spec["wall_range_mm"]
                fs["range_source"] = "wall"
            if areas:
                if w.get("span_mm") is not None and (spec.get("appliance_first") or movement_advisory):
                    from recommender.runs import to_s
                    from .kitchen_area import wall_spans
                    from .service_plans import ZONE_TOUCH_M
                    fr = frame(self._wall_info(room, w["wall_id"], q))
                    lo, hi = w["span_mm"]
                    possible = wall_spans(fr, to_s, areas, fr["L"] * 1000, ZONE_TOUCH_M)
                    lim = next((([a, b] if movement_advisory else [max(a, lo), min(b, hi)]) for a, b in possible
                                if a <= lo + .2 and lo < hi and hi <= b + .2), None)
                else:
                    lim = self._area_limit(room, q, w["wall_id"], areas)
                if lim is None:
                    return {"ok": False, "issues": [{"code": "out_of_area", "level": "no",
                                                     "label": f"벽 {[x.wall_id for x in room.walls].index(w['wall_id']) + 1}이 주방 영역에 닿지 않아요"}]}, None
                if fs.get("limit"):
                    lim=[max(lim[0],fs["limit"][0]),min(lim[1],fs["limit"][1])]
                fs["limit"] = lim
                fs["zone_id"] = spec.get("zone_id")
            wall_apps = {**apps, "pantry": bool(spec.get("pantry"))}
            if oven and w["wall_id"] == oven_wall:
                wall_apps["oven"] = oven
            out = self._asm_fill(room, q, w["wall_id"], wall_apps, w.get("tall_side"), False, fs)
            if not out["ok"]:
                issues = out["plan"]["issues"]
                if fs.get("limit"):  # 영역이 벽 일부만 덮어 모자란 것인지 알 수 있게
                    basis="선택한 벽 구간 기준" if fs.get("range_source")=="wall" else "그린 주방 영역 안 구간 기준"
                    issues = [{**i, "label": f"{i['label']} ({basis})"} for i in issues]
                return {"ok": False, "issues": issues}, None
            w["tall_side"] = out["plan"]["tall_side"]
            plans.append((w["wall_id"], out["plan"]))
            reps.append(out["run"])
        dining=None
        dining_options=[None]
        if spec.get("dining_mode")=="separate":
            from .kitchen_dining import reservations,obstacles_for
            dining_options=reservations(areas[0] if areas else [],spec.get("dining_seats") or 2,
                                        obstacles_for(room,q["scene_state"],product_lookup=self.catalog.get,rule_lookup=self.cab_rules.get))
            if spec.get("dining_hint_id"):
                dining_options=[r for r in dining_options if r["hint_id"]==spec["dining_hint_id"]]
            if not dining_options:
                return {"ok":False,"issues":[{"code":"dining_space","level":"no",
                    "label":"선택 영역 안에 식탁 본체와 의자 인출 자리를 확보할 수 없어요. 영역 또는 식사 방식을 조정해 주세요"}]},None
            dining=dining_options[0]
        elif spec.get("scope")=="wall":
            from .kitchen_dining import obstacles_for,overlap
            dining=copy.deepcopy((p0["scene_state"].get("kitchen_assembly") or {}).get("dining_reservation"))
            if dining and dining.get("mode")=="separate":
                polygons=([dining["table_polygon_m"]] if dining.get("table_polygon_m") else [])+list(dining.get("clearance_polygons_m") or [])
                obstacles=obstacles_for(room,q["scene_state"],product_lookup=self.catalog.get,rule_lookup=self.cab_rules.get)
                if any(overlap(poly,ob) for poly in polygons for ob in obstacles):
                    return {"ok":False,"issues":[{"code":"dining_space","level":"no",
                        "label":"이 벽 배치가 기존 식탁 예약·의자 인출 공간과 겹쳐요. 식사 자리를 조정한 뒤 다시 계산해 주세요"}]},None
        island = None
        if (spec.get("island") or spec.get("peninsula")) and spec.get("island_function"):
            from .kitchen_island import build
            if spec.get("island_shape") and dining is not None:
                trial=copy.deepcopy(q)
                island=build(self,room,trial,{**spec,"dining_reservations":dining_options},apps,plans[0])
                if island is not None:
                    q=trial
                    dining=next(r for r in dining_options if r["hint_id"]==island["dining_hint_id"])
            else:
                for reservation in dining_options:
                    trial=copy.deepcopy(q)
                    island=build(self,room,trial,{**spec,"dining_reservation":reservation},apps,plans[0])
                    if island is not None:
                        q=trial
                        dining=reservation
                        break
            if island is None:
                reason = ("아일랜드의 본체·작업대·문 열림 공간을 확보할 수 없어요"
                          if spec.get("movement_priority") == "advisory"
                          else "선택 기능의 본체·작업대·사방 통로·문 열림을 영역 안에 확보할 수 없어요")
                return {"ok": False, "issues": [{"code": "island_blocked", "level": "no", "label": reason}]}, None
        elif spec.get("island"):
            island = self._asm_island(room, q, plans[0])
            if island is None:
                return {"ok": False, "issues": [{"code": "island_blocked", "level": "no", "label": "아일랜드 둘레 통로가 모자라거나 다른 것과 겹쳐요"}]}, None
        if spec.get("peninsula") and not spec.get("island_function"):
            island = self._asm_peninsula(room, q, plans[0][0], spec["peninsula"])
            if island is None:
                return {"ok": False, "issues": [{"code": "peninsula_blocked", "level": "no",
                                                 "label": "반도형 작업대를 둘 통로가 모자라거나 다른 것과 겹쳐요"}]}, None
        if areas:
            from .kitchen_area import foot_inside
            owned=self._candidate_placements(q,spec)
            out = [x for x in owned if x.get("center_xz") and x.get("size_m") and
                   not foot_inside(x, areas, required_front_m=(.6 if not movement_advisory and
                       (x.get("base_m") or 0)<1.4 and not x.get("in_cab") else 0))]
            if out:
                if spec.get("appliance_first"):
                    names = ", ".join(dict.fromkeys(self._label(x) for x in out))
                    return {"ok": False, "issues": [{"code": "out_of_area", "level": "no",
                        "label": f"{names}의 본체 또는 필수 앞쪽 설치 공간이 주방 영역을 벗어나요"}]}, None
                return {"ok": False, "issues": [{"code": "out_of_area", "level": "no",
                                                 "label": "주방 영역 밖으로 나가요 (장·가전 바닥 전체가 영역 안에 있어야 해요)"}]}, None
        asm = q["scene_state"]["kitchen_assembly"]
        asm["layout"] = spec["layout"]
        if spec.get("scope")!="wall":asm.pop("plan_options",None)
        if spec.get("planning_options"):
            asm["plan_options"]=copy.deepcopy(spec["planning_options"])
        asm.pop("dining_reservation",None)
        if dining:
            if dining.get("hint_id"):spec["dining_hint_id"]=dining["hint_id"]
            asm["dining_reservation"]=copy.deepcopy(dining)
        elif spec.get("dining_mode")=="island":
            if (island or {}).get("seating",0)<(spec.get("dining_seats") or 2):
                return {"ok":False,"issues":[{"code":"dining_seating","level":"no","label":"요청한 인원만큼 아일랜드 좌석과 의자 인출 공간을 확보하지 못했어요"}]},None
            asm["dining_reservation"]={"mode":"island","seats":spec.get("dining_seats") or 2,
                "label":"아일랜드 식사 자리 · 별도 식탁 없음","source":"planning_default","confirmed":False,
                "seating_bays":copy.deepcopy((island or {}).get("seating_bays") or []),
                "table_polygon_m":[],"clearance_polygons_m":[],"dimensions_mm":[],
                "assumptions":["실제 의자 높이·크기와 인출 공간 현장 확인 필요"]}
        if spec.get("zone_id"):
            asm["zone_id"]=spec["zone_id"]
            asm["zone_polygon_m"]=copy.deepcopy(areas[0])
            made_runs = {rep["run"]["run_id"] for rep in reps}
            for ar in asm.get("runs",[]):
                if ar["run_id"] in made_runs:
                    ar["planning_zone_id"]=spec["zone_id"]
        if island:
            asm["island"] = island
        reference_design = None
        photo_labels = []
        photo = spec.get("photo_materials")
        pinned = bool(ref and ref.photoPins)
        if pinned and not spec.get("design_profile_id"):
            from recommender import kitchen_palette
            isl = asm.get("island") or {}
            island_ids = set(isl.get("placement_ids") or [isl.get("placement_id")])
            members = {group: [] for group in kitchen_palette.CAB_GROUPS}
            for x in self._candidate_placements(q, spec):
                cab = x.get("cab")
                if not cab or cab["kind"] in ("filler", "end_panel"):
                    continue
                ident = x["placement_id"]
                group = "island" if ident in island_ids else kitchen_palette.group_of(cab["kind"], None, cab["outer_mm"]["h"])
                members[group].append(ident)
            material = style_ref.Materials.model_validate(photo) if photo else ref.materialPreferences
            _, photo_labels = self._photo_finish_cabinets(q, material, members, spec.get("preserve_finishes") or [], pin_colors=True)
        elif photo and spec.get("zone_id") and not spec.get("design_profile_id"):
            from recommender import style_ref
            owned_ids = {x["placement_id"] for x in self._candidate_placements(q, spec) if x.get("cab")}
            zone = self.get_zone(p0["project_id"], spec["zone_id"])
            members = {group: owned_ids.intersection(ids) for group, ids in self._profile_members(q, zone).items()}
            _, photo_labels = self._photo_finish_cabinets(q, style_ref.Materials.model_validate(photo), members,
                                                         spec.get("preserve_finishes") or [])
        from .reference_state import replace_reference_state
        if ref is not None:
            from .reference_interior import build_interior, cabinetry_report
            from recommender.cabinet import palette
            owned=self._candidate_placements(q,spec)
            owned_ids={x["placement_id"] for x in owned if x.get("cab")}
            pal=palette()
            fin={} if photo or pinned else {key:value["id"] for key,value in style_ref.finishes_for(ref,pal).items()}
            if fin:self._asm_set_finish(q,fin,placement_ids=owned_ids)
            # 상부·하부·키큰장의 관찰 색이 다르면 해당 장 그룹에만 반영한다.
            for field,kinds in (("upper",{"wall","glass_wall","hood_cab"}),("tall",{"tall","glass_tall","fridge","oven_tall","pantry"})):
                color=getattr(ref.materialPreferences,field)
                chosen=style_ref.nearest_finish(color,pal.get("panel",[]),getattr(ref.materialPreferences,field+"_kind"))
                ids={x["placement_id"] for x in owned if (x.get("cab") or {}).get("kind") in kinds}
                if not (photo or pinned) and chosen and ids:self._asm_set_finish(q,{"front":chosen["id"],"body":chosen["id"]},placement_ids=ids)
            # 아일랜드를 따로 칠한 사진이면 섬 장에만 (예: 대리석 섬)
            isl=asm.get("island") or {}
            isl_ids=set(isl.get("placement_ids") or ([isl["placement_id"]] if isl.get("placement_id") else []))&owned_ids
            chosen=style_ref.nearest_finish(ref.materialPreferences.island,pal.get("panel",[]),ref.materialPreferences.island_kind)
            if not (photo or pinned) and chosen and isl_ids:self._asm_set_finish(q,{"front":chosen["id"],"body":chosen["id"]},placement_ids=isl_ids)
            # 레퍼런스의 기본 마감 조합: 부위별 마감을 이 설계안이 만든 장에만 입힌다 (배치·치수는 그대로)
            palette_label=None
            if ref.paletteId and not photo:
                from recommender import kitchen_palette
                kp=kitchen_palette.get(ref.paletteId)
                self._asm_apply_palette(q,kp,placement_ids=owned_ids)
                palette_label=kp["label"]
            walls={w["wall_id"]:self._wall_info(room,w["wall_id"],q) for w in spec["walls"]}
            surfaces = ref
            if photo:
                materials = {"floor": None}  # Area wall/floor choices and registered floor tones keep precedence.
                if "wall" in (spec.get("preserve_finishes") or []):
                    materials["backsplash"] = None
                elif photo.get("backsplash"):
                    materials["backsplash"] = photo["backsplash"]
                surfaces = ref.model_copy(update={"materialPreferences": ref.materialPreferences.model_copy(update=materials)})
            reference_design=build_interior(room,q["scene_state"],spec,surfaces,walls)
            report=reference_design["report"]
            actual_cabinets=cabinetry_report(owned,asm.get("runs") or [],prefer_block=ref.tallUnitPreferences.block is True)
            for key in ("applied","unknown","changed"):report[key].extend(actual_cabinets[key])
            if owned_ids and fin:report["applied"].append("선택 영역 가구의 색·재질 마감")
            if owned_ids and fin.get("handle")=="push":report["applied"].append("무손잡이 플랫 도어 (푸시 마감)")
            if owned_ids and palette_label:report["applied"].append(f"마감 조합: {palette_label}")
            for _,plan in plans:
                composition=plan.get("composition") or {}
                report["applied"].extend(a["reason"] for a in composition.get("applied") or [] if a.get("reason"))
                report["excluded"].extend(a["reason"] for a in composition.get("skipped") or [] if a.get("reason"))
            lp=ref.layoutPreferences.primary
            if lp==spec["layout"]:report["applied"].append("레이아웃: "+style_ref.LAYOUT_KO[lp])
            elif lp!="unknown":report["changed"].append("레이아웃: "+style_ref.LAYOUT_KO[lp]+" → "+style_ref.LAYOUT_KO[spec["layout"]]+" (설치·동선 조건을 먼저 비교했어요)")
            if lp in ("island","peninsula") and spec["layout"]!=lp:
                report["excluded"].append(style_ref.LAYOUT_KO[lp]+": 설치·동선 우선 비교에서 선택되지 않았어요")
            if photo:
                for key, notes in style_ref.island_report(ref, island).items():
                    report[key].extend(notes)
            report["unknown"].extend(ref.unknownFields)
            for key in ("applied","changed","excluded","unknown"):report[key]=list(dict.fromkeys(report[key]))
            report["furniture"]=[{"placement_id":x["placement_id"],"kind":x["cab"]["kind"],"preset":x["cab"].get("preset"),
                                  "outer_mm":copy.deepcopy(x["cab"]["outer_mm"]),"parts":copy.deepcopy(x["cab"]["parts"]),
                                  "finish":copy.deepcopy(x["cab"]["finish"])} for x in owned if x.get("cab")]
            preset=style_ref.preset_report(ref,owned,self._category_of())
            if preset is not None:report["preset"]=preset  # 사진 프리셋 규칙과 비교. 빠진 필수 모듈은 넣지 않고 이유만
            reference={"id":ref.referenceId,"title":ref.title,"report":report,"source":ref.analyzed_by.get("source"),
                       "photo_checked":bool(ref.analyzed_by.get("photo_checked"))}
            replace_reference_state(asm,spec,reference_design,reference)
        else:
            replace_reference_state(asm,spec)
        extra_issues = self._plan_extra_units(room, q, spec, extra) if extra else []
        if released:
            used = {p["placement_id"] for p in q["scene_state"]["placements"] if p.get("in_cab")}
            used.update(p["reuse_placement_id"] for p in q["scene_state"]["placements"] if p.get("reuse_placement_id"))
            if not released <= used:
                return {"ok": False, "issues": [{"code": "reuse_blocked", "level": "no",
                         "label": "옮기기로 한 기존 가전의 새 자리를 모두 확보하지 못했어요"}]}, None
        bad = [i for i in extra_issues if i["level"] == "no"]
        if bad:
            return {"ok": False, "issues": bad}, None
        generated_report = None
        if spec.get("generated_design"):
            from .generated_kitchen_design import apply_design
            try:
                generated_report = apply_design(self, room, q, spec, source_project=p0)
                self._rejudge_all(room, q)
            except ValueError as error:
                return {"ok": False, "issues": [{"code": "generated_design", "level": "no", "label": str(error)}]}, None
        reps = [self._run_report(room, q, next(r for r in self._runs(q) if r["run_id"] == rep["run"]["run_id"]),
                                 self._wall_info(room, wid, q), []) for (wid, _), rep in zip(plans, reps)]  # 다른 벽까지 다 놓은 뒤 다시 판정
        if generated_report and reps:
            reps[0]["issues"].extend({"code": "generated_design_detail", "level": "check", "label": text} for text in generated_report["unavailable"])
            reps[0]["issues"].extend(generated_report["checks"])
        for (_,plan),rep in zip(plans,reps):
            known={(i["code"],i["label"]) for i in rep["issues"]}
            rep["issues"].extend(copy.deepcopy(i) for i in plan.get("issues") or [] if i.get("level")=="check" and (i["code"],i["label"]) not in known)
        if extra_issues and reps:
            reps[0]["issues"].extend(extra_issues)
        if reference_design and reps:
            reps[0]["issues"].extend({"code":c["code"],"label":c["label"],"level":"check"} for c in reference_design["checks"])
        if island and reps:
            reps[0]["issues"].extend({"code":c.get("code","island_geometry"),"label":c["label"],"level":"check"}
                                     for c in island.get("geometry_checks") or [] if c.get("status")!="pass")
        if dining and reps:
            reps[0]["issues"].append({"code":"dining_dimensions_assumed","level":"check",
                "label":"식탁·의자 미선택: 추천 자리 치수와 의자 인출 공간은 실제 제품 선택 후 확인 필요"})
        bad = [i["label"] for r in reps for i in r["issues"] if i["level"] == "no"]
        bad += [f"{f['label']}: {f['summary']}" for r in reps for f in r["fit"] if f["verdict"] == "no_fit"]
        res={"ok": True, "plans": plans, "reports": reps, "blocking": sorted(set(bad)), "island": island}
        if generated_report:
            res["generated_design_report"] = generated_report
        if reference_design:res["reference_result"]=reference_design["report"]
        if photo:
            report = res.setdefault("reference_result", {"applied": [], "changed": [], "excluded": [], "unknown": []})
            report["applied"].extend(photo_labels)
            for part, label in (("wall", "벽"), ("floor", "바닥")):
                if (spec.get("area_finishes") or {}).get(part):
                    report["applied"].append(f"선택 영역의 {label} 마감 반영")
        if spec.get("furniture_moves"):
            from .service_furniture_review import placed_review_issue
            blocked = placed_review_issue(self, room, q, spec)
            if blocked:
                return {"ok": False, "issues": [{"code": "furniture_review", "level": "no", "label": blocked}]}, None
        if spec.get("scope") or spec.get("zone_id") or spec.get("island_function"):
            res["assessment"]=self._candidate_assessment(room,q,spec,res)
            res["blocking"]+=res["assessment"]["installation"]["blocked_reasons"]
            if not movement_advisory and (spec.get("appliance_first") or spec.get("furniture_review") or (photo and ref)):
                movement = res["assessment"]["movement"]
                routes = movement["entry_routes"] + movement["work_routes"]
                if any(not r["reachable"] or r["min_width_m"] < .9 for r in routes):
                    res["blocking"].append("가전 작업 위치까지 필요한 900 mm 통로를 확보하지 못했어요")
                if movement["operation_unreachable"]:
                    res["blocking"].append("식기세척기 문을 연 상태에서 적재 위치에 접근할 수 없어요")
        return res,q

    def _area_limit(self, room, q: dict, wall_id: str, areas: list) -> list[float] | None:
        """이 벽에서 주방 영역이 덮는 구간 [s0, s1] mm (영역에 안 닿은 벽이면 None)."""
        from recommender.runs import to_s

        from .kitchen_area import wall_limit
        from .service_plans import ZONE_TOUCH_M
        fr = frame(self._wall_info(room, wall_id, q))
        return wall_limit(fr, to_s, areas, fr["L"] * 1000, ZONE_TOUCH_M)

    def _asm_clear(self, q: dict) -> None:
        """설계안이 만든 세트·장·아일랜드를 장면에서 뺀다 (사본에서 다른 조합을 채워 볼 때)."""
        asm = q["scene_state"].pop("kitchen_assembly", None)
        if not asm:
            return
        rids = {r["run_id"] for r in asm.get("runs", [])}
        ids = {row["id"] for r in self._runs(q) if r["run_id"] in rids for t in TIERS for row in r["rows"][t]}
        if asm.get("island"):
            ids.update(asm["island"].get("placement_ids") or [asm["island"]["placement_id"]])
        self._drop_cabs(q, ids)
        q["scene_state"]["cab_runs"] = [r for r in self._runs(q) if r["run_id"] not in rids]

    def _asm_island(self, room, q: dict, wall_plan: tuple) -> dict | None:
        """일자 줄 앞에 수납형 아일랜드: 가장 긴 작업대 가운데 맞은편에 통로(island_aisle_min)만큼 띄운다. 판정이 막히면 None."""
        from .kitchen_island import wall_dishwasher_aisle

        wid, plan = wall_plan
        fr = frame(self._wall_info(room, wid, q))
        cts = plan["finishes"]["countertops"]
        if not cts:
            return None
        ct = max(cts, key=lambda c: c["s1"] - c["s0"])
        w = min(_d("island_w"), ct["s1"] - ct["s0"])
        if w < 2 * _d("storage_min_w"):
            return None
        d = _d("island_d")
        aisle = max(_d("island_aisle_min"), wall_dishwasher_aisle(self, plan))
        off = WALL_GAP_MM + BASE_D_MM + _d("counter_overhang") + aisle + d / 2
        cfg = self._cab_cfg({"kind": "island_storage", "outer_mm": {"w": w, "h": 900, "d": d}})
        x = {"placement_id": "asm_island", "sku": "decor:cab_island_storage", "zone_id": None, "color": None, "hex": None,
             "verdict": "unknown", "reasons": [], "on": None, "tabletop": False, "kind": "decor",
             "center_xz": from_s(fr, (ct["s0"] + ct["s1"]) / 2, off), "yaw_rad": fr["yaw"] + math.pi, "wall_id": None,
             "size_m": [w / 1000, 0.9, d / 1000], "base_m": 0.0, "cab": cfg}
        q["scene_state"]["placements"].append(x)
        self._rejudge_all(room, q)
        if x.get("verdict") == "no_fit":
            q["scene_state"]["placements"].remove(x)
            return None
        return {"placement_id": "asm_island", "w": w, "d": d, "aisle_mm": aisle}

    def _metrics(self, room, q: dict, res: dict) -> dict:
        pts, prep, store, fills, front = {}, 0.0, 0.0, [], True
        for (wid, plan), rep in zip(res["plans"], res["reports"]):
            fr = frame(self._wall_info(room, wid, q))
            for m in plan["modules"]:
                key = {"tall": "fridge" if m["kind"] == "fridge" else None, "sink": "sink", "cooktop": "cooktop"}.get(m["role"])
                if key and key not in pts:
                    xz = from_s(fr, m["s0"] + m["w"] / 2, WALL_GAP_MM + m["d"] + STAND_MM)
                    pts[key] = (xz[0] * 1000, xz[1] * 1000)
                if m["role"] in ("storage", "prep", "upper") or (m["role"] == "tall" and m["kind"] != "fridge"):
                    store += m["w"] * m["h"] * m["d"] / 1e6
            for ct in plan["finishes"]["countertops"]:
                used = sum(m["w"] for m in plan["modules"] if m["role"] in ("sink", "cooktop") and ct["s0"] - 0.5 <= m["s0"] < ct["s1"])
                prep += ct["s1"] - ct["s0"] - used
            fills.append((plan["fill_rate"] or {}).get("base") or 0)
            front = front and not any(i["code"] == "front_line" for i in rep["issues"])
        if res.get("island"):
            isl = res["island"]
            prep += isl["w"]
            store += isl["w"] * (900 - 30 - 80) * isl["d"] / 1e6  # 상판·다리 뺀 몸체
        return {"points": pts, "prep_mm": prep, "storage_l": store, "fill_rate": sum(fills) / len(fills) if fills else 0,
                "front_ok": front, "utilities_known": False}

    def assembly_candidates(self, pid: str, apps: dict | None = None, skus: list[str] | None = None) -> dict:
        """이 집에 맞는 기본 조합(최대 4개). 하우니·LLM 없이 규칙으로. 저장하지 않는다.
        skus(고객이 고른 가전)가 있으면 그 모델로 만들고, 조합에 못 넣는 것은 not_placed에 까닭과 같이."""
        room, p0 = self.get_room(pid), self.get_project(pid)
        requested = skus or [sku for _, sku in self._app_skus(apps or {})]
        if hidden := self._hidden_new_models(p0, requested, ()):
            raise self._invalid(f"새로 고를 수 없는 모델이에요: {' · '.join(hidden)}")
        not_placed: list[dict] = []
        if skus:
            apps, not_placed = self._plan_apps(skus)
        apps = apps or self._asm_default_apps()
        kitchen_zones=[z for z in self.list_zones(pid) if z.get("purpose")=="kitchen"]
        if kitchen_zones:
            if len(kitchen_zones)>1:
                return {"candidates":[],"tried":0,"valid":0,"valid_layouts":[],"excluded":[],"requires_zone_selection":True,
                        "note":"여러 주방 영역 중 설계할 한 영역을 먼저 선택해 주세요"}
            out=self.assembly_plans(pid,"kitchen",None,[s for _,s in self._app_skus(apps)],zone_id=kitchen_zones[0]["zone_id"])
            return {**out,"candidates":out["candidates"][:4],"valid":len(out["candidates"]),"valid_layouts":sorted({x["layout"] for x in out["candidates"]})}
        cands, why, specs = self._all_candidates(room, p0, apps)
        out = self._cands_out(cands, why, specs, apps, pick(cands))
        out["not_placed"] = not_placed
        if not out["candidates"]:  # 안 되는 까닭이 벽 앞 물건이면 그렇게 알려 준다 (실제 집에서 0개일 때 다음에 할 일)
            hidden = set(p0["scene_state"].get("hidden_objects") or [])
            scanned = [o for o in room.objects if o.object_id not in hidden]
            placed = [x for x in p0["scene_state"]["placements"] if not x.get("cab")]
            if scanned or placed:
                out["note"] = (f"벽 앞을 막는 것이 있어 조합을 만들지 못했어요 (스캔한 가구 {len(scanned)}개, 놓아 둔 제품·가구 {len(placed)}개). "
                               "'가구 치우기'로 스캔 가구를 숨기거나 놓아 둔 것을 옮기면 다시 만들어요")
        return out

    def _all_candidates(self, room, p0: dict, apps: dict, zone_id=None, composition=None) -> tuple[list[dict], dict, list[dict]]:
        """이 집에서 되는 후보 전부 (점수 포함)와, 안 되는 레이아웃의 까닭. 지금 설계안은 바뀔 것이니 빼고 본다."""
        p0 = copy.deepcopy(p0)
        selected=self._selected_kitchen_zone(p0,zone_id)
        if selected:
            walls,_=self._kitchen_walls(room,p0,None,selected["zone_id"])
            specs=self._plan_specs(room,p0,"kitchen",None,apps,walls)
            specs=self._functional_specs(room,p0,specs,walls,apps,["storage","sink","cooktop","mixed"],0)
            revision=self._planning_revision(room,p0,selected["zone_id"],[s for _,s in self._app_skus(apps)])
            for spec in specs:
                spec.update(zone_id=selected["zone_id"],area=[selected["polygon_m"]],requested_skus=[s for _,s in self._app_skus(apps)],conditions_revision=revision)
        else:
            self._asm_clear(p0)
            specs = self._layout_specs(room, p0)
            if apps.get("extra"):
                skus = [sku for _, sku in self._app_skus(apps)]
                revision = self._planning_revision(room, self.get_project(p0["project_id"]), None, skus)
                for spec in specs:
                    spec.update(scope="kitchen", requested_skus=skus, conditions_revision=revision)
        cands, why = [], {}
        for spec in specs:
            if composition is not None:
                spec["composition"] = copy.deepcopy(composition)
            res, q = self._try_spec(room, p0, spec, apps)
            if not selected and not res["ok"] and any(i["code"] == "no_room" for i in res["issues"]) and any("dishwasher" in w["roles"] for w in spec["walls"]):
                # 좁은 벽: 식기세척기를 빼면 들어가는지 (뺀 것은 카드에 까닭과 같이 보여 준다). 싱크·냉장고·조리기기는 빼지 않는다
                spec = {**copy.deepcopy(spec), "dropped": ["dishwasher"]}
                for w in spec["walls"]:
                    w["roles"] = [r for r in w["roles"] if r != "dishwasher"]
                res, q = self._try_spec(room, p0, spec, apps)
            if not res["ok"]:
                why.setdefault(spec["layout"], (res.get("issues") or [{}])[0].get("label"))
                continue
            res["assessment"]=self._candidate_assessment(room,q,spec,res)
            res["blocking"]+=res["assessment"]["installation"]["blocked_reasons"]
            sid = hashlib.sha1(json.dumps(spec, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:10]
            cands.append({"id": f"cand_{sid}", "spec": spec, "layout": spec["layout"], "walls": spec["walls"], "island": res["island"],
                          "pantry": bool(spec.get("pantry")),
                          "blocking": res["blocking"], "modules": sum(len(pl["modules"]) for _, pl in res["plans"]),
                          "_m": self._metrics(room, q, res), "_res": res,"assessment":res["assessment"]})
        for c in cands:  # 막힌 후보도 제외 까닭으로 남긴다
            if c["blocking"]:
                why.setdefault(c["layout"], c["blocking"][0])
        if any(not c["blocking"] and not c["spec"].get("dropped") for c in cands):
            cands = [c for c in cands if not c["spec"].get("dropped")]  # 다 들어가는 조합이 있으면 식기세척기를 뺀 조합은 추천하지 않는다
        top = max((c["_m"]["storage_l"] for c in cands), default=0)
        for c in cands:
            c["score"] = score(c["_m"], {"storage_l": top})
            c["score"]["total"]=None
            c["score"]["ranking"]="installation_movement_aesthetics"
        return cands, why, specs

    def _cands_out(self, cands: list[dict], why: dict, specs: list[dict], apps: dict, chosen: list[dict]) -> dict:
        out = []
        for c in chosen:
            res = c["_res"]
            checks = sorted({i["label"] for r in res["reports"] for i in r["issues"] if i["level"] == "check"}
                            | {f"{f['label']}: {f['summary']}" for r in res["reports"] for f in r["fit"] if f["verdict"] in ("unknown", "conditional")})
            out.append({"id": c["id"], "type": c["type"], "type_ko": c["type_ko"], "layout": c["layout"], "layout_ko": LAYOUT_KO[c["layout"]],
                        "spec": c["spec"], "score": c["score"], "checks": checks, "island": c["island"],
                        "assessment":c.get("assessment"),
                        # 뺀 가전은 목록·금액에서도 뺀다 (카드에 없는 가전 값을 더하지 않게)
                        "apps": {**apps, **{k: None for k in c["spec"].get("dropped", [])}},
                        "notes": (["벽이 짧아 식기세척기 자리는 뺐어요"] if c["spec"].get("dropped") else [])
                        + (["냉장고 옆에 키큰 팬트리를 더했어요"] if c["spec"].get("pantry") else []),
                        "walls": [{"wall_id": wid, "roles": w["roles"], "fill_rate": pl["fill_rate"],
                                   "modules": [{"role": m["role"], "w": m["w"], "tier": m["tier"], "sku": m.get("sku")} for m in pl["modules"]]}
                                  for (wid, pl), w in zip(res["plans"], c["walls"])]})
        valid = len([c for c in cands if not c["blocking"]])
        return {"candidates": out, "tried": len(specs), "valid": valid,
                "valid_layouts": sorted({c["layout"] for c in cands if not c["blocking"]}),
                "excluded": [{"layout": k, "layout_ko": LAYOUT_KO[k], "why": why.get(k) or "이 집 벽 구조(코너·마주 보는 벽 거리·통로 폭)로는 만들 수 없어요"}
                             for k in LAYOUT_KO if k not in {c["layout"] for c in cands if not c["blocking"]}],
                "note": None if len(out) >= 3 else "이 집 구조로 서로 다른 조합을 3개 만들지 못했어요. 확인된 것만 보여 드려요"}

    def assembly_apply_candidate(self, pid: str, spec: dict, apps: dict | None, commit: bool) -> dict:
        """고른 조합을 장면에 적용한다. 미리보기는 사본만, 확정하면 독립 설계안으로 저장한다 (조합이 쓰지 않는 벽의 세트는 그대로)."""
        if commit and spec.get("appliance_choice_preview"):
            return {"ok": False, "issues": [{"code": "partial_plan", "level": "no",
                    "label": "일부 가전만 들어간 안은 비교용 미리보기예요"}]}
        room, p0 = self.get_room(pid), self.get_project(pid)
        apps = apps or self._asm_default_apps()
        bad, res, q, latest_install, spec = self._candidate_scene(room, p0, spec, apps)
        if bad:
            return {"ok": False, "issues": bad}
        if not commit:
            return {"ok": True, "preview": True, "spec": spec, "scene_state": q["scene_state"],"assessment":res.get("assessment"),"installation":latest_install}
        if spec.get("conditions_revision") and (self.get_project(pid)["version"] != p0["version"] or self.get_room(pid) != room):
            return {"ok": False, "issues": [{"code": "planning_stale", "level": "no",
                    "label": "배치안을 확인하는 동안 집 조건이 바뀌었어요. 다시 미리 봐 주세요"}]}
        if spec.get("scope") and not spec.get("appliance_only"):
            q["scene_state"].setdefault("kitchen", {})["scope"] = "full" if spec["scope"] == "kitchen" else "wall"
        owned = self._candidate_placements(q, spec) if spec.get("scope") else []
        self._renumber(q, keep_assembly=bool(spec.get("appliance_only")))
        if spec.get("furniture_moves"):
            from .service_furniture_review import posed_review_room
            room = posed_review_room(room, q, spec)
        self._rejudge_all(room, q)  # 저장할 자리와 실제 ID로 판정한다
        operation = self._planned_appliance_motion(room, q, owned,
                                                   moved_objects=[m["object_id"] for m in spec.get("furniture_moves") or ()]) if owned else []
        issues = [{**c, "level": "no"} for c in self._appliance_operation_exclusions(operation)]
        if spec.get("scope") == "kitchen":
            issues.extend(self._planned_appliance_clearance(room, q, owned))
            issues.extend({"code": "installation_blocked", "level": "no", "ref": x["placement_id"],
                           "label": f"{self._label(x)} · 최종 자리에서 가구 본체·문 열림·설치 공간이 겹쳐요"}
                          for x in owned if self.space_verdict(x) == "no_fit")
        if issues:
            return {"ok": False, "issues": issues}
        self._asm_remember(p0, q, finishes=bool(spec.get("area_finishes")), replace_lights=bool(spec.get("generated_design")))  # 선택 영역 마감도 같은 되돌리기에 포함
        p0["scene_state"] = q["scene_state"]
        self._save_project(p0)
        out = self._rebuild(pid)
        out["assembly_result"] = {"ok": True, "spec": spec,"assessment":res.get("assessment"),"installation":latest_install}
        return out

    def _candidate_scene(self, room, p0: dict, spec: dict, apps: dict):
        """조합 하나를 사본에 채운다 (저장 안 함). 조건이 바뀌었거나 막히면 bad에 까닭.
        돌려줌: (bad | None, 결과, 사본 프로젝트, 설치 검토, 실제로 쓴 spec). 하우니 설계안(service_design)도 같은 길."""
        spec = copy.deepcopy(spec)
        if hidden := self._hidden_new_models(p0, [sku for _, sku in self._app_skus(apps)], spec.get("reuse_ids")):
            return [{"code": "catalog_hidden", "level": "no",
                     "label": f"새로 고를 수 없는 모델이에요: {', '.join(hidden)}"}], None, None, None, spec
        furniture_change = spec.get("furniture_moves") or spec.get("furniture_hide")
        if ((furniture_change and not spec.get("furniture_review")) or
                (spec.get("furniture_review") and (spec.get("scope") != "kitchen" or not spec.get("conditions_revision")
                 or spec.get("dining_mode") != "none" or spec.get("island_seating") or spec.get("island_shape") == "dining_recess"))):
            return [{"code": "furniture_review", "level": "no",
                     "label": "가구 변경을 적용할 주방 배치안을 다시 생성해 주세요"}], None, None, None, spec
        selected = self._selected_kitchen_zone(p0, spec.get("zone_id")) if spec.get("scope") == "kitchen" and spec.get("zone_id") else None
        if spec.get("scope") == "space":
            selected = self._appliance_zone(room, p0, spec.get("zone_id"))
        if apps.get("extra") or spec.get("appliance_only") or spec.get("scope") == "space":
            from .plan_eligibility import plan_eligible
            from .service_plans import SLOT_OF_CAT
            extra = apps.get("extra") or []
            if (not spec.get("conditions_revision") or not extra or
                spec.get("scope") not in ("kitchen", "space", "wall") or
                (spec.get("appliance_only") and self._roles(apps, False)) or
                any(not self._cat(a["sku"]) or not plan_eligible(a["sku"]) or
                    (spec["scope"] != "space" and self._cat(a["sku"]) in SLOT_OF_CAT) for a in extra)):
                return [{"code":"selection_mismatch","level":"no","label":"선택한 가전과 설치 조건을 다시 확인해 주세요"}], None, None, None, spec
        if spec.get("area_finishes") is not None and selected is None:
            return [{"code": "out_of_area", "level": "no", "label": "영역 마감은 설계할 주방 영역 한 곳을 선택한 배치안에서만 적용할 수 있어요"}], None, None, None, spec
        if selected:
            from .service_area_design import zone_source_issues
            bad = zone_source_issues(room, p0, spec, selected["polygon_m"])
            if bad:
                return bad, None, None, None, spec
        if spec.get("conditions_revision"):
            from collections import Counter
            from .service import Invalid
            try:
                current = self._planning_revision(room,p0,spec.get("zone_id"),spec.get("requested_skus") or [],scope=spec.get("scope") or "kitchen")
            except Invalid:
                current = None
            if current != spec["conditions_revision"]:
                return [{"code":"planning_stale","level":"no","label":"영역·가구·설비 조건이 바뀌었어요. 배치안을 다시 생성해 주세요"}], None, None, None, spec
            if Counter(s for _,s in self._app_skus(apps)) != Counter(spec.get("requested_skus") or []):
                return [{"code":"selection_mismatch","level":"no","label":"선택한 모델과 수량을 모두 유지해야 해요"}], None, None, None, spec
        spec.pop("area", None)
        if spec.get("scope") == "space":
            spec["area"] = [selected["polygon_m"]]
        if spec.get("scope") == "kitchen":  # 주방 영역은 화면이 보낸 값이 아니라 저장된 영역으로 (service_plans._kitchen_area)
            area = self._kitchen_area(p0,spec.get("zone_id"))
            if area:
                spec["area"] = area
        if selected and spec.get("photo_materials"):
            from recommender.style_ref import Materials
            area_finishes = self._photo_area_finishes(room, p0, selected, Materials.model_validate(spec["photo_materials"]),
                                                      spec.get("area_finishes"), spec.get("preserve_finishes") or (),
                                                      spec.get("photo_floor_kind"))
            if area_finishes:
                spec["area_finishes"] = area_finishes
        res, q = self._try_spec(room, p0, spec, apps)
        if not res["ok"]:
            return res["issues"], res, None, None, spec
        if spec.get("movement_priority") == "advisory" and spec.get("layout") == "l":
            from .kitchen_vision_geometry import l_counter_gap

            gap = l_counter_gap(q["scene_state"], {w["wall_id"] for w in spec["walls"]})
            if gap is None or gap > .05:
                distance = f" · 두 상판 사이 {gap*1000:,.0f} mm" if gap is not None else ""
                return [{"code": "l_counter_gap", "level": "no",
                         "label": "직각 두 벽의 상판이 같은 코너에서 이어져야 해요" + distance}], res, None, None, spec
        if res["blocking"]:
            checks = ((res.get("assessment") or {}).get("installation") or {}).get("checks") or []
            structured = [{**c, "level": "no"} for c in self._appliance_operation_exclusions(checks)]
            labels = {c["label"] for c in structured}
            issues = structured + [{"code": "blocked", "level": "no", "label": label}
                                   for label in res["blocking"] if label not in labels]
            return issues, res, None, None, spec
        effective_room = room
        if spec.get("furniture_moves"):
            from .service_furniture_review import posed_review_room
            effective_room = posed_review_room(room, q, spec)
        if spec.get("design_profile_id"):
            from .service import Invalid
            if selected is None:
                return [{"code": "design_profile_scope", "level": "no", "label": "프로필을 적용할 주방 영역을 선택해 주세요"}], res, None, None, spec
            unpainted = copy.deepcopy(q)
            try:
                owned_ids = {x["placement_id"] for x in self._candidate_placements(q, spec) if x.get("cab")}
                _, profile_ids = self._asm_apply_profile(q, spec["design_profile_id"], selected, owned_ids,
                    preserve_finishes=spec.get("preserve_finishes"), source_project=p0, finish_ids=spec)
                res["assessment"] = self._profile_rejudge(
                    effective_room, unpainted, q, selected, profile_ids,
                    movement_advisory=spec.get("movement_priority") == "advisory",
                )
                if spec.get("furniture_moves"):
                    from .service_furniture_review import placed_review_issue
                    issue = placed_review_issue(self, effective_room, q, spec)
                    if issue:
                        raise Invalid(issue)
                res["design_profile_id"] = spec["design_profile_id"]
                latest = self.get_project(p0["project_id"])
                if (latest["version"] != p0["version"] or
                        self._selected_kitchen_zone(latest, selected["zone_id"]) != selected or
                        self.get_room(p0["project_id"]) != room):
                    raise self._invalid("영역·집 조건이 바뀌었어요. 배치안을 다시 확인해 주세요")
            except Invalid as e:
                return [{"code": "design_profile_blocked", "level": "no", "label": str(e)}], res, None, None, spec
        if selected:
            from .service_area_design import zone_scene_issues
            if spec.get("area_finishes"):
                self._area_design_finishes(q, selected, spec["area_finishes"], room=room)
                if spec.get("photo_materials") and spec["area_finishes"].get("floor") and (assembly := self._asm(q)):
                    from .reference_state import clear_reference_floor
                    clear_reference_floor(assembly, selected["zone_id"])
            bad = zone_scene_issues(room, p0, q, selected["polygon_m"])
            if bad:
                return bad, res, None, None, spec
        latest_install=self._kitchen_install_review(effective_room,q,spec,placements=self._candidate_placements(q,spec))
        if apps.get("extra") and not spec.get("design_profile_id"):
            latest_install = res["assessment"]["installation"]
        if generated_report := res.get("generated_design_report"):
            details = [{"code": issue["code"], "label": issue["label"], "status": "check"}
                       for issue in generated_report["checks"]]
            details.extend({"code": "generated_design_detail", "label": text, "status": "check"}
                           for text in generated_report["unavailable"])
            for check in details:
                if check not in latest_install["checks"]:
                    latest_install["checks"].append(check)
            if details and latest_install["status"] == "pass":
                latest_install["status"] = "check"
        if latest_install["status"]=="blocked":
            return [{"code":"installation_blocked","level":"no","label":x} for x in latest_install["blocked_reasons"]], res, None, latest_install, spec
        return None, res, q, latest_install, spec

    def _renumber(self, q: dict, *, keep_assembly=False) -> None:
        """미리보기용 임시 id(run_new…, new…, asm_new, asm_island)를 저장 id로 바꾼다."""
        ss = q["scene_state"]
        ren = {x["placement_id"]: x.pop("reuse_placement_id", None) or self.db.next_id("pl") for x in ss["placements"]
               if x["placement_id"].startswith("new") or x["placement_id"] == "asm_island"}
        rruns = {r["run_id"]: self.db.next_id("run") for r in ss.get("cab_runs") or [] if r["run_id"].startswith("run_new")}
        for x in ss["placements"]:
            x["placement_id"] = ren.get(x["placement_id"], x["placement_id"])
            if x.get("in_cab"):
                x["in_cab"] = ren.get(x["in_cab"], x["in_cab"])
            if x.get("on"):
                x["on"] = ren.get(x["on"], x["on"])
            surface = x.get("installation_surface")
            if surface and surface.get("id") in ren:
                surface["id"] = ren[surface["id"]]
            run = (x.get("cab") or {}).get("run")
            if run:
                run["id"] = rruns.get(run["id"], run["id"])
        for light in ss.get("ceiling_lights") or []:
            for key in ("support_id", "table_id"):
                if light.get(key) in ren:
                    light[key] = ren[light[key]]
        for r in ss.get("cab_runs") or []:
            r["run_id"] = rruns.get(r["run_id"], r["run_id"])
            for t in TIERS:
                for row in r["rows"][t]:
                    row["id"] = ren.get(row["id"], row["id"])
        asm = ss.get("kitchen_assembly")
        if keep_assembly or not asm:
            return
        asm["assembly_id"] = self.db.next_id("asm")
        asm["status"] = "applied"
        if asm.get("island"):
            asm["island"]["placement_id"] = ren.get(asm["island"]["placement_id"], asm["island"]["placement_id"])
            if asm["island"].get("placement_ids"):
                asm["island"]["placement_ids"]=[ren.get(i,i) for i in asm["island"]["placement_ids"]]
        for ar in asm["runs"]:
            ar["run_id"] = rruns.get(ar["run_id"], ar["run_id"])
            for cb in ar["cabinets"] + ar["slots"]:
                cb["placement_id"] = ren.get(cb.get("placement_id"), cb.get("placement_id"))
