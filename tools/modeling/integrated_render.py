"""Review actual exported GLBs; these Cycles images do not substitute for browser QA."""
from pathlib import Path
import bpy,sys,json,hashlib
from mathutils import Vector
R=Path(__file__).resolve().parents[2];sys.path.insert(0,str(R/'tools/modeling'));from integrated_parts import MODELS,write
for c in MODELS:
 m=R/'models/lg'/c['category']/c['model'];images=[]
 for pose in ['closed','open']:
  source=m/'web'/(c['model']+'-'+pose+'.glb');bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.gltf(filepath=str(source))
  for o in bpy.data.objects:
   if o.animation_data:o.animation_data_clear()
  scene=bpy.context.scene;scene.render.engine='CYCLES';scene.cycles.samples=8;scene.cycles.use_denoising=True;scene.render.threads_mode='FIXED';scene.render.threads=3;scene.render.resolution_x=580;scene.render.resolution_y=760;scene.render.resolution_percentage=100;scene.view_settings.view_transform='AgX';scene.view_settings.exposure=-.35
  world=bpy.data.worlds.new('Neutral official-reference review');world.use_nodes=True;world.node_tree.nodes['Background'].inputs[0].default_value=(.92,.94,.95,1);world.node_tree.nodes['Background'].inputs[1].default_value=.4;scene.world=world
  target=Vector((0,-.08,.90))
  for loc,power,size in [((-3,-4,4),650,4),((3,-2,3),400,3),((0,2,4),350,3)]:
   bpy.ops.object.light_add(type='AREA',location=loc);light=bpy.context.object;light.data.energy=power;light.data.shape='DISK';light.data.size=size;light.rotation_euler=(target-light.location).to_track_quat('-Z','Y').to_euler()
  bpy.ops.object.camera_add(location=(1.3 if c['side']=='left'else-1.3,-4,1.2));cam=bpy.context.object;cam.data.type='ORTHO';cam.data.ortho_scale=2.15;cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();scene.camera=cam
  p=m/'qa'/('GLB-'+pose+'.png');scene.render.filepath=str(p);bpy.ops.render.render(write_still=True);images.append(dict(path=p.relative_to(m).as_posix(),actual_source_glb=source.relative_to(m).as_posix(),source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),sha256=hashlib.sha256(p.read_bytes()).hexdigest(),renderer='Blender Cycles CPU; not r160 browser'))
 write(m/'qa/render-review.json',dict(model=c['model'],images=images,actual_fresh_GLB_import=True,physical_accuracy_percent=None,actual_browser_QA=False));print('INTEGRATED_GLB_RENDERED',c['model'],flush=True)
