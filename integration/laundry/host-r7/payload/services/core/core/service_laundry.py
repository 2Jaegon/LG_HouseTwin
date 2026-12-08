"""세탁기 아래·건조기 위의 명시적 두 제품 적층. 도면·현장 적합을 대신 승인하지 않는다."""
from __future__ import annotations

import copy
import math
import json
from pathlib import Path
from functools import lru_cache

from recommender.fit import Verdict
from recommender.pose import check_pose

from . import laundry_stack as L
from .model_datum import review_product


@lru_cache(maxsize=2)
def _registered_laundry_models(path, modified_ns):
    return json.loads(Path(path).read_text(encoding="utf-8")).get("models",{})


class LaundryMixin:
    @staticmethod
    def _laundry_models():
        """Registered R6/R7 SKUs only; pair mocks and commerce state cannot widen this scope."""
        path=Path(L.RULES)
        return _registered_laundry_models(str(path),path.stat().st_mtime_ns) if path.is_file() else {}

    def _laundry_site_reason(self, sku, *, stacked=False, models=None):
        model=(self._laundry_models() if models is None else models).get(sku)
        if not model:
            return None
        category=model.get("category")
        pending=[("laundry_electric_unknown","회로 공유·전용 전원·접지 및 플러그 실제 연결"),
                 ("laundry_floor_unknown","바닥 수평·단차·지지 및 높이 조정 후 상부 여유"),
                 ("laundry_motion_access_unknown","문 전체 경로·세제함·필터·정비 인출 공간"),
                 ("laundry_entry_unknown","설치자리 밖 반입 경로·작업 공간")]
        if category in ("washer","wash_tower"):
            pending.extend([("laundry_water_unknown","급수 연결점·실제 경로·연결 높이·모델별 호스 조건"),
                            ("laundry_drain_unknown","배수 연결점·실제 경로·연결 높이·모델별 호스 조건")])
        if category in ("dryer","wash_tower"):
            pending.append(("laundry_dryer_drain_mode_unknown","해당 건조부 배수 방식과 그 방식에 필요한 실제 연결"))
        if stacked:
            pending.append(("laundry_stack_workspace_unknown","직렬 조립 작업 공간·키트 체결·고정·완성 높이·앞면 정렬"))
        source={"status":"check","sku":sku,"installation_mode":"stacked" if stacked else "standalone_or_parallel",
                "url":L.GUIDE,"model_source":copy.deepcopy(model.get("source")),"model_specific_conditions_verified":False,
                "field_installation_approved":False,"scan_confirms_hidden_utilities_or_support":False,
                "checks":[{"code":code,"status":"check","label":label+" 현장 확인 필요",
                           "compared_values":None,"measurement_datum":None,"unit":None,"input_evidence":None,
                           "preceding_work":None,"source":{"url":L.GUIDE,"model_specific_limit_verified":False}} for code,label in pending]}
        return {"code":"laundry_site_unknown","verdict":"conditional","ref":sku,
                "label":"모델별 급배수·전원·바닥·개폐·반입 조건은 현장 확인 필요","source":source}

    def _laundry_read_review(self, p):
        """Project DB get() decodes a new body; project reads never save or rebuild it."""
        models=self._laundry_models()
        placements=(p.get("scene_state") or {}).get("placements") or []
        lowers={x.get("stack_on") for x in placements if x.get("stack_on")}
        for item in placements:
            reason=self._laundry_site_reason(item.get("sku"),stacked=bool(item.get("stack_on") or item.get("placement_id") in lowers),models=models)
            if reason is None:
                continue
            reasons=item.get("reasons") or []
            found=any(r.get("code")=="laundry_site_unknown" for r in reasons)
            item["reasons"]=[reason if r.get("code")=="laundry_site_unknown" else r for r in reasons]+([] if found else [reason])
            if item.get("verdict")=="fit":
                item["verdict"]="conditional"
        return p

    def _laundry_fit_dict(self, product, result):
        reason=self._laundry_site_reason(product.sku)
        if reason is None:
            return result
        out=copy.deepcopy(result) if result is not None else {"sku":product.sku,"verdict":"unknown","label":Verdict.UNKNOWN.label,"dims":{},"placement":None}
        if out.get("verdict")=="fit":
            out.update(verdict="conditional",label=Verdict.CONDITIONAL.label)
        out["reasons"]=[r for r in out.get("reasons") or [] if isinstance(r,dict) and r.get("code")!="laundry_site_unknown"]+[reason]
        out["site_review"]=copy.deepcopy(reason["source"])
        if reason["label"] not in out.setdefault("notes",[]):
            out["notes"].append(reason["label"])
        return out

    def _laundry_fit_result(self, product, result):
        reason=self._laundry_site_reason(product.sku)
        if reason is not None:
            if result.verdict==Verdict.FIT:
                result.verdict=Verdict.CONDITIONAL
            if reason["label"] not in result.notes:
                result.notes.append(reason["label"])
        return result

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

    def _laundry_cap(self, p, placement_id, result, product=None):
        placements=p["scene_state"]["placements"]
        item=next((x for x in placements if x["placement_id"]==placement_id),None)
        sku=product.sku if product is not None else (item or {}).get("sku")
        stacked=bool((item or {}).get("stack_on") or any(x.get("stack_on")==placement_id for x in placements if placement_id))
        reason=self._laundry_site_reason(sku,stacked=stacked)
        if reason is not None:
            result.reasons=[r for r in result.reasons if r.get("code")!="laundry_site_unknown"]+[reason]
            if result.verdict==Verdict.FIT:
                result.verdict=Verdict.CONDITIONAL
        if placement_id is None:
            return result
        upper=item if item and item.get("stack_on") else next((x for x in placements if x.get("stack_on")==placement_id),None)
        if upper:
            _, review = self._laundry_review(p, upper)
            mounting=review.get("mounting") or {}
            unverified_height=bool(item and item.get("stack_on") and
                (mounting.get("installed_height_mm") is None or mounting.get("offset_m") is None or
                 (review.get("preview") or {}).get("confirmed") is not True))
            height_checks=[]
            if unverified_height:
                # _judge already used the preview host elevation. A visual offset cannot prove a ceiling failure.
                height_checks=[r for r in result.reasons if r.get("code") in ("ceiling_low","ceiling_tight")]
                result.reasons=[r for r in result.reasons if r.get("code") not in ("ceiling_low","ceiling_tight")]
                if result.verdict==Verdict.NO_FIT and not any(r.get("verdict")=="no_fit" for r in result.reasons):
                    result.verdict=Verdict.CONDITIONAL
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
                    if unverified_height and reason.get("code") in ("ceiling_low","ceiling_tight"):
                        height_checks.append(reason)
                        continue
                    if reason.get("verdict")=="no_fit":
                        result.verdict=Verdict.NO_FIT
                        if not any(x.get("code")==reason["code"] and x.get("ref")==reason.get("ref") for x in result.reasons):
                            result.reasons.append({**reason,"source":{"url":L.GUIDE,"checked_at":"2026-12-08","minimum_clearance_mm":50}})
            if height_checks:
                ref=next((r.get("ref") for r in height_checks if r.get("ref")),None)
                wall=next((w for w in self.get_room(p["project_id"]).walls if w.wall_id==ref),None)
                measured=wall.measured if wall else None
                height=(measured.height_m if measured and measured.height_m else None) or (wall.scanned.height_m if wall else None)
                result.reasons.append({"code":"ceiling_tight","label":"정확한 직렬 설치 높이·다리 조정·상부 여유는 현장 확인 필요",
                    "verdict":"conditional","ref":ref,"source":{"url":L.GUIDE,"unverified_stack_height":True,
                    "available_height_mm":height*1000 if height is not None else None,
                    "height_input_evidence":measured.by if measured and measured.height_m else "scan" if wall else None,
                    "measurement_datum":None,"unit":"mm","official_installed_height_mm":mounting.get("installed_height_mm"),
                    "kit_offset_m":mounting.get("offset_m"),"preview_base_m":upper.get("base_m"),
                    "preview_gap_mm":(review.get("preview") or {}).get("gap_mm"),"preview_only":True,
                    "body_height_sum_is_installation_minimum":False,"leg_removal_or_adjustment_verified":False,
                    "field_installation_approved":False,"deferred_height_codes":sorted({r["code"] for r in height_checks})}})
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
        if product.category=="washer":
            known={row["upper_sku"] for row in candidates}
            for placed in p["scene_state"]["placements"]:
                if placed["sku"] in known:
                    continue
                other=self.catalog.get(placed["sku"])
                if other.category=="dryer":
                    review=L.review_pair(product,other,None)
                    candidates.append({**review,"upper_sku":other.sku,"kit_sku":review.get("recommended_kit"),
                        "requires_existing_upper":True,"existing_pair_unconfirmed":True})
                    known.add(other.sku)
        lower_candidates=[]
        if product.category=="dryer":
            lower_skus={row["lower"] for row in L.read_rules().get("pairs",[]) if row.get("upper")==product.sku}
            for placed in p["scene_state"]["placements"]:
                if self.catalog.get(placed["sku"]).category=="washer":lower_skus.add(placed["sku"])
            for lower_sku in sorted(lower_skus):
                try:other=self.catalog.get(lower_sku)
                except KeyError:continue
                pair=next((row for row in L.read_rules().get("pairs",[]) if row.get("lower")==lower_sku and row.get("upper")==product.sku),{})
                review=L.review_pair(other,product,pair.get("recommended_kit"))
                lower_candidates.append({**review,"lower_sku":lower_sku,"kit_sku":pair.get("recommended_kit"),
                    "existing_lower_ids":[row["placement_id"] for row in p["scene_state"]["placements"] if row["sku"]==lower_sku]})
        return {"door_state":self.laundry_door_state(pid,placement_id)["state"] if product.category in ("washer","dryer","wash_tower") and (L.ROOT/"apps/web/models/products/rigs"/(product.sku+".json")).is_file() else None,"lower_candidates":lower_candidates,"placement_id":placement_id,"sku":product.sku,"category":product.category,"one_body":product.category=="wash_tower",
                "rear_appearance":copy.deepcopy(L.read_rules().get("models",{}).get(product.sku,{}).get("rear_appearance")),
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
                if reason.get("verdict")=="no_fit":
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


    def laundry_unstack(self, pid, upper_id, dry_run=True):
        """Explicitly return the same upper appliance to the floor; preview and apply share rejudgement."""
        from .service import Invalid
        p=copy.deepcopy(self.get_project(pid));room=self.get_room(pid)
        upper=self._find_placement(p,upper_id)
        lower=next((x for x in p["scene_state"]["placements"] if x["placement_id"]==upper.get("stack_on")),None)
        if not lower:
            raise Invalid("직렬 연결된 건조기가 아니에요")
        gap=(lower["size_m"][0]+upper["size_m"][0])/2+.15
        yaw=lower["yaw_rad"]+math.pi/2
        upper["center_xz"]=[round(lower["center_xz"][0]+math.cos(yaw)*gap,6),round(lower["center_xz"][1]+math.sin(yaw)*gap,6)]
        upper["yaw_rad"]=lower["yaw_rad"];upper["base_m"]=0
        for key in ("stack_on","stack_kit","stack_review","on"):
            upper.pop(key,None)
        self._rejudge_all(room,p)
        upper.pop("on",None)
        checks=[{**reason,"status":"blocked"} for reason in upper.get("reasons",[]) if reason.get("verdict")=="no_fit"]
        review={"status":"blocked" if checks else "check","checks":checks or [{"code":"laundry_unstack_site","status":"check","label":"바닥 단독 배치로 전환해요. 실제 연결·통로·바닥 조건은 확인 필요해요"}]}
        if checks:return {"ok":False,"preview":dry_run,"applied":False,"review":review}
        result={"ok":True,"preview":dry_run,"applied":not dry_run,"review":review,"scene_state":p["scene_state"]}
        if dry_run:return result
        self._save_project(p);out=self._rebuild(pid);out.update(result);return out


    def _laundry_door_values(self, item):
        from pathlib import Path
        import json
        from .service import Invalid
        product=self.catalog.get(item["sku"])
        path=L.ROOT/"apps/web/models/products/rigs"/(product.sku+".json")
        if product.category not in ("washer","dryer","wash_tower") or not path.is_file():
            raise Invalid("이 제품의 세탁 문 개폐 사양을 확인해야 해요")
        hinges=json.loads(path.read_text(encoding="utf8")).get("hinges",{})
        if not hinges or len(hinges)>2:raise Invalid("세탁 문 개폐 사양 확인 필요")
        values={key:0 for key in hinges}
        for key,value in (item.get("laundry_door_state") or {}).items():
            if key in hinges and isinstance(value,(float,int)) and not isinstance(value,bool) and math.isfinite(value):
                values[key]=max(0,min(hinges[key]["max_deg"],value))
        return hinges,values

    def laundry_door_state(self,pid,placement_id):
        item=self._find_placement(self.get_project(pid),placement_id)
        _,values=self._laundry_door_values(item)
        return {"placement_id":placement_id,"state":values,"preview_only":True,"physical_collision_eligible":False}

    def set_laundry_doors(self,pid,placement_id,state):
        from .service import Invalid
        p=self.get_project(pid);item=self._find_placement(p,placement_id);hinges,values=self._laundry_door_values(item)
        if not state or not isinstance(state,dict):raise Invalid("문별 표시 상태를 입력해 주세요")
        for key,value in state.items():
            if (key not in hinges or not isinstance(value,(float,int)) or isinstance(value,bool)
                    or not math.isfinite(value) or value<0 or value>hinges[key]["max_deg"]):
                raise Invalid("이 모델의 문별 표시 각도 범위를 확인해 주세요")
            values[key]=value
        item["laundry_door_state"]=values
        self._save_project(p)
        return {"placement_id":placement_id,"state":values,"preview_only":True,"physical_collision_eligible":False}
