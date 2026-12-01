"""Render only the actual exported A202 GLBs; no source-scene substitute."""
from pathlib import Path
import bpy,sys,math,json,hashlib
from mathutils import Vector
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/A202S.AKOR';args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else ['closed'];kind=args[0];asset=m/'web'/f'A202S-{kind}.glb';digest=hashlib.sha256(asset.read_bytes()).hexdigest();bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.gltf(filepath=str(asset));scene=bpy.context.scene
scene.render.engine='CYCLES';scene.cycles.samples=64;scene.cycles.use_denoising=False;scene.cycles.transmission_bounces=12;scene.cycles.transparent_max_bounces=12;scene.render.threads_mode='FIXED';scene.render.threads=4;scene.render.resolution_x=720;scene.render.resolution_y=720;scene.render.resolution_percentage=100;scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGBA';scene.render.film_transparent=False
scene.world=bpy.data.worlds.new('QA neutral world');scene.world.use_nodes=True;scene.world.node_tree.nodes['Background'].inputs[0].default_value=(1,1,1,1);scene.world.node_tree.nodes['Background'].inputs[1].default_value=.8;scene.view_settings.view_transform='AgX';scene.view_settings.look='AgX - Medium High Contrast';scene.view_settings.exposure=.5
for name,loc,power,size in [('Key',(-3,-4,3.5),380,3.5),('Fill',(3,-2,2.5),300,3),('Top',(0,1,3),220,2)]:
 bpy.ops.object.light_add(type='AREA',location=loc);o=bpy.context.object;o.name=name;o.data.energy=power;o.data.shape='DISK';o.data.size=size;o.rotation_euler=(Vector((0,0,.7))-o.location).to_track_quat('-Z','Y').to_euler()
bpy.ops.mesh.primitive_plane_add(size=7,location=(0,-6,1),rotation=(math.pi/2,0,0));card=bpy.context.object;mat=bpy.data.materials.new('QA matte reflection card');mat.use_nodes=True;n=mat.node_tree.nodes.get('Principled BSDF');n.inputs['Base Color'].default_value=(.002,.002,.002,1);n.inputs['Roughness'].default_value=1;card.data.materials.append(mat)
bpy.ops.object.camera_add();cam=bpy.context.object;scene.camera=cam;views=[('front',(0,-3.9,.82)),('threequarter',(-2.2,-3.4,1.9))]
if kind=='closed':views.append(('side',(3,0,.72)))
if '--front-only' in args:views=views[:1]
for name,loc in views:
 cam.data.type='PERSP' if name=='front' else 'ORTHO';cam.data.lens=74;cam.data.ortho_scale=1.95 if kind=='closed' else 2.1
 if name=='front' and kind=='open':loc=(.2,-4.1,.88)
 if name=='front' and kind=='drawers-open':loc=(.2,-4.0,2.0);cam.data.lens=68
 target=(0,-.05,.7) if kind=='closed' else (.2,-.05,.7)
 cam.location=loc;cam.rotation_euler=(Vector(target)-cam.location).to_track_quat('-Z','Y').to_euler();scene.render.filepath=str(m/'qa'/f'{kind}-{name}.png');bpy.ops.render.render(write_still=True)
assert hashlib.sha256(asset.read_bytes()).hexdigest()==digest,'Source changed while rendering; discard run'
(m/'qa'/f'{kind}-render-config.json').write_text(json.dumps({'source_glb':'web/'+asset.name,'source_sha256':digest,'views':[name for name,_ in views],'lighting':'neutral white world,3 area lights, comparison-only black reflection card','samples':64,'denoising':False,'resolution':[720,720],'baked_product_lighting':False,'source_file_unchanged_during_render':True},indent=2)+'\n','utf8');print('A202_ACTUAL_GLB_RENDERED',kind,flush=True)
