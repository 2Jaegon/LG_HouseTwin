"""Refine the existing saved BLEND's photograph-based materials; no new model.
Colors are linear shader inputs estimated from official photographs, not measured.
"""
from pathlib import Path
import bpy,json
repo=Path(__file__).resolve().parents[2]
m=repo/'models/lg/refrigerators/G646GBB341.AKOR'
source=m/'source/v2/G646GBB341-v2.blend'
bpy.ops.wm.open_mainfile(filepath=str(source))
# name: linear color, roughness, metal, transmission, alpha, IOR
values={
 'door_finish':((.70,.664,.607),.24,0,0,1,1.46),
 'case_finish':((.015,.017,.021),.42,0,0,1,1.46),
 'knock_frame':((.003,.0035,.004),.105,0,0,1,1.46),
 'knock_glass':((.9,.94,.97),.005,0,1,1,1.45),
 'liner_ivory':((.86,.88,.885),.29,0,0,1,1.46),
 'clear_smoke_basket':((.9,.94,.97),.005,0,1,1,1.45),
 'smoked_clear_drawer':((.075,.09,.11),.10,0,.20,.92,1.25),
 'freezer_translucent':((.78,.82,.86),.10,0,.25,.30,1.22),
 'fresh_satin_front':((.57,.59,.61),.27,.28,0,1,1.46),
 'freezer_front_frosted':((.30,.34,.38),.18,0,.18,.84,1.38),
 'clear_edge':((.09,.12,.15),.13,0,.35,.77,1.45),
 'shelf_glass':((.89,.94,.95),.015,0,.98,.42,1.46),
 'silver_trim':((.24,.28,.31),.22,.52,0,1,1.46),
 'flexible_gasket':((.008,.010,.012),.69,0,0,1,1.46),
 'dark_handle_insert':((.022,.028,.035),.26,0,0,1,1.46),
 'interior_led':((.88,.94,1),.24,0,0,1,1.46)}
report=[]
fresh=bpy.data.materials.get('fresh_satin_front') or bpy.data.materials.new('fresh_satin_front');fresh.use_nodes=True
freezer=bpy.data.materials.get('freezer_front_frosted') or bpy.data.materials.new('freezer_front_frosted');freezer.use_nodes=True
for obj in bpy.data.objects:
 if obj.name.startswith('drawer_upper_') and obj.name.endswith('_fresh_front'):
  obj.data.materials.clear();obj.data.materials.append(fresh)
 if obj.name.startswith('drawer_freezer_') and obj.name.endswith('_front'):
  obj.data.materials.clear();obj.data.materials.append(freezer)
for name,(color,rough,metal,trans,alpha,ior) in values.items():
 mat=bpy.data.materials.get(name)
 if not mat:continue
 bsdf=mat.node_tree.nodes.get('Principled BSDF')
 bsdf.inputs['Base Color'].default_value=(*color,1)
 for key,val in [('Roughness',rough),('Metallic',metal),('Transmission Weight',trans),('Alpha',alpha),('IOR',ior)]:bsdf.inputs[key].default_value=val
 bsdf.inputs['Specular IOR Level'].default_value=.22 if name in ['knock_frame','case_finish'] else .5
 if alpha<1:mat.surface_render_method='BLENDED'
 if name=='interior_led':bsdf.inputs['Emission Strength'].default_value=4
 mat.diffuse_color=(*color,alpha)
 report.append({'material':name,'linear_base_color':list(color),'roughness':rough,'metallic':metal,'transmission':trans,'alpha':alpha,'ior':ior})
scene=bpy.context.scene;scene.cycles.transmission_bounces=12;scene.cycles.transparent_max_bounces=16
bpy.ops.wm.save_as_mainfile(filepath=str(source))
(m/'metadata/materials.json').write_text(json.dumps({'basis':'official gallery01/03/05/06; photograph estimates, not measured RGB','materials':report,'web_requirements':['Preserve original PBR materials','Enable transparent rendering and leave depthWrite false for blended clear shells','Supply neutral environment/lighting; do not replace every mesh material with a single product color']},indent=2)+'\n','utf-8')
print('REFINED_EXISTING_MATERIALS',len(report))
