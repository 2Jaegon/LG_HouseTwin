"""거실 레퍼런스 가구를 Blender에서 만들고 GLB로 내보낸다.

    blender --background --factory-startup --python bl_build.py -- --out <출력 폴더> [--only 키 ...]

<출력>/textures 에 make_textures.py 결과가 있어야 한다.
결과: <출력>/models/<id>/<id>.glb, <출력>/blend/<키>.blend (S·M·L 세 컬렉션), <출력>/build/<키>.json (치수·문 동작).
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))

from bl_common import (Ctx, animate_motions, empty, export_glb, name_actions_for_export, new_collection,  # noqa: E402
                       park_actions, patch_glb, reset, world_bbox)
from mathutils import Matrix, Vector  # noqa: E402

import designs_parts as parts  # noqa: E402

SIZES = ("s", "m", "l")


# ---------------- 크기별 이름 바꾸기 (한 .blend에 S·M·L을 같이 둔다) ----------------

def suffix_names(coll, size):
    for ob in coll.all_objects:
        ob["_base"] = ob.get("_base", ob.name.split(".")[0])
        ob.name = f"{ob['_base']}__{size}"


def clean_names(coll):
    for ob in coll.all_objects:
        ob.name = ob["_base"]


def recenter(coll, root):
    """바닥 외곽 중심 원점: 메쉬 외곽의 X·Y 가운데를 0, 가장 낮은 면을 Z 0으로 옮긴다 (문 노드도 같이)."""
    lo, hi = world_bbox([o for o in coll.all_objects if o.type == "MESH"])
    off = Vector((-(lo.x + hi.x) / 2, -(lo.y + hi.y) / 2, -lo.z))
    for ob in root.children:
        ob.matrix_world = Matrix.Translation(off) @ ob.matrix_world
    bpy.context.view_layer.update()


def build_design(key: str, out: Path) -> dict:
    reset()
    built = {}
    for size in SIZES:
        coll = new_collection(f"{key}_{size}")
        root = empty("FurnitureRoot")
        res = parts.REGISTRY[key](root, size)
        recenter(coll, root)
        animate_motions(res.get("nodes", []))
        suffix_names(coll, size)
        built[size] = (coll, root, res)

    record = {"key": key, "sizes": {}}
    for size, (coll, root, res) in built.items():
        clean_names(coll)
        nodes = res.get("nodes", [])
        if nodes:
            name_actions_for_export(nodes)
        asset_id = f"{key}_{size}"
        path = out / "models" / asset_id / f"{asset_id}.glb"
        export_glb(path, coll)
        meshes = [o for o in coll.all_objects if o.type == "MESH"]
        lo, hi = world_bbox(meshes)
        dg = bpy.context.evaluated_depsgraph_get()
        tris = 0
        for o in meshes:
            me = o.evaluated_get(dg).to_mesh()
            me.calc_loop_triangles()
            tris += len(me.loop_triangles)
            o.evaluated_get(dg).to_mesh_clear()
        mats = sorted({s.material.name for o in meshes for s in o.material_slots if s.material})
        dims = {"width": round((hi.x - lo.x) * 1000, 1), "depth": round((hi.y - lo.y) * 1000, 1), "height": round((hi.z - lo.z) * 1000, 1)}
        record["sizes"][size] = {
            "id": asset_id, "glb": f"models/{asset_id}/{asset_id}.glb", "dimensionsMm": dims,
            "bboxMinM": [round(v, 4) for v in lo], "bboxMaxM": [round(v, 4) for v in hi],
            "designDimensionsMm": res["design_mm"] or [round(dims["width"]), round(dims["depth"]), round(dims["height"])], "motions": res.get("motions", []),
            "motionNodes": [m["node"] for m in res.get("motions", [])], "materialSlots": mats,
            "meshCount": len(meshes), "triangles": tris, "params": res.get("params", {}),
        }
        patch_glb(path, {"assetId": asset_id, "units": "m", "front": "+Z"})  # 인원 정보는 package.py가 다시 쓴다
        if nodes:
            park_actions(nodes)
        suffix_names(coll, size)

    # .blend: M을 기본 이름으로 두고 S·L은 숨긴다
    for size, (coll, root, res) in built.items():
        if size == "m":
            clean_names(coll)
            for n in res.get("nodes", []):
                n.animation_data.action.name = f"{n.name}_open"
        else:
            coll.hide_viewport = True
            coll.hide_render = True
    blend = out / "blend" / f"{key}.blend"
    blend.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(blend))
    bpy.ops.file.make_paths_relative()
    bpy.ops.wm.save_as_mainfile(filepath=str(blend))
    (out / "build").mkdir(parents=True, exist_ok=True)
    (out / "build" / f"{key}.json").write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")
    return record


def main(argv):
    out = Path(argv[argv.index("--out") + 1])
    Ctx.tex_dir = out / "textures"
    only = argv[argv.index("--only") + 1:] if "--only" in argv else list(parts.REGISTRY)
    for key in only:
        rec = build_design(key, out)
        for s, r in rec["sizes"].items():
            print("BUILT", r["id"], r["dimensionsMm"], "tris", r["triangles"], "meshes", r["meshCount"], "mats", r["materialSlots"])


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
