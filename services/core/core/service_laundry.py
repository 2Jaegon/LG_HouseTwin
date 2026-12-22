"""세탁기 아래·건조기 위의 명시적 두 제품 적층. 도면·현장 적합을 대신 승인하지 않는다."""
from __future__ import annotations

import copy
import math

from recommender.fit import Verdict
from recommender.pose import check_pose

from . import laundry_stack as L
from .model_datum import review_product


class LaundryMixin:
    def _laundry_review(self, p, upper):
        lower = next((x for x in p["scene_state"]["placements"] if x["placement_id"] == upper.get("stack_on")), None)
        if not lower:
            return None, {"status":"blocked","can_stack":False,"checks":[{"code":"laundry_support_missing","status":"blocked","label":"적층 세탁기 지지점이 없어요"}]}
        return lower, L.review_pair(self.catalog.get(lower["sku"]), self.catalog.get(upper["sku"]), upper.get("stack_kit"))

    def _laundry_sync(self, p):
        for upper in p["scene_state"]["placements"]:
            if not upper.get("stack_on"):
                continue
            lower, review = self._laundry_review(p, upper)
            upper["stack_review"] = review
            if lower and lower.get("size_m"):
                # 이미 저장된 표시 연결은 규칙이 미확인이 되어도 바닥으로 떨어뜨리지 않는다.
                # 호환·설치 승격은 하지 않으며 최종 판정은 _laundry_cap에서 다시 제한한다.
                upper.update(center_xz=list(lower["center_xz"]), yaw_rad=lower["yaw_rad"], on=lower["placement_id"],
                    base_m=round((lower.get("base_m") or 0)+lower["size_m"][1]+review.get("preview",{}).get("gap_mm",15)/1000,6))

    def _laundry_host(self, p, placement_id):
        upper = next((x for x in p["scene_state"]["placements"] if x["placement_id"] == placement_id and x.get("stack_on")), None)
        if not upper:
            return None
        lower, _ = self._laundry_review(p, upper)
        if not lower or not lower.get("size_m"):
            return None
        return {"id":lower["placement_id"],"center_xz":tuple(lower["center_xz"]),"yaw_rad":lower["yaw_rad"]-math.pi/2,
                "w":lower["size_m"][0],"d":lower["size_m"][2],"top_m":upper["base_m"]}

    def _laundry_cap(self, p, placement_id, result):
        if placement_id is None:
            return result
        placements=p["scene_state"]["placements"]
        item=next((x for x in placements if x["placement_id"]==placement_id),None)
        upper=item if item and item.get("stack_on") else next((x for x in placements if x.get("stack_on")==placement_id),None)
        if upper:
            _, review = self._laundry_review(p, upper)
            if item and review["can_stack"]:
                # 공식 전용키트 가이드의 최소 여유. 원래 본체·카탈로그 값은 수정하지 않는다.
                product,_=review_product(self.catalog.get(item["sku"]))
                minimum={axis:max(50.,getattr(product.clearance_mm,axis) or 0.) for axis in ("side","back","top")}
                if not item.get("stack_on"):
                    minimum["top"]=0.  # 최소 높이 여유는 적층 전체 위이며 두 본체 사이의 키트 간격이 아니다.
                clearance=product.clearance_mm.model_copy(update=minimum)
                product=product.model_copy(update={"clearance_mm":clearance,
                    "door_swing_mm":product.door_swing_mm+50 if product.door_swing_mm is not None else None})
                checked=check_pose(self.get_room(p["project_id"]),product,result.pose,self.fit_cfg,
                    others=self._others(p,placement_id),hidden=self._blocked_off(p),host=self._laundry_host(p,placement_id))
                for reason in checked.reasons:
                    if reason.get("verdict")=="no_fit":
                        result.verdict=Verdict.NO_FIT
                        if not any(x.get("code")==reason["code"] and x.get("ref")==reason.get("ref") for x in result.reasons):
                            result.reasons.append({**reason,"source":{"url":L.GUIDE,"checked_at":"2026-12-08","minimum_clearance_mm":50}})
            if review["status"] == "blocked":
                result.verdict = Verdict.NO_FIT
            elif not review["can_stack"] and result.verdict != Verdict.NO_FIT:
                result.verdict = Verdict.UNKNOWN
            elif result.verdict == Verdict.FIT:
                result.verdict = Verdict.CONDITIONAL
            result.reasons.append({"code":"laundry_stack","label":"적층 호환과 현장 설치 조건을 확인해 주세요",
                "verdict":result.verdict.value,"ref":upper["stack_on"],"source":copy.deepcopy(review)})
        return result

    def _laundry_linked(self, p, placement_id):
        return any(x.get("stack_on") == placement_id for x in p["scene_state"]["placements"])

    def laundry_options(self, pid, placement_id):
        p = self.get_project(pid)
        item = self._find_placement(p, placement_id)
        product = self.catalog.get(item["sku"])
        linked = next((x for x in p["scene_state"]["placements"] if x.get("stack_on") == placement_id), None)
        current = item if item.get("stack_on") else linked
        candidates = []
        if product.category == "washer":
            for row in L.read_rules().get("pairs") or []:
                if row.get("lower") != product.sku:
                    continue
                try:
                    upper = self.catalog.get(row["upper"])
                except KeyError:
                    continue
                review = L.review_pair(product,upper,row.get("recommended_kit"))
                candidates.append({**review,"upper_sku":upper.sku,"kit_sku":row.get("recommended_kit"),
                    "requires_existing_upper":not upper.on_sale or upper.options.get("purchase_eligible")=="false"})
        return {"placement_id":placement_id,"sku":product.sku,"category":product.category,"one_body":product.category=="wash_tower",
                "current_stack":copy.deepcopy(current),"candidates":candidates}

    def laundry_stack(self, pid, lower_id, upper_id=None, upper_sku=None, kit_sku=None, dry_run=True):
        from .service import Invalid
        if bool(upper_id) == bool(upper_sku):
            raise Invalid("기존 건조기 ID 또는 새로 명시한 건조기 SKU 중 하나만 골라 주세요")
        room, original = self.get_room(pid), self.get_project(pid)
        p = copy.deepcopy(original)
        lower = self._find_placement(p,lower_id)
        if upper_id:
            upper = self._find_placement(p,upper_id)
            product = self.catalog.get(upper["sku"])
        else:
            product = self.catalog.get(upper_sku)
            upper = {"placement_id":"preview_laundry_"+lower_id,"sku":product.sku,"zone_id":None,"wall_id":None,
                     "color":None,"hex":None,"tabletop":False}
        review = L.review_pair(self.catalog.get(lower["sku"]),product,kit_sku)
        conflicts = [x for x in p["scene_state"]["placements"] if x.get("stack_on")==lower_id and x["placement_id"]!=upper.get("placement_id")]
        owned = ((p["scene_state"].get("home") or {}).get("owned") or [])
        if (conflicts or lower.get("stack_on") or lower.get("on") or lower.get("in_cab")
                or upper.get("stack_on") not in (None,lower_id) or upper.get("in_cab")):
            review["can_stack"]=False
            review["checks"].append({"code":"laundry_link_conflict","status":"blocked","label":"기존 적층·가구 연결을 먼저 분리해 주세요"})
            review["status"]="blocked"
        if not upper_id and (not product.on_sale or product.options.get("purchase_eligible")=="false") and not any(x.get("sku")==product.sku for x in owned):
            review["can_stack"]=False
            review["checks"].append({"code":"laundry_existing_only","status":"check","label":"새 구매 대상이 아니에요. 명시한 기존 보유 건조기만 사용할 수 있어요"})
        if not review["can_stack"]:
            return {"ok":False,"preview":dry_run,"applied":False,"review":review,"stack":None}
        upper.update(L.stack_geometry(lower,product,review))
        if not upper_id:
            p["scene_state"]["placements"].append(upper)
        self._rejudge_all(room,p)
        for item in (lower,upper):
            for reason in item.get("reasons") or []:
                if reason.get("verdict")=="no_fit" and reason.get("code")!=self.UTILITY_CODE:  # 설비 핀 없음은 적층을 막지 않는다 (판정에만)
                    review["checks"].append({**reason,"status":"blocked"})
                    review["status"]="blocked"
        if review["status"]=="blocked":
            return {"ok":False,"preview":dry_run,"applied":False,"review":review,"stack":None}
        if not dry_run and not upper_id:
            upper["placement_id"]=self.db.next_id("pl")
        stack = {"lower_id":lower_id,"upper_id":upper["placement_id"],"lower_sku":lower["sku"],"upper_sku":upper["sku"],
                 "kit_sku":kit_sku,"base_m":upper["base_m"],"preview_gap_mm":15,"physical_dimensions_verified":False}
        result = {"ok":True,"preview":dry_run,"applied":not dry_run,"review":review,"stack":stack,"scene_state":p["scene_state"]}
        if dry_run:
            return result
        self._save_project(p)
        out = self._rebuild(pid)
        out.update({**result,"scene_state":out["scene_state"],"laundry_result":{k:v for k,v in result.items() if k!="scene_state"}})
        return out
