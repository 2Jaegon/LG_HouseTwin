"""Photo-observed vertical brushed/fluted surface; appearance approximation only."""
import bpy,math,json,shutil,hashlib
from pathlib import Path
R=Path(__file__).resolve().parents[2];F=R/'models/lg/water-purifiers/WS511SH';S=F/'source';B=S/'WS511SH.blend';G=F/'web/WS511SH.glb';backup=S/'before-ribbed-surface';backup.mkdir(exist_ok=False);shutil.copy2(B,backup/B.name);shutil.copy2(G,backup/G.name)
bpy.ops.wm.open_mainfile(filepath=str(B));o=bpy.data.objects['DispensingRecess'];mat=o.data.materials[0].copy();mat.name='WS511SH_photo_ribbed_metal';o.data.materials.clear();o.data.materials.append(mat);mat.use_nodes=True;p=mat.node_tree.nodes.get('Principled BSDF');p.inputs['Metallic'].default_value=.7;p.inputs['Roughness'].default_value=.4
img=bpy.data.images.new('WS511SH approximate vertical surface normal',width=512,height=64);pixels=[]
for y in range(64):
 for x in range(512):
  nx=.45*math.sin(2*math.pi*64*x/512);nz=math.sqrt(1-nx*nx);pixels.extend((nx*.5+.5,.5,nz*.5+.5,1))
img.pixels.foreach_set(pixels);img.colorspace_settings.name='Non-Color';img.filepath_raw=str(S/'WS511SH-rib-normal.png');img.file_format='PNG';img.save();img.pack();tex=mat.node_tree.nodes.new('ShaderNodeTexImage');tex.image=img;normal=mat.node_tree.nodes.new('ShaderNodeNormalMap');normal.inputs['Strength'].default_value=.6;mat.node_tree.links.new(tex.outputs['Color'],normal.inputs['Color']);mat.node_tree.links.new(normal.outputs['Normal'],p.inputs['Normal'])
uv=o.data.uv_layers.active or o.data.uv_layers.new(name='SurfaceUV');coords=[v.co for v in o.data.vertices];lo=[min(v[i] for v in coords) for i in range(3)];hi=[max(v[i] for v in coords) for i in range(3)]
for poly in o.data.polygons:
 for li in poly.loop_indices:
  v=o.data.vertices[o.data.loops[li].vertex_index].co;uv.data[li].uv=((v.x-lo[0])/(hi[0]-lo[0]),(v.z-lo[2])/(hi[2]-lo[2]))
o['surface_basis']='Official WS511SH front photograph; approximate normal-map finish, no physical groove dimensions';bpy.ops.wm.save_as_mainfile(filepath=str(B));bpy.ops.export_scene.gltf(filepath=str(G),export_format='GLB',export_yup=True,export_extras=True,export_apply=True)
bpy.ops.wm.open_mainfile(filepath=str(B));assert bpy.data.objects['DispensingRecess'].data.materials[0].name=='WS511SH_photo_ribbed_metal'
(F/'qa/surface-revision.json').write_text(json.dumps(dict(sku='WS511SH',material_only=True,cad_unchanged=True,official_reference='docs/water/references-v8/WS511SH-front-official.jpg',normal_map_photo_approximation=True,physical_dimensions_verified=False,blend_sha256=hashlib.sha256(B.read_bytes()).hexdigest(),glb_sha256=hashlib.sha256(G.read_bytes()).hexdigest()),indent=2),'utf8')
