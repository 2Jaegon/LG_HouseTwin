"""범위 → 벽 → 가전 여러 개 → 배치안 (벽면 맞춤가구 패널의 시작 흐름, docs/builtin-layout/PROGRESS.md 2026-12-03).

- 주방 전체(kitchen): 고른 벽을 꼭 쓰고, 같은 주방의 다른 벽도 쓴다. 같은 주방 = 그린 '주방' 영역에 닿은 벽,
  없으면 고른 벽과 코너로 이어지거나 마주 보는 벽. 레이아웃 후보는 service_layouts(_layout_specs)를 그대로 쓴다.
- 벽 한 면(wall): 고른 벽에만. 싱크대는 넣지 않는다. 다른 벽의 세트·물건은 건드리지 않는다.
- 고른 가전은 모든 배치안에 다 넣는다. 안 들어가면 그 모델과 까닭을 적고, 일부만 넣은 안은 partial로 따로 준다.
- 이전 설계안을 통째로 지우지 않는다: 배치안이 쓰는 벽의 세트만 바뀐다. 고른 벽이 아닌 벽의 기존 세트를 바꾸면 replaces에 적고,
  그 벽을 안 쓰는 안도 같이 보여 준다.
- LLM·하우니를 부르지 않는다. 저장하지 않는다 (적용은 assembly_apply_candidate).
"""
from __future__ import annotations

import contextvars
import copy
import hashlib
import itertools
import json
import math
from functools import lru_cache

from recommender.areas import kind_of
from recommender.layout_score import pick, score
from recommender.runs import TIERS
from recommender.kitchen_composition import COMPOSITION_PROFILES

from .kitchen_dining import reservation_cache
from .kitchen_check import kitchen_check
from .service_groups import OBJECT_KO
from .service_layouts import LAYOUT_KO
from .service_runs import plan_wall_cache
from .config import ROOT


@lru_cache(maxsize=1)
def _appliance_model_inventory():
    directory = ROOT / "apps/web/models/products"
    try:
        models = json.loads((directory / "index.json").read_text(encoding="utf-8"))["models"]
    except (OSError, ValueError, KeyError):
        return frozenset(), frozenset()
    bodies = {sku for sku, model in models.items() if model.get("file") and (directory / model["file"]).is_file()}
    interactive = {sku for sku in bodies if models[sku].get("layout") == "handoff" and models[sku].get("rig")
                   and (directory / models[sku]["rig"]).is_file()}
    return frozenset(bodies), frozenset(interactive)

# 미리보기 만들기 한 요청 안에서 읽은 영역 (pid → list_zones). 배치안을 백 번 넘게 따져 볼 때마다 DB를 다시 읽지 않게
_ZONES_MEMO: contextvars.ContextVar[dict | None] = contextvars.ContextVar("plan_zones_memo", default=None)

REVISION_SKIP = frozenset({"hauni_kitchen", "hauni_design"})  # 하우니 대화 상태는 배치 조건이 아니다

SLOT_OF_CAT = {"refrigerator": "fridges", "kimchi_refrigerator": "fridges", "freezer": "fridges",
               "dishwasher": "dishwasher", "cooktop": "cooktop"}
SLOT_KO = {"fridges": "냉장고", "dishwasher": "식기세척기", "cooktop": "인덕션"}
MAX_FRIDGES = 12
MAX_PLAN_ATTEMPTS = 128  # 전체안 우선, 남는 범위에서 부분안. 선택 조합 탐색이 끝없이 늘지 않게 한다.
APPLIANCE_FIRST_BUDGET = 32
MAX_SPLIT_SPECS, MAX_DW_FLIPS = 8, 4  # 가전 순서 변형 후보 (보관 구역 분리, 식세기 좌우)
ZONE_TOUCH_M = 0.02  # 실제 벽 면과 영역의 계산 오차. 열린 경계를 벽으로 확장하지 않는다


def _seg_dist(p, a, b) -> float:
    ax, ay = b[0] - a[0], b[1] - a[1]
    L2 = ax * ax + ay * ay or 1e-12
    t = max(0.0, min(1.0, ((p[0] - a[0]) * ax + (p[1] - a[1]) * ay) / L2))
    return math.dist(p, (a[0] + ax * t, a[1] + ay * t))


def _in_poly(p, poly) -> bool:
    inside = False
    for i in range(len(poly)):
        a, b = poly[i], poly[(i + 1) % len(poly)]
        if (a[1] > p[1]) != (b[1] > p[1]) and p[0] < (b[0] - a[0]) * (p[1] - a[1]) / (b[1] - a[1]) + a[0]:
            inside = not inside
    return inside


def _touches(wall, poly) -> bool:
    """벽 선분 위 점 중 하나라도 영역 안이거나 테두리 가까이면 닿은 벽."""
    for k in range(1, 20):
        t = k / 20
        p = (wall.start[0] + (wall.end[0] - wall.start[0]) * t, wall.start[1] + (wall.end[1] - wall.start[1]) * t)
        if _in_poly(p, poly) or min(_seg_dist(p, poly[i], poly[(i + 1) % len(poly)]) for i in range(len(poly))) <= ZONE_TOUCH_M:
            return True
    return False


def _galley_has_storage_wall(spec: dict) -> bool:
    """한 벽은 냉장고·키큰장 전용이고, 맞은편은 세척·조리에 함께 쓰는 11자형."""
    if spec.get("layout") != "galley" or spec.get("appliance_first"):
        return False
    roles = [set(w["roles"]) for w in spec["walls"]]
    return {"tall"} in roles and any({"sink", "cooktop"} <= wall for wall in roles)


