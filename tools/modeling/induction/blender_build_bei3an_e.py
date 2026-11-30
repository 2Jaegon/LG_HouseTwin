"""Blender(백그라운드)에서 실행: Fusion OBJ(mm)를 불러와 재질·인쇄·색상 variant를 입히고 BLEND와 웹용 GLB를 저장한다.

실행:
  blender --background --factory-startup --python tools/modeling/induction/blender_build_bei3an_e.py -- <repo 루트> <OBJ 폴더>
축: Fusion·Blender 모두 Z 위, 정면 -Y. 단위 변환은 OBJ 불러올 때 한 번만(0.001). glTF 내보내기는 Y 위, 정면 +Z로 바뀐다.
색상값은 공식 사진에서 뽑은 렌더용 값이다 (공식 색상명과 다르다. metadata/<SKU>.json 참고).
"""
import json
import sys
from pathlib import Path

import addon_utils
import bpy

argv = sys.argv[sys.argv.index("--") + 1:]
ROOT, OBJ = Path(argv[0]), Path(argv[1])
FAM = ROOT / "models" / "lg" / "induction" / "BEI3AN-E"
VARIANTS = [  # (variant 이름 = 전체 SKU, 사진 기반 sRGB)
    ("BEI3ANHLE.AKOR", (236, 237, 234)),
    ("BEI3ANBLE.AKOR", (235, 231, 228)),
    ("BEI3ANPLE.AKOR", (244, 226, 226)),
]

addon_utils.enable("io_scene_gltf2", default_set=True)
bpy.context.preferences.addons["io_scene_gltf2"].preferences.KHR_materials_variants_ui = True
bpy.ops.wm.read_factory_settings(use_empty=True)
addon_utils.enable("io_scene_gltf2", default_set=True)
bpy.context.preferences.addons["io_scene_gltf2"].preferences.KHR_materials_variants_ui = True
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"


def srgb(c):
    def f(v):
        v /= 255
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    return (f(c[0]), f(c[1]), f(c[2]), 1.0)


def principled(name, rgb, rough, metal=0.0, coat=0.0, ior=1.5):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = srgb(rgb)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["IOR"].default_value = ior
    if coat:
        b.inputs["Coat Weight"].default_value = coat
        b.inputs["Coat Roughness"].default_value = 0.03
    return m


MAT = {
    "glass_white": principled("glass_white", (246, 246, 246), 0.12, coat=0.6),
    "edge_dark": principled("edge_dark", (70, 70, 72), 0.35),
    "case_metal": principled("case_metal", (214, 215, 217), 0.4, metal=0.35),
    "clip_black": principled("clip_black", (28, 28, 30), 0.55),
}
VAR_MATS = [principled(f"{sku}__control_finish", rgb, 0.12, coat=0.6) for sku, rgb in VARIANTS]

# 1) Fusion OBJ 불러오기 (mm → m 한 번만)
parts = {"CeramicGlass": "glass_white", "ControlGlass": None, "ControlSeam": "edge_dark", "LowerBody": "case_metal", "FrontClips": "clip_black", "Screws": "edge_dark"}
objs = {}
for name in parts:
    before = set(bpy.data.objects)
    bpy.ops.wm.obj_import(filepath=str(OBJ / f"{name}.obj"), forward_axis="Y", up_axis="Z", global_scale=0.001)
    new = [o for o in bpy.data.objects if o not in before]
    bpy.ops.object.select_all(action="DESELECT")
    for o in new:
        o.select_set(True)
    bpy.context.view_layer.objects.active = new[0]
    if len(new) > 1:
        bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    o.name = o.data.name = name
    o.data.materials.clear()
    o.data.materials.append(MAT[parts[name]] if parts[name] else VAR_MATS[0])
    objs[name] = o
keep = set(MAT.values()) | set(VAR_MATS)
for m in list(bpy.data.materials):  # OBJ가 가져온 빈 재질만 정리 (variant 재질은 남긴다)
    if m not in keep and m.users == 0:
        bpy.data.materials.remove(m)
for m in VAR_MATS:
    m.use_fake_user = True

# 2) 유리 모서리 아주 작게 다듬기 (사진상 둥근 모서리, 공식 치수 없음 → 0.6mm, 외곽 치수는 그대로)
for n in ("CeramicGlass", "ControlGlass"):
    mod = objs[n].modifiers.new("edge_round", "BEVEL")
    mod.width = 0.0006
    mod.segments = 2
    mod.limit_method = "ANGLE"

# 3) 인쇄 데칼: 유리 윗면 0.05mm 위 얇은 면, 투명 PNG를 알파 잘라내기(MASK)로 쓴다
bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, 0.00405))
dec = bpy.context.active_object
dec.name = dec.data.name = "GlassPrint"
dec.scale = (0.58, 0.52, 1)
bpy.ops.object.transform_apply(scale=True)
pm = bpy.data.materials.new("printed_grey")
pm.use_nodes = True
nt = pm.node_tree
bsdf = nt.nodes["Principled BSDF"]
tex = nt.nodes.new("ShaderNodeTexImage")
tex.image = bpy.data.images.load(str(FAM / "source" / "textures" / "BEI3AN-E_print.png"))
tex.interpolation = "Linear"
rnd = nt.nodes.new("ShaderNodeMath")
rnd.operation = "ROUND"
nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
nt.links.new(tex.outputs["Alpha"], rnd.inputs[0])
nt.links.new(rnd.outputs[0], bsdf.inputs["Alpha"])
bsdf.inputs["Roughness"].default_value = 0.2
dec.data.materials.append(pm)

# 4) KHR_materials_variants: 이름 = 전체 SKU. 조작부 유리(ControlGlass)의 재질만 바뀐다
for i, (sku, _) in enumerate(VARIANTS):
    v = scene.gltf2_KHR_materials_variants_variants.add()
    v.variant_idx = i  # 이름보다 먼저: 이름 중복 검사가 variant_idx로 자기 자신을 뺀다
    v.name = sku
mesh = objs["ControlGlass"].data
dm = mesh.gltf2_variant_default_materials.add()
dm.material_slot_index = 0
dm.default_material = VAR_MATS[0]
for i, mat in enumerate(VAR_MATS):
    e = mesh.gltf2_variant_mesh_data.add()
    e.material_slot_index = 0
    e.material = mat
    vv = e.variants.add()
    vv.variant.variant_idx = i

# 5) 저장
(FAM / "source").mkdir(parents=True, exist_ok=True)
(FAM / "web").mkdir(parents=True, exist_ok=True)
for o in bpy.data.objects:
    o["housetwin_family"] = "BEI3AN-E"
scene["housetwin_axes"] = "Blender Z-up, front -Y, origin = counter contact plane centre; GLB Y-up, front +Z"
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(FAM / "source" / "BEI3AN-E.blend"), compress=True)
glb = FAM / "web" / "BEI3AN-E.glb"
kw = dict(filepath=str(glb), export_format="GLB", export_yup=True, export_apply=True, export_cameras=False,
          export_lights=False, export_extras=False, export_materials="EXPORT", export_image_format="AUTO")
props = {p.identifier for p in bpy.ops.export_scene.gltf.get_rna_type().properties}
for k in ("export_gltf_variants", "export_variants"):
    if k in props:
        kw[k] = True
bpy.ops.export_scene.gltf(**kw)
info = {"glb": str(glb), "variant_opts": [k for k in props if "variant" in k.lower()],
        "objects": {o.name: [round(v, 5) for v in (*o.bound_box[0], *o.bound_box[6])] for o in bpy.data.objects}}
print("BUILD_INFO " + json.dumps(info))
