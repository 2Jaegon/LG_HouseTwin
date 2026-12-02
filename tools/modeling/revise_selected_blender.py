"""Actual own-source BLEND continuation, independent meshes and GLB exports."""
from pathlib import Path
import sys,bpy,json,math
from mathutils import Vector
R=Path(__file__).resolve().parents[2];sys.path.insert(0,str(Path(__file__).parent))
from selected_parts import build
from blender_fridge_parts import material,box,subtract,parent_keep,detail,fit_existing
sku=sys.argv[sys.argv.index('--')+1];S=build(sku);M=S.M;exterior='--exterior' in sys.argv
parts=[p for p in S.PARTS if not exterior or p.get('scope')=='exterior'];source=next((M/'source/baseline').glob('*.blend'));bpy.ops.wm.open_mainfile(filepath=str(source))
for o in list(bpy.data.objects):
 if o.type!='MESH':bpy.data.objects.remove(o,do_unlink=True)
assert {o.name for o in bpy.data.objects}==set(S.BASE)
for key in list(bpy.context.scene.keys()):del bpy.context.scene[key]
for obj in bpy.data.objects:
 for key in list(obj.keys()):del obj[key]
mats={k:material(S.MODEL+'_'+k,v) for k,v in S.MATERIALS.items()}
for key in ['glass_face','face']:
 if key in mats:
  n=mats[key].node_tree.nodes['Principled BSDF'];n.inputs['Coat Weight'].default_value=.35 if S.CONFIG['finish']=='글라스' else .08;n.inputs['Coat Roughness'].default_value=.08
if 'light' in mats:
 n=mats['light'].node_tree.nodes['Principled BSDF'];n.inputs['Emission Color'].default_value=(.95,.98,1,1);n.inputs['Emission Strength'].default_value=1.5
for id in S.BASE:
 o=bpy.data.objects[id];fit_existing(o,*S.BASE[id]);o.data.materials.clear();o.data.materials.append(mats[S.base_material(id)]);o['retained_own_source']=True
for id,cuts in S.CUTS.items():
 for a,b in cuts:subtract(bpy.data.objects[id],box('TEMP_CUT',a,b))
for id,h in S.DOORS.items():
 o=bpy.data.objects.new(id,None);bpy.context.collection.objects.link(o);o.location=Vector(h['pivot_mm'])*.001
 if h.get('parent'):parent_keep(o,bpy.data.objects[h['parent']])
 o['purpose']='visualization_only_not_installation';o['official_max_deg']=h['official_max_deg'] if h['official_max_deg'] is not None else 'unconfirmed'
 for name in h['baseline']:parent_keep(bpy.data.objects[name],o)
for id,d in S.DRAWERS.items():
 o=bpy.data.objects.new(id,None);bpy.context.collection.objects.link(o)
 if d.get('parent'):parent_keep(o,bpy.data.objects[d['parent']])
 for name in d['baseline']:parent_keep(bpy.data.objects[name],o)
for id,a in S.AUX.items():
 o=bpy.data.objects.new(id,None);bpy.context.collection.objects.link(o);o.location=Vector(a['position_mm'])*.001
 if a.get('parent'):parent_keep(o,bpy.data.objects[a['parent']])
for p in parts:
 o=detail(p);o.data.materials.append(mats[p['material']]);o['part_id']=p['id']
 if p['parent']:parent_keep(o,bpy.data.objects[p['parent']])
graphics=[]
if not exterior:
 font=bpy.data.fonts.load('C:/Windows/Fonts/malgun.ttf')
 for id,words in [('upper_display','3°   -18°'),('UV_filter_body','Pure Fresh Filter'),('upper_filter','Fresh Filter')]:
  p=next((p for p in parts if p['id']==id),None)
  if p:
   a,b=p['lo'],p['hi'];name='graphic_'+id;c=bpy.data.curves.new(name,'FONT');c.font=font;c.body=words;c.align_x='CENTER';c.size=.005;c.extrude=.00002;c.materials.append(mats['liner' if id=='upper_display' else 'dark']);o=bpy.data.objects.new(name,c);bpy.context.collection.objects.link(o);o.location=((a[0]+b[0])*.0005,(a[1]-.4)*.001,(a[2]+b[2])*.0005);o.rotation_euler.x=math.pi/2;graphics.append(name)
scene=bpy.context.scene;scene.frame_start=1;scene.frame_end=61;scene.render.fps=30
scene['sku']=sku;scene['installation_sweep_status']='needs_verification'
nodes=[*S.DOORS,*S.DRAWERS,*S.AUX];rest={id:(bpy.data.objects[id].location.copy(),bpy.data.objects[id].rotation_euler.copy()) for id in nodes}
def hinge(id,deg):
 h=S.DOORS[id];v=h.get('visualization_motion',{});t=deg/h['max_deg'];p=rest[id][0].copy();p.x-=h['sign']*v.get('inward_mm',0)*.001*math.sin(math.pi*t/2);p.y-=v.get('forward_mm',0)*.001*math.sin(math.pi*t);return p,h['sign']*math.radians(deg)
