"""Revise actual A202 b77 BLEND, retaining all20 original meshes and adding details."""
from pathlib import Path
import sys,bpy,bmesh,json,math
from mathutils import Vector,Matrix
r=Path(__file__).resolve().parents[2];sys.path.insert(0,str(Path(__file__).parent));from a202_parts import BASE,PARTS,DOOR,DRAWERS,CAVITIES,SEAL_CUT,MATERIALS
m=r/'models/lg/refrigerators/A202S.AKOR';exterior='--exterior' in sys.argv;parts=[p for p in PARTS if not exterior or p['scope']=='exterior']
bpy.ops.wm.open_mainfile(filepath=str(m/'source/baseline/A202.blend'))
for o in list(bpy.data.objects):
 if o.type!='MESH':bpy.data.objects.remove(o,do_unlink=True)
def material(name,v):
 color,rough,metal,trans,alpha=v;mat=bpy.data.materials.new('A202_'+name);mat.use_nodes=True;n=mat.node_tree.nodes.get('Principled BSDF');n.inputs['Base Color'].default_value=(*color,1)
 for key,val in [('Roughness',rough),('Metallic',metal),('Transmission Weight',trans),('Alpha',alpha),('IOR',1.46)]:n.inputs[key].default_value=val
 if name=='mark':n.inputs['Emission Color'].default_value=(*color,1);n.inputs['Emission Strength'].default_value=.25
 if alpha<1:mat.surface_render_method='BLENDED'
 mat.diffuse_color=(*color,alpha);return mat
mats={k:material(k,v) for k,v in MATERIALS.items()}
def parent_keep(o,parent):
 bpy.context.view_layer.update();world=o.matrix_world.copy();o.parent=parent;o.matrix_parent_inverse=Matrix.Identity(4);o.matrix_basis=parent.matrix_world.inverted()@world
def box(id,lo,hi,bevel=0):
 a,b=Vector(lo)*.001,Vector(hi)*.001;bpy.ops.mesh.primitive_cube_add(size=1,location=(a+b)*.5);o=bpy.context.object;o.name=id;o.dimensions=b-a;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
 if bevel:mod=o.modifiers.new('Molded edge estimate','BEVEL');mod.width=bevel*.001;mod.segments=3;o.modifiers.new('Weighted normals','WEIGHTED_NORMAL')
 return o
def prism(id,pts,lo,hi,axis):
 vertices=[]
 for bound in [lo,hi]:
  for a,b in pts:vertices.append(tuple(v*.001 for v in ([a,bound[1],b] if axis==1 else [bound[0],a,b] if axis==0 else [a,b,bound[2]])))
 n=len(pts);faces=[tuple(reversed(range(n))),tuple(range(n,n*2))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)];data=bpy.data.meshes.new(id);data.from_pydata(vertices,[],faces);data.update();bm=bmesh.new();bm.from_mesh(data);bmesh.ops.recalc_face_normals(bm,faces=bm.faces);bm.to_mesh(data);bm.free();o=bpy.data.objects.new(id,data);bpy.context.collection.objects.link(o);return o
def subtract(o,tool):
 bpy.context.view_layer.objects.active=o;mod=o.modifiers.new('Reference hollow/profile','BOOLEAN');mod.operation='DIFFERENCE';mod.solver='EXACT';mod.object=tool;bpy.ops.object.modifier_apply(modifier=mod.name);bpy.data.objects.remove(tool,do_unlink=True)
for name,(lo,hi,mat) in BASE.items():
 o=bpy.data.objects[name];w=o.matrix_world.copy();iw=w.inverted();vs=[w@v.co for v in o.data.vertices];a=[min(v[i] for v in vs)*1000 for i in range(3)];b=[max(v[i] for v in vs)*1000 for i in range(3)]
 for v in o.data.vertices:
  x=w@v.co;v.co=iw@Vector([(lo[i]+(x[i]*1000-a[i])*(hi[i]-lo[i])/(b[i]-a[i]))*.001 for i in range(3)])
 o.data.materials.clear();o.data.materials.append(mats[mat]);o['retained_b77_component']=True;o['part_id']=name
for a,b in CAVITIES:subtract(bpy.data.objects['BodyCase'],box('TEMP_CUT',a,b))
subtract(bpy.data.objects['DoorSeal'],box('TEMP_SEAL',*SEAL_CUT))
door=bpy.data.objects.new(DOOR['node'],None);bpy.context.collection.objects.link(door);door.location=Vector(DOOR['pivot_mm'])*.001;door['official_max_deg']='unconfirmed';door['software_cap_deg']=135
for id in DOOR['baseline']:parent_keep(bpy.data.objects[id],door)
for id in DRAWERS:
 o=bpy.data.objects.new(id,None);bpy.context.collection.objects.link(o)
for p in parts:
 a,b=p['lo'],p['hi'];shape=p.get('shape');axis=1 if shape=='profile_xz' else 0 if shape=='profile_yz' else 2
 o=prism(p['id'],p['profile_mm'],a,b,axis) if shape else box(p['id'],a,b)
 for hole in p.get('holes',[]):
  lo=a.copy();hi=b.copy();lo[axis]-=1;hi[axis]+=1;subtract(o,prism('TEMP_PROFILE',hole,lo,hi,axis))
 if p['bevel_mm']:
  mod=o.modifiers.new('Molded edge estimate','BEVEL');mod.width=p['bevel_mm']*.001;mod.segments=3;o.modifiers.new('Weighted normals','WEIGHTED_NORMAL')
 o.data.materials.append(mats[p['material']]);o['part_id']=p['id']
 if p['parent']:parent_keep(o,bpy.data.objects[p['parent']])
