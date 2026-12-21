"""하우니가 직접 놓기: '냉장고 넣어 줘'처럼 놓아 달라고 하면 지금 집을 보고 갈리는 것만 하나씩 묻는다.

질문과 추천은 모두 코드가 계산한다 (지금 놓인 것·영역·판정). AI는 쓰지 않는다.
1차(assist): 같은 종류가 이미 있으면 바꿀지·하나 더인지, 어떤 모델로 할지.
2차(agent_spots): 고른 모델이 들어가는 자리(영역마다 하나)와 색. 놓기는 화면이 기존 배치 API로 한다.
"""
from __future__ import annotations

import re

from recommender.pose import Pose
from recommender.runs import josa

from .ai_products import CATEGORY_KO, categories_requested, rule_based_products
from recommender.finder import Conditions

# 놓아 달라는 말 ('추천해 줘'·'뭐가 좋아'는 고르기만)
ACT = re.compile(r"(넣어|놓아|놔\s*줘|놔줘|놓을래|넣을래|배치해|설치해|두어|둬\s*줘|둬줘|갖다\s*놔|바꿔\s*줘|바꿔줘|교체해)")
ADD = re.compile(r"(하나\s*더|한\s*대\s*더|추가로|더\s*놓|더\s*넣)")
SWAP = re.compile(r"(바꿔|교체)")
# 꾸미기·설계 요청에 가전이 섞인 말은 조합 만들기로 ('화이트 우드 주방, 식기세척기 넣어서')
DESIGN = re.compile(r"(꾸며|꾸미|설계|리모델링|분위기|스타일|느낌|우드|화이트\s*톤|모던|미니멀|넣어서|놓아서)")
VERDICT_KO = {"fit": "들어가요", "conditional": "확인 필요", "unknown": "확인 필요", "no_fit": "안 들어가요"}
MAX_MODELS = 3
MAX_SPOTS = 3


def wants_action(prompt: str) -> bool:
    return bool(ACT.search(prompt or "")) and not DESIGN.search(prompt or "")


