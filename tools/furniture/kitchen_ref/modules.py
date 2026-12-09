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

from recommender import kitchen_palette, style_ref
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
# 가전 칸·싱크는 폭을 늘리지 않는다 (가전 공식 기준·싱크 볼)
FIXED_W = set(HOST_KINDS) | {"sink"}
FIXED_PRESETS = {"over_fridge"}  # 냉장고 위 장은 냉장고 칸 폭을 따른다

K1_WHITE = {"front": "warmwhite_matte", "body": "warmwhite_matte"}
K1_ISLAND = {"front": "marble_white_panel", "body": "marble_white_panel", "accent": "oak_medium", "handle": "groove_oak",
             "top": "steel_brushed"}
PRESET_DIMS = {"w": P, "h": P, "d": P}


def _f(panel: str) -> dict:
    return {"front": panel, "body": panel}


def _m(module_id, preset, finish, photo_ids, status, evidence, mount="floor", parts=None, dims=PRESET_DIMS):
    return {"module_id": module_id, "preset": preset, "cab": {"finish": finish, **({"parts": parts} if parts else {})},
            "mount": mount, "anchor": "wall_bottom_back" if mount == "wall" else "floor_center", "photo_ids": photo_ids,
            "status": status, "evidence": evidence, "dims_basis": dict(dims)}


