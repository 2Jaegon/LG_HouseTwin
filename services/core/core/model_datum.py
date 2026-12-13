"""화면 제품 모델의 높이 기준 (apps/web/models/products/handoff.json의 y0_mm).

화면은 모델을 늘이거나 줄이지 않고 배치의 base_m에 원점을 맞춰 그린다. 빌트인 인덕션 모델은 상판에 닿는 면이 원점이라
몸통이 그만큼 상판 아래로 들어간다(y0_mm < 0). 판정도 같은 상자로 보도록 그 깊이를 배치의 drop_m으로 적는다.
공식 규칙 파일이 있는 인덕션은 설명서의 매립 깊이와 이 값이 같다 (tests/integration/test_drawn_vs_checked.py).
"""
from __future__ import annotations

import json
import copy
import math
from functools import lru_cache
from pathlib import Path

from .config import ROOT

HANDOFF = ROOT / "apps" / "web" / "models" / "products" / "handoff.json"


@lru_cache(maxsize=4)
def _snapshot(path: str, stamp: int, size: int) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8")).get("models") or {}


def _models(path) -> dict:
    if not path.is_file():
        return {}
    stat = path.stat()
    return _snapshot(str(path), stat.st_mtime_ns, stat.st_size)


def _y0_mm() -> dict[str, float]:
    models = _models(HANDOFF)
    return {sku: float(m.get("y0_mm") or 0) for sku, m in models.items()}


INDEX = HANDOFF.with_name("index.json")
MODEL_TOL_MM = 3  # 모델 표현 오차 (tests/integration/test_product_models.py TOL_MM). 설치 공차가 아니다


def _boxes() -> dict[str, dict]:
    return {sku: e["bbox_mm"] for sku, e in _models(INDEX).items() if e.get("bbox_mm")}


def review_for(sku: str | None) -> dict | None:
    """명시된 표시 모델 검토 정보. 설치 완료·적합의 근거로 승격하지 않는다."""
    value = (_models(HANDOFF).get(sku or "") or {}).get("model_review")
    if not isinstance(value, dict):
        return None
    out = copy.deepcopy(value)
    out["state"] = "check"
    out.setdefault("code", "uploaded_model_envelope")
    out.setdefault("label", "모델 표현 외형 검토 필요")
    return out


def review_product(product):
    """검사 전용 official/model union 사본과 rear-aligned 외곽 중심의 전방 보정(m)."""
    if review_for(product.sku) is None:
        return product, 0.
    box = _boxes().get(product.sku) or {}
    values = product.product_dims_mm.model_dump()
    for axis, official in values.items():
        actual = box.get(axis)
        if (official is not None and isinstance(actual, (int, float)) and not isinstance(actual, bool)
                and math.isfinite(actual) and actual > 0):
            values[axis] = max(official, actual)
    depth = product.product_dims_mm.d
    shift = (values["d"]-depth)/2000 if depth is not None else 0.
    return product.model_copy(update={"product_dims_mm":product.product_dims_mm.model_copy(update=values)}), shift


def env_m(sku: str | None, size_m) -> dict | None:
    """화면 모델이 검사 치수(size_m)보다 큰 만큼 (m). 모델 뒷면은 본체 뒷면에 맞춰 그리므로 깊이는 앞으로만 는다.
    모델 표현 오차(3 mm) 안이면 None. 예: X321 계열 냉장고 모델 깊이 707 / 공식 670 mm → front 0.037"""
    b = _boxes().get(sku or "")
    if not b or not size_m:
        return None
    w, h, d = (v * 1000 for v in size_m)
    out = {"front": b["d"] - d, "top": b["h"] - h, "left": (b["w"] - w) / 2, "right": (b["w"] - w) / 2}
    out = {k: round(v / 1000, 4) for k, v in out.items() if v > MODEL_TOL_MM}
    return out or None


def drop_m(sku: str | None) -> float:
    """모델 몸통이 놓는 면 아래로 들어간 깊이 (m). 바닥이 원점인 모델·모델이 없는 것은 0."""
    y0 = _y0_mm().get(sku or "", 0.0)
    return round(-y0 / 1000, 4) if y0 < 0 else 0.0
