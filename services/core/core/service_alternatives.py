"""배치 불가·조건부 제품의 대안 추천 (docs/specs/fit-rules.md '대안 추천').

놓아 둔 LG 제품 하나를 기준으로, 같은 종류 제품을 같은 자리·방향에서 자유 배치 판정(_judge)으로 다시 보고
recommender.alternatives가 고른 상위 제품을 돌려준다. 저장하지 않는다. 고른 제품으로 바꿔 놓는 건 apply_alternative가 한다.
"""
from __future__ import annotations

import copy

from core.models import Product
from recommender import utility as U
from recommender.alternatives import LIMIT, recommend_alternatives

from .decor import is_decor

APPLY_LIMIT = 10  # 고른 제품이 아직 추천 안에 있는지 볼 때는 화면에 보인 것보다 넉넉히


class AlternativesMixin:
    def alternatives(self, pid: str, placement_id: str, limit: int = LIMIT) -> dict:
        from .service import Invalid

        room, p = self.get_room(pid), self.get_project(pid)
        x = self._find_placement(p, placement_id)
        if is_decor(x.get("sku")):
            raise Invalid("대안 추천은 LG 제품만 할 수 있어요")
        base = self.catalog.get(x["sku"])
        center, yaw = x["center_xz"], float(x.get("yaw_rad") or 0.0)
        snap = bool(x.get("wall_id"))  # 벽에 붙여 둔 제품이면 대안도 같은 벽에 붙여 본다
        pins = self._home(p)["pins"]

        def judge(prod: Product) -> dict:
            pose = self._pose(room, prod, center, yaw, snap, p)
            r = self._judge(room, p, prod, pose, exclude=placement_id)
            return {"verdict": r.verdict.value, "reasons": r.reasons, "pose": r.pose.to_dict()}

        def utility(prod: Product) -> dict | None:
            d = prod.product_dims_mm
            if None in (d.w, d.h, d.d):
                return None
            at = {"placement_id": placement_id, "center_xz": center, "yaw_rad": yaw,
                  "size_m": [d.w / 1000, d.h / 1000, d.d / 1000]}
            return U.judge({"sku": prod.sku, "category": prod.category, "name": prod.name, "needs_drain": prod.needs_drain}, at, pins)

        variants = {v["sku"]: (f, v) for f in self.catalog.families() for v in f["variants"]}
        res = recommend_alternatives(base, {"verdict": x.get("verdict"), "reasons": x.get("reasons") or []},
                                     self.catalog.products, judge, utility,
                                     family_of=lambda sku: variants[sku][0]["family_id"] if sku in variants else None,
                                     limit=limit)
        for it in [res["base"], *res["items"]]:
            it["thumb"] = variants[it["sku"]][1].get("thumb") if it["sku"] in variants else None
        return {"project_id": pid, "placement_id": placement_id, **res}

    def apply_alternative(self, pid: str, placement_id: str, sku: str) -> dict:
        """'이 위치에 배치하기': 추천 목록에 있는 제품만, 추천할 때 판정한 그 자리에 바꿔 놓는다.
        자리는 화면이 보낸 값이 아니라 여기서 다시 계산한다. 새로 놓다가 실패하면 원래 제품을 되돌린다."""
        from .service import Invalid

        it = next((i for i in self.alternatives(pid, placement_id, limit=APPLY_LIMIT)["items"] if i["sku"] == sku), None)
        if it is None:
            raise Invalid("이 자리에 추천한 제품이 아니에요. 추천을 다시 불러와 주세요")
        old = copy.deepcopy(self._find_placement(self.get_project(pid), placement_id))
        self.delete_placement(pid, placement_id)
        try:
            pose = it["pose"]
            out = self.place_at(pid, sku, pose["center_xz"], pose["yaw_rad"], snap=False, wall_id=pose.get("wall_id"),
                                slot=False)  # 추천 판정과 같은 자리 그대로 (장 칸에 끼우지 않음)
        except Exception:
            p = self.get_project(pid)
            p["scene_state"]["placements"].append(old)
            self._rejudge_all(self.get_room(pid), p)
            self._save_project(p)
            raise
        out["replaced"] = placement_id
        return out