MODULES: list[dict] = [
    # K1 (사진 1·2)
    _m("km_tall_pantry_groove", "tall_pantry", {**K1_WHITE, "handle": "groove_alu"}, [1, 2, 8], "new",
       "오른쪽 벽·뒤 벽 끝 천장까지 키큰장, 문 옆 세로 J 홈 (홈은 새 부재, 높이 30·들임 15 기획 추정)"),
    _m("km_bay_oven_groove", "bay_oven", {**K1_WHITE, "handle": "groove_alu"}, [1], "new",
       "뒤 벽 왼쪽 빌트인 오븐 키큰장. 오븐 칸 치수는 고른 오븐 모델의 공식 기준으로 다시 계산한다"),
    _m("km_wall_door", "wall_door", {**K1_WHITE, "handle": "push"}, [1, 2, 4, 9, 10, 11], "reuse", "창 위 상부장, 손잡이 없음 (푸시)",
       mount="wall"),
    _m("km_base_door", "base_door", {**K1_WHITE, "handle": "push"}, [1, 4, 9, 10, 11], "reuse", "뒤 벽 하부장, 손잡이 없음 (푸시)"),
    _m("km_base_drawer3_island_groove_oak", "base_drawer3", K1_ISLAND, [1, 2], "new",
       "아일랜드 3단 서랍. 대리석 도어, 서랍 줄 사이 오크 홈, 오크 걸레받이", parts={"island": True}),
    _m("km_sink_800_island", "sink_800", K1_ISLAND, [1, 2, 3, 8], "new", "아일랜드 가운데 싱크·정수기 수전 (수전 모델은 모름)",
       parts={"island": True}),
    _m("km_bay_cooktop_island", "bay_cooktop", K1_ISLAND, [1, 3, 8, 11], "new",
       "아일랜드 오른쪽 끝 인덕션 하부장. 인덕션 모델·후드 방식은 사진으로 확인 불가", parts={"island": True}),
    # K2~K10: 새 모양만 더한다. 모양이 K1과 같고 색만 다르면 모듈을 늘리지 않고 마감 조합으로 바꾼다 (photo_map.json)
    _m("km_base_drawer2_island_groove", "base_drawer2", {**_f("wenge_dark"), "handle": "groove_black", "top": "marble_darkvein"},
       [3, 8, 10], "modify", "아일랜드 2단 서랍 + 줄 사이 가로 홈. 기존 2단 서랍장에 K1 홈 손잡이를 단 것", parts={"island": True}),
    _m("km_wall_niche", "wall_niche", {**_f("greige_matte"), "handle": "push"}, [3, 12], "reuse",
       "상부장 아래 석재 뒷판이 보이는 열린 니치", mount="wall"),
    _m("km_bay_oven", "bay_oven", {**_f("greige_matte"), "handle": "push"}, [3, 7], "reuse",
       "손잡이 없는 오븐 키큰장. 오븐 칸은 고른 오븐 모델의 공식 기준으로 다시 계산한다"),
    _m("km_bay_fridge", "bay_fridge", {**_f("greige_matte"), "handle": "push"}, [3, 5, 6, 7], "reuse",
       "빌트인 냉장고 칸. 칸 치수는 고른 냉장고의 공식 외형·이격으로 정한다 (사진 비례로 덮어쓰지 않음)",
       dims={"w": OFF, "h": OFF, "d": OFF}),
    _m("km_over_fridge", "over_fridge", {**_f("greige_matte"), "handle": "push"}, [3, 5, 7], "reuse",
       "냉장고 위 수납장", mount="wall"),
    _m("km_tall_pantry", "tall_pantry", {**_f("plaster_lightgreige"), "handle": "push"}, [4, 10, 11, 12], "reuse",
       "손잡이 없는 키큰장 (천장까지 판·숨은 문 포함)"),
    _m("km_tall_cafe", "tall_cafe", {**_f("charcoal_oak"), "handle": "push"}, [4], "reuse", "커피머신·오븐이 든 가전 니치 키큰장"),
    _m("km_base_door_island", "base_door", {**_f("charcoal_matte"), "handle": "push", "top": "ceramic_dark"}, [4, 7], "reuse",
       "손잡이 없는 아일랜드 하부장. 섬은 하부장을 섬 표시로 모아 만들고, 끝 판이 바닥까지 내려오는 모양은 설계안 섬 빌더의 "
       "waterfall을 쓴다 (수납형 island 프리셋은 Python 부재 규칙이 없어 모듈로 쓰지 않음)", parts={"island": True}),
    _m("km_tall_pantry_bar", "tall_pantry", {**_f("plaster_greige"), "handle": "black"}, [5, 7, 8], "reuse",
       "키큰장 + 짙은 금속 세로 막대 손잡이"),
    _m("km_tall_cafe_bar", "tall_cafe", {**_f("plaster_greige"), "handle": "black"}, [5, 6], "reuse",
       "가운데 가전 니치 칸 + 가로 막대 손잡이. 인출 선반 용도는 확인 필요"),
    _m("km_base_drawer2", "base_drawer2", {**_f("warmwhite_matte"), "handle": "push", "top": "stone_lightgreige"}, [9], "reuse",
       "손잡이 없는 2단 서랍"),
    _m("km_bay_dishwasher", "bay_dishwasher", {**_f("warmwhite_matte"), "handle": "push", "top": "stone_lightgreige"}, [9], "reuse",
       "식기세척기 칸. 칸 치수는 고른 식세기 공식 기준"),
    _m("km_sink_800", "sink_800", {**_f("warmwhite_matte"), "handle": "push", "top": "stone_lightgreige"}, [9], "reuse",
       "벽 쪽 싱크 하부장"),
    _m("km_bay_cooktop", "bay_cooktop", {**_f("warmwhite_matte"), "handle": "push", "top": "stone_lightgreige"}, [9, 12], "reuse",
       "인덕션 + 2단 서랍 (벽 쪽, 니치 안 포함)"),
    _m("km_bay_hood", "bay_hood", {**_f("warmwhite_matte"), "handle": "push"}, [10], "reuse", "상부장 줄 안의 숨김 후드장",
       mount="wall"),
    _m("km_base_door_island_groove", "base_door", {**_f("cream_matte"), "handle": "groove_brass", "top": "marble_white"}, [11],
       "modify", "아일랜드 여닫이 + 얇은 골드 홈. 기존 여닫이 하부장에 K1 홈 손잡이를 단 것", parts={"island": True}),
    _m("km_wall_flap", "wall_flap", {**_f("plaster_lightgreige"), "handle": "push"}, [12], "reuse", "니치 위 플랩 상부장",
       mount="wall"),
    _m("km_sink_800_island_push", "sink_800", {**_f("plaster_lightgreige"), "handle": "push", "top": "stone_lightgreige"}, [12],
       "reuse", "아일랜드 큰 싱크, 문 손잡이 안 보임 (보조 싱크·팝업 콘센트는 모델링하지 않음)", parts={"island": True}),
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
    fixed = cab["kind"] in FIXED_W or m["preset"] in FIXED_PRESETS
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


PHOTO_MAP = Path(__file__).with_name("photo_map.json")
WALL_Y_MM, ISLAND_AISLE_MM = 1450.0, 1100.0  # 줄 세우기 그림용 (배치 규칙이 아님)


def _palette_group(m: dict, cab: dict) -> str:
    if (m["cab"].get("parts") or {}).get("island"):
        return "island"
    return kitchen_palette.group_of(cab["kind"], "wall" if m["mount"] == "wall" else None, cab["outer_mm"]["h"])


def lineup(ref_id: str) -> dict:
    """갤러리 썸네일용 줄 세우기. 그 주방 사진 크롭이 가리킨 모듈만, 크롭 순서대로, 그 주방 마감 조합을 입힌다.
    배치안이 아니다 (치수 맞춤·동선 판정 없음). place_mm = 왼쪽 끝 x · 바닥 y · 뒷면 z (mm, 정면 +Z).
    마감은 설계안에 마감 조합을 입힐 때(_asm_apply_palette)와 같다: 그룹 마감 + 상판(counter·island_counter), accent는 조합에 있을 때만."""
    ref = next(r for r in style_ref.builtin() if r.referenceId == ref_id)
    pal = kitchen_palette.get(ref.paletteId)
    pm = json.loads(PHOTO_MAP.read_text(encoding="utf-8"))
    by_id = {m["module_id"]: m for m in MODULES}
    order: list[str] = []
    for p in ref.analyzed_by["photo_ids"]:
        for c in pm[str(p)]["crops"]:
            if c["target"] in by_id and c["target"] not in order:
                order.append(c["target"])
    groups = pal["groups"]
    tops = {"lower": groups.get("counter"), "island": groups.get("island_counter")}
    recs = []
    for mid in order:
        m = by_id[mid]
        g = _palette_group(m, _cab(m))
        fin = {k: v for k, v in m["cab"]["finish"].items() if k != "accent"}
        fin.update(groups.get(g) or {})
        fin.update(tops.get(g) or {})
        r = module_record({**m, "cab": {**m["cab"], "finish": fin}})
        r["palette_group"] = g
        r["row"] = "island" if g == "island" else "wall" if m["mount"] == "wall" else "back"
        recs.append(r)
    back = [r for r in recs if r["row"] == "back"]
    x = 0.0
    for r in back:
        r["place_mm"] = {"x": x, "y": 0.0, "z": 0.0}
        x += r["outer_mm"]["w"]
    back_w, back_d = x, max((r["outer_mm"]["d"] for r in back), default=600.0)
    tall = [(r["place_mm"]["x"], r["place_mm"]["x"] + r["outer_mm"]["w"]) for r in back if r["palette_group"] == "tall"]
    x = next((r["place_mm"]["x"] for r in back if r["palette_group"] == "lower"), 0.0)
    for r in (r for r in recs if r["row"] == "wall"):
        w = r["outer_mm"]["w"]
        while (hit := next((t for t in tall if x < t[1] and x + w > t[0]), None)):
            x = hit[1]
        r["place_mm"] = {"x": x, "y": WALL_Y_MM, "z": 0.0}
        x += w
    isl = [r for r in recs if r["row"] == "island"]
    x = max(0.0, (back_w - sum(r["outer_mm"]["w"] for r in isl)) / 2)
    for r in isl:
        r["place_mm"] = {"x": x, "y": 0.0, "z": back_d + ISLAND_AISLE_MM}
        x += r["outer_mm"]["w"]
    return {"reference_id": ref_id, "palette_id": ref.paletteId, "title": ref.title, "modules": recs}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", required=True, help="기록을 쓸 폴더 (저장소 밖)")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    recs = [module_record(m) for m in MODULES]
    (out / "modules.json").write_text(json.dumps(recs, ensure_ascii=False, indent=1), encoding="utf-8")
    refs = sorted(r.referenceId for r in style_ref.builtin() if r.referenceId.startswith("ref_k"))
    lus = [lineup(rid) for rid in refs]
    (out / "lineups.json").write_text(json.dumps(lus, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"모듈 {len(recs)}개 → {out / 'modules.json'}, 줄 세우기 {len(lus)}개 → {out / 'lineups.json'}")


if __name__ == "__main__":
    main()
