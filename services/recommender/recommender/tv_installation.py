"""Exact TV stand geometry and installation evidence, separate from full-body collision.

Official dimensions never prove furniture load capacity or wall/bracket fixing.
The GLB digest verifies only the support datum used by the current preview model.
"""
from __future__ import annotations

import hashlib
import json
import math
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "data/catalog/tv_installation.json"
MODELS = ROOT / "apps/web/models/products"


@lru_cache(maxsize=1)
def load_tv_installation() -> dict:
    return json.loads(DATA.read_text(encoding="utf8"))


def _number(value):
    return isinstance(value, (float, int)) and not isinstance(value, bool) and math.isfinite(value)


def _dimensions(value, length):
    return isinstance(value, (list, tuple)) and len(value) == length and all(_number(x) and x > 0 for x in value)


def determine_mode(product) -> str | None:
    """Only the exact catalog SKU's verified wall/stand variant establishes a mode."""
    if getattr(product, "category", None) != "tv":
        return None
    return load_tv_installation()["models"].get(product.sku, {}).get("catalog_mode")


@lru_cache(maxsize=64)
def _digest(path: str, stamp: int, size: int) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


@lru_cache(maxsize=8)
def _model_index(path: str, stamp: int, size: int) -> dict:
    return json.loads(Path(path).read_text(encoding="utf8"))["models"]


def _stand_reference(row, sku) -> bool:
    ref = row.get("stand_geometry") or {}
    file = ref.get("file")
    if (not isinstance(file, str) or Path(file).name != file or not ref.get("nodes")
            or ref.get("center_xz_mm") != [0, 0] or ref.get("base_mm") != 0):
        return False
    try:
        index = MODELS/"index.json"
        info = index.stat()
        if _model_index(str(index), info.st_mtime_ns, info.st_size).get(sku, {}).get("file") != file:
            return False
        path = MODELS/file
        stat = path.stat()
        return _digest(str(path), stat.st_mtime_ns, stat.st_size) == ref.get("sha256")
    except (OSError, ValueError, KeyError):
        return False


def support_footprint(product) -> tuple[float, float] | None:
    """Verified centred feet in metres; None means retain full-body support checks.

    115-inch variable-height stands, changed GLBs and altered catalog dimensions
    do not inherit the smaller footprint. Full screen/body collision stays intact.
    """
    if determine_mode(product) != "stand":
        return None
    row = load_tv_installation()["models"][product.sku]
    feet, dims = row.get("stand_footprint_mm"), row.get("stand_included_dims_mm")
    if not _dimensions(feet, 2) or not _dimensions(dims, 3) or not _stand_reference(row, product.sku):
        return None
    body = product.product_dims_mm
    if any(not _number(actual) or abs(actual-expected) > 1 for actual, expected in zip((body.w, body.h, body.d), dims)):
        return None
    return feet[0]/1000, feet[1]/1000


def evaluate_tv_installation(sku: str, *, mode: str | None = None, answers: dict | None = None) -> dict:
    """Site-compatible checks. Positive answers require technician verification.

    Answers use existing {value, confirmed, verified_by}. Mode is the current
    installation configuration, not permission to replace the saved GLB/model.
    Geometry signatures/staleness are handled by the service before this call.
    """
    row = load_tv_installation()["models"].get(sku, {})
    answers = answers if isinstance(answers, dict) else {}
    expected = row.get("catalog_mode")
    selected = mode if mode is not None else expected
    checks = []

    def answer(key):
        x = answers.get(key)
        return x if isinstance(x, dict) else {}

    def emit(key, status, actual, required, note, *, unit=None, method="site_question", input_type="confirmed", options=None, operator=None):
        item = {"type": key, "status": status, "input": actual, "required": required,
                "unit": unit, "method": method, "input_type": input_type, "operator": operator,
                "source_url": row.get("source_url"), "source_checked_at": row.get("source_checked_at"),
                "note": note, "label": note, "final_approval": False}
        if options is not None:
            item["options"] = options
        checks.append(item)

    def numeric(key, required, label, *, exact=False, unit="kg"):
        x = answer(key)
        value = x.get("value")
        valid = _number(value) and value >= 0 and _number(required) and required > 0
        matches = (abs(value-required) < 1e-7 if exact else value+1e-7 >= required) if valid else False
        status = "no_fit" if valid and not matches else "fit" if valid and x.get("verified_by") == "technician" else "pending"
        emit(key, status, value if _number(value) and value >= 0 else None, required, label,
             unit=unit, method="measurement", input_type="number", operator="==" if exact else ">=")

    def confirmation(key, label):
        x = answer(key)
        value, trusted = x.get("confirmed"), x.get("verified_by") == "technician"
        status = "fit" if value is True and trusted else "no_fit" if value is False and trusted else "pending"
        emit(key, status, value, True, label)

    matching = selected in ("stand", "wall") and selected == expected
    emit("tv_installation_mode", "fit" if matching else "pending", selected, expected,
         "선택한 TV 모델의 스탠드·벽걸이 설치 방식 확인",
         method="catalog" if expected else "official_review", input_type=None if expected else "select",
         options=None if expected else [{"value":"stand","label":"스탠드"},{"value":"wall","label":"벽걸이"}])
    if not matching:
        emit("tv_model_configuration", "pending", None, None,
             "이 설치 방식의 정확한 모델·스탠드·본체 치수를 확인해 주세요", method="official_review", input_type=None)
    elif selected == "stand":
        dims = row.get("stand_included_dims_mm")
        verified = _dimensions(dims, 3) and _stand_reference(row, sku)
        emit("tv_stand_configuration", "fit" if verified else "pending", dims, row.get("stand_footprint_mm"),
             "스탠드 구성·높이와 실제 받침 기준점 확인", method="derived_geometry" if verified else "official_review", input_type=None)
        numeric("tv_support_load", row.get("mass_with_stand_kg"), "가구 상판의 허용 하중 (스탠드 포함 TV 무게 이상)")
        confirmation("tv_stand_fixing", "선택한 스탠드의 체결·수평·전도방지 설치 상태 확인")
    else:
        vesa = row.get("vesa_mm")
        for i, key in enumerate(("tv_bracket_vesa_w", "tv_bracket_vesa_h")):
            numeric(key, vesa[i] if _dimensions(vesa, 2) else None,
                    "브래킷 VESA " + ("가로 간격" if i == 0 else "세로 간격"), exact=True, unit="mm")
        numeric("tv_bracket_load", row.get("mass_without_stand_kg"), "브래킷 허용 하중 (스탠드 제외 TV 무게 이상)")
        confirmation("tv_wall_fixing", "벽체·앵커·브래킷의 해당 모델 고정 조건 확인")
    emit("tv_ventilation_service", "pending", None, None,
         "모델별 방열·케이블·정비 공간의 공식 설치 조건 확인 필요", method="official_review", input_type=None)
    status = "no_fit" if any(c["status"] == "no_fit" for c in checks) else "conditional" if any(c["status"] == "pending" for c in checks) else "fit"
    questions = [{k:c[k] for k in ("type","label","method","input_type","unit","required","source_url","source_checked_at","options") if k in c}
                 for c in checks if c["input_type"] is not None]
    return {"supported": True, "status": status, "checks": checks, "questions": questions,
            "unknowns": [c["type"] for c in checks if c["status"] == "pending"], "final_approval": False}
