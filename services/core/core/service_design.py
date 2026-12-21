"""하우니 꾸미기 설계안 (docs/hauni-flow/PLAN.md P0-2·2-A·2-B·2-C).

한 문장(공간·스타일·예산·인원) → 주방+거실 설계안 2~3개. 판정·순위는 모두 코드가 한다 (LLM 없음).
- 해석: recommender.styles 표 (같은 말 → 같은 해석). 스타일 말이 없으면 프로젝트 스타일(패널에서 고른 것), 그것도 없으면 기본 셋.
- 인원·평수: 온보딩 답(profile)이 먼저, 없으면 스캔 바닥 면적으로 추정 (recommender.household). 15평 이하는 아일랜드·반도형 없음.
- 주방: 패널 '배치안'과 같은 엔진(assembly_plans)에 레퍼런스·식탁 인원을 넣는다. 가전은 패널 추천 순서(recommend_appliances)에서
  공식 빌트인 설치 기준이 있는 모델 먼저. 가진 가전은 후보에도 가격에도 넣지 않는다. 기존 주방장은 철거하고 계산 (service_kitchen).
- 거실: TV·거실장이 있는 벽(없으면 소파 맞은편 벽)에 TV 하부장 프리셋 중 들어가는 가장 큰 것. 그 자리 거실장은 치운다. 장 색은 주방과 같게.
- 식탁: 인원에 맞춘 크기로 지금 식탁 자리에 바꿔 놓는다.
- 벽지·바닥: 스타일 색·재질로 마감 목록 1위 (recommender.finishes).
미리 보기·적용은 한 사본에 모두 채워 저장 한 번 → 되돌리기 한 번 (service_asm_edit, 마감까지).
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import re
from functools import lru_cache

from recommender import household, style_ref
from recommender.cabinet import palette as cab_palette
from recommender.cmf import delta_e2000, hex_to_lab
from recommender.finishes import rank_finishes
from recommender.pose import Pose
from recommender.runs import frame, josa, preset_cfg, presets, ro, to_s
from recommender.styles import STYLES, interpret, pick_reference

from .ai_products import CATEGORY_KO, categories_named
from .ai_design import design_turn
from .hauni_draft import wants_design_mode
from .config import ROOT
from .hauni_intent import KITCHEN_SLOT_CATS, read_request
from .kitchen_context import planning_context, recommend_appliances
from .service_area import FRONT_M, _seg_box_dist
from .service_kitchen import CAT_SLOT, SLOTS
from .service_walls import unpaint_built_walls

KEY = "hauni_design"
TAGS = ROOT / "data" / "references" / "style_tags.json"
LIVING_PRESETS = ("tvwall", "tv_base_1800", "tv_base_1200")  # 큰 것부터 들어가는 것 하나
TV_OBJECTS = ("tvstand", "tv", "television")
TABLE_MM = {2: (800, 750), 4: (1400, 800), 6: (1800, 900), 8: (2200, 1000)}  # 식탁 인원 → 폭·깊이 (일반 규격 근사)
TABLE_H_MM = 740
CHAIR_M = 1.2  # 식탁 가운데에서 이 거리 안 의자는 그 식탁 의자
MAX_PLANS = 3
SINGLE_PLANS = 2   # 한 스타일만 말하면 참고 사진·배치를 달리한 2안
SPACE_KO = {"kitchen": "주방", "living": "거실"}
# 주방·거실이 아닌 방을 말하면 예전 꾸미기 조합(service_combos)으로 보낸다
OTHER_ROOMS = ("침실", "안방", "서재", "아이방", "드레스룸", "욕실", "화장실", "현관", "베란다", "다용도실", "세탁실", "작업실", "공부방",
               "침대", "책상", "옷장", "화장대")
ROOM_WORD = re.compile(r"(?<!주)방(?!향|법|식|금)")  # '방 꾸며 줘'의 방 (주방·방향·방법은 아님)


@lru_cache(maxsize=1)
def style_tags() -> dict:
    return json.loads(TAGS.read_text(encoding="utf-8"))["references"]


class _Stale(Exception):
    """안을 만든 뒤 집(가구·벽·장·영역)이 바뀌었다. 같은 요청으로 다시 만든다."""


DW_PRESET = "bay_dishwasher"
BASE_W = (300, 1200)  # 식기세척기 자리를 만들 때 이웃 하부장을 줄이거나 늘릴 수 있는 폭 (mm)
APPLY_FIRST = ("appliance.add",)  # 장을 먼저 바꾸고 마감을 입힌다 (새 식기세척기 칸도 같은 색이 되게)
DESIGN_V = 2  # 설계안 모양·고르는 규칙이 바뀌면 올린다: 예전 코드가 저장한 안을 다시 돌려주지 않게


def _hash(obj) -> str:
    return hashlib.sha1(json.dumps(obj, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()[:10]


class DesignMixin:
    def _main_current_edit(self, pid: str, action: str, payload: dict, *, version: int, commit: bool = False) -> dict:
        from .hauni_current_edit import current_edit

        return current_edit(self, pid, action, payload, version, commit)

    # ---- 해석: 말 → 스타일·공간·인원·평수 ----
    def _design_interpret(self, p: dict, words: list[str]) -> dict:
        if words:
            return interpret(words)
        st = p.get("style") or {}
        if st.get("style") in STYLES:  # 패널(직접 설계)에서 고른 스타일
            return {"words": [], "axes": [st["style"]], "modifiers": [], "label": STYLES[st["style"]]["label"], "spread": False,
                    "source": "project"}
        return interpret([])

    @staticmethod
    def _photo_style(colors: list[str]) -> str:
        """붙인 사진 색 → 가장 가까운 하위 스타일 (색 차이 평균이 가장 작은 것). 벽지·바닥 순위에 쓴다."""
        labs = [hex_to_lab(h) for h in colors] or [hex_to_lab("#f2f1ec")]
        def gap(sid):
            return sum(min(delta_e2000(hex_to_lab(h), lab) for h in STYLES[sid]["palette"]) for lab in labs) / len(labs)
        return min(sorted(STYLES), key=gap)

    def _design_area(self, room, p: dict) -> tuple[int | None, str | None]:
        prof = self._home(p)["profile"]
        if prof.get("area_m2"):
            return household.pyeong(prof["area_m2"]), "profile"
        m2 = sum(r.get("area_m2") or 0 for r in self.rooms(p["project_id"])["rooms"])
        return (household.pyeong(m2), "scan") if m2 else (None, None)

    def _design_spaces(self, p: dict, said: list[str], cats: list[str] | None = None) -> list[str]:
        """말한 공간 그대로. 주방 가전만 말했으면 주방. 아무것도 없으면 온보딩에서 켠 주방·거실, 그것도 없으면 둘 다."""
        if said:
            return [s for s in said if s in SPACE_KO]
        if cats and all(c in CAT_SLOT for c in cats):
            return ["kitchen"]
        on = [s for s in SPACE_KO if (self._home(p)["profile"].get("spaces") or {}).get(s, {}).get("on")]
        return on or list(SPACE_KO)

    # ---- 주방 가전: 온보딩 살 가전 → 패널 추천 순서 ----
    def _design_apps(self, room, p: dict, said: list[str], budget: int | None = None,
                     only: set[str] | None = None) -> tuple[list[dict], list[str], list[str]]:
        """주방 가전 고르기 → (가전, 안내 notes, 넣지 못한 것 left). only: 그 품목만 고르고 예산도 그 품목에만 쓴다"""
        h = self._home(p)
        planned = [x for x in h["profile"]["planned"] if x.get("category") in CAT_SLOT]
        owned = {x.get("category") for x in h["owned"]} - {x.get("category") for x in planned}
        cats = list(dict.fromkeys([x["category"] for x in planned] + [c for c in said if c in CAT_SLOT]))
        if only:
            cats = [c for c in cats if c in only]
        notes, left = [], []
        if not cats:
            cats = [c for c in household.default_kitchen(household.people_of(h["profile"])[0]) if c not in owned]
            notes.append(f"살 주방 가전을 몰라 {ro('·'.join(SLOTS[CAT_SLOT[c]]['label'] for c in cats))} 골랐어요")
        fixed = {x["category"]: x["sku"] for x in planned if x.get("sku")}
        ranked = recommend_appliances(self.catalog.products, planning_context(room, p, None), [])
        price = lambda sku: self.catalog.get(sku).price_krw or 0  # noqa: E731
        options = {}
        for cat in cats:
            if fixed.get(cat):
                options[cat] = [fixed[cat]]
                continue
            rows = [r["sku"] for r in ranked if r["category"] == cat and self._has_kitchen_motion_evidence(r["sku"])]
            if cat == "cooktop":
                rows = [sku for sku in rows if self.catalog.get(sku).install_type == "built_in"]
            if cat in ("refrigerator", "kimchi_refrigerator"):
                rows = [sku for sku in rows if self.catalog.get(sku).install_type in ("built_in", "built_in_look")]
            options[cat] = sorted(rows, key=lambda sku: not self.cab_rules.get(sku))[:4]
            if budget:
                cheapest = min((sku for sku in rows if price(sku)), key=price, default=None)
                if cheapest and cheapest not in options[cat]:
                    options[cat].append(cheapest)
            if not options[cat]:
                left.append(f"{josa(SLOTS[CAT_SLOT[cat]]['label'], '은는')} 이 집에 맞는 모델이 없어 뺐어요")
                del options[cat]
        pick = {c: v[0] for c, v in options.items()}
        if budget and sum(price(x) for x in pick.values()) > budget:
            # 각 품목의 상위 후보와 최저가를 비교해 예산 안에서 추천 순서를 가장 덜 내려간다.
            from itertools import product as each
            cs = list(options)
            fits = [combo for combo in each(*(range(len(options[c])) for c in cs))
                    if sum(price(options[c][i]) for c, i in zip(cs, combo)) <= budget]
            if fits:
                best = min(fits, key=lambda combo: (sum(combo), combo))
                pick = {c: options[c][i] for c, i in zip(cs, best)}
            else:
                notes.append("예산 안에 드는 조합이 없어 추천 순서 그대로 골랐어요")
        out = []
        for cat, sku in pick.items():
            prod = self.catalog.get(sku)
            out.append({"category": cat, "sku": sku, "name": prod.name, "price_krw": prod.price_krw,
                        "capacity_l": prod.options.get("capacity_l"), "official": bool(self.cab_rules.get(sku))})
        for c in sorted(owned & set(CAT_SLOT)):
            notes.append(f"가지고 계신 {josa(SLOTS[CAT_SLOT[c]]['label'], '은는')} 새로 사지 않아요")
        return out, notes, left

    # ---- 한 안: 주방 ----
    def _design_kitchen(self, pid: str, space: dict, skus: list[str], ref_id: str | None, seats: int,
                        rule: dict, used_layouts: set[str], photo: dict | None = None) -> dict:
        if not space["kitchen_wall"]:
            return {"space": "kitchen", "status": "blocked", "reasons": ["주방 벽을 찾지 못했어요"], "apps": []}
        got = self.assembly_plans(pid, "kitchen", space["kitchen_wall"], skus, None, space["clear"],
                                  reference_id=None if photo else ref_id, reference_analysis=photo, dining_seats=min(6, seats))
        cands = [c for c in got.get("candidates") or []
                 if c.get("can_preview", True) and (c.get("assessment") or {}).get("installation", {}).get("status") != "blocked"]
        ok = [c for c in cands if c["layout"] in rule["allowed"]]
        bent = None
        if not ok and cands and space.get("forced"):  # 고른 벽에서 평수 기준 형태가 안 나오면 나오는 형태로, 그렇다고 알린다
            ok, bent = cands, rule["why"]
        order = {k: i for i, k in enumerate(rule["prefer"])}
        photo_layout = (photo.get("layoutPreferences") or {}).get("primary") if photo else None
        ok.sort(key=lambda c: (bool(photo_layout and c["layout"] != photo_layout),
                               c["layout"] in used_layouts, order.get(c["layout"], len(order))))
        if not ok:
            why = [f"{rule['why']} 맞는 형태를 이 집에서 만들지 못했어요"] if cands else (got.get("note") and [got["note"]] or ["이 집에 들어가는 주방 배치를 만들지 못했어요"])
            return {"space": "kitchen", "status": "blocked", "reasons": why, "apps": []}
        c = ok[0]
        inst = (c.get("assessment") or {}).get("installation") or {}
        return {"space": "kitchen", "status": "check" if inst.get("status") == "check" else "ok", "layout": c["layout"],
                "bent": bent and f"고른 벽에 맞춰 {c['layout_ko']}으로 했어요 (평수 기준: {bent})",
                "layout_ko": c["layout_ko"], "wall_id": c["walls"][0]["wall_id"], "walls": [w["wall_id"] for w in c["walls"]],
                "spec": c["spec"], "apps_spec": c["apps"], "clears": c.get("clears") or [], "unplaced": c.get("unplaced") or [],
                "reference_result": c.get("reference_result") or {}, "why": (c.get("score") or {}).get("why") or {},
                "triangle": (c.get("score") or {}).get("triangle")}  # 이 안을 고른 동선 점수의 작업 삼각형 (하우니 카드도 이 값을 보인다)

    # ---- 한 안: 거실 TV 벽 ----
    def _tv_wall(self, room, p: dict) -> tuple[str | None, list[str], tuple | None]:
        """TV·거실장이 있는 벽 (그 물건 앞 FRONT_M 안). 없으면 소파 맞은편 벽. 돌려줌: (벽, 치울 거실장, TV 자리 xz)."""
        hidden = set(self._blocked_off(p))
        objs = [o for o in room.objects if o.object_id not in hidden]
        walls = [w for w in room.walls if w.wall_id not in hidden]

        def info(w):
            i = self._wall_info(room, w.wall_id, p)
            return i["start"], i["end"]

        def nearest(o):
            b = self._obj_box(o)
            return min(((_seg_box_dist(*info(w), b), w.wall_id) for w in walls), default=(math.inf, None))

        tvs = [o for o in objs if o.category in TV_OBJECTS]
        for o in tvs:
            d, wid = nearest(o)
            if d <= FRONT_M:
                stands = [x.object_id for x in tvs if x.category == "tvstand" and nearest(x)[1] == wid]
                return wid, stands, (o.position[0], o.position[2])
        sofa = next((o for o in objs if o.category == "sofa"), None)
        if sofa is None:
            return None, [], None
        _, back = nearest(sofa)
        if back is None:
            return None, [], None
        bs, be = info(next(w for w in walls if w.wall_id == back))
        a = (be[0] - bs[0], be[1] - bs[1])

        def parallel(w):  # 소파 등 벽과 거의 나란한 벽 (사이각 약 3° 안)
            s0, s1 = info(w)
            b = (s1[0] - s0[0], s1[1] - s0[1])
            return abs(a[0] * b[1] - a[1] * b[0]) <= 0.05 * math.hypot(*a) * math.hypot(*b)

        far = max((w for w in walls if w.wall_id != back), default=None,
                  key=lambda w: (parallel(w), _seg_box_dist(*info(w), self._obj_box(sofa))))
        return (far.wall_id if far else None), [], (sofa.position[0], sofa.position[2])

    def _living_fit(self, room, q: dict, front: dict | None) -> dict:
        """사본 q에 TV 벽 하부장을 놓아 본다 (q를 바꾸지 않음). 들어가는 가장 큰 프리셋과 자리."""
        wid, stands, at = self._tv_wall(room, q)
        if not wid:
            return {"space": "living", "status": "blocked", "reasons": ["거실 TV 벽(TV·거실장이나 소파 맞은편)을 찾지 못했어요"]}
        fr = frame(self._wall_info(room, wid, q))
        length = fr["L"] * 1000
        s_at = to_s(fr, at)[0] if at else None
        last = []
        for name in LIVING_PRESETS:
            w = preset_cfg(name)["outer_mm"]["w"]
            starts = [x for x in ((s_at - w / 2) if s_at is not None else None, 0.0, length - w) if x is not None]
            for s in dict.fromkeys(round(max(0.0, x)) for x in starts):
                qq = copy.deepcopy(q)
                self._hidden(qq).extend(x for x in stands if x not in self._hidden(qq))
                row = {"preset": name, **({"finish": copy.deepcopy(front)} if front else {})}
                spec = {"wall_id": wid, "room": "living", "rows": {"base": [row], "wall": []}, "start_mm": {"base": s, "wall": s}}
                rep = self._run_apply(room, qq, spec, commit=False)
                no = [i["label"] for i in rep["issues"] if i["level"] == "no"]
                if not no:
                    return {"space": "living", "status": "ok", "wall_id": wid, "preset": name,
                            "label": presets()["by_id"][name]["label"], "width_mm": w, "spec": spec, "clear": stands}
                last = no
        return {"space": "living", "status": "blocked", "wall_id": wid,
                "reasons": [f"TV 벽에 들어가는 거실장이 없어요 ({last[0]})" if last else "TV 벽에 들어가는 거실장이 없어요"]}

    # ---- 식탁 ----
    def _dining_spot(self, room, p: dict, kitchen_wall: str | None):
        hidden = set(self._blocked_off(p))
        tables = [o for o in room.objects if o.category == "table" and o.object_id not in hidden]
        if not tables:
            return None
        if kitchen_wall:
            i = self._wall_info(room, kitchen_wall, p)
            tables.sort(key=lambda o: (_seg_box_dist(i["start"], i["end"], self._obj_box(o)), o.object_id))
        return tables[0]

    def _put_dining(self, room, q: dict, seats: int, kitchen_wall: str | None) -> dict | None:
        o = self._dining_spot(room, q, kitchen_wall)
        if o is None:
            return None
        w, d = TABLE_MM[min(TABLE_MM, key=lambda k: (k < seats, abs(k - seats)))]
        size = [w / 1000, TABLE_H_MM / 1000, d / 1000]
        prod = self._item("decor:table", size)
        pose = Pose((o.position[0], o.position[2]), o.yaw_rad, None)
        hidden = self._hidden(q)
        hidden.append(o.object_id)
        # 둘레 의자는 새 식탁에 그대로 쓴다: 판정 때만 빼고 다시 둔다
        chairs = [x.object_id for x in room.objects if x.category == "chair" and x.object_id not in hidden
                  and math.dist((x.position[0], x.position[2]), pose.center_xz) <= CHAIR_M]
        hidden.extend(chairs)
        r = self._judge(room, q, prod, pose)
        for x in chairs:
            hidden.remove(x)
        if r.verdict.value == "no_fit" or r.size_m is None:
            hidden.remove(o.object_id)
            return None
        q["scene_state"]["placements"].append({
            "placement_id": "new_dining", "sku": "decor:table", "kind": "decor", "zone_id": None,
            "center_xz": list(pose.center_xz), "yaw_rad": pose.yaw_rad, "size_m": list(r.size_m), "wall_id": None,
            "verdict": r.verdict.value, "reasons": r.reasons, "hauni_design": True})
        return {"seats": seats, "width_mm": w, "depth_mm": d, "replaces": o.object_id}

    # ---- 벽지·바닥 ----
    def _design_finishes(self, axis: str, modifiers: list[str]) -> dict:
        st = STYLES[axis]
        mats = list(dict.fromkeys(st["materials"] + [m for s in modifiers for m in STYLES[s]["materials"]]))
        out = {}
        for kind in ("wall", "floor"):
            top = rank_finishes(self.finishes, kind, st["palette"], mats, prefer_texture=st[kind], top_k=1)
            if top:
                m = top[0]
                name = m.finish.name if (m.finish.brand or "") in m.finish.name else f"{m.finish.brand} {m.finish.name}"
                out[kind] = {"id": m.finish.id, "tone": m.tone.hex, "name": " ".join(name.split()),
                             "tone_name": m.tone.name, "reasons": m.reasons[:2]}
        return out

    # ---- 설계안 만들기 ----
    def _design_build(self, pid: str, req: dict) -> dict:
        room, p = self.get_room(pid), self.get_project(pid)
        it = self._design_interpret(p, req.get("style_words") or [])
        spaces = self._design_spaces(p, req.get("spaces") or [], req.get("categories"))
        prof = self._home(p)["profile"]
        people, people_src = (req["people_count"], "said") if req.get("people_count") else household.people_of(prof)
        py, area_src = self._design_area(room, p)
        rule = household.layout_rule(py)
        seats = household.dining_seats(people)
        apps, app_notes, app_left = (self._design_apps(room, p, req.get("categories") or [], req.get("budget_krw"))
                                     if "kitchen" in spaces else ([], [], []))
        skus = [a["sku"] for a in apps]
        space = self._space(room, p) if "kitchen" in spaces else {"kitchen_wall": None, "clear": []}
        if "kitchen" in spaces and req.get("wall_id"):  # 포인터로 고른 벽을 주방 벽으로 (하우니 공간 꾸미기)
            # 먼저 치운 경우(공간 꾸미기 '치우고')는 더 철거할 것이 없다. 영역 밖 물건을 철거 목록에 올려 막히지 않게
            clear = req["clear_ids"] if req.get("clear_ids") is not None else [o.object_id for o in self._clear_objs(room, p, req["wall_id"])]
            space = {**space, "kitchen_wall": req["wall_id"], "clear": clear, "forced": True}
        tags = style_tags()
        photo = req.get("photo_ref")  # 붙인 사진 분석 (레퍼런스 찾기를 대신한다)
        if photo:
            it = {**it, "axes": [self._photo_style(photo.get("colorPalette") or [])], "source": "photo"}
            pairs = [(it["axes"][0], it["modifiers"])]
        else:
            pairs = ([(a, it["modifiers"]) for a in it["axes"][:MAX_PLANS]] if len(it["axes"]) > 1
                     else [(it["axes"][0], it["modifiers"])] * SINGLE_PLANS)
        used_refs, used_layouts, plans = set(), set(), []
        budget = req.get("budget_krw")
        total = sum(a["price_krw"] or 0 for a in apps)
        for axis, mods in pairs:
            if photo:
                ref_id, ref = None, {**style_ref.describe(self._ref(None, photo)), "id": "photo", "title": "붙인 사진", "image": None}
            else:
                ref_id = pick_reference(axis, mods, tags, used_refs)
                used_refs.add(ref_id)
                ref = style_ref.describe(self._ref(ref_id, None)) if ref_id else None
            parts, left, notes = [], list(app_left), list(app_notes)
            kit = None
            if "kitchen" in spaces:
                kit = self._design_kitchen(pid, space, skus, ref_id, seats, rule, used_layouts, photo)
                if kit["status"] != "blocked":
                    used_layouts.add(kit["layout"])
                    kit["apps"] = apps
                    left += [f"{x}: 자리가 없어 넣지 못했어요" for x in kit["unplaced"]]
                    for x in (kit["reference_result"].get("excluded") or [])[:3]:
                        if "벽·바닥 마감" in x:
                            continue  # 벽지·바닥은 이 설계안이 스타일로 따로 고른다
                        name = x.split(":")[0]
                        if not rule["island"] and name in ("아일랜드형", "반도형"):
                            x = f"{name}: {rule['why']}"
                        left.append(x)
                else:
                    left += kit["reasons"]
                parts.append(kit)
            if "living" in spaces:
                parts.append({"space": "living", "status": "pending"})  # 자리는 주방을 놓은 사본에서 잰다 (_design_scene)
            fin = self._design_finishes(axis, mods)
            if ref and not ref.get("image") and not photo:
                notes.append("이 스타일의 참고 사진이 아직 없어 색·재질 표로만 맞췄어요")
            if "living" in spaces:
                notes.append("거실 참고 사진은 아직 없어 같은 스타일의 색·바닥으로 맞췄어요")
            if budget and total > budget:
                notes.append(f"주방 가전 합계 {total:,}원이 예산 {budget:,}원을 넘어요")
            plan = {"style": axis, "style_label": STYLES[axis]["label"], "modifiers": mods, "reference": ref and
                    {"id": ref["id"], "title": ref["title"], "image": ref["image"], "summary": ref["summary"]},
                    "parts": parts, "finishes": fin, "dining_seats": seats, "left_out": left, "notes": notes,
                    "price": {"total_krw": total, "budget_krw": budget, "within_budget": None if not budget else total <= budget}}
            plan["plan_id"] = "d_" + _hash([axis, mods, ref_id, kit and kit.get("spec"), fin, seats, sorted(spaces)])
            plans.append(plan)
        # 거실 자리·식탁·마감은 주방을 놓은 사본에서 실제로 채워 보고 상태와 반영한 점을 정한다
        for plan in plans:
            q, notes = self._design_scene(room, p, plan, dry=True)
            plan["left_out"] += notes
            plan["points"] = self._design_points(plan)
            plan["can_apply"] = q is not None and any(x["status"] in ("ok", "check") for x in plan["parts"])
        first = next((x for pl in plans for x in pl["parts"] if x["space"] == "kitchen" and x.get("layout_ko")), None)
        basis = {"people": people, "people_src": people_src, "pyeong": py, "area_src": area_src, "rule": rule, "seats": seats,
                 "sofa_seats": household.sofa_seats(people), "aisle_mm": household.aisle_mm(2 if (people or 0) >= 3 else 1),
                 "line": household.basis_line(people, py, first["layout_ko"] if first else "주방 없이", seats,
                                              people_src=people_src, area_src=area_src)}
        return {"request": {**req, "spaces": spaces}, "interpretation": it, "basis": basis, "plans": plans,
                "known": self._known(p) or {"text": ""}}

    def _design_points(self, plan: dict) -> list[str]:
        """안마다 반영한 점 3개: 레퍼런스 마감 → 주방 형태·가전 → 벽·바닥 → 거실."""
        out = []
        k = next((x for x in plan["parts"] if x["space"] == "kitchen" and x["status"] != "blocked"), None)
        lv = next((x for x in plan["parts"] if x["space"] == "living" and x["status"] == "ok"), None)
        if k:
            applied = k["reference_result"].get("applied") or []
            out.append(next((x for x in applied if x.startswith("마감 조합")), applied[0] if applied else
                            f"{plan['style_label']} 색으로 장 마감"))
            names = "·".join(SLOTS[CAT_SLOT[a["category"]]]["label"] for a in k["apps"])
            out.append(f"주방 {k['layout_ko']}" + (f"에 {names} 빌트인" if names else ""))
        f = plan["finishes"]
        if f.get("wall") and f.get("floor"):
            out.append(f"벽 {f['wall']['name']} · 바닥 {f['floor']['name']}")
        if lv:
            out.append(f"거실 TV 벽에 {lv['label']} (주방과 같은 문 색)")
        if plan.get("dining"):
            out.append(f"{plan['dining']['seats']}인 식탁 {plan['dining']['width_mm']} mm")
        return out[:3]

    def _design_scene(self, room, p0: dict, plan: dict, dry: bool = False) -> tuple[dict | None, list[str]]:
        """한 안을 사본에 모두 채운다 (저장 안 함). dry면 거실·식탁 결과를 plan에 적는다. 돌려줌: (사본, 못 넣은 것)."""
        notes = []
        k = next((x for x in plan["parts"] if x["space"] == "kitchen"), None)
        if k and k["status"] != "blocked":
            bad, _, q, _, _ = self._candidate_scene(room, p0, k["spec"], k["apps_spec"])
            if bad and any(x["code"] == "planning_stale" for x in bad):
                raise _Stale()
            if bad:
                return None, [x["label"] for x in bad]
        else:
            q = copy.deepcopy(p0)
        front = None
        for x in q["scene_state"]["placements"]:
            if (x.get("cab") or {}).get("finish") and x["placement_id"].startswith("new"):
                front = x["cab"]["finish"]
                break
        lv_i = next((i for i, x in enumerate(plan["parts"]) if x["space"] == "living"), None)
        if lv_i is not None:
            lv = self._living_fit(room, q, front) if dry or plan["parts"][lv_i]["status"] == "ok" else plan["parts"][lv_i]
            if dry:
                plan["parts"][lv_i] = lv
            if lv["status"] == "ok":
                self._hidden(q).extend(x for x in lv["clear"] if x not in self._hidden(q))
                rep = self._run_apply(room, q, copy.deepcopy(lv["spec"]), commit=False)
                if any(i["level"] == "no" for i in rep["issues"]):
                    notes.append("거실장이 지금 집에서는 들어가지 않아요")
            elif dry:
                notes += lv["reasons"]
        if k is not None:
            got = self._put_dining(room, q, plan["dining_seats"], k.get("wall_id"))
            if dry:
                plan["dining"] = got
                if got is None:
                    notes.append(f"{plan['dining_seats']}인 식탁을 놓을 자리(지금 식탁)를 찾지 못했어요")
        st = q["scene_state"]
        for kind, f in plan["finishes"].items():
            st.setdefault("finish_ids", {})[kind] = {"id": f["id"], "tone": f["tone"]}
            st.setdefault("materials", {})[kind] = f["tone"]
            if kind == "wall":
                st.pop("wall_colors", None)
                st.pop("room_finishes", None)
                unpaint_built_walls(st)
            else:
                st.pop("room_floors", None)
        return q, notes

    # ---- 하우니 한 문장 → 어디로 (P0-1) ----
    def _has_design(self, p: dict) -> bool:
        ss = p["scene_state"]
        return bool(ss.get("cab_runs") or (ss.get(KEY) or {}).get("applied") or (ss.get("hauni_kitchen") or {}).get("applied"))

    def _hauni_route(self, pid: str, prompt: str, photo: tuple | None, kitchen_active: bool) -> dict | None:
        """의도로 나눈다 (core/hauni_intent.py). 스타일·예산·공간 말은 '모델 고르기'(kitchen_say)로 보내지 않는다.
        돌려줌이 None이면 예전 길(제품 질문·생활 이야기·다른 방 꾸미기 조합)."""
        p = self.get_project(pid)
        if photo is None and wants_design_mode(prompt):  # "빌트인 주방 설계해줘" → 하우니와 설계하기 모드 (같은 초안)
            return {"type": "design_mode", **design_turn(prompt)}
        req = read_request(prompt, kitchen_active=kitchen_active, has_design=self._has_design(p))
        if photo is not None and ("kitchen" in req.spaces or
                                  (not req.spaces and not ROOM_WORD.search(prompt) and not any(w in prompt for w in OTHER_ROOMS))):
            from . import ai_reference
            data = self._read_photo(photo, prompt=prompt, pins=True)
            if data and data.get("photoSpace") == "not_room":
                return {"type": "message", "message": "꾸미고 싶은 방이나 주방 사진을 붙여 주세요."}
            if data and data.get("photoSpace") == "kitchen":
                if not data.get("photoPins"):
                    return {"type": "photo_retry", "message": "가구 표면에 색을 잴 위치를 찾지 못했어요. 장 앞면이 잘 보이는 사진으로 다시 시도해 주세요."}
                return self._pinned_kitchen_turn(pid, p, req, prompt, data)
            if "kitchen" in req.spaces or (data is None and ai_reference.provider()):
                return {"type": "photo_retry", "message": "주방 사진에서 마감을 읽지 못했어요. 사진을 다시 시도해 주세요."}
        if photo is None and req.intent == "pick_model":
            out = self.kitchen_say(pid, prompt)
            return {"type": "kitchen", "message": out["reply"], "kitchen": out["state"]}
        if photo is None and req.intent == "clarify":
            return {"type": "clarify", "message": "지금 배치를 고칠까요, 새 안을 만들까요?",
                    "choices": [{"label": "지금 배치 고치기", "say": f"지금 배치에서 {prompt}"},
                                {"label": "새 안 만들기", "say": f"새로 {prompt}"}]}
        if photo is None and req.intent == "edit_current" and hasattr(self, "design_edit"):
            return self.design_edit(pid, req, prompt)
        if req.intent not in ("design_request", "edit_current") and photo is None:
            return None
        if not req.spaces and (any(w in prompt for w in OTHER_ROOMS) or ROOM_WORD.search(prompt) or photo is not None):
            return None  # 주방·거실이 아닌 방, 공간을 말하지 않은 사진은 예전 꾸미기 조합으로
        if "kitchen" not in req.spaces and set(categories_named(prompt)) - KITCHEN_SLOT_CATS:
            return None  # 거실에 TV·에어컨처럼 주방 밖 가전을 말하면 그 가전을 놓는 조합으로
        body = {"spaces": req.spaces, "budget_krw": req.budget_krw, "categories": req.categories, "style_words": req.style_words,
                "people_count": req.people_count}
        note = ""
        if photo is not None:
            got = self._read_photo(photo)
            if got is None:
                note = "사진을 읽지 못해서 말씀하신 내용으로 만들었어요. "
            else:
                body["photo_ref"] = got
        d = self.design_request(pid, body)
        return {"type": "design", "message": note + self._design_reply(d), "design": d}

    def _pinned_kitchen_turn(self, pid, project, req, prompt, data):
        from .ai_photo_intent import cabinet_finishes_only

        zones = self.list_zones(pid)
        occupied = [zone for zone in zones if any(self._photo_cabinet_members(project, zone).values())]
        keep = not prompt or cabinet_finishes_only(prompt) or (occupied and "배치" not in prompt and "새로" not in prompt)
        if keep and len(occupied) == 1:
            return self._cabinet_photo_turn(occupied[0], data)
        if keep and (occupied or cabinet_finishes_only(prompt)):
            return {"type": "photo_pick_area", "photo_pins": data["photoPins"],
                    "message": "장 마감을 바꿀 공간을 하우니와 설계하기에서 골라 주세요."}
        body = {"spaces": ["kitchen"], "budget_krw": req.budget_krw, "categories": req.categories,
                "style_words": req.style_words, "people_count": req.people_count, "photo_ref": data}
        design = self.design_request(pid, body)
        return {"type": "design", "message": self._design_reply(design), "design": design, "photo_pins": data["photoPins"]}

    def _read_photo(self, photo: tuple, *, prompt: str | None = None, pins: bool = False) -> dict | None:
        import base64
        from . import ai_reference
        mime, b64 = photo
        try:
            context = {"request": prompt} if prompt else {}
            analyze = ai_reference.analyze_pins if pins else ai_reference.analyze
            return analyze(base64.b64decode(b64), mime, "photo", **context).model_dump()
        except (ai_reference.RefAIUnavailable, ai_reference.RefAIFailed, ValueError):
            return None

    @staticmethod
    def _design_reply(d: dict) -> str:
        n, sp = len(d["plans"]), "·".join(SPACE_KO[s] for s in d["request"]["spaces"])
        if not n:
            return "이 집에서는 설계안을 만들지 못했어요."
        it = d["interpretation"]
        if it.get("source") == "photo":
            head = f"붙인 사진에 가까운 {STYLES[it['axes'][0]]['label']} 느낌으로 {sp} 안을 만들었어요."
        elif len(it["axes"]) > 1 and it["words"]:
            head = f"‘{it['words'][0]}’을 {' · '.join(STYLES[a]['label'] for a in it['axes'])}로 나눠 {sp} {n}안을 만들었어요."
        elif len(it["axes"]) > 1:
            head = f"스타일 말씀이 없어 {' · '.join(STYLES[a]['label'] for a in it['axes'])} {n}안으로 {sp}을 만들었어요."
        else:
            head = f"{it['label']} 느낌으로 {sp} {n}안을 만들었어요."
        said = [SLOTS[CAT_SLOT[c]]["label"] for c in d["request"].get("categories") or [] if c in CAT_SLOT]
        if said:
            head += f" 말씀하신 {josa('·'.join(said), '을를')} 넣었어요."
        budget = d["request"].get("budget_krw")
        if budget and all(pl["price"]["within_budget"] for pl in d["plans"]):
            head += f" 주방 가전 합계는 모두 예산 {budget:,}원 안이에요."
        return f"{head} {d['basis']['line']}."

    # ---- 바깥에서 부르는 것 ----
    def design_request(self, pid: str, req: dict) -> dict:
        """하우니 설계 요청. 같은 집·같은 요청이면 저장해 둔 안을 그대로 돌려준다 (같은 말 → 같은 안)."""
        room, p = self.get_room(pid), self.get_project(pid)
        key = _hash([DESIGN_V, req, self._planning_revision(room, p, None, [], scope="wall"), self._home(p)["profile"], p.get("style")])
        saved = p["scene_state"].get(KEY) or {}
        if saved.get("key") == key and saved.get("design"):
            return saved["design"]
        design = self._design_build(pid, req)
        p = self.get_project(pid)
        p["scene_state"][KEY] = {"key": key, "design": design, "applied": saved.get("applied")}
        self._save_project(p)
        return design

    def design(self, pid: str) -> dict:
        return (self.get_project(pid)["scene_state"].get(KEY) or {}).get("design") or {"plans": []}

    def _design_plan(self, p: dict, plan_id: str) -> dict:
        from .service import NotFound
        d = (p["scene_state"].get(KEY) or {}).get("design") or {}
        plan = next((x for x in d.get("plans") or [] if x["plan_id"] == plan_id), None)
        if plan is None:
            raise NotFound("설계안을 다시 만들어 주세요")
        return plan

    def _direct_cabinets(self, p: dict, plan: dict) -> int:
        """이 안이 쓰는 벽에 고객이 직접(패널에서) 놓은 장 수. 하우니가 놓은 장은 묻지 않고 바꾼다."""
        walls = {w for x in plan["parts"] for w in (x.get("walls") or [x.get("wall_id")]) if w}
        mine = {r["run_id"] for r in p["scene_state"].get("cab_runs") or [] if r["wall_id"] in walls and not r.get("by_hauni")}
        return sum(1 for x in p["scene_state"]["placements"] if ((x.get("cab") or {}).get("run") or {}).get("id") in mine)

    def _design_ready(self, pid: str, plan_id: str) -> tuple[dict, dict, dict | None, list[str]]:
        """저장한 안을 지금 집에 채운다. 그사이 집이 바뀌었으면 같은 요청으로 다시 만들고 같은 순번 안을 쓴다."""
        room, p = self.get_room(pid), self.get_project(pid)
        plan = self._design_plan(p, plan_id)
        try:
            q, notes = self._design_scene(room, p, plan)
            return p, plan, q, notes
        except _Stale:
            pass
        d = p["scene_state"][KEY]["design"]
        i = next(n for n, x in enumerate(d["plans"]) if x["plan_id"] == plan_id)
        fresh = self.design_request(pid, dict(d["request"]))
        p = self.get_project(pid)
        plan = fresh["plans"][min(i, len(fresh["plans"]) - 1)] if fresh["plans"] else plan
        try:
            q, notes = self._design_scene(room, p, plan)
        except _Stale:
            q, notes = None, ["집 조건이 계속 바뀌고 있어요. 다시 말해 주세요"]
        return p, plan, q, ["앞서 만든 뒤 집이 바뀌어 지금 기준으로 다시 계산했어요", *notes]

    def design_preview(self, pid: str, plan_id: str) -> dict:
        from .service import Invalid
        p, plan, q, notes = self._design_ready(pid, plan_id)
        if q is None:
            raise Invalid(" · ".join(notes) or "지금 집에서는 이 안을 놓을 수 없어요. 다시 만들어 주세요")
        return {"preview": True, "plan": plan, "scene_state": q["scene_state"], "notes": notes,
                "direct_cabinets": self._direct_cabinets(p, plan)}

    def design_apply(self, pid: str, plan_id: str, confirm: bool = False, before: dict | None = None,
                     empty_bays: bool = False) -> dict:
        """before: 되돌리기로 돌아갈 장면 (하우니 공간 꾸미기가 먼저 치운 것까지 한 번에). empty_bays: 가전 칸을 비워 둔다"""
        from .accounts import Conflict
        from .service import Invalid
        p0 = self.get_project(pid)
        n = self._direct_cabinets(p0, self._design_plan(p0, plan_id))
        if n and not confirm:  # 다시 계산하기 전에 먼저 묻는다
            raise Conflict(f"직접 놓은 장 {n}개가 바뀌어요. 그래도 이 안으로 바꿀까요?")
        p0, plan, q, notes = self._design_ready(pid, plan_id)
        if q is None:
            raise Invalid(" · ".join(notes) or "지금 집에서는 이 안을 놓을 수 없어요. 다시 만들어 주세요")
        if plan.get("can_apply") is False:  # 주방을 못 놓은 안에 식탁·마감만 들어가 '꾸미다 만' 집이 되지 않게
            raise Invalid(" · ".join(plan.get("left_out") or []) or "이 안은 지금 집에 놓을 수 없어요")
        if empty_bays:
            q["scene_state"]["placements"] = [x for x in q["scene_state"]["placements"] if not x.get("in_cab")]
        for r in q["scene_state"].get("cab_runs") or []:
            if r["run_id"].startswith("run_new"):
                r["by_hauni"] = True
        if any(x["space"] == "kitchen" and x["status"] != "blocked" for x in plan["parts"]):
            q["scene_state"].setdefault("kitchen", {})["scope"] = "full"
        self._renumber(q)
        self._asm_remember(before or p0, q, finishes=True)  # 장·가전·철거·벽지·바닥을 되돌리기 한 번에
        saved = copy.deepcopy(p0["scene_state"].get(KEY) or {})
        saved["applied"] = plan["plan_id"]
        q["scene_state"][KEY] = saved
        p0["scene_state"] = q["scene_state"]
        self._rejudge_all(self.get_room(pid), p0)  # 미리 보기 이름(new…)으로 남은 판정 까닭을 실제 이름으로
        self._style_of_plan(p0, plan)
        self._save_project(p0)
        out = self._rebuild(pid)
        out["design"] = {"applied": plan["plan_id"], "plan": plan, "notes": notes}
        return out

    def _style_of_plan(self, p: dict, plan: dict) -> None:
        self._style_put(p, plan["style"], (plan.get("reference") or {}).get("id"))

    @staticmethod
    def _style_put(p: dict, style: str, ref_id: str | None) -> None:
        st = STYLES[style]
        p["style"] = {**(p.get("style") or {}), "prompt": None, "reference_image": None, "style": style, "label": st["label"],
                      "reference_id": ref_id, "palette": [h.upper() for h in st["palette"]], "materials": list(st["materials"])}

    # ---- 지금 것 고치기 (P0-5): 놓은 자리는 그대로 두고, 바뀌는 것만 목록으로 보여 준 뒤 고른 것만 ----
    def _edit_finishes(self, p: dict, words: list[str]) -> tuple[list[dict], dict | None]:
        """스타일 말 → 장 마감(그 스타일 참고 사진 기준)·벽지·바닥. 돌려줌: (바뀌는 것, 새 스타일)"""
        if not words:
            return [], None
        it = interpret(words)
        axis, mods = it["axes"][0], it["modifiers"]
        ref_id = pick_reference(axis, mods, style_tags(), set())
        pal = cab_palette()
        name = {f["id"]: f["label"] for g in ("panel", "top", "handle") for f in pal.get(g, [])}
        want = {k: v["id"] for k, v in style_ref.finishes_for(self._ref(ref_id, None), pal).items()} if ref_id else {}
        cabs = [x for x in p["scene_state"]["placements"] if x.get("cab") and (x["cab"].get("run") or {}).get("id")]
        out = []
        for parts, what in ((("front", "body"), "장 문·몸통"), (("top",), "상판"), (("handle",), "손잡이")):
            fin = {k: want[k] for k in parts if k in want}
            olds = [x["cab"]["finish"].get(parts[0]) for x in cabs
                    if any(k in x["cab"]["finish"] and x["cab"]["finish"][k] != v for k, v in fin.items())]
            if not fin or not olds:
                continue
            old = max(sorted(set(olds), key=str), key=olds.count)
            out.append({"kind": "finish.change", "label": f"{what}: {name.get(old, old)} → {name.get(fin[parts[0]], fin[parts[0]])}",
                        "op": {"cab": fin}})
        cur = p["scene_state"].get("finish_ids") or {}
        fname = {f.id: " ".join((f.name if f.brand in f.name else f"{f.brand} {f.name}").split()) for f in self.finishes}
        for kind, f in self._design_finishes(axis, mods).items():
            now = (cur.get(kind) or {}).get("id")
            if now != f["id"]:
                out.append({"kind": "finish.change", "label": f"{'벽' if kind == 'wall' else '바닥'}: {fname.get(now, '지금 것')} → {f['name']}",
                            "op": {"finish": {kind: {"id": f["id"], "tone": f["tone"]}}}})
        return out, {"style": axis, "label": it["label"], "reference_id": ref_id}

    @staticmethod
    def _run_spec(run: dict, pls: dict) -> dict:
        """놓인 맞춤장 줄 → 같은 자리 그대로 다시 놓는 요청 (자리를 바꿀 장만 고쳐 쓴다)"""
        host = {x["in_cab"]: x["placement_id"] for x in pls.values() if x.get("in_cab")}
        rows = {t: [{"id": r["id"], "gap_mm": r.get("gap_mm", 0), "s_mm": r.get("s_mm"), "fill": r.get("fill", True),
                     **({"app": {"id": host[r["id"]]}} if r["id"] in host else {})} for r in run["rows"].get(t, [])]
                for t in ("base", "wall")}
        return {"run_id": run["run_id"], "wall_id": run["wall_id"], "absolute": True, "room": run.get("room"), "rows": rows,
                "start_mm": run.get("start_mm")}

    @staticmethod
    def _row_name(x: dict) -> str:
        return (presets()["by_id"].get(x["cab"].get("preset")) or {}).get("label") or "하부장"

    def _dw_slot(self, room, p: dict, run: dict, pls: dict, app: dict, dw_w: float) -> dict | None:
        """하부장 하나를 식기세척기 칸으로 바꾼다. 폭이 다르면 가장 가까운 다른 하부장이 그만큼 줄거나 늘고, 그 사이 장은 그만큼 옮긴다."""
        from .service import Invalid
        rows = sorted(run["rows"]["base"], key=lambda r: r.get("s_mm") or 0)
        if not rows or any(r.get("s_mm") is None or r["id"] not in pls for r in rows):
            return None
        w = [pls[r["id"]]["cab"]["outer_mm"]["w"] for r in rows]
        kind = [pls[r["id"]]["cab"]["kind"] for r in rows]
        plain = [i for i, k in enumerate(kind) if k in ("base", "drawer")]
        sink = next((i for i, k in enumerate(kind) if k == "sink"), None)
        for t in sorted(plain, key=lambda i: (abs(i - sink) if sink is not None else 0, -w[i], i)):  # 개수대 옆부터
            delta = dw_w - w[t]
            subs = [None] if abs(delta) < 1 else sorted(
                (i for i in plain if i != t and BASE_W[0] <= w[i] - delta <= BASE_W[1]), key=lambda i: (abs(i - t), i))
            for a in subs:
                spec = self._run_spec(run, pls)
                by = {m["id"]: m for m in spec["rows"]["base"]}
                s = {i: rows[i]["s_mm"] for i in range(len(rows))}
                if a is not None and a > t:
                    for i in range(t + 1, a + 1):
                        s[i] += delta
                elif a is not None:
                    for i in range(a + 1, t + 1):
                        s[i] -= delta
                for i, r in enumerate(rows):
                    by[r["id"]]["s_mm"] = round(s[i], 1)
                if a is not None:
                    by[rows[a]["id"]]["outer_mm"] = {"w": round(w[a] - delta, 1)}
                old = by[rows[t]["id"]]
                new = {"preset": DW_PRESET, "app": {"sku": app["sku"]}, "s_mm": old["s_mm"], "fill": old["fill"], "gap_mm": old["gap_mm"],
                       "finish": dict(pls[rows[t]["id"]]["cab"]["finish"])}
                spec["rows"]["base"] = [new if m is old else m for m in spec["rows"]["base"]]
                q = copy.deepcopy(p)
                try:
                    rep = self._run_apply(room, q, copy.deepcopy(spec), commit=False)
                except Invalid:
                    continue
                if any(i["level"] == "no" for i in rep["issues"]):
                    continue
                label = f"식기세척기 넣기: {app['name']}" + (f" · {app['price_krw']:,}원" if app.get("price_krw") else "")
                label += f" · {self._row_name(pls[rows[t]['id']])} 자리에"
                if a is not None:
                    label += f", 옆 {self._row_name(pls[rows[a]['id']])} {w[a]:g} → {w[a] - delta:g} mm"
                return {"kind": "appliance.add", "label": label, "op": {"run": spec}}
        return None

    def _edit_dishwasher(self, room, p: dict, budget: int | None) -> tuple[list[dict], list[str]]:
        cats = {x.sku: x.category for x in self.catalog.products}
        pls = {x["placement_id"]: x for x in p["scene_state"]["placements"]}
        if any(cats.get(x["sku"]) == "dishwasher" for x in pls.values()):
            return [], ["식기세척기는 이미 들어가 있어요"]
        apps, _, _ = self._design_apps(room, p, ["dishwasher"], budget, only={"dishwasher"})  # 예산은 식기세척기에만
        app = next((a for a in apps if a["category"] == "dishwasher"), None)
        if app is None:
            return [], ["이 집에 맞는 식기세척기를 찾지 못했어요"]
        dw_w = self._run_cfg({"preset": DW_PRESET, "app": {"sku": app["sku"]}}, None)["outer_mm"]["w"]
        runs = sorted((r for r in p["scene_state"].get("cab_runs") or [] if r.get("room") != "living"),
                      key=lambda r: (not r.get("by_hauni"), r["run_id"]))
        for run in runs:
            got = self._dw_slot(room, p, run, pls, app, dw_w)
            if got:
                return [got], []
        return [], ["식기세척기 칸을 만들 하부장이 없어요. '새로 …'라고 말하면 식기세척기를 넣은 새 안을 만들어요"]

    def _edit_people(self, p: dict, n: int) -> list[dict]:
        """가족 수 → 집 정보 고치기 + 하우니가 놓은 식탁 크기"""
        prof = self._home(p)["profile"]
        bucket = f"{n}인" if n < 4 else "4인 이상"
        out = []
        if prof.get("people") != bucket or household.people_of(prof)[0] != n:  # '4인 이상'에 5인이면 5명을 적는다
            was = prof.get("people") if prof.get("people") not in (None, "unknown") else "모름"
            out.append({"kind": "profile.people", "label": f"가족 수: {was} → {n}인 (집 정보도 바꿔요)",
                        "op": {"people": bucket, "people_count": n}})
        seats = household.dining_seats(n)
        t = next((x for x in p["scene_state"]["placements"] if x.get("hauni_design") and x["sku"] == "decor:table"), None)
        if t is not None:
            w, d = TABLE_MM[min(TABLE_MM, key=lambda k: (k < seats, abs(k - seats)))]
            now = round(t["size_m"][0] * 1000)
            if now != w:
                was = next((k for k, v in TABLE_MM.items() if v[0] == now), None)
                out.append({"kind": "dining.resize", "label": f"식탁: {f'{was}인' if was else f'{now} mm'} → {seats}인 ({w} mm)",
                            "op": {"table": t["placement_id"], "size": [w / 1000, TABLE_H_MM / 1000, d / 1000]}})
        return out

    def _edit_table(self, room, q: dict, tid: str, size: list[float]) -> bool:
        pls = q["scene_state"]["placements"]
        i = next((n for n, x in enumerate(pls) if x["placement_id"] == tid), None)
        if i is None:
            return False
        t = pls.pop(i)
        pose = Pose(tuple(t["center_xz"]), t["yaw_rad"], None)
        hidden = self._hidden(q)
        chairs = [x.object_id for x in room.objects if x.category == "chair" and x.object_id not in hidden
                  and math.dist((x.position[0], x.position[2]), pose.center_xz) <= CHAIR_M]
        hidden.extend(chairs)
        r = self._judge(room, q, self._item("decor:table", size), pose)
        for x in chairs:
            hidden.remove(x)
        ok = r.verdict.value != "no_fit" and r.size_m is not None
        pls.insert(i, {**t, "size_m": list(r.size_m), "verdict": r.verdict.value, "reasons": r.reasons} if ok else t)
        return ok

    def _edit_op(self, room, q: dict, ch: dict) -> bool:
        """바뀌는 것 하나를 사본에. 들어가지 않으면 사본을 그대로 두고 False"""
        from .service import Invalid
        op, ss = ch["op"], q["scene_state"]
        if "cab" in op:
            ids = {x["placement_id"] for x in ss["placements"] if x.get("cab") and (x["cab"].get("run") or {}).get("id")}
            return self._cab_set_finish(q, ids, op["cab"]) > 0
        if "finish" in op:
            for kind, f in op["finish"].items():
                ss.setdefault("finish_ids", {})[kind] = dict(f)
                ss.setdefault("materials", {})[kind] = f["tone"]
                if kind == "wall":
                    ss.pop("wall_colors", None)
                    ss.pop("room_finishes", None)
                    unpaint_built_walls(ss)
                else:
                    ss.pop("room_floors", None)
            return True
        if "run" in op:
            q2 = copy.deepcopy(q)
            try:
                rep = self._run_apply(room, q2, copy.deepcopy(op["run"]), commit=False)
            except Invalid:
                return False
            if any(i["level"] == "no" for i in rep["issues"]):
                return False
            q["scene_state"] = q2["scene_state"]
            return True
        if "people" in op:
            prof = ss.setdefault("home", {"pending": False}).setdefault("profile", {})
            prof["people"], prof["people_count"] = op["people"], op["people_count"]
            return True
        if "table" in op:
            return self._edit_table(room, q, op["table"], op["size"])
        return False

    def _edit_build(self, pid: str, req: dict) -> dict:
        room, p = self.get_room(pid), self.get_project(pid)
        notes = []
        cands, style = self._edit_finishes(p, req.get("style_words") or [])
        cats = req.get("categories") or []
        if "dishwasher" in cats:
            got, why = self._edit_dishwasher(room, p, req.get("budget_krw"))
            cands += got
            notes += why
        for c in cats:
            if c != "dishwasher":
                what = SLOTS[CAT_SLOT[c]]["label"] if c in CAT_SLOT else CATEGORY_KO.get(c, "그 가전")
                notes.append(f"{josa(what, '은는')} 지금 배치를 크게 바꿔야 해요. '새로 …'라고 말하면 새 안을 만들어요")
        if req.get("people_count"):
            cands += self._edit_people(p, req["people_count"])
        q, ok = copy.deepcopy(p), set()
        for i in sorted(range(len(cands)), key=lambda i: (cands[i]["kind"] not in APPLY_FIRST, i)):
            if self._edit_op(room, q, cands[i]):
                ok.add(i)
            else:
                notes.append(f"{cands[i]['label'].split(':')[0]}: 지금 집에서는 들어가지 않아요")
        changes = [c for i, c in enumerate(cands) if i in ok]
        if changes:
            only_look = style and all(c["kind"] == "finish.change" for c in changes)
            msg = (f"지금 배치는 그대로 두고 디자인만 {ro(style['label'])} 바꿀게요." if only_look
                   else f"지금 배치에서 {len(changes)}가지를 바꿀게요.") + " 바뀌는 것을 3D로 먼저 보여 드려요."
        elif notes:
            msg = " ".join(notes)
        elif not (req.get("style_words") or cats or req.get("people_count")):
            msg = "무엇을 바꿀지 알아듣지 못했어요. 예) 디자인만 화이트 우드로 바꿔 줘, 식기세척기 넣어 줘"
        else:
            msg = "지금 것과 같아서 바꿀 것이 없어요."
        return {"edit_id": "e_" + _hash([req, [c["op"] for c in changes]]), "message": msg, "changes": changes,
                "notes": notes, "style": style, "q": q}

    def design_edit(self, pid: str, req, prompt: str) -> dict:
        """'지금 것 고치기': 새 안·조합을 만들지 않고 바뀌는 것 목록 + 3D 미리 보기 (저장 안 함)"""
        body = {"style_words": list(req.style_words), "categories": list(req.categories), "people_count": req.people_count,
                "budget_krw": req.budget_krw}
        ed = self._edit_build(pid, body)
        p = self.get_project(pid)
        p["scene_state"][KEY] = {**(p["scene_state"].get(KEY) or {}), "edit": {"edit_id": ed["edit_id"], "request": body}}
        self._save_project(p)
        return {"type": "edit", "message": ed["message"], "edit": {
            "edit_id": ed["edit_id"], "message": ed["message"], "changes": [{"kind": c["kind"], "label": c["label"]} for c in ed["changes"]],
            "note": " · ".join(ed["notes"]) if ed["changes"] and ed["notes"] else None,
            "scene_state": ed["q"]["scene_state"] if ed["changes"] else None}}

    def design_edit_apply(self, pid: str, edit_id: str, ops: list[int] | None = None) -> dict:
        from .accounts import Conflict
        from .service import Invalid, NotFound
        p0 = self.get_project(pid)
        saved = (p0["scene_state"].get(KEY) or {}).get("edit")
        if not saved:
            raise NotFound("고칠 내용을 다시 말해 주세요")
        ed = self._edit_build(pid, saved["request"])
        if ed["edit_id"] != edit_id:
            raise Conflict("그사이 집이 바뀌어 고칠 내용이 달라졌어요. 다시 말해 주세요")
        picked = [c for i, c in enumerate(ed["changes"]) if ops is None or i in set(ops)]
        if not picked:
            raise Invalid("바꿀 것을 하나 이상 골라 주세요")
        room, q = self.get_room(pid), copy.deepcopy(p0)
        for c in sorted(picked, key=lambda c: c["kind"] not in APPLY_FIRST):
            if not self._edit_op(room, q, c):
                raise Conflict("그사이 집이 바뀌어 고칠 수 없어요. 다시 말해 주세요")
        self._renumber(q)
        people = next((c for c in picked if c["kind"] == "profile.people"), None)
        self._asm_remember(p0, q, finishes=True, home=people is not None)  # 마감·가전·가족 수를 되돌리기 한 번에
        q["scene_state"][KEY] = {k: v for k, v in (p0["scene_state"].get(KEY) or {}).items() if k != "edit"}
        p0["scene_state"] = q["scene_state"]
        self._rejudge_all(room, p0)
        if ed["style"] and any(c["kind"] == "finish.change" for c in picked):
            self._style_put(p0, ed["style"]["style"], ed["style"]["reference_id"])
        self._save_project(p0)
        out = self._rebuild(pid)
        msg = f"{len(picked)}가지를 바꿨어요."
        if people:
            who = people["op"]["people"]
            msg += f" 집 정보의 가족 수도 {ro(who)} 바꿨어요."
        out["edit"] = {"message": msg, "applied": [c["label"] for c in picked]}
        return out

    def set_design_style(self, pid: str, style: str | None = None, reference_id: str | None = None) -> dict:
        """패널(직접 설계)에서 고른 스타일이나 사진. 사진만 고르면 그 사진의 첫 스타일. 하우니도 같은 것을 쓴다."""
        from .service import Invalid
        if reference_id:
            self._ref(reference_id, None)
            style = style or next(iter((style_tags().get(reference_id) or {}).get("styles") or []), None)
        if style not in STYLES:
            raise Invalid(f"없는 스타일: {style}" if style else "스타일이나 사진을 골라 주세요")
        ref = reference_id or pick_reference(style, [], style_tags(), set())
        st = STYLES[style]
        self.set_style(pid, prompt=None, palette=[h.upper() for h in st["palette"]], materials=list(st["materials"]))
        p = self.get_project(pid)
        p["style"].update(style=style, label=st["label"], reference_id=ref)
        self._save_project(p)
        return {"style": p["style"]}
