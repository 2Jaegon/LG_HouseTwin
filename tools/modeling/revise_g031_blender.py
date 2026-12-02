"""Continue the actual preserved G031 BLEND; retain all22 source meshes."""
from pathlib import Path
import sys,bpy,json,math
from mathutils import Vector
R=Path(__file__).resolve().parents[2];sys.path.insert(0,str(Path(__file__).parent))
import g031_parts as S
from blender_fridge_parts import material,box,subtract,parent_keep,detail,fit_existing
M=S.M;exterior='--exterior' in sys.argv;parts=[p for p in S.PARTS if not exterior or p['scope']=='exterior']
bpy.ops.wm.open_mainfile(filepath=str(M/'source/baseline/G646.blend'))
for o in list(bpy.data.objects):
 if o.type!='MESH':bpy.data.objects.remove(o,do_unlink=True)
assert {o.name for o in bpy.data.objects}==set(S.BASE)
mats={k:material('G031_'+k,v) for k,v in S.MATERIALS.items()}
face=mats['glass_face'].node_tree.nodes['Principled BSDF'];face.inputs['Coat Weight'].default_value=.35;face.inputs['Coat Roughness'].default_value=.08
light=mats['light'].node_tree.nodes['Principled BSDF'];light.inputs['Emission Color'].default_value=(.95,.98,1,1);light.inputs['Emission Strength'].default_value=1.5
for id in S.BASE:
 o=bpy.data.objects[id];fit_existing(o,*S.BASE[id]);o.data.materials.clear();o.data.materials.append(mats[S.base_material(id)]);o['retained_G031_original']=True
 if id.startswith(('HingePlate1','HingePin1')):o['revised_role']='drawer slide bracket/fastener, not a lower door hinge'
for id,cuts in S.CUTS.items():
 for a,b in cuts:subtract(bpy.data.objects[id],box('TEMP_CUT',a,b))
for id,h in S.DOORS.items():
 o=bpy.data.objects.new(id,None);bpy.context.collection.objects.link(o);o.location=Vector(h['pivot_mm'])*.001
 o['physical_path_verified']=False;o['purpose']='visualization_only_not_installation';o['official_max_deg']=h['official_max_deg'] if h['official_max_deg'] is not None else 'unconfirmed'
 for name in h['baseline']:parent_keep(bpy.data.objects[name],o)
for id,d in S.DRAWERS.items():
 o=bpy.data.objects.new(id,None);bpy.context.collection.objects.link(o)
 if d['parent']:parent_keep(o,bpy.data.objects[d['parent']])
 o['travel_status']='visualization estimate; not measured runner length'
 for name in d['baseline']:parent_keep(bpy.data.objects[name],o)
for id,loc,parent in [('mullion_fold',(-.008,-.279,.928),'door_upper_left'),('fold_shelf',(0,0,0),None)]:
 o=bpy.data.objects.new(id,None);bpy.context.collection.objects.link(o);o.location=loc
 if parent:parent_keep(o,bpy.data.objects[parent])
for p in parts:
 o=detail(p);o.data.materials.append(mats[p['material']]);o['part_id']=p['id']
 if p['parent']:parent_keep(o,bpy.data.objects[p['parent']])
graphics=[];font=bpy.data.fonts.load('C:/Windows/Fonts/malgun.ttf')
def label(id,text,x,y,z,size,parent=None,mat='dark'):
 c=bpy.data.curves.new(id,'FONT');c.body=text;c.font=font;c.size=size*.001;c.align_x='CENTER';c.extrude=.00002;c.materials.append(mats[mat]);o=bpy.data.objects.new(id,c);bpy.context.collection.objects.link(o);o.location=(x*.001,y*.001,z*.001);o.rotation_euler.x=math.pi/2;graphics.append(id)
 if parent:parent_keep(o,bpy.data.objects[parent])
if not exterior:
 label('control_digits','냉장 3°   냉동 -18°',0,-271.5,1794,5,mat='liner')
 label('filter_mark','UV청정탈취필터+',0,295.5,1540,8)
 for side,x in [('left',-204),('right',204)]:label('fresh_mark_'+side,'신선맞춤실',x,-143.3,977,7,'drawer_fresh_'+side)