class AgentMixin:
    def _agent_turn(self, pid: str, prompt: str, kitchen_active: bool = False) -> dict | None:
        """놓아 달라는 말이고 가전 종류가 하나면 질문 목록. 아니면 None (다른 길로).
        하우니 설계안을 적용한 집·주방 만들기 중에는 그쪽 대화가 고친다 ('지금 배치를 고칠까요, 새 안을 만들까요?')."""
        if kitchen_active or not wants_action(prompt):
            return None
        if self._has_design(self.get_project(pid)):
            return None
        cats = categories_requested(prompt)
        if len(cats) != 1:
            return None
        mode = "replace" if SWAP.search(prompt) else "add" if ADD.search(prompt) else None
        return self.agent_plan(pid, cats[0], rule_based_products(prompt), mode=mode)

    def agent_plan(self, pid, cat, intent, *, mode=None, sku=None, targets=None):
        """Build the existing appliance choice card from validated conditions."""
        p, room = self.get_project(pid), self.get_room(pid)
        same = [x["placement_id"] for x in p["scene_state"]["placements"]
                if not x.get("cab") and self._agent_category(x.get("sku")) == cat
                and (targets is None or x["placement_id"] in targets)]
        questions = []
        if same and mode is None:
            questions.append({
                "key": "replace", "targets": same,
                "question": f"있는 {josa(CATEGORY_KO.get(cat, '가전'), '을를')} 바꿀까요, 하나 더 놓을까요?",
                "choices": [{"id": "replace", "label": "바꾸기", "recommended": True},
                            {"id": "add", "label": "하나 더", "recommended": False}]})
        replace = same if mode == "replace" else []
        models = self._agent_models(room, p, intent, cat, sku=sku)
        if not models:
            return {"type": "message", "message": f"이 집에 들어가는 {josa(CATEGORY_KO.get(cat, '제품'), '을를')} 찾지 못했어요. 가구를 치우거나 다른 조건으로 말해 주세요."}
        questions.append({"key": "sku", "question": "어떤 모델로 할까요?", "choices": models})
        ko = CATEGORY_KO.get(cat, "가전")
        seen = f"지금 집에 {josa(ko, '이가')} {len(same)}대 있어요" if same else f"지금 집에는 {josa(ko, '이가')} 없어요"
        return {"type": "agent", "category": cat, "replace": replace, "questions": questions,
                "message": f"{seen}. 이 집에 들어가는 모델 {len(models)}개를 찾았어요. 정할 것만 하나씩 묻고 제가 직접 놓을게요."}

    def _agent_category(self, sku: str | None) -> str | None:
        try:
            return self.catalog.get(sku).category if sku else None
        except Exception:  # 꾸미기 가구·빠진 제품
            return None

    def _agent_models(self, room, p: dict, said, cat: str, *, sku=None) -> list[dict]:
        """말한 조건에 맞고 이 집 어딘가에 들어가는 모델 3개. 첫 번째가 추천."""
        conds = {**said.conditions(), "category": cat}
        if sku:
            prod = self.catalog.get(sku)
            found = [{"product": prod.model_dump(), "family_name": prod.name}]
        else:
            found = self.find(Conditions(**conds, sort=said.sort, limit=12), p["project_id"])["items"]
        out = []
        for it in found:
            prod = self.catalog.get(it["product"]["sku"])
            if prod.demo_only or prod.withdrawn or not (prod.product_dims_mm.w):
                continue
            r = self._auto_spot_in(room, p, prod)[0]
            if r is None or r.verdict.value == "no_fit":
                continue
            d = prod.product_dims_mm
            out.append({"id": prod.sku, "sku": prod.sku, "label": re.sub(r"^LG\s*", "", it["family_name"]),
                        "width_mm": round(d.w), "price_krw": prod.price_krw, "verdict": r.verdict.value,
                        # 칩에는 숫자만 (이름이 같은 모델도 가려지게), 판정·모델 코드는 툴팁
                        "meta": " · ".join(x for x in (f"{prod.price_krw // 10_000:,}만 원" if prod.price_krw else None, f"폭 {round(d.w):,}") if x),
                        "sub": f"{prod.sku} · {VERDICT_KO[r.verdict.value]}",
                        "recommended": not out})
            if len(out) == MAX_MODELS:
                break
        return out

    def agent_spots(self, pid: str, sku: str, replace: list[str] | None = None) -> dict:
        """고른 모델이 들어가는 자리: 바꾸는 자리 → 맞는 영역 → 다른 영역 차례로, 영역마다 하나. 색도 같이."""
        from recommender.areas import wanted

        prod, room, p = self._item(sku, None), self.get_room(pid), self.get_project(pid)
        gone = set(replace or [])
        q = self._scratch(p)
        old = [x for x in q["scene_state"]["placements"] if x["placement_id"] in gone]
        q["scene_state"]["placements"] = [x for x in q["scene_state"]["placements"] if x["placement_id"] not in gone]
        choices = []

        def add(label: str, r):
            spot = self._agent_spot(room, q, prod, r)
            if spot is None or any(_near(spot["pose"]["center_xz"], c["pose"]["center_xz"]) for c in choices):
                return
            choices.append({"id": f"s{len(choices)}", "label": label, **spot,
                            "sub": VERDICT_KO[spot["verdict"]], "recommended": False})

        for x in old:  # 바꾸기: 원래 있던 자리 그대로가 첫 후보
            j = self._judge(room, q, prod, Pose(tuple(x["center_xz"]), x["yaw_rad"], x.get("wall_id")))
            if j.verdict.value != "no_fit" and j.size_m is not None:
                add("원래 자리", j)
        want = wanted(prod.category, prod.zone_fit) or set()
        areas = sorted(self._areas(room, q), key=lambda a: not (a.purposes & want))  # 맞는 영역 먼저
        for a in areas:
            if len(choices) >= MAX_SPOTS:
                break
            if len(a.polygon) >= 3 and (r := self._auto_spot_where(room, q, prod, a.has)) is not None:
                add(a.name, r)
        if not choices:
            r, region, _ = self._auto_spot_in(room, q, prod)
            if r is not None:
                add(region.name if region.kind == "in" and region.name else "들어가는 벽 자리", r)
        choices = choices[:MAX_SPOTS]
        best = next((c for c in choices if c["verdict"] == "fit"), choices[0] if choices else None)
        if best:
            best["recommended"] = True
        fam = self.catalog.family_of(sku)
        colors = [{"id": v["sku"], "sku": v["sku"], "label": v.get("color") or v["sku"], "hex": v.get("hex"),
                   "recommended": v["sku"] == sku} for v in fam["variants"]
                  if not self.catalog.get(v["sku"]).withdrawn]
        return {"sku": sku, "spots": choices, "colors": colors if len(colors) > 1 else []}

    def _agent_spot(self, room, q: dict, prod, r) -> dict | None:
        """찾은 자리를 auto_spot과 같은 순서로 다듬어 화면이 그대로 놓을 수 있는 값으로."""
        q2 = self._scratch(q)
        pose = self._settle(room, q2, prod, Pose(tuple(r.pose.center_xz), r.pose.yaw_rad))
        if r.pose.wall_id and not pose.wall_id:
            pose = Pose(pose.center_xz, pose.yaw_rad, r.pose.wall_id)
        if bay := self._slot(room, q2, prod, pose):
            pose = bay.pose
            self._apply_slot(room, q2, bay, new_id=lambda: "preview")
        j = self._judge(room, q2, prod, pose)
        if j.size_m is None or j.verdict.value == "no_fit":
            return None
        return {"pose": {"center_xz": [round(v, 4) for v in j.pose.center_xz], "yaw_rad": j.pose.yaw_rad, "wall_id": j.pose.wall_id},
                "base_m": round(j.base_m, 3), "size_m": list(j.size_m), "verdict": j.verdict.value, "reasons": j.reasons}


def _near(a, b, tol: float = 0.3) -> bool:
    return abs(a[0] - b[0]) < tol and abs(a[1] - b[1]) < tol
