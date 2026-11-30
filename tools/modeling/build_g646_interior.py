"""Continue the saved exterior BLEND. Never regenerate from legacy catalog."""
from pathlib import Path
import bpy, math, json, sys, importlib.util
from mathutils import Vector
REPO=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(Path(__file__).parent))
from g646_parts import PARTS,CAVITIES,DOORS,DRAWERS,MOTION_CONTRACT
MODEL=REPO/'models/lg/refrigerators/G646GBB341.AKOR'
SOURCE=MODEL/'source/v2/G646GBB341-v2.blend'
bpy.ops.wm.open_mainfile(filepath=str(SOURCE))
if bpy.data.objects.get('door_upper_left'): raise RuntimeError('Interior already present; edit current source instead of appending duplicates')
def material(name,color,rough=.35,metal=0,trans=0):
 m=bpy.data.materials.get(name) or bpy.data.materials.new(name); m.use_nodes=True
 n=m.node_tree.nodes.get('Principled BSDF'); n.inputs['Base Color'].default_value=(*color,1)
 n.inputs['Roughness'].default_value=rough; n.inputs['Metallic'].default_value=metal
 n.inputs['Transmission Weight'].default_value=trans; n.inputs['IOR'].default_value=1.46
 return m
MATS={
 'liner':material('liner_ivory',(.76,.79,.80),.27),
 'smoke':material('smoked_clear_drawer',(.21,.245,.28),.13,0,.7),
 'frosted':material('freezer_translucent',(.46,.51,.56),.22,0,.60),
 'basket':material('clear_smoke_basket',(.36,.40,.44),.12,0,.85),
 'glass':material('shelf_glass',(.66,.75,.77),.09,0,.96),
 'metal':material('silver_trim',(.42,.46,.49),.22,.68),
 'gasket':material('flexible_gasket',(.018,.022,.025),.65),
 'handle':material('dark_handle_insert',(.04,.05,.06),.35),
 'vent':material('vent_shadow',(.018,.022,.026),.55),
 'screen':material('control_screen',(.025,.04,.045),.16),
 'lamp':material('interior_led',(.82,.91,1),.25)}
MATS['lamp'].node_tree.nodes['Principled BSDF'].inputs['Emission Color'].default_value=(.82,.91,1,1)
MATS['lamp'].node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value=3
def empty(name,loc):
 o=bpy.data.objects.new(name,None); bpy.context.collection.objects.link(o); o.location=Vector(loc)*.001; o['part_id']=name; bpy.context.view_layer.update(); return o
nodes={}
for id,d in DOORS.items():
 o=empty(id,d['pivot_mm']); nodes[id]=o
 o['motion_type']='hinge_reconstruction'; o['pose_degrees']=d['pose_deg']; o['official_max_degrees']=d['official_max_deg'] if d['official_max_deg'] is not None else 'unconfirmed'; o['range_status']=d['range_status']
 for name in d['baseline']:
  child=bpy.data.objects[name]; world=child.matrix_world.copy(); child.parent=o; child.matrix_world=world
for id in DRAWERS: nodes[id]=empty(id,[0,0,0])
nodes['mullion_fold']=empty('mullion_fold',[-9,-285,887]); world=nodes['mullion_fold'].matrix_world.copy(); nodes['mullion_fold'].parent=nodes['door_upper_left']; nodes['mullion_fold'].matrix_world=world
def box(name,lo,hi,mat=None,parent=None,bevel=.8):
 a,b=Vector(lo)*.001,Vector(hi)*.001
 bpy.ops.mesh.primitive_cube_add(size=1,location=(a+b)*.5); o=bpy.context.object; o.name=name; o.data.name=name; o.dimensions=b-a
 bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
 if mat: o.data.materials.append(mat)
 if bevel:
  mod=o.modifiers.new('edge radius estimate','BEVEL'); mod.width=bevel*.001; mod.segments=3
  o.modifiers.new('weighted surface normal','WEIGHTED_NORMAL')
 if parent:
  world=o.matrix_world.copy(); o.parent=parent; o.matrix_world=world
 o['part_id']=name; o['source']='gallery03/05 + shared manual pp12-14; reconstructed depth/radius'
 return o
