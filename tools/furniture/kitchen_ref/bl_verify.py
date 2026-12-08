"""Blender: 내보낸 GLB를 빈 장면에 다시 열어 약속을 검사한다 → <out>/qa-glb.json.

검사: extras의 모듈 기록 · 부재 수와 이름(역할 접두) · 외경 ±1 mm (손잡이·수전 뺀 몸체 = outer,
전체 = outer + 돌출) · 바닥 0 · 원점 규칙(floor_center / wall_bottom_back) · 정면 +Z(front 메시가 가장 앞) ·
재질 이름 = 기록의 마감 id, 팔레트에 있는 id · 무늬 종류는 텍스처 포함 · 조명·카메라 없음.

실행: blender -b --factory-startup --python tools/furniture/kitchen_ref/bl_verify.py -- --out <폴더>
"""
import argparse
import json
import sys
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[3]
FINISHES = ROOT / "data" / "finishes" / "cabinet_finishes.json"
ROLES = {"front", "body", "top", "handle", "glass", "kick", "gap", "bowl", "faucet", "frame", "light", "shelf"}
PATTERNED = {"wood", "stone", "stone_veined", "travertine", "plaster"}
TOL_MM = 1.0


def _args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    return ap.parse_args(argv)


def _bbox(objs):
    pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    return Vector(map(min, *pts)), Vector(map(max, *pts))


def check(glb: Path, fins: dict) -> dict:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(glb), import_scene_extras=True)
    bpy.context.view_layer.update()
    objs = list(bpy.data.objects)
    issues = []
    roots = [o for o in objs if "module_record" in o.keys()]
    if len(roots) != 1:
        return {"module_id": glb.stem, "glb": glb.name, "ok": False, "issues": ["extras에 module_record가 없음"]}
    rec = json.loads(roots[0]["module_record"])
    if rec["module_id"] != glb.stem:
        issues.append(f"module_id 불일치 {rec['module_id']}")
    if rec.get("units", {}).get("glb") != "m":
        issues.append("units.glb != m")
    lights = [o.name for o in objs if o.type in ("LIGHT", "CAMERA")]
    if lights:
        issues.append(f"조명·카메라 있음 {lights}")
    meshes = [o for o in objs if o.type == "MESH"]
    parts = {p["name"]: p for p in rec["parts"]}
    if len(meshes) != len(parts):
        issues.append(f"메시 {len(meshes)}개 ≠ 부재 {len(parts)}개")
    role_of = {}
    for o in meshes:
        role, _, name = o.name.partition("__")
        role_of[o.name] = role
        if role not in ROLES:
            issues.append(f"역할 접두 밖 {o.name}")
        p = parts.get(name)
        if p is None or p["role"] != role:
            issues.append(f"기록에 없는 부재 {o.name}")
            continue
        mats = [s.material.name for s in o.material_slots if s.material]
        want = rec["part_material"][name]
        if mats != [want]:
            issues.append(f"{o.name} 재질 {mats} ≠ {want}")
        group = rec["part_group"][name]
        f = fins.get(group, {}).get(want)
        if f is None:
            issues.append(f"{o.name} 마감 {group}/{want}가 팔레트에 없음")
        elif f.get("kind") in PATTERNED:
            m = o.material_slots[0].material if o.material_slots else None
            texs = [n for n in (m.node_tree.nodes if m and m.node_tree else []) if n.type == "TEX_IMAGE" and n.image]
            if not texs or texs[0].image.size[0] == 0:
                issues.append(f"{o.name} 무늬({f['kind']})인데 텍스처 없음")
    core = [o for o in meshes if role_of[o.name] not in ("handle", "faucet")]
    lo, hi = _bbox(core)
    flo, fhi = _bbox(meshes)
    o_mm, env = rec["outer_mm"], rec["envelope_mm"]
    got = {"w": (hi.x - lo.x) * 1000, "h": (hi.z - lo.z) * 1000, "d": (hi.y - lo.y) * 1000}
    full = {"w": (fhi.x - flo.x) * 1000, "h": (fhi.z - flo.z) * 1000, "d": (fhi.y - flo.y) * 1000}
    want_full = {"w": o_mm["w"], "h": o_mm["h"] + env.get("top", 0), "d": o_mm["d"] + env.get("front", 0)}
    for k in "whd":
        if abs(got[k] - o_mm[k]) > TOL_MM:
            issues.append(f"몸체 {k} {got[k]:.1f} ≠ {o_mm[k]}")
        if abs(full[k] - want_full[k]) > TOL_MM:
            issues.append(f"전체 {k} {full[k]:.1f} ≠ {want_full[k]}")
    if abs(lo.z) * 1000 > TOL_MM:
        issues.append(f"밑면 {lo.z * 1000:.1f} mm (0이어야 함)")
    if abs(lo.x + hi.x) / 2 * 1000 > TOL_MM:
        issues.append("좌우 중심이 원점이 아님")
    if rec["anchor"] == "wall_bottom_back":
        if abs(hi.y) * 1000 > TOL_MM:
            issues.append(f"벽부착인데 뒷면 {hi.y * 1000:.1f} mm (0이어야 함)")
    elif abs(lo.y + hi.y) / 2 * 1000 > TOL_MM:
        issues.append("앞뒤 중심이 원점이 아님")
    # 정면 +Z (= 다시 연 Blender −Y): 문짝이 몸통(측판·걸레받이·선반)보다 앞. 상판은 문 앞으로 내미는 게 맞아 뺀다
    fronts = [o for o in core if role_of[o.name] == "front"]
    carcass = [o for o in core if role_of[o.name] in ("body", "kick", "shelf", "frame")]
    notes = []
    if not fronts and carcass and rec.get("cavity_mm"):
        notes.append("문 없음: 정면은 가전 문 자리 (cavity_mm), 정면 검사 생략")  # 식세기 칸처럼 측판·상판만 있는 가전 칸
    elif not fronts or not carcass:
        issues.append("front 또는 몸통 메시 없음")
    elif _bbox(fronts)[0].y - _bbox(carcass)[0].y > TOL_MM / 1000:
        issues.append("front 메시가 몸통보다 앞이 아님 (정면 +Z 어긋남)")
    elif _bbox(fronts)[0].y > (lo.y + hi.y) / 2:
        issues.append("front 메시가 뒤쪽 절반에 있음 (정면 +Z 어긋남)")
    return {"module_id": rec["module_id"], "glb": glb.name, "ok": not issues, "issues": issues, "notes": notes,
            "body_mm": {k: round(v, 1) for k, v in got.items()}, "full_mm": {k: round(v, 1) for k, v in full.items()},
            "meshes": len(meshes), "materials": sorted({m.name for m in bpy.data.materials if m.users})}


def main():
    a = _args()
    out = Path(a.out)
    data = json.loads(FINISHES.read_text(encoding="utf-8"))
    fins = {g: {f["id"]: f for f in v} for g, v in data.items() if not g.startswith("_")}
    rows = [check(p, fins) for p in sorted((out / "glb").glob("*.glb"))]
    qa = {"total": len(rows), "pass": sum(r["ok"] for r in rows), "tolerance_mm": TOL_MM, "modules": rows}
    (out / "qa-glb.json").write_text(json.dumps(qa, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"QA {qa['pass']}/{qa['total']}")
    for r in rows:
        if not r["ok"]:
            print(" ", r["module_id"], r["issues"])


if __name__ == "__main__":
    main()
