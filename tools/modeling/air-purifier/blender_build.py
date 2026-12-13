"""Blender(백그라운드)에서 실행 (정수기 blender_build.py 를 복사해 무늬 텍스처·휜 데칼을 더함): 공기청정기 출력 하나의 Fusion OBJ(mm)를 불러와 재질·색 variant·인쇄 데칼을 입히고 BLEND·GLB 를 저장한다.

보통은 run_family.py 가 부른다. 직접 실행:
  blender --background --factory-startup --python tools/modeling/air-purifier/blender_build.py -- <repo 루트> <FAMILY> <출력 id> <OBJ 폴더>
축: Fusion·Blender 모두 Z 위, 정면 -Y. OBJ 불러올 때 0.001 배 한 번만. glTF 내보내기는 Y 위, 정면 +Z (웹 규약). 원점은 spec 좌표 그대로(bbox 바닥 가운데).
재질 (build-config materials):
  base.<이름> = {rgb, rough, metal, coat, alpha}            모든 SKU 공통
  roles.<역할>.<SKU> = {rgb, rough, ...}                     SKU 마다 다른 색 → 재질 이름 <전체 SKU>__<역할>
  parts.<컴포넌트> = "<base 이름>" 또는 "@<역할>"
데칼 (build-config decals): [{"name", "kind" 또는 "kind_by_sku", "center": [x,y,z] mm, "size": [w,h] mm, "facing": "+z"|"+x"|"-x"|"+y"|"cyl", 선택 "tilt_deg"(+y 만, 앞이 낮게)}]
  facing "cyl": 원통 면을 따라 휜 데칼. "c": [x, z] 축, "r": 반지름 mm, center 의 (x, z) 방향이 데칼 가운데, size[0] = 호 길이.
무늬 텍스처 (공기청정기에서 더함): 재질 값에 "tex": "<decal kind>" 를 주면 그 회색조 PNG(흰 = 재질 색, 어두운 = 구멍·틈)를 재질 색과 곱한다
  (glTF baseColorTexture × baseColorFactor 라 SKU variant 색이 그대로 바뀐다). UV 는 build-config materials.uv.<컴포넌트>:
  {"map": "cyl"|"+z"|"+x"|"+y"|"obround"(L, r), "tile_mm": [w, h], "c": [x, z](cyl 축), "r": mm(cyl 둘레 기준 반지름), "y0": mm, "u0": mm}
variant 이름 = 전체 SKU(예: WD520VHT.AKOR). 역할 재질·데칼 재질만 바뀐다.
"""
import json
import math
import sys
from pathlib import Path

argv = sys.argv[sys.argv.index("--") + 1:]
ROOT, FID, OID, OBJ = Path(argv[0]), argv[1], argv[2], Path(argv[3])
sys.path.insert(0, str(ROOT / "tools" / "modeling" / "air-purifier"))
from family import Family  # noqa: E402

