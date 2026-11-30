"""Reimport the interactive GLB and exercise exported clips in fresh Blender."""
from pathlib import Path
import bpy,json,sys,math,hashlib
from mathutils import Vector
repo=Path(__file__).resolve().parents[2];sys.path.insert(0,str(Path(__file__).parent))
from g646_parts import DOORS,DRAWERS
from g646_hinge_motion import blender_door_pose
m=repo/'models/lg/refrigerators/G646GBB341.AKOR'
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(m/'web/G646GBB341-interactive.glb'))
scene=bpy.context.scene
tracks=[]
for o in bpy.data.objects:
 if o.animation_data:
  for t in o.animation_data.nla_tracks: t.mute=True;tracks.append((o,t))
results=[]
for id in list(DOORS)+list(DRAWERS):
 o=bpy.data.objects[id]
 own=[t for obj,t in tracks if obj==o]
 assert own,(id,'no imported animation track')
 strip=own[0].strips[0]
 # glTF imports clips as stashed NLA actions; activate the imported slot explicitly.
 ad=o.animation_data;ad.action=strip.action;ad.action_slot_handle=strip.action_slot_handle;ad.use_nla=False
 # Direct action evaluation uses action time, not the NLA strip's +1 offset.
 start,end=strip.action.frame_range
 positions=[]
 for f in [start,(start+end)/2,end]:
  scene.frame_set(int(f),subframe=f-int(f));bpy.context.view_layer.update()
  positions.append({'frame':f,'rotation_quaternion':list(o.matrix_basis.to_quaternion()),'rotation_angle_deg':o.matrix_basis.to_quaternion().angle*180/math.pi,'translation':list(o.location)})
 if id in DOORS:
  assert positions[0]['rotation_angle_deg']<.01,(id,'closed start',positions[0])
  angle=abs(positions[-1]['rotation_angle_deg'])
  assert abs(angle-DOORS[id]['pose_deg'])<.01,(id,angle)
  for sample,degrees in zip([positions[0],positions[-1]],[0,DOORS[id]['pose_deg']]):
   expected=blender_door_pose(DOORS[id],degrees)[0]
   assert max(abs(a-b) for a,b in zip(sample['translation'],expected))<.0001,(id,'translation parity',sample,expected)
 else:
  assert abs(positions[0]['translation'][1])*1000<.01,(id,'retracted start')
  travel=abs(positions[-1]['translation'][1])*1000
  assert abs(travel-DRAWERS[id]['travel_mm'])<.01,(id,travel)
 results.append({'node':id,'samples':positions,'passed':True})
 ad.action=None;ad.use_nla=True
# Ray against the original body mesh only verifies that it is actually hollow.
body=bpy.data.objects['BodyCase'];bpy.context.view_layer.update()
rays=[]
for x,z in [(0,1.6),(-.2,.45),(.2,.45)]:
 origin=body.matrix_world.inverted()@Vector((x,-.5,z));direction=Vector((0,1,0))
 hit,point,normal,index=body.ray_cast(origin,direction)
 world=body.matrix_world@point
 assert hit and world.y>.25,(x,z,hit,list(world))
 rays.append({'x_m':x,'z_m':z,'first_body_hit_y_m':world.y,'passed':True})
(m/'qa/reimport-motion.json').write_text(json.dumps({'source':'actual G646GBB341-interactive.glb imported into empty Blender scene','source_sha256':hashlib.sha256((m/'web/G646GBB341-interactive.glb').read_bytes()).hexdigest(),'clips_tested':results,'hollow_body_rays':rays,'scope':'File motion and compartment tests, not physical hinge validation'},indent=2)+'\n','utf-8')
print('VERIFIED',len(results),'independent exported clips and',len(rays),'hollow body rays')
