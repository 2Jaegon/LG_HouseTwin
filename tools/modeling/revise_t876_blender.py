"""Modify the actual preserved T87-magic Blender source; never replace it."""
from pathlib import Path
import sys,bpy,json,math
from mathutils import Vector
R=Path(__file__).resolve().parents[2];sys.path.insert(0,str(Path(__file__).parent))
import t876_parts as S
from blender_fridge_parts import material,box,subtract,parent_keep,detail,fit_existing
M=S.M;exterior='--exterior' in sys.argv;parts=[p for p in S.PARTS if not exterior or p.get('scope')=='exterior']
bpy.ops.wm.open_mainfile(filepath=str(M/'source/baseline/T87-magic.blend'))
for o in list(bpy.data.objects):
 if o.type!='MESH':bpy.data.objects.remove(o,do_unlink=True)
mats={k:material('T876_'+k,v) for k,v in S.MATERIALS.items()}
mats['light'].node_tree.nodes['Principled BSDF'].inputs['Emission Color'].default_value=(.9,.97,1,1);mats['light'].node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value=2
for id in S.BASE:
 o=bpy.data.objects[id];fit_existing(o,*S.BASE[id]);o.data.materials.clear();o.data.materials.append(mats[S.base_material(id)]);o['retained_b91_original']=True
for id,cuts in S.CUTS.items():
 for a,b in cuts:subtract(bpy.data.objects[id],box('TEMP_CUT',a,b))
for id,d in S.DOORS.items():
 o=bpy.data.objects.new(id,None);bpy.context.collection.objects.link(o);o.location=Vector(d['pivot_mm'])*.001
 if d['parent']:parent_keep(o,bpy.data.objects[d['parent']])
 for name in d['baseline']:parent_keep(bpy.data.objects[name],o)
for id in S.DRAWERS:
 o=bpy.data.objects.new(id,None);bpy.context.collection.objects.link(o)
fold=bpy.data.objects.new('mullion_fold',None);bpy.context.collection.objects.link(fold);fold.location=(-.008,-.348,.889);parent_keep(fold,bpy.data.objects['door_upper_left'])
rear=bpy.data.objects.new('fold_rear',None);bpy.context.collection.objects.link(rear);rear.location=(0,.389,1.478)
front=bpy.data.objects.new('fold_front',None);bpy.context.collection.objects.link(front);parent_keep(front,rear)
for p in parts:
 o=detail(p);o.data.materials.append(mats[p['material']]);o['part_id']=p['id']
 if p['parent']:parent_keep(o,bpy.data.objects[p['parent']])
graphics=[];font=bpy.data.fonts.load('C:/Windows/Fonts/malgun.ttf')
def label(id,text,x,y,z,size,parent=None):
 c=bpy.data.curves.new(id,'FONT');c.body=text;c.font=font;c.size=size*.001;c.align_x='CENTER';c.extrude=.00002;c.materials.append(mats['liner'] if id.startswith('control') else mats['dark']);o=bpy.data.objects.new(id,c);bpy.context.collection.objects.link(o);o.location=(x*.001,y*.001,z*.001);o.rotation_euler.x=math.pi/2;graphics.append(id)
 if parent:parent_keep(o,bpy.data.objects[parent])
label('control_LG','LG',-280,-352.3,1754,10);label('control_digits','냉장 3°    냉동 -18°',130,-352.3,1754,6)
if not exterior:
 label('filter_mark','UV청정탈취필터+',0,402.7,1580,8)
 for side,x in [('left',-200),('right',200)]:label('veg_mark_'+side,'신선야채실',x,-177.1,1005,7,'drawer_veg_'+side)
