"""Revise the preserved b125 source: real openings, interior and nested doors."""
from pathlib import Path
import bpy,bmesh,math,json,sys
from mathutils import Vector,Matrix
r=Path(__file__).resolve().parents[2];sys.path.insert(0,str(Path(__file__).parent))
from m876_parts import PARTS,DOORS,DRAWERS,CAVITIES,MATERIALS
m=r/'models/lg/refrigerators/M876GBB582.AKOR';bpy.ops.wm.open_mainfile(filepath=str(m/'source/baseline/M876-KnockOn-AutoIce.blend'))
for o in list(bpy.data.objects):
 if o.type!='MESH':bpy.data.objects.remove(o,do_unlink=True)
def mat(name,color,rough=.3,metal=0,trans=0,alpha=1):
 v=bpy.data.materials.get(name) or bpy.data.materials.new(name);v.use_nodes=True;n=v.node_tree.nodes.get('Principled BSDF');n.inputs['Base Color'].default_value=(*color,1);n.inputs['Roughness'].default_value=rough;n.inputs['Metallic'].default_value=metal;n.inputs['Transmission Weight'].default_value=trans;n.inputs['Alpha'].default_value=alpha;n.inputs['IOR'].default_value=1.45;v.diffuse_color=(*color,alpha)
 if alpha<1:v.surface_render_method='DITHERED'
 if name=='light':n.inputs['Emission Color'].default_value=(*color,1);n.inputs['Emission Strength'].default_value=2
 return v
mats={k:mat(k,*v) for k,v in MATERIALS.items()}
for name in ['upper_finish','lower_finish']:mat(name,[.72,.704,.666],.23)
mat('case_finish',[.022,.026,.031],.4,.2);mat('knockon_border',[.008,.010,.013],.16,.1)
def parent_keep(o,parent):
 bpy.context.view_layer.update();world=o.matrix_world.copy();o.parent=parent;o.matrix_parent_inverse=Matrix.Identity(4);o.matrix_basis=parent.matrix_world.inverted()@world
def box(name,lo,hi,material=None,parent=None,bevel=.7):
 a=Vector(lo)*.001;b=Vector(hi)*.001;bpy.ops.mesh.primitive_cube_add(size=1,location=(a+b)*.5);o=bpy.context.object;o.name=name;o.dimensions=b-a;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
 if material:o.data.materials.append(material)
 if bevel:
  mod=o.modifiers.new('Edge radius estimate','BEVEL');mod.width=bevel*.001;mod.segments=3;o.modifiers.new('Weighted normals','WEIGHTED_NORMAL')
 if parent:parent_keep(o,parent)
 o['part_id']=name;return o
def cut(o,lo,hi):
 tool=box('TEMP_CUT',lo,hi,bevel=0);bpy.context.view_layer.objects.active=o;mod=o.modifiers.new('Reference opening','BOOLEAN');mod.operation='DIFFERENCE';mod.solver='EXACT';mod.object=tool;bpy.ops.object.modifier_apply(modifier=mod.name);bpy.data.objects.remove(tool,do_unlink=True)
for name,old0,old1,new0,new1 in [('BodyCase',27,1740,27,1836),('TopCap',1740,1856,1836,1856)]:
 for v in bpy.data.objects[name].data.vertices:v.co.z=(new0+(v.co.z*1000-old0)*(new1-new0)/(old1-old0))*.001
for lo,hi in CAVITIES:cut(bpy.data.objects['BodyCase'],lo,hi)
for name,x0,x1 in [('Upper-1Frame',-448,-11),('Upper1Frame',11,448)]:
 cut(bpy.data.objects[name],[-480,-480,850],[480,-425,1870])
 cut(bpy.data.objects[name],[x0,-480,879],[x1,-325,1785])
