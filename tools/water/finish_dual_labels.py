"""Only restore printed marks supported by exact-SKU gallery; CAD unchanged."""
import bpy,hashlib,json,shutil
from pathlib import Path
R=Path(__file__).resolve().parents[2];F=R/'models/lg/water-purifiers/WU923ACB';O=R/'docs/water/WU923ACB-review';backup=F/'source/before-dual-review';backup.mkdir(exist_ok=True)
for ext in ([] if (backup/'WU923ACB.blend').exists() else ['blend']):shutil.copy2(F/'source'/('WU923ACB.'+ext),backup/('WU923ACB.'+ext))
if not (backup/'WU923ACB.glb').exists():shutil.copy2(F/'web/WU923ACB.glb',backup/'WU923ACB.glb')
native={ext:hashlib.sha256((F/'source'/('WU923ACB.'+ext)).read_bytes()).hexdigest() for ext in ['f3d','step']}
bpy.ops.wm.open_mainfile(filepath=str(backup/'WU923ACB.blend'));bpy.context.scene.frame_set(1)
def decal(name,photo,uvfunc,limits,face):
 o=bpy.data.objects[name];base=o.data.materials[0];color=base.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value[:]
 mat=bpy.data.materials.new(name+'_OfficialPrint');mat.use_nodes=True;n=mat.node_tree.nodes;l=mat.node_tree.links;p=n['Principled BSDF'];p.inputs['Roughness'].default_value=.38
 tex=n.new('ShaderNodeTexImage');tex.image=bpy.data.images.load(str(R/'docs/water/references-v9'/photo));tex.image.pack();uvnode=n.new('ShaderNodeUVMap');uvnode.uv_map='OfficialMarkUV';l.new(uvnode.outputs['UV'],tex.inputs['Vector']);sep=n.new('ShaderNodeSeparateXYZ');l.new(uvnode.outputs['UV'],sep.inputs[0]);masks=[]
 for axis,operation,value in [(0,'GREATER_THAN',limits[0]),(0,'LESS_THAN',limits[1]),(1,'GREATER_THAN',limits[2]),(1,'LESS_THAN',limits[3])]:
  math=n.new('ShaderNodeMath');math.operation=operation;l.new(sep.outputs[axis],math.inputs[0]);math.inputs[1].default_value=value;masks.append(math.outputs[0])
 mask=masks[0]
 for other in masks[1:]:
  math=n.new('ShaderNodeMath');math.operation='MULTIPLY';l.new(mask,math.inputs[0]);l.new(other,math.inputs[1]);mask=math.outputs[0]
 bw=n.new('ShaderNodeRGBToBW');l.new(tex.outputs['Color'],bw.inputs[0])
 ramp=n.new('ShaderNodeMapRange');ramp.inputs['From Min'].default_value=.38;ramp.inputs['From Max'].default_value=.72;ramp.inputs['To Min'].default_value=1;ramp.inputs['To Max'].default_value=0;l.new(bw.outputs[0],ramp.inputs['Value'])
 alpha=n.new('ShaderNodeMath');alpha.operation='MULTIPLY';l.new(mask,alpha.inputs[0]);l.new(ramp.outputs[0],alpha.inputs[1])
 mix=n.new('ShaderNodeMixRGB');mix.inputs[1].default_value=color;mix.inputs[2].default_value=(.35,.35,.35,1);l.new(alpha.outputs[0],mix.inputs[0]);l.new(mix.outputs[0],p.inputs['Base Color'])
 o.data.materials.append(mat);idx=len(o.data.materials)-1;uv=o.data.uv_layers.new(name='OfficialMarkUV');o.data.uv_layers.active=uv;uv.active_render=True
 for poly in o.data.polygons:
  if face(poly):
   poly.material_index=idx
   for li in poly.loop_indices:uv.data[li].uv=uvfunc(o.matrix_world@o.data.vertices[o.data.loops[li].vertex_index].co)
 o['print_source']='https://static.lge.co.kr/kr/images/water-purifiers/md10017839/gallery/'+('medium06.jpg' if 'front' in photo else 'medium05.jpg');o['print_dimensions']='photo estimate, not an installation datum'
decal('FixedColumn','WU923ACB-front.jpg',lambda v:(.515+v.x*3,.38+(v.z-.084)*3),(.485,.545,.369,.391),lambda p:p.normal.y<-.5)
decal('WashArm','WU923ACB-controls.jpg',lambda v:(.854+v.x*3.75,.631+(v.y+.116)*1.45),(.822,.887,.616,.645),lambda p:p.normal.z>.9)
# Bake procedural masks to portable packed textures supported by glTF.
bpy.context.scene.render.engine='CYCLES';bpy.context.scene.cycles.samples=4
bpy.context.scene.render.bake.use_pass_direct=False;bpy.context.scene.render.bake.use_pass_indirect=False;bpy.context.scene.render.bake.use_pass_color=True
for name in ['FixedColumn','WashArm']:
 o=bpy.data.objects[name];bpy.ops.object.select_all(action='DESELECT');o.select_set(True);bpy.context.view_layer.objects.active=o
 uv=o.data.uv_layers.new(name='BakedPrintUV');o.data.uv_layers.active=uv;uv.active_render=True
 bpy.ops.object.mode_set(mode='EDIT');bpy.ops.mesh.select_all(action='SELECT');bpy.ops.uv.smart_project(island_margin=.02);bpy.ops.object.mode_set(mode='OBJECT')
 image=bpy.data.images.new(name+'_BakedOfficialPrint',width=1024,height=1024)
 for mat in o.data.materials:
  node=mat.node_tree.nodes.new('ShaderNodeTexImage');node.image=image;mat.node_tree.nodes.active=node
 bpy.ops.object.bake(type='DIFFUSE');image.pack()
 mat=bpy.data.materials.new(name+'_PortablePrint');mat.use_nodes=True;tex=mat.node_tree.nodes.new('ShaderNodeTexImage');tex.image=image;mat.node_tree.links.new(tex.outputs['Color'],mat.node_tree.nodes['Principled BSDF'].inputs['Base Color']);mat.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=.38
 o.data.materials.clear();o.data.materials.append(mat)
 for poly in o.data.polygons:poly.material_index=0
bpy.ops.wm.save_as_mainfile(filepath=str(F/'source/WU923ACB.blend'));bpy.ops.export_scene.gltf(filepath=str(F/'web/WU923ACB.glb'),export_format='GLB',export_yup=True,export_extras=True,export_animations=True)
bpy.ops.wm.open_mainfile(filepath=str(F/'source/WU923ACB.blend'));assert all(bpy.data.objects[x].data.uv_layers.get('OfficialMarkUV') for x in ['FixedColumn','WashArm'])
assert all(hashlib.sha256((F/'source'/('WU923ACB.'+ext)).read_bytes()).hexdigest()==h for ext,h in native.items())
(O/'material-change.json').write_text(json.dumps(dict(material_only=True,cad_hashes_unchanged=native,old_glb_sha256=hashlib.sha256((backup/'WU923ACB.glb').read_bytes()).hexdigest(),new_glb_sha256=hashlib.sha256((F/'web/WU923ACB.glb').read_bytes()).hexdigest(),changes=['washing button print','column ThinQ print'],reopened_blend=True),indent=2),'utf8')