scene=bpy.context.scene;scene.frame_start=1;scene.frame_end=61;scene.render.fps=30
rest={id:(bpy.data.objects[id].location.copy(),bpy.data.objects[id].rotation_euler.copy()) for id in [*S.DOORS,*S.DRAWERS,'mullion_fold','fold_front','fold_rear']}
def track(id,name,path,end):
 o=bpy.data.objects[id];start=getattr(o,path).copy()
 for frame,value in [(1,start),(61,end)]:setattr(o,path,value);o.keyframe_insert(data_path=path,frame=frame)
 action=o.animation_data.action;action.name=name
 for layer in action.layers:
  for strip in layer.strips:
   for bag in strip.channelbags:
    for curve in bag.fcurves:
     for p in curve.keyframe_points:p.interpolation='LINEAR'
 tr=o.animation_data.nla_tracks.new();tr.name=name;tr.strips.new(name,1,action);tr.mute=True;o.animation_data.action=None;setattr(o,path,start)
for id,d in S.DOORS.items():track(id,id+'_open','rotation_euler',Vector((0,0,math.radians(d['sign']*d['max_deg']))))
if not exterior:
 for id,d in S.DRAWERS.items():track(id,id+'_pull','location',Vector((0,-d['travel_mm']*.001,0)))
 track('fold_front','shelf_front_slide','location',rest['fold_front'][0]+Vector((0,.275,0)))
 track('fold_rear','shelf_rear_fold','rotation_euler',Vector((-math.pi/2,0,0)))
 track('mullion_fold','mullion_fold','rotation_euler',Vector((0,0,math.radians(70))))
def pose(name):
 for id,(loc,rot) in rest.items():o=bpy.data.objects[id];o.location=loc;o.rotation_euler=rot
 for id,d in S.DOORS.items():
  deg=d['pose_deg'] if (name=='open' and not id.startswith('door_magic')) or (name=='magic-open' and id=='door_magic_right') else 0
  bpy.data.objects[id].rotation_euler.z=math.radians(d['sign']*deg)
 if name=='open':fold.rotation_euler.z=math.radians(70)
 bpy.context.view_layer.update()
def export(kind,animated=False):bpy.ops.export_scene.gltf(filepath=str(M/'web'/f'{S.MODEL}-{kind}.glb'),export_format='GLB',export_extras=True,export_animations=animated,export_animation_mode='NLA_TRACKS',export_force_sampling=True,export_anim_slide_to_zero=True,export_apply=True,export_cameras=False,export_lights=False)
pose('closed');export('closed')
if not exterior:
 for name in ['open','magic-open']:pose(name);export(name)
 pose('closed')
 for o in bpy.data.objects:
  if o.animation_data:
   for t in o.animation_data.nla_tracks:t.mute=False
 export('interactive',True)
 for o in bpy.data.objects:
  if o.animation_data:
   for t in o.animation_data.nla_tracks:t.mute=True
pose('closed');bpy.context.preferences.filepaths.save_version=0;bpy.ops.wm.save_as_mainfile(filepath=str(M/'source/v2'/f'{S.MODEL}-v2.blend'))
doors={id:dict(d,closed_position_glb_m=[bpy.data.objects[id].location.x,bpy.data.objects[id].location.z,-bpy.data.objects[id].location.y]) for id,d in S.DOORS.items()}
spec=dict(sku=S.SKU,stage='closed_exterior_WIP' if exterior else 'full_photo_reconstruction',nominal_whd_mm=[914,1787,918],installation_type='freestanding',coordinate_system='m Y-up +Z-front floor-center scale1',retained_original_parts=S.BASE,hinges=doors,drawers={} if exterior else S.DRAWERS,parts=parts,editable_graphics=graphics,clip_count=5 if exterior else 16,mullion=dict(node='mullion_fold',fold_deg=70,status='reconstructed fold path'),folding_shelf=dict(front='fold_front',rear='fold_rear',slide_mm=275,rear_deg=90,range_status='manual two-stage operation; geometric distances reconstructed'),source_scope='Own original38 bodies/182 CAD history; added detail geometry is not fully parametric. No factory linkage certification.')
(M/'metadata/parts-motion.json').write_text(json.dumps(spec,ensure_ascii=False,indent=2)+'\n','utf8');print('T876_SAVED',spec['stage'],len(S.BASE)+len(parts),len(graphics),flush=True)
