"""Render actual final GLBs at the poses evaluated by Three.js r160."""
from pathlib import Path
import bpy,json,hashlib,sys
from mathutils import Vector,Quaternion
R=Path(__file__).resolve().parents[3]
read=lambda p:json.loads(p.read_text('utf8'))
for item in read(R/'docs/modeling/kimchi-20261203/selection.json')['models']:
 if '--' in sys.argv and item['sku'] not in sys.argv[sys.argv.index('--')+1:]:continue
 m=R/'models/lg/kimchi-refrigerators'/item['sku'];q=read(m/'qa/render-poses.json');asset=m/q['source_glb'];assert hashlib.sha256(asset.read_bytes()).hexdigest()==q['source_sha256'];images=[];H=item['whd_mm'][1]/1000;chest='뚜껑' in item['product_type']
 previous=read(m/'qa/render-review.json') if (m/'qa/render-review.json').exists() else {}
 if (not chest or previous.get('full_lid_framing')) and previous.get('source_sha256')==q['source_sha256'] and len(previous.get('images',[]))==5 and all((m/x['path']).exists() and hashlib.sha256((m/x['path']).read_bytes()).hexdigest()==x['sha256'] for x in previous['images']):continue
 for pose in q['poses']:
  bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.gltf(filepath=str(asset));scene=bpy.context.scene
  for o in bpy.data.objects:
   if o.animation_data:o.animation_data_clear()
  for name,t in pose['transforms'].items():
   o=bpy.data.objects.get(name);x,y,z=t['position'];qx,qy,qz,qw=t['quaternion'];o.location=(x,-z,y);o.rotation_mode='QUATERNION';o.rotation_quaternion=Quaternion((qw,qx,-qz,qy))
  bpy.context.view_layer.update();error=0
  for name,(lo,hi) in pose['actual_vertex_world_bounds_glb_m'].items():
   o=bpy.data.objects[name];vs=[o.matrix_world@v.co for v in o.data.vertices];actual=[min(v[i] for v in vs) for i in range(3)]+[max(v[i] for v in vs) for i in range(3)];expected=[lo[0],-hi[2],lo[1],hi[0],-lo[2],hi[1]];error=max(error,max(abs(a-b) for a,b in zip(actual,expected))*1000)
  assert error<.1,(item['sku'],pose['state'],error)
  for o in bpy.data.objects:
   if o.type=='MESH' and o.get('accessory') and not chest:o.hide_render=True
  scene.render.engine='CYCLES';scene.cycles.samples=12;scene.cycles.use_denoising=True;scene.render.threads_mode='FIXED';scene.render.threads=2;scene.render.resolution_x=480;scene.render.resolution_y=560;scene.render.resolution_percentage=100;scene.world=bpy.data.worlds.new('Neutral review');scene.world.use_nodes=True;scene.world.node_tree.nodes['Background'].inputs[0].default_value=(1,1,1,1);scene.world.node_tree.nodes['Background'].inputs[1].default_value=.6;scene.view_settings.view_transform='AgX';scene.view_settings.look='AgX - Medium High Contrast';scene.view_settings.exposure=-.25
  for loc,power,size in [((-3,-4,4),600,4),((3,-3,3),350,3),((0,1,4),450,3),((0,-2,1),90,2)]:
   bpy.ops.object.light_add(type='AREA',location=loc);o=bpy.context.object;o.data.energy=power;o.data.shape='DISK';o.data.size=size;o.rotation_euler=(Vector((0,0,H*.5))-o.location).to_track_quat('-Z','Y').to_euler()
  bpy.ops.object.camera_add();cam=bpy.context.object;scene.camera=cam;cam.data.type='ORTHO';state=pose['state'];scale=max(1.6,H*1.22)
  views=[('front',(0,-4,H*.53),scale),('side',(4,0,H*.53),scale),('threequarter',(-2,-3,H*1.25),scale*1.1)] if state=='closed' else [('front',(0,-5,H*(1.6 if chest else .6)),scale*1.25),('threequarter',(-2.5,-3.5,H*(2 if chest else 1.25)),scale*1.4)]
  if chest and state=='closed' and previous.get('source_sha256')==q['source_sha256']:
   old=[x for x in previous.get('images',[]) if x['pose']=='closed']
   if len(old)==3 and all(hashlib.sha256((m/x['path']).read_bytes()).hexdigest()==x['sha256'] for x in old):images.extend(old);continue
  for view,pos,zoom in views:
   cam.location=pos;cam.data.ortho_scale=zoom;cam.rotation_euler=(Vector((0,-.1,H*(.8 if chest and state=='open' else .5)))-cam.location).to_track_quat('-Z','Y').to_euler();p=m/'qa'/f'{state}-{view}.png';scene.render.filepath=str(p);bpy.ops.render.render(write_still=True);images.append(dict(path=p.relative_to(m).as_posix(),sha256=hashlib.sha256(p.read_bytes()).hexdigest(),source_glb_sha256=q['source_sha256'],pose=state,Three_to_Blender_vertex_bounds_max_error_mm=error))
  print('ACTUAL_GLB_RENDERED',item['sku'],state,error,flush=True)
 (m/'qa/render-review.json').write_text(json.dumps(dict(sku=item['sku'],source_glb=q['source_glb'],source_sha256=q['source_sha256'],actual_fresh_GLB_import=True,original_controller_pose_replayed=True,full_lid_framing=chest,images=images),indent=2)+'\n','utf8')
