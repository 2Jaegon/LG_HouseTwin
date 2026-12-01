"""Actual interactive GLB in ordinary ice/top and bottom-drawer pull states."""
from pathlib import Path
import bpy,json,hashlib,math
from mathutils import Vector
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/A202S.AKOR';asset=m/'web/A202S-interactive.glb';digest=hashlib.sha256(asset.read_bytes()).hexdigest();bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.gltf(filepath=str(asset))
for o in bpy.data.objects:
 if o.animation_data:
  o.animation_data.action=None
  for t in o.animation_data.nla_tracks:t.mute=True
door=bpy.data.objects['door_main'];door.rotation_mode='XYZ';door.rotation_euler=(0,0,math.radians(125));bpy.context.view_layer.update();assert abs(door.matrix_basis.to_euler('XYZ').z-math.radians(125))<1e-5
scene=bpy.context.scene;scene.render.engine='CYCLES';scene.cycles.samples=64;scene.cycles.use_denoising=False;scene.cycles.transmission_bounces=12;scene.cycles.transparent_max_bounces=12;scene.render.threads_mode='FIXED';scene.render.threads=4;scene.render.resolution_x=720;scene.render.resolution_y=720;scene.render.resolution_percentage=100;scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGBA';scene.render.film_transparent=True;scene.world=bpy.data.worlds.new('QA neutral world');scene.world.use_nodes=True;scene.world.node_tree.nodes['Background'].inputs[0].default_value=(1,1,1,1);scene.world.node_tree.nodes['Background'].inputs[1].default_value=.8;scene.view_settings.view_transform='AgX';scene.view_settings.exposure=.5
scene.cycles.samples=64;scene.cycles.use_denoising=False;scene.render.threads=4
for loc,power,size in [((-2,-3,3),380,3),((3,-2,2),300,3),((0,1,3),220,2)]:
 bpy.ops.object.light_add(type='AREA',location=loc);o=bpy.context.object;o.data.energy=power;o.data.shape='DISK';o.data.size=size;o.rotation_euler=(Vector((0,-.2,.7))-o.location).to_track_quat('-Z','Y').to_euler()
bpy.ops.object.camera_add();cam=bpy.context.object;cam.data.type='PERSP';cam.data.lens=58;scene.camera=cam
poses=[('ice-detail','drawer_ice',.220,(-1.1,-2.0,2.3),(0,-.2,1.2)),('bottom-detail','drawer_freezer_6',.245,(-.9,-1.8,1.0),(0,-.2,.28))]
for name,id,travel,loc,target in poses:
 for n in ['drawer_ice',*[f'drawer_freezer_{i}' for i in range(1,7)]]:bpy.data.objects[n].location=(0,0,0)
 bpy.data.objects[id].location.y=-travel;cam.location=loc;cam.rotation_euler=(Vector(target)-cam.location).to_track_quat('-Z','Y').to_euler();bpy.context.view_layer.update();scene.render.filepath=str(m/'qa'/f'{name}.png');bpy.ops.render.render(write_still=True)
assert hashlib.sha256(asset.read_bytes()).hexdigest()==digest
(m/'qa/drawer-detail-render-config.json').write_text(json.dumps({'source_glb':'web/A202S-interactive.glb','source_sha256':digest,'door_deg':125,'poses':[{'image':p[0]+'.png','drawer':p[1],'travel_m':p[2],'camera':p[3],'target':p[4]} for p in poses],'source_file_unchanged_during_render':True,'geometry_changes':False},indent=2)+'\n','utf8');print('A202_ACTUAL_GLB_DETAILS_RENDERED')