def reset():
 for id,(p,a) in rest.items():o=bpy.data.objects[id];o.location=p;o.rotation_euler=a
def action(o,name):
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
   p,a=hinge(id,h['max_deg']*i/60);o.location=p;o.rotation_euler.z=a;o.keyframe_insert(data_path='location',frame=i+1);o.keyframe_insert(data_path='rotation_euler',frame=i+1)
  action(o,id+'_open');reset()
 for id,d in S.DRAWERS.items():
  o=bpy.data.objects[id]
  for frame,v in [(1,0),(61,-d['travel_mm']*.001)]:o.location.y=v;o.keyframe_insert(data_path='location',frame=frame)
  action(o,id+'_pull');reset()
 for id,a in S.AUX.items():
  o=bpy.data.objects[id];path='location' if a['kind']=='translation' else 'rotation_euler';start=getattr(o,path).copy();end=start.copy();end[a['axis']]+=a['end']*.001 if path=='location' else math.radians(a['end'])
  for frame,v in [(1,start),(61,end)]:setattr(o,path,v);o.keyframe_insert(data_path=path,frame=frame)
  action(o,id+'_open');reset()
def pose(kind):
 reset()
 for id,h in S.DOORS.items():
  active=kind=='open' and 'magic' not in id or kind=='upper-open' and '_upper_' in id or kind=='lower-open' and '_lower_' in id or kind=='magic-open' and 'magic' in id or kind=='left-open' and id=='door_left' or kind=='right-open' and id=='door_right'
  p,a=hinge(id,h.get('pose_deg',h['max_deg']) if active else 0);o=bpy.data.objects[id];o.location=p;o.rotation_euler.z=a
 if kind=='open':
  for id,d in S.DRAWERS.items():
   if d.get('pose_fraction'):bpy.data.objects[id].location.y=-d['travel_mm']*d['pose_fraction']*.001
 if kind in ['open','upper-open'] and 'mullion_fold' in S.AUX:bpy.data.objects['mullion_fold'].rotation_euler.z=math.radians(70)
 bpy.context.view_layer.update()
def export(kind,animated=False):
 bpy.ops.export_scene.gltf(filepath=str(M/'web'/f'{S.MODEL}-{kind}.glb'),export_format='GLB',export_extras=True,export_animations=animated,export_animation_mode='NLA_TRACKS',export_force_sampling=True,export_anim_slide_to_zero=True,export_apply=True,export_cameras=False,export_lights=False)
kinds=['closed'] if exterior else (['closed','left-open','right-open','open'] if S.FAMILY=='side-by-side' else ['closed','upper-open','lower-open','open'])+(['magic-open'] if S.CONFIG['magic_count'] else [])
for kind in kinds:pose(kind);export(kind)
if not exterior:
 reset()
 for o in bpy.data.objects:
  if o.animation_data:
   for t in o.animation_data.nla_tracks:t.mute=False
 export('interactive',True)
 for o in bpy.data.objects:
  if o.animation_data:
   for t in o.animation_data.nla_tracks:t.mute=True
reset();bpy.context.preferences.filepaths.save_version=0;bpy.ops.wm.save_as_mainfile(filepath=str(M/'source/v2'/f'{S.MODEL}-v2.blend'))
hinges={id:dict(h,closed_position_glb_m=[rest[id][0].x,rest[id][0].z,-rest[id][0].y]) for id,h in S.DOORS.items()}
spec=dict(sku=sku,model=S.MODEL,stage='closed_exterior_WIP' if exterior else 'interior_motion_revision',nominal_whd_mm=S.NOMINAL,retained_original_parts=S.BASE,hinges=hinges,drawers={} if exterior else S.DRAWERS,auxiliaries=S.AUX,parts=parts,editable_graphics=graphics,clip_count=0 if exterior else len(nodes),folding_shelf=S.FOLD,configuration=S.CONFIG,coordinate_system='m Y-up +Z-front floor-center scale1',motion_usage=dict(purpose='visualization_only',installation_eligible=False),asset_kinds=kinds+([] if exterior else ['interactive']),source_scope='Own preserved source meshes/history continued; all unmeasured details/axes/travel estimated; not factory linkage or full parametric manufacturing CAD')
(M/'metadata/parts-motion.json').write_text(json.dumps(spec,ensure_ascii=False,indent=2)+'\n','utf8');print('SELECTED_SAVED',sku,spec['stage'],len(S.BASE)+len(parts),len(graphics),spec['clip_count'],flush=True)
