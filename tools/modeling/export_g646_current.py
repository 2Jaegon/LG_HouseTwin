"""Export the current editable interior, retaining existing source and animation.
--repair-parenting repairs the initial reconstruction checkpoint's stale Blender
parent transforms, using explicit closed matrices from the shared source spec.
"""
from pathlib import Path
import bpy,sys,math,json
from mathutils import Vector,Matrix
repo=Path(__file__).resolve().parents[2]; sys.path.insert(0,str(Path(__file__).parent))
from g646_parts import PARTS,DOORS,DRAWERS,MOTION_CONTRACT
from g646_hinge_motion import blender_door_pose
m=repo/'models/lg/refrigerators/G646GBB341.AKOR'
source=m/'source/v2/G646GBB341-v2.blend'
bpy.ops.wm.open_mainfile(filepath=str(source))
scene=bpy.context.scene
scene.frame_start=1;scene.frame_end=111
bpy.context.preferences.edit.keyframe_new_interpolation_type='LINEAR'
def mute(all_mute=True):
 for o in bpy.data.objects:
  if o.animation_data:
   for t in o.animation_data.nla_tracks: t.mute=all_mute
mute()
for id,d in DOORS.items():
 o=bpy.data.objects[id]; o['pose_degrees']=d['pose_deg']; o['minimum_degrees']=d['min_deg']; o['maximum_degrees']=d['max_deg']; o['range_status']=d['range_status']; o['official_max_degrees']=d['official_max_deg'] if d['official_max_deg'] is not None else 'unconfirmed'
 if o.animation_data:
  for tr in list(o.animation_data.nla_tracks): o.animation_data.nla_tracks.remove(tr)
  o.animation_data.action=None
 for deg in range(111):
  location,yaw=blender_door_pose(d,deg);o.location=location;o.rotation_euler=(0,0,yaw)
  o.keyframe_insert(data_path='location',frame=1+deg);o.keyframe_insert(data_path='rotation_euler',frame=1+deg)
 action=o.animation_data.action; action.name=id+'_open'
 tr=o.animation_data.nla_tracks.new(); tr.name=id+'_open'; tr.strips.new(tr.name,1,action); tr.mute=True; o.animation_data.action=None
# Serialize the same left-door-coupled mullion timing as the web controller.
for id,d in DOORS.items():
 bpy.data.objects[id].location=blender_door_pose(d,0)[0];bpy.data.objects[id].rotation_euler=(0,0,0)
bpy.context.view_layer.update()
fold=bpy.data.objects['mullion_fold']
fold.matrix_parent_inverse=Matrix.Identity(4)
fold.matrix_basis=fold.parent.matrix_world.inverted()@Matrix.Translation(Vector((-.009,-.285,.887)))
fold_closed_location=fold.location.copy()
for tr in list(fold.animation_data.nla_tracks):fold.animation_data.nla_tracks.remove(tr)
fold.animation_data.action=None
for deg in range(111):
 fold.rotation_euler=(0,0,math.radians(min(deg/25,1)*65));fold.keyframe_insert(data_path='rotation_euler',frame=deg+1)
action=fold.animation_data.action;action.name='mullion_fold';tr=fold.animation_data.nla_tracks.new();tr.name='mullion_fold';tr.strips.new(tr.name,1,action);tr.mute=True;fold.animation_data.action=None
for id,d in DOORS.items():
 bpy.data.objects[id].location=blender_door_pose(d,0)[0];bpy.data.objects[id].rotation_euler=(0,0,0)
bpy.data.objects['mullion_fold'].rotation_euler=(0,0,0)
bpy.context.view_layer.update()
if '--repair-parenting' in sys.argv:
 for id,d in DOORS.items():
  parent=bpy.data.objects[id]
  for name in d['baseline']:
   o=bpy.data.objects[name]
   expected=Matrix.Translation(Vector((230,-353,1360.5))*.001) if name=='knockon_glass' else Matrix.Identity(4)
   o.matrix_parent_inverse=Matrix.Identity(4); o.matrix_basis=parent.matrix_world.inverted()@expected
 mull=bpy.data.objects['mullion_fold']; mull.matrix_parent_inverse=Matrix.Identity(4)
 mull.matrix_basis=mull.parent.matrix_world.inverted()@Matrix.Translation(Vector((-9,-285,887))*.001)
 bpy.context.view_layer.update()
 for p in PARTS:
  o=bpy.data.objects[p['id']]
  expected=Matrix.Translation((Vector(p['lo'])+Vector(p['hi']))*.0005)
  o.matrix_parent_inverse=Matrix.Identity(4)
  o.matrix_basis=o.parent.matrix_world.inverted()@expected if o.parent else expected
 bpy.context.view_layer.update()
def pose(name):
 mute()
 for id,d in DOORS.items():
  degrees=d['pose_deg'] if name=='open' or name=='upper-open' and 'upper' in id else 0
  location,yaw=blender_door_pose(d,degrees);bpy.data.objects[id].location=location;bpy.data.objects[id].rotation_euler.z=yaw
 for id in DRAWERS: bpy.data.objects[id].location.y=0
 bpy.data.objects['mullion_fold'].location=fold_closed_location
 bpy.data.objects['mullion_fold'].rotation_euler.z=math.radians(65) if name in ['open','upper-open'] else 0
 bpy.context.view_layer.update()
def export(name,animated=False):
 bpy.ops.export_scene.gltf(filepath=str(m/'web'/f'G646GBB341-{name}.glb'),export_format='GLB',export_extras=True,export_animations=animated,export_animation_mode='NLA_TRACKS',export_cameras=False,export_lights=False,export_force_sampling=True,export_apply=True)
for p in ['closed','open','upper-open']:
 pose(p); export(p)
pose('closed'); mute(False); export('interactive',True)
pose('closed'); bpy.ops.wm.save_as_mainfile(filepath=str(source))
manifest=json.loads((m/'metadata/parts-motion.json').read_text('utf-8')); manifest['hinges']=DOORS
manifest['pose_estimate_note']='Upper doors: 0..110 degrees from exact-model official product specification (refrigerator compartment). Lower doors: provisional software cap 0..110; actual freezer maximum not confirmed. Previous 126-degree photo estimate is superseded.'
manifest['hinge_status']='G646-only translating/rotating virtual two-axis display path calibrated to official installation-plan envelope. Numerical virtual axes and intermediate angle law are reconstructed; lower actual maximum and internal linkage geometry are not published.'
manifest['all_ranges_are_reconstruction_estimates']=False
manifest['motion_contract']=MOTION_CONTRACT
(m/'metadata/parts-motion.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n','utf-8')
print('CURRENT_SOURCE_EXPORTED')
