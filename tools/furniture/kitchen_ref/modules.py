"""주방 사진 모듈 표 → 모듈 기록(JSON). Blender 없이 돈다 (bl_modules.py가 이 기록으로 GLB를 만든다).

모듈은 새 GLB 가구가 아니라 기존 파라메트릭 장(`decor:cab_<kind>`) 프리셋에 마감·부재 설정을 얹은 것이다.
- 같은 모양(프리셋·부재 설정·손잡이 형식)은 한 번만 둔다. 색만 다르면 마감(팔레트) 바꾸기다.
- 폭을 바꾸면 문 분할만 다시 계산한다. 판 두께·홈·걸레받이 높이는 그대로다 (cabinet_layout 규칙).
- 단위: 기록 mm, GLB m. Y-up, 정면 +Z. 기준점은 anchor_rule에 적는다.

실행: uv run python tools/furniture/kitchen_ref/modules.py --out <폴더>
"""
from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path

from recommender.assembly import HOST_KINDS, rule
from recommender.cabinet import DEFAULT_FINISH, envelope_mm, interior, normalize
from recommender.runs import preset_cfg
from worker.cabinet_parts import cabinet_layout
from worker.glb import finish_role

P, OFF, PHOTO, EST = "preset", "official", "photo_proportion", "planning_estimate"
ANCHOR_RULE = {
    "floor_center": "원점 = 장 바닥 외곽 중심 (x 가운데, 바닥 y 0, 앞뒤 z 가운데)",
    "wall_bottom_back": "원점 = 장 밑면과 뒷면이 만나는 선의 가운데 (벽에 붙는 면 z 0, 밑면 y 0)",
}
UNITS = {"glb": "m", "metadata": "mm", "up": "+Y", "front": "+Z"}
FIXED_W = set(HOST_KINDS) | {"sink"}  # 가전 칸·싱크는 폭을 늘리지 않는다 (가전 공식 기준·싱크 볼)

K1_WHITE = {"front": "warmwhite_matte", "body": "warmwhite_matte"}
K1_ISLAND = {"front": "marble_white_panel", "body": "marble_white_panel", "accent": "oak_medium", "handle": "groove_oak",
             "top": "steel_brushed"}
PRESET_DIMS = {"w": P, "h": P, "d": P}


def _m(module_id, preset, finish, photo_ids, status, evidence, mount="floor", parts=None, dims=PRESET_DIMS):
    return {"module_id": module_id, "preset": preset, "cab": {"finish": finish, **({"parts": parts} if parts else {})},
            "mount": mount, "anchor": "wall_bottom_back" if mount == "wall" else "floor_center", "photo_ids": photo_ids,
            "status": status, "evidence": evidence, "dims_basis": dict(dims)}


MODULES: list[dict] = [
    # K1 (사진 1·2)
    _m("km_tall_pantry_groove", "tall_pantry", {**K1_WHITE, "handle": "groove_alu"}, [1, 2], "new",
       "오른쪽 벽·뒤 벽 끝 천장까지 키큰장, 문 옆 세로 J 홈 (홈은 새 부재, 높이 30·들임 15 기획 추정)"),
    _m("km_bay_oven_groove", "bay_oven", {**K1_WHITE, "handle": "groove_alu"}, [1], "new",
       "뒤 벽 왼쪽 빌트인 오븐 키큰장. 오븐 칸 치수는 고른 오븐 모델의 공식 기준으로 다시 계산한다"),
    _m("km_wall_door", "wall_door", {**K1_WHITE, "handle": "push"}, [1], "reuse", "창 위 상부장, 손잡이 없음 (푸시)", mount="wall"),
    _m("km_base_door", "base_door", {**K1_WHITE, "handle": "push"}, [1], "reuse", "뒤 벽 하부장, 손잡이 없음 (푸시)"),
    _m("km_base_drawer3_island_groove_oak", "base_drawer3", K1_ISLAND, [1, 2], "new",
       "아일랜드 3단 서랍. 대리석 도어, 서랍 줄 사이 오크 홈, 오크 걸레받이", parts={"island": True}),
    _m("km_sink_800_island", "sink_800", K1_ISLAND, [1, 2], "new", "아일랜드 가운데 싱크·정수기 수전 (수전 모델은 모름)",
       parts={"island": True}),
    _m("km_bay_cooktop_island", "bay_cooktop", K1_ISLAND, [1, 2], "new",
       "아일랜드 오른쪽 끝 인덕션 하부장. 인덕션 모델·후드 방식은 사진으로 확인 불가", parts={"island": True}),
]


