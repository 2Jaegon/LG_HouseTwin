"""실제 후보 배치의 설치 평가. 현장 답, 공식 모델 규칙, 설계 도형을 분리한다.

pass는 전달된 계산 조건의 충족이며 현장 설치 승인이 아니다. 공사 의향과
그려 놓은 후드는 검증 근거로 쓰지 않는다. 공식 후드 규칙은 서버가 공급한다.
"""
from __future__ import annotations

import math

from . import cooktop_install as ci
from . import utility as U

RANK = {"pass": 0, "check": 1, "blocked": 2}
SITE_LABELS = {
    "hood_support": "후드 장착면과 구조적 지지", "beam_clearance": "보·천장 단차 간섭",
    "exhaust_route": "후드 배기 경로", "exhaust_exit": "외부 배출구",
    "hood_power": "후드 전원", "cooktop_power": "선택 인덕션 전원·접지·회로",
    "compatibility": "후드와 선택 인덕션의 현장 호환성",
    "sink_supply": "싱크 급수 연결", "sink_drain": "싱크 배수 연결",
    "dishwasher_connections": "식기세척기 급배수·전원 연결",
    "hood_model": "후드 모델과 공식 설치 자료", "hood_mount": "후드 장착 방식",
    "hood_compatibility": "모델별 인덕션·후드 호환성", "hood_cover": "후드 포집 범위",
    "hood_height": "인덕션 유리 윗면~후드 밑면", "ceiling_height": "천장 높이와 확인 출처",
    "hood_space": "후드 본체·덕트 커버 설치 공간", "utility_official_rules": "모델별 공식 설비 연결 조건",
    "hood_context": "벽부형 후드의 독립 설치 확인",
}
CONFIRMED = {"measured", "reported"}


def _number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _check(code, status, reason, placement=None, *, label=None, **evidence):
    return {"code": code, "label": label or SITE_LABELS.get(code, code), "status": status,
            "reason": reason, "placement_id": (placement or {}).get("placement_id"),
            "sku": (placement or {}).get("sku"), **evidence}


def _site(key, site, placement):
    answer = (site.get("site_checks") or {}).get(key) or {}
    known = answer.get("origin") in CONFIRMED
    state = answer.get("state")
    status = ("pass" if state == "ok" else "blocked" if state == "bad" else "check") if known else "check"
    text = {"pass": "현장 확인값이 있어요. 공식 모델 조건은 별도로 확인해요",
            "blocked": "현장에서 설치할 수 없다고 확인했어요",
            "check": "실측 또는 현장 확인이 필요해요"}[status]
    return _check(key, status, text, placement, origin=answer.get("origin"), source=answer.get("source"))


def sink_utility(at: dict, pins: list[dict]) -> dict:
    """싱크는 전원만 요구하는 미등록 가전으로 처리하지 않는다. 기존 핀 판정을 재사용한다."""
    items, work = [], []
    for kind in ("water", "drain"):
        pin = U._pin_for(kind, at, pins)
        items += [U._loc(kind, pin), U._cond(kind, pin, False)]
        if pin and pin.get("status") == "candidate":
            work.append("relocate_plumbing" if pin.get("from_pin") else "move_plumbing")
    return {"complete": False, "items": items, "work": sorted(set(work))}


def _cooktop_checks(placement, review):
    out = []
    for section in (review or {}).get("sections", []):
        if section.get("key") != "cooktop":
            continue  # 계획 단계의 필수 후드 누락은 아래에서 check로 평가한다.
        for item in section.get("items", []):
            verdict = item.get("verdict")
            if verdict not in (ci.OK, ci.CHECK, ci.FAIL) or not item.get("counts", True):
                continue
            status = {ci.OK: "pass", ci.CHECK: "check", ci.FAIL: "blocked"}[verdict]
            if status == "pass" and item.get("used_origin") in ("scan", "mock"):
                status = "check"
            out.append(_check(item["code"], status, item.get("reason") or "모델별 공식 설치 조건 비교", placement,
                              label=item.get("label"), origin=item.get("used_origin"),
                              official=item.get("official"), source=item.get("source")))
    return out