scene=bpy.context.scene;scene.frame_start=1;scene.frame_end=61;scene.render.fps=30
scene['sku']=S.SKU;scene['installation_sweep_status']='needs_verification';scene['factory_hinge_path_verified']=False
scene['evidence_ledger']='metadata/evidence-ledger.json'
rest={id:(bpy.data.objects[id].location.copy(),bpy.data.objects[id].rotation_euler.copy()) for id in [*S.DOORS,*S.DRAWERS,'mullion_fold','fold_shelf']}
def pose(kind):
 for id,(loc,rot) in rest.items():o=bpy.data.objects[id];o.location=loc;o.rotation_euler=rot
 for id,h in S.DOORS.items():
  deg=h['pose_deg'] if kind=='open' or kind=='upper-open' and '_upper_' in id or kind=='lower-open' and '_lower_' in id else 0;pos,rot=S.hinge_pose(id,deg);o=bpy.data.objects[id];o.location=Vector(pos)*.001;o.rotation_euler.z=rot
 if kind in ['open','upper-open']:bpy.data.objects['mullion_fold'].rotation_euler.z=math.radians(70)
 # Photo-comparison static poses keep internal containers stowed.
 bpy.context.view_layer.update()
def finish_action(o,name):
 a=o.animation_data.action;a.name=name
 for layer in a.layers:
  for strip in layer.strips:
   for bag in strip.channelbags:
    for curve in bag.fcurves:
     for p in curve.keyframe_points:p.interpolation='LINEAR'
 t=o.animation_data.nla_tracks.new();t.name=name;t.strips.new(name,1,a);t.mute=True;o.animation_data.action=None
if not exterior:
 for id,h in S.DOORS.items():
  o=bpy.data.objects[id]
  for i in range(61):
   pos,rot=S.hinge_pose(id,h['max_deg']*i/60);o.location=Vector(pos)*.001;o.rotation_euler.z=rot
   o.keyframe_insert(data_path='location',frame=i+1);o.keyframe_insert(data_path='rotation_euler',frame=i+1)
  finish_action(o,id+'_open')
 for id,d in S.DRAWERS.items():
  o=bpy.data.objects[id]
  for f,val in [(1,0),(61,-d['travel_mm']*.001)]:o.location.y=val;o.keyframe_insert(data_path='location',frame=f)
  finish_action(o,id+'_pull')
 for id,path,end in [('mullion_fold','rotation_euler',Vector((0,0,math.radians(70)))),('fold_shelf','location',Vector((0,.210,0)))]:
  o=bpy.data.objects[id];start=rest[id][0 if path=='location' else 1]
  for f,v in [(1,start),(61,end)]:setattr(o,path,v);o.keyframe_insert(data_path=path,frame=f)
  finish_action(o,id+'_open')
def export(kind,animated=False):
 bpy.ops.export_scene.gltf(filepath=str(M/'web'/f'{S.MODEL}-{kind}.glb'),export_format='GLB',export_extras=True,export_animations=animated,export_animation_mode='NLA_TRACKS',export_force_sampling=True,export_anim_slide_to_zero=True,export_apply=True,export_cameras=False,export_lights=False)
pose('closed');export('closed')
if not exterior:
 for name in ['upper-open','lower-open','open']:pose(name);export(name)
 pose('closed')
 for o in bpy.data.objects:
  if o.animation_data:
   for t in o.animation_data.nla_tracks:t.mute=False
 export('interactive',True)
 for o in bpy.data.objects:
  if o.animation_data:
   for t in o.animation_data.nla_tracks:t.mute=True
pose('closed');bpy.context.preferences.filepaths.save_version=0;bpy.ops.wm.save_as_mainfile(filepath=str(M/'source/v2'/f'{S.MODEL}-v2.blend'))
hinges={id:dict(h,closed_position_glb_m=[rest[id][0].x,rest[id][0].z,-rest[id][0].y]) for id,h in S.DOORS.items()}
spec=dict(sku=S.SKU,stage='closed_exterior_WIP' if exterior else 'exact_source_revision',nominal_whd_mm=[914,1860,709],excluding_rear_handles_depth_mm=698,installation_type='Fit & Max',coordinate_system='m Y-up +Z-front floor-center scale1',retained_original_parts=S.BASE,hinges=hinges,drawers={} if exterior else S.DRAWERS,parts=parts,editable_graphics=graphics,clip_count=0 if exterior else 16,mullion=dict(node='mullion_fold',fold_deg=70,status='visualization estimate'),folding_shelf=dict(node='fold_shelf',slide_mm=210,stages=1,status='manual one-stage motion; distance visualization estimate'),motion_usage=dict(purpose='visualization_only',installation_eligible=False,evidence_ledger='metadata/evidence-ledger.json'),source_scope='Own22 original meshes/103 CAD history retained; not fully parametric manufacturing CAD. Compound hinge law is visualization-only.')
(M/'metadata/parts-motion.json').write_text(json.dumps(spec,ensure_ascii=False,indent=2)+'\n','utf8');print('G031_SAVED',spec['stage'],len(S.BASE)+len(parts),len(graphics),flush=True)
