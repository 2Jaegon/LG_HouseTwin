"""Inspect the actual interactive GLB in two runtime-compatible drawer poses."""
from pathlib import Path
import bpy,json,math,hashlib
from mathutils import Vector
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/P606GBB092.CKOR';asset=m/'web/P606GBB092-interactive.glb';source_digest=hashlib.sha256(asset.read_bytes()).hexdigest();bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.gltf(filepath=str(asset))
for o in bpy.data.objects:
 if o.animation_data:
  o.animation_data.action=None
  for t in o.animation_data.nla_tracks:t.mute=True
scene=bpy.context.scene;scene.render.engine='CYCLES';scene.cycles.samples=48;scene.cycles.use_denoising=True;scene.render.resolution_x=900;scene.render.resolution_y=900;scene.render.resolution_percentage=100;scene.render.image_settings.file_format='PNG';scene.render.film_transparent=True;scene.render.image_settings.color_mode='RGBA';scene.world=bpy.data.worlds.new('QA neutral world');scene.world.use_nodes=True;scene.world.node_tree.nodes['Background'].inputs[0].default_value=(1,1,1,1);scene.world.node_tree.nodes['Background'].inputs[1].default_value=.8;scene.view_settings.view_transform='AgX';scene.view_settings.exposure=.5
for loc,power,size in [((-2,-3,4),450,4),((3,-2,3),320,3),((0,1,4),250,2)]:
 bpy.ops.object.light_add(type='AREA',location=loc);o=bpy.context.object;o.data.energy=power;o.data.shape='DISK';o.data.size=size;o.rotation_euler=(Vector((0,-.15,.65))-o.location).to_track_quat('-Z','Y').to_euler()
bpy.ops.object.camera_add(location=(0,-2.8,2.6));cam=bpy.context.object;cam.data.type='PERSP';cam.data.lens=63;cam.rotation_euler=(Vector((0,-.24,.7))-cam.location).to_track_quat('-Z','Y').to_euler();scene.camera=cam
for name,mid,lower in [('convertible-detail',1,0),('freezer-detail',0,1)]:
 bpy.data.objects['drawer_convertible'].location=(0,-.360*mid,0);bpy.data.objects['drawer_freezer'].location=(0,-.398*lower,0);bpy.data.objects['tray_freezer_upper'].location=(0,.208*lower,0);bpy.context.view_layer.update();scene.render.filepath=str(m/'qa'/f'{name}.png');bpy.ops.render.render(write_still=True)
assert hashlib.sha256(asset.read_bytes()).hexdigest()==source_digest,'Asset changed during render; discard run'
(m/'qa/drawer-detail-render-config.json').write_text(json.dumps({'source_glb':'web/P606GBB092-interactive.glb','source_sha256':source_digest,'poses':{'convertible-detail':{'convertible_fraction':1,'freezer_fraction':0},'freezer-detail':{'convertible_fraction':0,'freezer_fraction':1,'tray_parent_compensation_mm':208}},'camera_blender_m':list(cam.location),'purpose':'Actual GLB drawer-only poses, not changed mesh geometry; source camera/lighting are comparison-only'},indent=2)+'\n','utf8');print('P606_ACTUAL_DRAWER_DETAILS_RENDERED')
