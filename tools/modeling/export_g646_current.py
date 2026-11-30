"""Export the current editable interior, retaining existing source and animation.
--repair-parenting repairs the initial reconstruction checkpoint's stale Blender
parent transforms, using explicit closed matrices from the shared source spec.
"""
from pathlib import Path
import bpy,sys,math,json
from mathutils import Vector,Matrix
repo=Path(__file__).resolve().parents[2]; sys.path.insert(0,str(Path(__file__).parent))
from g646_parts import PARTS,DOORS,DRAWERS,MOTION_CONTRACT
m=repo/'models/lg/refrigerators/G646GBB341.AKOR'
source=m/'source/v2/G646GBB341-v2.blend'
bpy.ops.wm.open_mainfile(filepath=str(source))
scene=bpy.context.scene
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
 o.rotation_euler=(0,0,0); o.keyframe_insert(data_path='rotation_euler',frame=1)
 o.rotation_euler=(0,0,math.radians(d['pose_deg']*d['sign'])); o.keyframe_insert(data_path='rotation_euler',frame=31)
 action=o.animation_data.action; action.name=id+'_open'
 tr=o.animation_data.nla_tracks.new(); tr.name=id+'_open'; tr.strips.new(tr.name,1,action); tr.mute=True; o.animation_data.action=None
for id in DOORS: bpy.data.objects[id].rotation_euler=(0,0,0)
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
 for id,d in DOORS.items(): bpy.data.objects[id].rotation_euler.z=math.radians(d['pose_deg']*d['sign']) if name=='open' or name=='upper-open' and 'upper' in id else 0
 for id in DRAWERS: bpy.data.objects[id].location.y=0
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
manifest['hinge_status']='Opening direction and upper angular limit are checked; single-axis hinge trajectory remains a display reconstruction, not physically validated Zero Clearance kinematics.'
manifest['all_ranges_are_reconstruction_estimates']=False
manifest['motion_contract']=MOTION_CONTRACT
(m/'metadata/parts-motion.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n','utf-8')
print('CURRENT_SOURCE_EXPORTED')
