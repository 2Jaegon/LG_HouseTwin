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
WORLD = 0.28  # 흰 배경광 세기: 사진의 꺼진 화면(33~70)·뒷면(68~79) 밝기에 맞춤
REFL = (1.0, 0.0)  # 반사판 왼쪽·오른쪽 밝기
sys.path.insert(0, str(ROOT / "tools" / "modeling" / "tv"))
from family import Family, glb_frame  # noqa: E402

import bpy
from mathutils import Vector

F = Family(FID)
O = F.output(OID)
P = F.size(O["size"])
c, lift, _ = glb_frame(P, O["install"])
FR, OB = F.photo_view(O["size"])  # 크기별 사진 구도 (photos.by_size, 없으면 photos.frame)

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
key.data.energy = 120
key.data.size = 2.5
bpy.ops.object.light_add(type="AREA", location=(1.5, 3.0, 1.8))  # 뒤쪽 보조광 (뒷면 골이 보이게)
rim = bpy.context.active_object
rim.data.energy = 170
rim.data.size = 2.5
for L, t in ((key, (0, 0, 0.5)), (rim, (0, 0, 0.5))):
    d = Vector(t) - L.location
    L.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
# 반사판: 카메라·확산광에는 안 보이고 반사(glossy)에만 보이는 왼쪽 밝음→오른쪽 어두움 면.
# 공식 사진의 꺼진 화면 반사 기울기(왼쪽 70 → 가운데 45 → 오른쪽 33)를 흉내 낸다 (형상과 무관한 촬영 조명)
world.cycles_visibility.glossy = False
bpy.ops.mesh.primitive_plane_add(size=1, location=(0, -2.5, 0.6), rotation=(-1.5707963, 0, 0))
refl = bpy.context.active_object
refl.scale = (2.0 if P["body"]["w"] <= 2000 else P["body"]["w"] / 1000 + 0.2, 4, 1)  # 반사판 폭 2 m, 화면이 그보다 넓으면(115QNED90 2.565 m) 화면 폭 + 0.2 m (그룹 1~5 는 2 m 그대로)
rm = bpy.data.materials.new("qa_reflector")
rm.use_nodes = True
nt = rm.node_tree
nt.nodes.clear()
tc, gr, ramp, em, out = (nt.nodes.new(t) for t in ("ShaderNodeTexCoord", "ShaderNodeTexGradient", "ShaderNodeValToRGB", "ShaderNodeEmission", "ShaderNodeOutputMaterial"))
ramp.color_ramp.elements[0].color = (REFL[0],) * 3 + (1,)
ramp.color_ramp.elements[1].color = (REFL[1],) * 3 + (1,)
mid = ramp.color_ramp.elements.new(0.5)  # 사진처럼 왼쪽에서 빨리 어두워지게
mid.color = (REFL[0] * 0.3,) * 3 + (1,)
nt.links.new(tc.outputs["Generated"], gr.inputs["Vector"])
nt.links.new(gr.outputs["Fac"], ramp.inputs["Fac"])
nt.links.new(ramp.outputs["Color"], em.inputs["Color"])
nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
refl.data.materials.append(rm)
refl.visible_camera = refl.visible_diffuse = refl.visible_shadow = refl.visible_transmission = False
cam_data = bpy.data.cameras.new("qa_cam")
cam = bpy.data.objects.new("qa_cam", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam

ctr = FR["stand_center"] if O["install"] == "stand" else FR["wall_center"]
cy, cz = -ctr["z"] / 1000, ctr["y"] / 1000  # GLB (y 위, z 앞) → Blender (z 위, -y 앞)
cz_side = ctr.get("y_side", ctr["y"]) / 1000  # 옆 사진 가운데 높이가 정면과 다를 때만 따로 (크기별 사진)
fb = FR["image_px"] / FR["ortho_front_back_px_per_mm"] / 1000
sd = FR["image_px"] / FR["ortho_side_px_per_mm"] / 1000
H = P["body"]["h"]
tgt = Vector((0, -(c - 0) / 1000, (lift + H / 2) / 1000))  # 화면 앞면 가운데
az = math.radians(OB["az_deg"])
VIEWS = {
    "front": dict(ortho=fb, loc=(0, -5, cz), rot=(90, 0, 0), world=WORLD),
    "side": dict(ortho=sd, loc=(5, cy, cz_side), rot=(90, 0, 90), world=WORLD),
    "back": dict(ortho=fb, loc=(0, 5, cz), rot=(90, 0, 180), world=WORLD),
    "oblique": dict(world=WORLD, world_glossy=True),  # 사선은 반사판이 화면에 안 비치므로 흰 배경 반사를 켠다
    # 로고 확대: 턱 오른쪽 x (x_right-88)~(x_right+17) mm, 높이 50 mm (make_compare 의 사진 자르기와 같은 범위. 75형: 740~845)
    "logo": dict(ortho=0.105, loc=((P["logo"]["x_right"] - 35.5) / 1000, -5, (lift + P["logo"]["center_h_b"]) / 1000), rot=(90, 0, 0), world=WORLD, res=(600, 286)),
}
logo = bpy.data.objects["Logo"]
for full in [F.full(s) for s in O["skus"]]:
    logo.material_slots[0].material = bpy.data.materials[f"{full}__logo"]
    for view, v in VIEWS.items():
        bgn.inputs["Strength"].default_value = v["world"]
        world.cycles_visibility.glossy = v.get("world_glossy", False)
        cam_data.shift_x = cam_data.shift_y = 0
        scene.render.resolution_x, scene.render.resolution_y = v.get("res", (SIZE, SIZE))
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
