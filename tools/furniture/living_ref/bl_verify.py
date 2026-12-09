"""내보낸 GLB를 빈 장면에 다시 열어 웹에 쓸 수 있는지 확인한다 (크기·방향·바닥·원점·텍스처·재질·문 동작).

    blender --background --factory-startup --python bl_verify.py -- --out <출력>   → <출력>/qa-glb.json

GLB JSON(노드 이름·extras·애니메이션·카메라/조명 유무)도 같이 읽는다. 하나라도 어긋나면 그 항목에 issues가 남는다.
"""
from __future__ import annotations

import json
import math
import struct
import sys
from pathlib import Path

import bpy
from mathutils import Quaternion, Vector

TOL_MM = 1.0


def glb_json(path: Path) -> dict:
    b = path.read_bytes()
    clen, _ = struct.unpack("<II", b[12:20])
    return json.loads(b[20:20 + clen])


def bbox(objs):
    bpy.context.view_layer.update()
    lo, hi = Vector((1e9,) * 3), Vector((-1e9,) * 3)
    for o in objs:
        if o.type != "MESH":
            continue
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            lo, hi = Vector(map(min, lo, w)), Vector(map(max, hi, w))
    return lo, hi


def descendants(o):
    out = [o]
    for c in o.children:
        out += descendants(c)
    return out


def check(path: Path, rec: dict) -> dict:
    issues = []
    j = glb_json(path)
    names = [n.get("name") for n in j.get("nodes", [])]
    root = [n for n in j["nodes"] if n.get("name") == "FurnitureRoot"]
    if len(root) != 1:
        issues.append("FurnitureRoot 노드가 1개가 아님")
    elif root[0].get("extras", {}).get("front") != "+Z":
        issues.append("FurnitureRoot extras.front != +Z")
    if j.get("cameras") or "KHR_lights_punctual" in json.dumps(j.get("extensions", {})):
        issues.append("카메라·조명이 들어 있음")
    anims = sorted(a.get("name") for a in j.get("animations", []))
    want = sorted(f"{m['node']}_open" for m in rec["motions"])
    if anims != want:
        issues.append(f"애니메이션 이름 불일치: {anims} != {want}")
    for m in rec["motions"]:
        if m["node"] not in names:
            issues.append(f"문 노드 없음: {m['node']}")
    imgs = j.get("images", [])

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(path))
    objs = list(bpy.data.objects)
    for o in objs:
        o.animation_data_clear()
    meshes = [o for o in objs if o.type == "MESH"]
    lo, hi = bbox(meshes)
    dims = {"width": (hi.x - lo.x) * 1000, "depth": (hi.y - lo.y) * 1000, "height": (hi.z - lo.z) * 1000}
    for k, v in dims.items():
        if abs(v - rec["dimensionsMm"][k]) > TOL_MM:
            issues.append(f"{k} {v:.1f} != 기록 {rec['dimensionsMm'][k]}")
    floor_mm = lo.z * 1000
    cx, cy = (lo.x + hi.x) / 2 * 1000, (lo.y + hi.y) / 2 * 1000
    if abs(floor_mm) > TOL_MM:
        issues.append(f"바닥이 0이 아님: {floor_mm:.2f} mm")
    if abs(cx) > TOL_MM or abs(cy) > TOL_MM:
        issues.append(f"원점이 바닥 외곽 중심이 아님: ({cx:.1f}, {cy:.1f}) mm")
    mats = sorted({s.material.name for o in meshes for s in o.material_slots if s.material})
    if mats != sorted(rec["materialSlots"]):
        issues.append(f"재질 불일치: {mats}")
    tex = []
    for mat in bpy.data.materials:
        if not mat.node_tree:
            continue
        for n in mat.node_tree.nodes:
            if n.type == "TEX_IMAGE":
                ok = n.image is not None and n.image.size[0] > 0
                tex.append({"material": mat.name, "image": n.image.name if n.image else None,
                            "size": list(n.image.size) if n.image else None})
                if not ok:
                    issues.append(f"텍스처 비었음: {mat.name}")
    # 문: 열면 판이 앞(-Y, glTF +Z)으로 나와야 한다
    doors = []
    by = {o.name: o for o in objs}
    for m in rec["motions"]:
        node = by.get(m["node"])
        if node is None:
            continue
        parts = [o for o in descendants(node) if o.type == "MESH"]
        lo0, hi0 = bbox(parts)
        node.rotation_mode = "QUATERNION"
        q0 = node.rotation_quaternion.copy()
        node.rotation_quaternion = q0 @ Quaternion((0, 0, 1), m["open"]) if m["type"] == "hinge" else q0
        lo1, hi1 = bbox(parts)
        node.rotation_quaternion = q0
        moved = (lo0.y - lo1.y) * 1000
        front_ok = abs(lo0.y - lo.y) * 1000 < 30
        doors.append({"node": m["node"], "forwardMm": round(moved, 1), "atFront": front_ok})
        if moved < 100:
            issues.append(f"{m['node']} 열어도 앞으로 안 나옴 ({moved:.0f} mm)")
        if not front_ok:
            issues.append(f"{m['node']} 판이 정면에 있지 않음")
    return {"glb": rec["glb"], "dimensionsMm": {k: round(v, 1) for k, v in dims.items()},
            "floorMm": round(floor_mm, 2), "originOffsetMm": [round(cx, 2), round(cy, 2)],
            "materials": mats, "textures": tex, "imagesInGlb": len(imgs), "animations": anims, "doors": doors,
            "meshObjects": len(meshes), "sizeKb": round(path.stat().st_size / 1024, 1), "issues": issues,
            "pass": not issues}


def main(argv):
    out = Path(argv[argv.index("--out") + 1])
    report = {}
    for f in sorted((out / "build").glob("*.json")):
        rec = json.loads(f.read_text(encoding="utf-8"))
        for size, r in rec["sizes"].items():
            res = check(out / r["glb"], r)
            report[r["id"]] = res
            print("QA", r["id"], "PASS" if res["pass"] else "FAIL", res["issues"])
    (out / "qa-glb.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print("QA_SUMMARY", sum(r["pass"] for r in report.values()), "/", len(report))


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