class PlanMixin:
    def _selected_kitchen_zone(self, p, zone_id=None):
        from .service import Invalid
        memo, key = _ZONES_MEMO.get(), p["project_id"]
        if memo is None:
            listed = self.list_zones(key)
        else:
            if key not in memo:
                memo[key] = self.list_zones(key)
            listed = copy.deepcopy(memo[key])
        zones = [z for z in listed if z.get("purpose") == "kitchen"]
        if zone_id:
            selected = next((z for z in zones if z["zone_id"] == zone_id), None)
            if selected is None:
                raise Invalid("선택한 주방 영역이 없어요. 영역을 다시 선택해 주세요")
            return selected
        if len(zones) > 1:
            raise Invalid("여러 주방 영역 중 한 영역을 선택해 주세요")
        return zones[0] if zones else None

    def _appliance_zone(self, room, p, zone_id):
        from .kitchen_area import check_zone
        from .service import Invalid
        zone = next((z for z in self.list_zones(p["project_id"]) if z["zone_id"] == zone_id), None)
        if not zone or check_zone(room, zone.get("polygon_m") or []):
            raise Invalid("가전을 배치할 영역을 다시 선택해 주세요")
        return zone

    def _planning_revision(self, room, p, zone_id, skus, scope="kitchen"):
        selected = self._selected_kitchen_zone(p, zone_id) if scope=="kitchen" else None
        if scope == "space":
            selected = self._appliance_zone(room, p, zone_id)
        products = []
        for sku in sorted(skus):
            try:
                products.append(self.catalog.get(sku).model_dump(mode="json"))
            except (KeyError, ValueError):
                products.append(sku)
        # 하우니 대화 상태(고른 모델·비교안)는 집 조건이 아니다: 비교안을 저장해도 방금 만든 배치안이 낡았다고 하지 않게 뺀다
        scene = {k: v for k, v in (p.get("scene_state") or {}).items() if k not in REVISION_SKIP}
        data = [room.model_dump(mode="json"), selected, scene, p.get("home"), products]
        def canonical(value):
            if isinstance(value,dict):
                return {k:canonical(v) for k,v in value.items() if v is not None and v!={} and v!=[]}
            if isinstance(value,list):
                return [canonical(v) for v in value]
            return value
        return hashlib.sha256(json.dumps(canonical(data), sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()

    def _planning_wall_options(self, room, p, selected=None):
        from recommender.runs import frame, to_s
        from .kitchen_area import wall_spans
        out = []
        for wid in self._walls_geo(room,p):
            fr = frame(self._wall_info(room,wid,p))
            length = round(fr["L"]*1000,1)
            ranges = wall_spans(fr,to_s,[selected["polygon_m"]],length,ZONE_TOUCH_M) if selected else [[0.,length]]
            if ranges:
                out.append({"wall_id":wid,"length_mm":length,"ranges_mm":ranges})
        return out

    def kitchen_planning_context(self, pid):
        p, room = self.get_project(pid), self.get_room(pid)
        return {**copy.deepcopy(p["scene_state"].get("kitchen",{}).get("planning_site") or {}),
                "wall_options":self._planning_wall_options(room,p)}

    def _installation_doc(self, product):
        from recommender.cooktop_install import documented_built_in_conditions
        from recommender.door_clearance import door_front_requirement
        if product.category == "cooktop" and product.install_type == "built_in":
            return "공식 타공·하부 설치 치수 확인" if documented_built_in_conditions(product.sku) else None
        requirement = door_front_requirement(product, self.cab_rules.get(product.sku))
        return "공식 문 열림 공간 자료 확인" if requirement["confirmed"] else None

    def _modeled_installation(self, product):
        bodies, interactive = _appliance_model_inventory()
        if product.sku not in bodies or not product.on_sale or not all(
                getattr(product.product_dims_mm, axis) for axis in "whd"):
            return None
        if product.category == "cooktop":
            return self._installation_doc(product)
        if product.sku not in interactive:
            return None
        if product.category == "dishwasher":
            return "3D 문 열림 · 공식 설치 치수 확인" if self._installation_doc(product) else None
        if product.category == "refrigerator" and product.install_type == "built_in_look":
            from recommender.bay import is_bay_rule

            rule = self.cab_rules.get(product.sku)
            if (is_bay_rule(rule) and rule.get("mode") == "solo"
                    and rule.get("source_url", "").startswith("https://www.lge.co.kr/")
                    and all((rule.get("inner", {}).get(axis) or {}).get("src") == "guide"
                            and (rule["inner"][axis].get("propose") or 0) > 0 for axis in "whd")):
                return "3D 문 열림 · LG 공식 단독 설치 장 도면 확인"
        gap, space, size = product.clearance_mm, product.required_space_mm, product.product_dims_mm
        envelope = lambda axis: getattr(space, axis) is not None and getattr(size, axis) is not None and getattr(space, axis) > getattr(size, axis)
        lateral = (gap.lateral("left") is not None and gap.lateral("right") is not None) or gap.side_total is not None
        if (lateral or envelope("w")) and (gap.top is not None or envelope("h")) and (gap.back is not None or envelope("d")):
            return "3D 문 열림 · 등록된 설치 이격 확인"
        return None

    def _ranked_rows(self,context,walls,needs,prefer_install_docs=False,*,modeled_only=False,preferred_skus=()):
        """요청 품목 순서 → 품목 안 적합도 순 (core/appliance_rank.py). 행은 그룹 순서대로 펼친다."""
        from .appliance_rank import rank_appliances
        products = [p for p in self.catalog.products if not p.withdrawn and (needs is not None or p.on_sale and not p.demo_only)]
        out=rank_appliances(products,context,walls,needs,installation_doc=self._installation_doc if prefer_install_docs else None,
                            eligibility=self._modeled_installation if modeled_only else None, preferred_skus=preferred_skus,
                            premium_when_unbudgeted=modeled_only)
        label="인원수 기반 추천" if context["household"].get("minimum_people") else "공간 기준 추천"
        rows=[{**out["rows"][sku],**self.catalog.product_media(sku),"label":label,"status":out["rows"][sku].get("install", "check")}
              for g in out["groups"] for sku in g["skus"]]
        return rows,{k:v for k,v in out.items() if k != "rows"}

    def assembly_recommendations(self,pid,scope="kitchen",zone_id=None,wall_id=None,wall_range_mm=None,before_area=False,space=None,needs=None,comparison_people_count=None,prefer_install_docs=False,modeled_only=False):
        from .service import Invalid
        from .kitchen_context import planning_context,recommend_space_appliances
        p,room=self.get_project(pid),self.get_room(pid)
        if needs is not None or modeled_only:
            # Product exploration is independent of automatic layout support and
            # the currently visible room. Only explicit dimensions constrain it.
            # The chosen region supplies context without inventing a house area.
            from .catalog_query import category_metadata
            selected = self._zone_model(pid,zone_id).model_dump(mode="json") if zone_id else None
            context = planning_context(room,p,selected)
            if comparison_people_count is not None:
                if type(comparison_people_count) is not int or not 1 <= comparison_people_count <= 12:
                    raise Invalid("비교할 가구원 수는 1~12명으로 입력해 주세요")
                context["household"].update(people_count=comparison_people_count, minimum_people=comparison_people_count,
                    label=f"{comparison_people_count}인 비교", confirmed_count=False, source="hypothetical")
            scene = p["scene_state"]
            hidden = set(scene.get("hidden_objects") or [])
            placed = {x["sku"] for x in scene["placements"] if not x.get("cab") and x["placement_id"] not in hidden}
            walls = self._planning_wall_options(room, p, selected) if modeled_only and selected and scope == "kitchen" else []
            rows, extra = self._ranked_rows(context,walls,needs,prefer_install_docs,modeled_only=modeled_only,
                                           preferred_skus=placed if modeled_only else ())
            data = {"stage":"catalog_conversation","context":context,"needs":needs,
                    "products":[self.catalog.get(row["sku"]).model_dump(mode="json") for row in rows]}
            revision = hashlib.sha256(json.dumps(data,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
            return {"planning_context":context,"recommendations":rows,"revision":revision,
                    "category_metadata":category_metadata(self.catalog.search()),**extra}
        if scope == "space":
            from .kitchen_area import check_zone
            from .service_home import COMPARISON_SPACES
            if before_area or not zone_id or wall_id is not None or wall_range_mm is not None:
                raise Invalid("비교할 공간의 영역 한 곳을 선택해 주세요")
            selected = self._zone_model(pid,zone_id).model_dump(mode="json")
            selected["purpose"] = kind_of(selected["purpose"])  # 방·세탁실 영역도 침실·다용도실로 비교한다
            if selected["purpose"] not in COMPARISON_SPACES or space is not None and space != selected["purpose"]:
                raise Invalid("선택한 공간과 영역의 용도가 달라요")
            why = check_zone(room,selected["polygon_m"])
            if why:
                raise Invalid(why)
            if selected["purpose"] == "kitchen":
                return self.assembly_recommendations(pid,scope="kitchen",zone_id=zone_id)
            context = planning_context(room,p,selected)
            rows = [r for r in recommend_space_appliances(self.catalog.products,context) if r["rank"] <= 6]
            data = {"stage":"selected_space","context":context,
                    "products":[self.catalog.get(row["sku"]).model_dump(mode="json") for row in rows]}
            revision = hashlib.sha256(json.dumps(data,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
            return {"planning_context":context,"recommendations":rows,"revision":revision}
        if before_area:
            if scope!="kitchen" or zone_id is not None or wall_id is not None or wall_range_mm is not None:
                raise Invalid("가전 먼저 고르기에서는 주방 영역·벽·벽 구간을 함께 지정할 수 없어요")
            context=planning_context(room,p,None)
            note="주방 영역을 고른 뒤 실제 면적·벽·설치 공간 확인이 필요해요"
            context["kitchen"].update(source="unselected",confirmed=False,note=note)
            context["warnings"].append(note)
            # 미선택 주방에는 실제 벽을 골라 적용하거나 설치 가능 폭을 가정하지 않는다.
            rows,extra=self._ranked_rows(context,[],needs)
            for row in rows:
                row["reasons"].append(note)
                if not context["household"]["minimum_people"]:
                    row["label"]="모델 비교"
            # 모델 비교 지문은 후속 배치안의 영역·설치 조건 지문과 구분한다.
            data={"stage":"before_area","context":context,
                  "products":[self.catalog.get(row["sku"]).model_dump(mode="json") for row in rows]}
            revision=hashlib.sha256(json.dumps(data,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
            return {"planning_context":context,"recommendations":rows,"revision":revision,**extra}
        selected=self._selected_kitchen_zone(p,zone_id) if scope=="kitchen" else None
        context=planning_context(room,p,selected)
        walls=self._planning_wall_options(room,p,selected)
        if scope=="wall":
            if not wall_id:
                raise Invalid("사용할 벽을 선택해 주세요")
            wid=self._wall_info(room,wall_id,p)["wall_id"]
            walls=[w for w in walls if w["wall_id"]==wid]
            if wall_range_mm is not None:
                if not walls or not all(math.isfinite(x) for x in wall_range_mm) or not 0<=wall_range_mm[0]<wall_range_mm[1]<=walls[0]["length_mm"]+.1:
                    raise Invalid("사용할 벽 구간을 실제 벽 길이 안에서 선택해 주세요")
                walls=[{**walls[0],"ranges_mm":[wall_range_mm]}]
        rows,extra=self._ranked_rows(context,walls,needs) if walls else ([],{"groups":[],"budget_question":None})
        return {"planning_context":context,"recommendations":rows,**extra,
                "revision":self._planning_revision(room,p,zone_id,[x["sku"] for x in rows],scope=scope)}

    def update_kitchen_planning_context(self, pid, data):
        p = self.get_project(pid)
        site = p["scene_state"].setdefault("kitchen",{}).setdefault("planning_site",{})
        for key,value in data.items():
            if key == "site_checks":
                site.setdefault(key,{}).update(copy.deepcopy(value))
            else:
                site[key]=copy.deepcopy(value)
        self._save_project(p)
        return self.kitchen_planning_context(pid)

    def _candidate_placements(self,q,spec):
        extras = [x for x in q["scene_state"]["placements"] if x.get("planned_extra")
                  and x["placement_id"].startswith("new_extra_")]
        if spec.get("appliance_only"):
            return extras
        walls={w["wall_id"] for w in spec["walls"]}
        asm = q["scene_state"].get("kitchen_assembly") or {}
        if self._keep_existing_runs(spec):
            run_ids = {r["run_id"] for r in asm.get("runs", []) if r["wall_id"] in walls and
                       (r.get("fill_spec") or {}).get("zone_id") == spec["zone_id"]}
        else:
            run_ids={r["run_id"] for r in self._runs(q) if r["wall_id"] in walls}
        island=asm.get("island") or {}
        ids=set(island.get("placement_ids") or [island.get("placement_id")]) if spec.get("island") or spec.get("peninsula") else set()
        ids.discard(None)
        ids.update(x["placement_id"] for x in q["scene_state"]["placements"] if ((x.get("cab") or {}).get("run") or {}).get("id") in run_ids)
        ids.update(x["placement_id"] for x in extras)
        return [x for x in q["scene_state"]["placements"] if x["placement_id"] in ids or x.get("in_cab") in ids]

    @staticmethod
    def _keep_existing_runs(spec):
        return (spec.get("scope") == "kitchen" and bool(spec.get("zone_id"))
                and (spec.get("reuse_ids") is not None or spec.get("appliance_first") or spec.get("furniture_review")))

    def _planned_appliance_clearance(self, room, p, placements):
        """실제 벽과 3D 외곽의 충돌, 장 부재·이웃 제품과의 설치 이격."""
        from recommender.collide import span
        from recommender.door_clearance import wall_solid_obstacles
        from recommender.pose import EPS, WALL_LIKE, Pose, overlaps
        from .kitchen_area import foot

        axes = {"left": "왼쪽", "right": "오른쪽", "side_any": "한쪽", "back": "뒤", "top": "위"}
        scene = p["scene_state"]
        walls = [(wall["poly"], wall["y0"], wall["y1"])
                 for wall in wall_solid_obstacles(room, scene.get("hidden_walls") or (), scene.get("hidden_openings") or ())
                 if wall.get("poly")]
        hidden = set(scene.get("hidden_objects") or ())
        walls.extend((foot(x), *span(x, outer=True)) for x in scene["placements"]
                     if x.get("sku") in WALL_LIKE and x["placement_id"] not in hidden)
        issues = []
        for app in placements:
            if app.get("cab") or not self._cat(app["sku"]):
                continue
            footprint = foot(app)
            bottom, top = span(app, outer=True)
            if any(y1 > bottom + EPS and y0 < top - EPS and overlaps(footprint, poly) for poly, y0, y1 in walls):
                issues.append({"code": "hits_wall", "level": "no", "status": "blocked", "sku": app["sku"],
                               "placement_id": app["placement_id"], "ref": app["placement_id"],
                               "label": f"{self._label(app)} · 3D 외곽이 벽과 겹쳐요"})
                continue
            prod = self.catalog.get(app["sku"])
            pose = Pose(tuple(app["center_xz"]), app["yaw_rad"])
            # 문과 통로는 각 가전의 배치 판정과 장 설치 검사에서 본다.
            gaps = self._gaps(room, p, prod, pose, app["placement_id"], app.get("base_m") or 0, include_front=False)
            for axis, gap in gaps.items():
                if gap["ok"] is not False:
                    continue
                missing_mm = round(gap["need_mm"] - gap["mm"], 1)
                issues.append({"code": "appliance_clearance", "level": "no", "status": "blocked",
                               "sku": prod.sku, "placement_id": app["placement_id"], "direction": axis,
                               "ref": gap["ref"], "obstacle_id": gap["ref"], "obstacle_kind": gap["kind"],
                               "have_mm": gap["mm"], "need_mm": gap["need_mm"], "short_mm": missing_mm,
                               "label": f"{self._label(app)} · {axes[axis]} 설치 여유 {missing_mm:g} mm 부족"})
        return issues


    def _planned_appliance_motion(self, room, p, placements, *, moved_objects=()):
        from recommender.appliance_motion import models, motion_applicable, motion_checks, scene_obstacles
        from recommender.appliance_operation import operation_checks
        from .decor import is_flat
        from .kitchen_area import room_outlines

        state = p["scene_state"]
        geometry = models()
        scene = {x["placement_id"]: x for x in state["placements"]}
        chosen = {x["placement_id"] for x in placements}
        hidden = set(state.get("hidden_objects") or ())
        subjects = []
        for app in scene.values():
            ident = app["placement_id"]
            if ident in hidden or app.get("cab"):
                continue
            model = geometry.get(app["sku"])
            if ident not in chosen and not model:
                continue
            prod = self._prod(app["sku"])
            if prod and motion_applicable(prod, model):
                subjects.append((app, prod, model))
        if not subjects:
            return []

        changed = chosen.union(moved_objects)
        changed.update(run["id"] for x in placements if (run := (x.get("cab") or {}).get("run")))
        obstacles = scene_obstacles(room, state, self._thing_label, self._cat, hidden=hidden,
                                    flat={x["sku"] for x in scene.values() if is_flat(x["sku"])},
                                    owned=self._owned_obstacles(p))
        floors = room_outlines(room)
        checks = []
        for app, prod, model in subjects:
            selected = app["placement_id"] in chosen
            against = None if selected else changed
            rows = motion_checks(app, prod, obstacles, model, against=against)
            hits = [r for r in rows if r["status"] == "blocked" and r.get("part_id")]
            mount_hits = {r["part_id"] for r in hits if app.get("in_cab") == r.get("obstacle_id")}
            external_hits = {r["part_id"] for r in hits if r.get("obstacle_id") != app.get("in_cab")}
            rows += operation_checks(app, model, obstacles, floors, self.fit_cfg.passage_mm, against=against,
                                     blocked_parts=external_hits, mount_interference=mount_hits)
            for check in rows:
                if selected and check["status"] == "check" and check["code"] in {
                    "appliance_motion_unconfirmed", "appliance_operation_unconfirmed",
                }:
                    check["exclude_from_candidate"] = True
            checks.extend(rows)
        return checks

    @staticmethod
    def _appliance_operation_exclusions(checks):
        return [c for c in checks if c["status"] == "blocked" or c.get("exclude_from_candidate")]

    def _candidate_assessment(self,room,q,spec,res,*,placements=None):
        from collections import Counter
        from .kitchen_design import movement_review,rank_key
        from .plan_eligibility import required_cabinet
        from recommender.assembly import ROLE_OF_KIND
        owned=self._candidate_placements(q,spec) if placements is None else placements
        installation=self._kitchen_install_review(room,q,spec,placements=owned)
        installation["checks"] += [{"code":i["code"],"label":i["label"],"status":"check"} for r in res["reports"] for i in r["issues"] if i["level"]=="check"]
        installation["checks"] += [{"code":"cabinet_fit","label":f["label"],"reason":f["summary"],"status":"check"}
                                  for r in res["reports"] for f in r["fit"] if f["verdict"] in ("unknown","conditional")]
        installation["checks"] += [{**copy.deepcopy(x["model_review"]),"code":"model_review","status":"check",
                                    "sku":x["sku"],"placement_id":x["placement_id"]}
                                  for x in owned if (x.get("model_review") or {}).get("state")=="check"]
        appliances = [x for x in owned if not x.get("cab") and
                      (x.get("planned_extra") or self._cat(x["sku"]) in SLOT_OF_CAT
                       or (x.get("in_cab") and self._built_in_oven(x)))]
        actual = Counter(x["sku"] for x in appliances)
        blocked=list(res["blocking"])
        operation = self._planned_appliance_motion(room, q, owned,
                                                   moved_objects=[m["object_id"] for m in spec.get("furniture_moves") or ()])
        installation["checks"].extend(operation)
        blocked.extend(c["label"] for c in self._appliance_operation_exclusions(operation))
        if spec.get("scope") == "kitchen":
            clearance = self._planned_appliance_clearance(room, q, appliances)
            installation["checks"].extend(clearance)
            blocked.extend(i["label"] for i in clearance)
        scene_by_id = {x["placement_id"]: x for x in q["scene_state"]["placements"]}
        for x in appliances:
            kind = required_cabinet(self._prod(x["sku"]))
            if self._undersink(x["sku"]):
                kind = "sink"
                host_id = (x.get("installation_surface") or {}).get("id")
            else:
                host_id = x.get("in_cab")
            if kind and (scene_by_id.get(host_id, {}).get("cab") or {}).get("kind") != kind:
                blocked.append(f"{self._label(x)} · 제품에 맞는 전용 장에 설치해야 해요")
        if "requested_skus" in spec and actual != Counter(spec["requested_skus"]):
            blocked.append("선택한 가전 모델과 수량을 모두 배치하지 못했어요")
        blocked += [self._label(x)+": 가구 본체·문 열림·설치 공간이 겹쳐요" for x in owned if self.space_verdict(x)=="no_fit"]
        installation["blocked_reasons"]=list(dict.fromkeys(installation["blocked_reasons"]+blocked))
        if installation["blocked_reasons"]:
            installation["status"]="blocked"
        elif any(c["status"]=="check" for c in installation["checks"]):
            installation["status"]="check"
        module_roles={c.get("placement_id"):c.get("type") for r in (q["scene_state"].get("kitchen_assembly") or {}).get("runs",[]) for c in r.get("cabinets",[])}
        points={}
        prep_options=[]
        door_spaces=[]
        from recommender.door_clearance import door_front_requirement
        for x in owned:
            if not x.get("cab") and self._cat(x.get("sku"))=="dishwasher":
                requirement=door_front_requirement(self.catalog.get(x["sku"]),self.cab_rules.get(x["sku"]))
                door_spaces.append({"placement":x,"projection_m":requirement["mm"]/1000 if requirement["mm"] is not None else None,
                                    "confirmed":requirement["confirmed"],"source":requirement["source"]})
                off=x["size_m"][2]/2+.45
                points["dishwasher"]=[x["center_xz"][0]+math.cos(x["yaw_rad"])*off,x["center_xz"][1]+math.sin(x["yaw_rad"])*off]
        for x in owned:
            if not x.get("cab"):
                continue
            role=x.get("planning_role") or module_roles.get(x["placement_id"]) or ROLE_OF_KIND.get(x["cab"]["kind"])
            role="fridge" if role=="tall" and x["cab"]["kind"]=="fridge" else role
            if role in ("sink","cooktop","fridge","prep"):
                off=x["size_m"][2]/2+.45
                point=[x["center_xz"][0]+math.cos(x["yaw_rad"])*off,x["center_xz"][1]+math.sin(x["yaw_rad"])*off]
                if role=="prep":
                    prep_options.append(point)
                points.setdefault(role,point)
            installation["checks"].extend(copy.deepcopy((x["cab"].get("rear_finish") or {}).get("checks") or []))
            if x["cab"].get("parts",{}).get("internal_light"):
                installation["checks"].append({"code":"display_lighting_unverified","status":"check",
                    "label":"진열장 내부 조명의 전원·발열·고정·정비 접근 확인 필요"})
        if installation["status"]!="blocked" and any(c["status"]=="check" for c in installation["checks"]):
            installation["status"]="check"
        reservation=(q["scene_state"].get("kitchen_assembly") or {}).get("dining_reservation") or {}
        fixed=self._fixed_points(room,q,spec,owned,points)
        movement=movement_review(room,q["scene_state"]["placements"],points,q["scene_state"].get("hidden_objects") or [],
                                 door_spaces=door_spaces,work_options={"prep":prep_options},
                                 extra_obstacles=reservation.get("clearance_polygons_m") or [],
                                 point_options={k:[o["point"] for o in v] for k,v in fixed.items()},
                                 required={k for k,v in fixed.items() if v[0]["source"]!="scan"})  # 스캔 싱크는 방향·크기가 부정확해 강제하지 않는다
        movement["fixed_points"]=[{"role":k,"source":o["source"],"label":o["label"]} for k,v in fixed.items()
                                  for o in v[:1] if k in movement["work_points"]]
        for k,v in fixed.items():  # 실제로 쓴 자리의 출처를 적는다 (앞쪽에 설 수 없어 옆자리를 쓴 경우 포함)
            used=next((o for o in v if movement["work_points"].get(k)==o["point"]),None)
            if used:
                next(x for x in movement["fixed_points"] if x["role"]==k).update(source=used["source"],label=used["label"])
        if "prep" not in points and "sink" in points and "cooktop" in points:
            movement["sequence_penalty"]+=1
            movement["checks"].append("싱크와 조리기기 사이 별도 손질 작업 공간 확인 필요")
        front_bad=sum("front" in i["code"] for r in res["reports"] for i in r["issues"])
        height_bad=sum("height" in i["code"] or "ceiling" in i["code"] for r in res["reports"] for i in r["issues"])
        aesthetics={"score":max(0,100-10*front_bad-10*height_bad),"front_alignment":front_bad==0,"height_alignment":height_bad==0,
                    "materials_known":all(bool((x.get("cab") or {}).get("finish")) for x in owned if x.get("cab")),"checks":[]}
        return {"installation":installation,"movement":movement,"aesthetics":aesthetics,
                "rank_key":list(rank_key(installation,movement,aesthetics)),"construction_review":installation["construction_review"]}

    def _fixed_points(self,room,q,spec,owned,points):
        """후보가 직접 놓지 않는 작업 지점: 그 자리에 두는 가전(놓여 있는 제품·우리 집 보유 가전)과 스캔한 싱크대.
        이것이 없으면 식기세척기만 고른 요청은 냉장고·싱크대 없이 동선을 비교하게 된다.
        주방 영역을 골랐으면 그 안(가전 깊이 0.6 m 여유)의 것만 본다. 돌려줌: {역할: [{point, source, label}]} (앞쪽 먼저, 못 서면 옆·뒤)"""
        from .kitchen_area import near_or_in
        from .service_home import CAT_KO
        areas=spec.get("area") or []
        mine={x["placement_id"] for x in owned}
        hidden=set(q["scene_state"].get("hidden_objects") or [])|set(spec.get("clear_objects") or [])
        out={}

        def add(role,center,yaw,depth,width,source,label):
            if role is None or role in points or (areas and not any(near_or_in(tuple(center),a,.6) for a in areas)):
                return
            spots=[(yaw,depth),(yaw+math.pi/2,width),(yaw-math.pi/2,width),(yaw+math.pi,depth)]
            out.setdefault(role,[]).extend({"point":[center[0]+math.cos(a)*(d/2+.45),center[1]+math.sin(a)*(d/2+.45)],
                                            "source":source,"label":label} for a,d in spots)

        for x in q["scene_state"]["placements"]:
            if x["placement_id"] in mine or x.get("in_cab") in mine or not x.get("size_m"):
                continue
            cat=self._cat(x.get("sku"))
            if x.get("cab"):
                role={"sink":"sink","cooktop_base":"cooktop","fridge":"fridge"}.get(x["cab"]["kind"])
                label="기존 "+{"sink":"싱크대","cooktop":"조리대","fridge":"냉장고장"}.get(role,"")
            else:
                slot=SLOT_OF_CAT.get(cat)
                role=None if x.get("in_cab") and slot!="dishwasher" else {"fridges":"fridge"}.get(slot,slot)  # 장 안 가전은 그 장이 지점
                label="그 자리에 두는 "+CAT_KO.get(cat,"가전")
            add(role,x["center_xz"],x.get("yaw_rad") or 0.,x["size_m"][2],x["size_m"][0],"placement",label)
        for o in self._home(q)["owned"]:
            slot=SLOT_OF_CAT.get(o.get("category"))
            if slot and o.get("place"):
                size=o.get("size_m") or [.6,.85,.6]
                add({"fridges":"fridge"}.get(slot,slot),o["place"]["center_xz"],o["place"]["yaw_rad"],size[2],size[0],
                    "owned","보유 "+CAT_KO.get(o["category"],"가전"))
        for o in self._kitchen_sinks(q.get("project_id"),room):
            if o.object_id not in hidden:
                o=o.posed((q["scene_state"].get("object_poses") or {}).get(o.object_id))
                add("sink",[o.position[0],o.position[2]],o.yaw_rad,o.bbox_m.d,o.bbox_m.w,"scan","스캔한 싱크대")
        return out

    # ---- 고른 가전 ----
    def _hidden_new_models(self, project, skus, reuse_ids):
        from collections import Counter

        reused = set(reuse_ids or ())
        retained = Counter(x["sku"] for x in project["scene_state"]["placements"] if x["placement_id"] in reused)
        hidden = Counter(sku for sku in skus if (p := self._prod(sku)) and p.withdrawn)
        return hidden - retained

    def _plan_apps(self, skus: list[str]) -> tuple[dict, list[dict]]:
        """가전장 전용 슬롯과 설치면을 직접 찾는 제품을 나눈다. 같은 모델도 수량을 유지한다."""
        from .plan_eligibility import plan_eligible
        apps, out = {"fridges": [], "dishwasher": None, "cooktop": None}, []
        for sku in skus:
            slot = SLOT_OF_CAT.get(self._cat(sku))
            if slot is None and self._cat(sku) and plan_eligible(sku):
                apps.setdefault("extra", []).append({"sku": sku, "recommended": False})
            elif slot is None:
                out.append({"sku": sku, "why": "빌트인 배치안에서 아직 다루지 않는 종류예요" if self._cat(sku) else "카탈로그에 없는 모델이에요"})
            elif slot == "fridges":
                if len(apps["fridges"]) < MAX_FRIDGES:
                    apps["fridges"].append({"sku": sku, "recommended": False})
                else:
                    out.append({"sku": sku, "why": f"냉장고는 한 배치안에 {MAX_FRIDGES}대까지 넣어요"})
            elif apps[slot] is None:
                apps[slot] = {"sku": sku, "recommended": False}
            else:
                out.append({"sku": sku, "why": f"{SLOT_KO[slot]}는 한 주방에 1대만 배치해요"})
        if not skus:  # 아무것도 안 골랐으면 카탈로그 기본 모델(추천 제품 표시)로
            apps = self._asm_default_apps()
        return apps, out

    @staticmethod
    def _app_skus(apps: dict) -> list[tuple[str, str]]:
        """(키, sku): fridge1·fridge2 … dishwasher, cooktop"""
        out = [(f"fridge{i + 1}", f["sku"]) for i, f in enumerate(apps.get("fridges") or []) if f and f.get("sku")]
        out.extend((k, apps[k]["sku"]) for k in ("dishwasher", "cooktop") if apps.get(k) and apps[k].get("sku"))
        return out + [(f"extra{i}", a["sku"]) for i, a in enumerate(apps.get("extra") or [])]

    def _built_in_oven(self, app: dict) -> bool:
        from .plan_eligibility import required_cabinet
        return required_cabinet(self._prod(app["sku"])) == "oven_tall"

    def _roles(self, apps: dict, sink: bool) -> list[str]:
        tall = bool(apps.get("fridges")) or any(self._built_in_oven(a) for a in apps.get("extra") or [])
        return [r for r, on in (("tall", tall), ("sink", sink), ("dishwasher", bool(apps.get("dishwasher"))),
                                ("cooktop", bool(apps.get("cooktop")))) if on]

    def _fit_roles(self, spec: dict, apps: dict) -> dict:
        """고르지 않은 가전의 자리는 만들지 않는다 (싱크대는 spec에 있으면 그대로)."""
        ok = set(self._roles(apps, sink=True))
        for w in spec["walls"]:
            w["roles"] = [r for r in w["roles"] if r == "sink" or r in ok]
        if not apps.get("fridges"):
            spec.pop("pantry", None)
        return spec

    # ---- 같은 주방 ----
    def _kitchen_walls(self, room, p: dict, wall_id: str | None, zone_id=None) -> tuple[list[str], str]:
        selected = self._selected_kitchen_zone(p,zone_id)
        if selected:
            return [w["wall_id"] for w in self._planning_wall_options(room,p,selected)], "zone"
        geo = self._walls_geo(room, p)
        cs, fs = self._corners(geo), self._facing(geo)
        got = {wall_id} | {c[2] for c in cs if c[0] == wall_id} | {c[0] for c in cs if c[2] == wall_id}
        got |= {f[1] for f in fs if f[0] == wall_id} | {f[0] for f in fs if f[1] == wall_id}
        return sorted(got), "linked"

    def _kitchen_area(self, p: dict, zone_id=None) -> list[list[list[float]]]:
        """선택한 한 영역만 사용한다. 여러 영역의 임의 합집합은 금지한다."""
        z = self._selected_kitchen_zone(p,zone_id)
        return [[list(map(float,pt)) for pt in z["polygon_m"]]] if z else []

    def _wall_existing(self, p: dict, *, replacing_zone=None) -> dict:
        """벽마다 이미 있는 세트의 장 개수. 배치안이 그 벽을 쓰면 바뀐다."""
        out = {}
        replacing = {r["run_id"] for r in (self._asm(p) or {}).get("runs", [])
                     if (r.get("planning_zone_id") or (r.get("fill_spec") or {}).get("zone_id")) == replacing_zone}
        for r in self._runs(p):
            if replacing_zone is not None and r["run_id"] not in replacing:
                continue
            n = sum(len(r["rows"][t]) for t in TIERS)
            if n:
                out[r["wall_id"]] = out.get(r["wall_id"], 0) + n
        return out

    def _free_copy(self, p0: dict, walls: list[str]) -> dict:
        """레이아웃 후보를 고를 때 쓰는 사본: 그 벽들의 기존 세트를 뺀다 (그 벽을 바꾸는 안도 후보로 보려고)."""
        q = copy.deepcopy(p0)
        rids = {r["run_id"] for r in self._runs(q) if r["wall_id"] in walls}
        ids = {row["id"] for r in self._runs(q) if r["run_id"] in rids for t in TIERS for row in r["rows"][t]}
        self._drop_cabs(q, ids)
        q["scene_state"]["cab_runs"] = [r for r in self._runs(q) if r["run_id"] not in rids]
        asm = q["scene_state"].get("kitchen_assembly")
        if asm:
            asm["runs"] = [r for r in asm.get("runs", []) if r["run_id"] not in rids]
        return q

    # ---- 배치안 ----
    @staticmethod
    def _compose_specs(specs):
        profiles=list(COMPOSITION_PROFILES.values())
        for i,spec in enumerate(specs):
            spec.setdefault("composition",copy.deepcopy(profiles[i%len(profiles)]))
        return specs

    def _plan_specs(self, room, p0: dict, scope: str, wall_id: str, apps: dict, walls: list[str]) -> list[dict]:
        if scope == "wall":
            roles = self._roles(apps, sink=False)
            sides = ("l", "r") if "tall" in roles else (None,)
            return self._compose_specs([{"layout": "straight", "scope": "wall", "walls": [{"wall_id": wall_id, "roles": roles, "tall_side": s}]} for s in sides])
        seen, out = set(), []
        # 1800mm 휴리스틱으로 제외된 벽도 실제 선택 제품·싱크 구성으로 검사한다.
        # 공식 제품 치수·문/장애물·설치 조건은 _try_spec에서 그대로 검사한다.
        roles = self._roles(apps, sink=True)
        compact = [{"layout": "straight", "walls": [{"wall_id": wid,
                    "roles": roles, "tall_side": side}]} for wid in walls for side in ("l", "r")]
        layouts = self._layout_specs(room, self._free_copy(p0, walls),
                                     include_galley_storage_wall="tall" in roles and "cooktop" in roles)
        for spec in layouts + compact:
            ws = [w["wall_id"] for w in spec["walls"]]
            if (wall_id and wall_id not in ws) or not set(ws) <= set(walls):
                continue
            spec = self._fit_roles({**spec, "scope": "kitchen"}, apps)
            k = json.dumps(spec, sort_keys=True)
            if k not in seen:
                seen.add(k)
                out.append(spec)
        from recommender.kitchen_layout_patterns import cook_first_variants
        out = sorted(out, key=_galley_has_storage_wall)
        return self._compose_specs(out + cook_first_variants(out))

    def _plan_try(self, room, p0: dict, spec: dict, apps: dict, rejected=None) -> tuple[dict | None, str | None]:
        spec = copy.deepcopy(spec)
        res, q = self._try_spec(room, p0, spec, apps)
        if not res["ok"]:
            issues = res.get("issues") or []
            measured = [i for i in issues if i.get("sku") and i.get("status") == "blocked"]
            if measured and rejected is not None:
                rejected.append({"spec": spec, "layout": spec["layout"], "layout_ko": LAYOUT_KO[spec["layout"]],
                                 "assessment": {"installation": {"status": "blocked", "checks": measured}},
                                 "can_preview": False, "can_apply": False, "blocking": [i["label"] for i in issues]})
            return None, issues[0]["label"] if issues else None
        if res["blocking"]:
            if rejected is not None:
                rejected.append({"spec":spec,"layout":spec["layout"],"layout_ko":LAYOUT_KO[spec["layout"]],
                    "assessment":res.get("assessment"),"can_preview":False,"can_apply":False,"blocking":res["blocking"]})
            return None, res["blocking"][0]
        return {"res": res, "q": q, "spec": spec}, None

    def _functional_specs(self, room, p, specs, walls, apps, functions, seating, *, polygon=None, shapes=None, context=None,dining_mode=None):
        """열린 경계에도 실제 뒤 벽이 있으면 섬을 검토한다. 영역 크기 검사는 실제 배치 후 수행한다."""
        out=[s for s in specs if not s.get("island") and not s.get("peninsula")]
        if polygon is not None:
            from .island_shapes import variant_options
            options=variant_options(polygon,household_count=seating or None,
                house_area_m2=(context or {}).get("house",{}).get("area_m2"),dining_mode=dining_mode,
                shapes=shapes if shapes is not None else (["rectangle","waterfall","l_return","dining_recess","peninsula"] if dining_mode=="island" else ["rectangle","waterfall","l_return","peninsula"]))
            # Large targets are tried first in roomy kitchens; the complete
            # body and operating-space checks still decide which can fit.
            if (context or {}).get("kitchen",{}).get("area_m2",0)>=20:
                options.sort(key=lambda x:{"generous":0,"standard":1,"compact":2}[x["island_variant"]])
            groups={}
            for option in options:
                pen=option["island_shape"]=="peninsula"
                for function in (["storage"] if pen else functions):
                    if function in ("cooktop","mixed") and not apps.get("cooktop"):
                        continue
                    roles=self._roles(apps,True)
                    if function in ("sink","mixed"):roles=[r for r in roles if r not in ("sink","dishwasher")]
                    if function in ("cooktop","mixed"):roles=[r for r in roles if r!="cooktop"]
                    group=groups.setdefault((option["island_shape"],function,option["island_variant"]),[])
                    for wid in walls:
                        for side in (("l","r") if pen else (None,)):
                            spec={"layout":"peninsula" if pen else "island","scope":"kitchen","island":not pen,
                                "island_function":function,"island_seating":seating,**option,
                                "walls":[{"wall_id":wid,"roles":roles,"tall_side":("r" if side=="l" else "l") if pen else None}]}
                            if pen:
                                spec["peninsula"]={"side":side,"len":min(3000,option["island_size_mm"][0])}
                                spec["walls"][0]["reserve"]={side:option["island_size_mm"][1]+1010}
                            group.append(spec)
            variants=[]
            base=out[:32]
            capacity=MAX_PLAN_ATTEMPTS-len(base)
            for group_items in itertools.zip_longest(*groups.values()):
                variants.extend(s for s in group_items if s is not None)
                if len(variants)>=capacity:break
            return self._compose_specs(base+variants[:capacity])
        for wid in walls:
            for function in functions:
                if function in ("cooktop","mixed") and not apps.get("cooktop"):
                    continue
                roles=self._roles(apps,True)
                if function in ("sink","mixed"):
                    roles=[r for r in roles if r not in ("sink","dishwasher")]
                if function in ("cooktop","mixed"):
                    roles=[r for r in roles if r!="cooktop"]
                out.append({"layout":"island","scope":"kitchen","island":True,"island_function":function,"island_seating":seating,
                            "walls":[{"wall_id":wid,"roles":roles,"tall_side":None}]})
            for side in ("l","r"):
                out.append({"layout":"peninsula","scope":"kitchen","island_function":"storage","island_seating":seating,
                            "peninsula":{"side":side,"len":1500},"walls":[{"wall_id":wid,"roles":self._roles(apps,True),
                                "tall_side":"r" if side=="l" else "l","reserve":{side:1900 if seating else 1668}}]})
        return self._compose_specs(out)

    @staticmethod
    def _photo_island_specs(defaults, ref, wall_options):
        """Try photo-sized islands and shorter variants before generic layout templates."""
        from .island_shapes import photo_size_targets

        pref = ref.layoutPreferences
        role = {"prep": "storage", "storage": "storage", "sink": "sink", "cooktop": "cooktop"}.get(
            ref.functionalZonePreferences.island_role, "storage")
        looks_like_island = pref.primary == "island" or pref.island_aspect_ratio is not None or pref.island_length_share is not None
        if not looks_like_island:
            return []
        spans = {option["wall_id"]: max((hi - lo for lo, hi in option["ranges_mm"]), default=0)
                 for option in wall_options}
        wanted_shape = "waterfall" if ref.detailPreferences.end_panel == "waterfall" else "rectangle"
        seen = set()
        sized, similar, connected = [], [], []
        for spec in sorted(defaults, key=lambda row: (row.get("island_shape") != wanted_shape,
                                                       row.get("island_function") != role,
                                                       row.get("island_variant") != "compact")):
            if spec["layout"] == "peninsula":
                if spec.get("island_variant") == "compact":
                    connected.append(spec)
                continue
            if spec["layout"] != "island" or spec.get("island_shape") not in ("rectangle", "waterfall"):
                continue
            wall_id = spec["walls"][0]["wall_id"]
            if wall_id in seen or not spans.get(wall_id):
                continue
            seen.add(wall_id)
            targets = photo_size_targets(spans[wall_id], pref.island_aspect_ratio, pref.island_length_share)
            for i, dimensions in enumerate(targets):
                sized.append((i, {**spec, "island_size_mm": dimensions,
                                  "island_variant": "standard" if i == 0 else "compact"}))
            similar.append(spec)
        sized.sort(key=lambda entry: entry[0])
        return [spec for _, spec in sized[:12]] + similar[:4] + connected[:4]

    @staticmethod
    def _recovery_specs(failed, wall_options):
        """최초 후보가 모두 막히면 벽 양끝의 여유와 마주 보는 두 벽의 역할을 바꿔 본다."""
        options = {o["wall_id"]: o for o in wall_options}
        straight = []
        facing = []
        for spec, _ in failed:
            if spec.get("pantry") or spec.get("dining_mode") == "island":
                continue
            if spec["layout"] == "straight" and spec.get("area"):
                wall = spec["walls"][0]
                option = options.get(wall["wall_id"])
                if option and option["ranges_mm"]:
                    start, end = max(option["ranges_mm"], key=lambda r: r[1] - r[0])
                    straight.append((end - start, start, option["length_mm"] - end, spec))
            elif spec["layout"] == "galley":
                facing.append(spec)

        # 영역 경계가 기울거나 옆 벽이 돌출되면 끝까지 채운 장의 앞쪽이 걸린다.
        # reserve는 영역 시작점이 아니라 전체 벽 왼쪽·오른쪽 끝 기준(mm)이다.
        straight.sort(key=lambda row: -row[0])
        def inset_rows(margin):
            for width, left, right, spec in straight:
                if width <= 2 * margin:
                    continue
                candidate = copy.deepcopy(spec)
                candidate["walls"][0]["reserve"] = {"l": left + margin, "r": right + margin}
                yield candidate

        yield from inset_rows(150)
        for spec in facing:
            # 싱크와 식기세척기는 한쪽에 유지하고 두 벽을 맞바꾼다.
            candidate = copy.deepcopy(spec)
            first, second = candidate["walls"]
            first["wall_id"], second["wall_id"] = second["wall_id"], first["wall_id"]
            yield candidate
        yield from inset_rows(50)

    def _plan_partial(self, room, p0: dict, spec: dict, apps: dict, err: str | None, try_plan=None) -> list[tuple[dict, dict, list[dict]]]:
        """다 못 넣는 배치안: 가장 적게 빼고 들어가는 조합들 (하나 빼기 → 둘 빼기 …). 빠진 모델과 까닭을 적는다.
        가전이 하나도 안 남는 조합은 만들지 않는다. 몰래 빼지 않도록 이 안은 partial로만 돌려준다."""
        keys = self._app_skus(apps)
        for n in range(1, len(keys)):
            out = []
            for gone in itertools.combinations([k for k, _ in keys], n):
                a = copy.deepcopy(apps)
                for k in sorted(gone, reverse=True):  # 뒤 냉장고부터 빼야 번호가 안 밀린다
                    if k.startswith("fridge"):
                        a["fridges"].pop(int(k[len("fridge"):]) - 1)
                    else:
                        a[k] = None
                got, _ = (try_plan or self._plan_try)(room, p0, self._fit_roles(copy.deepcopy(spec), a), a)
                if got:
                    why = f"함께 놓을 자리가 모자라요. {err}" if err else "함께 놓을 자리가 모자라요"
                    out.append((got, a, [{"sku": sku, "why": why} for k, sku in keys if k in gone]))
            if out:
                return out
        return []

    def _essential_specs(self, room, project, template, apps, walls):
        """같은 구간을 다 채우기 전에, 실제 빈 구간에 가전과 필수 작업대부터 맞춰 본다."""
        from recommender.assembly import rule
        from recommender.autofill import zones
        from recommender.runs import frame, to_s
        from .kitchen_area import wall_spans

        q = copy.deepcopy(project)
        if template.get("replace_appliance"):
            from .kitchen_appliance_choice import prepare_replacement
            if not prepare_replacement(self, q, template):
                return
        if (not template.get("furniture_review")
                and not self._clear_planned_zone(q, template["zone_id"], keep_apps=template.get("reuse_ids") is not None)):
            return
        if template.get("furniture_review"):
            from .service_furniture_review import apply_review
            room, invalid = apply_review(self, room, q, template)
            if invalid:
                return
        else:
            self._hidden(q).extend(template.get("clear_objects") or [])
        occupied = {r["wall_id"] for r in self._runs(q)}
        walls = [wid for wid in walls if wid not in occupied]
        fixed = self._fixed_points(room, q, template, [], {})
        roles = self._roles(apps, bool(apps.get("dishwasher") and "sink" not in fixed))
        if not roles and apps.get("extra"):
            # A worktop is still needed when a countertop appliance is selected.
            roles = ["sink"] if any(self._undersink(a["sku"]) for a in apps["extra"]) else []
        if not roles:
            return
        available, tall_spans, utility_offsets, site, module_widths = {}, {}, {}, {}, {}
        pins = (q["scene_state"].get("home") or {}).get("pins") or []
        local_pins = [pin for pin in pins if pin.get("xz") and pin.get("status") != "candidate"
                      and pin.get("zone_id") in (None, template["zone_id"])]
        wet = [pin["xz"] for pin in local_pins if pin["kind"] in ("water", "drain")]
        power = [pin["xz"] for pin in local_pins if pin["kind"] == "power"]
        for wid in walls:
            ctx, wall = self._asm_ctx(room, q, wid, apps, None, set(),
                                      spec={"roles": roles, "reuse_ids": template.get("reuse_ids")})
            fr = frame(wall)
            area = wall_spans(fr, to_s, template["area"], fr["L"] * 1000, ZONE_TOUCH_M)
            free = zones(ctx)
            spans = [[max(a, l), min(b, r)] for a, b in area for l, r in free["base"] if min(b, r) > max(a, l)]
            if spans:
                available[wid] = sorted(spans, key=lambda s: (s[0], s[1]))
                tall_spans[wid] = free["tall"]
                site[wid] = min((math.hypot(off, s - min(max(s, a), b))
                                   for at in wet for s, off in [to_s(fr, at)] for a, b in spans), default=0)
                utility_offsets[wid] = {"dishwasher": [s for s, off in (to_s(fr, at) for at in wet) if abs(off) < 1200],
                                       "cooktop": [s for s, off in (to_s(fr, at) for at in power) if abs(off) < 1200]}
                module_widths[wid] = {**{r: m["w"] for r, m in ctx["base"].items()},
                                      "tall": sum(m["w"] for m in ctx["tall"])}
        if not available:
            return

        groups = [[r] for r in ("tall", "cooktop") if r in roles]
        wash = [r for r in ("sink", "dishwasher") if r in roles]
        if wash:
            groups.append(wash)
        geo = self._walls_geo(room, q)
        corners = {(a, b): (sa, sb) for a, sa, b, sb in self._corners(geo)}
        corners.update({(b, a): (sb, sa) for (a, b), (sa, sb) in list(corners.items())})
        facing = {frozenset((a, b)) for a, b, _ in self._facing(geo)}
        # A wider span is only a search priority; the real fit/installation
        # checks decide, including tall cabinet windows and door clearance.
        widths = {wid: max(b - a for a, b in spans) for wid, spans in available.items()}
        wall_order = sorted(available, key=lambda w: (-widths[w], w))
        lists = {1: [], 2: [], 3: []}
        for grouping in itertools.product(wall_order, repeat=len(groups)):
            by = {}
            for wid, group in zip(grouping, groups):
                by.setdefault(wid, []).extend(group)
            # Estimated width is used only to choose which combination to try
            # first, so the autofill result can explain exact shortfalls.
            need = {}
            for wid, rs in by.items():
                need[wid] = sum(module_widths[wid][r] for r in rs)
                if "cooktop" in rs and set(rs) & {"sink", "dishwasher"}:
                    need[wid] += rule("prep_min_w")
            shortage = sum(max(0, need[wid] - widths[wid]) for wid in by)
            rank = (shortage, site[grouping[-1]] if wash else 0, -min(widths[w] - need[w] for w in by))
            lists[len(by)].append((rank, by, need))

        def layouts(rows):
            for _, by, need in sorted(rows, key=lambda row: row[0]):
                ws = list(by)
                layout = ("straight" if len(ws) == 1 else "u" if len(ws) == 3 else
                          "l" if tuple(ws) in corners else "galley" if frozenset(ws) in facing else "distributed")
                choices = []
                for wid, rs in by.items():
                    spans = sorted(available[wid], key=lambda s: (s[1] - s[0] < need.get(wid, 0), -(s[1] - s[0])))
                    ends = {corners[wid, w][0] for w in ws[:ws.index(wid)] if (wid, w) in corners}
                    positions = []
                    for lo, hi in spans:
                        lo, hi = (max(lo, 660 if "l" in ends else 0),
                                  min(hi, geo[wid]["L"] - (660 if "r" in ends else 0)))
                        anchors = [(lo, hi, "l"), (lo, hi, "r")]
                        widths = module_widths[wid]
                        for role in ("dishwasher", "cooktop"):
                            if role not in rs:
                                continue
                            preceding = (("tall", "sink") if role == "dishwasher" else ("tall", "sink", "dishwasher"))
                            dist = sum(widths[r] for r in preceding if r in rs) + widths[role] / 2
                            if role == "cooktop" and {"sink", "dishwasher"} & set(rs):
                                dist += rule("prep_min_w")
                            for s in utility_offsets[wid][role]:
                                anchors.extend(((max(lo, s - dist), hi, "l"), (lo, min(hi, s + dist), "r")))
                        if "tall" in rs:
                            for a, b in tall_spans[wid]:
                                if a > lo:
                                    anchors.append((a, hi, "l"))
                                if b < hi:
                                    anchors.append((lo, b, "r"))
                        anchors.extend(((lo + 100, hi, "l"), (lo, hi - 100, "r")))
                        for a, b, side in dict.fromkeys(anchors):
                            if b <= a:
                                continue
                            item = {"wall_id": wid, "roles": rs, "tall_side": side, "span_mm": [a, b]}
                            positions.append(item)
                            if {"dishwasher", "sink"} <= set(rs):
                                positions.append({**item, "dw_first": True})
                    choices.append(positions)
                yield (layout, choices)

        # Alternate single and split runs, then alternate orientations and
        # opening-separated spans before revisiting the same assignment.
        # Only expand as many assignments as the evaluator can actually try.
        ordered = itertools.islice((row for batch in itertools.zip_longest(*(layouts(lists[n]) for n in (1, 2, 3)))
                                    for row in batch if row is not None), APPLIANCE_FIRST_BUDGET + 1)
        trials = ((dict(template, layout=layout, walls=list(rows), appliance_first=True)
                   for rows in itertools.product(*options)) for layout, options in ordered)
        for batch in itertools.zip_longest(*trials):
            for spec in batch:
                if spec is not None:
                    yield spec
                    yield from self._variant_specs([spec], [], apps, None)

    def _appliance_first(self, room, p0, template, apps, walls, dining, dining_required, try_candidate):
        """Save minimum viable geometry before testing any optional furniture."""
        results, problems = {}, []
        limited = False
        specs = self._essential_specs(room, p0, template, apps, walls)
        for i, spec in enumerate(specs):
            if i == APPLIANCE_FIRST_BUDGET:
                limited = True
                break
            size = len(spec["walls"])
            got, err = try_candidate(spec)
            if got:
                key = min(size, 2)
                old = results.get(key)
                if old is None or got["res"]["assessment"]["rank_key"] < old["res"]["assessment"]["rank_key"]:
                    results[key] = got
                if i >= 7 and 1 in results and 2 in results:
                    break
            elif err:
                units = [sku for _, sku in self._app_skus(apps)]
                problems.append({"walls": [w["wall_id"] for w in spec["walls"]], "skus": units, "reason": err})
        if not results:
            unique = list({(tuple(d["walls"]), d["reason"]): d for d in problems}.values())
            return [], [], unique, limited

        normal, alternatives = [], []
        for minimum in results.values():
            best = minimum
            if dining not in (None, "none"):
                got, _ = try_candidate({**minimum["spec"], "dining_mode": dining})
                if got:
                    best = got
            omitted_dining = dining not in (None, "none") and best["spec"].get("dining_mode") == "none"
            output = alternatives if omitted_dining and dining_required else normal
            best = self._optional_plan_storage(minimum, best, try_candidate)
            output.append((best, omitted_dining))
        return normal, alternatives, problems, limited

    def _optional_plan_storage(self, minimum, best, try_candidate):
        """Fill surplus space without moving the essential appliances and worktop."""
        def storage_variants(got):
            for wid, plan in got["res"]["plans"]:
                lo, hi = plan["span"]
                used = sum(m["w"] for m in plan["modules"] if m["tier"] == "base")
                remaining = max(0, math.floor(hi - lo - used))
                for width, uppers in ((remaining, True), (remaining, False), (remaining * .75, False),
                                      (remaining * .5, False), (remaining * .25, False), (0, True)):
                    spec = {"extra_storage_mm": width, "optional_uppers": uppers}
                    yield wid, spec

        def geometry(got):
            roles = {"tall", "sink", "dishwasher", "prep", "cooktop", "hood"}
            modules = [(wid, m["role"], m.get("sku"), m["s0"], m["w"], m["h"], m["d"])
                       for wid, plan in got["res"]["plans"] for m in plan["modules"] if m["role"] in roles]
            units = sorted((x["sku"], tuple(x["center_xz"]), x["yaw_rad"], tuple(x["size_m"]), x.get("base_m") or 0)
                           for x in self._candidate_placements(got["q"], got["spec"]) if not x.get("cab"))
            return modules, units

        essentials = geometry(minimum)
        # Consume one wall's remaining space at a time. The autofill anchor
        # keeps the appliances fixed and this checks every addition again.
        complete = set()
        for wid, settings in storage_variants(minimum):
            if wid in complete:
                continue
            spec = copy.deepcopy(best["spec"])
            spec.pop("dining_hint_id", None)
            next(w for w in spec["walls"] if w["wall_id"] == wid).update(settings)
            got, _ = try_candidate(spec)
            if got and geometry(got) == essentials:
                best = got
                complete.add(wid)
        return best

    def assembly_plans(self, *args, **kwargs) -> dict:
        token = _ZONES_MEMO.set({})  # 이 요청이 끝날 때까지만 영역을 한 번 읽어 쓴다
        try:
            with reservation_cache(), plan_wall_cache():
                return self._assembly_plans(*args, **kwargs)
        finally:
            _ZONES_MEMO.reset(token)

    def _assembly_plans(self, pid: str, scope: str, wall_id: str | None, skus: list[str],
                       walls_pick: list[str] | None = None, clear: list[str] | None = None, *,
                       zone_id=None, wall_range_mm=None, island_functions=None, island_seating=0,
                       reference_id=None,reference_analysis=None,island_shapes=None,dining_mode=None,dining_seats=None,
                       display_tall=None,hood_style=None,reuse_ids=None,construction=None,priority=None,
                       kitchen_confirmation=None,dining_required=None,photo_mode=None,preserve_finishes=None,
                       area_finishes=None,design_profile_id=None,furniture_review=False,keep_objects=None,
                       offer_appliance_replacement=False, ai_kitchen=None) -> dict:
        """walls_pick: 주방 전체에서 쓸 벽 (없으면 자동). clear: 숨기고 계산할 스캔 가구 (service_area).
        reuse_ids: 장에 넣어도 되는 이미 놓은 가전 (하우니와 설계하기의 '설계 안에서 이동 허용'). None이면 같은 모델을 자동으로 다시 쓴다.
        construction: 공사 범위 keep|furniture|utilities. 설비를 그대로 쓰면 공사가 필요한 안은 work_plans로 빼고, keep이면 기존 장을 바꾸는 안도 앞에 두지 않는다.
        priority: 먼저 볼 것 flow|storage (recommender/plan_select). candidates의 앞 top_count개가 처음에 보일 안이다."""
        from recommender import plan_select
        room, p0 = self.get_room(pid), self.get_project(pid)
        from .service import Invalid
        from recommender import style_ref
        from recommender.kitchen_composition import from_reference
        selected = self._selected_kitchen_zone(p0,zone_id) if scope == "kitchen" else None
        if furniture_review and not selected:
            raise Invalid("가구를 검토할 주방 영역을 선택해 주세요")
        if ai_kitchen is not None and (not furniture_review or not selected or photo_mode):
            raise Invalid("하우니의 주방 마감 단계에서 AI 배치를 시작해 주세요")
        review = {}
        held_existing = []
        reviewed_furniture = []
        if furniture_review:
            from .service_furniture_review import review_items
            keep_objects = list(dict.fromkeys(keep_objects or []))
            clear = list(dict.fromkeys(clear or []))
            eligible = review_items(self, room, p0, selected["polygon_m"], keep_objects, include_built_ins=True)
            reviewed_furniture = [{"id": ident, "label": item["label"], "keep": ident in keep_objects}
                                  for ident, item in review_items(self, room, p0, selected["polygon_m"]).items()
                                  if ident not in clear]
            if set(clear).difference(eligible):
                raise Invalid("현재 주방에서 치울 가구를 다시 선택해 주세요")
            review = {"furniture_review": True, "keep_objects": keep_objects}
            dining_mode, dining_seats, dining_required, island_seating = "none", None, False, 0
            if island_shapes is not None:
                island_shapes = [shape for shape in island_shapes if shape != "dining_recess"]
        check = None

        def hold(items):
            """이동을 허용한 기존 가전 중 지금은 제자리에 둘 것을 held_existing에 적고, 옮겨도 되는 것만 돌려준다."""
            if not furniture_review:
                return items
            from .kitchen_rearrange import hold_reason
            scene = p0["scene_state"]
            checks = ((scene.get("kitchen") or {}).get("planning_site") or {}).get("site_checks") or {}
            locked = set(scene.get("locked") or []) | set(keep_objects)
            movable = []
            for p in items:
                ident, sku = p["placement_id"], p["sku"]
                reason = None
                if ident in locked or p.get("locked") or p.get("in_cab") in locked or p.get("stack_on") or p.get("on"):
                    reason = "고정된 위치 또는 연결된 가전 유지"
                elif not photo_mode:
                    # 기존 장 안 빌트인, 급배수·전원 연결 가전은 실측·현장 확인 전에는 옮기지 않는다 (kitchen_rearrange)
                    reason = hold_reason(self._cat(sku), p, checks)
                if reason:
                    held_existing.append({"id": ident, "sku": sku, "reason": reason})
                else:
                    movable.append(p)
            return movable

        if selected and kitchen_confirmation is not None:
            check, live_move = kitchen_check(pid, selected, room, p0["scene_state"], kitchen_confirmation, self._cat, clear)
            if check["missing"]:
                return {"kitchen_check": check}
            live_move = hold(live_move)
            skus = [*kitchen_confirmation["new_skus"], *(p["sku"] for p in live_move)]
            reuse_ids = [p["placement_id"] for p in live_move]
        elif furniture_review and reuse_ids:
            # 확인 질문 없이 reuse_ids를 바로 받은 경우도 같은 보류 규칙. 보류한 기존 가전은 제자리에 두고 새로 한 대 더 넣지 않는다
            placed = {p["placement_id"]: p for p in p0["scene_state"].get("placements") or []}
            moving = {p["placement_id"] for p in hold([placed[i] for i in reuse_ids if i in placed])}
            skus = list(skus)
            for i in reuse_ids:
                if i in placed and i not in moving and placed[i]["sku"] in skus:
                    skus.remove(placed[i]["sku"])
            reuse_ids = [i for i in reuse_ids if i not in placed or i in moving]
        if furniture_review and reuse_ids is None:
            reuse_ids = []  # 현재 자리에 있는 동일 SKU도 이동에 동의한 경우에만 사용한다.
        photo = None
        photo_options = {}
        if photo_mode:
            if not selected or not reference_analysis or reference_id:
                raise Invalid("첨부 사진으로 설계할 주방 영역을 선택해 주세요")
            photo = self._ref(None, reference_analysis)
            photo_options = {"photo_materials": photo.materialPreferences.model_dump(mode="json"),
                             "preserve_finishes": list(preserve_finishes or [])}
            if design_profile_id:
                photo_options["design_profile_id"] = design_profile_id
            photo_options["photo_floor_kind"] = photo.detailPreferences.floor_kind
            finishes = self._photo_area_finishes(room, p0, selected, photo.materialPreferences, area_finishes,
                                                preserve_finishes or (), photo.detailPreferences.floor_kind)
            if finishes:
                photo_options["area_finishes"] = finishes
        ref = (photo if photo_mode == "layout" else None) if photo else (
            self._ref(reference_id,reference_analysis) if reference_id or reference_analysis is not None else None)
        layout_reference = ref if photo_mode == "layout" or (
            scope == "kitchen" and reference_id and ref.analyzed_by.get("case_type") == "curated_kitchen_photo"
        ) else None
        if scope == "space":
            selected = self._appliance_zone(room, p0, zone_id)
        from .kitchen_context import planning_context
        planning=planning_context(room,p0,selected)
        if dining_mode is not None and scope!="kitchen":
            dining_mode=None  # One wall has no authority to reserve another room's floor.
        seats=dining_seats or min(6,planning["household"]["minimum_people"] or 2)
        if dining_mode=="island":island_seating=seats
        if scope == "wall" and not wall_id:
            raise Invalid("사용할 벽을 선택해 주세요")
        if wall_id:
            room.wall(wall_id)
            wall_id = self._wall_info(room, wall_id, p0)["wall_id"]
        if scope == "kitchen" and not selected and not wall_id:
            raise Invalid("주방 영역을 선택하거나 새로 그려 주세요")
        if wall_range_mm is not None:
            lengths={w["wall_id"]:w["length_mm"] for w in self._planning_wall_options(room,p0)}
            if scope != "wall" or not all(math.isfinite(x) for x in wall_range_mm) or not 0 <= wall_range_mm[0] < wall_range_mm[1] <= lengths[wall_id]+.1:
                raise Invalid("사용할 벽 구간을 실제 벽 길이 안에서 선택해 주세요")
        clear = list(dict.fromkeys(clear or []))
        if not furniture_review:
            self._area_check_clear(room, clear)
        if hidden := self._hidden_new_models(p0, skus, reuse_ids):
            raise Invalid(f"새로 고를 수 없는 모델이에요: {', '.join(hidden)}")
        apps, not_placed = self._plan_apps(skus)
        if not skus and ai_kitchen and ai_kitchen.get("generated_design"):
            apps = {"fridges": [], "dishwasher": None, "cooktop": None}
        if scope == "space":
            from .plan_eligibility import plan_eligible
            apps = {"extra": [{"sku": sku, "recommended": False} for sku in skus if self._cat(sku) and plan_eligible(sku)]}
            not_placed = [{"sku": sku, "why": "제품의 설치 조건을 확인할 수 없어요"} for sku in skus
                          if not self._cat(sku) or not plan_eligible(sku)]
            wall_id = None
        auto, how = self._kitchen_walls(room, p0, wall_id,zone_id) if scope == "kitchen" else ([wall_id], "wall")
        if scope == "space":
            auto, how = [], "space"
        walls = auto
        if scope == "kitchen" and walls_pick is not None:
            walls, how = [wid for wid in auto if wid in walls_pick], "picked"
        context = {"selected_zone":({**selected,"width_mm":round((max(x[0] for x in selected["polygon_m"])-min(x[0] for x in selected["polygon_m"]))*1000),
                        "depth_mm":round((max(x[1] for x in selected["polygon_m"])-min(x[1] for x in selected["polygon_m"]))*1000)} if selected else None),
                    "wall_options":self._planning_wall_options(room,p0,selected),"planning_context":planning,
                    **({"kitchen_check": check} if check is not None else {})}
        if not skus and selected and ai_kitchen is None:
            return {**context,"scope":scope,"wall_id":None,"walls_allowed":walls,"items":self._area_items(room,p0,walls,clear,{}),
                    "candidates":[],"top_count":0,"conflicts":None,"conditions":{"construction":construction,"priority":priority},"partial":[],"work_plans":[],"clear_plans":[],"excluded":[],"not_placed":[],"note":None,
                    **({"furniture_items": reviewed_furniture, "held_existing": held_existing} if furniture_review else {})}
        existing = self._wall_existing(p0, replacing_zone=selected["zone_id"] if selected and scope == "kitchen"
                                       and reuse_ids is not None else None)
        if ai_kitchen is not None:
            revision = self._planning_revision(room, p0, selected["zone_id"], skus, scope=scope)
            base_spec = {**review, "scope": "kitchen", "zone_id": selected["zone_id"],
                         "area": self._kitchen_area(p0, selected["zone_id"]), "requested_skus": list(skus),
                         "conditions_revision": revision, "clear_objects": list(clear),
                         "reuse_ids": list(reuse_ids or ()), "dining_mode": "none",
                         "preserve_finishes": list(preserve_finishes or ())}
            if area_finishes:
                base_spec["area_finishes"] = area_finishes
            ai_context = {**context, "wall_options": [w for w in context["wall_options"] if w["wall_id"] in walls],
                          "walls_allowed": walls, "walls_auto": auto, "walls_from": how, "clear": clear,
                          "items": self._area_items(room, p0, walls, clear, {}),
                          "furniture_items": reviewed_furniture, "held_existing": held_existing}
            return self._kitchen_vision_plans(
                room, p0, context=ai_context, options=ai_kitchen, base_spec=base_spec, apps=apps,
                existing=existing, start_wall=wall_id, skus=skus, not_placed=not_placed, construction=construction,
                priority=priority, allowed_islands=set(island_functions if island_functions is not None
                                                       else ("storage", "sink", "cooktop", "mixed")),
                allowed_shapes=set(island_shapes if island_shapes is not None else ("rectangle", "waterfall", "l_return")),
            )
        specs = []
        if scope != "space" and self._app_skus(apps):
            specs = self._plan_specs(room, p0, scope, None if selected or scope=="kitchen" and walls_pick is not None else wall_id, apps, walls)
        if scope == "space" or (scope == "wall" and apps.get("extra") and not self._roles(apps, False)):
            specs = [{"scope": scope, "layout": "straight", "appliance_only": True,
                      "walls": [{"wall_id": wall_id, "roles": []}] if wall_id else []}]
            if scope == "wall":
                from recommender.pose import can_sit
                inset = any(self._undersink(a["sku"]) for a in apps["extra"])
                if inset or any(can_sit(self.catalog.get(a["sku"])) for a in apps["extra"]):
                    specs.append({"scope": "wall", "layout": "straight",
                                  "walls": [{"wall_id": wall_id, "roles": ["sink"] if inset else []}]})
        elif selected:
            modern = island_shapes is not None or dining_mode is not None or layout_reference is not None
            specs=self._functional_specs(room,p0,specs,walls,apps,island_functions if island_functions is not None else ["storage","sink","cooktop","mixed"],island_seating,
                polygon=selected["polygon_m"] if modern else None,shapes=island_shapes,context=planning,dining_mode=dining_mode)
        if layout_reference is not None:
            # Extra attempts share the existing limit and preserve the ordinary layout fallbacks.
            photo_specs = self._photo_island_specs(specs, layout_reference, context["wall_options"])
            matching = (spec for spec in specs if spec["layout"] == layout_reference.layoutPreferences.primary)
            preferred = photo_specs or sorted(
                matching, key=lambda spec: style_ref.layout_similarity(
                    layout_reference, {"layout": spec["layout"], "spec": spec}),
                reverse=True,
            )[:3]
            specs = [*preferred, *(sp for sp in specs if sp not in preferred)]
        revision = self._planning_revision(room,p0,selected["zone_id"] if selected else None,skus,scope=scope)
        for spec in specs:
            spec.update(photo_options, requested_skus=list(skus),conditions_revision=revision)
            if reuse_ids is not None:
                spec["reuse_ids"] = list(reuse_ids)
            if ref:
                spec.update(reference_id=ref.referenceId,reference_revision=style_ref.fingerprint(ref),composition=from_reference(ref))
                if reference_analysis is not None:
                    spec["reference"] = ref.model_dump()
            if display_tall is not None:spec.setdefault("composition",{})["display_tall"]=display_tall
            if hood_style is not None:spec.setdefault("composition",{})["hood_style"]=hood_style
            if dining_mode is not None:
                spec.update(dining_mode=dining_mode,dining_seats=seats)
            if scope != "space" and any(x is not None for x in (island_shapes,dining_mode,display_tall,hood_style)):
                spec["planning_options"]={k:v for k,v in {"scope":scope,"zone_id":(selected or {}).get("zone_id"),
                    "wall_id":wall_id,"wall_range_mm":wall_range_mm,"skus":list(skus),"clear":list(clear),
                    "island_shapes":island_shapes,"island_functions":island_functions,"island_seating":island_seating,
                    "dining_mode":dining_mode,"dining_seats":seats,"display_tall":display_tall,"hood_style":hood_style}.items() if v is not None}
            if selected:
                spec["zone_id"]=selected["zone_id"]
            if wall_range_mm is not None:
                spec["wall_range_mm"]=list(wall_range_mm)
        for spec in specs:
            spec.update(review)
            if clear:
                spec["clear_objects"] = list(clear)
        area = self._kitchen_area(p0,zone_id) if scope == "kitchen" else []
        if scope == "space":
            area = [selected["polygon_m"]]
        for spec in specs if area else []:  # 그린 주방 영역: 벽 구간 제한·영역 밖 배치 제외 (service_layouts._try_spec)
            spec["area"] = area
        full, partial, why, failed, rejected = [], [], {}, [], []
        attempts = 0

        def try_plan(*args):
            nonlocal attempts
            if attempts >= trial_limit:
                return None, "선택한 조합의 추가 배치 검토가 필요해요"
            attempts += 1
            return self._plan_try(*args,rejected)

        # 아일랜드 변형만으로 한도를 다 쓰기 전에 전체 조합 재시도와 부분안 몫을 남긴다.
        trial_limit = MAX_PLAN_ATTEMPTS
        appliance_first = bool(selected and scope == "kitchen" and walls and not not_placed
                               and (furniture_review or kitchen_confirmation is not None or dining_required is not None or photo is not None))
        reserve = min(8, MAX_PLAN_ATTEMPTS // 12) if selected else 0
        recovery_budget = reserve if dining_mode != "island" else 0
        partial_budget = reserve if not furniture_review and len(self._app_skus(apps)) > 1 and not apps.get("extra") else 0
        recovered = False
        def recover():
            nonlocal recovered
            recovered = True
            for alternative in self._recovery_specs(failed, context["wall_options"]):
                if attempts >= trial_limit:
                    break
                got, err = try_plan(room, p0, alternative, apps)
                if got:
                    full.append(self._plan_cand(room, got, apps, [], existing, wall_id))
                elif err and any(a["sku"] in err for a in apps.get("extra") or []):
                    why[alternative["layout"]] = err

        # 기본 벽면 배치가 모서리에서 걸리면 아일랜드의 모든 변형보다 먼저 여백을 바꿔 본다.
        broad = scope == "kitchen" and selected and len(island_shapes or []) > 1 and dining_mode != "island"
        for spec in specs:
            if broad and not recovered and not full and failed and spec["layout"] in ("island", "peninsula"):
                trial_limit = min(MAX_PLAN_ATTEMPTS - partial_budget, attempts + recovery_budget)
                recover()
                trial_limit = MAX_PLAN_ATTEMPTS
            if broad and recovered and len(full) >= 3 and attempts >= 32:
                break
            if not full and attempts >= MAX_PLAN_ATTEMPTS - recovery_budget - partial_budget - (APPLIANCE_FIRST_BUDGET if appliance_first else 0):
                break
            if attempts >= MAX_PLAN_ATTEMPTS:
                break
            if spec.get("appliance_only") and not apps.get("extra"):
                continue
            got, err = try_plan(room, p0, spec, apps)
            if got:
                full.append(self._plan_cand(room, got, apps, [], existing, wall_id))
                if spec.get("appliance_only"):
                    break
                continue
            why.setdefault(spec["layout"], err)
            failed.append((spec, err))
        base_tried = attempts
        if not full:
            trial_limit -= partial_budget
        if not full and scope == "kitchen":
            if appliance_first:
                trial_limit = min(trial_limit - APPLIANCE_FIRST_BUDGET, attempts + recovery_budget)
            recover()
        have = {c["id"] for c in full}
        if full:
            trial_limit = MAX_PLAN_ATTEMPTS
        for spec in self._variant_specs(specs, full, apps, priority) if scope == "kitchen" else []:
            if attempts >= trial_limit:
                break
            got, _ = try_plan(room, p0, spec, apps)
            c = self._plan_cand(room, got, apps, [], existing, wall_id) if got else None
            if c and c["id"] not in have:
                have.add(c["id"])
                full.append(c)
        full, partial, work, blocked = self._plan_home(room, p0, full, partial, why, construction)
        dining_alternatives, appliance_problems, appliance_limited = [], [], False
        if appliance_first:
            template = {"scope": "kitchen", "zone_id": selected["zone_id"], "area": area,
                        "requested_skus": list(skus), "conditions_revision": revision, "dining_mode": "none",
                        "dining_seats": seats, "clear_objects": clear, **photo_options, **review}
            if reuse_ids is not None:
                template["reuse_ids"] = list(reuse_ids)
        if not full and appliance_first:
            trial_limit = MAX_PLAN_ATTEMPTS
            groups, changed_dining, appliance_problems, appliance_limited = self._appliance_first(
                room, p0, template, apps, walls, dining_mode, dining_required is not False,
                lambda spec: try_plan(room, p0, spec, apps))
            for group, target in ((groups, full), (changed_dining, dining_alternatives)):
                for got, omitted_dining in group:
                    c = self._plan_cand(room, got, apps, [], existing, wall_id)
                    c["notes"].insert(0, "선택한 가전 전체와 필수 장·작업대를 배치했어요")
                    if omitted_dining:
                        c["notes"].append("식사 자리를 확보할 수 없어 별도 공간을 써야 해요")
                    if not any(w.get("optional_uppers") for w in got["spec"]["walls"]):
                        c["notes"].append("후드 외 상부장과 추가 키큰장은 생략했어요")
                    else:
                        c["notes"].append("가전 공간을 확보하기 위해 추가 키큰장은 생략했어요")
                    if ref:
                        if (ref.layoutPreferences.primary in ("island", "peninsula")
                                or ref.functionalZonePreferences.island_role not in ("unknown", "none")):
                            c["notes"].append("선택 가전의 설치·개폐 공간을 확보하기 위해 사진의 아일랜드·반도 구성을 생략했어요")
                        else:
                            c["notes"].append("선택 가전의 설치 공간을 우선해 사진의 추가 가구 구성을 줄였어요")
                    target.append(c)
            full, _, new_work, new_blocked = self._plan_home(room, p0, full, [], why, construction)
            dining_alternatives, _, _, _ = self._plan_home(room, p0, dining_alternatives, [], why, construction)
            work.extend(new_work)
            blocked += new_blocked
        cleared = []
        furniture_limited = False
        if furniture_review and appliance_first:
            from .service_furniture_review import compare_rearrangements, review_search
            def try_review(spec):
                nonlocal attempts
                attempts += 1
                return self._plan_try(room, p0, spec, apps)

            by_id = review_items(self, room, p0, area[0], keep_objects)
            if full and not photo_mode:
                bases = sorted(full, key=lambda c: c["assessment"]["rank_key"])
                moving = compare_rearrangements(self, room, p0, bases, by_id, lambda spec: try_review(spec)[0])
                hiding = None
            elif not full:
                moving, hiding, furniture_limited = review_search(self, room, p0, template, apps, walls, failed, try_review)
            else:
                moving = hiding = None
            if moving or hiding:
                got = moving or hiding
                storage_limit = attempts + APPLIANCE_FIRST_BUDGET // 2

                def try_storage(spec):
                    if attempts >= storage_limit:
                        return None, None
                    return try_review(spec)

                if got["spec"].get("appliance_first"):
                    got = self._optional_plan_storage(got, got, try_storage)
                candidate = self._plan_cand(room, got, apps, [], existing, wall_id)
                moves = []
                for m in got["spec"].get("furniture_moves", []):
                    item = by_id[m["object_id"]]
                    pose = item["body"]
                    original_yaw = pose["yaw"] if item["placement"] else item["source"].yaw_rad
                    yaw = m.get("yaw_rad", original_yaw)
                    moves.append({**m, "label": item["label"], "yaw_rad": yaw,
                                  "distance_m": round(math.dist(pose["xz"], m["center_xz"]), 3),
                                  "turned": abs(math.remainder(yaw - original_yaw, math.tau)) > .001})
                hide = [{"object_id": i, "label": by_id[i]["label"]} for i in got["spec"].get("furniture_hide", [])]
                candidate["furniture_changes"] = {"moves": moves, "hide": hide}
                if hide:
                    candidate["clears"] = [{"id": i["object_id"], "label": i["label"]} for i in hide]
                changed = moves or hide
                if changed:
                    what = self._count_ko([item["label"] for item in changed])
                    action = "옮기면" if moves else "치우면"
                    text = f"{what}{self._eul(what)} 옮긴 배치예요" if full else f"{what}{self._eul(what)} {action} 선택한 가전 {len(skus)}대를 모두 넣을 수 있어요"
                    candidate["notes"].insert(0, text)
                viable, _, other_work, other_blocked = self._plan_home(room, p0, [candidate], [], why, construction)
                if hide:
                    cleared.extend(viable)
                else:
                    full.extend(viable)
                work.extend(other_work)
                blocked += other_blocked
        if scope == "kitchen" and not furniture_review:  # 스캔 가구를 치우면 되는 안 (기본 안이 서로 다른 형태 3개가 안 될 때만)
            have = {c["layout"] for c in full}
            names = {o.object_id: OBJECT_KO.get(o.category, o.category) for o in room.objects}
            for got, need in self._clear_plans(room, p0, [sp for sp, _ in failed], apps, clear, have, try_plan):
                c = self._plan_cand(room, got, apps, [], existing, wall_id)
                c["clears"] = [{"id": o.object_id, "label": names[o.object_id]} for o in need]
                what = self._count_ko([x["label"] for x in c["clears"]])
                c["notes"] = [f"스캔한 {what}{self._eul(what)} 치우면 되는 안이에요"] + c["notes"]
                cleared.append(c)
            cleared, _, _, blocked_clear = self._plan_home(room, p0, cleared, [], why, "utilities")
            blocked += blocked_clear
        # 전체 배치가 가능한데도 모든 제품 제외 조합을 계산하지 않는다.
        if not furniture_review and not full and not dining_alternatives and not apps.get("extra"):
            trial_limit = MAX_PLAN_ATTEMPTS
            for spec, err in failed:
                if attempts >= MAX_PLAN_ATTEMPTS:
                    break
                for got2, a2, un in self._plan_partial(room, p0, spec, apps, err, try_plan):
                    partial.append(self._plan_cand(room, got2, a2, un, existing, wall_id))
            _, partial, _, blocked_part = self._plan_home(room, p0, [], partial, why, construction)
            blocked += blocked_part
        if furniture_review:
            for candidate in full + work + cleared + dining_alternatives:
                self._review_summary(p0, candidate, reviewed_furniture, held_existing, selected)
        top = max((c["_m"]["storage_l"] for c in full + partial + work + cleared), default=0)
        for c in full + partial + work + cleared + dining_alternatives:
            c["score"] = score(c["_m"], {"storage_l": top})
            if c.get("assessment"):
                c["score"]["total"]=None
                c["score"]["ranking"]="installation_movement_aesthetics"
        if furniture_review and not photo_mode:
            # 설치·통로·동선·수납이 비슷하면 기존 물건을 덜 옮기는 안이 앞 (plan_select.order_key)
            from .kitchen_rearrange import with_moves_rank
            for c in full + cleared:
                with_moves_rank(c)
        if not_placed:
            full=[]  # 지원하지 못한 추가 수량을 누락한 후보를 정상 추천하지 않는다.
        if scope == "kitchen":
            from recommender.kitchen_layout_patterns import match
            for candidate in full + work + cleared + dining_alternatives:
                candidate["layout_reference"] = match(candidate)
        if layout_reference is not None:
            for c in full + work + cleared + dining_alternatives:
                plans = [plan for _, plan in c["_res"]["plans"]]
                worktops = [plan["finishes"]["countertops"] for plan in plans if plan["finishes"]["countertops"]]
                c["_reference_joins"] = {
                    "continuous": bool(worktops) and all(len(run) == 1 for run in worktops),
                    "corner": c["layout"] in ("l", "u") and any(wall.get("corner") for wall in c["spec"]["walls"]),
                }
                layout_match = style_ref.layout_similarity(layout_reference, c)
                material_rows = c.pop("_photo_materials", [])
                weight = sum(row["weight"] for row in material_rows)
                finish_match = sum(row["score"] * row["weight"] for row in material_rows) / weight if weight else 0.
                c["_photo_match"] = {"score": round(layout_match + .75 * finish_match, 4),
                                     "materials": material_rows, "layout": round(layout_match, 4)}
        if photo:
            for c in full:
                c["notes"].insert(0, f"선택한 가전 {len(skus)}대 모두 포함")
        chosen, top_count = self._plan_top(full, self._plan_pick(full), priority, construction)
        part = pick(partial, n=2)
        note = None
        if not chosen and cleared and furniture_review:
            note = f"기존 가구를 치우면 선택한 가전 {len(skus)}대를 모두 넣을 수 있어요."
        elif not chosen:
            names = ", ".join(self._plan_name(s) for _, s in self._app_skus(apps)) or ", ".join(skus)
            first = next((v for v in why.values() if v), None)
            lead = "탐색 한도 안에서 모든 가전을 놓을 안을 찾지 못했어요" if appliance_limited else (
                "검토한 구간에서 선택한 가전을 모두 놓을 배치안을 찾지 못했어요" if appliance_first else
                f"고른 가전({names})을 이 {'벽' if scope == 'wall' else '주방'}에 한꺼번에 놓을 자리가 없어요")
            note = (lead
                    + (f". {first}" if first else "") + ". 벽·범위·가전 선택을 바꿔 보세요"
                    + (". 가구를 치우면 되는 안은 아래에 따로 있어요" if cleared else "")
                    + (". 일부만 넣은 안은 아래에 따로 있어요" if part else ""))
        elif len(chosen) < 3:
            note = "이 공간에서 서로 다른 배치안은 이것뿐이에요. 억지로 더 만들지 않았어요"
        if work:
            note = (note + ". " if note else "") + f"기존 연결점을 그대로 쓴다고 하셔서, 공사가 필요한 안 {len(work)}개는 기본 추천에서 뺐어요"
        conflicts = None
        if not chosen and not (cleared and furniture_review):
            conflicts = plan_select.conflicts(
                scope=scope, appliances=[self._plan_name(s) for s in skus], why=[v for v in why.values() if v],
                partial=[[self._plan_name(x["sku"]) for x in c["unplaced"]] for c in part], work=len(work), cleared=len(cleared),
                blocked=blocked, construction=construction, walls_limited=scope == "kitchen" and set(walls) != set(auto))
        adjustments = []
        if (not chosen and not part and not work and not cleared and not dining_alternatives) or not_placed:
            adjustments.append({
                "id": "adjustment-review", "kind": "adjustment", "layout_ko": "선택한 가전 유지 · 조건 조정안",
                "wall_id": wall_id, "requested_skus": list(skus), "spec": None,
                "can_preview": False, "can_apply": False,
                "blocking": list(dict.fromkeys([x["why"] for x in not_placed] + [v for v in why.values() if v]))
                    or ["현재 공간과 선택한 조합의 추가 확인이 필요해요"],
                "actions": ["벽의 유효 길이·문과 앞쪽 장애물을 확인해 주세요",
                            "다른 벽·주방 전체 범위 또는 제품 조합을 비교해 주세요",
                            "가구·설비 수정이 필요한지 확인한 뒤 다시 계산해 주세요"],
            })
        if selected and kitchen_confirmation is not None:
            from .ai_products import CATEGORY_KO
            registered = {o.get("sku") or o.get("model") or CATEGORY_KO.get(o["category"], "가전")
                          for o in (p0["scene_state"].get("home") or {}).get("owned", [])
                          if o.get("confirmed_zone_id") == selected["zone_id"] and o.get("keep") and not o.get("place")}
            for candidate in chosen + part + work + cleared + dining_alternatives:
                candidate["site_checks"] = [f"등록한 기존 {label}의 현재 위치 실측 필요" for label in sorted(registered)]
        appliance_choice = None
        if offer_appliance_replacement and furniture_review and appliance_first and check is not None and not chosen and not cleared:
            from .kitchen_appliance_choice import compare_existing
            reasons = list(dict.fromkeys([v for v in why.values() if v] + [p["reason"] for p in appliance_problems]))
            appliance_choice, extra_attempts = compare_existing(
                self, room, p0, selected, template, walls, skus, existing, wall_id,
                kitchen_confirmation, construction, reasons, reviewed_furniture, held_existing)
            attempts += extra_attempts
        blocks = {}
        for c in cleared:
            for x in c["clears"]:
                blocks[x["id"]] = blocks.get(x["id"], 0) + 1
        return {**context,"scope": scope, "wall_id": wall_id, "walls_allowed": walls, "walls_from": how, "walls_auto": auto, "apps": apps,
                "clear": clear, "clear_plans": [self._plan_out(c) for c in cleared],
                "items": self._area_items(room, p0, walls, clear, blocks) if scope == "kitchen" else [],
                "not_placed": not_placed, "candidates": [self._plan_out(c) for c in chosen], "top_count": top_count,
                "conditions": {"construction": construction, "priority": priority}, "conflicts": conflicts,
                "partial": [{**self._plan_out(c),"can_preview":False,"can_apply":False} for c in part], "tried": base_tried, "note": note,
                "attempts": attempts, "search_limited": furniture_limited or appliance_limited or base_tried < len(specs) or attempts >= MAX_PLAN_ATTEMPTS,
                **({"furniture_search_limited": furniture_limited, "furniture_items": reviewed_furniture,
                    "held_existing": held_existing} if furniture_review else {}),
                "appliance_search_limited": appliance_limited,
                **({"appliance_choice": appliance_choice} if appliance_choice else {}),
                "appliance_problems": appliance_problems[:12] if not chosen else [],
                "dining_alternatives": [{**self._plan_out(c), "can_apply": False} for c in dining_alternatives],
                "adjustments": adjustments,
                "rejected":rejected,
                "work_plans": [self._plan_out(c) for c in pick(work, n=2)], "blocked_by_owned": blocked,
                "excluded": [{"layout": k, "layout_ko": LAYOUT_KO[k], "why": v} for k, v in why.items()
                             if v and k not in {c["layout"] for c in chosen}]}

    def _plan_home(self, room, p0: dict, full: list[dict], partial: list[dict], why: dict, construction: str | None = None):
        """우리 집 정보로 배치안을 나눈다: 설비 활용안/공사 검토안 문구, 유지 가전과 겹치는 안은 빼고,
        '기존 연결점 그대로'를 고른 집은 공사가 필요한 안을 기본 추천(candidates)에서 뺀다 (work_plans로 따로)."""
        keep_full, keep_part, work, blocked = [], [], [], 0
        for group, out in ((full, keep_full), (partial, keep_part)):
            for c in group:
                notes, hidden, hit = self._plan_home_notes(room, p0, c, construction)
                c["notes"] = c["notes"] + notes
                if hit:
                    blocked += 1
                    why.setdefault(c["layout"], "현재 위치를 유지하는 기존 가전과 겹쳐요")
                elif hidden and group is full:
                    work.append(c)
                else:
                    out.append(c)
        return keep_full, keep_part, work, blocked

    @staticmethod
    def _count_ko(labels: list[str]) -> str:
        """['수납장', '수납장', '거실장'] → '수납장 2개, 거실장'"""
        n = {}
        for x in labels:
            n[x] = n.get(x, 0) + 1
        return ", ".join(f"{k} {v}개" if v > 1 else k for k, v in n.items())

    @staticmethod
    def _eul(word: str) -> str:
        last = ord(word[-1]) - 0xAC00 if word else -1
        return "을" if 0 <= last < 11172 and last % 28 else "를"

    def _plan_name(self, sku: str) -> str:
        try:
            return self.catalog.get(sku).name
        except Exception:
            return sku

    def _plan_cand(self, room, got: dict, apps: dict, unplaced: list[dict], existing: dict, wall_id: str) -> dict:
        res, q, spec = got["res"], got["q"], got["spec"]
        ws = [w["wall_id"] for w in spec["walls"]]
        num = {w.wall_id: i + 1 for i, w in enumerate(room.walls)}
        replaces = [{"wall_id": w, "label": f"벽 {num[w]}의 기존 장 {existing[w]}개를 새 배치로 바꿔요"}
                    for w in ws if w != wall_id and existing.get(w)]
        notes = ([f"고른 벽(벽 {num[wall_id]})의 기존 장 {existing[wall_id]}개는 새 배치로 바뀌어요"] if existing.get(wall_id) else []) \
            + (["냉장고 옆에 키큰 팬트리를 더했어요"] if spec.get("pantry") else [])
        if any(w.get("dw_first") for w in spec["walls"]):
            notes.append("싱크대의 다른 쪽 옆에 식기세척기를 둔 안이에요")
        if spec.get("storage_split"):
            notes.append("냉장고류를 두 벽에 나눠 둔 안이에요 (한 벽에 다 들어가지 않거나 조리 쪽을 넓게 쓰고 싶을 때)")
        # The same geometry keeps the same deterministic tie-breaker when only painted.
        paint_fields = {"photo_materials", "photo_floor_kind", "area_finishes", "preserve_finishes", "design_profile_id"}
        recipe = {k: v for k, v in spec.items() if k not in paint_fields} if spec.get("photo_materials") else spec
        sid = hashlib.sha1(json.dumps([recipe, apps], sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:10]
        from collections import Counter
        from recommender.cabinet import KINDS
        from .service_home import CAT_KO
        owned = self._candidate_placements(q,spec)
        photo_materials = []
        if spec.get("photo_materials") and not spec.get("design_profile_id"):
            from recommender.style_ref import Materials
            zone = self._selected_kitchen_zone(q, spec["zone_id"])
            material = Materials.model_validate(spec["photo_materials"])
            photo_materials = self._photo_candidate_materials(
                q, zone, material, spec.get("area_finishes") or {}, spec.get("photo_floor_kind"))
        moved, new = [], []
        for x in owned:  # 장에 넣은 가전: 이미 놓여 있던 것을 옮겼는지(cab_made=False), 새로 놓는지
            cat = self._cat(x.get("sku"))
            if not x.get("cab") and (cat in SLOT_OF_CAT or x.get("planned_extra")
                                     or (x.get("in_cab") and self._built_in_oven(x))):
                (new if x.get("cab_made", True) else moved).append(f"{CAT_KO.get(cat, '가전')} ({self._plan_name(x['sku'])})")
        furniture=Counter((x["cab"]["kind"],x["cab"]["parts"].get("style", ""),x["cab"].get("preset", ""))
                          for x in owned if x.get("cab"))
        furniture=[{"kind":kind,"style":style,"preset":preset,"count":n,
                    "label":("하단 오픈 니치 상부장" if style=="niche" else "가전 니치 키큰장" if style=="homecafe"
                             else "인출식 팬트리" if style=="pullout" else "서랍 하부장" if style in ("drawer","drawers") else KINDS[kind]["label"])}
                   for (kind,style,preset),n in sorted(furniture.items())]
        return {"id": f"plan_{sid}", "spec": spec, "layout": spec["layout"], "walls": spec["walls"], "island": res["island"],
                "pantry": bool(spec.get("pantry")), "blocking": [], "modules": sum(len(pl["modules"]) for _, pl in res["plans"]),
                "apps": apps, "unplaced": unplaced, "replaces": replaces, "notes": notes, "_m": self._metrics(room, q, res), "_res": res,
                "_apps": {"moved": moved, "new": new},
                "_photo_materials": photo_materials,
                "_extra_placements": [x for x in owned if x.get("planned_extra")],
                **({"_review_placed": owned} if spec.get("furniture_review") else {}),
                "_walls": [{"wall_id": wid, "modules": [{"role": m["role"], "tier": m["tier"], "sku": m.get("sku")}
                                                        for m in sorted(pl["modules"], key=lambda m: m["s0"])]} for wid, pl in res["plans"]],
                "assessment":res.get("assessment"),"furniture":furniture,
                "reference_result":copy.deepcopy(res.get("reference_result") or {}),
                "generated_design_report":copy.deepcopy(res.get("generated_design_report")),
                "dining_reservation":copy.deepcopy((q["scene_state"].get("kitchen_assembly") or {}).get("dining_reservation")),
                "composition":[pl["composition"] for _,pl in res["plans"] if pl.get("composition")]}

    def _review_summary(self, original, candidate, furniture, held, zone):
        from .service_area_design import inside_placement
        previous = {p["placement_id"]: p for p in original["scene_state"]["placements"]}
        fixed = {p["id"]: p["reason"] for p in held}
        changes = candidate.get("furniture_changes") or {}
        moved = [{**row, "id": row["object_id"], "kind": "furniture"} for row in changes.get("moves", [])]
        changed = {p["id"] for p in moved} | {p["object_id"] for p in changes.get("hide", [])}
        changed.update(candidate["spec"].get("clear_objects") or ())
        replacement = candidate["spec"].get("replace_appliance")
        if replacement:
            changed.add(replacement["id"])
        kept = [{**p, "kind": "furniture"} for p in furniture if p["id"] not in changed]
        added = []
        for p in candidate.pop("_review_placed", []):
            ident, sku = p["placement_id"], p["sku"]
            if p.get("cab"):
                if ident not in previous:
                    added.append({"id": ident, "kind": "built_in", "label": self._label(p)})
                continue
            category = self._cat(sku)
            if not category or str(sku).startswith("decor:"):
                continue
            row = {"id": ident, "sku": sku, "kind": "appliance", "label": self._plan_name(sku)}
            if ident not in previous:
                added.append(row)
                continue
            old = previous[ident]
            distance = math.dist(old["center_xz"], p["center_xz"])
            delta = abs(math.remainder((p.get("yaw_rad") or 0) - (old.get("yaw_rad") or 0), math.tau))
            if distance > .001 or delta > .001:
                moved.append({**row, "center_xz": p["center_xz"], "distance_m": round(distance, 3), "turned": delta > .001})
                changed.add(ident)
        for ident, old in previous.items():
            sku = old["sku"]
            if (ident in changed or old.get("cab") or not self._cat(sku)
                    or str(sku).startswith("decor:") or not inside_placement(old, zone["polygon_m"])):
                continue
            row = {"id": ident, "sku": sku, "kind": "appliance", "label": self._plan_name(sku)}
            if ident in fixed:
                row["reason"] = fixed[ident]
            kept.append(row)
        checks = list(fixed.values()) + [f"{item['label']}: 이동 전 회전 공간 확인 필요" for item in moved
                                       if item["kind"] == "furniture" and item.get("turned")]
        candidate["rearrangement"] = {"moved": moved, "kept": kept, "added": added, "checks": checks}

    @staticmethod
    def _plan_pick(full: list[dict]) -> list[dict]:
        """서로 다른 배치안 최대 4개. 기존 세트를 바꾸는 안만 뽑혔으면 안 바꾸는 안을 하나 넣고, 그 반대도 (둘 다 보여 준다)."""
        if any(c.get("assessment") for c in full):
            from recommender import plan_select
            ordered = (sorted(full, key=plan_select.order_key) if any(c.get("_photo_match") for c in full)
                       else pick(full, n=len(full)))
            # Keep the best representative of each feasible shape/function so a
            # large number of furniture variants cannot hide an entire option.
            representatives={}
            for c in ordered:
                spec = c["spec"]
                shape = (c["layout"], spec.get("island_function"), spec.get("island_shape"),
                         _galley_has_storage_wall(spec))
                representatives.setdefault(shape, c["id"])
            maximum=24 if any(c["spec"].get("island_shape") for c in full) else 16
            ids=set(list(representatives.values())[:maximum])
            for variant in ("generous","standard","compact"):
                for c in ordered:
                    if len(ids)>=maximum:break
                    if c["spec"].get("island_variant")==variant:ids.add(c["id"])
            for c in ordered:
                if len(ids)>=maximum:
                    break
                ids.add(c["id"])
            return [c for c in ordered if c["id"] in ids]
        chosen = pick(full)
        for want in (False, True):
            if any(bool(c["replaces"]) == want for c in chosen):
                continue
            alt = pick([c for c in full if bool(c["replaces"]) == want], n=1)
            if alt:
                chosen = (chosen if len(chosen) < 4 else chosen[:-1]) + alt
        return chosen

    @staticmethod
    def _plan_top(full: list[dict], chosen: list[dict], priority: str | None, construction: str | None) -> tuple[list[dict], int]:
        """처음에 보일 안(최대 3개, 역할 이름)을 앞에 두고 나머지는 그 뒤에. 돌려줌: (전체, 앞에 보일 수).
        앞 3개는 모양이 같은 안을 지우기 전 전체에서 고른다 (_plan_pick이 16개로 줄일 때 설비 유지안이 빠질 수 있어서)."""
        from recommender import plan_select
        pool = pick(full, n=len(full)) if any(c.get("assessment") for c in full) else list(chosen)
        prefer = [c for c in pool if not c["replaces"]] if construction == "keep" else pool  # 그대로 두기로 했으면 기존 장을 바꾸는 안은 뒤로
        settled = construction in ("keep", "furniture")  # 설비를 그대로 쓰기로 했으면 표시한 기존 설비를 쓰는 안을 먼저
        eligible = prefer or pool
        # Keep the default recommendations when they fit; the storage-wall galley is an additional option.
        primary = [c for c in eligible if c.get("_photo_match") or not _galley_has_storage_wall(c["spec"])]
        ordered, n = plan_select.choose(primary or eligible, priority, settled=settled)
        top = ordered[:n]
        shown, keep = {c["id"] for c in top}, {c["id"] for c in chosen}
        rest = sorted((c for c in pool if c["id"] in keep and c["id"] not in shown), key=lambda c: plan_select.order_key(c, priority, settled))
        return top + rest, n

    @staticmethod
    def _variant_specs(specs: list[dict], full: list[dict], apps: dict, priority: str | None) -> list[dict]:
        """가전 순서만 바꾼 후보 (docs/hauni-flow/LAYOUT_PLAN.md 5-3). 벽과 놓는 가전은 기본 후보와 같다.
        - 보관 구역 분리: 냉장고류가 2대 이상이면 첫 한 대만 두고 나머지를 다른 벽(ㄱ자 조리 벽의 코너 반대쪽 끝, 11자 맞은편)으로.
          붙여 두는 안이 기본이고 같은 조건이면 뒤에 둔다 (plan_select.order_key).
        - 식세기 좌우: 통과한 안 가운데 앞선 것부터, 싱크와 식세기가 같은 벽에 있으면 식세기를 싱크 반대쪽 옆에."""
        from recommender import plan_select
        out, seen = [], set()

        def add(spec):
            key = json.dumps(spec, sort_keys=True, ensure_ascii=False)
            if key not in seen:
                seen.add(key)
                out.append(spec)
        n = len(apps.get("fridges") or [])
        for spec in specs if n >= 2 else []:
            tall = [w for w in spec["walls"] if "tall" in w["roles"]]
            rest = [w for w in spec["walls"] if "tall" not in w["roles"]]
            if (spec["layout"] not in ("l", "galley") or spec.get("pantry") or _galley_has_storage_wall(spec)
                    or len(tall) != 1 or len(rest) != 1 or len(out) >= MAX_SPLIT_SPECS):
                continue
            s = copy.deepcopy(spec)
            a, b = (next(w for w in s["walls"] if ("tall" in w["roles"]) == want) for want in (True, False))
            a["fridges"], b["fridges"], b["roles"] = [0], list(range(1, n)), ["tall"] + b["roles"]
            corner = next(iter(b.get("corner") or {}), None)
            b["tall_side"] = {"l": "r", "r": "l"}.get(corner, b.get("tall_side"))
            s["storage_split"] = True
            add(s)
        from recommender.kitchen_layout_patterns import uses_cooktop_first

        flips = 0
        for c in sorted(full, key=lambda c: (_galley_has_storage_wall(c["spec"]),
                                             uses_cooktop_first(c["spec"]),
                                             plan_select.order_key(c, priority))) if apps.get("dishwasher") else []:
            s = copy.deepcopy(c["spec"])
            w = next((w for w in s["walls"] if {"sink", "dishwasher"} <= set(w["roles"]) and not w.get("dw_first")), None)
            if w is None or flips >= MAX_DW_FLIPS:
                continue
            w["dw_first"] = True
            before = len(out)
            add(s)
            flips += len(out) - before
        return out

    @staticmethod
    def _plan_changes(c: dict) -> dict:
        """이 안을 고르면 바뀌는 것 네 가지 + 그대로 두는 것. 모두 계산 결과에서 가져온다."""
        home, apps = c.get("_home") or {}, c.get("_apps") or {}
        made = ", ".join(f"{f['label']} {f['count']}개" for f in c.get("furniture") or [])
        fixed = ((c.get("assessment") or {}).get("movement") or {}).get("fixed_points") or []
        return {"moved": list(apps.get("moved") or []) + [f"{x}: 이 안을 쓰려면 다른 자리로 옮겨야 해요" for x in home.get("moves") or []],
                "new": list(apps.get("new") or []),
                "furniture": ([f"새 가구: {made}"] if made else []) + [x["label"] for x in c.get("replaces") or []]
                             + [f"스캔한 {x['label']} 치우기" for x in c.get("clears") or []],
                "utilities": list(home.get("works") or []),
                "kept": [x["label"] for x in fixed]}

    def _plan_out(self, c: dict) -> dict:
        from recommender import plan_select
        res = c["_res"]
        facts = plan_select.facts(c)
        checks = sorted(set(c.get("site_checks", [])) | set((c.get("rearrangement") or {}).get("checks", []))
                        | {i["label"] for r in res["reports"] for i in r["issues"] if i["level"] == "check"}
                        | {f"{f['label']}: {f['summary']}" for r in res["reports"] for f in r["fit"] if f["verdict"] in ("unknown", "conditional")})
        function=(c["spec"].get("island_function"))
        name=LAYOUT_KO[c["layout"]]+(" · "+{"storage":"작업·수납형","sink":"싱크·식기세척기형","cooktop":"인덕션형","mixed":"싱크·인덕션 복합형"}[function] if function else "")
        name += " · 맞은편 가전장" if _galley_has_storage_wall(c["spec"]) else ""
        name += " · 보관 구역 분리" if c["spec"].get("storage_split") else ""
        if c["spec"].get("appliance_only"):
            name = "선택 가전 배치"
        reference = None
        if c["spec"].get("reference_id"):
            from recommender import style_ref
            reference = style_ref.describe(self._ref(c["spec"]["reference_id"],c["spec"].get("reference")))
        return {"id": c["id"], "type": c.get("type"), "type_ko": c.get("type_ko"), "layout": c["layout"], "layout_ko": name,
                "spec": c["spec"], "apps": c["apps"], "score": c["score"], "checks": checks, "island": c["island"],
                "unplaced": c["unplaced"], "replaces": c["replaces"], "notes": c["notes"], "clears": c.get("clears", []),
                "furniture":c.get("furniture",[]),"composition":c.get("composition",[]),
                **({"furniture_changes": c["furniture_changes"]} if c.get("furniture_changes") else {}),
                **({"rearrangement": c["rearrangement"]} if c.get("rearrangement") else {}),
                "reference":reference,"reference_result":copy.deepcopy(c.get("reference_result") or {}),
                "generated_design_report":copy.deepcopy(c.get("generated_design_report")),
                **({"layout_reference": c["layout_reference"]} if c.get("layout_reference") else {}),
                **({"photo_match": c["_photo_match"]} if c.get("_photo_match") else {}),
                "assessment":c.get("assessment"),"can_preview":True,"can_apply":not bool(c["unplaced"]),
                "pick": c.get("pick"), "facts": facts, "advice": plan_select.advice(facts), "changes": self._plan_changes(c),
                "dining_reservation":copy.deepcopy(c.get("dining_reservation")),
                "walls": [{"wall_id": wid, "roles": w["roles"], "fill_rate": pl["fill_rate"],
                           "modules": [{"role": m["role"], "w": m["w"], "tier": m["tier"], "sku": m.get("sku")} for m in pl["modules"]]}
                          for (wid, pl), w in zip(res["plans"], c["spec"]["walls"])]}
