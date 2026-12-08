"""Reuse photo-matched WD523 geometry; preserve VHT originals and separate finish."""
import bpy,json,hashlib,shutil
from pathlib import Path
from mathutils import Vector
R=Path(__file__).resolve().parents[2];M=R/'models/lg/water-purifiers';F=M/'WD523VHT';S=F/'source';D=R/'docs/water/WD523VHT-review'
backup=S/'before-photo-family';backup.mkdir(exist_ok=False)
for p in [*S.glob('WD523VHT.*'),F/'web/WD523VHT.glb']:
 if p.is_file():shutil.copy2(p,backup/p.name)
bpy.ops.wm.open_mainfile(filepath=str(M/'WD523VCT/source/WD523VCT.blend'))
def linear(v):return v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4
finish=bpy.data.materials['SKU_WD523VCT'];finish.name='SKU_WD523VHT';rgb=tuple(linear(v/255) for v in [240,239,236]);finish.diffuse_color=(*rgb,1);finish.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(*rgb,1)
image=bpy.data.images.load(str(D/'official-1.png'));image.pack()
mat=bpy.data.materials['WD523_Official_Control_Print'];mat.name='WD523VHT_Official_Control_Print'
for node in mat.node_tree.nodes:
 if node.type=='TEX_IMAGE':node.image=image
for o in bpy.context.scene.objects:
 if o.type=='MESH':o['geometry_source_sku']='WD523VCT';o['sku']='WD523VHT';o['detail_verified']=False
bpy.ops.wm.save_as_mainfile(filepath=str(S/'WD523VHT.blend'))
G=F/'web/WD523VHT.glb';bpy.ops.export_scene.gltf(filepath=str(G),export_format='GLB',export_yup=True,export_extras=True,export_apply=True)
bpy.ops.wm.open_mainfile(filepath=str(S/'WD523VHT.blend'));assert bpy.data.objects['ControlPanel'].parent.name=='DesktopOutletPivot'
source={o.name:len(o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.polygons) for o in bpy.context.scene.objects if o.type=='MESH'}
bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.gltf(filepath=str(G));assert bpy.data.objects['ControlPanel'].parent.name=='DesktopOutletPivot'
assert any(n.type=='TEX_IMAGE' and n.image for m in bpy.data.materials if m.use_nodes for n in m.node_tree.nodes)
scene=bpy.context.scene;scene.render.engine='CYCLES';scene.cycles.samples=16;scene.render.resolution_x=700;scene.render.resolution_y=700;scene.render.resolution_percentage=100;scene.world=bpy.data.worlds.new('ReviewWorld');scene.world.use_nodes=True;scene.world.node_tree.nodes['Background'].inputs[0].default_value=(1,1,1,1);scene.world.node_tree.nodes['Background'].inputs[1].default_value=.8;scene.view_settings.view_transform='Standard';scene.view_settings.exposure=-.6
bpy.ops.object.light_add(type='AREA',location=(-2,-3,4));bpy.context.object.data.energy=350;bpy.context.object.data.size=4;bpy.ops.object.camera_add();cam=bpy.context.object;scene.camera=cam;cam.data.type='ORTHO';cam.data.ortho_scale=.55;target=Vector((0,0,.209))
for name,offset in [('front',(0,-3,.4)),('side',(3,0,.05)),('threequarter',(-1.4,-3,.9))]:
 for tray in ['DripTray','TrayGrid']:bpy.data.objects[tray].hide_render=True
 cam.location=target+Vector(offset);cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();scene.render.filepath=str(D/(name+'-after.png'));bpy.ops.render.render(write_still=True)
(D/'roundtrip.json').write_text(json.dumps(dict(sku='WD523VHT',blend_reopened=True,glb_reimported=True,texture_embedded=True,glb_sha256=hashlib.sha256(G.read_bytes()).hexdigest(),shared_cad='WD523VCT/source',body_whd_mm=[168,398,400],render_state='tray hidden to match official photo; shipped tray retained',appearance_pass=False,physical_installation_verified=False),indent=2),'utf8')
