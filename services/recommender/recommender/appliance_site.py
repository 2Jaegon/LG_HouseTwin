"""Exact-SKU site conditions layered on, never replacing, placement validation.

Inputs reuse install_answers[placement_id]: value/confirmed/verified_by.
Geometry is in metres, source criteria and measurements in millimetres.
Returned checks use feasibility.assess's public shape. A preview pose is never
accepted as a surveyed door path, documented kit mounting or hose specification.
"""
from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CONDITIONS = ROOT / "data/catalog/jiyeon_site_conditions.json"


@lru_cache(maxsize=1)
def load_site_conditions() -> dict:
    data = json.loads(CONDITIONS.read_text(encoding="utf-8"))
    extra = json.loads((ROOT / "data/catalog/appliance_site_conditions.json").read_text(encoding="utf-8"))
    data["sources"].update(extra["sources"])
    data["models"].update(extra["models"])
    return data


@lru_cache(maxsize=1)
def _catalog() -> dict:
    rows = json.loads((ROOT / "data/catalog/products.json").read_text(encoding="utf-8"))
    return {p["sku"]: p for p in rows["products"]}


@lru_cache(maxsize=1)
def _pairs() -> list:
    return json.loads((ROOT / "data/catalog/laundry_r6.json").read_text(encoding="utf-8")).get("pairs", [])


def _number(value) -> bool:
    return isinstance(value, (float, int)) and not isinstance(value, bool) and math.isfinite(value)


