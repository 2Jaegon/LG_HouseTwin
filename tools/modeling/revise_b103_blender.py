from pathlib import Path
import sys,bpy,json,math
from mathutils import Vector
r=Path(__file__).resolve().parents[2];sys.path.insert(0,str(Path(__file__).parent))
from b103_parts import BASE,PARTS,DOOR,CAVITIES,SEAL_CUT,GRIP_CUT,MATERIALS
from blender_fridge_parts import material,box,subtract,parent_keep,detail,fit_existing
m=r/'models/lg/refrigerators/B103S14.AKOR';exterior='--exterior' in sys.argv;parts=[p for p in PARTS if not exterior or p['scope']=='exterior'];bpy.ops.wm.open_mainfile(filepath=str(m/'source/baseline/B103.blend'))
for o in list(bpy.data.objects):
 if o.type!='MESH':bpy.data.objects.remove(o,do_unlink=True)
mats={k:material('B103_'+k,v) for k,v in MATERIALS.items()}
for id,(a,b,key) in BASE.items():
 o=bpy.data.objects[id];fit_existing(o,a,b);o.data.materials.clear();o.data.materials.append(mats[key]);o['retained_color_batch13']=True;o['part_id']=id
for a,b in CAVITIES:subtract(bpy.data.objects['BodyCase'],box('TEMP_CAVITY',a,b))
subtract(bpy.data.objects['DoorSeal'],box('TEMP_SEAL',*SEAL_CUT));subtract(bpy.data.objects['TopCap'],box('TEMP_GRIP',*GRIP_CUT))
door=bpy.data.objects.new('door_main',None);bpy.context.collection.objects.link(door);door.location=Vector(DOOR['pivot_mm'])*.001;door['software_cap_deg']=160;door['official_max_deg']='unconfirmed'
for id in DOOR['baseline']:parent_keep(bpy.data.objects[id],door)
for p in parts:
 o=detail(p);o.data.materials.append(mats[p['material']]);o['part_id']=p['id']
 if p['parent']:parent_keep(o,bpy.data.objects[p['parent']])
font=bpy.data.fonts.load('C:/Windows/Fonts/malgun.ttf');graphics=[]
def text(id,s,x,y,z,size,parent=None):
 c=bpy.data.curves.new(id,'FONT');c.body=s;c.font=font;c.size=size*.001;c.align_x='CENTER';c.extrude=.000015;c.resolution_u=4;c.materials.append(mats['ink']);o=bpy.data.objects.new(id,c);bpy.context.collection.objects.link(o);o.location=(x*.001,y*.001,z*.001);o.rotation_euler=(math.pi/2,0,0);graphics.append(id)
 if parent:parent_keep(o,bpy.data.objects[parent])
text('brand_LG','LG',0,-241.15,809,6)
if not exterior:
 for id,s,x,z,size in [('temp_defrost','성에제거',182,671,3.5),('temp_off','전원꺼짐',182,666,3),('temp_weak','약',182,740,4),('temp_mid','중',206,714,4),('temp_strong','강',200,692,4)]:text(id,s,x,-130.5,z,size)
scene=bpy.context.scene;scene.frame_start=1;scene.frame_end=61;scene.render.fps=30;scene['sku']='B103S14.AKOR'
for f in [0,60]:door.rotation_euler.z=math.radians(160*f/60);door.keyframe_insert(data_path='rotation_euler',frame=f+1)
action=door.animation_data.action;action.name='door_main_open'
for layer in action.layers:
 for strip in layer.strips:
  for bag in strip.channelbags:
   for curve in bag.fcurves:
    for point in curve.keyframe_points:point.interpolation='LINEAR'
track=door.animation_data.nla_tracks.new();track.name=action.name;track.strips.new(action.name,1,action);track.mute=True;door.animation_data.action=None
def pose(kind):door.rotation_euler=(0,0,math.radians(150) if kind=='open' else 0);bpy.context.view_layer.update()
def export(kind,animated=False):bpy.ops.export_scene.gltf(filepath=str(m/'web'/f'B103S14-{kind}.glb'),export_format='GLB',export_extras=True,export_animations=animated,export_animation_mode='NLA_TRACKS',export_force_sampling=True,export_anim_slide_to_zero=True,export_apply=True,export_cameras=False,export_lights=False)
pose('closed');export('closed')
if not exterior:pose('open');export('open');pose('closed');track.mute=False;export('interactive',True);track.mute=True
pose('closed');bpy.context.preferences.filepaths.save_version=0;bpy.ops.wm.save_as_mainfile(filepath=str(m/'source/v2/B103S14-v2.blend'))
q=dict(sku='B103S14.AKOR',stage='closed_exterior_WIP' if exterior else 'full_photo_reconstruction',nominal_whd_mm=[463,820,482],coordinate_system='m Y-up +Z-front floor center scale1',door=DOOR,drawers={},retained_original_parts=BASE,parts=parts,editable_graphics=graphics,source_action_count=1,clip_count=1,manufacturer_max_angle_verified=False,assumptions=['Single fixed pivot/160 cap/150 photo pose reconstructed, not factory linkage','Type2 two steel-wire racks and three door storage zones','Lower storage guard and cooling inset depicted; sliding bin or independent flap motion unconfirmed','Hidden rear cover/profiles/ice and egg grids/PBR are estimates','Newer Rev06 D420/E432 retained; older E482 conflict documented'])
(m/'metadata/parts-motion.json').write_text(json.dumps(q,ensure_ascii=False,indent=2)+'\n','utf8');(m/'metadata/materials.json').write_text(json.dumps(dict(palette=MATERIALS,basis='Exact B103S14 gallery02/03/04/06; photo-estimated PBR',baked_lighting=False),indent=2)+'\n','utf8');print('B103_SAVED',q['stage'],len(BASE)+len(parts),len(graphics),flush=True)
