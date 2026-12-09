"""Continue the three saved sources; edit junction meshes and retain all old versions."""
from pathlib import Path
import bpy,json,math,hashlib
from mathutils import Vector,Matrix,Quaternion
R=Path(__file__).resolve().parents[3];D=R/'docs/modeling/motion-self-collision-20261208/junction-v5-20261209'
read=lambda p:json.loads(p.read_text('utf-8-sig'));sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
plan=read(D/'revision-plan.json');candidate=read(D/'candidate-probe.json');assert candidate['all_preview_checks_passed']
def world_points(o):
 ev=o.evaluated_get(bpy.context.evaluated_depsgraph_get());return [ev.matrix_world@v.co for v in ev.data.vertices]
def bounds(o):
 vs=world_points(o);return [min(v[i]for v in vs)for i in range(3)]+[max(v[i]for v in vs)for i in range(3)]
def glb_bounds(o):
 pts=[Vector((v.x,v.z,-v.y))*1000 for v in world_points(o)];return [min(v[i]for v in pts)for i in range(3)]+[max(v[i]for v in pts)for i in range(3)]
def mix(x,a,b,c,d):return c+(x-a)/(b-a)*(d-c)
def save_json(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
for row in plan['models']:
 c=row['registry'];m=R/c['model_path'];src=R/row['source'];assert sha(src)==row['source_sha256'];mo=read(D/'before'/c['sku']/'parts-motion.json');bpy.ops.wm.open_mainfile(filepath=str(src))
 for o in bpy.data.objects:
  if o.animation_data:
   for t in o.animation_data.nla_tracks:t.mute=True
 bpy.context.scene.frame_set(0);bpy.context.view_layer.update();original_names=set(bpy.data.objects.keys());original_vertices={o.name:[tuple(v.co)for v in o.data.vertices]for o in bpy.data.objects if o.type=='MESH'};original_materials={o.name:[mat.name if mat else None for mat in o.data.materials]for o in bpy.data.objects if o.type=='MESH'};changes=[]
 for child,parent in row.get('reparent',{}).items():
  o=bpy.data.objects[child];world=o.matrix_world.copy();o.parent=bpy.data.objects[parent];o.matrix_parent_inverse=Matrix.Identity(4);o.matrix_world=world
 bpy.context.view_layer.update()
 for op in row['operations']:
  names=op.get('names',[])
  if op.get('root'):names=[o.name for o in [bpy.data.objects[op['root']],*bpy.data.objects[op['root']].children_recursive]if o.type=='MESH']
  all_pts=[p for n in names for p in world_points(bpy.data.objects[n])];group_y=[min(p.z for p in all_pts)*1000,max(p.z for p in all_pts)*1000]
  for name in names:
   o=bpy.data.objects[name];assert o.type=='MESH';before=glb_bounds(o);o.data=o.data.copy();inverse=o.matrix_world.inverted();fr=None;to=None
   if op['mode']=='clip_box_xy':
    fr=[before[0],before[3],before[1],before[4]];b=op['bounds_mm'];to=[max(fr[0],b[0]),min(fr[1],b[1]),max(fr[2],b[2]),min(fr[3],b[3])];assert to[0]<to[1]and to[2]<to[3]
   for vertex in o.data.vertices:
    w=o.matrix_world@vertex.co;p=Vector((w.x,w.z,-w.y))*1000
    if op['mode']=='clip_box_xy':p.x=mix(p.x,*fr[:2],*to[:2]);p.y=mix(p.y,*fr[2:],*to[2:])
    if op['mode']=='map_box_xy':p.x=mix(p.x,*op['from_mm'][:2],*op['to_mm'][:2]);p.y=mix(p.y,*op['from_mm'][2:],*op['to_mm'][2:])
    if op['mode']=='taper_x':
     a,b=op['rear_front_z_mm'];weight=max(0,min(1,(b-p.z)/(b-a)));p.x+=weight*(mix(p.x,*op['from_x_mm'],*op['to_x_mm'])-p.x)
    if op['mode']=='group_y_top':p.y=mix(p.y,*group_y,group_y[0],op['new_top_mm'])
    vertex.co=inverse@(Vector((p.x,-p.z,p.y))*.001)
   o.data.update();o['junction_revision']=plan['revision'];o['junction_geometry_status']='photo-guided visualization estimate; not measured factory dimensions';bpy.context.view_layer.update();changes.append(dict(name=name,mode=op['mode'],before_glb_bounds_mm=before,after_glb_bounds_mm=glb_bounds(o),modifiers=[v.type for v in o.modifiers]))
 changed={x['name']for x in changes};assert all([tuple(v.co)for v in bpy.data.objects[n].data.vertices]==vs for n,vs in original_vertices.items()if n not in changed);assert all([mat.name if mat else None for mat in bpy.data.objects[n].data.materials]==ms for n,ms in original_materials.items())
 for id,v in row.get('reference_pose_updates',{}).items():mo['hinges'][id]['reference_pose'].update(v)
 def pose(h,angle):
  v=h['reference_pose'];t=angle/h['max_deg'];yaw=h['sign']*math.radians(angle);delta=Vector(v['virtual_origin_offset_glb_mm'])*.001;p=Vector(h['closed_position_glb_m'])+delta-Matrix.Rotation(yaw,3,'Y')@delta;p.x-=h['sign']*v['inward_peak_mm']*.001*math.sin(math.pi*t);p.z+=(v['forward_peak_mm']*math.sin(math.pi*t)+v.get('forward_endpoint_mm',0)*t*t*(3-2*t))*.001;return Vector((p.x,-p.z,p.y)),Vector((0,0,yaw))
 def track(o,name):
  a=o.animation_data.action;a.name=name+'_v5_action'
  for layer in a.layers:
   for strip in layer.strips:
    for bag in strip.channelbags:
     for curve in bag.fcurves:
      for key in curve.keyframe_points:key.interpolation='LINEAR'
  t=o.animation_data.nla_tracks.new();t.name=name;t.strips.new(name,0,a);t.mute=True;o.animation_data.action=None
 for id,h in mo['hinges'].items():
  if not h.get('reference_pose'):continue
  o=bpy.data.objects[id];o.animation_data_clear();o.rotation_mode='XYZ'
  for i in range(61):
   p,a=pose(h,h['max_deg']*i/60);o.location=p;o.rotation_euler=a;o.keyframe_insert(data_path='location',frame=i);o.keyframe_insert(data_path='rotation_euler',frame=i)
  track(o,id+'_open')
 sample=next(x for x in candidate['models']if x['sku']==c['sku']);basis=Quaternion((1,0,0),math.pi/2)
 def coupled(s):
  o=bpy.data.objects[mo['mullion']['node']];p=s['position_glb_m'];q=s['quaternion_glb_xyzw'];o.location=(p[0],-p[2],p[1]);o.rotation_mode='QUATERNION';o.rotation_quaternion=basis@Quaternion((q[3],q[0],q[1],q[2]))@basis.conjugated()
 if sample['coupled_mullion_samples']:
  o=bpy.data.objects[mo['mullion']['node']];o.animation_data_clear()
  for s in sample['coupled_mullion_samples']:
   coupled(s);o.keyframe_insert(data_path='location',frame=s['frame']);o.keyframe_insert(data_path='rotation_quaternion',frame=s['frame'])
  track(o,'door_upper_left_open')
 def reset():
  for id,h in mo['hinges'].items():
   if h.get('reference_pose'):p,a=pose(h,0);bpy.data.objects[id].location=p;bpy.data.objects[id].rotation_euler=a
  if sample['coupled_mullion_samples']:coupled(sample['coupled_mullion_samples'][0])
  bpy.context.view_layer.update()
 reset();scene=bpy.context.scene;scene.frame_start=0;scene.frame_end=60;scene['junction_revision']=plan['revision'];scene['motion_revision']=plan['revision'];scene['factory_hinge_path_verified']=False;scene['physical_installation']='needs_verification';scene['NLA_editing_note']='Saved closed with tracks muted. Enable only the desired door track; coupled mullion shares left-door track name. Web interaction uses the delivered controller.'
 dst=m/'source/v5'/(c['model']+'-v5.blend');dst.parent.mkdir(parents=True,exist_ok=True);assert not dst.exists();bpy.context.preferences.filepaths.save_version=0;bpy.ops.wm.save_as_mainfile(filepath=str(dst));outputs=[]
 def export(kind,animated=False):
  p=m/'web'/(c['model']+'-'+kind+'-v5.glb');assert not p.exists();bpy.ops.export_scene.gltf(filepath=str(p),export_format='GLB',export_extras=True,export_animations=animated,export_animation_mode='NLA_TRACKS',export_force_sampling=True,export_anim_slide_to_zero=True,export_apply=True,export_cameras=False,export_lights=False);outputs.append(dict(path=p.relative_to(m).as_posix(),sha256=sha(p),bytes=p.stat().st_size))
 export('closed')
 for id,h in mo['hinges'].items():
  if h.get('reference_pose'):p,a=pose(h,h['max_deg']);bpy.data.objects[id].location=p;bpy.data.objects[id].rotation_euler=a
 if sample['open_mullion']:coupled(sample['open_mullion'])
 bpy.context.view_layer.update();export('open');reset()
 for o in bpy.data.objects:
  if o.animation_data:
   for t in o.animation_data.nla_tracks:t.mute=False
 export('inspection',True);assert set(bpy.data.objects.keys())==original_names;assert sha(src)==row['source_sha256']
 save_json(D/(c['sku']+'-blend.json'),dict(sku=c['sku'],actual_tool='Blender '+bpy.app.version_string,previous_source=row['source'],previous_source_sha256=row['source_sha256'],source=dst.relative_to(R).as_posix(),source_sha256=sha(dst),exports=outputs,changed_meshes=changes,reparent=row.get('reparent',{}),all_objects_preserved=True,unmodified_mesh_vertices_preserved=True,materials_preserved=True,official_angles_and_drawer_travel_unchanged=True,coupled_mullion_baked=True,physical_installation='needs_verification'));print('ACTUAL_V5_SOURCE_SAVED',c['sku'],len(changes),flush=True)
