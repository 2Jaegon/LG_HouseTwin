"""Continue own v3 BLEND; bake the reviewed display reconstruction into v4 source and GLB."""
from pathlib import Path
import bpy,sys,json,math,hashlib,os
from mathutils import Vector,Matrix
R=Path(__file__).resolve().parents[3];folder=os.environ.get('MOTION_PLAN_DIR','geometry-v3');assert folder in ['geometry-v3','geometry-v4'];D=R/'docs/modeling/motion-self-collision-20261208'/folder;read=lambda p:json.loads(p.read_text('utf-8-sig'));sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
requested=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [];plan=read(D/'revision-plan.json')
for row in plan['models']:
 if requested and row['sku'] not in requested:continue
 m=R/row['model_path'];src=R/row['previous_source'];assert sha(src)==row['previous_source_sha256'];mo=read(D/'before'/row['sku']/'parts-motion.json');bpy.ops.wm.open_mainfile(filepath=str(src))
 for id,rev in row['hinges'].items():
  h=mo['hinges'][id];h['max_deg']=rev.get('limits',{}).get('software_max_deg',h['max_deg']);h.setdefault('closed_position_glb_m',h.get('motion_path',{}).get('closed_position_glb_m'))
 for o in bpy.data.objects:
  if o.animation_data:
   for track in o.animation_data.nla_tracks:track.mute=True
 bpy.context.scene.frame_set(0);bpy.context.view_layer.update()
 def boxes():
  out={}
  for o in bpy.data.objects:
   if o.type!='MESH':continue
   vs=[o.matrix_world@v.co for v in o.data.vertices];out[o.name]=[min(v[i] for v in vs) for i in range(3)]+[max(v[i] for v in vs) for i in range(3)]
  return out
 before=boxes();vertices={o.name:[tuple(v.co) for v in o.data.vertices] for o in bpy.data.objects if o.type=='MESH'};materials=len(bpy.data.materials);rest={id:(bpy.data.objects[id].location.copy(),bpy.data.objects[id].rotation_euler.copy()) for id in mo['hinges']};node_count=len(bpy.data.objects)
 def pose(id,angle):
  h=mo['hinges'][id];v=row['hinges'].get(id)
  if not v:return rest[id]
  t=angle/h['max_deg'];yaw=h['sign']*math.radians(angle);base=Vector(h['closed_position_glb_m']);delta=Vector(v['virtual_origin_offset_glb_mm'])*.001
  p=base+delta-Matrix.Rotation(yaw,3,'Y')@delta;p.x-=h['sign']*v.get('inward_peak_mm',v.get('retained_inward_peak_mm',0))*.001*math.sin(math.pi*t);p.z+=(v.get('forward_peak_mm',v.get('retained_forward_peak_mm',0))*math.sin(math.pi*t)+v.get('forward_endpoint_mm',0)*t*t*(3-2*t))*.001
  return Vector((p.x,-p.z,p.y)),Vector((0,0,yaw))
 def reset():
  for id,(p,a) in rest.items():bpy.data.objects[id].location=p;bpy.data.objects[id].rotation_euler=a
  bpy.context.view_layer.update()
 for id in row['hinges']:
  o=bpy.data.objects[id];o.animation_data_clear()
  for i in range(61):
   p,a=pose(id,mo['hinges'][id]['max_deg']*i/60);o.location=p;o.rotation_euler=a;o.keyframe_insert(data_path='location',frame=i);o.keyframe_insert(data_path='rotation_euler',frame=i)
  action=o.animation_data.action;action.name=id+'_photo_v4'
  for layer in action.layers:
   for strip in layer.strips:
    for bag in strip.channelbags:
     for curve in bag.fcurves:
      for key in curve.keyframe_points:key.interpolation='LINEAR'
  track=o.animation_data.nla_tracks.new();track.name=id+'_open';track.strips.new(id+'_open',0,action);track.mute=True;o.animation_data.action=None
 reset();bpy.context.scene.frame_set(0);bpy.context.view_layer.update();after=boxes();assert all(max(abs(a-b) for a,b in zip(before[n],after[n]))<1e-7 for n in before)
 assert all([tuple(v.co) for v in bpy.data.objects[n].data.vertices]==vs for n,vs in vertices.items());assert len(bpy.data.materials)==materials
 scene=bpy.context.scene;scene.frame_start=0;scene.frame_end=60;scene['motion_revision']=plan['revision'];scene['factory_hinge_path_verified']=False;scene['physical_installation']='needs_verification';scene['source_motion_plan']=str((D/'revision-plan.json').relative_to(R)).replace('\\','/')
 dst=m/'source/v4'/(row['model']+'-v4.blend');dst.parent.mkdir(parents=True,exist_ok=True);assert not dst.exists(),'Preserve earlier revisions';bpy.context.preferences.filepaths.save_version=0;bpy.ops.wm.save_as_mainfile(filepath=str(dst))
 outputs=[]
 def export(kind,animated=False):
  f=m/'web'/(row['model']+'-'+kind+'-v4.glb');assert not f.exists();bpy.ops.export_scene.gltf(filepath=str(f),export_format='GLB',export_extras=True,export_animations=animated,export_animation_mode='NLA_TRACKS',export_force_sampling=True,export_anim_slide_to_zero=True,export_apply=True,export_cameras=False,export_lights=False);outputs.append(dict(path=f.relative_to(m).as_posix(),sha256=sha(f),bytes=f.stat().st_size))
 export('closed')
 for id in row['hinges']:
  p,a=pose(id,mo['hinges'][id]['max_deg']);bpy.data.objects[id].location=p;bpy.data.objects[id].rotation_euler=a
 bpy.context.view_layer.update();export('open');reset()
 for o in bpy.data.objects:
  if o.animation_data:
   for track in o.animation_data.nla_tracks:track.mute=False
 export('inspection',True)
 assert sha(src)==row['previous_source_sha256'];q=dict(sku=row['sku'],actual_tool='Blender '+bpy.app.version_string,source=dst.relative_to(R).as_posix(),source_sha256=sha(dst),source_v3_preserved=True,closed_mesh_bounds_preserved=True,all_mesh_vertices_and_materials_preserved=True,door_location_rotation_actions_rebaked=True,drawer_geometry_and_travel_preserved=True,official_angle_limits_preserved=True,temporary_preview_caps_changed=any(v.get('limits',{}).get('software_max_deg')!=v.get('limits',{}).get('previous_software_max_deg') for v in row['hinges'].values()),mesh_count=len(before),original_node_count=node_count,exports=outputs,physical_kinematics='needs_verification',verification_complete=False)
 (D/(row['sku']+'-blend.json')).write_text(json.dumps(q,ensure_ascii=False,indent=2)+'\n','utf8');print('ACTUAL_MOTION_SOURCE_SAVED',row['sku'],len(before),flush=True)
