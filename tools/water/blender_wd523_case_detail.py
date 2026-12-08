import bpy,json,hashlib
from pathlib import Path
from mathutils import Vector
R=Path(__file__).resolve().parents[2];F=R/'models/lg/water-purifiers/WD523VCT';S=F/'source';D=R/'docs/water/WD523VCT-case-review';D.mkdir(exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=str(S/'WD523VCT.blend'));recipe=json.loads((S/'cad-recipe.json').read_text('utf8'));parts={p['name']:p for p in recipe['parts']};names=['Body','SideCoverLeft','SideCoverRight','FrontLowerCover','FootFrontLeft','FootFrontRight','FootRearLeft','FootRearRight'];parent=bpy.data.objects['FixedAssembly'];existing=set(bpy.context.scene.objects)
bpy.ops.wm.obj_import(filepath=str(S/'WD523VCT-case-mm.obj'),forward_axis='Y',up_axis='Z',use_split_groups=True,use_split_objects=True);added=[o for o in bpy.context.scene.objects if o not in existing];bpy.context.view_layer.update();selected={}
for name in names:
 p=parts[name];matches=[]
 for o in added:
  pts=[o.matrix_world@Vector(v) for v in o.bound_box];center=[(max(v[i] for v in pts)+min(v[i] for v in pts))/2 for i in range(3)]
  if all(abs(a-b)<.1 for a,b in zip(o.dimensions,p['size_xyz_mm'])) and all(abs(a-b)<.1 for a,b in zip(center,p['center_xyz_mm'])):matches.append(o)
 assert len(matches)==1,(name,len(matches));selected[name]=matches[0]
dark=bpy.data.materials.new('Feet rubber approximate');dark.use_nodes=True;dark.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(.025,.025,.025,1);dark.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=.7
for name,o in selected.items():
 if bpy.data.objects.get(name):bpy.data.objects.remove(bpy.data.objects[name],do_unlink=True)
 o.name=name;o.scale*=.001;bpy.context.view_layer.objects.active=o;bpy.ops.object.select_all(action='DESELECT');o.select_set(True);bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);o.parent=parent;o['detail_verified']=False;o['dimension_basis']='photo estimate, not certified installation geometry';o.data.materials.clear();o.data.materials.append(dark if name.startswith('Foot') else bpy.data.materials['SKU_WD523VCT'])
 mod=o.modifiers.new('Photo estimated case radius','BEVEL');mod.width=min(parts[name]['edge_radius_preview_mm'],min(parts[name]['size_xyz_mm'])/4)/1000;mod.segments=4;o.modifiers.new('Normals','WEIGHTED_NORMAL')
for o in added:
 if o not in selected.values():bpy.data.objects.remove(o,do_unlink=True)
bpy.ops.wm.save_as_mainfile(filepath=str(S/'WD523VCT.blend'));G=F/'web/WD523VCT.glb';bpy.ops.export_scene.gltf(filepath=str(G),export_format='GLB',export_yup=True,export_extras=True,export_apply=True)
bpy.ops.wm.open_mainfile(filepath=str(S/'WD523VCT.blend'));assert all(bpy.data.objects[n].parent.name=='FixedAssembly' for n in names)
bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.gltf(filepath=str(G));assert all(bpy.data.objects.get(n) for n in names)
scene=bpy.context.scene;scene.render.engine='CYCLES';scene.cycles.samples=16;scene.render.resolution_x=700;scene.render.resolution_y=700;scene.render.resolution_percentage=100;scene.world=bpy.data.worlds.new('ReviewWorld');scene.world.use_nodes=True;scene.world.node_tree.nodes['Background'].inputs[0].default_value=(1,1,1,1);scene.world.node_tree.nodes['Background'].inputs[1].default_value=.8;scene.view_settings.view_transform='Standard';scene.view_settings.exposure=-.6
bpy.ops.object.light_add(type='AREA',location=(-2,-3,4));bpy.context.object.data.energy=350;bpy.context.object.data.size=4;bpy.ops.object.camera_add();cam=bpy.context.object;scene.camera=cam;cam.data.type='ORTHO';cam.data.ortho_scale=.55;target=Vector((0,0,.209))
for name,offset in [('front',(0,-3,.4)),('side',(3,0,.05)),('threequarter',(-1.4,-3,.9))]:
 for tray in ['DripTray','TrayGrid']:bpy.data.objects[tray].hide_render=True
 cam.location=target+Vector(offset);cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();scene.render.filepath=str(D/(name+'.png'));bpy.ops.render.render(write_still=True)
(D/'roundtrip.json').write_text(json.dumps(dict(sku='WD523VCT',modified_parts=names,blend_reopened=True,glb_reimported=True,glb_sha256=hashlib.sha256(G.read_bytes()).hexdigest(),photo_approximation=True,physical_installation_verified=False),indent=2),'utf8')
