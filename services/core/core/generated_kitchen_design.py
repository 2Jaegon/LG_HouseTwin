"""Validated model-authored kitchen designs, independent of registered theme profiles."""
from __future__ import annotations

import copy
import hashlib
import json
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from recommender import cabinet, kitchen_palette


class StrictDesign(BaseModel):
    model_config = ConfigDict(extra="forbid")


class FinishSlots(StrictDesign):
    front: str | None = None
    side: str | None = None
    body: str | None = None
    top: str | None = None
    handle: str | None = None


class Tint(StrictDesign):
    hex: str = Field(pattern=r"^#[0-9A-Fa-f]{6}$")
    grain: Literal["h", "v", "diag"] | None = None
    pattern: Literal["fine", "medium", "bold"] | None = None
    detail_hex: str | None = Field(None, pattern=r"^#[0-9A-Fa-f]{6}$")


class Tints(StrictDesign):
    front: Tint | None = None
    side: Tint | None = None
    body: Tint | None = None
    top: Tint | None = None


class VisualParts(StrictDesign):
    door_profile: Literal["flat", "shaker"] | None = None


class Surface(StrictDesign):
    finish: FinishSlots
    finish_tints: Tints | None = None
    parts: VisualParts | None = None
    glass: str | None = None


class Groups(StrictDesign):
    upper: Surface | None = None
    lower: Surface | None = None
    tall: Surface | None = None
    island: Surface | None = None
    counter: Surface | None = None
    island_counter: Surface | None = None


class Composition(StrictDesign):
    lower: Literal["mixed", "drawers", "doors"]
    upper: Literal["closed", "glass_mixed", "niche_mixed", "open", "none"]
    pantry: Literal["off", "prefer"]
    display_tall: Literal["off", "prefer"]
    hood_style: Literal["hidden", "chimney"]
    appliance_niche: Literal["off", "prefer"] = "off"


class Lighting(StrictDesign):
    under_cabinet: bool = False
    display_internal: bool = False


class GeneratedDesign(StrictDesign):
    label: str = Field(min_length=1, max_length=100)
    rationale: str = Field(min_length=1, max_length=600)
    composition: Composition
    groups: Groups
    lighting: Lighting


def clean_design(raw):
    design = GeneratedDesign.model_validate(raw).model_dump(exclude_none=True)
    if not design["groups"]:
        raise ValueError("생성 디자인에는 실제 적용할 부위별 마감이 필요해요")
    palette = cabinet.palette()
    for group, surface in design["groups"].items():
        finish = surface["finish"]
        if not finish:
            raise ValueError("생성 디자인의 마감 ID를 정해 주세요")
        for slot, value in finish.items():
            if value not in {row["id"] for row in palette[cabinet.FINISH_PARTS[slot]]}:
                raise ValueError(f"생성 디자인의 {slot} 마감이 등록된 재질에 없어요")
        if group in ("counter", "island_counter") and set(finish) - {"top"}:
            raise ValueError("상판에는 상판 마감만 지정해 주세요")
        for slot in surface.get("finish_tints", {}):
            if slot not in finish:
                raise ValueError("자유 색상을 적용할 재질 ID를 함께 정해 주세요")
        if surface.get("glass") and surface["glass"] not in {row["id"] for row in palette["glass"]}:
            raise ValueError("생성 디자인의 유리 재질이 없어요")
        if (surface.get("parts", {}).get("door_profile") == "shaker"
                and finish.get("handle") not in cabinet.MOULDED_HANDLES):
            raise ValueError("셰이커 도어에는 steel, black, brass 손잡이를 사용해 주세요")
    return design


def _group(item, island):
    kind = item["cab"]["kind"]
    if item["placement_id"] in island:
        return "island_counter" if kind == "counter" else "island"
    if kind == "counter":
        return "counter"
    tier = (item["cab"].get("run") or {}).get("tier") or cabinet.KINDS[kind].get("band")
    return kitchen_palette.group_of(kind, tier, item["cab"]["outer_mm"]["h"])


def _apply_appearance(service, item, cfg):
    validated = service._cab_cfg(cfg)
    # Generated ceiling vents, rear panels and installation voids belong to geometry, not the style edit.
    for key in ("finish", "parts"):
        item["cab"][key] = validated[key]
    for key in ("finish_tints", "glass"):
        if key in validated:
            item["cab"][key] = validated[key]
        else:
            item["cab"].pop(key, None)


