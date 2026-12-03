"""Blender(백그라운드)에서 실행: 최종 GLB 를 다시 불러와 SKU(variant)마다 공식 사진과 같은 구도 4장을 렌더한다.

실행: blender --background --factory-startup --python tools/modeling/tv/blender_render_qa.py -- <repo 루트> <FAMILY> <출력 id> <glb> <out 폴더> [size] [samples]
구도 (build-config photos): front = m04 정면 정사영, side = m05 오른쪽 옆 정사영, back = m06 뒷면 정사영, oblique = m07 앞 왼쪽 원근.
  정사영 배율·가운데는 photos.frame (사진 px/mm 그대로라 사진과 크기 비교가 된다), 원근은 photos.oblique_cam (사진에 맞춘 값).
- GLB 를 그대로 불러오므로 웹으로 가는 최종 파일을 렌더한다. 로고 재질은 <전체 SKU>__logo 로 바꿔 끼운다. 배경 투명.
"""
import math
import sys
from pathlib import Path

argv = sys.argv[sys.argv.index("--") + 1:]
ROOT, FID, OID, GLB, OUT = Path(argv[0]), argv[1], argv[2], argv[3], argv[4]
SIZE = int(argv[5]) if len(argv) > 5 else 750
SAMPLES = int(argv[6]) if len(argv) > 6 else 32
sys.path.insert(0, str(ROOT / "tools" / "modeling" / "tv"))
from family import Family, glb_frame  # noqa: E402

import bpy
from mathutils import Vector

F = Family(FID)
O = F.output(OID)
P = F.size(O["size"])
c, lift, _ = glb_frame(P, O["install"])
PH = F.cfg["photos"]
FR = PH["frame"]
OB = PH["oblique_cam"]

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=GLB)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = SAMPLES
scene.cycles.use_denoising = True
scene.render.resolution_x = scene.render.resolution_y = SIZE
scene.render.film_transparent = True
scene.view_settings.view_transform = "Standard"
world = bpy.data.worlds.new("studio")
world.use_nodes = True
bgn = world.node_tree.nodes["Background"]
bgn.inputs["Color"].default_value = (1, 1, 1, 1)
scene.world = world
bpy.ops.object.light_add(type="AREA", location=(-2.5, -3.0, 2.2))  # 앞 왼쪽 위: 사진처럼 화면 왼쪽이 밝은 반사 기울기
key = bpy.context.active_object
key.data.energy = 900
key.data.size = 2.5
bpy.ops.object.light_add(type="AREA", location=(1.5, 3.0, 1.8))  # 뒤쪽 보조광 (뒷면 골이 보이게)
rim = bpy.context.active_object
rim.data.energy = 500
rim.data.size = 2.5
for L, t in ((key, (0, 0, 0.5)), (rim, (0, 0, 0.5))):
    d = Vector(t) - L.location
    L.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
cam_data = bpy.data.cameras.new("qa_cam")
cam = bpy.data.objects.new("qa_cam", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam

ctr = FR["stand_center"] if O["install"] == "stand" else FR["wall_center"]
cy, cz = -ctr["z"] / 1000, ctr["y"] / 1000  # GLB (y 위, z 앞) → Blender (z 위, -y 앞)
fb = FR["image_px"] / FR["ortho_front_back_px_per_mm"] / 1000
sd = FR["image_px"] / FR["ortho_side_px_per_mm"] / 1000
H = P["body"]["h"]
tgt = Vector((0, -(c - 0) / 1000, (lift + H / 2) / 1000))  # 화면 앞면 가운데
az = math.radians(OB["az_deg"])
VIEWS = {
    "front": dict(ortho=fb, loc=(0, -5, cz), rot=(90, 0, 0), world=0.6),
    "side": dict(ortho=sd, loc=(5, cy, cz), rot=(90, 0, 90), world=0.6),
    "back": dict(ortho=fb, loc=(0, 5, cz), rot=(90, 0, 180), world=0.6),
    "oblique": dict(world=0.6),
}
logo = bpy.data.objects["Logo"]
for full in [F.full(s) for s in O["skus"]]:
    logo.material_slots[0].material = bpy.data.materials[f"{full}__logo"]
    for view, v in VIEWS.items():
        bgn.inputs["Strength"].default_value = v["world"]
        cam_data.shift_x = cam_data.shift_y = 0
        if "ortho" in v:
            cam_data.type = "ORTHO"
            cam_data.ortho_scale = v["ortho"]
            cam.location = v["loc"]
            cam.rotation_euler = tuple(math.radians(a) for a in v["rot"])
        else:
            cam_data.type = "PERSP"
            cam_data.lens = OB["lens_mm"]
            cam_data.sensor_width = 36
            cam_data.sensor_fit = "HORIZONTAL"
            cam_data.shift_x, cam_data.shift_y = OB["shift_x"], OB["shift_y"]
            D = OB["dist"] / 1000
            cam.location = tgt + Vector((-D * math.sin(az), -D * math.cos(az), 0))
            cam.rotation_euler = (tgt - cam.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = f"{OUT}/{full.split('.')[0]}-{view}.png"
        bpy.ops.render.render(write_still=True)
        print("RENDERED", scene.render.filepath, flush=True)
