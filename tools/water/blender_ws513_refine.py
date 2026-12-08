import bpy,json,hashlib
from pathlib import Path
from mathutils import Vector
R=Path(__file__).resolve().parents[2];F=R/'models/lg/water-purifiers/WS513SH';S=F/'source';Q=F/'qa/fridge-baseline';Q.mkdir(exist_ok=True)
native=json.loads((F/'qa/native-fridge-baseline.json').read_text('utf8'))
bpy.ops.wm.open_mainfile(filepath=str(S/'WS513SH.blend'))
transforms={o.name:[list(v) for v in o.matrix_world] for o in bpy.context.scene.objects if o.type=='EMPTY'}
for o in list(bpy.data.objects):
 if o.type in ['CAMERA','LIGHT'] or o.name.startswith('Lever'):bpy.data.objects.remove(o,do_unlink=True)
metal=bpy.data.materials.get('Nozzle_Metal');dark=bpy.data.materials.get('Dark_Polymer');finish=bpy.data.materials.get('SKU_WS513SH');assert metal and dark and finish
for name in ['DispensingRecess','Tray']:
 objs=[o for o in bpy.data.objects if o.name.startswith(name)];assert objs
 for o in objs:o.data.materials.clear();o.data.materials.append(metal if name=='DispensingRecess' else finish)
for part in native['estimated_parts']:
 name=part['name'];existing=set(bpy.data.objects);bpy.ops.wm.obj_import(filepath=str(S/('refine-'+name+'.obj')),forward_axis='Y',up_axis='Z');new=[o for o in bpy.data.objects if o not in existing and o.type=='MESH'];assert len(new)==1
 o=new[0];o.name=name;o.scale*=.001;bpy.context.view_layer.objects.active=o;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);world=o.matrix_world.copy();o.parent=bpy.data.objects['FixedAssembly'];o.matrix_world=world;o.data.materials.clear();o.data.materials.append(metal if name.startswith('Dispense') else dark)
 mod=o.modifiers.new('Photo estimated edge finish','BEVEL');mod.width=.004 if name.startswith('Dispense') else .0003;mod.segments=4;o.modifiers.new('Normals','WEIGHTED_NORMAL');o['detail_dimensions_official']=False
# Preserve official labelled overall dimensions; no copied installation rules.
assert all([list(v) for v in bpy.data.objects[n].matrix_world]==matrix for n,matrix in transforms.items())
bpy.ops.wm.save_as_mainfile(filepath=str(S/'WS513SH.blend'));bpy.ops.export_scene.gltf(filepath=str(F/'web/WS513SH.glb'),export_format='GLB',export_yup=True,export_extras=True,export_animations=False)
bpy.ops.wm.open_mainfile(filepath=str(S/'WS513SH.blend'));assert len([o for o in bpy.data.objects if o.name.startswith('TraySlot')])==32
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False);bpy.ops.import_scene.gltf(filepath=str(F/'web/WS513SH.glb'));bpy.context.view_layer.update();scene=bpy.context.scene
points=[o.matrix_world@Vector(v) for o in scene.objects if o.type=='MESH' for v in o.bound_box];lo=Vector([min(v[i] for v in points) for i in range(3)]);hi=Vector([max(v[i] for v in points) for i in range(3)]);size=[v*1000 for v in hi-lo];assert all(abs(a-b)<.2 for a,b in zip(size,[360,462,1257])),size
scene.render.engine='CYCLES';scene.cycles.samples=16;scene.cycles.use_denoising=True;scene.render.resolution_x=800;scene.render.resolution_y=800;scene.render.resolution_percentage=100;scene.render.film_transparent=True
scene.world.use_nodes=True;scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.8,.8,.8,1);scene.world.node_tree.nodes['Background'].inputs[1].default_value=.7
bpy.ops.object.light_add(type='AREA',location=(-2,-3,4));bpy.context.object.data.energy=500;bpy.context.object.data.size=3;bpy.ops.object.camera_add();cam=bpy.context.object;scene.camera=cam;cam.data.type='ORTHO';cam.data.ortho_scale=1.5;target=(lo+hi)/2
for name,pos in [('front',(0,-4,target.z)),('side',(4,0,target.z)),('threequarter',(2,-3,target.z+1))]:
 cam.location=pos;cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();scene.render.filepath=str(Q/(name+'.png'));bpy.ops.render.render(write_still=True)
(Q/'result.json').write_text(json.dumps(dict(sku='WS513SH',pipeline='existing Fusion -> STEP reopen -> per-part OBJ -> existing Blender -> GLB reimport',bounds_xyz_mm=size,source_reopened=True,glb_reimported=True,nodes_preserved=True,appearance_pass=False,appearance_pending=['control printing','official multi-view photo comparison','rear details'],installation_full_verified=False,browser_verified=False,glb_sha256=hashlib.sha256((F/'web/WS513SH.glb').read_bytes()).hexdigest()),indent=2),'utf8')
print('WS513SH Blender/GLB correction and dimensions verified')
