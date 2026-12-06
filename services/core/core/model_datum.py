"""화면 제품 모델의 높이 기준 (apps/web/models/products/handoff.json의 y0_mm).

화면은 모델을 늘이거나 줄이지 않고 배치의 base_m에 원점을 맞춰 그린다. 빌트인 인덕션 모델은 상판에 닿는 면이 원점이라
몸통이 그만큼 상판 아래로 들어간다(y0_mm < 0). 판정도 같은 상자로 보도록 그 깊이를 배치의 drop_m으로 적는다.
공식 규칙 파일이 있는 인덕션은 설명서의 매립 깊이와 이 값이 같다 (tests/integration/test_drawn_vs_checked.py).
"""
from __future__ import annotations

import json
from functools import lru_cache

from .config import ROOT

HANDOFF = ROOT / "apps" / "web" / "models" / "products" / "handoff.json"


@lru_cache(maxsize=1)
def _y0_mm() -> dict[str, float]:
    if not HANDOFF.is_file():
        return {}
    models = json.loads(HANDOFF.read_text(encoding="utf-8")).get("models") or {}
    return {sku: float(m.get("y0_mm") or 0) for sku, m in models.items()}


INDEX = HANDOFF.with_name("index.json")
MODEL_TOL_MM = 3  # 모델 표현 오차 (tests/integration/test_product_models.py TOL_MM). 설치 공차가 아니다


@lru_cache(maxsize=1)
def _boxes() -> dict[str, dict]:
    if not INDEX.is_file():
        return {}
    return {sku: e["bbox_mm"] for sku, e in (json.loads(INDEX.read_text(encoding="utf-8")).get("models") or {}).items() if e.get("bbox_mm")}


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
