"""설치 판정 흐름: 가전 배치 → 1차 판정(모델 치수) → 실측 대상? → 실측 → 최종 판정(잰 치수) → 구매 검토/보류.

실측 대상 = 가구장에 넣거나 주변에 영향을 받아서 주변 공간을 줄자로 재야 하는 제품 (지예 12-16).
- 장 안(in_cab), 빌트인·빌트인 룩 제품, 벽 사이(벽감) 자리, 옆·위가 필요 여유에서 TIGHT_MM 안쪽인 자리.
- 뒤 틈은 벽에 붙이면 늘 빠듯하고 재도 바뀌지 않아서 보지 않는다.
- 장 안 가전은 그 장 안쪽 폭·높이·깊이를 잰다 (벽 앞 자리 실측과 따로, 지예 12-17). 기존 장 실측값(cab.measured_mm)이
  셋 다 있어야 잰 것으로 본다. 새 장 설계값은 실측이 아니다.
"""
from __future__ import annotations

import math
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
    """hold 배치 보류 · measure 실측 필요 · ready 구매 검토 · final_hold 구매 보류(설치 상담)
    · consult 잰 뒤에도 공식 기준·필요 정보가 없어 판정 불가(설치 상담)."""
    if need and done:
        return {"no_fit": "final_hold", "unknown": "consult"}.get(verdict, "ready")
    if verdict == "no_fit":
        return "hold"
    return "measure" if need else "ready"


def cab_measured(cfg: dict) -> bool:
    """기존 장에 줄자로 잰 안쪽 폭·높이·깊이가 셋 다 있으면 True. 새 장 설계값·빈 칸은 실측이 아니다."""
    m = cfg.get("measured_mm") or {}
    return cfg.get("mode") == "existing" and all(isinstance(m.get(a), (int, float)) and m[a] > 0 for a in "whd")


def cab_guide(center_xz, yaw: float, base_m: float, cfg: dict) -> list[dict]:
    """장 안쪽 폭·높이·깊이를 잴 곳: [{key, xz 세계 m, y 바닥에서 m}]. 장 가운데·돌림·칸 바닥 높이를 따른다.
    폭은 장 앞면 가운데, 높이는 오른쪽 안 모서리, 깊이는 왼쪽 옆판 안쪽 가운데."""
    from .cabinet import _designed, cavity_floor_mm

    o, p = cfg["outer_mm"], cfg["parts"]
    if cfg["kind"] == "tvwall":
        left = right = p.get("side_w", 0)
    else:
        left = sum(p.get(k, 0) for k in ("side_l", "filler_l", "end_l"))
        right = sum(p.get(k, 0) for k in ("side_r", "filler_r", "end_r"))
    u0, u1 = (-o["w"] / 2 + left) / 1000, (o["w"] / 2 - right) / 1000
    back, front = (-o["d"] / 2 + p.get("back", 0)) / 1000, o["d"] / 2 / 1000
    y0 = (base_m or 0) + cavity_floor_mm(cfg) / 1000
    h = max(_designed(cfg)["h"], 0) / 1000
    u = (math.cos(yaw - math.pi / 2), math.sin(yaw - math.pi / 2))
    f = (math.cos(yaw), math.sin(yaw))
    cx, cz = center_xz

    def pt(a: float, b: float) -> list[float]:
        return [round(cx + u[0] * a + f[0] * b, 4), round(cz + u[1] * a + f[1] * b, 4)]

    return [{"key": "w_mm", "xz": pt((u0 + u1) / 2, front), "y": round(y0 + h * 0.45, 3)},
            {"key": "h_mm", "xz": pt(max(u1 - 0.08, (u0 + u1) / 2), front), "y": round(y0 + h * 0.75, 3)},
            {"key": "d_mm", "xz": pt(u0 + 0.02, (back + front) / 2), "y": round(y0 + h * 0.25, 3)}]