def apply_design(service, room, project, spec, *, placement_ids=None, source_project=None, finish_only=False):
    if not isinstance(spec.get("zone_id"), str) or not spec["zone_id"].strip():
        raise ValueError("생성 디자인을 적용할 주방 영역이 필요해요")
    design = clean_design(spec["generated_design"])
    state = project["scene_state"]
    asm = state.get("kitchen_assembly") or {}
    owned = ([p for p in state["placements"] if p["placement_id"] in placement_ids]
             if placement_ids is not None else service._candidate_placements(project, spec))
    owned = [p for p in owned if p.get("cab")]
    island = set((asm.get("island") or {}).get("placement_ids") or [])
    if (asm.get("island") or {}).get("placement_id"):
        island.add(asm["island"]["placement_id"])
    applied, unavailable, checks = [], [], []
    preserve = set(spec.get("preserve_finishes") or [])
    ids = {p["placement_id"] for p in owned}
    kept = {}
    if preserve and source_project is not None and hasattr(service, "_profile_preserved_finishes"):
        zone = service._selected_kitchen_zone(project, spec.get("zone_id"))
        kept = service._profile_preserved_finishes(project, source_project, zone, ids, preserve)
    for item in owned:
        group = _group(item, island)
        surface = design["groups"].get(group) or {}
        top = design["groups"].get("island_counter" if group == "island" else "counter") if group in ("lower", "island") else None
        finish = {**surface.get("finish", {}), **(top or {}).get("finish", {})}
        cfg = copy.deepcopy(item["cab"])
        slots = {"front", "side", "body", "handle"} if "cabinet" in preserve else set()
        if "countertop" in preserve:
            slots.add("top")
        finish = {k: v for k, v in finish.items() if k not in slots}
        cfg["finish"] = {**cfg["finish"], **finish}
        tints = {**surface.get("finish_tints", {}), **(top or {}).get("finish_tints", {})}
        for slot in finish:
            cfg.setdefault("finish_tints", {}).pop(slot, None)
            if slot in tints:
                cfg["finish_tints"][slot] = {"id": cfg["finish"][slot], **tints[slot]}
        profile = surface.get("parts", {}).get("door_profile")
        if profile and "cabinet" not in preserve:
            if cfg["kind"] in cabinet.DOOR_PROFILE_KINDS and cfg["parts"].get("style") not in cabinet.NO_MOULDED_STYLES:
                cfg["parts"]["door_profile"] = profile
            else:
                unavailable.append(f"{cabinet.KINDS[cfg['kind']]['label']}: 도어 프레임은 이 구성에 적용하지 않아요")
        if surface.get("glass") and cabinet.KINDS[cfg["kind"]].get("glass") and "cabinet" not in preserve:
            cfg["glass"] = surface["glass"]
        if cfg["kind"] == "glass_tall" and "cabinet" not in preserve:
            cfg["parts"]["internal_light"] = design["lighting"]["display_internal"]
            if design["lighting"]["display_internal"]:
                cfg["parts"]["display"] = True
                applied.append("유리 진열장 내부 조명")
        _apply_appearance(service, item, cfg)
        if finish or profile:
            applied.append(f"{group}: 생성한 재질·색·도어·손잡이 조합")
    if room is not None and spec.get("photo_finish_samples"):
        from recommender.style_ref import CabinetPhotoSample
        samples = [CabinetPhotoSample.model_validate(sample).model_dump(exclude_none=True)
                   for sample in spec["photo_finish_samples"]]
        zone = service._selected_kitchen_zone(project, spec["zone_id"])
        members = {group: [ident for ident in rows if ident in ids]
                   for group, rows in service._profile_members(project, zone).items()}
        service._apply_profile_photo_samples(project, members, samples, preserve)
        applied.append("직접 확인한 사진 표본의 부위별 색·결 무늬")
    if kept:
        source_ids = ({i for rows in service._profile_members(source_project, zone).values() for i in rows}
                      if hasattr(service, "_profile_members") else ids)
        old = [p for p in source_project["scene_state"]["placements"] if p["placement_id"] in source_ids and p.get("cab")]
        for ident, finish in kept.items():
            item = next(p for p in owned if p["placement_id"] == ident)
            same = next((p for p in old if p["placement_id"] == ident), None)
            if same is None:
                same = next((p for p in old if all(p.get(k) == item.get(k) for k in ("center_xz", "yaw_rad", "size_m"))), None)
            sources = [same] if same else old
            if "cabinet" in preserve:
                sides = {p["cab"]["finish"].get("side") for p in sources} - {None}
                if len(sides) > 1:
                    raise ValueError("유지할 측판 마감이 여러 종류예요. 실제 마감을 먼저 골라 주세요")
                if sides:
                    finish["side"] = next(iter(sides))
            cfg = copy.deepcopy(item["cab"])
            cfg["finish"].update(finish)
            for slot, value in finish.items():
                if slot not in ("front", "top", "side", "body"):
                    continue
                options = [p["cab"].get("finish_tints", {}).get(slot) for p in sources if p["cab"]["finish"].get(slot) == value]
                distinct = {json.dumps(tint, sort_keys=True) for tint in options}
                if len(distinct) > 1:
                    raise ValueError("유지할 사용자 색상이 여러 종류예요. 새 장의 색상을 먼저 확인해 주세요")
                cfg.setdefault("finish_tints", {}).pop(slot, None)
                tint = options[0] if options else None
                if tint:
                    cfg["finish_tints"][slot] = copy.deepcopy(tint)
            _apply_appearance(service, item, cfg)
    if design["lighting"]["display_internal"] and not any(p["cab"]["kind"] == "glass_tall" for p in owned):
        unavailable.append("유리 진열장이 없어 내부 조명은 추가하지 않았어요")
    if room is not None:
        zone_id = spec.get("zone_id")
        lights = state.setdefault("ceiling_lights", [])
        lights[:] = [light for light in lights if not ("generated_design_zone" in light and light["generated_design_zone"] == zone_id)]
        if design["lighting"]["under_cabinet"]:
            supports = service._light_env(project, room)["supports"]
            upper_ids = {p["placement_id"] for p in owned if p["cab"]["kind"] in ("wall", "glass_wall", "hood_cab") and _group(p, island) == "upper"}
            hosts = [s for s in supports if s["id"] in upper_ids and s.get("kind") == "underside"]
            if not hosts:
                unavailable.append("하부등을 고정할 상부장이 없어 조명은 추가하지 않았어요")
            for host in hosts:
                if len(lights) >= 40:
                    unavailable.append("조명 40개 한도로 나머지 하부등은 추가하지 않았어요")
                    break
                item = next(p for p in owned if p["placement_id"] == host["id"])
                args = service._light_input({"model": "undercab1", "support_id": host["id"],
                    "center_xz": host["c"], "row_rad": host["yaw"], "length_mm": max(6, item["size_m"][0] * 1000 - 60), "on": True}, True)
                key = hashlib.sha256(f"{zone_id}:{host['id']}".encode()).hexdigest()[:16]
                light = {**args, "light_id": f"lt_generated_{key}", "place": "under_cabinet",
                         "generated_design_zone": zone_id, "installation_verified": False}
                result = service._solve_light(project, room, light)
                if not result["can_place"]:
                    unavailable.extend(i["label"] for i in result.get("issues", []) if i.get("level") == "no")
                    continue
                service._apply_light(light, result)
                lights.append(light)
                applied.append("상부장 하부 조명")
                checks.extend(i for i in result.get("issues", []) if i.get("level") == "check")
    report = {"label": design["label"], "rationale": design["rationale"], "applied": list(dict.fromkeys(applied)),
              "unavailable": list(dict.fromkeys(unavailable)), "checks": checks, "cabinet_ids": sorted(ids)}
    if asm:
        asm.setdefault("generated_designs_by_zone", {})[spec["zone_id"]] = copy.deepcopy(design)
        asm.get("design_profiles_by_zone", {}).pop(spec["zone_id"], None)
        if asm.get("design_profile_zone_id") == spec["zone_id"]:
            asm.pop("design_profile_id", None)
            asm.pop("design_profile_zone_id", None)
    return report
