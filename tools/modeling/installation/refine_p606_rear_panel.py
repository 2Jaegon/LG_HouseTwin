"""Preserve v4 and separate four coplanar side-liner faces for r160 rendering."""
from pathlib import Path
import bpy,json,hashlib,math
from mathutils import Vector,Matrix
R=Path(__file__).resolve().parents[3];D=R/'docs/modeling/motion-self-collision-20261208/geometry-v4';M=R/'models/lg/refrigerators/P606GBB092.CKOR'
read=lambda p:json.loads(p.read_text('utf-8-sig'));sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
proof_path=D/'P606GBB092.CKOR-blend.json';old=read(proof_path);original_proof=read(D/'P606-before-render-fix.json');src=R/original_proof['source'];before_sha=sha(src);assert before_sha==original_proof['source_sha256']
attempt=D/'P606-render-attempt-v4r1.json';assert not attempt.exists();attempt.write_text(json.dumps(dict(old,status='superseded; rear-panel-only offset did not resolve side-wall artifact'),indent=2)+'\n',encoding='utf8',newline='\n')
bpy.ops.wm.open_mainfile(filepath=str(src));bpy.context.scene.frame_set(0);bpy.context.view_layer.update()
wall_offsets={'upper_left_wall':1,'upper_right_wall':-1,'freezer_case_side_420':-1,'freezer_case_side_-426':1}
for name,offset in wall_offsets.items():
 wall=bpy.data.objects[name];wall.location.x+=offset*.001;wall['graphics_depth_offset_x_mm']=offset;wall['offset_basis']='Display separation of liner face from coincident retained Body cavity face; not a measured physical dimension.'
bpy.context.scene['graphics_revision']='P606-inner-side-liner-depth-v4r2';bpy.context.view_layer.update()
target=M/'source/v4r2/P606GBB092-v4r2.blend';target.parent.mkdir(parents=True,exist_ok=True);assert not target.exists();bpy.context.preferences.filepaths.save_version=0;bpy.ops.wm.save_as_mainfile(filepath=str(target))
outputs=[]
def export(kind,animated=False):
 p=M/'web'/('P606GBB092-'+kind+'-v4r2.glb');assert not p.exists();bpy.ops.export_scene.gltf(filepath=str(p),export_format='GLB',export_extras=True,export_animations=animated,export_animation_mode='NLA_TRACKS',export_force_sampling=True,export_anim_slide_to_zero=True,export_apply=True,export_cameras=False,export_lights=False);outputs.append(dict(path=p.relative_to(M).as_posix(),sha256=sha(p),bytes=p.stat().st_size))
export('closed');mo=read(M/'metadata/parts-motion.json');rest={}
for id,h in mo['hinges'].items():
 o=bpy.data.objects[id];rest[id]=(o.location.copy(),o.rotation_euler.copy());v=h['reference_pose'];angle=h['max_deg'];yaw=h['sign']*math.radians(angle);delta=Vector(v['virtual_origin_offset_glb_mm'])*.001;p=Vector(h['closed_position_glb_m'])+delta-Matrix.Rotation(yaw,3,'Y')@delta;p.z+=v.get('forward_endpoint_mm',0)*.001;o.location=(p.x,-p.z,p.y);o.rotation_euler=(0,0,yaw)
bpy.context.view_layer.update();export('open')
for id,(p,a)in rest.items():bpy.data.objects[id].location=p;bpy.data.objects[id].rotation_euler=a
bpy.context.view_layer.update()
for o in bpy.data.objects:
 if o.animation_data:
  for track in o.animation_data.nla_tracks:track.mute=False
export('inspection',True);assert sha(src)==before_sha
proof=dict(original_proof,source=target.relative_to(R).as_posix(),source_sha256=sha(target),exports=outputs,closed_mesh_bounds_preserved=False,closed_nominal_envelope_preserved=True,all_mesh_vertices_and_materials_preserved=True,render_fix=dict(mesh_offsets_x_mm=wall_offsets,official_dimension=False,rear_metal_panel_position_restored=True,previous_source=original_proof['source'],previous_source_sha256=original_proof['source_sha256'],previous_exports=original_proof['exports'],superseded_attempt='P606-render-attempt-v4r1.json',reason='Actual r160 layer-isolation showed coincident Body cavity and side liner faces; display separation1mm, no door/drawer geometry or motion change.'))
proof_path.write_text(json.dumps(proof,indent=2)+'\n',encoding='utf8',newline='\n');print('P606_RENDER_SOURCE_SAVED',str(target),flush=True)
