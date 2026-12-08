"""Update existing BLEND from reimported STEP parts; preserve assembly controls."""
import bpy,json,math,hashlib
from pathlib import Path
from mathutils import Vector
R=Path(__file__).resolve().parents[2];F=R/'models/lg/water-purifiers/WU923ACB';src=F/'source'
bpy.ops.wm.open_mainfile(filepath=str(src/'WU923ACB.blend'));bpy.context.scene.frame_set(1)
before={o.name:tuple(tuple(v) for v in o.matrix_world) for o in bpy.context.scene.objects if o.type=='EMPTY'}
for name in ['WashArm','WashCollar','WashNozzle','HeadNozzle']:
 old=bpy.data.objects[name];parent=old.parent;mats=list(old.data.materials);bpy.data.objects.remove(old,do_unlink=True)
 existing=set(bpy.data.objects);bpy.ops.wm.obj_import(filepath=str(src/('v9-'+name+'.obj')),forward_axis='Y',up_axis='Z')
 new=[o for o in bpy.data.objects if o not in existing and o.type=='MESH'];assert len(new)==1;o=new[0];o.name=name;o.scale*=.001;bpy.context.view_layer.objects.active=o;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
 world=o.matrix_world.copy();o.parent=parent;o.matrix_world=world;o.data.materials.clear()
 for m in mats:o.data.materials.append(m)
 bevel=o.modifiers.new('Preview edge finish','BEVEL');bevel.width=.0008;bevel.segments=3;o.modifiers.new('Normals','WEIGHTED_NORMAL');o['geometry_evidence']='Fusion source -> STEP reimport -> OBJ; detail dimensions photo estimates'
finish=bpy.data.materials['Finish_Preview_Beige'];rgb=[((v/255+.055)/1.055)**2.4 for v in [230,227,223]];finish.diffuse_color=(*rgb,1);finish.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(*rgb,1)
metal=bpy.data.materials.new('WU923ACB_OutletSteel');metal.use_nodes=True;p=metal.node_tree.nodes['Principled BSDF'];p.inputs['Base Color'].default_value=(.36,.36,.36,1);p.inputs['Metallic'].default_value=.9;p.inputs['Roughness'].default_value=.22
for name in ['HeadNozzle','WashNozzle']:
 o=bpy.data.objects[name];o.data.materials.clear();o.data.materials.append(metal)
img=bpy.data.images.load(str(R/'docs/water/references-v9/WU923ACB-controls.jpg'));img.pack()
mat=bpy.data.materials.new('WU923ACB_Official_ControlPrint');mat.use_nodes=True;tex=mat.node_tree.nodes.new('ShaderNodeTexImage');tex.image=img;mat.node_tree.links.new(tex.outputs['Color'],mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'])
o=bpy.data.objects['HeadArm'];o.data.materials.append(mat);idx=len(o.data.materials)-1;uv=o.data.uv_layers.new(name='OfficialControlsUV');o.data.uv_layers.active=uv;uv.active_render=True
for poly in o.data.polygons:
 if poly.normal.z>.9:
  poly.material_index=idx
  for li in poly.loop_indices:
   v=o.matrix_world@o.data.vertices[o.data.loops[li].vertex_index].co;t=max(0,min(1,(.024-v.y)/.188));half=.070+.012*t
   uv.data[li].uv=(.516+(v.x/.024)*half,.852-t*.196)
o['texture_source']='https://static.lge.co.kr/kr/images/water-purifiers/md10017839/gallery/medium05.jpg';o['mapping_status']='photo perspective approximate; appearance QA pending'
assert all(tuple(tuple(v) for v in bpy.data.objects[n].matrix_world)==matrix for n,matrix in before.items())
bpy.ops.wm.save_as_mainfile(filepath=str(src/'WU923ACB.blend'));bpy.ops.export_scene.gltf(filepath=str(F/'web/WU923ACB.glb'),export_format='GLB',export_yup=True,export_extras=True,export_animations=True)
bpy.ops.wm.open_mainfile(filepath=str(src/'WU923ACB.blend'));assert bpy.data.images.get('WU923ACB-controls.jpg').packed_file
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False);bpy.ops.import_scene.gltf(filepath=str(F/'web/WU923ACB.glb'))
for n in ['WaterHeadPivot','WashHeadPivot','FixedAssembly','LowerAssembly']:assert n in bpy.data.objects
assert bpy.data.objects['WashArm'].parent.name=='WashHeadPivot';assert bpy.data.objects['HeadNozzle'].parent.name=='WaterHeadPivot'
scene=bpy.context.scene;scene.frame_set(1);bpy.context.view_layer.update();meshes=[o for o in scene.objects if o.type=='MESH'];coords=[o.matrix_world@Vector(c) for o in meshes for c in o.bound_box];sizes=[(max(v[i] for v in coords)-min(v[i] for v in coords))*1000 for i in range(3)]
out=F/'qa/v9-final-glb';out.mkdir(exist_ok=True)
scene.render.engine='CYCLES';scene.cycles.samples=12;scene.cycles.use_denoising=True;scene.render.resolution_x=800;scene.render.resolution_y=800;scene.render.resolution_percentage=100;scene.render.film_transparent=True
scene.world.use_nodes=True;scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.7,.7,.7,1);scene.world.node_tree.nodes['Background'].inputs[1].default_value=.5
bpy.ops.object.light_add(type='AREA',location=(1,-3,3));bpy.context.object.data.energy=300;bpy.context.object.data.size=3;bpy.ops.object.camera_add();cam=bpy.context.object;scene.camera=cam;cam.data.type='ORTHO';cam.data.ortho_scale=.4;target=Vector((0,-.06,.14))
for o in bpy.data.objects['LowerAssembly'].children_recursive:o.hide_render=True
for name,pos in [('front',(0,-3,.14)),('side',(3,0,.14)),('threequarter',(2,-3,1.14)),('controls',(0,-1,1.5)),('dual-rotated',(2,-3,1.14))]:
 if name=='dual-rotated':bpy.data.objects['WashHeadPivot'].rotation_euler.z=math.pi/2
 cam.location=pos;cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();scene.render.filepath=str(out/(name+'.png'));bpy.ops.render.render(write_still=True)
qa=dict(sku='WU923ACB',revision='v9',reopened_blend=True,reimported_glb=True,step_derived_parts=['WashArm','WashCollar','WashNozzle','HeadNozzle'],assembly_transforms_preserved=True,embedded_texture=True,bounds_xyz_mm=sizes,appearance_score=None,appearance_verified=False,installation_evidence_complete=False,browser_verified=False,glb_sha256=hashlib.sha256((F/'web/WU923ACB.glb').read_bytes()).hexdigest())
(F/'qa/roundtrip-v9.json').write_text(json.dumps(qa,indent=2),'utf8');print(json.dumps(qa))