def _utility_checks(placement, review):
    out = []
    for item in (review or {}).get("items", []):
        if item.get("status") == "na":
            continue
        # 이설 후보/길이 초과는 공사 검토이며, 공사를 고려해도 아직 충족된 상태는 아니다.
        status = "pass" if item.get("status") == "met" else "check"
        out.append(_check(item["code"], status, item.get("why") or "설비 연결 확인 필요", placement,
                          label=item.get("label"), pin_id=item.get("pin_id"), pin_status=item.get("pin_status")))
    if review and not review.get("complete"):
        out.append(_check("utility_official_rules", "check", "이 모델의 공식 설비 연결 조건을 추가 확인해야 해요", placement))
    return out


def _hood_checks(placement, site, rules, ceiling):
    out = []
    if not placement.get("island") and site.get("hood_mount") == "ceiling":
        # 천장 후드 불가로 검토하는 벽 대안이다. 다른 장착면의 답을 통과/실패 근거로 옮기지 않는다.
        out.append(_check("hood_context", "check", "천장형 후드의 확인값과 별도로 벽부형 후드 설치 조건을 확인해야 해요", placement))
        site = {}
    out += [_site(key, site, placement) for key in (
        "hood_support", "beam_clearance", "exhaust_route", "exhaust_exit", "hood_power", "compatibility")]
    model = site.get("hood_model")
    verified = ci.valid_hood_rules(rules) and rules["model"] == model
    out.append(_check("hood_model", "pass" if verified else "check",
                      "선택한 후드의 공식 설치 규칙을 연결했어요" if verified else "후드 모델과 공식 설치 설명서가 확인되지 않았어요",
                      placement, source=(rules or {}).get("source") if verified else None))
    mount = site.get("hood_mount")
    mount_status = "check"
    if verified and mount in ("wall", "ceiling"):
        mount_status = "pass" if mount in rules["mounts"] else "blocked"
    out.append(_check("hood_mount", mount_status, "후드 모델의 장착 방식과 실제 장착면을 확인해요", placement))
    if verified:
        compatible = placement.get("sku") in rules["compatible_cooktops"]
        out.append(_check("hood_compatibility", "pass" if compatible else "blocked",
                          "공식 규칙에 선택 인덕션과의 호환성이 있어요" if compatible else "공식 규칙의 호환 모델에 선택 인덕션이 없어요", placement))
        body = placement.get("size_m")
        covers = bool(body and rules["size_mm"]["width"] >= body[0] * 1000 and rules["size_mm"]["depth"] >= body[2] * 1000)
        out.append(_check("hood_cover", "pass" if covers else "check",
                          "후드 외형이 인덕션을 덮어요. 모델별 호환성은 따로 확인해요" if covers else
                          "외형 치수만으로 포집 가능·불가를 단정할 수 없어 모델별 포집 범위를 확인해야 해요", placement))
    induction_rules = ci.rules_for(placement.get("sku"))
    induction_min = ((induction_rules or {}).get("clearances") or {}).get("hood_above_min") or {}
    minimum = induction_min.get("value") if ci._usable(induction_min) and induction_min.get("source") else None
    minimum = minimum if _number(minimum) and minimum > 0 else None
    minimum_source = ci._src(induction_min, placement.get("sku")) if minimum is not None else None
    gap, origin = site.get("hood_height_mm"), site.get("hood_height_origin")
    height_status, low, high = "check", minimum, None
    height_reason = "인덕션과 후드 양쪽 모델의 설치 높이 범위를 함께 비교해야 해요"
    # 후드 설명서 부재가 이미 확인된 LG 최소 간격 위반을 가리지 않는다.
    if minimum is not None and origin in CONFIRMED and _number(gap) and gap + 1e-6 < minimum:
        height_status = "blocked"
        height_reason = f"확인한 간격 {gap:g} mm가 선택 LG 인덕션의 공식 최소 {minimum:g} mm보다 작아요"
    if verified:
        hr = rules["height_above_cooktop"]
        shift = ci.glass_above_mm(induction_rules) if hr["from"] == "countertop" else 0
        if shift is not None and minimum is not None:
            low, high = max(hr["min"] - shift, minimum), hr["max"] - shift
            if origin in CONFIRMED and _number(gap):
                height_status = "pass" if low <= gap <= high else "blocked"
            if low > high:
                height_status = "blocked"
    out.append(_check("hood_height", height_status, height_reason, placement,
                      used_mm=gap, origin=origin, min_mm=low, max_mm=high, source=minimum_source))
    height = (ceiling or {}).get("height_m")
    ceiling_known = _number(height) and height > 0 and (ceiling or {}).get("origin") in CONFIRMED
    out.append(_check("ceiling_height", "pass" if ceiling_known else "check",
                      "천장 높이는 실측·확인값을 우선하고 스캔값은 현장 확인이 필요해요", placement,
                      used_mm=height * 1000 if _number(height) else None, origin=(ceiling or {}).get("origin")))
    space = "check"
    glass = placement.get("glass_top_m")
    if not _number(glass):
        above, base = ci.glass_above_mm(induction_rules), placement.get("base_m")
        glass = base + above / 1000 if _number(above) and _number(base) else None
    if verified and ceiling_known and _number(gap) and origin in CONFIRMED:
        if _number(glass):
            available = height * 1000 - glass * 1000 - gap
            size = rules["size_mm"]
            # 벽부형 후드는 덕트가 벽으로 나갈 수 있다. 천장까지 덕트 커버를 늘리는 것으로 가정하지 않는다.
            fits = available >= size["height_min"] and (site.get("hood_mount") == "wall" or available <= size["height_max"])
            space = "pass" if fits else "blocked"
    space_reason = "후드 본체·덕트 커버의 실제 설치 공간과 천장 간섭을 확인해요"
    if ceiling_known and _number(glass) and minimum is not None and (height - glass) * 1000 + 1e-6 < minimum:
        space = "blocked"
        space_reason = f"확인한 천장 아래에 LG 인덕션의 공식 최소 후드 간격 {minimum:g} mm조차 확보할 수 없어요"
    out.append(_check("hood_space", space, space_reason, placement, source=minimum_source))
    return out


