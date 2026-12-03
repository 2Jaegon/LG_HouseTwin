"""Close-up QA from freshly imported final GLBs, never from source photo planes."""
from pathlib import Path
import bpy,sys,json,hashlib
from mathutils import Vector,Quaternion
R=Path(__file__).resolve().parents[3];read=lambda p:json.loads(p.read_text('utf8'));sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
for c in read(R/'docs/modeling/kimchi-20261203/selection.json')['models']:
 m=R/'models/lg/kimchi-refrigerators'/c['sku'];meta=read(m/'metadata/details-v2.json');poses=read(m/'qa/render-poses.json');asset=m/poses['source_glb'];h=sha(asset);assert h==poses['source_sha256'];proof=m/'qa/details-closeups.json'
 if proof.exists() and read(proof)['asset_sha256']==h:continue
 bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.gltf(filepath=str(asset));scene=bpy.context.scene
 for o in bpy.data.objects:
  if o.animation_data:o.animation_data_clear()
 for name,t in next(p for p in poses['poses'] if p['state']=='open')['transforms'].items():
  o=bpy.data.objects[name];x,y,z=t['position'];qx,qy,qz,qw=t['quaternion'];o.location=(x,-z,y);o.rotation_mode='QUATERNION';o.rotation_quaternion=Quaternion((qw,qx,-qz,qy))
 bpy.context.view_layer.update();scene.render.engine='CYCLES';scene.cycles.samples=12;scene.cycles.use_denoising=True;scene.render.threads_mode='FIXED';scene.render.threads=2;scene.render.resolution_x=520;scene.render.resolution_y=360;scene.render.resolution_percentage=100;scene.world=bpy.data.worlds.new('Details neutral');scene.world.use_nodes=True;scene.world.node_tree.nodes['Background'].inputs[1].default_value=.65;scene.view_settings.view_transform='AgX'
 bpy.ops.object.camera_add();cam=bpy.context.object;cam.data.type='ORTHO';scene.camera=cam;images=[];views=[]
 for q in meta['prints']:
  if q['id'] not in ['print_fresh_filter','print_airflow','print_controls','print_lid_filter_0']:continue
  o=bpy.data.objects[q['id']];vs=[o.matrix_world@v.co for v in o.data.vertices];center=sum(vs,Vector())/len(vs);normal=(o.matrix_world.to_3x3()@o.data.polygons[0].normal).normalized();width=max((vs[1]-vs[0]).length,(vs[2]-vs[1]).length);views.append((q['id'],center,center+normal*.3,width*1.8))
 if meta['small_count']:
  ps=[o for o in bpy.data.objects if o.type=='MESH' and o.get('container_type')=='small'];vs=[o.matrix_world@v.co for o in ps for v in o.data.vertices];lo=Vector([min(v[i] for v in vs) for i in range(3)]);hi=Vector([max(v[i] for v in vs) for i in range(3)]);center=(lo+hi)/2;pos=center+Vector((.15,-.8,.9)) if '뚜껑' in c['product_type'] else center+Vector((0,-1.1,.22));views.append(('small-container-layout',center,pos,max(hi.x-lo.x,hi.z-lo.z)*1.6))
 for id,target,pos,zoom in views:
  cam.location=pos;cam.data.ortho_scale=zoom;cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();bpy.ops.object.light_add(type='AREA',location=pos);light=bpy.context.object;light.data.energy=8;light.data.size=.5;light.rotation_euler=cam.rotation_euler;file=m/'qa'/('details-v2-'+id+'.png');scene.render.filepath=str(file);bpy.ops.render.render(write_still=True);images.append(dict(path=file.relative_to(m).as_posix(),sha256=sha(file),view=id));bpy.data.objects.remove(light,do_unlink=True)
 proof.write_text(json.dumps(dict(sku=c['sku'],asset_sha256=h,actual_fresh_GLB_import=True,pose='same actual r160 open transforms',images=images),ensure_ascii=False,indent=2)+'\n','utf8');print('DETAIL_CLOSEUPS',c['sku'],len(images),flush=True)
