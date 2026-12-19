"""벽에 거는 장의 높이 줄 (지예 12-19). 화면 apps/web/js/wallmount.js rowDefault와 같은 규칙, docs/specs/fit-rules.md '벽에 거는 장 줄 맞추기'."""
from __future__ import annotations

import math

from .cabinet import KINDS

PLANE_M = 0.25  # 등이 이 안이면 같은 벽에 건 장


def _back(xz, yaw: float, depth: float) -> float:
    return xz[0] * math.cos(yaw) + xz[1] * math.sin(yaw) - depth / 2


def row_base_m(kind: str, size_m, center_xz, yaw_rad: float, placements, skip: str | None = None) -> float | None:
    """높이를 안 정한 장의 밑면: 같은 벽에 건 같은 높이 구간 장 중 가장 높은 위 끝에 맞춘다. 맞출 장이 없으면 None(제 기본 높이)."""
    spec = KINDS[kind]
    here = _back(center_xz, yaw_rad, size_m[2])
    tops = []
    for q in placements:
        k = KINDS.get((q.get("cab") or {}).get("kind"), {})
        if q.get("placement_id") == skip or not q.get("size_m") or not k.get("hang") or k["band"] != spec["band"]:
            continue
        if math.cos(q["yaw_rad"] - yaw_rad) > 0.996 and abs(_back(q["center_xz"], yaw_rad, q["size_m"][2]) - here) < PLANE_M:
            tops.append((q.get("base_m") or 0.0) + q["size_m"][1])
    base = max(tops) - size_m[1] if tops else None
    return round(base, 3) if base is not None and base >= spec["hang"] / 2000 else None