font=bpy.data.fonts.load('C:/Windows/Fonts/malgun.ttf');graphics=[]
def label(id,text,x,y,z,size,parent=None):
 c=bpy.data.curves.new(id,'FONT');c.body=text;c.font=font;c.align_x='CENTER';c.size=size*.001;c.extrude=.00003;c.resolution_u=4;c.materials.append(mats['mark']);o=bpy.data.objects.new(id,c);bpy.context.collection.objects.link(o);o.location=(x*.001,y*.001,z*.001);o.rotation_euler=(math.pi/2,0,0);o['detail_graphic']=True;graphics.append(id)
 if parent:parent_keep(o,bpy.data.objects[parent])
for id,text,x,z,size in [('brand','electrocool',-226,1361,7),('lg','LG',244,1361,8),('defrost','성에제거',-41.5,1371,3.2),('fast','특급냉동',-20.5,1371,3.2),('temperature','냉동온도',47,1371,3.2),('digits','-22',10.5,1359,12),('celsius','°C',31,1364,4)]:label('control_'+id,text,x,-314.64,z,size)
if not exterior:
 for i,(lo,hi) in enumerate(__import__('a202_parts').LEVELS,1):label('drawer_symbols_'+str(i),'○  ◇  ♧',0,-239.2,lo+37,7,'drawer_freezer_'+str(i))
scene=bpy.context.scene;scene.frame_start=1;scene.frame_end=61;bpy.context.preferences.edit.keyframe_new_interpolation_type='LINEAR';scene.cycles.transmission_bounces=12;scene.cycles.transparent_max_bounces=12
def reset():
 door.rotation_euler.z=0
 for id in DRAWERS:bpy.data.objects[id].location=(0,0,0)
def track(o,name):
 a=o.animation_data.action;a.name=name
 for layer in a.layers:
  for strip in layer.strips:
   for bag in strip.channelbags:
    for curve in bag.fcurves:
     for point in curve.keyframe_points:point.interpolation='LINEAR'
 t=o.animation_data.nla_tracks.new();t.name=name;t.strips.new(name,1,a);t.mute=True;o.animation_data.action=None
for f in [0,60]:door.rotation_euler.z=math.radians(135*f/60);door.keyframe_insert(data_path='rotation_euler',frame=f+1)
track(door,'door_main_open');reset()
for id,d in DRAWERS.items():
 o=bpy.data.objects[id]
 for f in [0,60]:o.location=(0,-d['travel_mm']*.001*f/60,0);o.keyframe_insert(data_path='location',frame=f+1)
 track(o,id+'_open');reset()
def pose(kind):
 reset()
 if kind in ['open','drawers-open']:door.rotation_euler.z=math.radians(DOOR['photo_pose_deg'])
 if kind=='drawers-open':
  for id in ['drawer_freezer_2','drawer_freezer_6','drawer_ice']:bpy.data.objects[id].location.y=-DRAWERS[id]['travel_mm']*.001
 bpy.context.view_layer.update()
def export(kind,animation=False):
 bpy.ops.export_scene.gltf(filepath=str(m/'web'/f'A202S-{kind}.glb'),export_format='GLB',export_extras=True,export_animations=animation,export_animation_mode='NLA_TRACKS',export_force_sampling=True,export_anim_slide_to_zero=True,export_apply=True,export_cameras=False,export_lights=False)
for kind in (['closed'] if exterior else ['closed','open','drawers-open']):pose(kind);export(kind)
pose('closed')
if not exterior:
 for o in bpy.data.objects:
  if o.animation_data:
   for t in o.animation_data.nla_tracks:t.mute=False
 export('interactive',True)
 for o in bpy.data.objects:
  if o.animation_data:
   for t in o.animation_data.nla_tracks:t.mute=True
pose('closed');bpy.ops.wm.save_as_mainfile(filepath=str(m/'source/v2/A202S-v2.blend'))
q={'sku':'A202S.AKOR','stage':'closed_exterior_WIP' if exterior else 'full_photo_reconstruction','nominal_whd_mm':[600,1383,629],'coordinate_system':'m Y-up +Z-front floor center scale1','door':DOOR,'drawers':DRAWERS,'retained_b77_parts':BASE,'parts':parts,'editable_graphics':graphics,'source_action_count':8,'clip_count':8,'manufacturer_max_angle_verified':False,'official_envelopes_mm':{'closed_depth':629,'without_rear':599,'swept_depth_F':1160,'open_width_G':1025},'assumptions':['Fixed pivot/135 software cap calibrated to F/G but neither is factory hinge/angle data','All runner lengths, latch guards, profiles, internal depths and material colors reconstructed','No automatic ice, door baskets, KnockOn, MagicSpace or interior LEDs added','Ordinary drawer pull differs from documented release/clockwise service removal']};(m/'metadata/parts-motion.json').write_text(json.dumps(q,ensure_ascii=False,indent=2)+'\n','utf8');(m/'metadata/materials.json').write_text(json.dumps({'palette':MATERIALS,'basis':'Exact gallery01/02/03/05 photo estimates','baked_lighting':False},indent=2)+'\n','utf8');print('A202_SAVED',q['stage'],len(BASE)+len(parts),len(graphics),flush=True)
