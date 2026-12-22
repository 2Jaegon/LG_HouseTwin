"""Conservative, deterministic pre-installation assessment layered on existing placement checks."""
from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path

CONDITIONS = Path(__file__).resolve().parents[3] / "data/catalog/install_conditions.json"
BLOCKING = {"no_fit"}
MISSING = {"unknown", "dims_unknown"}
# 조건 파일에 label이 없는 규칙의 이름 (기사·업체 화면에 영어 키가 그대로 뜨지 않게)
TYPE_LABEL = {"top_clearance": "위쪽 여유 공간", "power": "전원·콘센트", "water": "급수 연결", "drain": "배수 연결",
              "faucet_hole_diameter": "수전 타공 지름"}


@lru_cache(maxsize=1)
def load_conditions(path: Path = CONDITIONS) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def assess(placement: dict, product, checklist: dict, answers: dict | None = None,
           conditions: list[dict] | None = None) -> dict:
    """Only measured numeric values and technician confirmations satisfy site conditions."""
    answers = answers or {}
    catalog = load_conditions() if conditions is None else None
    rules = [c for c in (conditions if conditions is not None else catalog["conditions"])
             if c["sku"] == product.sku and product.install_type in c["install_types"]]
    # 모델에 필수 배수가 기록돼 있으면 선택 질문으로만 남기지 않는다.
    # 상세 호스 경로·허용 길이가 없는 경우는 별도 현장 확인 상태를 유지한다.
    if getattr(product, "category", None) == "water_purifier" and getattr(product, "needs_drain", None) is True:
        guide = "https://www.lge.co.kr/story/user-guide/lg-water-purifiers-install-guide"
        sourced = any(guide in n for n in getattr(product, "spec_notes", ()))
        if not any(c["type"] == "drain" for c in rules):
            rules.append({"sku": product.sku, "type": "drain", "label": "필수 배수 연결",
                          "required": True, "value": None, "unit": None, "method": "technician",
                          "source_url": guide if sourced else None,
                          "source_checked_at": getattr(product, "source_checked_at", None),
                          "install_types": [product.install_type], "exception": "실제 배수 경로·호스 조건은 현장 확인"})
    profile = (catalog or {}).get("sku_profiles", {}).get(product.sku)
    questions = (catalog or {}).get("profiles", {}).get(profile, [])
    checks = []
    for reason in placement.get("reasons") or []:
        checks.append({"type": reason["code"], "status": reason["verdict"],
                       "input": reason.get("ref"), "required": None, "source_url": None,
                       "note": reason["label"]})
    if placement.get("verdict") == "unknown" and not checks:
        checks.append({"type": "dimensions", "status": "unknown", "input": None,
                       "required": None, "source_url": None, "note": "공간이나 제품 치수를 다시 측정해 주세요"})
    for rule in rules:
        key = rule["type"]
        answer = answers.get(key) or {}
        value = answer.get("value")
        if isinstance(value, (int, float)) and not isinstance(value, bool) and not math.isfinite(value):
            value = None
        trusted = answer.get("verified_by") == "technician"
        status = "pending"
        if key == "top_clearance" and placement.get("verdict") == "fit" and not answer:
            # check_pose already compares the scanned ceiling to catalog top clearance.
            status, value = "fit", "existing_pose_check"
        elif rule["value"] is not None and isinstance(value, (int, float)) and not isinstance(value, bool):
            # 타공 지름은 최소값이 아니다. 공식 목표 지름 외의 기존 구멍은 별도 보수·시공 검토가 필요하다.
            comparison = rule.get("comparison", "min")
            satisfies = value == rule["value"] if comparison == "exact" else value >= rule["value"]
            status = "no_fit" if not satisfies else ("fit" if trusted else "pending")
        elif rule["value"] is None and answer.get("confirmed") is False and trusted:
            status = "no_fit"
        elif rule["value"] is None and answer.get("confirmed") is True and trusted and rule["source_url"]:
            status = "fit"
        checks.append({"type": key, "status": status, "input": value if value is not None else answer.get("confirmed"),
                       "required": rule["value"], "required_condition": rule["required"],
                       "unit": rule["unit"], "method": rule["method"], "exception": rule["exception"], "source_url": rule["source_url"],
                       "source_checked_at": rule["source_checked_at"],
                       "note": (rule.get("label") or TYPE_LABEL.get(key, key)) + " · " + ("기사 확인 필요" if not trusted else "현장 확인")})
    for question in questions:
        # 포터블 인덕션의 일반 질문에 매립용 타공·장 고정 키트를 요구하지 않는다.
        # 위에서 평가한 정확 SKU 규칙은 보존하며 전원·설치 근거 미확인은 계속 남긴다.
        if (getattr(product, "category", None) == "cooktop" and product.install_type == "freestanding"
                and question["type"] in ("cutout", "installation_kit")):
            continue
        if any(c["type"] == question["type"] for c in checks):
            continue
        checks.append({"type": question["type"], "status": "pending", "input": (answers.get(question["type"]) or {}).get("value"),
                       "required": None, "required_condition": None, "unit": None,
                       "method": question["method"], "exception": question["exception"],
                       "source_url": None, "source_checked_at": None, "note": question["label"]})
    for item in checklist["checks"]:
        if item["status"] == "site" and not any(c["type"] == item["code"] for c in checks):
            checks.append({"type": item["code"], "status": "pending", "input": None,
                           "required": None, "source_url": None, "note": item["label"]})
    if not any(c["source_url"] for c in rules):
        checks.append({"type": "official_criteria", "status": "pending", "input": None,
                       "required": None, "source_url": None, "note": "이 모델의 공식 설치 기준 미확인"})
    if placement.get("verdict") in BLOCKING or any(c["status"] == "no_fit" for c in checks):
        verdict, action = "부적격", "다른 자리나 제품을 선택해 주세요"
    elif placement.get("verdict") in MISSING or any(c["status"] == "unknown" for c in checks):
        verdict, action = "판정 불가", "부족한 공간 치수를 다시 측정해 주세요"
    elif any(c["status"] in ("pending", "conditional") for c in checks):
        verdict, action = "확인 필요", "미확인 설비와 반입 경로를 기사와 확인해 주세요"
    else:
        verdict, action = "사전 적격", "현장 최종 설치 확인을 받아 주세요"
    first = next((c["note"] for c in checks if c["status"] in ("no_fit", "unknown", "pending", "conditional")), "확인된 조건을 충족합니다")
    return {"verdict": verdict, "reason": first, "next_action": action, "final_approval": False,
            "checks": checks, "open": [c for c in checks if c["status"] in ("pending", "unknown", "conditional")]}
