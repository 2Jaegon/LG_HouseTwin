"""Blender: 모듈 기록(modules.py 출력) → 모듈마다 GLB + .blend. 카메라·조명·배경은 넣지 않는다.

- 부재 하나 = 메시 하나, 이름 `<역할>__<부재 이름>`. 재질 이름 = 마감 id (웹이 색을 바꿀 때 이 이름으로 찾는다).
- 좌표: 기록(mm, x 오른쪽·y 위·z 앞) → Blender (x, −z, y) m → glTF 내보내기에서 m·Y-up·정면 +Z.
- 박스 UV 0.6 m 반복 (make_textures.py와 같은 값). 무늬 텍스처는 GLB 안에 넣는다. 조명은 굽지 않는다.
- 최상위 빈 객체(이름 = module_id)의 extras에 모듈 기록 전체(module_record)를 넣는다.

실행: blender -b --factory-startup --python tools/furniture/kitchen_ref/bl_modules.py -- --out <폴더> [--only km_...]
"""
import argparse
import json
import sys
from pathlib import Path

import bmesh
import bpy

ROOT = Path(__file__).resolve().parents[3]
FINISHES = ROOT / "data" / "finishes" / "cabinet_finishes.json"
REPEAT_M = 0.6
PATTERNED = {"wood", "stone", "stone_veined", "travertine", "plaster"}


def _args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--only", nargs="*")
    return ap.parse_args(argv)


def _lin(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _color(h: str) -> tuple:
    return tuple(_lin(int(h[i:i + 2], 16) / 255) for i in (1, 3, 5)) + (1.0,)


def spec(f: dict) -> dict:
    """apps/web/js/cabinetfinish.js matSpec과 같은 값 (웹과 GLB가 같은 재질로 보이게)."""
    k, i = f.get("kind"), f.get("id")
    if k == "gloss":
        return {"rough": .16, "metal": 0, "coat": 1}
    if k == "wood":
        return {"rough": .62, "metal": 0, "coat": 0}
    if k == "stone":
        return {"rough": .5 if i == "ceramic_dark" else .28, "metal": 0, "coat": .2 if i == "ceramic_dark" else .5}
    if k == "stone_veined":
        return {"rough": .3, "metal": 0, "coat": .45}
    if k == "travertine":
        return {"rough": .55, "metal": 0, "coat": 0}
    if k == "plaster":
        return {"rough": .9, "metal": 0, "coat": 0}
    if k == "metal":
        return {"rough": .45 if i == "black" else .28, "metal": .4 if i == "black" else .95, "coat": 0}
    if k in ("glass", "glass_ribbed"):
        return {"rough": .35 if k == "glass_ribbed" else .04, "metal": 0, "coat": 0, "alpha": f.get("opacity", .15)}
    return {"rough": .88, "metal": 0, "coat": 0}


def material(fid: str, f: dict, tex_dir: Path):
    m = bpy.data.materials.get(fid)
    if m is not None:
        return m
    m = bpy.data.materials.new(fid)
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    s = spec(f)
    bsdf.inputs["Base Color"].default_value = _color(f["hex"])
    bsdf.inputs["Roughness"].default_value = s["rough"]
    bsdf.inputs["Metallic"].default_value = s["metal"]
    bsdf.inputs["Coat Weight"].default_value = s["coat"]
    if "alpha" in s:
        bsdf.inputs["Alpha"].default_value = s["alpha"]
        m.surface_render_method = "BLENDED"
    tex = tex_dir / f"{fid}.png"
    if f.get("kind") in PATTERNED and tex.exists():
        img = bpy.data.images.load(str(tex))
        img.pack()
        node = nt.nodes.new("ShaderNodeTexImage")
        node.image = img
        nt.links.new(node.outputs["Color"], bsdf.inputs["Base Color"])
    m["finish_id"] = fid
    m["finish_kind"] = f.get("kind")
    return m


def box(name: str, b_mm: list, mat, coll, parent):
    """기록 상자(mm, x·y위·z앞) → Blender 상자 (x, −z, y) m, 면 방향 박스 UV."""
    x0, y0, z0, x1, y1, z1 = (v / 1000 for v in b_mm)
    lo, hi = (x0, -z1, y0), (x1, -z0, y1)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = tuple(hi[i] if v.co[i] > 0 else lo[i] for i in range(3))
    bm.normal_update()
    uv = bm.loops.layers.uv.new("UVMap")
    for face in bm.faces:
        ax = max(range(3), key=lambda i: abs(face.normal[i]))
        for loop in face.loops:
            c = loop.vert.co
            u, v = (c.y, c.z) if ax == 0 else (c.x, c.z) if ax == 1 else (c.x, c.y)
            loop[uv].uv = (u / REPEAT_M, v / REPEAT_M)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    ob.data.materials.append(mat)
    coll.objects.link(ob)
    ob.parent = parent
    return ob


def build(rec: dict, fins: dict, out: Path) -> Path:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    coll = bpy.context.scene.collection
    root = bpy.data.objects.new(rec["module_id"], None)
    coll.objects.link(root)
    root["module_record"] = json.dumps(rec, ensure_ascii=False)
    root["module_id"] = rec["module_id"]
    for p in rec["parts"]:
        fid = rec["part_material"][p["name"]]
        group = rec["part_group"][p["name"]]
        f = fins[group].get(fid) or {"id": fid, "hex": "#808080", "kind": "matte"}
        box(f"{p['role']}__{p['name']}", p["box"], material(fid, f, out / "textures"), coll, root)
    glb = out / "glb" / f"{rec['module_id']}.glb"
    glb.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=str(glb), export_format="GLB", export_extras=True, export_yup=True,
                              export_cameras=False, export_lights=False, export_apply=True)
    blend = out / "blend" / f"{rec['module_id']}.blend"
    blend.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(blend), compress=True)
    return glb


def main():
    a = _args()
    out = Path(a.out)
    data = json.loads(FINISHES.read_text(encoding="utf-8"))
    fins = {g: {f["id"]: f for f in v} for g, v in data.items() if not g.startswith("_")}
    recs = json.loads((out / "build" / "modules.json").read_text(encoding="utf-8"))
    done = [str(build(r, fins, out)) for r in recs if not a.only or r["module_id"] in a.only]
    print(f"GLB {len(done)}개")


if __name__ == "__main__":
    main()