F = Family(FID)
O = F.output(OID)
C = F.cfg["materials"]
SKUS = O["skus"]
FULLS = [F.full(s) for s in SKUS]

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
    if v.get("tex"):  # 회색조 무늬 × 재질 색 (Mix 곱하기, factor 1 → glTF baseColorFactor)
        nt = m.node_tree
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(str(F.dir / "source" / "textures" / f"{FID}_{v['tex']}.png"), check_existing=True)
        tex.interpolation = "Linear"
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = 1.0
        mix.inputs[7].default_value = srgb(v["rgb"])
        nt.links.new(tex.outputs["Color"], mix.inputs[6])
        nt.links.new(mix.outputs[2], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = v["rough"]
    b.inputs["Metallic"].default_value = v.get("metal", 0.0)
    if v.get("coat"):
        b.inputs["Coat Weight"].default_value = v["coat"]
        b.inputs["Coat Roughness"].default_value = 0.03
    if v.get("alpha") is not None:
        b.inputs["Alpha"].default_value = v["alpha"]
    m.use_fake_user = True
    return m


BASE = {n: principled(n, v) for n, v in C["base"].items()}
ROLE = {r: [principled(f"{full}__{r}", C["roles"][r][sku]) for sku, full in zip(SKUS, FULLS)] for r in C.get("roles", {})}
VARMESH = []  # (mesh, [재질 SKU 순서])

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
    if mat.startswith("@"):
        mats = ROLE[mat[1:]]
        o.data.materials.append(mats[0])
        VARMESH.append((o.data, mats))
    else:
        o.data.materials.append(BASE[mat])
    objs[name] = o
# 1-1) 무늬 텍스처용 UV (materials.uv.<컴포넌트>). Blender 좌표 → spec mm: x, y = -Bz... (spec x = X, spec y = Z, spec z = -Y)
for cname, U in C.get("uv", {}).items():
    o = objs.get(cname)
    if o is None:
        continue
    me = o.data
    while me.uv_layers:  # OBJ 가 가져온 UV 는 버린다
        me.uv_layers.remove(me.uv_layers[0])
    uvl = me.uv_layers.new(name="UVMap")
    tw, th = U["tile_mm"]
    cx, cz = U.get("c", [0, 0])
    R = U.get("r", 100.0)
    y0, u0 = U.get("y0", 0.0), U.get("u0", 0.0)
    for poly in me.polygons:
        uvs = []
        for li in poly.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            x, y, z = co.x * 1000, co.z * 1000, -co.y * 1000
            if U["map"] == "cyl":
                a = math.atan2(x - cx, z - cz)  # 앞(+z) = 0
                uvs.append([(a * R - u0) / tw, (y - y0) / th])
            elif U["map"] == "+z":
                uvs.append([(x - u0) / tw, (y - y0) / th])
            elif U["map"] == "+x":
                uvs.append([(-z - u0) / tw, (y - y0) / th])
            elif U["map"] == "obround":  # 트랙 모양(평면 직선 반길이 L + 양끝 반원 r) 둘레 길이: 앞 직선 u = x, 양끝은 호 길이
                Lh, rr = U["L"], U["r"]
                if abs(x) <= Lh:
                    uu = x
                else:
                    uu = math.copysign(Lh + math.atan2(abs(x) - Lh, z) * rr, x)
                uvs.append([(uu - u0) / tw, (y - y0) / th])
            elif U["map"] == "+y":  # 윗면 평면: u = x, v = z (y0 = z 기준)
                uvs.append([(x - u0) / tw, (z - y0) / th])
            else:
                raise ValueError(U["map"])
        if U["map"] == "cyl":  # 이음매(뒤 ±π)를 걸친 면: 작은 쪽에 한 바퀴 더함 (텍스처 반복이라 이어짐)
            per = 2 * math.pi * R / tw
            us = [q[0] for q in uvs]
            if max(us) - min(us) > per / 2:
                for q in uvs:
                    if q[0] < 0:
                        q[0] += per
        for li, q in zip(poly.loop_indices, uvs):
            uvl.data[li].uv = q

for m in list(bpy.data.materials):
    if m not in BASE.values() and all(m not in v for v in ROLE.values()) and m.users == 0:
        bpy.data.materials.remove(m)


# 2) 인쇄 데칼: 면 앞 얇은 판, 투명 PNG 알파 잘라내기
def decal_mat(kind):
    name = f"ap_print_{kind}"
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(F.dir / "source" / "textures" / f"{FID}_{kind}.png"))
    rnd = nt.nodes.new("ShaderNodeMath")
    rnd.operation = "ROUND"
    nt.links.new(tex.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(tex.outputs["Alpha"], rnd.inputs[0])
    nt.links.new(rnd.outputs[0], b.inputs["Alpha"])
    b.inputs["Roughness"].default_value = 0.4
    m.use_fake_user = True
    return m


for dc in [d for d in F.cfg.get("decals", []) if d.get("output", OID) == OID]:
    kinds = [dc["kind_by_sku"][s] if "kind_by_sku" in dc else dc["kind"] for s in SKUS]
    w, h = dc["size"]
    x, y, z = dc["center"]
    if dc.get("facing") == "cyl":  # 원통 면을 따라 휜 데칼: 호를 24 칸으로 나눈 띠 메시, UV 0~1
        cx, cz = dc.get("c", [0, 0])
        R = dc["r"]
        a0 = math.atan2(x - cx, z - cz)
        n = 24
        verts, faces, uvs = [], [], []
        for i in range(n + 1):
            a = a0 + (i / n - 0.5) * w / R
            for j, yy in enumerate((y - h / 2, y + h / 2)):
                px, pz = cx + R * math.sin(a), cz + R * math.cos(a)
                verts.append((px / 1000, -pz / 1000, yy / 1000))
        for i in range(n):
            faces.append((2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1))
        me = bpy.data.meshes.new(dc["name"])
        me.from_pydata(verts, [], faces)
        uvl = me.uv_layers.new(name="UVMap")
        for poly in me.polygons:
            for li in poly.loop_indices:
                vi = me.loops[li].vertex_index
                uvl.data[li].uv = ((vi // 2) / n, vi % 2)
        o = bpy.data.objects.new(dc["name"], me)
        scene.collection.objects.link(o)
        mats = [decal_mat(k) for k in kinds]
        o.data.materials.append(mats[0])
        if len(set(kinds)) > 1:
            VARMESH.append((o.data, mats))
        objs[dc["name"]] = o
        continue
    bpy.ops.mesh.primitive_plane_add(size=1)
    o = bpy.context.active_object
    o.name = o.data.name = dc["name"]
    o.scale = (w / 1000, h / 1000, 1)
    rot = {"+z": (1.5707963267948966, 0, 0), "+x": (1.5707963267948966, 0, 1.5707963267948966), "-x": (1.5707963267948966, 0, -1.5707963267948966),
           "+y": (0, 0, 0)}[dc.get("facing", "+z")]
    if dc.get("tilt_deg"):  # +y 데칼만: 앞쪽이 낮아지게 x 축으로 기울임(기울어진 조작판 윗면)
        assert dc.get("facing") == "+y", dc["name"]
        rot = (math.radians(dc["tilt_deg"]), 0, 0)
    o.rotation_euler = rot
    o.location = (x / 1000, -z / 1000, y / 1000)  # spec(x, y 위, z 앞) → Blender(x, -y 앞, z 위)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    mats = [decal_mat(k) for k in kinds]
    o.data.materials.append(mats[0])
    if len(set(kinds)) > 1:
        VARMESH.append((o.data, mats))
    objs[dc["name"]] = o

# 3) KHR_materials_variants: 이름 = 전체 SKU, 역할 재질·데칼 재질이 SKU 마다 바뀐다
if not VARMESH:  # SKU 하나이거나 바뀌는 재질이 없으면: 첫 물체에 같은 재질 매핑을 달아 variant 이름(전체 SKU)이 GLB 에 남게 한다
    first = next(iter(objs.values()))
    VARMESH.append((first.data, [first.data.materials[0]] * len(FULLS)))
for i, full in enumerate(FULLS):
    v = scene.gltf2_KHR_materials_variants_variants.add()
    v.variant_idx = i
    v.name = full
for mesh, mats in VARMESH:
    dm = mesh.gltf2_variant_default_materials.add()
    dm.material_slot_index = 0
    dm.default_material = mats[0]
    for i, mat in enumerate(mats):
        e = mesh.gltf2_variant_mesh_data.add()
        e.material_slot_index = 0
        e.material = mat
        vv = e.variants.add()
        vv.variant.variant_idx = i

# 4) 저장
for o in bpy.data.objects:
    o["housetwin_family"] = FID
    o["housetwin_output"] = OID
scene["housetwin_axes"] = "Blender Z-up, front -Y, origin = output bbox bottom centre; GLB Y-up, front +Z"
world = bpy.data.worlds.new("preview_world")
world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs[0].default_value = (1, 1, 1, 1)
bg.inputs[1].default_value = 0.9
scene.world = world
bpy.ops.file.pack_all()
bpy.context.preferences.filepaths.save_version = 0  # .blend1 백업 안 만듦
glb = F.dir / "web" / f"{OID}.glb"
glb.parent.mkdir(parents=True, exist_ok=True)
kw = dict(filepath=str(glb), export_format="GLB", export_yup=True, export_apply=True, export_cameras=False,
          export_lights=False, export_extras=False, export_materials="EXPORT", export_image_format="AUTO")
props = {p.identifier for p in bpy.ops.export_scene.gltf.get_rna_type().properties}
for k in ("export_gltf_variants", "export_variants"):
    if k in props:
        kw[k] = True
bpy.ops.export_scene.gltf(**kw)
bpy.ops.wm.save_as_mainfile(filepath=str(F.dir / "source" / f"{OID}.blend"), compress=True)
info = {"glb": str(glb), "objects": {o.name: [round(v, 5) for v in (*o.bound_box[0], *o.bound_box[6])] for o in bpy.data.objects}}
print("BUILD_INFO " + json.dumps(info))
