"""Continue actual catalogue P606 mesh source, then export real GLBs.
--exterior is a deliberate intermediate checkpoint; default includes all details.
"""
from pathlib import Path
import bpy,bmesh,sys,math,json,hashlib
from mathutils import Vector,Matrix
r=Path(__file__).resolve().parents[2];sys.path.insert(0,str(Path(__file__).parent))
from p606_parts import BASE,PARTS,DOORS,DRAWERS,TRAY,CAVITIES,DISP_CUT,MATERIALS
m=r/'models/lg/refrigerators/P606GBB092.CKOR';exterior='--exterior' in sys.argv;parts=[p for p in PARTS if not exterior or p['scope']=='exterior']
bpy.ops.wm.open_mainfile(filepath=str(m/'source/baseline/P606GBB092.blend'))
for o in list(bpy.data.objects):
 if o.type!='MESH':bpy.data.objects.remove(o,do_unlink=True)
def mat(name,v):
 color,rough,metal,trans,alpha=v;v=bpy.data.materials.new(name);v.use_nodes=True;n=v.node_tree.nodes.get('Principled BSDF');n.inputs['Base Color'].default_value=(*color,1)
 for k,value in [('Roughness',rough),('Metallic',metal),('Transmission Weight',trans),('Alpha',alpha),('IOR',1.45)]:n.inputs[k].default_value=value
 if alpha<1:v.surface_render_method='BLENDED'
 if name=='light':n.inputs['Emission Color'].default_value=(*color,1);n.inputs['Emission Strength'].default_value=3
 v.diffuse_color=(*color,alpha);return v
mats={k:mat(k,v) for k,v in MATERIALS.items()}
def parent_keep(o,pa):
 bpy.context.view_layer.update();w=o.matrix_world.copy();o.parent=pa;o.matrix_parent_inverse=Matrix.Identity(4);o.matrix_basis=pa.matrix_world.inverted()@w
def box(name,lo,hi,bevel=0):
 a,b=Vector(lo)*.001,Vector(hi)*.001;bpy.ops.mesh.primitive_cube_add(size=1,location=(a+b)*.5);o=bpy.context.object;o.name=name;o.dimensions=b-a;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
 if bevel:mod=o.modifiers.new('Molded edge estimate','BEVEL');mod.width=bevel*.001;mod.segments=3;o.modifiers.new('Weighted normals','WEIGHTED_NORMAL')
 return o
def cut(o,lo,hi):
 tool=box('TEMP_CUT',lo,hi);bpy.context.view_layer.objects.active=o;mod=o.modifiers.new('Reference cavity','BOOLEAN');mod.operation='DIFFERENCE';mod.solver='EXACT';mod.object=tool;bpy.ops.object.modifier_apply(modifier=mod.name);bpy.data.objects.remove(tool,do_unlink=True)
for name,(lo,hi,material) in BASE.items():
 o=bpy.data.objects[name];w=o.matrix_world.copy();iw=w.inverted();vs=[w@v.co for v in o.data.vertices];old0=[min(v[i] for v in vs)*1000 for i in range(3)];old1=[max(v[i] for v in vs)*1000 for i in range(3)]
 for v in o.data.vertices:
  xyz=w@v.co;v.co=iw@Vector([(lo[i]+(xyz[i]*1000-old0[i])*(hi[i]-lo[i])/(old1[i]-old0[i]))*.001 for i in range(3)])
 o.data.materials.clear();o.data.materials.append(mats[material]);o['retained_catalogue_component']=True;o['part_id']=name
for a,b in CAVITIES:cut(bpy.data.objects['Body'],a,b)
cut(bpy.data.objects['UpperDoor_-1'],*DISP_CUT)
for id,d in DOORS.items():
 o=bpy.data.objects.new(id,None);bpy.context.collection.objects.link(o);o.location=Vector(d['pivot_mm'])*.001;o['official_max_deg']=110;o['hidden_linkage']='reconstructed, not factory measurements'
 for name in d['baseline']:parent_keep(bpy.data.objects[name],o)
for id,d in DRAWERS.items():
 o=bpy.data.objects.new(id,None);bpy.context.collection.objects.link(o)
 for name in d.get('baseline',[]):parent_keep(bpy.data.objects[name],o)
for id,parent in [('tray_freezer_upper','drawer_freezer'),('folding_shelf',None),('mullion_fold','door_upper_left')]:
 o=bpy.data.objects.new(id,None);bpy.context.collection.objects.link(o)
 if id=='mullion_fold':o.location=Vector((-7,-286,886))*.001
 if parent:parent_keep(o,bpy.data.objects[parent])
