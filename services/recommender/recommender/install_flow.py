"""설치 판정 흐름: 가전 배치 → 1차 판정(모델 치수) → 실측 대상? → 실측 → 최종 판정(잰 치수) → 구매 검토/보류.

실측 대상 = 가구장에 넣거나 주변에 영향을 받아서 주변 공간을 줄자로 재야 하는 제품 (지예 12-16).
- 장 안(in_cab), 빌트인·빌트인 룩 제품, 벽 사이(벽감) 자리, 옆·위가 필요 여유에서 TIGHT_MM 안쪽인 자리.
- 뒤 틈은 벽에 붙이면 늘 빠듯하고 재도 바뀌지 않아서 보지 않는다.
"""
from __future__ import annotations

from typing import Optional

TIGHT_MM = 50  # 옆·위 틈이 필요 여유보다 이만큼도 안 남으면 주변 영향을 받는 자리
BUILT_IN = ("built_in", "built_in_look")


def measure_reason(install_type: Optional[str], in_cab: bool, niche: bool, gaps: dict) -> Optional[str]:
    """실측 대상이면 까닭(in_cab·built_in·niche·tight), 아니면 None."""
    if in_cab:
        return "in_cab"
    if install_type in BUILT_IN:
        return "built_in"
    if niche:
        return "niche"
    for key in ("left", "right", "top"):
        g = gaps.get(key) or {}
        if g.get("mm") is not None and g["mm"] - (g.get("need_mm") or 0) < TIGHT_MM:
            return "tight"
    return None


def stage(verdict: Optional[str], need: Optional[str], done: bool) -> str:
    """hold 배치 보류 · measure 실측 필요 · ready 구매 검토 · final_hold 구매 보류(설치 상담)."""
    if need and done:
        return "final_hold" if verdict == "no_fit" else "ready"
    if verdict == "no_fit":
        return "hold"
    return "measure" if need else "ready"
