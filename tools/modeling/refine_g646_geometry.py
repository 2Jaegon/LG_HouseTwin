"""Replace only the modeled interior/detail work parts; retain b36 exterior/rig.
This script continues the actual v2 BLEND and keeps stable IDs and parents.
"""
from pathlib import Path
import bpy,bmesh,json,sys,math
from mathutils import Vector,Matrix
repo=Path(__file__).resolve().parents[2];sys.path.insert(0,str(Path(__file__).parent))
from g646_parts import PARTS
m=repo/'models/lg/refrigerators/G646GBB341.AKOR';source=m/'source/v2/G646GBB341-v2.blend'
bpy.ops.wm.open_mainfile(filepath=str(source))
manifest=json.loads((m/'metadata/parts-motion.json').read_text('utf-8'))
for o in bpy.data.objects:
 if o.animation_data:
  for t in o.animation_data.nla_tracks:t.mute=True
for id in manifest['hinges']:bpy.data.objects[id].rotation_euler=(0,0,0)
bpy.data.objects['mullion_fold'].rotation_euler=(0,0,0);bpy.context.view_layer.update()
old_ids={p['id'] for p in manifest['parts']}
old_ids.update(o.name for o in bpy.data.objects if o.get('detail_graphic'))
for id in old_ids:
 if id in bpy.data.objects:bpy.data.objects.remove(bpy.data.objects[id],do_unlink=True)
matnames={'liner':'liner_ivory','smoke':'smoked_clear_drawer','frosted':'freezer_translucent','basket':'clear_smoke_basket','glass':'shelf_glass','metal':'silver_trim','gasket':'flexible_gasket','handle':'dark_handle_insert','vent':'vent_shadow','screen':'control_screen','lamp':'interior_led','dark_case':'case_finish'}
edge=bpy.data.materials.get('clear_edge') or bpy.data.materials.new('clear_edge');edge.use_nodes=True
n=edge.node_tree.nodes.get('Principled BSDF');n.inputs['Base Color'].default_value=(.09,.12,.15,1);n.inputs['Roughness'].default_value=.13;n.inputs['Alpha'].default_value=.77;n.inputs['Transmission Weight'].default_value=.35
edge.surface_render_method='BLENDED';matnames['clear_edge']='clear_edge'
def mesh(p):
 lo,hi=p['lo'],p['hi'];shape=p.get('shape')
 if shape:
  profile=p['profile_mm'];v=[]
  for side in [0,1]:
   for a,b in profile:
    xyz=[a,(lo if side==0 else hi)[1],b] if shape=='profile_xz' else [(lo if side==0 else hi)[0],a,b] if shape=='profile_yz' else [a,b,(lo if side==0 else hi)[2]]
    v.append(tuple(t*.001 for t in xyz))
  count=len(profile);faces=[tuple(reversed(range(count))),tuple(range(count,2*count))]
  faces += [(i,(i+1)%count,(i+1)%count+count,i+count) for i in range(count)]
  data=bpy.data.meshes.new(p['id']);data.from_pydata(v,[],faces);data.update()
  bm=bmesh.new();bm.from_mesh(data);bmesh.ops.recalc_face_normals(bm,faces=bm.faces);bm.to_mesh(data);bm.free()
  o=bpy.data.objects.new(p['id'],data);bpy.context.collection.objects.link(o)
 else:
  a,b=Vector(lo)*.001,Vector(hi)*.001
  bpy.ops.mesh.primitive_cube_add(size=1,location=(a+b)*.5);o=bpy.context.object;o.name=p['id'];o.data.name=p['id'];o.dimensions=b-a
  bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
 if p['bevel_mm']:
  mod=o.modifiers.new('Rounded molded edge','BEVEL');mod.width=p['bevel_mm']*.001;mod.segments=4
  mod=o.modifiers.new('Surface normals','WEIGHTED_NORMAL')
 o.data.materials.append(bpy.data.materials[matnames[p['material']]])
 if p['parent']:
  bpy.context.view_layer.update();world=o.matrix_world.copy();o.parent=bpy.data.objects[p['parent']];o.matrix_world=world
 o['part_id']=p['id'];o['source']='G646 official gallery03/05; profile radii/depth reconstructed'
 return o
for p in PARTS:mesh(p)
# Graphic inscriptions are editable text in BLEND and mesh outlines in GLB.
# CAD solid profiles remain linked separately; do not claim manufacturing marks.
font=bpy.data.fonts.load('C:/Windows/Fonts/malgun.ttf')
def text(id,body,x,y,z,size,parent=None):
 curve=bpy.data.curves.new(id,'FONT');curve.body=body;curve.font=font;curve.align_x='CENTER';curve.size=size*.001;curve.extrude=.00008;curve.resolution_u=6
 o=bpy.data.objects.new(id,curve);bpy.context.collection.objects.link(o);o.location=(x*.001,y*.001,z*.001);o.rotation_euler=(math.pi/2,0,0);curve.materials.append(bpy.data.materials['dark_handle_insert']);o['part_id']=id;o['detail_graphic']=True
 if parent:
  bpy.context.view_layer.update();world=o.matrix_world.copy();o.parent=bpy.data.objects[parent];o.matrix_world=world
text('uv_filter_mark','UV청정탈취필터+',0,258,1477,8)
for side,x in [('left',-200),('right',200)]:text('fresh_mark_'+side,'신선맞춤실',x,-155,951,6,'drawer_upper_'+side+'_fresh')
manifest['parts']=PARTS;manifest['detail_revision']='photo-profile-r3';manifest['blender_only_graphics']=['uv_filter_mark','fresh_mark_left','fresh_mark_right']
(m/'metadata/parts-motion.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n','utf-8')
bpy.ops.wm.save_as_mainfile(filepath=str(source));print('PROFILE_REFINEMENT_SAVED',len(PARTS),'shared parts')
