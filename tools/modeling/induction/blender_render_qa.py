"""Blender(백그라운드)에서 실행: 최종 GLB를 다시 불러와 SKU별로 상면·사선·측면을 렌더한다.

실행:
  blender --background --factory-startup --python tools/modeling/induction/blender_render_qa.py -- <glb> <out 폴더> <SKU.AKOR,...> [size]
- GLB를 그대로 불러오므로 웹으로 가는 최종 파일을 렌더한다. 색상은 GLB 안 variant 재질(<SKU>__control_finish)을 조작부 유리에 입힌다.
  조작부 유리가 없는 한 장 유리 모델은 variant 재질(<SKU>__*)을 가진 부품(예: CeramicGlass)에 입힌다.
- 카메라는 공식 사진 구도에 맞춘 값: top = large-m01(위에서), oblique = large-m03(앞 왼쪽 위), side = large-m04(오른쪽 옆 낮게).
- 배경은 투명으로 렌더한다 (비교 이미지에서 흰 배경에 붙인다).
"""
import math
import sys

import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
GLB, OUT, SKUS = argv[0], argv[1], argv[2].split(",")
SIZE = int(argv[3]) if len(argv) > 3 else 750

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=GLB)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = int(argv[4]) if len(argv) > 4 else 48
scene.cycles.use_denoising = True
scene.render.resolution_x = scene.render.resolution_y = SIZE
scene.render.film_transparent = True
scene.view_settings.view_transform = "Standard"
world = bpy.data.worlds.new("studio")
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (1, 1, 1, 1)
world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.55
scene.world = world
bpy.ops.object.light_add(type="AREA", location=(0.4, -1.3, 1.2))
key = bpy.context.active_object
key.data.energy = 20
key.data.size = 0.8
key.rotation_euler = (math.radians(48), 0, math.radians(17))
bpy.ops.object.light_add(type="AREA", location=(1.3, -0.7, 0.25))  # 옆면을 밝히는 보조광 (사진의 밝은 본체와 맞춤)
fill = bpy.context.active_object
fill.data.energy = 12
fill.data.size = 1.0
fill.rotation_euler = (math.radians(80), 0, math.radians(62))

cam_data = bpy.data.cameras.new("qa_cam")
cam = bpy.data.objects.new("qa_cam", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam


def look_at(obj, target):
    d = Vector(target) - obj.location
    obj.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


# 불러온 GLB는 Y 위 → Blender Z 위로 바뀌어 다시 원래 축(정면 -Y)이 된다
VIEWS = {
    # top: 공식 사진처럼 고르게 밝은 상면 → 조명 없이 흰 배경광만 (반사가 한쪽으로 쏠리지 않게)
    "top": dict(ortho=0.7085, loc=(0, 0, 1.2), target=(0, 0, 0), world=0.95, lamps=False),
    "oblique": dict(lens=60, az=-35, el=33, dist=1.55, target=(0, 0, -0.05), world=0.55, lamps=True),
    "side": dict(lens=60, az=55, el=13, dist=1.5, target=(0.05, 0, -0.03), world=0.55, lamps=True),
}
ctrl = bpy.data.objects.get("ControlGlass")
if ctrl is None:  # 한 장 유리 등: 첫 variant 재질(<SKU>__*)을 기본으로 가진 물체가 variant 부품
    ctrl = next(o for o in bpy.data.objects if o.type == "MESH" and o.material_slots and o.material_slots[0].material
                and o.material_slots[0].material.name.startswith(SKUS[0] + "__"))
for sku in SKUS:
    mat = bpy.data.materials.get(f"{sku}__control_finish") or next(m for m in bpy.data.materials if m.name.startswith(sku + "__"))
    ctrl.material_slots[0].material = mat
    for view, v in VIEWS.items():
        world.node_tree.nodes["Background"].inputs["Strength"].default_value = v["world"]
        key.hide_render = fill.hide_render = not v["lamps"]
        if "ortho" in v:
            cam_data.type = "ORTHO"
            cam_data.ortho_scale = v["ortho"]
            cam.location = v["loc"]
            cam.rotation_euler = (0, 0, 0)
        else:
            cam_data.type = "PERSP"
            cam_data.lens = v["lens"]
            az, el = math.radians(v["az"]), math.radians(v["el"])
            cam.location = (v["dist"] * math.cos(el) * math.sin(az), -v["dist"] * math.cos(el) * math.cos(az), v["dist"] * math.sin(el))
            look_at(cam, v["target"])
        scene.render.filepath = f"{OUT}/{sku.split('.')[0]}-{view}.png"
        bpy.ops.render.render(write_still=True)
        print("RENDERED", scene.render.filepath, flush=True)
