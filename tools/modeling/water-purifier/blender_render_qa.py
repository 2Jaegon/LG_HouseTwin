"""Blender(백그라운드)에서 실행: 최종 GLB 를 다시 불러와 SKU(variant)마다 공식 사진과 같은 카메라(photo-cameras.json)로 렌더한다.

실행: blender --background --factory-startup --python tools/modeling/water-purifier/blender_render_qa.py -- <repo 루트> <FAMILY> <출력 id> <glb> <out 폴더> [size] [samples]
- 카메라는 fit_camera.py 가 사진마다 맞춘 핀홀(같은 식). 배경 투명, 흰 스튜디오 조명(사진의 흰 배경 촬영과 비슷하게).
- variant 는 glTF 확장 정보로 SKU 마다 재질을 바꿔 끼운다(웹 viewer.js loadVariant 와 같은 방식).
"""
import json
import math
import sys
from pathlib import Path

argv = sys.argv[sys.argv.index("--") + 1:]
ROOT, FID, OID, GLB, OUT = Path(argv[0]), argv[1], argv[2], argv[3], argv[4]
SIZE = int(argv[5]) if len(argv) > 5 else 750
SAMPLES = int(argv[6]) if len(argv) > 6 else 48
sys.path.insert(0, str(ROOT / "tools" / "modeling" / "water-purifier"))
from family import Family  # noqa: E402

import bpy
from mathutils import Vector

F = Family(FID)
O = F.output(OID)
BB = F.geo(OID)["bbox_mm"]
CAMS = F.json("metadata/photo-cameras.json")
L = F.cfg.get("render", {})
WORLD = L.get("world", 0.9)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=GLB)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = SAMPLES
scene.cycles.use_denoising = True
scene.render.film_transparent = True
scene.view_settings.view_transform = "Standard"
world = bpy.data.worlds.new("studio")
world.use_nodes = True
bgn = world.node_tree.nodes["Background"]
bgn.inputs["Color"].default_value = (1, 1, 1, 1)
bgn.inputs["Strength"].default_value = WORLD
scene.world = world
H = BB["h"] / 1000
for loc, en in ((( -1.5, -2.0, H + 1.5), L.get("key", 150)), ((1.8, -1.0, H + 1.0), L.get("fill", 60)), ((0.0, 2.0, H + 1.2), L.get("back", 40))):
    bpy.ops.object.light_add(type="AREA", location=loc)
    lt = bpy.context.active_object
    lt.data.energy = en
    lt.data.size = 2.0
    lt.rotation_euler = (Vector((0, 0, H / 2)) - lt.location).to_track_quat("-Z", "Y").to_euler()
cam_data = bpy.data.cameras.new("qa_cam")
cam = bpy.data.objects.new("qa_cam", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam
tgt = Vector((0, 0, H / 2))

# glTF variant 정보: 메시마다 [(재질, [variant 번호])]
gl = json.loads(Path(GLB).read_bytes()[20:20 + int.from_bytes(Path(GLB).read_bytes()[12:16], "little")])
vnames = [v["name"] for v in gl.get("extensions", {}).get("KHR_materials_variants", {}).get("variants", [])]
mat_names = [m["name"] for m in gl.get("materials", [])]
maps = {}
for mesh in gl.get("meshes", []):
    for p in mesh["primitives"]:
        for mp in p.get("extensions", {}).get("KHR_materials_variants", {}).get("mappings", []):
            for vi in mp["variants"]:
                maps.setdefault(mesh["name"], {})[vi] = mat_names[mp["material"]]

for sku in O["skus"]:
    full = F.full(sku)
    vi = vnames.index(full)
    for o in bpy.data.objects:
        if o.type == "MESH" and o.data.name in maps and vi in maps[o.data.name]:
            o.material_slots[0].material = bpy.data.materials[maps[o.data.name][vi]]
    sc = F.sku_cfg(sku)
    for view, m in sc.get("photo_views", F.cfg["photos"].get("views", {})).items():
        c = CAMS[f"{OID}|{sc['photo_model']}_{m}"]
        scene.render.resolution_x = scene.render.resolution_y = SIZE
        cam_data.type = "PERSP"
        cam_data.lens = c["lens_mm"]
        cam_data.sensor_width = 36
        cam_data.sensor_fit = "HORIZONTAL"
        cam_data.shift_x, cam_data.shift_y = c["shift_x"], c["shift_y"]
        cam_data.clip_end = 100
        az, el, D = math.radians(c["az_deg"]), math.radians(c["el_deg"]), c["dist_mm"] / 1000
        cam.location = tgt + D * Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
        cam.rotation_euler = (tgt - cam.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = f"{OUT}/{sku}-{view}.png"
        bpy.ops.render.render(write_still=True)
        print("RENDERED", scene.render.filepath, flush=True)
