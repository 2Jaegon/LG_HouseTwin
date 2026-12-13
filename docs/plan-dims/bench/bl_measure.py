"""Blender에서 집 glb를 불러와 벽 중심선 좌표(mm)를 재고, 위에서 본 그림을 그린다.
blender -b -P bl_measure.py -- house.glb out.json top.png
"""
import json, sys
import bpy
from mathutils import Vector

glb, out_json, out_png = sys.argv[sys.argv.index("--") + 1:][:3]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=glb)

walls = []
for ob in bpy.context.scene.objects:
    if ob.type != "MESH":
        continue
    pts = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    xs, ys, zs = [p.x for p in pts], [p.y for p in pts], [p.z for p in pts]
    walls.append({"name": ob.name, "x": [min(xs) * 1000, max(xs) * 1000], "y": [min(ys) * 1000, max(ys) * 1000], "z": [min(zs) * 1000, max(zs) * 1000]})
json.dump(walls, open(out_json, "w"), indent=1)

# 위에서 본 정사영 그림
xs = [v for w in walls for v in w["x"]]; ys = [v for w in walls for v in w["y"]]
cx, cy = (min(xs) + max(xs)) / 2000, (min(ys) + max(ys)) / 2000
span = max(max(xs) - min(xs), max(ys) - min(ys)) / 1000
cam = bpy.data.cameras.new("top"); cam.type = "ORTHO"; cam.ortho_scale = span * 1.05
co = bpy.data.objects.new("top", cam); bpy.context.scene.collection.objects.link(co)
co.location = (cx, cy, 30); co.rotation_euler = (0, 0, 0)
bpy.context.scene.camera = co
sun = bpy.data.lights.new("sun", "SUN"); so = bpy.data.objects.new("sun", sun); bpy.context.scene.collection.objects.link(so)
sc = bpy.context.scene
sc.render.engine = "BLENDER_WORKBENCH"
sc.render.resolution_x = sc.render.resolution_y = 1000
sc.render.filepath = out_png
bpy.ops.render.render(write_still=True)