def mesh(p):
 shape=p.get('shape');lo,hi=p['lo'],p['hi']
 if not shape:o=box(p['id'],lo,hi,p['bevel_mm'])
 else:
  pts=p['profile_mm'];verts=[]
  for bound in [lo,hi]:
   for a,b in pts:verts.append(tuple(v*.001 for v in ([a,bound[1],b] if shape=='profile_xz' else [bound[0],a,b] if shape=='profile_yz' else [a,b,bound[2]])))
  n=len(pts);faces=[tuple(reversed(range(n))),tuple(range(n,n*2))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
  data=bpy.data.meshes.new(p['id']);data.from_pydata(verts,[],faces);data.update();bm=bmesh.new();bm.from_mesh(data);bmesh.ops.recalc_face_normals(bm,faces=bm.faces);bm.to_mesh(data);bm.free();o=bpy.data.objects.new(p['id'],data);bpy.context.collection.objects.link(o)
  if p['bevel_mm']:mod=o.modifiers.new('Molded edge estimate','BEVEL');mod.width=p['bevel_mm']*.001;mod.segments=3;o.modifiers.new('Weighted normals','WEIGHTED_NORMAL')
 if p.get('cut'):cut(o,*p['cut'])
 o.data.materials.append(mats[p['material']]);o['part_id']=p['id']
 if p['parent']:parent_keep(o,bpy.data.objects[p['parent']])
for p in parts:mesh(p)
material_overrides={}
for p in parts:
 if p['id'].startswith('drawer_upper_') and p['id'].split('_')[-1] in ['floor','back','left','right']:
  material='liner' if '_fresh_' in p['id'] or p['id'].endswith(('_floor','_back')) else 'acrylic'
  o=bpy.data.objects[p['id']];o.data.materials.clear();o.data.materials.append(mats[material]);material_overrides[p['id']]=material
font=bpy.data.fonts.load('C:/Windows/Fonts/malgun.ttf');graphics=[]
def label(id,body,x,y,z,size,material='handle',parent=None):
 c=bpy.data.curves.new(id,'FONT');c.body=body;c.font=font;c.align_x='CENTER';c.size=size*.001;c.extrude=.00004;c.resolution_u=4;c.materials.append(mats[material]);o=bpy.data.objects.new(id,c);bpy.context.collection.objects.link(o);o.location=(x*.001,y*.001,z*.001);o.rotation_euler=(math.pi/2,0,0);o['detail_graphic']=True;graphics.append(id)
 if parent:parent_keep(o,bpy.data.objects[parent])
label('dispenser_digits','3°  -20°',-251,-354.6,1237,13,'liner','door_upper_left')
label('dispenser_options','정수  얼음   맞춤보관',-218,-354.6,1272,6,'liner','door_upper_left')
if not exterior:
 label('uv_filter_mark','UV청정탈취필터+',0,284,1511,8)
 label('ice_housing_mark','SpacePlus Ice System',-230,-155,1540,7,'metal','door_upper_left')
 for side,x in [('left',-204),('right',204)]:label('fresh_mark_'+side,'신선맞춤실',x,-149,945,7,'handle','drawer_upper_'+side+'_fresh')
scene=bpy.context.scene;scene.frame_start=1;scene.frame_end=61;scene.cycles.transmission_bounces=12;scene.cycles.transparent_max_bounces=16;bpy.context.preferences.edit.keyframe_new_interpolation_type='LINEAR'
ids=[*DOORS,*DRAWERS,'tray_freezer_upper','folding_shelf','mullion_fold'];closed={id:(bpy.data.objects[id].location.copy(),bpy.data.objects[id].rotation_euler.copy()) for id in ids}
def reset():
 for id,(loc,rot) in closed.items():bpy.data.objects[id].location=loc;bpy.data.objects[id].rotation_euler=rot
def setdoor(id,deg):
 d=DOORS[id];f=deg/110;s=math.sin(math.pi*f);o=bpy.data.objects[id];o.rotation_euler.z=math.radians(d['sign']*deg);o.location=closed[id][0]+Vector((-d['sign']*(d['inboard_peak_mm']*s+d['inboard_endpoint_mm']*f),-d['forward_peak_mm']*s,0))*.001
def track(o,name):
 a=o.animation_data.action;a.name=name+'__'+o.name;t=o.animation_data.nla_tracks.new();t.name=name;t.strips.new(name,1,a);t.mute=True;o.animation_data.action=None
for id in DOORS:
 o=bpy.data.objects[id]
 for f in range(61):setdoor(id,f/60*110);o.keyframe_insert(data_path='location',frame=f+1);o.keyframe_insert(data_path='rotation_euler',frame=f+1)
 track(o,id+'_open');reset()
for id,d in DRAWERS.items():
 o=bpy.data.objects[id]
 for f in [0,60]:
  o.location=Vector((0,-d['travel_mm']*.001*f/60,0));o.keyframe_insert(data_path='location',frame=f+1)
  if id=='drawer_freezer':
   tray=bpy.data.objects['tray_freezer_upper'];tray.location.y=TRAY['parent_compensation_mm']*.001*f/60;tray.keyframe_insert(data_path='location',frame=f+1)
 track(o,id+'_open')
 if id=='drawer_freezer':track(tray,id+'_open')
 reset()
o=bpy.data.objects['folding_shelf']
for f in [0,60]:o.location=Vector((0,.195*f/60,.008*f/60));o.keyframe_insert(data_path='location',frame=f+1)
track(o,'folding_shelf_slide');reset();o=bpy.data.objects['mullion_fold']
for f in range(61):o.rotation_euler.z=math.radians(min(f/60*110/25,1)*70);o.keyframe_insert(data_path='rotation_euler',frame=f+1)
track(o,'mullion_fold');reset()
def pose(name):
 reset()
 if name in ['open','doors-open']:
  for id in DOORS:setdoor(id,110)
  bpy.data.objects['mullion_fold'].rotation_euler.z=math.radians(70)
 if name in ['open','drawers-open']:
  for id in ['drawer_convertible','drawer_freezer']:bpy.data.objects[id].location.y=-DRAWERS[id]['travel_mm']*DRAWERS[id]['pose_fraction']*.001
  bpy.data.objects['tray_freezer_upper'].location.y=TRAY['parent_compensation_mm']*.001
 bpy.context.view_layer.update()
def export(name,anim=False):
 bpy.ops.export_scene.gltf(filepath=str(m/'web'/f'P606GBB092-{name}.glb'),export_format='GLB',export_extras=True,export_animations=anim,export_animation_mode='NLA_TRACKS',export_force_sampling=True,export_anim_slide_to_zero=True,export_apply=True,export_cameras=False,export_lights=False)
for name in (['closed'] if exterior else ['closed','open','doors-open','drawers-open']):pose(name);export(name)
pose('closed')
if not exterior:
 for o in bpy.data.objects:
  if o.animation_data:
   for t in o.animation_data.nla_tracks:t.mute=False
 export('interactive',True)
 for o in bpy.data.objects:
  if o.animation_data:
   for t in o.animation_data.nla_tracks:t.mute=True
pose('closed');bpy.ops.wm.save_as_mainfile(filepath=str(m/'source/v2/P606GBB092-v2.blend'))
for id,d in DOORS.items():
 o=bpy.data.objects[id];d['closed_position_glb_m']=[o.location.x,o.location.z,-o.location.y]
q={'sku':'P606GBB092.CKOR','stage':'closed_exterior_WIP' if exterior else 'full_photo_reconstruction','nominal_whd_mm':[914,1863,709],'without_rear_handle_whd_mm':[914,1863,698],'coordinate_system':'m Y-up +Zfront floor-center scale1','hinges':DOORS,'drawers':DRAWERS,'tray':TRAY,'parts':parts,'retained_catalogue_parts':BASE,'graphics':graphics,'mullion':{'node':'mullion_fold','fold_deg':70,'trigger_deg':25,'status':'reconstructed'},'folding_shelf':{'node':'folding_shelf','slide_mm':195,'lift_mm':8,'status':'reconstructed travel, manual36 direction'},'clip_count':10,'source_action_count':11,'assumptions':['Hidden Fit&Max pivots/path not factory measurements','All drawer and shelf travel/clearance values provisional','Undimensioned radius/depth/color photo estimates','P6161860 height excluded; exact P606 manual32 gives1863']}
q['opening_width_reference_mm']=1155
q['opening_width_reference_source']='Exact P606 manual32 I; reconstructed upper110 opening footprint, not factory linkage'
(m/'metadata/parts-motion.json').write_text(json.dumps(q,ensure_ascii=False,indent=2)+'\n','utf8')
(m/'metadata/materials.json').write_text(json.dumps({'basis':'Official P606 gallery01/03/04/05/06/11; photo-estimated linear colors','palette':MATERIALS,'assignment_overrides':material_overrides,'baked_lighting':False},indent=2)+'\n','utf8');print('P606_SAVED',q['stage'],len(parts),len(graphics),flush=True)
