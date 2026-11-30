"""Calibrate actual saved M876 PBR materials and re-export all poses.
Linear colors are estimated from LG gallery01/05/09/11, not colorimetry.
"""
from pathlib import Path
import bpy,json,math,sys
r=Path(__file__).resolve().parents[2];sys.path.insert(0,str(Path(__file__).parent))
from m876_parts import DOORS
m=r/'models/lg/refrigerators/M876GBB582.AKOR';source=m/'source/v2/M876GBB582-v2.blend'
bpy.ops.wm.open_mainfile(filepath=str(source))
values={
 'upper_finish':((.70,.68,.64),.23,0,0,1,1.46),
 'lower_finish':((.70,.68,.64),.23,0,0,1,1.46),
 'case_finish':((.012,.014,.017),.42,.05,0,1,1.46),
 'case_detail':((.012,.014,.017),.42,.05,0,1,1.46),
 'knockon_border':((.003,.0035,.004),.105,0,0,1,1.46),
 'knock_glass':((.9,.94,.97),.005,0,1,1,1.45),
 'liner':((.86,.88,.885),.29,0,0,1,1.46),
 'metal_back':((.65,.67,.69),.32,.4,0,1,1.46),
 'metal':((.30,.34,.37),.22,.52,0,1,1.46),
 'clear_bin':((.9,.94,.97),.008,0,1,1,1.45),
 'clear_edge':((.09,.12,.15),.13,0,.35,.65,1.45),
 'glass':((.89,.94,.95),.015,0,.98,.42,1.46),
 'gasket':((.008,.010,.012),.69,0,0,1,1.46),
 'handle':((.022,.028,.035),.26,0,0,1,1.46),
 'light':((.88,.94,1),.24,0,0,1,1.46),
 'drawer_clear':((.60,.65,.69),.10,0,.65,.68,1.38)}
v=bpy.data.materials.get('drawer_clear') or bpy.data.materials.new('drawer_clear');v.use_nodes=True
for o in bpy.data.objects:
 if o.type=='MESH' and o.name.startswith('drawer_') and o.name.endswith('_front'):
  o.data.materials.clear();o.data.materials.append(v)
report=[]
for name,(col,rough,metal,trans,alpha,ior) in values.items():
 mat=bpy.data.materials[name];n=mat.node_tree.nodes.get('Principled BSDF');n.inputs['Base Color'].default_value=(*col,1)
 for key,val in [('Roughness',rough),('Metallic',metal),('Transmission Weight',trans),('Alpha',alpha),('IOR',ior)]:n.inputs[key].default_value=val
 n.inputs['Specular IOR Level'].default_value=.22 if name in ['knockon_border','case_finish'] else .5
 if alpha<1:mat.surface_render_method='BLENDED'
 if name=='light':n.inputs['Emission Strength'].default_value=3
 mat.diffuse_color=(*col,alpha);report.append(dict(material=name,linear_color=col,roughness=rough,metallic=metal,transmission=trans,alpha=alpha,ior=ior))
bpy.context.scene.cycles.transmission_bounces=12;bpy.context.scene.cycles.transparent_max_bounces=16
for o in bpy.data.objects:
 if o.animation_data:
  for t in o.animation_data.nla_tracks:t.mute=True
def pose(kind):
 for id,d in DOORS.items():
  deg=d['pose_deg'] if kind=='open' and not id.startswith('door_magic') or kind=='magic-open' and id=='door_magic_right' else 0
  bpy.data.objects[id].rotation_euler=(0,0,math.radians(d['sign']*deg))
 bpy.data.objects['mullion_fold'].rotation_euler=(0,0,math.radians(70) if kind=='open' else 0);bpy.context.view_layer.update()
def export(kind,animated=False):
 bpy.ops.export_scene.gltf(filepath=str(m/'web'/f'M876GBB582-{kind}.glb'),export_format='GLB',export_extras=True,export_animations=animated,export_animation_mode='NLA_TRACKS',export_force_sampling=True,export_cameras=False,export_lights=False,export_apply=True)
for kind in ['closed','open','magic-open']:pose(kind);export(kind)
pose('closed')
for o in bpy.data.objects:
 if o.animation_data:
  for t in o.animation_data.nla_tracks:t.mute=False
export('interactive',True)
for o in bpy.data.objects:
 if o.animation_data:
  for t in o.animation_data.nla_tracks:t.mute=True
pose('closed');bpy.ops.wm.save_as_mainfile(filepath=str(source))
(m/'metadata/materials.json').write_text(json.dumps({'basis':'Official LG M876 gallery01/05/09/11; photo estimates, not measured RGB','materials':report,'assignment_overrides':{'drawer_*_front':'drawer_clear'},'requirements':['Preserve glTF PBR/transmission and per-mesh materials','Provide neutral lighting/environment; avoid a single override color','Transparent shells need correct depthWrite handling in r160']},indent=2)+'\n','utf-8')
print('M876_MATERIALS_SAVED',len(report),flush=True)
