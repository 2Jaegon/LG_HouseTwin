import bpy,json,shutil,hashlib
from pathlib import Path
from mathutils import Vector
R=Path(__file__).resolve().parents[2];M=R/'models/lg/water-purifiers'
for sku in ['WD522MH','WD522MN']:
 F=M/sku;S=F/'source';assert (F/'qa/native-fridge-baseline.json').exists()
 contract=json.loads((F/'metadata/contract.json').read_text('utf8'));bpy.ops.wm.open_mainfile(filepath=str(M/'WD522MC/source/WD522MC.blend'))
 for o in list(bpy.data.objects):
  if o.type in ['CAMERA','LIGHT']:bpy.data.objects.remove(o,do_unlink=True)
  else:o['sku']=sku
 h=contract['finish']['hex_approx'].lstrip('#');rgb=[((int(h[i:i+2],16)/255+.055)/1.055)**2.4 for i in (0,2,4)]
 changed=[]
 for mat in bpy.data.materials:
  if mat.name.startswith('Finish_') or mat.name.startswith('SKU_WD522MC'):
   mat.name='SKU_'+sku;mat.diffuse_color=(*rgb,1)
   if mat.use_nodes:mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(*rgb,1)
   changed.append(mat.name)
 assert changed,'No exterior material mapped'
 bpy.ops.wm.save_as_mainfile(filepath=str(S/(sku+'.blend')));bpy.ops.export_scene.gltf(filepath=str(F/'web'/(sku+'.glb')),export_format='GLB',export_yup=True,export_extras=True,export_animations=True)
 bpy.ops.wm.open_mainfile(filepath=str(S/(sku+'.blend')));assert bpy.data.objects.get('DesktopOutletPivot')
 bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False);bpy.ops.import_scene.gltf(filepath=str(F/'web'/(sku+'.glb')));bpy.context.view_layer.update();scene=bpy.context.scene
 assert bpy.data.objects.get('DesktopOutletPivot');points=[o.matrix_world@Vector(v) for o in scene.objects if o.type=='MESH' for v in o.bound_box];lo=Vector([min(v[i] for v in points) for i in range(3)]);hi=Vector([max(v[i] for v in points) for i in range(3)]);size=[v*1000 for v in hi-lo]
 Q=F/'qa/fridge-baseline';Q.mkdir(exist_ok=True);scene.render.engine='CYCLES';scene.cycles.samples=12;scene.cycles.use_denoising=True;scene.render.resolution_x=600;scene.render.resolution_y=600;scene.render.resolution_percentage=100;scene.render.film_transparent=True
 scene.world.use_nodes=True;scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.8,.8,.8,1);scene.world.node_tree.nodes['Background'].inputs[1].default_value=.7
 bpy.ops.object.light_add(type='AREA',location=(-2,-3,4));bpy.context.object.data.energy=500;bpy.context.object.data.size=3;bpy.ops.object.camera_add();cam=bpy.context.object;scene.camera=cam;cam.data.type='ORTHO';cam.data.ortho_scale=max(size)/1000*1.35;target=(lo+hi)/2
 for name,pos in [('front',(0,-3,target.z)),('side',(3,0,target.z)),('threequarter',(2,-3,target.z+1))]:
  cam.location=pos;cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();scene.render.filepath=str(Q/(name+'.png'));bpy.ops.render.render(write_still=True)
 (Q/'result.json').write_text(json.dumps(dict(sku=sku,geometry_source='WD522MC v8 refined native',appearance_pass=False,color_calibrated=False,per_sku_finish=contract['finish'],source_reopened=True,glb_reimported=True,bounds_xyz_mm=size,installation_rules_inherited=False,physical_movement_path_verified=False,browser_verified=False,glb_sha256=hashlib.sha256((F/'web'/(sku+'.glb')).read_bytes()).hexdigest()),ensure_ascii=False,indent=2),'utf8')
 print('REFINED',sku,flush=True)