cut(bpy.data.objects['Upper1Panel'],[86,-480,1020],[371,-420,1690])
bpy.data.objects.remove(bpy.data.objects['KnockOnWindowOff'],do_unlink=True)
for id,d in DOORS.items():
 o=bpy.data.objects.new(id,None);bpy.context.collection.objects.link(o);o.location=Vector(d['pivot_mm'])*.001;o['part_id']=id;o['official_max_degrees']=d['official_max_deg'] if d['official_max_deg'] is not None else 'unconfirmed';o['software_cap_degrees']=d['max_deg'];o['range_status']=d['range_status'];bpy.context.view_layer.update()
 if d['parent']:parent_keep(o,bpy.data.objects[d['parent']])
 for name in d['baseline']:parent_keep(bpy.data.objects[name],o)
for id in DRAWERS:
 o=bpy.data.objects.new(id,None);bpy.context.collection.objects.link(o);o['part_id']=id
fold=bpy.data.objects.new('mullion_fold',None);bpy.context.collection.objects.link(fold);fold.location=Vector((-8,-350,889))*.001;parent_keep(fold,bpy.data.objects['door_upper_left'])
def part_mesh(p):
 if not p.get('shape'):return box(p['id'],p['lo'],p['hi'],mats[p['material']],bpy.data.objects.get(p['parent']) if p['parent'] else None,p['bevel_mm'])
 lo,hi=p['lo'],p['hi'];shape=p['shape'];profile=p['profile_mm'];vertices=[]
 for bound in [lo,hi]:
  for a,b in profile:
   xyz=[a,bound[1],b] if shape=='profile_xz' else [bound[0],a,b] if shape=='profile_yz' else [a,b,bound[2]]
   vertices.append(tuple(v*.001 for v in xyz))
 count=len(profile);faces=[tuple(reversed(range(count))),tuple(range(count,count*2))]+[(i,(i+1)%count,(i+1)%count+count,i+count) for i in range(count)]
 data=bpy.data.meshes.new(p['id']);data.from_pydata(vertices,[],faces);data.update();bm=bmesh.new();bm.from_mesh(data);bmesh.ops.recalc_face_normals(bm,faces=bm.faces);bm.to_mesh(data);bm.free()
 o=bpy.data.objects.new(p['id'],data);bpy.context.collection.objects.link(o);o.data.materials.append(mats[p['material']]);o['part_id']=p['id']
 if p['bevel_mm']:
  mod=o.modifiers.new('Molded edge estimate','BEVEL');mod.width=p['bevel_mm']*.001;mod.segments=3;o.modifiers.new('Weighted normals','WEIGHTED_NORMAL')
 if p['parent']:parent_keep(o,bpy.data.objects[p['parent']])
 return o
for p in PARTS:part_mesh(p)
# Editable inscriptions are visual graphics, not dimensional CAD solids.
font=bpy.data.fonts.load('C:/Windows/Fonts/malgun.ttf');graphics=[]
def label(id,body,x,y,z,size,material='handle',parent=None):
 curve=bpy.data.curves.new(id,'FONT');curve.body=body;curve.font=font;curve.align_x='CENTER';curve.size=size*.001;curve.extrude=.00004;curve.resolution_u=4
 o=bpy.data.objects.new(id,curve);bpy.context.collection.objects.link(o);o.location=(x*.001,y*.001,z*.001);o.rotation_euler=(math.pi/2,0,0);curve.materials.append(mats[material]);o['detail_graphic']=True;graphics.append(id)
 if parent:parent_keep(o,bpy.data.objects[parent])
label('uv_filter_mark','UV청정탈취필터+',0,351,1633,8)
label('control_lg_mark','LG',-280,-361,1811,13,'liner')
label('control_digits','3°  -18°',177,-361,1810,9,'liner')
label('control_options','냉장  냉동  특급냉동',-30,-361,1817,5,'liner')
label('fresh_mark_left','신선맞춤실',-204,-187,1000,7,parent='drawer_upper_left_lower')
label('fresh_mark_right','신선야채실',204,-187,1058,7,parent='drawer_upper_right_fresh')
scene=bpy.context.scene;scene.frame_start=1;scene.frame_end=61;bpy.context.preferences.edit.keyframe_new_interpolation_type='LINEAR'
closed={id:(bpy.data.objects[id].location.copy(),bpy.data.objects[id].rotation_euler.copy()) for id in [*DOORS,*DRAWERS,'mullion_fold']}
def track(o,name,path,start,end):
 setattr(o,path,start);o.keyframe_insert(data_path=path,frame=1);setattr(o,path,end);o.keyframe_insert(data_path=path,frame=61);action=o.animation_data.action;action.name=name;t=o.animation_data.nla_tracks.new();t.name=name;t.strips.new(name,1,action);t.mute=True;o.animation_data.action=None;setattr(o,path,start)
