"""Render newly imported actual GLB bytes, never the intended BLEND source scene."""
from pathlib import Path
import bpy,sys,json,hashlib,math
from mathutils import Vector
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/B053S14.AKOR';kind=sys.argv[sys.argv.index('--')+1] if '--' in sys.argv else 'closed';asset=m/'web'/f'B053S14-{kind if kind in ["closed","open"] else "interactive"}.glb';digest=hashlib.sha256(asset.read_bytes()).hexdigest();bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.gltf(filepath=str(asset));scene=bpy.context.scene
scene.render.engine='CYCLES';scene.cycles.samples=64;scene.cycles.use_denoising=True;scene.cycles.denoiser='OPENIMAGEDENOISE';scene.cycles.transparent_max_bounces=12;scene.render.threads_mode='FIXED';scene.render.threads=2;scene.render.resolution_x=640;scene.render.resolution_y=640;scene.render.resolution_percentage=100;scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGBA';scene.world=bpy.data.worlds.new('QA white world');scene.world.use_nodes=True;scene.world.node_tree.nodes['Background'].inputs[0].default_value=(1,1,1,1);scene.world.node_tree.nodes['Background'].inputs[1].default_value=.8;scene.view_settings.view_transform='AgX';scene.view_settings.look='AgX - Medium High Contrast';scene.view_settings.exposure=0
for name,loc,power,size in [('Key',(-2,-3,3),300,3),('Fill',(2,-2,2),200,2.5),('Top',(0,1,2),180,2),('Front',(0,-1.8,.35),40,1.2)]:
 bpy.ops.object.light_add(type='AREA',location=loc);o=bpy.context.object;o.name=name;o.data.energy=power;o.data.shape='DISK';o.data.size=size;o.rotation_euler=(Vector((0,0,.25))-o.location).to_track_quat('-Z','Y').to_euler()
bpy.ops.mesh.primitive_plane_add(size=6,location=(0,-5,1),rotation=(math.pi/2,0,0));mat=bpy.data.materials.new('QA reflection card');mat.use_nodes=True;mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(.002,.002,.002,1);bpy.context.object.data.materials.append(mat)
bpy.ops.object.camera_add();cam=bpy.context.object;scene.camera=cam;cam.data.type='ORTHO';target=(0,0,.25)
if kind=='closed':views=[('closed-front',(0,-2,.28),.72,target),('closed-threequarter',(-1.1,-1.6,.85),.81,target),('closed-side',(2,0,.28),.72,target)]
elif kind=='open':views=[('open-front',(.15,-2,.3),.98,(.15,-.02,.25)),('open-threequarter',(-1.2,-1.9,1),1.20,(.18,-.05,.25))]
else:
 door=bpy.data.objects['door_main'];door.rotation_mode='XYZ';door.rotation_euler=(0,0,math.radians(150));bpy.context.view_layer.update();assert abs(door.matrix_basis.to_euler('XYZ').z-math.radians(150))<1e-5
 views=[('cooling-detail',(-.12,-.9,.72),.61,(-.02,-.04,.38)),('basket-detail',(.75,-1,.63),.65,(.40,-.22,.28))]
if '--front-only' in sys.argv:views=views[:1]
for name,loc,scale,look in views:
 cam.location=loc;cam.data.ortho_scale=scale;cam.rotation_euler=(Vector(look)-cam.location).to_track_quat('-Z','Y').to_euler();scene.render.filepath=str(m/'qa'/f'{name}.png');bpy.ops.render.render(write_still=True)
assert hashlib.sha256(asset.read_bytes()).hexdigest()==digest
(m/'qa'/f'{kind}-render-config.json').write_text(json.dumps(dict(source_glb=asset.relative_to(m).as_posix(),source_sha256=digest,source_file_unchanged_during_render=True,views=[v[0] for v in views],exposure=0,frontal_light_watts=40,samples=64,denoising=True,denoiser='OPENIMAGEDENOISE',resolution=[640,640],baked_product_lighting=False,lighting='Neutral white world/four area lights/comparison-only dark reflection card'),indent=2)+'\n','utf8');print('B053_ACTUAL_GLB_RENDERED',kind,flush=True)
