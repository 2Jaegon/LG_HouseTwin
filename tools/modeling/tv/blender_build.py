"""Blender(백그라운드)에서 실행: TV 출력 하나의 Fusion OBJ(mm)를 불러와 재질·로고 데칼·SKU variant 를 입히고 BLEND·GLB 를 저장한다.

보통은 run_family.py 가 부른다. 직접 실행:
  blender --background --factory-startup --python tools/modeling/tv/blender_build.py -- <repo 루트> <FAMILY> <출력 id> <OBJ 폴더> [<출력 폴더>]
축: Fusion·Blender 모두 Z 위, 정면 -Y. OBJ 불러올 때 0.001 배 한 번만. glTF 내보내기는 Y 위, 정면 +Z (웹 규약).
variant 이름 = 전체 SKU(예: 75NU850BES.AKRG). 바뀌는 것은 로고 데칼(Logo) 재질뿐이다.
"""
import json
import sys
from pathlib import Path

argv = sys.argv[sys.argv.index("--") + 1:]
ROOT, FID, OID, OBJ = Path(argv[0]), argv[1], argv[2], Path(argv[3])
sys.path.insert(0, str(ROOT / "tools" / "modeling" / "tv"))
from family import Family, glb_frame  # noqa: E402

F = Family(FID)
O = F.output(OID)
P = F.size(O["size"])
OUTD = Path(argv[4]) if len(argv) > 4 else F.dir
C = F.cfg["materials"]
c, lift, _ = glb_frame(P, O["install"])
VARIANTS = [(F.full(s), F.sku_cfg(s)["logo"]) for s in O["skus"]]

import addon_utils
import bpy

bpy.ops.wm.read_factory_settings(use_empty=True)
addon_utils.enable("io_scene_gltf2", default_set=True)
bpy.context.preferences.addons["io_scene_gltf2"].preferences.KHR_materials_variants_ui = True
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"


def srgb(cv):
    def f(v):
        v /= 255
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    return (f(cv[0]), f(cv[1]), f(cv[2]), 1.0)


def principled(name, v):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = srgb(v["rgb"])
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = srgb(v["rgb"])
    b.inputs["Roughness"].default_value = v["rough"]
    b.inputs["Metallic"].default_value = v.get("metal", 0.0)
    if v.get("coat"):
        b.inputs["Coat Weight"].default_value = v["coat"]
        b.inputs["Coat Roughness"].default_value = 0.03
    return m


MAT = {n: principled(n, v) for n, v in C["base"].items()}

# 1) Fusion OBJ (컴포넌트 하나 = 물체 하나)
objs = {}
for name, mat in C["parts"].items():
    p = OBJ / f"{name}.obj"
    if not p.exists():
        continue
    before = set(bpy.data.objects)
    bpy.ops.wm.obj_import(filepath=str(p), forward_axis="Y", up_axis="Z", global_scale=0.001)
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
    o.data.materials.append(MAT[mat])
    objs[name] = o
for m in list(bpy.data.materials):
    if m not in MAT.values() and m.users == 0:
        bpy.data.materials.remove(m)

# 2) 로고 데칼: 턱 앞면 0.05 mm 앞 얇은 면 (정면 -Y 를 보게 X축 90° 회전), 투명 PNG 알파 잘라내기
lg = P["logo"]
chin_front = -P["front"]["chin_protrusion"]
bpy.ops.mesh.primitive_plane_add(size=1)
dec = bpy.context.active_object
dec.name = dec.data.name = "Logo"
dec.scale = (lg["w"] / 1000, lg["h"] / 1000, 1)
dec.rotation_euler = (1.5707963267948966, 0, 0)
dec.location = ((lg["x_right"] - lg["w"] / 2) / 1000, (chin_front - 0.05 - c) / 1000, (lg["center_h_b"] + lift) / 1000)
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)


def logo_mat(name, kind):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(F.dir / "source" / "textures" / f"{FID}_{O['size']}_{kind}.png"))
    rnd = nt.nodes.new("ShaderNodeMath")
    rnd.operation = "ROUND"
    nt.links.new(tex.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(tex.outputs["Alpha"], rnd.inputs[0])
    nt.links.new(rnd.outputs[0], b.inputs["Alpha"])
    b.inputs["Roughness"].default_value = 0.3
    b.inputs["Metallic"].default_value = 0.6
    m.use_fake_user = True
    return m


VAR_MATS = [logo_mat(f"{full}{C['variant_suffix']}", kind) for full, kind in VARIANTS]
dec.data.materials.append(VAR_MATS[0])
objs["Logo"] = dec

# 3) KHR_materials_variants: 이름 = 전체 SKU
for i, (full, _) in enumerate(VARIANTS):
    v = scene.gltf2_KHR_materials_variants_variants.add()
    v.variant_idx = i
    v.name = full
mesh = dec.data
dm = mesh.gltf2_variant_default_materials.add()
dm.material_slot_index = 0
dm.default_material = VAR_MATS[0]
for i, mat in enumerate(VAR_MATS):
    e = mesh.gltf2_variant_mesh_data.add()
    e.material_slot_index = 0
    e.material = mat
    vv = e.variants.add()
    vv.variant.variant_idx = i

# 4) 저장
(OUTD / "source").mkdir(parents=True, exist_ok=True)
(OUTD / "web").mkdir(parents=True, exist_ok=True)
for o in bpy.data.objects:
    o["housetwin_family"] = FID
    o["housetwin_output"] = OID
scene["housetwin_axes"] = "Blender Z-up, front -Y, origin = output bbox bottom centre (stand: floor under legs, wall: body bottom); GLB Y-up, front +Z"
world = bpy.data.worlds.new("preview_world")
world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs[0].default_value = (1, 1, 1, 1)
bg.inputs[1].default_value = 0.9
scene.world = world
bpy.ops.file.pack_all()
glb = OUTD / "web" / f"{OID}.glb"
kw = dict(filepath=str(glb), export_format="GLB", export_yup=True, export_apply=True, export_cameras=False,
          export_lights=False, export_extras=False, export_materials="EXPORT", export_image_format="AUTO")
props = {p.identifier for p in bpy.ops.export_scene.gltf.get_rna_type().properties}
for k in ("export_gltf_variants", "export_variants"):
    if k in props:
        kw[k] = True
bpy.ops.export_scene.gltf(**kw)
for scr in bpy.data.screens:
    for area in scr.areas:
        if area.type == "VIEW_3D":
            area.spaces.active.shading.type = "MATERIAL"
bpy.ops.wm.save_as_mainfile(filepath=str(OUTD / "source" / f"{OID}.blend"), compress=True)
info = {"glb": str(glb), "objects": {o.name: [round(v, 5) for v in (*o.bound_box[0], *o.bound_box[6])] for o in bpy.data.objects}}
print("BUILD_INFO " + json.dumps(info))