for id,d in DOORS.items():track(bpy.data.objects[id],id+'_open','rotation_euler',Vector((0,0,0)),Vector((0,0,math.radians(d['sign']*d['max_deg']))))
for id,d in DRAWERS.items():track(bpy.data.objects[id],id+'_pull','location',Vector((0,0,0)),Vector((0,-d['travel_mm']*.001,0)))
for frame in range(1,62):
 fold.rotation_euler.z=math.radians(min((frame-1)/60*135/25,1)*70);fold.keyframe_insert(data_path='rotation_euler',frame=frame)
action=fold.animation_data.action;action.name='mullion_fold';t=fold.animation_data.nla_tracks.new();t.name='mullion_fold';t.strips.new('mullion_fold',1,action);t.mute=True;fold.animation_data.action=None;fold.rotation_euler=(0,0,0)
def pose(name):
 for id,(loc,rot) in closed.items():o=bpy.data.objects[id];o.location=loc;o.rotation_euler=rot
 for id,d in DOORS.items():
  deg=d['pose_deg'] if name=='open' and not id.startswith('door_magic') or name=='magic-open' and id=='door_magic_right' else 0
  bpy.data.objects[id].rotation_euler.z=math.radians(d['sign']*deg)
 fold.rotation_euler.z=math.radians(70) if name=='open' else 0;bpy.context.view_layer.update()
def export(name,animated=False):bpy.ops.export_scene.gltf(filepath=str(m/'web'/f'M876GBB582-{name}.glb'),export_format='GLB',export_extras=True,export_animations=animated,export_animation_mode='NLA_TRACKS',export_force_sampling=True,export_cameras=False,export_lights=False,export_apply=True)
for name in ['closed','open','magic-open']:pose(name);export(name)
pose('closed')
for o in bpy.data.objects:
 if o.animation_data:
  for t in o.animation_data.nla_tracks:t.mute=False
export('interactive',True)
for o in bpy.data.objects:
 if o.animation_data:
  for t in o.animation_data.nla_tracks:t.mute=True
pose('closed');bpy.ops.wm.save_as_mainfile(filepath=str(m/'source/v2/M876GBB582-v2.blend'))
for id,d in DOORS.items():
 o=bpy.data.objects[id];d['closed_position_glb_m']=[o.location.x,o.location.z,-o.location.y]
spec={'sku':'M876GBB582.AKOR','installation_type':'freestanding','nominal_whd_mm':[914,1860,918],'coordinate_system':'GLB m Y-up +Z-front floor-center scale1','hinges':DOORS,'drawers':DRAWERS,'parts':PARTS,'blender_only_graphics':graphics,'detail_revision':'photo-profile-r3','mullion':{'node':'mullion_fold','parent':'door_upper_left','fold_deg':70,'status':'reconstructed'},'knockon':{'pane':'knockon_glass','light_mesh':'upper_ceiling_light','auto_off_seconds':10},'scope':'Photo reconstruction; hidden hinge coordinates, lower/outer stops, edge radii and damping unverified','case_top_drop_mm':24,'case_top_drop_status':'photo-estimated correction from baseline120mm; not factory dimension'}
(m/'metadata/parts-motion.json').write_text(json.dumps(spec,ensure_ascii=False,indent=2)+'\n','utf-8');print('M876_REVISED',len(PARTS),'shared parts;6doors,9drawers and16clips')

