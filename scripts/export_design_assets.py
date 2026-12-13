"""우리 맞춤장 종류와 마감을 팀원의 레퍼런스 연결 양식(CSV)으로 뽑는다 (docs/hauni-flow/REFERENCE_PLAN.md L1).

    uv run python scripts/export_design_assets.py            # data/design_assets/에 쓴다
    uv run python scripts/export_design_assets.py 다른폴더

장은 3D 파일이 아니라 코드가 치수에 맞춰 그리므로 asset_path에는 그 코드를 적는다.
모르는 값(무늬 실제 크기, 그림 파일)은 비워 둔다. 거칠기·금속성은 화면 코드(cabinetfinish.js)가 종류별로 정해 여기서도 비운다.
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "recommender"))

from recommender.cabinet import _NO_HANDLE, DOOR_PROFILE_KINDS, KINDS, OUTER_RANGE, PART_RANGE, STYLES, palette  # noqa: E402

OUT_DIR = ROOT / "data" / "design_assets"
MODEL_COLS = ["model_asset_id", "asset_path", "module_type", "supported_rooms", "material_slots", "dimension_parameters",
              "door_profiles", "handle_profiles", "geometry_constraints", "availability_status", "review_note"]
MATERIAL_COLS = ["material_preset_id", "display_name", "appearance_family", "base_color", "base_color_texture_asset", "normal_texture_asset",
                 "roughness_texture_asset", "roughness", "metalness", "pattern_scale_mm", "grain_direction", "applicable_slots",
                 "availability_status", "review_note"]

# 장 종류 → 팀원 부위 낱말(component-vocabulary.json). 줄(band)로 정하고, 다른 것만 따로 적는다
_PART_BY_BAND = {"wall": "upper_cabinet", "base": "base_cabinet", "tall": "tall_cabinet", "floor": "island_cabinet"}
_PART = {"counter": "countertop", "tvwall": "tv_unit", "low": "living_storage", "low_wall": "living_storage", "filler": "", "end_panel": ""}
_LIVING = {"tvwall": "living", "low": "kitchen|living", "low_wall": "kitchen|living", "glass_tall": "kitchen|living", "tall": "kitchen|living",
           "wall": "kitchen|living", "base": "kitchen|living"}
_PLAIN = ("counter", "filler", "end_panel", "dishwasher")  # 우리가 그리는 앞면이 없다
_SLOTS = {"panel": "front|body|accent", "top": "top", "handle": "handle", "glass": "glass"}


def _doors(kind: str, spec: dict) -> list[str]:
    if spec.get("glass"):
        return ["glass"]
    if kind in STYLES:
        return list(STYLES[kind])
    if kind in _PLAIN:
        return []
    return [name for part, name in (("doors", "door"), ("drawers", "drawer")) if spec["parts"].get(part)]


def _slots(kind: str, spec: dict, doors: list[str]) -> list[str]:
    if kind == "counter":
        return ["top"]
    out = ["body"]
    if doors and doors != ["glass"]:
        out.insert(0, "front")
    if spec["parts"].get("counter"):
        out.append("top")
    if doors and kind not in _NO_HANDLE:
        out.append("handle")
    if doors == ["glass"]:
        out.append("glass")
    if spec["parts"].get("toe_kick"):
        out.append("accent")
    return out


def model_rows() -> list[dict]:
    handles = "|".join(f["id"] for f in palette()["handle"])
    rows = []
    for kind, spec in KINDS.items():
        doors = _doors(kind, spec)
        slots = _slots(kind, spec, doors)
        w, h, d = spec["outer"]
        counts = [k for k in ("doors", "drawers", "shelves") if k in spec["parts"]]
        notes = [spec["label"]]
        if spec.get("host"):
            notes.append("가전 자리: " + ", ".join(spec["host"]))
        if "open" in doors:
            notes.append("open = 문 없는 선반장")
        if kind in DOOR_PROFILE_KINDS:
            doors = [*doors, "shaker"]
            notes.append("shaker = 몰딩 도어(parts.door_profile). 여닫이 문에만, 손잡이는 steel·black·brass")
        rows.append(dict(zip(MODEL_COLS, [
            kind, "services/recommender/recommender/cabinet.py; apps/web/js/cabinet.js", _PART.get(kind, _PART_BY_BAND.get(spec.get("band"), "")),
            _LIVING.get(kind, "kitchen"), "|".join(slots),
            "; ".join([f"w={w}", f"h={h}", f"d={d}"] + [f"{k}={PART_RANGE[k][0]}~{PART_RANGE[k][1]}" for k in counts]),
            "|".join(doors), handles if "handle" in slots else "",
            "바깥 크기 한계 mm: " + ", ".join(f"{a} {lo}~{hi}" for a, (lo, hi) in OUTER_RANGE.items()) + ". 실제 놓을 수 있는지는 설치 판정이 정한다",
            "available", " / ".join(notes)])))
    return rows


def material_rows() -> list[dict]:
    rows = []
    for group in ("panel", "top", "handle", "glass"):
        for f in palette()[group]:
            grain = {"h": "horizontal"}.get(f.get("grain"), "vertical") if f["kind"] == "wood" else ""
            rows.append({**dict.fromkeys(MATERIAL_COLS, ""), "material_preset_id": f["id"], "display_name": f["label"], "appearance_family": f["kind"],
                         "base_color": f.get("hex") or "", "grain_direction": grain, "applicable_slots": _SLOTS[group],
                         "availability_status": "available", "review_note": "화면에서 보기 위한 근사 색. 실제 자재 색·제품이 아님"})
    return rows


def write(out_dir: Path = OUT_DIR) -> None:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, cols, rows in (("model-assets.csv", MODEL_COLS, model_rows()), ("material-presets.csv", MATERIAL_COLS, material_rows())):
        with (out_dir / name).open("w", encoding="utf-8-sig", newline="") as f:  # 엑셀에서 한글이 깨지지 않게 BOM
            w = csv.DictWriter(f, cols, lineterminator="\n")
            w.writeheader()
            w.writerows(rows)


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT_DIR
    write(target)
    print(f"장 {len(model_rows())}종, 마감 {len(material_rows())}종 → {target}")