def _cab(m: dict, w: float | None = None) -> dict:
    cfg = preset_cfg(m["preset"])
    over = copy.deepcopy(m.get("cab") or {})
    cfg["parts"].update(over.get("parts") or {})
    cfg["finish"] = {**DEFAULT_FINISH, **(over.get("finish") or {})}
    if w is not None:
        cfg["outer_mm"]["w"] = w
    return normalize(cfg)


def _role_finish(cab: dict, role: str) -> tuple[str, str | None]:
    """부재 역할 → (마감 그룹, 마감 id). 싱크볼·수전은 웹(cabinet3d.js)·worker.glb처럼 늘 스테인리스."""
    if role in ("bowl", "faucet"):
        return "handle", "steel"
    return finish_role(cab, role)


def module_record(m: dict, w: float | None = None) -> dict:
    """모듈 하나 → 부재 상자(기준점 좌표, mm)·부재별 마감 id·편집 범위. w를 주면 그 폭으로 다시 나눈다."""
    cab = _cab(m, w)
    lay = cabinet_layout(cab)
    o = cab["outer_mm"]
    dz = o["d"] / 2 if m["anchor"] == "wall_bottom_back" else 0.0
    parts = []
    for p in lay["parts"]:
        x0, y0, z0, x1, y1, z1 = p["box"]
        parts.append({"name": p["name"], "role": p["role"], "box": [x0, y0, round(z0 + dz, 1), x1, y1, round(z1 + dz, 1)]})
    groups = {p["name"]: _role_finish(cab, p["role"]) for p in parts}
    cavity = lay.get("cavity")
    if cavity is None and cab["kind"] in ("fridge", "oven_tall", "dishwasher"):
        cavity = {k: v for k, v in interior(cab).items() if k != "source"}
    fixed = cab["kind"] in FIXED_W
    return {
        "module_id": m["module_id"], "preset": m["preset"], "kind": cab["kind"], "outer_mm": dict(o),
        "envelope_mm": envelope_mm(cab), "finish": dict(cab["finish"]), "parts": parts,
        "part_material": {k: v[1] for k, v in groups.items()}, "part_group": {k: v[0] for k, v in groups.items()},
        "cavity_mm": cavity,
        "editable": {"w": [o["w"], o["w"]] if fixed else [rule("storage_min_w"), rule("storage_max_w")],
                     "parts": [k for k in ("doors", "drawers", "hinge", "shelves", "style") if k in cab["parts"]],
                     "finish": ["front", "body", "top", "handle", "accent"]},
        "mount": m["mount"], "anchor": m["anchor"], "anchor_rule": ANCHOR_RULE[m["anchor"]], "units": dict(UNITS),
        "photo_ids": list(m["photo_ids"]), "status": m["status"], "evidence": m["evidence"], "dims_basis": dict(m["dims_basis"]),
        "cab": {k: copy.deepcopy(cab[k]) for k in ("kind", "mode", "outer_mm", "parts", "finish", "preset") if k in cab},
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", required=True, help="기록을 쓸 폴더 (저장소 밖)")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    recs = [module_record(m) for m in MODULES]
    (out / "modules.json").write_text(json.dumps(recs, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"모듈 {len(recs)}개 → {out / 'modules.json'}")


if __name__ == "__main__":
    main()
