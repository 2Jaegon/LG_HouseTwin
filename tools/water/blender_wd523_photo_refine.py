import bpy,json,math,hashlib
from pathlib import Path
from mathutils import Vector
R=Path(__file__).resolve().parents[2];F=R/'models/lg/water-purifiers/WD523VCT';S=F/'source';D=R/'docs/water/WD523VCT-review'
bpy.ops.wm.open_mainfile(filepath=str(S/'WD523VCT.blend'));recipe=json.loads((S/'cad-recipe.json').read_text('utf8'));parts={p['name']:p for p in recipe['parts']};names=['ControlHead','ControlPanel','WaterNozzle','NozzleCollar'];parent=bpy.data.objects['DesktopOutletPivot'];existing=set(bpy.context.scene.objects)
bpy.ops.wm.obj_import(filepath=str(S/'WD523VCT-photo-mm.obj'),forward_axis='Y',up_axis='Z',use_split_groups=True,use_split_objects=True);added=[o for o in bpy.context.scene.objects if o not in existing];bpy.context.view_layer.update();selected={}
for name in names:
 matches=[o for o in added if all(abs(a-b)<.1 for a,b in zip(o.dimensions,parts[name]['size_xyz_mm']))];assert len(matches)==1,(name,[(o.name,list(o.dimensions)) for o in added]);selected[name]=matches[0]
for name,o in selected.items():
 if bpy.data.objects.get(name):bpy.data.objects.remove(bpy.data.objects[name],do_unlink=True)
 o.name=name;o.scale*=.001;bpy.context.view_layer.objects.active=o;bpy.ops.object.select_all(action='DESELECT');o.select_set(True);bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);o.parent=parent;o['detail_verified']=False
 mod=o.modifiers.new('Photo estimated edge radius','BEVEL');mod.width=parts[name]['edge_radius_preview_mm']/1000;mod.segments=4;o.modifiers.new('Normals','WEIGHTED_NORMAL')
for o in added:
 if o not in selected.values():bpy.data.objects.remove(o,do_unlink=True)
def linear(v):return v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4
finish=bpy.data.materials['SKU_WD523VCT'];rgb=[linear(x/255) for x in [231,228,221]];finish.diffuse_color=(*rgb,1);finish.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(*rgb,1)
finish.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=.55
for mod in bpy.data.objects['Body'].modifiers:
 if mod.type=='BEVEL':mod.width=.002
metal=bpy.data.materials.new('WD523_photo_chrome');metal.use_nodes=True;p=metal.node_tree.nodes['Principled BSDF'];p.inputs['Base Color'].default_value=(.4,.42,.43,1);p.inputs['Metallic'].default_value=.92;p.inputs['Roughness'].default_value=.22
for name,o in selected.items():o.data.materials.clear();o.data.materials.append(metal if name in ['WaterNozzle','NozzleCollar'] else finish)
img=bpy.data.images.load(str(D/'front-official.png'));img.pack();mat=bpy.data.materials.new('WD523_Official_Control_Print');mat.use_nodes=True;bsdf=mat.node_tree.nodes['Principled BSDF'];bsdf.inputs['Roughness'].default_value=.38;tex=mat.node_tree.nodes.new('ShaderNodeTexImage');tex.image=img;mat.node_tree.links.new(tex.outputs['Color'],bsdf.inputs['Base Color'])
o=selected['ControlPanel'];o.data.materials.append(mat);uv=o.data.uv_layers.new(name='OfficialControlUV');o.data.uv_layers.active=uv;uv.active_render=True;bpy.context.view_layer.update()
for poly in o.data.polygons:
 if poly.normal.y<-.9:
  poly.material_index=1
  for li in poly.loop_indices:
   v=o.matrix_world@o.data.vertices[o.data.loops[li].vertex_index].co;uv.data[li].uv=(.404+(v.x+.048)/.096*.192,.510+(v.z-.248)/.166*.315)
o['texture_source']='Official gallery medium01.jpg; planar crop; photo approximation'
bpy.ops.wm.save_as_mainfile(filepath=str(S/'WD523VCT.blend'));G=F/'web/WD523VCT.glb';bpy.ops.export_scene.gltf(filepath=str(G),export_format='GLB',export_yup=True,export_extras=True,export_animations=True,export_apply=True)
bpy.ops.wm.open_mainfile(filepath=str(S/'WD523VCT.blend'));assert bpy.data.objects['ControlPanel'].parent.name=='DesktopOutletPivot'
bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.gltf(filepath=str(G));assert bpy.data.objects['ControlPanel'].parent.name=='DesktopOutletPivot';assert bpy.data.images
scene=bpy.context.scene;scene.render.engine='CYCLES';scene.cycles.samples=16;scene.render.resolution_x=700;scene.render.resolution_y=700;scene.render.resolution_percentage=100;scene.world=bpy.data.worlds.new('ReviewWorld');scene.world.use_nodes=True;scene.world.node_tree.nodes['Background'].inputs[0].default_value=(1,1,1,1);scene.world.node_tree.nodes['Background'].inputs[1].default_value=.8;scene.view_settings.view_transform='Standard';scene.view_settings.exposure=-.6
bpy.ops.object.light_add(type='AREA',location=(-2,-3,4));bpy.context.object.data.energy=350;bpy.context.object.data.size=4;bpy.ops.object.camera_add();cam=bpy.context.object;scene.camera=cam;cam.data.type='ORTHO';cam.data.ortho_scale=.55;target=Vector((0,0,.209))
for name,offset in [('front',(0,-3,.4)),('side',(3,0,.05)),('threequarter',(-1.4,-3,.9))]:
 for tray in ['DripTray','TrayGrid']:bpy.data.objects[tray].hide_render=True
 cam.location=target+Vector(offset);cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();scene.render.filepath=str(D/(name+'-after.png'));bpy.ops.render.render(write_still=True)
result={'sku':'WD523VCT','source_pipeline':'existing Fusion modification -> reopened STEP -> STEP-derived OBJ -> existing Blender -> GLB reimport','native_parts_modified':names,'blend_reopened':True,'glb_reimported':True,'texture_embedded':True,'glb_sha256':hashlib.sha256(G.read_bytes()).hexdigest(),'render_configuration':'tray removed to match official gallery; shipped asset retains removable tray','detail_dimensions_official':False,'colorimetry_verified':False,'physical_motion_verified':False};(D/'roundtrip.json').write_text(json.dumps(result,indent=2),'utf8')


