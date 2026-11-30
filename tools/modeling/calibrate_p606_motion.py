"""Adjust only the saved source's door motion to the manual32 I1155 footprint.
The mesh/CAD geometry stays identical. This is a disclosed reconstruction law.
"""
from pathlib import Path
import bpy,sys,json,math
from mathutils import Vector
r=Path(__file__).resolve().parents[2];sys.path.insert(0,str(Path(__file__).parent));from p606_parts import DOORS,DRAWERS,TRAY
m=r/'models/lg/refrigerators/P606GBB092.CKOR';source=m/'source/v2/P606GBB092-v2.blend';bpy.ops.wm.open_mainfile(filepath=str(source));q=json.loads((m/'metadata/parts-motion.json').read_text('utf8'))
for o in bpy.data.objects:
 if o.animation_data:
  for t in o.animation_data.nla_tracks:t.mute=True
def door(id,deg):
 d=DOORS[id];f=deg/110;s=math.sin(math.pi*f);o=bpy.data.objects[id];o.rotation_euler=(0,0,math.radians(d['sign']*deg));o.location=Vector(d['pivot_mm'])*.001+Vector((-d['sign']*(d['inboard_peak_mm']*s+d['inboard_endpoint_mm']*f),-d['forward_peak_mm']*s,0))*.001
for id in DOORS:
 o=bpy.data.objects[id];actions=[t.strips[0].action for t in o.animation_data.nla_tracks];o.animation_data_clear()
 for a in actions:
  assert a.users==0;bpy.data.actions.remove(a)
 for f in range(61):door(id,f/60*110);o.keyframe_insert(data_path='location',frame=f+1);o.keyframe_insert(data_path='rotation_euler',frame=f+1)
 a=o.animation_data.action;name=id+'_open';a.name=name+'__'+id;t=o.animation_data.nla_tracks.new();t.name=name;t.strips.new(name,1,a);t.mute=True;o.animation_data.action=None
def pose(name):
 for id in DOORS:door(id,110 if name in ['open','doors-open'] else 0)
 for id,d in DRAWERS.items():bpy.data.objects[id].location=(0,-d['travel_mm']*d.get('pose_fraction',0)*.001 if d.get('scope')=='external' and name in ['open','drawers-open'] else 0,0)
 bpy.data.objects['tray_freezer_upper'].location=(0,.208 if name in ['open','drawers-open'] else 0,0);bpy.data.objects['folding_shelf'].location=(0,0,0);bpy.data.objects['mullion_fold'].rotation_euler=(0,0,math.radians(70) if name in ['open','doors-open'] else 0);bpy.context.view_layer.update()
def export(name,anim=False):bpy.ops.export_scene.gltf(filepath=str(m/'web'/f'P606GBB092-{name}.glb'),export_format='GLB',export_extras=True,export_animations=anim,export_animation_mode='NLA_TRACKS',export_force_sampling=True,export_anim_slide_to_zero=True,export_apply=True,export_cameras=False,export_lights=False)
for name in ['closed','open','doors-open','drawers-open']:pose(name);export(name)
pose('closed')
for o in bpy.data.objects:
 if o.animation_data:
  for t in o.animation_data.nla_tracks:t.mute=False
export('interactive',True)
for o in bpy.data.objects:
 if o.animation_data:
  for t in o.animation_data.nla_tracks:t.mute=True
pose('closed');bpy.ops.wm.save_as_mainfile(filepath=str(source))
for id,d in DOORS.items():d['closed_position_glb_m']=[d['pivot_mm'][0]*.001,d['pivot_mm'][2]*.001,-d['pivot_mm'][1]*.001]
q['hinges']=DOORS;q['opening_width_reference_mm']=1155;q['opening_width_source']='Exact P606 manual32 / online topic49 I dimension; both upper doors110, reconstructed endpoint calibration. Not factory linkage or site clearance.';(m/'metadata/parts-motion.json').write_text(json.dumps(q,ensure_ascii=False,indent=2)+'\n','utf8');print('P606_OPENING_FOOTPRINT_CALIBRATED')
