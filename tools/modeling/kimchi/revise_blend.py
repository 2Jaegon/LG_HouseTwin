"""Actually open each preserved BLEND, continue mesh/materials/motion, save and export real GLBs."""
from pathlib import Path
import sys,math,json,bpy,hashlib
from mathutils import Vector,Matrix
R=Path(__file__).resolve().parents[3];sys.path.insert(0,str(Path(__file__).parent));sys.path.insert(0,str(R/'tools/modeling'))
from parts import build
from intake import read,write,sha,D
from blender_fridge_parts import box,detail,subtract,parent_keep,fit_existing,material
exterior='--exterior' in sys.argv
selection=read(D/'selection.json')['models'];only=sys.argv[sys.argv.index('--sku')+1] if '--sku' in sys.argv else None

def sample(n,v):
 p=Vector(n['anchor_mm'])*.001;r=Vector((0,0,0))
 if n['kind']=='translation':p[n['axis']]+=n['sign']*n['travel_mm']*v*.001
 else:
  a=math.radians(n['max_deg'])*v;r[n['axis']]=a*n['sign']
  if n.get('compound_visualization'):p.x-=n['sign']*.012*math.sin(a/2);p.y-=.018*math.sin(a)
 return p,r

for item in selection:
 if only and item['sku']!=only:continue
 S=build(item['sku']);m=S.M;C=S.C;file=m/'source/v1'/(C['model']+'-v1.blend');prior=file if not exterior and file.exists() else next((m/'source/baseline').glob('*.blend'));bpy.ops.wm.open_mainfile(filepath=str(prior));base_ids=set(S.BASE)
 color=(.90,.875,.83) if '베이지' in C['color'] else (.91,.92,.90) if '화이트' in C['color'] else (.47,.49,.51)
 if '럭스 실버' in C['color']:color=(.63,.61,.56)
 elif C['color']=='오브제컬렉션 실버':color=(.64,.67,.69)
 metal=C['finish']=='스테인리스' or C['model'].startswith(('K220','K225'));rough=.2 if C['finish']=='글라스' else .31 if metal else .4
 palette={'front':(color,rough,.7 if metal else .04,0,1),'case':((.032,.037,.043),.42,.15,0,1),'liner':((.89,.91,.91),.3,0,0,1),'dark':((.06,.075,.08),.4,0,0,1),'metal':((.50,.55,.57),.32,.75,0,1),'rail':((.32,.37,.39),.25,.6,0,1),'glass':((.78,.91,.94),.07,0,.84,.36),'clear':((.69,.79,.81),.13,0,.55,.28),'kimchi':((.21,.14,.125),.21,0,.25,.75),'lid':((.13,.105,.10),.3,0,0,1),'gasket':((.018,.02,.021),.76,0,0,1),'light':((.97,.99,1),.3,0,0,1)}
 if S.CHEST and C['model'].startswith('K'):palette['case']=(color,.38,.55 if metal else .08,0,1)
 mats={name:material('Kimchi_'+name,value) for name,value in palette.items()}
 for o in bpy.data.objects:
  if o.type=='MESH' and o.name in base_ids:
   fit_existing(o,*S.BASE[o.name]);old=o.data.materials[0].name if len(o.data.materials) else ''
   retained=old.split('Kimchi_',1)[1].split('.')[0] if old.startswith('Kimchi_') else None
   mat=retained if retained in mats else 'front' if any(x in old for x in ['door_finish','upper_finish','lower_finish','front_finish','lid_finish']) else 'gasket' if any(x in old for x in ['gasket','foot_black']) else 'rail' if any(x in old for x in ['hinge','handle_trim']) else 'liner' if 'control' in old and not C['model'].startswith('K220') else 'dark' if 'control' in old else 'case'
   if old=='control_mark':mat='liner' if C['model'].startswith('K220') else 'rail'
   if o.name.startswith('ChestControlMark'):mat='liner' if C['model'].startswith('K220') else 'rail'
   o.data.materials.clear();o.data.materials.append(mats[mat]);o['sku']=C['sku'];o['retained_original_id']=o.name
 nodes={}
 for name,n in S.NODES.items():
  o=bpy.data.objects.get(name)
  if not o:o=bpy.data.objects.new(name,None);bpy.context.collection.objects.link(o)
  if o.animation_data:o.animation_data_clear()
  o.location=sample(n,0)[0];o.rotation_euler=(0,0,0);o['motion_status']=n['software_limit_status'];nodes[name]=o
 for name,parent in S.PARENTS.items():
  if parent and bpy.data.objects[name].parent!=nodes[parent]:parent_keep(bpy.data.objects[name],nodes[parent])
 for a in list(bpy.data.actions):
  if a.users==0 and a.name.split('.')[0] in {name+'_open' for name in nodes}:bpy.data.actions.remove(a)
 if not exterior:
  expected_detail_ids={p['id'] for p in S.PARTS}
  for old in list(bpy.data.objects):
   if old.get('source_category')=='visualization_estimate' and old.name not in expected_detail_ids and old.name not in S.BASE:bpy.data.objects.remove(old,do_unlink=True)
  for name,holes in S.CUTS.items():
   for a,b in holes:subtract(bpy.data.objects[name],box('_temporary_cavity',a,b))
  for p in S.PARTS:
   o=bpy.data.objects.get(p['id'])
   if o:fit_existing(o,p['lo'],p['hi']);o.data.materials.clear()
   else:o=detail(p)
   o.data.materials.append(mats[p['material']]);o['sku']=C['sku'];o['source_category']='visualization_estimate';o['accessory']=bool(p.get('accessory'));o['container_id']=p.get('container_id','')
   if p['parent']:parent_keep(o,nodes[p['parent']])
  # Light surface is a real separate material, without embedding official photos.
  n=mats['light'].node_tree.nodes.get('Principled BSDF');n.inputs['Emission Color'].default_value=(.85,.93,1,1);n.inputs['Emission Strength'].default_value=.6
 rest={name:(o.location.copy(),o.rotation_euler.copy()) for name,o in nodes.items()}
 def reset():
  for name,o in nodes.items():o.location=rest[name][0];o.rotation_euler=rest[name][1]
  bpy.context.view_layer.update()
 if not exterior:
  for name,o in nodes.items():
   for i in range(61):p,r=sample(S.NODES[name],i/60);o.location=p;o.rotation_euler=r;o.keyframe_insert(data_path='location',frame=i+1);o.keyframe_insert(data_path='rotation_euler',frame=i+1)
   action=o.animation_data.action;action.name=name+'_open'
   for layer in action.layers:
    for strip in layer.strips:
     for bag in strip.channelbags:
      for curve in bag.fcurves:
       for point in curve.keyframe_points:point.interpolation='LINEAR'
   track=o.animation_data.nla_tracks.new();track.name=action.name;track.strips.new(action.name,1,action);track.mute=True;o.animation_data.action=None
   reset()
 bpy.context.scene.unit_settings.system='METRIC';bpy.context.scene.unit_settings.scale_length=1;bpy.context.scene['sku']=C['sku'];bpy.context.preferences.filepaths.save_version=0
 def export(name,animated=False):bpy.ops.export_scene.gltf(filepath=str(m/'web'/(C['model']+'-'+name+'.glb')),export_format='GLB',export_extras=True,export_animations=animated,export_animation_mode='NLA_TRACKS',export_force_sampling=True,export_anim_slide_to_zero=True,export_apply=True,export_cameras=False,export_lights=False)
 reset();export('closed')
 if not exterior:
  for name,o in nodes.items():p,r=sample(S.NODES[name],1);o.location=p;o.rotation_euler=r
  bpy.context.view_layer.update();export('open');reset()
  for o in nodes.values():
   for track in o.animation_data.nla_tracks:track.mute=False
  export('interactive',True)
  for o in nodes.values():
   for track in o.animation_data.nla_tracks:track.mute=True
 reset();bpy.ops.wm.save_as_mainfile(filepath=str(file));bpy.ops.wm.open_mainfile(filepath=str(file))
 assert all(bpy.data.objects.get(name) for name in S.BASE)
 editable=next(o for o in bpy.data.objects if o.type=='MESH');v=editable.data.vertices[0];xyz=v.co.copy();v.co.x+=.0001;v.co=xyz;assert (v.co-xyz).length<1e-9
 write(m/'qa/blend-source.json',dict(sku=C['sku'],actual_Blender_version=bpy.app.version_string,opened_preserved_source=str(prior),saved=str(file.relative_to(m)),reopened=True,vertex_edit_revert=True,retained_original_objects=len(S.BASE),new_parts=0 if exterior else len(S.PARTS),actual_use=['material finishing','mesh continuation','cavity boolean cuts' if not exterior else 'closed exterior fit','separate part hierarchy','animation clips' if not exterior else 'no animations yet','actual GLB export'],stage='closed_exterior_WIP' if exterior else 'interior_motion_revision',source_sha256=sha(file),scene_meshes=sum(o.type=='MESH' for o in bpy.data.objects)))
 if not exterior:write(m/'metadata/parts-motion.json',dict(sku=C['sku'],nodes=S.NODES,parts=[dict(p,node=p['id']) for p in S.PARTS],container_count=S.CONTAINER_COUNT,units='m',up='Y',front='+Z',origin='floor_center',parts_coordinate_system=dict(units='mm',up='Z',front='-Y'),units_note='Parts lo/hi/profile and node anchors/axes are authored CAD coordinates; serialized GLB clips and inspection-shapes are m/Y-up/+Z-front.',installation_verdict='needs_verification',actual_physical_path_verified=False,controller_source='Serialized actual GLB clips; same clips used in viewer and conservative sweep',asset='web/'+C['model']+'-interactive.glb',asset_sha256=sha(m/'web'/(C['model']+'-interactive.glb')),clip_count=len(S.NODES),all_hidden_shapes_and_materials_estimated=True))
 print('KIMCHI_SAVED',C['sku'],'exterior' if exterior else 'interior',flush=True)
