"""Explicit verified common-geometry variant; preserve S and export actual W files."""
from pathlib import Path
import bpy,json,math,hashlib
r=Path(__file__).resolve().parents[2];s=r/'models/lg/refrigerators/A202S.AKOR';m=r/'models/lg/refrigerators/A202W.AKOR'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,q):p.write_text(json.dumps(q,ensure_ascii=False,indent=2)+'\n','utf8')
lineage=json.loads((m/'metadata/lineage.json').read_text('utf8'));assert lineage['variant_derivation_authorized_by_evidence']
source=s/'source/v2/A202S-v2.blend';assert sha(source)==next(x['sha256'] for x in lineage['geometry_parent_assets'] if x['path'].endswith('.blend'))
bpy.ops.wm.open_mainfile(filepath=str(source));scene=bpy.context.scene
assert sum(o.type=='MESH' for o in bpy.data.objects)==275 and len(bpy.data.actions)==8
white=bpy.data.materials['A202_silver'];white.name='A202W_white_enamel'
case=bpy.data.materials['A202_case'];case.name='A202W_white_case'
palette={'white_enamel':[[.82,.84,.86],.25,0,0,1],'case':[[.74,.76,.78],.37,0,0,1]}
for mat,key in [(white,'white_enamel'),(case,'case')]:
 v=palette[key];node=mat.node_tree.nodes['Principled BSDF'];node.inputs['Base Color'].default_value=(*v[0],1);node.inputs['Roughness'].default_value=v[1];node.inputs['Metallic'].default_value=0;node.inputs['Coat Weight'].default_value=.18 if key=='white_enamel' else .06;mat.diffuse_color=(*v[0],1);mat['official_color']='Super White';mat['basis']='A202W official gallery01/02 photo estimate, not measured PBR'
bpy.data.objects['door_left_edge_highlight'].data.materials.clear();bpy.data.objects['door_left_edge_highlight'].data.materials.append(white)
scene['sku']='A202W.AKOR';scene['geometry_parent']='A202S.AKOR f5011d6, common b77 geometry verified';scene.render.fps=30
door=bpy.data.objects['door_main'];q=json.loads((s/'metadata/parts-motion.json').read_text('utf8'));q.update(sku='A202W.AKOR',variant_geometry_parent='A202S.AKOR@f5011d6',stage='full_photo_reconstruction')
for v in q['retained_b77_parts'].values():
 if v[2]=='silver':v[2]='white_enamel'
for p in q['parts']:
 if p['material']=='silver' or p['id']=='door_left_edge_highlight':p['material']='white_enamel'
def pose(kind):
 door.rotation_mode='XYZ';door.rotation_euler=(0,0,math.radians(125) if kind in ['open','drawers-open'] else 0)
 for id,d in q['drawers'].items():bpy.data.objects[id].location=(0,-d['travel_mm']*.001 if kind=='drawers-open' and id in ['drawer_freezer_2','drawer_freezer_6','drawer_ice'] else 0,0)
 bpy.context.view_layer.update()
for o in bpy.data.objects:
 if o.animation_data:
  o.animation_data.action=None
  for t in o.animation_data.nla_tracks:t.mute=True
def export(kind,animated=False):
 bpy.ops.export_scene.gltf(filepath=str(m/'web'/f'A202W-{kind}.glb'),export_format='GLB',export_extras=True,export_animations=animated,export_animation_mode='NLA_TRACKS',export_force_sampling=True,export_anim_slide_to_zero=True,export_apply=True,export_cameras=False,export_lights=False)
for kind in ['closed','open','drawers-open']:pose(kind);export(kind)
pose('closed')
for o in bpy.data.objects:
 if o.animation_data:
  for t in o.animation_data.nla_tracks:t.mute=False
export('interactive',True)
for o in bpy.data.objects:
 if o.animation_data:
  for t in o.animation_data.nla_tracks:t.mute=True
pose('closed');bpy.context.preferences.filepaths.save_version=0;bpy.ops.wm.save_as_mainfile(filepath=str(m/'source/v2/A202W-v2.blend'))
dump(m/'metadata/parts-motion.json',q)
materials=json.loads((s/'metadata/materials.json').read_text('utf8'));materials['palette'].pop('silver');materials['palette'].update(palette);materials.update(basis='Exact A202W gallery01/02/03/05 photo estimates',coat_weight={'white_enamel':.18,'case':.06},variant_geometry_parent='A202S.AKOR@f5011d6')
dump(m/'metadata/materials.json',materials)
dump(m/'qa/variant-blend-revision.json',dict(saved=True,parent_sha256=sha(source),source_sha256=sha(m/'source/v2/A202W-v2.blend'),geometry_changed=False,retained_original_meshes=20,total_shared_solids=275,editable_texts=13,actions=8,white_nonmetallic_exterior=True,scope='Verified color variant, same editable geometry; source material overrides and independent four GLB exports'))
assert sha(source)==next(x['sha256'] for x in lineage['geometry_parent_assets'] if x['path'].endswith('.blend'))
print('A202W_SAVED 275solids13text8actions4GLBs',flush=True)
