"""레퍼런스를 우리 집에 맞게 적용 (docs/builtin-layout/PLAN.md Phase 5).

1. 레퍼런스 분석 JSON을 스키마로 검증한다 (기본 제공 = data/references, 사진 = core.ai_reference).
2. 규칙 엔진이 이 집에서 실제로 되는 후보를 모두 만든다 (하우니·LLM 없이, LayoutMixin._all_candidates).
3. 그중 레퍼런스 구조와 가장 맞는 것을 고르고, 레퍼런스 색·재질을 이 집 마감 목록에서 가장 가까운 것으로 입힌다.
4. 반영한 것 · 바꾼 것 · 뺀 것과 까닭을 돌려준다. 좌표·치수·설치 판정은 늘 규칙 엔진 결과다.
"""
from __future__ import annotations

import copy

from recommender import style_ref
from recommender.cabinet import palette

from . import ai_reference

OVEN_CATS = ("oven",)


class ReferenceMixin:
    def references(self) -> dict:
        """기본 제공 레퍼런스 목록. 대표(featured)가 맨 앞, 그다음 이미지 있는 것, 없는 것 (각각 id 순). 웹 갤러리는 이 순서 그대로."""
        refs = sorted(style_ref.builtin(), key=lambda r: (r.featured is None, r.featured or 0, not r.analyzed_by.get("image"), r.referenceId))
        return {"references": [{**style_ref.describe(r), "layout": r.layoutPreferences.primary,
                                "layout_ko": style_ref.LAYOUT_KO.get(r.layoutPreferences.primary, "모름"),
                                "colors": r.colorPalette, "source": r.analyzed_by.get("source"),
                                "photo_checked": bool(r.analyzed_by.get("photo_checked"))} for r in refs],
                "analyzer": ai_reference.status()}

    def _ref(self, ref_id: str | None, analysis: dict | None) -> style_ref.ReferenceAnalysis:
        if analysis is not None:
            try:
                return style_ref.validate(analysis)
            except Exception as e:
                raise self._invalid(f"레퍼런스 분석 결과가 형식에 맞지 않아요: {str(e)[:200]}") from None
        r = next((x for x in style_ref.builtin() if x.referenceId == ref_id), None)
        if r is None:
            raise self._invalid(f"없는 레퍼런스: {ref_id}")
        return r

    def _category_of(self):
        """가전 sku → 카탈로그 분류 (프리셋 리포트가 가전을 셀 때). 없는 sku(장 등)는 None."""
        cats = {p.sku: p.category for p in self.catalog.products}
        return cats.get

    def _ref_oven(self) -> dict | None:
        """오븐: 카탈로그에 있는 빌트인 오븐만 (지어낸 모델 없음). 없으면 None."""
        ps = sorted((p for p in self.catalog.products if p.category in OVEN_CATS and p.install_type == "built_in" and p.on_sale
                     and p.product_dims_mm.w and p.product_dims_mm.h and p.product_dims_mm.d), key=lambda p: p.sku)
        return {"sku": ps[0].sku, "recommended": True} if ps else None

    def assembly_reference(self, pid: str, ref_id: str | None = None, analysis: dict | None = None, commit: bool = False,
                           zone_id=None,conditions_revision=None, *, skus=None,scope="kitchen",wall_id=None,
                           wall_range_mm=None,clear=None,reference_revision=None,**planning_options) -> dict:
        ref = self._ref(ref_id, analysis)
        current_ref_revision = style_ref.fingerprint(ref)
        if reference_revision and reference_revision != current_ref_revision:
            return {"ok":False,"issues":[{"code":"reference_stale","level":"no","label":"사진 분석·가구 구성이 바뀌었어요. 미리보기를 다시 생성해 주세요"}]}
        from recommender.kitchen_composition import from_reference
        composition = from_reference(ref)
        room, p0 = self.get_room(pid), self.get_project(pid)
        zones=[z for z in self.list_zones(pid) if z.get("purpose")=="kitchen"]
        if scope=="kitchen" and not zone_id and len(zones)>1:
            return {"ok":False,"requires_zone_selection":True,"issues":["설계할 주방 영역 한 개를 먼저 선택해 주세요"]}
        selected=self._selected_kitchen_zone(p0,zone_id) if scope=="kitchen" else None
        zone_id=selected["zone_id"] if selected else None
        if skus is not None:
            return self._reference_selected(pid,ref,list(skus),commit,scope,wall_id,zone_id,wall_range_mm,clear,conditions_revision,analysis,**planning_options)
        apps = self._asm_default_apps()
        oven = self._ref_oven() if not ref.analyzed_by.get("image") and ({"oven", "microwave"} & set(ref.tallUnitPreferences.contents)) else None
        if oven:
            apps["oven"] = oven
        revision=self._planning_revision(room,p0,zone_id,[s for _,s in self._app_skus(apps)])
        if conditions_revision and conditions_revision!=revision:
            return {"ok":False,"issues":[{"code":"planning_stale","level":"no","label":"영역·가구·설비 조건이 바뀌었어요. 레퍼런스 미리보기를 다시 생성해 주세요"}]}
        cands, why, specs = self._all_candidates(room, p0, apps,zone_id=zone_id,composition=composition)
        valid = [c for c in cands if not c["blocking"]]
        oven_dropped = False
        if oven and not valid:  # 오븐장까지 넣으면 어디에도 안 들어가는 집: 오븐장을 빼고 다시 (까닭을 적는다)
            apps.pop("oven", None)
            oven, oven_dropped = None, True
            cands, why, specs = self._all_candidates(room, p0, apps,zone_id=zone_id,composition=composition)
            valid = [c for c in cands if not c["blocking"]]
        chosen, fit = style_ref.match(ref, valid)
        summary = self._cands_out(cands, why, specs, apps, [])
        if chosen is None:
            return {"ok": False, "reference": ref.model_dump(), "issues": ["이 집에서는 자동으로 만들 수 있는 조합이 없어 레퍼런스를 적용하지 못했어요"],
                    "excluded": summary["excluded"], "preset": style_ref.preset_report(ref, [], self._category_of())}
        pal = palette()
        fin = style_ref.finishes_for(ref, pal)
        walls = {w["wall_id"] for w in chosen["spec"]["walls"]}
        ceil = self._wall_info(room, next(iter(walls)), p0).get("ceiling") or {}
        home = {"excluded": summary["excluded"], "windows": any(o.type == "window" and o.wall_id in walls for o in room.openings),
                "ceiling_ok": bool(ceil.get("ok")), "oven": bool(oven), "oven_dropped": oven_dropped,
                "finish": {k: v for k, v in fin.items() if k != "body"}}
        report = style_ref.explain(ref, chosen, home)
        spec = copy.deepcopy(chosen["spec"])
        spec.update(reference_id=ref.referenceId,reference_revision=current_ref_revision)
        if analysis is not None:
            spec["reference"] = ref.model_dump()
        res, q = self._try_spec(room, p0, spec, apps)
        if not res["ok"] or res["blocking"]:
            return {"ok": False, "reference": ref.model_dump(), "issues": [x.get("label", x) if isinstance(x, dict) else x for x in (res.get("issues") or res.get("blocking") or [])]}
        if fin and not res.get("reference_result"):
            self._asm_set_finish(q, {k: v["id"] for k, v in fin.items()})
        report = self._reference_report(q,report)
        self._rejudge_all(room,q)
        install=self._kitchen_install_review(room,q,spec,placements=self._candidate_placements(q,spec))
        if install["status"]=="blocked":
            return {"ok":False,"issues":install["blocked_reasons"]}
        asm = q["scene_state"]["kitchen_assembly"]
        asm["reference"] = {"id": ref.referenceId, "title": ref.title, "fit": fit, "report": report,
                            "source": ref.analyzed_by.get("source"), "photo_checked": bool(ref.analyzed_by.get("photo_checked"))}
        out = {"ok": True, "reference": {"id": ref.referenceId, "title": ref.title}, "layout": chosen["layout"],
               "layout_ko": style_ref.LAYOUT_KO[chosen["layout"]], "fit": fit, "report": report, "spec": spec, "apps": apps,
               "finish": {k: v["id"] for k, v in fin.items()}, "score": chosen["score"],"assessment":chosen.get("assessment"),
               "conditions_revision":revision,"reference_revision":current_ref_revision,"zone_id":zone_id,
               "reference_result":copy.deepcopy(res.get("reference_result") or report),
               "preset":copy.deepcopy(report.get("preset")),"palette_id":asm.get("palette_id")}
        if not commit:
            return {**out, "preview": True, "scene_state": q["scene_state"]}
        self._renumber(q)
        self._asm_remember(p0, q)
        p0["scene_state"] = q["scene_state"]
        self._save_project(p0)
        res2 = self._rebuild(pid)
        res2["assembly_result"] = out
        return res2

    @staticmethod
    def _reference_report(project, fallback=None):
        """미리 생성한 부재의 실제 보고를 우선하고 사진 관찰을 구현했다고 주장하지 않는다."""
        actual = (project.get("scene_state",{}).get("reference_design") or {}).get("report")
        # 인테리어는 assembly에 종속되어 저장된다.
        actual = (project.get("scene_state",{}).get("kitchen_assembly",{}).get("reference_design") or {}).get("report") or actual
        return copy.deepcopy(actual if actual is not None else fallback or {"applied":[],"changed":[],"excluded":[],"unknown":[]})

    def _reference_selected(self,pid,ref,skus,commit,scope,wall_id,zone_id,wall_range_mm,clear,conditions_revision,analysis=None,**planning_options):
        """명시한 선택은 일반 배치 생성·미리보기·적용 경로로 그대로 보낸다."""
        room,project = self.get_room(pid),self.get_project(pid)
        revision = self._planning_revision(room,project,zone_id,skus,scope=scope)
        if conditions_revision and conditions_revision != revision:
            return {"ok":False,"issues":[{"code":"planning_stale","level":"no","label":"영역·가구·설비 조건이 바뀌었어요. 미리보기를 다시 생성해 주세요"}]}
        if not skus:
            return {"ok":False,"not_placed":[],"issues":["배치할 가전을 먼저 선택해 주세요"]}
        if scope=="kitchen" and not zone_id and not wall_id:
            return {"ok":False,"requires_zone_selection":True,"issues":["설계할 주방 영역 한 개를 먼저 선택해 주세요"]}
        if ref.detailPreferences.end_panel=="waterfall" and planning_options.get("island_shapes") is None:
            planning_options["island_shapes"]=["waterfall"]  # 사진의 석재 측판 → 기존 워터폴 섬 모양 (고객이 고른 모양이 있으면 그것)
        plans = self.assembly_plans(pid,scope,wall_id,skus,clear=clear,zone_id=zone_id,wall_range_mm=wall_range_mm,
                                    reference_id=ref.referenceId,reference_analysis=analysis,**planning_options)
        chosen,fit = style_ref.match(ref,plans["candidates"])
        if plans.get("not_placed") or not chosen:
            return {"ok":False,"reference":style_ref.describe(ref),"not_placed":plans.get("not_placed",[]),
                    "issues":[plans.get("note") or "선택한 가전과 설치 조건을 모두 유지하는 배치가 없어요"],
                    "excluded":plans.get("excluded",[]),"preset":style_ref.preset_report(ref,[],self._category_of())}
        result = self.assembly_apply_candidate(pid,chosen["spec"],chosen["apps"],commit=commit)
        if not result.get("ok",True):
            return result
        report = copy.deepcopy(chosen.get("reference_result") or self._reference_report({"scene_state":result.get("scene_state",{})}))
        out = {"ok":True,"reference":style_ref.describe(ref),"layout":chosen["layout"],"layout_ko":chosen["layout_ko"],
               "fit":fit,"report":report,"reference_result":report,"spec":chosen["spec"],"apps":chosen["apps"],
               "score":chosen["score"],"assessment":chosen.get("assessment"),"zone_id":zone_id,
               "conditions_revision":revision,"reference_revision":style_ref.fingerprint(ref),
               "furniture":chosen.get("furniture",[]),"composition":chosen.get("composition",[]),
               "preset":copy.deepcopy(report.get("preset"))}
        if commit:
            result["assembly_result"] = {**result.get("assembly_result",{}),**out}
            return result
        return {**result,**out,"preview":True}

    def analyze_reference(self, data: bytes, mime: str, ref_id: str) -> dict:
        """사진 한 장 → 검증된 분석 JSON (저장하지 않는다. 적용은 assembly_reference(analysis=...))."""
        try:
            r = ai_reference.analyze(data, mime, ref_id)
        except ai_reference.RefAIUnavailable as e:
            raise self._invalid(str(e)) from None
        except ai_reference.RefAIFailed as e:
            raise self._invalid(str(e)) from None
        return {"analysis": r.model_dump()}