body=bpy.data.objects['BodyCase']
for lo,hi in CAVITIES:
 tool=box('TEMP_CUT',lo,hi,bevel=0); bpy.context.view_layer.objects.active=body
 mod=body.modifiers.new('Open compartment','BOOLEAN'); mod.operation='DIFFERENCE'; mod.solver='EXACT'; mod.object=tool
 bpy.ops.object.modifier_apply(modifier=mod.name); bpy.data.objects.remove(tool,do_unlink=True)
for p in PARTS: box(p['id'],p['lo'],p['hi'],MATS[p['material']],nodes.get(p['parent']),p['bevel_mm'])
# Each moving node has its own exported NLA track, ready for independent control.
scene=bpy.context.scene; scene.render.fps=30; scene.frame_start=1; scene.frame_end=31
def track(obj,name,prop,closed,opened):
 setattr(obj,prop,closed); obj.keyframe_insert(data_path=prop,frame=1)
 setattr(obj,prop,opened); obj.keyframe_insert(data_path=prop,frame=31)
 action=obj.animation_data.action; action.name=name
 tr=obj.animation_data.nla_tracks.new(); tr.name=name; tr.strips.new(name,1,action)
 obj.animation_data.action=None
 setattr(obj,prop,closed)
for id,d in DOORS.items(): track(nodes[id],id+'_open','rotation_euler',(0,0,0),(0,0,math.radians(d['pose_deg']*d['sign'])))
for id,d in DRAWERS.items(): track(nodes[id],id+'_pull','location',(0,0,0),(0,-d['travel_mm']*.001,0))
track(nodes['mullion_fold'],'mullion_fold','rotation_euler',(0,0,0),(0,0,math.radians(65)))
for tr in nodes['mullion_fold'].animation_data.nla_tracks: tr.mute=True
def mute_tracks():
 for obj in nodes.values():
  if obj.animation_data:
   for tr in obj.animation_data.nla_tracks: tr.mute=True
def pose(name):
 mute_tracks()
 for id,d in DOORS.items(): nodes[id].rotation_euler.z=math.radians(d['pose_deg']*d['sign']) if name=='open' or name=='upper-open' and 'upper' in id else 0
 for id in DRAWERS: nodes[id].location.y=0
 nodes['mullion_fold'].rotation_euler.z=math.radians(65) if name in ['open','upper-open'] else 0
 scene.frame_set(1); bpy.context.view_layer.update()
def export(name,animated=False):
 bpy.ops.export_scene.gltf(filepath=str(MODEL/'web'/f'G646GBB341-{name}.glb'),export_format='GLB',export_extras=True,export_animations=animated,export_animation_mode='NLA_TRACKS',export_cameras=False,export_lights=False,export_force_sampling=True)
for p in ['closed','open','upper-open']:
 pose(p); export(p)
pose('closed')
for obj in nodes.values():
 if obj.animation_data:
  for tr in obj.animation_data.nla_tracks: tr.mute=False
export('interactive',True)
pose('closed'); bpy.ops.wm.save_as_mainfile(filepath=str(SOURCE))
manifest={'sku':'G646GBB341.AKOR','coordinate_system':{'CAD':'mm Z-up -Y-front','BLEND':'m Z-up -Y-front','GLB':'m Y-up +Z-front','origin':'floor center','scale':1},'hinges':DOORS,'drawers':DRAWERS,'parts':PARTS,'knockon':{'pane':'knockon_glass','light_mesh':'upper_ceiling_light','double_knock_toggle':True,'auto_off_seconds':10,'source':'manual p16','implementation':'viewer toggles emissive material; transparent physical glass retained'},'hinge_status':'Single-axis display reconstruction; not an official maximum or a validated Zero Clearance mechanism','mullion':{'node':'mullion_fold','parent':'door_upper_left','fold_deg':65,'status':'reconstructed; viewer auto-folds with left door'},'all_ranges_are_reconstruction_estimates':True}
manifest.update(motion_contract=MOTION_CONTRACT,all_ranges_are_reconstruction_estimates=False,hinge_status='Upper angular limit110 is official; lower software limit110 is provisional. Single-axis display path is not validated Zero Clearance kinematics.')
(MODEL/'metadata/parts-motion.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n','utf-8')
print('INTERIOR_SAVED',len(PARTS),'new editable primitives;',len(DOORS),'doors',len(DRAWERS),'drawers')
