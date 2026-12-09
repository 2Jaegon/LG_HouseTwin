"""이중 커튼 1세트(속 시어 + 겉 웨이브) 사양 숫자. Blender 없이 읽힌다.

모든 치수는 mm. 서버(recommender/curtain.py)·웹(curtain3d.js)·Blender(bl_build.py)가 이 계산을 쓴
`data/curtains/double_wave.json`을 읽는다. 사양 파일은 손으로 고치지 말고 `python designs.py --write`로 다시 쓴다.
근거: docs/curtain-double-2026-12-09.design.md §3·§5. 사진 1 = 속커튼 단독, 사진 2 = 겉커튼 단독, 사진 3 = 두 겹 설치.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SPEC_PATH = ROOT / "data/curtains/double_wave.json"


def sine_arc_mm(pitch_mm: float, amp_mm: float) -> float:
    """물결 한 주기(폭 pitch, 진폭 amp)의 사인 곡선 길이. 400칸 꺾은선으로 잰다."""
    n = 400
    pts = [(pitch_mm * i / n, amp_mm * math.sin(2 * math.pi * i / n)) for i in range(n + 1)]
    return sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))


def amp_for_arc(pitch_mm: float, arc_mm: float) -> float:
    """곡선 길이가 arc가 되는 진폭 (이분법, 0.01 mm 안). 원단 길이를 지키며 물결을 모을 때 쓴다."""
    if arc_mm <= pitch_mm:
        return 0.0
    lo, hi = 0.0, arc_mm
    while hi - lo > 0.001:
        mid = (lo + hi) / 2
        if sine_arc_mm(pitch_mm, mid) < arc_mm:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def _up5(v: float) -> int:
    return int(math.ceil(v / 5.0) * 5)


LAYERS = {
    # 사진 1: 아이보리 반투명, 잔 물결. 모인 간격은 시어라 더 얇게 (추정)
    "inner": {"prefix": "Inner", "pitch_closed_mm": 100, "pitch_stack_mm": 28, "fullness": 2.2,
              "modules_max": 40, "material": "Inner_Sheer", "mesh": "InnerModule",
              "color_hex": "#F2EDE2", "color_basis": "photo1_estimate"},  # 속 색은 고정 (사진 1 아이보리, 상대 밝기 추정)
    # 사진 2: 크림 불투명, 규칙적인 S자 물결. 모인 간격 = 일반 웨이브 테이프 글라이더 2개 폭 (추정)
    "outer": {"prefix": "Outer", "pitch_closed_mm": 120, "pitch_stack_mm": 32, "fullness": 2.0,
              "modules_max": 32, "material": "Outer_Fabric", "mesh": "OuterModule"},
}

COLORS = [
    {"id": "cream", "label": "크림", "hex": "#E8DCC3", "basis": "photo2_estimate"},
    {"id": "beige", "label": "베이지", "hex": "#D8C6B0", "basis": "photo3_estimate"},
    {"id": "ivory", "label": "아이보리", "hex": "#EFE9DC", "basis": "none"},
    {"id": "light_grey", "label": "라이트 그레이", "hex": "#CDCBC6", "basis": "none"},
    {"id": "greige", "label": "그레이지", "hex": "#B4AB9E", "basis": "none"},
    {"id": "charcoal", "label": "차콜", "hex": "#4B4946", "basis": "none"},
]

BASIS = {
    "layers": "사진 1·2 모두 가운데서 갈라지는 2장 → 속·겉 모두 양쪽 열림. 속은 창 쪽, 겉은 실내 쪽 (요청).",
    "pitch": "닫힘 물결 간격은 사진 1·2의 물결 수로 추정. 모인 간격은 일반 웨이브 테이프 기준 추정.",
    "fullness": "원단 배수(원단 폭 / 레일 폭)는 일반 웨이브 커튼 값으로 추정. 원단 길이를 지키며 진폭을 계산.",
    "rail_z": "속 레일 = 모인 속 물결 반폭 + 15 mm(벽에 안 닿게). 겉 레일 = 속 레일 + 두 모인 반폭 + 10 mm. 계산값, Fusion에서 다시 잼.",
    "rail_y": "사진 1~3 모두 천장에서 바로 내려옴 → 천장형 기본. 벽 상단형은 창 위 150 mm 추정.",
    "floor_gap": "사진 1·2: 밑단이 바닥에 거의 닿음 → 10 mm 추정.",
    "colors": "cream·beige는 같은 사진의 흰 천장·소파와 견준 상대 밝기 추정(사진 픽셀을 원색으로 쓰지 않음). 나머지는 사진 근거 없음.",
}


def spec() -> dict:
    layers = {}
    for key, L in LAYERS.items():
        arc = L["fullness"] * L["pitch_closed_mm"]
        layers[key] = {**L, "amp_closed_mm": round(amp_for_arc(L["pitch_closed_mm"], arc), 1),
                       "amp_stack_mm": round(amp_for_arc(L["pitch_stack_mm"], arc), 1)}
    inner_z = _up5(layers["inner"]["amp_stack_mm"] + 15)
    outer_z = _up5(inner_z + layers["inner"]["amp_stack_mm"] + layers["outer"]["amp_stack_mm"] + 10)
    return {
        "key": "double_wave", "label": "이중 커튼 (속 시어 + 겉 웨이브)",
        "glb": "models/curtains/double_wave.glb", "thumb": "models/curtains/double_wave.png",
        "ref": {"rail_top_mm": 2300, "rail_len_mm": 3000},
        "rail": {"h_mm": 30, "body_ref_len_mm": 1000, "cap_mm": 15, "inner_z_mm": inner_z, "outer_z_mm": outer_z,
                 "len_min_mm": 600, "len_max_mm": 6000, "brackets_max": 8, "wall_top_above_window_mm": 150,
                 "ceiling_margin_mm": 30, "panel_top_below_rail_mm": 30},
        "floor_gap_mm": 10, "overlap_mm": 20,
        "morph": {"stack": 0, "drop": 1, "drop_ref_mm": 1000},
        "layers": layers,
        "colors": COLORS, "default_color": "cream",
        "basis": BASIS,
    }


def ref_counts(s: dict) -> dict:
    """기준 레일(창 = 레일, 확장 0)에서 한쪽 패널의 칸 수. 서버 recommender.curtain._count와 같은 규칙 (테스트로 묶음)."""
    W = s["ref"]["rail_len_mm"] / 2 + s["overlap_mm"] / 2 - s["rail"]["cap_mm"]
    return {k: max(2, min(L["modules_max"], round(W / L["pitch_closed_mm"]))) for k, L in s["layers"].items()}


def write_spec(path: Path = SPEC_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(spec(), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    if "--write" in sys.argv:
        write_spec()
        print(SPEC_PATH)
    else:
        print(json.dumps(spec(), ensure_ascii=False, indent=1))
