"""Material-only amendment of existing WU523ACB; keep CAD and transforms intact."""
import bpy,json,shutil,hashlib
from pathlib import Path
from mathutils import Vector
R=Path(__file__).resolve().parents[2];F=R/'models/lg/water-purifiers/WU523ACB';backup=F/'source/before-v8'
assert not backup.exists();backup.mkdir()
for name in ['WU523ACB.blend'] :shutil.copy2(F/'source'/name,backup/name)
shutil.copy2(F/'web/WU523ACB.glb',backup/'WU523ACB.glb')
bpy.ops.wm.open_mainfile(filepath=str(F/'source/WU523ACB.blend'));bpy.context.scene.frame_set(1)
before={o.name:list(o.matrix_world) for o in bpy.context.scene.objects}
img=bpy.data.images.load(str(R/'docs/water/references-v8/WU523ACB-top-official.jpg'));img.pack()
mat=bpy.data.materials.new('WU523ACB_OfficialTop_ControlPrint');mat.use_nodes=True
bsdf=mat.node_tree.nodes.get('Principled BSDF');bsdf.inputs['Roughness'].default_value=.38
tex=mat.node_tree.nodes.new('ShaderNodeTexImage');tex.image=img;mat.node_tree.links.new(tex.outputs['Color'],bsdf.inputs['Base Color'])
o=bpy.data.objects['HeadArm'];o.data.materials.append(mat);idx=len(o.data.materials)-1;uv=o.data.uv_layers.new(name='OfficialTopUV')
o.data.uv_layers.active=uv;uv.active_render=True
for poly in o.data.polygons:
    if poly.normal.z>.9:
        poly.material_index=idx
        for li in poly.loop_indices:
            v=o.matrix_world@o.data.vertices[o.data.loops[li].vertex_index].co
            uv.data[li].uv=(.404+(v.x+.024)/.048*.192, .875-(.024-v.y)/.188*.744)
o['control_print_source']='https://static.lge.co.kr/kr/images/water-purifiers/md10035828/gallery/medium05.jpg'
o['control_print_scope']='photo surface reproduction; not calibrated color, pivot or installation evidence'
finish=bpy.data.materials['Finish_Preview_Beige'];p=finish.node_tree.nodes['Principled BSDF']
rgb=[((v/255+.055)/1.055)**2.4 for v in [230,227,223]];finish.diffuse_color=(*rgb,1);p.inputs['Base Color'].default_value=(*rgb,1)
nozzle=bpy.data.materials.new('WU523ACB_NozzleSteel');nozzle.use_nodes=True;p=nozzle.node_tree.nodes['Principled BSDF'];p.inputs['Base Color'].default_value=(.3,.3,.3,1);p.inputs['Metallic'].default_value=.9;p.inputs['Roughness'].default_value=.24
bpy.data.objects['HeadNozzle'].data.materials.clear();bpy.data.objects['HeadNozzle'].data.materials.append(nozzle)
assert all(list(bpy.data.objects[n].matrix_world)==v for n,v in before.items())
bpy.ops.wm.save_as_mainfile(filepath=str(F/'source/WU523ACB.blend'))
bpy.ops.export_scene.gltf(filepath=str(F/'web/WU523ACB.glb'),export_format='GLB',export_yup=True,export_extras=True,export_animations=True)
bpy.ops.wm.open_mainfile(filepath=str(F/'source/WU523ACB.blend'));assert bpy.data.images.get('WU523ACB-top-official.jpg').packed_file
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False);bpy.ops.import_scene.gltf(filepath=str(F/'web/WU523ACB.glb'))
assert all(n in bpy.data.objects for n in ['WaterHeadPivot','LowerAssembly','FixedAssembly','HeadArm'])
scene=bpy.context.scene;scene.frame_set(1);bpy.context.view_layer.update();meshes=[o for o in scene.objects if o.type=='MESH'];coords=[o.matrix_world@Vector(c) for o in meshes for c in o.bound_box]
size=[(max(v[i] for v in coords)-min(v[i] for v in coords))*1000 for i in range(3)]
out=F/'qa/v8-final-glb';out.mkdir(exist_ok=True)
scene.render.engine='CYCLES';scene.cycles.samples=16;scene.cycles.use_denoising=True;scene.render.resolution_x=800;scene.render.resolution_y=800;scene.render.resolution_percentage=100;scene.render.film_transparent=True
scene.world.use_nodes=True;scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.8,.8,.8,1)
bpy.ops.object.light_add(type='AREA',location=(1,-2,2));bpy.context.object.data.energy=350;bpy.context.object.data.size=3
bpy.ops.object.camera_add();cam=bpy.context.object;scene.camera=cam;cam.data.type='ORTHO';cam.data.ortho_scale=.4;target=Vector((0,-.06,.14))
for name,pos in [('front',(0,-2,.14)),('side',(2,0,.14)),('threequarter',(1,-2,.8)),('top',(0,-.06,2))]:
    cam.location=pos;cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();scene.render.filepath=str(out/(name+'.png'));bpy.ops.render.render(write_still=True)
result=dict(sku='WU523ACB',material_only=True,cad_unchanged=True,transforms_preserved=True,bounds_xyz_mm=size,reopened_blend=True,reimported_final_glb=True,embedded_control_texture=True,glb_sha256=hashlib.sha256((F/'web/WU523ACB.glb').read_bytes()).hexdigest(),appearance_score=None,browser_verified=False)
(F/'qa/roundtrip-v8.json').write_text(json.dumps(result,indent=2),'utf8');print(json.dumps(result))