def review(placements: list[dict], site: dict, *, cooktop_reviews: dict | None = None,
           utility_reviews: dict | None = None, hood_rules: dict | None = None,
           ceiling: dict | None = None) -> dict:
    """서버가 선정한 후보 소유 배치만 검사한다. spec의 기능 이름은 설치 증거가 아니다."""
    checks, construction = [], False
    for placement in placements:
        pid = placement.get("placement_id")
        category = placement.get("category") if "category" in placement else placement.get("planning_role")
        if category == "cooktop":
            checks += _cooktop_checks(placement, (cooktop_reviews or {}).get(pid))
            checks.append(_site("cooktop_power", site, placement))
            official_need = (ci.rules_for(placement.get("sku")) or {}).get("hood_required")
            official_required = (isinstance(official_need, dict) and official_need.get("value") is True
                                 and official_need.get("status") == "공식" and bool(official_need.get("source")))
            if placement.get("island") or (placement.get("install") or {}).get("hood_need") == "required" or official_required:
                checks += _hood_checks(placement, site, hood_rules, ceiling)
        elif category == "sink":
            checks += [_site(key, site, placement) for key in ("sink_supply", "sink_drain")]
        elif category == "dishwasher":
            checks.append(_site("dishwasher_connections", site, placement))
        utility_review = (utility_reviews or {}).get(pid)
        checks += _utility_checks(placement, utility_review)
        construction = construction or bool((utility_review or {}).get("work")) or bool(placement.get("utility_moved"))
    blocked = [f"{x['label']}: {x['reason']}" for x in checks if x["status"] == "blocked"]
    status = max((x["status"] for x in checks), key=RANK.get, default="pass")
    return {"status": status, "checks": checks, "blocked_reasons": blocked,
            "construction_review": construction or bool(blocked)}
