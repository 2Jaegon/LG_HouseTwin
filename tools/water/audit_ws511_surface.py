import bpy,json,hashlib
from pathlib import Path
R=Path(__file__).resolve().parents[2];F=R/'models/lg/water-purifiers/WS511SH';B=F/'source/WS511SH.blend';G=F/'web/WS511SH.glb'
bpy.ops.wm.open_mainfile(filepath=str(B));o=bpy.data.objects['DispensingRecess'];assert o.data.materials[0].name=='WS511SH_photo_ribbed_metal';assert o.data.materials[0].node_tree.nodes.get('Principled BSDF').inputs['Normal'].is_linked
bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.gltf(filepath=str(G));assert bpy.data.objects['DispensingRecess'].data.materials[0].node_tree.nodes.get('Principled BSDF').inputs['Normal'].is_linked
(F/'qa/surface-revision.json').write_text(json.dumps(dict(sku='WS511SH',material_only=True,cad_unchanged=True,official_reference='docs/water/references-v8/WS511SH-front-official.jpg',normal_map_photo_approximation=True,physical_dimensions_verified=False,blend_reopened=True,glb_texture_reimported=True,blend_sha256=hashlib.sha256(B.read_bytes()).hexdigest(),glb_sha256=hashlib.sha256(G.read_bytes()).hexdigest()),indent=2),'utf8')
