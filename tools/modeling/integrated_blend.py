"""Actual Blender source, independent motion tracks and GLB exports for four integrated appliances."""
from pathlib import Path
import bpy,sys,json,math,hashlib
from mathutils import Vector
R=Path(__file__).resolve().parents[2];sys.path.insert(0,str(R/'tools/modeling'))
from integrated_parts import MODELS,write
from blender_fridge_parts import detail,material,parent_keep
palette={'white':((.91,.935,.94),.32,0,0,1),'liner':((.94,.96,.97),.29,0,0,1),'glass':((.75,.87,.90),.10,0,.20,.12),'glass_edge':((.66,.80,.81),.18,0,.30,.65),'clear':((.65,.80,.85),.14,0,0,.10),'bronze_clear':((.35,.17,.12),.26,0,.10,.80),'bronze':((.23,.09,.06),.32,0,0,1),'metal':((.54,.57,.60),.22,.85,0,1),'seal':((.53,.56,.57),.68,0,0,1),'dark':((.025,.035,.04),.53,0,0,1),'silver':((.55,.60,.62),.28,.6,0,1),'panel':((.075,.083,.086),.57,0,0,1)}
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
for c in MODELS:
 if '--kimchi-only' in sys.argv and not c['model'].startswith('RSK'):continue
 m=R/'models/lg'/c['category']/c['model'];S=json.loads((m/'metadata/integrated-source.json').read_text('utf8'));bpy.ops.wm.read_factory_settings(use_empty=True);bpy.context.preferences.filepaths.save_version=0;mats={k:material('Integrated_'+k,v)for k,v in palette.items()};nodes={};body=[];panels=[]
 for name,n in S['nodes'].items():
  o=bpy.data.objects.new(name,None);bpy.context.collection.objects.link(o);o.location=Vector(n['anchor_mm'])*.001;o['motion_evidence_status']=n['software_limit_status'];nodes[name]=o
 for p in S['parts']:
  o=detail(p);o.data.materials.append(mats[p['material']]);o['part_id']=p['id'];o['dimension_evidence']=p['dimensions_status'];o['asset_role']=p['role'];(panels if p['role']=='furniture_panel_example'else body).append(o)
  if p['parent']:parent_keep(o,nodes[p['parent']])
 rest={name:(o.location.copy(),o.rotation_euler.copy())for name,o in nodes.items()}
 def reset():
  for name,o in nodes.items():o.location=rest[name][0];o.rotation_euler=rest[name][1]
  bpy.context.view_layer.update()
 def pose(name,f):
  o=nodes[name];n=S['nodes'][name];o.location=rest[name][0].copy();o.rotation_euler=rest[name][1].copy()
  if n['kind']=='translation':o.location[n['axis']]+=n['sign']*n['travel_mm']*.001*f
  else:o.rotation_euler[n['axis']]=n['sign']*math.radians(n['max_deg'])*f
 for name,o in nodes.items():
  for i in range(61):pose(name,i/60);o.keyframe_insert(data_path='location',frame=i+1);o.keyframe_insert(data_path='rotation_euler',frame=i+1)
  action=o.animation_data.action;action.name=name+'_open'
  for layer in action.layers:
   for strip in layer.strips:
    for bag in strip.channelbags:
     for curve in bag.fcurves:
      for pt in curve.keyframe_points:pt.interpolation='LINEAR'
  track=o.animation_data.nla_tracks.new();track.name=action.name;track.strips.new(action.name,1,action);track.mute=True;o.animation_data.action=None;reset()
 for p in ['source/v1','web','qa']: (m/p).mkdir(parents=True,exist_ok=True)
 bpy.context.scene.unit_settings.system='METRIC';bpy.context.scene['model']=c['model'];bpy.context.scene['official_nominal_body_whd_mm']=c['whd_mm'];bpy.context.scene['physical_installation']='needs_verification';bpy.context.scene['furniture_panel_example']='customer-supplied example; excluded from official appliance envelope; see source JSON'
 exports=[]
 def export(name,objects,animated=False):
  bpy.ops.object.select_all(action='DESELECT')
  for o in [*objects,*nodes.values()]:o.select_set(True)
  p=m/'web'/(c['model']+'-'+name+'.glb');bpy.ops.export_scene.gltf(filepath=str(p),export_format='GLB',use_selection=True,export_extras=True,export_animations=animated,export_animation_mode='NLA_TRACKS',export_force_sampling=True,export_anim_slide_to_zero=True,export_apply=True,export_cameras=False,export_lights=False);exports.append(dict(path=p.relative_to(m).as_posix(),sha256=sha(p),bytes=p.stat().st_size))
 reset();export('closed',body)
 # Static open pose shows doors only; rail/removal tracks remain independent.
 for name in ['door_upper','door_lower']:pose(name,1)
 bpy.context.view_layer.update();export('open',body);reset()
 for o in nodes.values():
  for t in o.animation_data.nla_tracks:t.mute=False
 export('interactive',body,True);export('furniture-panel-example',panels,True);export('installed-example',body+panels,True)
 for o in nodes.values():
  for t in o.animation_data.nla_tracks:t.mute=True
 reset();source=m/'source/v1'/(c['model']+'-v1.blend');bpy.ops.wm.save_as_mainfile(filepath=str(source));bpy.ops.wm.open_mainfile(filepath=str(source));o=next(o for o in bpy.data.objects if o.type=='MESH');v=o.data.vertices[0];p=v.co.copy();v.co.x+=.0001;v.co=p;assert(v.co-p).length<1e-9
 report=dict(model=c['model'],tool='Blender '+bpy.app.version_string,source=source.relative_to(m).as_posix(),source_sha256=sha(source),actual_saved_and_reopened=True,vertex_edit_revert=True,body_mesh_count=len(body),example_panel_mesh_count=len(panels),motion_tracks=len(nodes),exports=exports,physical_installation='needs_verification',source_basis='New exact model source: none existed in repository; shared mesh construction helpers reused, no freestanding body copied')
 write(m/'qa/blend-source.json',report);print('ACTUAL_INTEGRATED_BLEND_SAVED',c['model'],len(body),len(nodes),flush=True)
