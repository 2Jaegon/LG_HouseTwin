"""Explicit verified common-geometry white variant; never overwrite S assets."""
from pathlib import Path
import bpy,json,math,hashlib
r=Path(__file__).resolve().parents[2];s=r/'models/lg/refrigerators/B053S14.AKOR';m=r/'models/lg/refrigerators/B053W14.AKOR'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,q):p.write_text(json.dumps(q,ensure_ascii=False,indent=2)+'\n','utf8')
lineage=json.loads((m/'metadata/lineage.json').read_text('utf8'));assert lineage['variant_derivation_authorized_by_evidence'];source=s/'source/v2/B053S14-v2.blend';digest=sha(source);assert digest==next(x['sha256'] for x in lineage['geometry_parent_assets'] if x['path'].endswith('.blend'))
bpy.ops.wm.open_mainfile(filepath=str(source));assert sum(o.type=='MESH' for o in bpy.data.objects)==99 and len(bpy.data.actions)==1
palette={'white_enamel':[[.82,.84,.86],.25,0,0,1],'case':[[.74,.76,.78],.37,0,0,1],'trim':[[.76,.78,.80],.30,0,0,1]}
for old,key in [('silver','white_enamel'),('case','case'),('trim','trim')]:
 mat=bpy.data.materials['B053_'+old];mat.name='B053W_'+key;v=palette[key];n=mat.node_tree.nodes['Principled BSDF'];n.inputs['Base Color'].default_value=(*v[0],1);n.inputs['Roughness'].default_value=v[1];n.inputs['Metallic'].default_value=0;n.inputs['Coat Weight'].default_value=.18 if key=='white_enamel' else .06;mat.diffuse_color=(*v[0],1);mat['official_color']='Super White';mat['basis']='Exact W gallery photo estimate, not measured PBR'
scene=bpy.context.scene;scene['sku']='B053W14.AKOR';scene['geometry_parent']='B053S14.AKOR@ac52ed9 verified common color-batch03 geometry';door=bpy.data.objects['door_main'];q=json.loads((s/'metadata/parts-motion.json').read_text('utf8'));q.update(sku='B053W14.AKOR',variant_geometry_parent='B053S14.AKOR@ac52ed9')
for v in q['retained_original_parts'].values():
 if v[2]=='silver':v[2]='white_enamel'
for p in q['parts']:
 if p['material']=='silver':p['material']='white_enamel'
q['assumptions'].append('Explicit common-geometry white color variant; own W references/QA, no independent geometry rebuild claimed')
for o in bpy.data.objects:
 if o.animation_data:
  o.animation_data.action=None
  for t in o.animation_data.nla_tracks:t.mute=True
def pose(kind):door.rotation_mode='XYZ';door.rotation_euler=(0,0,math.radians(150) if kind=='open' else 0);bpy.context.view_layer.update()
def export(kind,animated=False):bpy.ops.export_scene.gltf(filepath=str(m/'web'/f'B053W14-{kind}.glb'),export_format='GLB',export_extras=True,export_animations=animated,export_animation_mode='NLA_TRACKS',export_force_sampling=True,export_anim_slide_to_zero=True,export_apply=True,export_cameras=False,export_lights=False)
for kind in ['closed','open']:pose(kind);export(kind)
pose('closed')
for t in door.animation_data.nla_tracks:t.mute=False
export('interactive',True)
for t in door.animation_data.nla_tracks:t.mute=True
pose('closed');bpy.context.preferences.filepaths.save_version=0;bpy.ops.wm.save_as_mainfile(filepath=str(m/'source/v2/B053W14-v2.blend'));dump(m/'metadata/parts-motion.json',q)
materials=json.loads((s/'metadata/materials.json').read_text('utf8'));materials['palette'].pop('silver');materials['palette'].update(palette);materials.update(basis='Exact B053W14 gallery02/03/04/06 photo estimates',coat_weight={'white_enamel':.18,'case':.06,'trim':.06},variant_geometry_parent='B053S14.AKOR@ac52ed9');dump(m/'metadata/materials.json',materials)
dump(m/'qa/variant-blend-revision.json',dict(saved=True,parent_sha256=digest,source_sha256=sha(m/'source/v2/B053W14-v2.blend'),geometry_changed=False,shared_solids=99,editable_texts=6,actions=1,GLB_exports=3,white_nonmetallic_exterior=True))
assert sha(source)==digest;print('B053W_SAVED 99solids6texts1clip3GLBs',flush=True)