def evaluate_appliance_site(sku: str, *, base_m=None, clearance_mm: dict | None = None,
                            answers: dict | None = None, facts: dict | None = None) -> dict:
    """Evaluate exact-SKU rules. ``facts`` comes from saved laundry group metadata.

    Optional facts: mode, lower, upper, kit, answers_current. It is not an escape
    hatch for approving conditions. Unknown exact-model criteria stay pending.
    clearance_mm is current room geometry, not an arbitrary confirmation flag.
    """
    data = load_site_conditions()
    profile = data["models"].get(sku)
    if not profile:
        return {"supported": False, "status": "fit", "checks": [], "unknowns": [], "questions": []}
    answers = answers if isinstance(answers, dict) else {}
    facts = facts if isinstance(facts, dict) else {}
    if facts.get("answers_current") is False:
        answers = {}
    clearance_mm = clearance_mm if isinstance(clearance_mm, dict) else {}
    checks = []
    sources = data["sources"]

    def source(role="location"):
        return sources.get(profile.get("sources", {}).get(role), {})

    def row(key):
        value = answers.get(key)
        return value if isinstance(value, dict) else {}

    def trusted(key):
        return row(key).get("verified_by") == "technician"

    def emit(key, status, actual, required, note, *, src=None, unit=None, method="site_question",
             input_type="confirmed", options=None, operator=None):
        src = src or source()
        item = {"type": key, "status": status, "input": actual, "required": required,
                "unit": unit, "method": method, "source_url": src.get("url"),
                "source_checked_at": src.get("checked_at"), "source": src or None,
                "note": note, "label": note, "input_type": input_type,
                "operator": operator, "final_approval": False}
        if options is not None:
            item["options"] = options
        checks.append(item)

    def confirm(key, label, src=None):
        value = row(key).get("confirmed")
        status = "fit" if trusted(key) and value is True else "no_fit" if trusted(key) and value is False else "pending"
        emit(key, status, value, True, label, src=src)

    def minimum(key, required, label, *, actual=None, geometry=False, src=None):
        value = actual if geometry else row(key).get("value")
        finite = _number(value) and value >= 0
        status = "no_fit" if finite and value + 1e-7 < required else "fit" if finite and (geometry or trusted(key)) else "pending"
        emit(key, status, value if finite else None, required, label, src=src, unit="mm",
             method="derived_geometry" if geometry else "measurement", input_type="number", operator=">=")

    kind = profile["kind"]
    if kind in ("oven", "microwave", "appliance"):
        src = sources.get(profile.get("support_source")) or source()
        label = "오븐" if kind == "oven" else "전자레인지" if kind == "microwave" else "제품"
        actual = base_m * 1000 if _number(base_m) and base_m >= 0 else None
        # Current geometry cannot be replaced by an unrelated saved confirmation.
        if "support_height_mm" in profile:
            if actual is not None:
                minimum("support_height", profile["support_height_mm"], f"바닥부터 {label} 지지면까지 높이", actual=actual, geometry=True, src=src)
            else:
                minimum("support_height", profile["support_height_mm"], f"바닥부터 {label} 지지면까지 높이", src=src)
        gaps = profile.get("clearance_mm", _catalog().get(sku, {}).get("clearance_mm", {}))
        for side in ("left", "right", "back", "top"):
            required = gaps.get(side, gaps.get("side") if side in ("left", "right") else None)
            key = "ventilation_" + side
            if _number(required):
                value = clearance_mm.get(side)
                minimum(key, required, label + " " + {"left":"왼쪽 설치 여유", "right":"오른쪽 설치 여유", "back":"뒤 설치 여유", "top":"위 설치 여유"}[side],
                        actual=value, geometry=_number(value) and value >= 0, src=src)
            else:
                emit(key, "pending", None, None, "이 모델의 방열 기준 확인 필요", src=src, method="official_review")
        if profile.get("motion_review_required", kind in ("oven", "microwave")):
            angle = profile.get("required_door_open_deg")
            note = f"{label} 문·손잡이·선반의 실제 개폐 경로 확인 필요"
            if angle:
                note += f" (공식 요구 개방 {angle:g}°; 화면 리그 각도로 충족 처리하지 않음)"
            emit("door_path", "pending", None, angle, note, src=src, method="official_review", input_type=None)
        guidance = profile.get("guidance", {})
        wall_distance = guidance.get("wall_distance_mm", guidance.get("wall_furniture_distance_mm"))
        if _number(wall_distance):
            if src.get("basis") == "manufacturer_caution":
                actual = facts.get("wall_distance_mm")
                known = _number(actual) and actual >= 0
                minimum("wall_distance", wall_distance, "변형·변색·고장 방지를 위한 제품과 벽의 최단 거리",
                        actual=actual, geometry=known, src=src)
                if known and facts.get("wall_distance_complete") is not True and checks[-1]["status"] == "fit":
                    checks[-1]["status"] = "pending"
                    checks[-1]["note"] += " · 치수가 없는 벽 확인 필요"
            else:
                # 성능 권장거리는 충돌·제조사 필수 이격과 별개다.
                emit("recommended_wall_distance", "pending", None, wall_distance,
                     f"공기 흐름을 위한 벽 이격 {wall_distance:g} mm 권장 · 실제 흡입·토출 방향 확인", src=src, unit="mm", method="official_review", input_type=None)
        if _number(guidance.get("side_distance_mm")):
            emit("recommended_side_distance", "pending", None, guidance["side_distance_mm"],
                 f"공기 흐름을 위한 좌우 {guidance['side_distance_mm']:g} mm 권장 · 뒤쪽 거리와 별개", src=src, unit="mm", method="official_review", input_type=None)
        if guidance.get("support") in ("hard_level_floor", "floor"):
            status = "no_fit" if _number(base_m) and base_m > 1e-7 else "pending"
            emit("floor_support", status, base_m, 0, "단단하고 평평한 바닥에 설치 · 탁자나 물건 위 설치 금지", src=src, method="derived_geometry", input_type=None)
        if guidance.get("outlet_to_ceiling_distance_mm"):
            emit("outlet_to_ceiling", "pending", None, guidance["outlet_to_ceiling_distance_mm"],
                 "토출구부터 천장까지 1,000 mm 권장 · 토출구 높이와 조명·화재감지기 아래 설치 여부 확인", src=src, unit="mm", method="official_review", input_type=None)
        for field, key, label in (("appliance_distance_mm", "appliance_distance", "TV·오디오 등 가전과 실제 최단 거리"),
                                  ("light_distance_mm", "light_distance", "조명과 실제 최단 거리"),
                                  ("strong_light_distance_mm", "strong_light_distance", "강한 조명과 실제 최단 거리")):
            if _number(guidance.get(field)):
                minimum(key, guidance[field], label, src=src)
        if guidance.get("anti_tip_anchor_required"):
            confirm("anti_tip_anchor", "고정 가능한 벽체와 전도방지 벨트 실제 체결 확인", src)
        if guidance.get("installation_by_technician"):
            confirm("technician_installation", "해당 모델의 전문기사 설치 확인", src)
        if guidance.get("prohibited_above"):
            confirm("overhead_obstructions_clear", "토출구 위 조명·화재감지기 등 금지 장애물 없음 확인", src)
    else:
        mode = facts.get("mode", "one_body" if kind == "wash_tower" else "standalone")
        if kind == "wash_tower" and mode != "one_body":
            emit("laundry_product_kind", "no_fit", mode, "one_body", "워시타워는 단품 두 대의 직렬 조합으로 바꾸지 않습니다", input_type=None)
        tap_cases = profile.get("tap_cases_mm") or {}
        if tap_cases:
            case = row("laundry_tap_case").get("value")
            matched = case in tap_cases
            emit("laundry_tap_case", "fit" if matched and trusted("laundry_tap_case") else "pending", case, list(tap_cases),
                 "수도꼭지 위치·도면 방향 확인 (오른쪽 임의 반전 불가)", input_type="select",
                 options=[{"value":key,"label":{"rear":"뒤쪽 수도", "left_side_as_illustrated":"정면에서 왼쪽 수도 (공식 도면)"}.get(key,key)} for key in tap_cases])
            for side in ("rear", "left", "right", "top"):
                required = tap_cases[case].get(side) if matched else None
                if _number(required):
                    minimum("laundry_tap_"+side, required, {"rear":"뒤쪽 수도·장애물 돌출 끝부터 제품까지", "left":"왼쪽 수도·장애물 돌출 끝부터 제품까지", "right":"오른쪽 수도·장애물 돌출 끝부터 제품까지", "top":"제품 위쪽 설치 공간"}[side])
            required_height = (profile.get("minimum_site_height_mm_by_tap_case") or {}).get(case) if matched else None
            if _number(required_height):
                minimum("laundry_site_height", required_height, "바닥부터 설치 공간의 윗면까지 높이")
        elif kind in ("washer", "wash_tower"):
            # Do not copy a tower's per-side numbers to an ordinary washer.
            value = row("laundry_tap_layout").get("confirmed")
            emit("laundry_tap_layout", "no_fit" if trusted("laundry_tap_layout") and value is False else "pending", value, None,
                 "이 모델의 수도 위치·돌출 끝 기준 여유를 현장에서 확인해 주세요")

        inlet = profile.get("inlet") or {}
        drain = profile.get("drain") or {}
        if inlet.get("required"):
            confirm("water", "기존 급수 연결 확인", source("water"))
            pressure = inlet.get("pressure_kpa")
            value = row("water_pressure").get("value")
            if isinstance(pressure, list) and len(pressure) == 2:
                valid = _number(value) and value >= 0
                status = "no_fit" if valid and not pressure[0] <= value <= pressure[1] else "fit" if valid and trusted("water_pressure") else "pending"
                emit("water_pressure", status, value if valid else None, pressure, "현장 수압 (최소·최대 범위)", src=source("water"), unit="kPa", method="measurement", input_type="number", operator="range")

        drainage_modes = (profile.get("dryer_modes") or {}).get(mode)
        selected = row("laundry_drain_mode").get("value")
        if drainage_modes:
            status = "no_fit" if selected is not None and selected not in drainage_modes else "fit" if selected in drainage_modes and trusted("laundry_drain_mode") else "pending"
            emit("laundry_drain_mode", status, selected, drainage_modes, "건조기 배수 방식", src=source("hose"), input_type="select",
                 options=[{"value":m,"label":{"tank":"물통", "external_hose":"외부 배수 호스"}.get(m,m)} for m in drainage_modes])
        external_drain = selected == "external_hose" if drainage_modes else kind in ("washer", "wash_tower")
        if external_drain or selected == "tank":
            confirm("drain", "배수 호스 또는 물통 연결 상태 확인", source("hose"))

        channels = (["inlet"] if inlet.get("required") else []) + (["drain"] if external_drain else [])
        for channel in channels:
            route_key, usable_key = channel + "_route_mm", channel + "_hose_usable_mm"
            route, usable = row(route_key).get("value"), row(usable_key).get("value")
            valid = _number(route) and route >= 0 and _number(usable) and usable > 0
            status = "no_fit" if valid and route > usable else "fit" if valid and trusted(route_key) and trusted(usable_key) else "pending"
            emit(route_key, status, route if _number(route) and route >= 0 else None, usable if _number(usable) and usable > 0 else None,
                 "급수 실측 경로와 사용 가능 호스 길이" if channel == "inlet" else "배수 실측 경로와 사용 가능 호스 길이",
                 src=source("water" if channel == "inlet" else "hose"), unit="mm", method="measurement", input_type="number", operator="<=")
            emit(usable_key, "fit" if _number(usable) and usable > 0 and trusted(usable_key) else "pending", usable if _number(usable) and usable > 0 else None, None,
                 "급수 호스 실제 사용 가능 길이" if channel == "inlet" else "배수 호스 실제 사용 가능 길이", src=source("water" if channel == "inlet" else "hose"), unit="mm", method="measurement", input_type="number")
            limit = (inlet if channel == "inlet" else drain).get("manufacturer_total_hose_limit_mm")
            emit(channel + "_hose_spec", "pending", None, limit, "정품·해당 모델의 총 호스 길이와 연장 허용 확인 필요 (조각 길이 합산 금지)",
                 src=source("water" if channel == "inlet" else "hose"), unit="mm", method="official_review", input_type=None)
            confirm(channel+"_hose_condition", "급수 호스 꺾임·눌림 확인" if channel == "inlet" else "배수 호스 꺾임·눌림·끝 잠김 확인", source("hose"))

        if external_drain:
            limit = drain.get("max_end_height_mm")
            if _number(limit) and drain.get("height_datum") == "finished_floor":
                value = row("drain_end_height").get("value")
                valid = _number(value) and value >= 0
                status = "no_fit" if valid and value > limit else "fit" if valid and trusted("drain_end_height") else "pending"
                emit("drain_end_height", status, value if valid else None, limit, "마감 바닥부터 배수 끝까지 높이", src=source("hose"), unit="mm", method="measurement", input_type="number", operator="<=")
            elif drain.get("height_datum_unresolved"):
                emit("drain_end_height", "pending", None, None, "이 건조기 배수 끝의 높이 기준면 확인 필요", src=source("hose"), method="official_review", input_type=None)
            if drain.get("end_on_floor_required"):
                confirm("drain_end_on_floor", "배수 끝이 실제 바닥에 닿는지 확인 (높이 상한과 별개)", source("hose"))
            if drain.get("rear_retainer_must_stay"):
                confirm("drain_rear_retainer", "제품 후면 배수 호스 고정부 보존 확인", source("hose"))

        if mode == "stacked" and kind != "wash_tower":
            pair = next((p for p in _pairs() if p.get("lower") == facts.get("lower") and p.get("upper") == facts.get("upper")), None)
            required_kit = pair.get("recommended_kit") if pair else None
            selected_kit = facts.get("kit") or row("installation_kit").get("value")
            status = "fit" if pair and pair.get("compatibility") == "confirmed" and required_kit and selected_kit == required_kit else "pending"
            emit("installation_kit", status, selected_kit, required_kit, "정확 세탁기·건조기 조합의 문서상 전용 키트", src=(pair or {}).get("source"), input_type="text")
            emit("stack_installed_geometry", "pending", None, None, "키트 체결 위치·직렬 설치 높이·전면 정렬의 실측 확인 필요", src=(pair or {}).get("source"), method="official_review", input_type=None)
        emit("door_path", "pending", None, None, "문·서랍·필터와 유지보수 공간의 실제 경로 확인 필요 (사진 각도는 설치 근거 아님)", method="official_review", input_type=None)
    status = "no_fit" if any(c["status"] == "no_fit" for c in checks) else "conditional" if any(c["status"] == "pending" for c in checks) else "fit"
    questions = [{k:c[k] for k in ("type","label","method","input_type","unit","required","source_url","source_checked_at","options") if k in c}
                 for c in checks if c["input_type"] is not None and c["method"] not in ("derived_geometry", "official_review")]
    return {"supported": True, "status": status, "checks": checks,
            "unknowns": [c["type"] for c in checks if c["status"] == "pending"], "questions": questions,
            "owner_scope": data["scope"].get(sku), "final_approval": False}


def appliance_site_questions(sku: str, facts: dict | None = None) -> list[dict]:
    """Typed select/measurement questions for the existing installation panel."""
    return evaluate_appliance_site(sku, facts=facts)["questions"]
