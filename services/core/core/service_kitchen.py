"""하우니로 시작: 빌트인 주방 비교 (docs/specs/hauni-kitchen.md, docs/hauni-flow/PLAN.md).

흐름: 무엇을 들일지(need) → 품목별 후보 카드 → 여러 모델 고르기(picks) → 비교 케이스(곱집합) → 케이스마다 빌트인 배치 후보·판정
→ 순위(배치 가능 → 동선 → 색상) → 미리 보기 → 이 안 적용.
- 무엇을 들일지는 온보딩 답(scene_state.home.profile.planned)이 원본이다. 여기서 바꾸면 그쪽에 쓴다 (다시 묻지 않게).
  가진 가전(home.owned)은 새로 살 후보가 아니고 금액에서 뺀다.
- 상태(고른 모델·비교안)는 scene_state.hauni_kitchen에 둔다 (새로 고쳐도 케이스를 다시 열 수 있게). 배치는 '적용'해야만 바뀐다.
- 빌트인 배치는 패널의 배치안 엔진(service_plans.assembly_plans)을 그대로 쓴다. 같은 가전이면 하우니와 패널이 같은 안을 낸다.
  기존 주방 가구는 철거(숨김)하고 계산하는 것이 기본이다. '기존 장 유지'를 고르면 그대로 두고 계산한다.
- 하우니의 말(say)은 고른 상태를 바꾸는 명령으로만 바꾼다. 가격·할인·판정·순위는 여기 코드가 계산한다.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from datetime import date

from recommender.discounts import benefit_of
from recommender.kitchen_cases import FLOW_BASIS, make_cases, price_summary, rank_cases
from recommender.runs import josa

from .ai_products import CATEGORY_KO
from .config import ROOT
from .service_area import FRONT_M, KITCHENISH, _seg_box_dist
from .service_groups import OBJECT_KO
from .service_home import SCAN_TO_CAT

SLOTS = {
    "refrigerator": {"label": "냉장고", "cats": ("refrigerator",), "preset": "bay_fridge", "words": ("냉장고",)},
    "kimchi": {"label": "김치냉장고", "cats": ("kimchi_refrigerator",), "preset": "bay_fridge", "words": ("김치냉장고", "김치 냉장고", "김냉")},
    "cooktop": {"label": "인덕션", "cats": ("cooktop",), "preset": "bay_cooktop", "words": ("인덕션", "쿡탑", "전기레인지")},
    "dishwasher": {"label": "식기세척기", "cats": ("dishwasher",), "preset": "bay_dishwasher", "words": ("식기세척기", "식세기")},
}
ORDER = ("refrigerator", "kimchi", "dishwasher", "cooktop")
MAX_CANDIDATES = 6
MAX_PICKS = 3   # 품목마다 비교할 모델 수 (케이스가 너무 많아지지 않게)
MAX_LAYOUTS = 2  # 케이스마다 보여 줄 배치안 수 (엔진이 고른 순서대로)
ARM_M = 3.0     # 주방 벽에서 이 거리 안, 옆 벽 앞에 있는 주방 가구도 같이 철거한다 (ㄱ자 주방의 다른 팔)
CAT_SLOT = {c: s for s, v in SLOTS.items() for c in v["cats"]}  # 온보딩 가전 종류 → 하우니 품목
DISCOUNTS = ROOT / "data" / "catalog" / "discounts.json"
NUM_KO = {"한": 1, "하나": 1, "1": 1, "두": 2, "둘": 2, "2": 2}


def _hash(obj) -> str:
    return hashlib.sha1(json.dumps(obj, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()[:12]


class KitchenMixin:
    # ---- 상태 ----
    @staticmethod
    def _kit(p: dict) -> dict:
        k = p["scene_state"].setdefault("hauni_kitchen", {})
        k.setdefault("brief", {"need": [], "owned": [], "purpose": None})
        k.setdefault("picks", {})
        k.setdefault("qty", {})
        k.setdefault("cases", [])
        return k

    @staticmethod
    def _home_key(p: dict) -> str:
        """미리 보기가 낡았는지 보려고: 놓인 것·치운 것·세트가 바뀌면 달라진다."""
        ss = p["scene_state"]
        return _hash({"pl": [(x.get("placement_id"), x.get("sku"), x.get("center_xz"), x.get("yaw_rad"), x.get("size_m")) for x in ss["placements"]],
                      "hid": sorted(ss.get("hidden_objects") or []), "walls": sorted(ss.get("hidden_walls") or [])})

    def _discount_file(self) -> dict:
        """discounts.json (할인 시트에서 받은 값). 파일이 바뀌면 다시 읽는다."""
        if not DISCOUNTS.exists():
            return {}
        mt = DISCOUNTS.stat().st_mtime
        if getattr(self, "_disc_cache", (None, None))[0] != mt:
            d = json.loads(DISCOUNTS.read_text(encoding="utf-8"))
            self._disc_cache = (mt, d if isinstance(d, dict) else {"discounts": d})
        return self._disc_cache[1]

    def _discounts(self) -> list[dict]:
        return self._discount_file().get("discounts", [])

    def benefit(self, sku: str, price_krw) -> dict | None:
        """제품 하나의 할인 (recommender/discounts.py). 할인 정보가 없으면 None."""
        b = benefit_of(self._discount_file(), sku, price_krw)
        return b if b["status"] else None

    def benefits_meta(self) -> dict:
        d = self._discount_file()
        card = {k: v for k, v in (d.get("card") or {}).items() if k != "items"}
        # 결제 수단별 할인·단짝 번들·조건부 혜택: 웹이 놓은 제품 조합에 맞춰 계산한다 (apps/web/js/benefit.js)
        return {**(d.get("snapshot") or {}), "card": card, "payments": d.get("payments") or {},
                "bundles": d.get("bundles") or [], "offers": d.get("offers") or []}

    # ---- 후보 ----
    def _install_status(self, sku: str) -> dict:
        r = self.cab_rules.get(sku)
        if r:
            return {"status": "official", "label": "공식 설치 기준 있음", "rule_id": r["id"], "source_url": r.get("source_url")}
        return {"status": "needs_check", "label": "공식 빌트인 설치 기준 확인 필요", "rule_id": None, "source_url": None}

    def _candidates(self, slot: str) -> list[dict]:
        spec = SLOTS[slot]
        prods = [p for p in self.catalog.products if p.category in spec["cats"] and p.on_sale and not p.demo_only
                 and p.product_dims_mm.w and p.product_dims_mm.h and p.product_dims_mm.d]
        rank = {"built_in": 0, "built_in_look": 1, "freestanding": 2}
        prods.sort(key=lambda p: (not self._has_kitchen_motion_evidence(p.sku),
                                  0 if self.cab_rules.get(p.sku) else 1, rank[p.install_type],
                                  p.price_krw is None, p.price_krw or 0, p.sku))
        out, seen = [], set()
        for p in prods:
            fam = p.lineup_family or p.sku
            if fam in seen and not self.cab_rules.get(p.sku):
                continue  # 같은 제품군은 하나만 (공식 기준이 있는 모델은 다 보여 준다)
            seen.add(fam)
            inst = self._install_status(p.sku)
            d = p.product_dims_mm
            why = [{"built_in": "빌트인 전용", "built_in_look": "빌트인처럼 붙여 넣는 핏 모델", "freestanding": "프리스탠딩"}[p.install_type]]
            if inst["status"] == "official":
                why.append("LG 공식 설치 기준으로 장 치수를 맞출 수 있어요")
            out.append({"slot": slot, "sku": p.sku, "name": p.name, "install_type": p.install_type,
                        "dims_mm": {"w": d.w, "h": d.h, "d": d.d}, "price_krw": p.price_krw, "price_checked_at": p.price_checked_at,
                        "source_url": p.source_url, "colour": (p.cmf_options[0].color if p.cmf_options else None),
                        "hex": (p.cmf_options[0].hex_approx if p.cmf_options else None),
                        "reason": " · ".join(why), "install": inst})
            if len(out) >= MAX_CANDIDATES:
                break
        return out

    def _questions(self, k: dict) -> list[dict]:
        if k["brief"]["need"]:
            return []
        return [{"id": "need", "text": "새로 들일 가전을 골라 주세요", "options": [{"id": s, "label": SLOTS[s]["label"]} for s in ORDER]}]

    # ---- 온보딩 답 (scene_state.home): 다시 묻지 않고 기본값으로 ----
    def _need_of(self, p: dict) -> list[str]:
        prof = self._home(p)["profile"]
        return [s for s in ORDER if any(CAT_SLOT.get(x.get("category")) == s for x in prof["planned"])]

    def _set_need(self, p: dict, need: list[str]) -> None:
        """새로 들일 품목을 온보딩 답(planned)에 쓴다. 다른 공간 가전·이미 고른 모델(sku)은 그대로 둔다."""
        need = [s for s in ORDER if s in need]
        h = self._home(p)
        keep = [x for x in h["profile"]["planned"] if CAT_SLOT.get(x.get("category")) in need or x.get("category") not in CAT_SLOT]
        have = {CAT_SLOT.get(x.get("category")) for x in keep}
        h["profile"]["planned"] = keep + [{"category": SLOTS[s]["cats"][0], "sku": None} for s in need if s not in have]
        p["scene_state"]["home"] = {**(p["scene_state"].get("home") or {}), "profile": h["profile"]}
        self._kit(p)["brief"]["need"] = need

    def _known(self, p: dict) -> dict | None:
        """온보딩에서 이미 답한 것 (인원·살 가전·가진 가전). 하우니가 묻지 않고 '이렇게 알고 있어요'로 확인만 한다."""
        h = self._home(p)
        prof = h["profile"]
        people = f"{prof['people_count']}인" if prof.get("people_count") else (None if prof["people"] == "unknown" else prof["people"])
        need = self._need_of(p)
        owned = [s for s in ORDER if s not in need and any(CAT_SLOT.get(x.get("category")) == s for x in h["owned"])]
        # 주방 칸이 아닌 가진 가전(정수기·TV…)도 '쓰시던 걸 그대로'로 확인한다. 이것들도 후보·가격에서 빠진다
        other = list(dict.fromkeys(x["category"] for x in h["owned"]
                                   if x.get("keep", True) and x.get("category") in CATEGORY_KO and x["category"] not in CAT_SLOT))
        if not (people or need or owned or other):
            return None
        names = lambda ss: ", ".join(SLOTS[s]["label"] for s in ss)
        verbs = ([f"{josa(names(need), '을를')} 새로 들이시"] if need else []) \
            + ([f"{josa(', '.join([*(SLOTS[s]['label'] for s in owned), *(CATEGORY_KO[c] for c in other)]), '은는')} 쓰시던 걸 그대로 쓰시"]
               if owned or other else [])
        lead = f"{people} 가구" if people else ""
        body = "고 ".join(verbs) + "는 걸로" if verbs else ""
        text = (f"{lead}, {body}" if lead and body else body or f"{lead}로") + " 알고 있어요. 바꿀 게 있으면 말씀해 주세요"
        return {"source": "profile", "people": people, "need": need, "owned": owned, "text": text,
                "owned_skus": [x["sku"] for x in h["owned"] if x.get("sku") and CAT_SLOT.get(x.get("category"))]}

    def _sync_brief(self, p: dict) -> dict:
        """hauni_kitchen.brief를 온보딩 답에 맞춘다 (원본은 profile). 고른 모델은 들일 품목 것만 남긴다."""
        k = self._kit(p)
        known = self._known(p) or {}
        k["brief"]["need"] = self._need_of(p)
        k["brief"]["owned"] = list(dict.fromkeys([*(k["brief"].get("owned_extra") or []), *known.get("owned_skus", [])]))
        k["picks"] = {s: v for s, v in k["picks"].items() if s in k["brief"]["need"]}
        return k

    # ---- 주방 벽·기존 주방 가구 (철거하고 계산이 기본) ----
    def _kitchen_wall(self, room, p: dict, walls: list[dict]) -> str | None:
        """주방 벽: 앞에 주방 가구(수납장·싱크·냉장고…)가 가장 많은 벽. 없으면 가장 긴 벽."""
        hidden = set(self._blocked_off(p))
        objs = [o for o in room.objects if o.category in KITCHENISH and o.object_id not in hidden]

        def near(w):
            info = self._wall_info(room, w["wall_id"], p)
            return sum(1 for o in objs if _seg_box_dist(info["start"], info["end"], self._obj_box(o)) <= FRONT_M)
        return sorted(walls, key=lambda w: -near(w))[0]["wall_id"] if walls else None  # 같으면 긴 벽 (walls는 긴 순)

    def _clear_objs(self, room, p: dict, wall_id: str | None) -> list:
        """철거하고 계산할 스캔 가구: 주방 벽 앞(FRONT_M)이나 그 옆 벽 앞의 주방 가구. 계속 쓰는 가진 가전은 남긴다."""
        if not wall_id:
            return []
        h = self._home(p)
        keep = {x.get("category") for x in h["owned"]} - {x.get("category") for x in h["profile"]["planned"]}
        hidden = set(self._blocked_off(p))
        info = self._wall_info(room, wall_id, p)
        segs = [(self._wall_info(room, w.wall_id, p)["start"], self._wall_info(room, w.wall_id, p)["end"]) for w in room.walls
                if w.wall_id not in hidden]
        out = []
        for o in room.objects:
            if o.category not in KITCHENISH or o.object_id in hidden or SCAN_TO_CAT.get(o.category) in keep:
                continue
            b = self._obj_box(o)
            d = _seg_box_dist(info["start"], info["end"], b)
            if d <= FRONT_M or (d <= ARM_M and any(_seg_box_dist(a, c, b) <= FRONT_M for a, c in segs)):
                out.append(o)
        return out

    def _clear_view(self, room, p: dict, k: dict, wall_id: str | None) -> dict:
        if k["brief"].get("keep_existing"):
            return {"mode": "keep", "objects": [], "text": "기존 주방 가구는 그대로 두고 계산해요"}
        objs = self._clear_objs(room, p, wall_id)
        names = {}
        for o in objs:
            ko = OBJECT_KO.get(o.category, o.category)
            names[ko] = names.get(ko, 0) + 1
        what = ", ".join(f"{n} {c}개" for n, c in names.items())
        return {"mode": "clear", "objects": [{"id": o.object_id, "label": OBJECT_KO.get(o.category, o.category)} for o in objs],
                "text": f"기존 주방 가구({what})는 철거하고 계산해요" if objs else None}

    def _space(self, room, p: dict) -> dict:
        walls = []
        for w in room.walls:
            if w.wall_id in (p["scene_state"].get("hidden_walls") or []):
                continue
            info = self._wall_info(room, w.wall_id, p)
            L = math.dist(info["start"], info["end"]) - info["inset_start_m"] - info["inset_end_m"]
            if L >= 2.0 and not any(x["wall_id"] == info["wall_id"] for x in walls):
                walls.append({"wall_id": info["wall_id"], "length_m": round(L, 2), "source": info["source"]})
        walls.sort(key=lambda x: -x["length_m"])
        sinks = [o.object_id for o in self._kitchen_sinks(p.get("project_id"), room) if o.object_id not in self._blocked_off(p)]
        kw = self._kitchen_wall(room, p, walls)
        clear = self._clear_view(room, p, self._kit(p), kw)
        return {"walls": walls[:4], "sinks": sinks, "kitchen_wall": kw, "clear": [o["id"] for o in clear["objects"]], "_clear": clear}

    def _kitchen_view(self, room, p: dict) -> dict:
        k = self._sync_brief(p)
        need = k["brief"]["need"]
        cases = k["cases"]
        space = self._space(room, p)
        clear = space.pop("_clear")
        return {"brief": k["brief"], "picks": k["picks"], "qty": k["qty"], "questions": self._questions(k), "known": self._known(p),
                "clear": clear, "space": space,
                "candidates": [{"slot": s, "label": SLOTS[s]["label"], "items": self._candidates(s)} for s in need],
                "cases": cases, "compare": k.get("compare") or {"top": [], "ranked": [], "needs_check": [], "blocked": []},
                "applied": k.get("applied"), "flow_basis": FLOW_BASIS, "stale": self._case_stale(room, p, k, cases[0] if cases else None)}

    def kitchen(self, pid: str) -> dict:
        return self._kitchen_view(self.get_room(pid), self.get_project(pid))

    def kitchen_brief(self, pid: str, need: list[str], owned: list[str] | None = None, purpose: str | None = None,
                      keep_existing: bool | None = None) -> dict:
        room, p = self.get_room(pid), self.get_project(pid)
        bad = [s for s in need if s not in SLOTS]
        if bad:
            raise self._invalid(f"모르는 품목: {', '.join(bad)}")
        for sku in owned or []:
            self.catalog.get(sku)
        k = self._kit(p)
        self._set_need(p, need)
        k["brief"].update(owned_extra=list(dict.fromkeys(owned or [])), purpose=purpose)
        if keep_existing is not None and bool(keep_existing) != bool(k["brief"].get("keep_existing")):
            k["brief"]["keep_existing"] = bool(keep_existing)
            k["cases"], k["compare"] = [], None  # 철거 여부가 바뀌면 비교안을 새로 만든다 (고른 모델은 그대로)
        self._save_project(p)
        return self._kitchen_view(room, p)

    def _set_picks(self, p: dict, slot: str, skus: list[str], qty: int | None = None) -> None:
        if slot not in SLOTS:
            raise self._invalid(f"모르는 품목: {slot}")
        skus = list(dict.fromkeys(skus))
        if len(skus) > MAX_PICKS:
            raise self._invalid(f"{SLOTS[slot]['label']}는 {MAX_PICKS}개 모델까지 비교할 수 있어요")
        for sku in skus:
            prod = self.catalog.get(sku)
            if prod.category not in SLOTS[slot]["cats"]:
                raise self._invalid(f"{prod.name}은 {SLOTS[slot]['label']}가 아니에요")
        k = self._sync_brief(p)
        if skus and slot not in k["brief"]["need"]:
            self._set_need(p, [*k["brief"]["need"], slot])
        k["picks"][slot] = skus
        if qty is not None:
            k["qty"][slot] = max(1, min(2, int(qty)))

    def kitchen_picks(self, pid: str, slot: str, skus: list[str], qty: int | None = None) -> dict:
        room, p = self.get_room(pid), self.get_project(pid)
        self._set_picks(p, slot, skus, qty)
        self._save_project(p)
        return self._kitchen_view(room, p)

    # ---- 하우니 말 → 상태 (계산하지 않는다) ----
    def kitchen_say(self, pid: str, text: str) -> dict:
        room, p = self.get_room(pid), self.get_project(pid)
        k = self._sync_brief(p)
        t = text.strip()
        done = []
        skus = [w for w in re.findall(r"[A-Z][A-Z0-9]{5,}", t.upper()) if self._prod(w)]
        drop = bool(re.search(r"빼|말고|취소", t))
        for sku in skus:
            prod = self._prod(sku)
            slot = next((s for s in ORDER if prod.category in SLOTS[s]["cats"]), None)
            if slot is None:
                continue
            cur = list(k["picks"].get(slot) or [])
            if drop:
                cur = [x for x in cur if x != sku]
            elif sku not in cur:
                cur.append(sku)
            self._set_picks(p, slot, cur[-MAX_PICKS:])
            done.append(f"{SLOTS[slot]['label']} {'후보에서 뺐어요' if drop else '후보에 넣었어요'}: {prod.name} ({sku})")
        have, added, gone = [], [], []
        for slot in sorted(SLOTS, key=lambda s: -max(len(w) for w in SLOTS[s]["words"])):
            words = SLOTS[slot]["words"]
            hit = next((w for w in words if w in t), None)
            if not hit or (slot == "refrigerator" and any(w in t for w in SLOTS["kimchi"]["words"]) and t.count("냉장고") < 2):
                continue
            m = re.search(re.escape(hit) + r"\s*(한|하나|두|둘|1|2)\s*대", t)
            if m:
                k["qty"][slot] = NUM_KO[m.group(1)]
                done.append(f"{SLOTS[slot]['label']} {k['qty'][slot]}대로 할게요")
            if skus:
                continue
            if not drop and slot not in k["brief"]["need"]:
                added.append(slot)
            elif not drop:
                have.append(slot)
            elif slot in k["brief"]["need"]:
                gone.append(slot)
        names = lambda ss: ", ".join(SLOTS[s]["label"] for s in ORDER if s in ss)
        if added or gone:
            self._set_need(p, [s for s in [*k["brief"]["need"], *added] if s not in gone])
            for s in gone:
                k["picks"].pop(s, None)
        if added:
            done.append(f"{josa(names(added), '을를')} 넣을게요")
        if have:
            done.append(f"{josa(names(have), '은는')} 이미 넣어 두었어요. 아래 후보에서 모델을 골라 주세요")
        if gone:
            done.append(f"{josa(names(gone), '은는')} 빼요")
        self._save_project(p)
        out = {"state": self._kitchen_view(room, p)}
        if re.search(r"비교|추천|케이스|조합", t) and any(k["picks"].values()):
            out["state"] = self.kitchen_cases(pid)
            done.append("고른 모델로 비교안을 만들었어요")
        out["reply"] = " ".join(done) if done else "어떤 가전을 고를지 모델명이나 품목(냉장고·인덕션·식기세척기·김치냉장고)으로 말해 주세요"
        return out

    # ---- 빌트인 배치안: 패널과 같은 엔진 (service_plans.assembly_plans) ----
    @staticmethod
    def _layout_row(i: int, c: dict) -> dict:
        inst = (c.get("assessment") or {}).get("installation") or {}
        blocking = list(inst.get("blocked_reasons") or []) if inst.get("status") == "blocked" else []
        if not c.get("can_apply", True):
            blocking += [u["why"] for u in c.get("unplaced") or []] or ["일부 가전을 넣지 못한 안이에요"]
        tri = (c.get("score") or {}).get("triangle")
        flow = {"reachable": True, "length_m": round(tri["total_mm"] / 1000, 1), "narrowest_m": None, "door_blocks": [],
                "note": c["score"]["why"]["flow"]} if tri else None
        return {"index": i, "id": c["id"], "wall_id": c["spec"]["walls"][0]["wall_id"], "layout_ko": c["layout_ko"],
                "spec": c["spec"], "apps": c["apps"], "blocking": list(dict.fromkeys(blocking)), "checks": c.get("checks") or [],
                "notes": c.get("notes") or [], "clears": c.get("clears") or [], "utilities": [], "flow": flow}

    @staticmethod
    def _colour(case: dict) -> dict:
        """색 비교 자리. 색·구조 참고 자료가 생기면 여기에 붙인다. 지금은 자료가 없어 동점으로 본다 (학습한 결과처럼 보이게 하지 않는다)."""
        return {"score": None, "basis": "색 비교 자료가 없어 같은 순위로 봐요"}

    def _case_eval(self, room, p: dict, case: dict, space: dict, prices: dict, discounts: list, owned: list) -> dict:
        skus = [i["sku"] for i in case["items"] for _ in range(int(i.get("qty") or 1))]
        rows, note = [], None
        if space.get("kitchen_wall"):
            r = self.assembly_plans(p["project_id"], "kitchen", space["kitchen_wall"], skus, None, space.get("clear") or [])
            rows = [self._layout_row(i, c) for i, c in enumerate(r["candidates"][:MAX_LAYOUTS] or r["clear_plans"][:1])]
            note = r.get("note")
        best = rows[0] if rows else None
        if best is None:
            tier, reasons = "blocked", [note or "빌트인을 놓을 만한 2 m 넘는 벽이 없어요. 벽 길이를 실측해 넣어 주세요"]
        elif best["blocking"]:
            tier, reasons = "blocked", best["blocking"]
        elif best["checks"]:
            tier, reasons = "needs_check", best["checks"]
        else:
            tier, reasons = "ok", []
        out = {**case, "layouts": rows, "check": {"tier": tier, "reasons": reasons},
               "flow": best["flow"] if best else None, "price": price_summary(case["items"], prices, discounts, owned, date.today().isoformat())}
        out["colour"] = self._colour(out)
        out["names"] = {i["sku"]: (self._prod(i["sku"]).name if self._prod(i["sku"]) else i["sku"]) for i in case["items"]}
        return out

    def _prices(self, skus) -> dict:
        return {s: {"price_krw": self.catalog.get(s).price_krw, "price_checked_at": self.catalog.get(s).price_checked_at,
                    "source_url": self.catalog.get(s).source_url} for s in skus}

    def _compute(self, room, p: dict) -> None:
        k = self._sync_brief(p)
        picks = {s: v for s, v in k["picks"].items() if v and s in k["brief"]["need"]}
        if not picks:
            raise self._invalid("비교할 모델을 먼저 골라 주세요")
        space = self._space(room, p)
        prices = self._prices({s for v in picks.values() for s in v})
        disc, owned = self._discounts(), k["brief"].get("owned") or []
        cases = [self._case_eval(room, p, c, space, prices, disc, owned) for c in make_cases(picks, k["qty"])]
        r = rank_cases(cases)
        k["cases"] = cases
        k["compare"] = {key: [c["case_id"] for c in r[key]] for key in ("ranked", "top", "needs_check", "blocked")}
        k["home"] = self._home_key(p)

    def kitchen_cases(self, pid: str) -> dict:
        room, p = self.get_room(pid), self.get_project(pid)
        self._compute(room, p)
        self._save_project(p)
        return self._kitchen_view(room, p)

    def _case(self, p: dict, case_id: str) -> dict:
        c = next((c for c in self._kit(p)["cases"] if c["case_id"] == case_id), None)
        if c is None:
            raise self._invalid("없는 비교안이에요. 다시 비교해 주세요")
        return c

    def _case_stale(self, room, p: dict, k: dict, c: dict | None) -> bool:
        """비교한 뒤 집(놓인 것·치운 것)이나 배치 조건(온보딩 답·설비·영역)이 바뀌었나. 조건은 엔진이 안에 남긴 값과 견준다."""
        if c is None:
            return False
        if k.get("home") != self._home_key(p):
            return True
        spec = next((x["spec"] for x in c["layouts"] if x.get("spec")), None)
        if not spec or not spec.get("conditions_revision"):
            return False
        try:
            now = self._planning_revision(room, p, spec.get("zone_id"), spec.get("requested_skus") or [], scope=spec.get("scope") or "kitchen")
        except Exception:  # 영역이 지워졌거나 하면 다시 계산한다
            return True
        return now != spec["conditions_revision"]

    def _fresh_case(self, room, p: dict, case_id: str) -> tuple[dict, bool]:
        """집이나 조건이 바뀌었으면 그 케이스를 지금 기준으로 다시 계산한다 (예전 미리 보기를 덮어쓰지 않고 바뀐 점을 알린다)."""
        k = self._sync_brief(p)
        c = self._case(p, case_id)
        if not self._case_stale(room, p, k, c):
            return c, False
        new = self._case_eval(room, p, {"case_id": c["case_id"], "items": c["items"]}, self._space(room, p),
                              self._prices({i["sku"] for i in c["items"]}), self._discounts(), k["brief"].get("owned") or [])
        return new, True

    def _case_layout(self, room, p: dict, case_id: str, layout: int) -> tuple[dict, dict, bool]:
        c, stale = self._fresh_case(room, p, case_id)
        if not c["layouts"]:
            raise self._invalid("이 비교안은 놓을 자리가 없어요: " + " · ".join(c["check"]["reasons"]))
        return c, c["layouts"][min(max(0, layout), len(c["layouts"]) - 1)], stale

    def kitchen_preview(self, pid: str, case_id: str, layout: int = 0) -> dict:
        room, p = self.get_room(pid), self.get_project(pid)
        c, lay, stale = self._case_layout(room, p, case_id, layout)
        r = self.assembly_apply_candidate(pid, lay["spec"], lay["apps"], commit=False)
        if not r.get("ok"):
            raise self._invalid("이 배치는 지금 놓을 수 없어요: " + " · ".join(i["label"] for i in r.get("issues") or []))
        return {"scene_state": r["scene_state"], "installation": r.get("installation"), "case": c, "layout": lay, "stale": stale,
                "preview": True, "note": "앞서 비교한 뒤 집이나 조건이 바뀌어 지금 기준으로 다시 계산했어요" if stale else None}

    def kitchen_apply(self, pid: str, case_id: str, layout: int = 0) -> dict:
        room, p = self.get_room(pid), self.get_project(pid)
        c, lay, _stale = self._case_layout(room, p, case_id, layout)
        if lay["blocking"]:
            raise self._invalid("놓을 수 없는 배치예요: " + " · ".join(lay["blocking"]))
        out = self.assembly_apply_candidate(pid, lay["spec"], lay["apps"], commit=True)
        if out.get("ok") is False:
            raise self._invalid("이 배치는 지금 놓을 수 없어요: " + " · ".join(i["label"] for i in out.get("issues") or []))
        p = self.get_project(pid)
        k = self._kit(p)
        k["applied"] = {"case_id": case_id, "layout": lay["index"], "wall_id": lay["wall_id"],
                        "assembly_id": (p["scene_state"].get("kitchen_assembly") or {}).get("assembly_id")}
        k["home"] = "applied"  # 집이 바뀌었으니 남은 비교안은 미리 볼 때 지금 집으로 다시 계산한다
        self._save_project(p)
        out = self._rebuild(pid)
        out["kitchen"] = self._kitchen_view(room, p)
        return out
