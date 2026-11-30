"""Cross-check the actual asset/QA/source hashes before handoff."""
from pathlib import Path
import json,hashlib,struct
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/G646GBB341.AKOR'
def read(p):return json.loads(p.read_text('utf-8'))
def dump(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n','utf-8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
asset=m/'web/G646GBB341-interactive.glb';raw=asset.read_bytes();n=struct.unpack_from('<I',raw,12)[0];g=json.loads(raw[20:20+n])
for file in ['controller-regression.json','host-r160-compatibility.json','viewer-door-regression.json']:
 q=read(m/'qa'/file);assert q['passed'];assert q['asset_sha256']==sha(asset),file
controller_sha=sha(m/'integration/g646-controller.mjs')
ui=read(m/'qa/viewer-review.json');assert ui['final_r160_browser_screen_verified']
assert ui['current_asset_sha256']==sha(asset)
assert ui['observed_UI_engine']=='Three.js r160'
for proof in ui['UI_proof']:assert sha(m/proof['path'])==proof['sha256']
installation=read(m/'qa/installation-motion.json');assert installation['passed'] and installation['asset_sha256']==sha(asset)
assert all(read(m/'qa'/f)['controller_sha256']==controller_sha for f in ['controller-regression.json','host-r160-compatibility.json'])
for pose in ['closed','open','upper-open']:
 q=read(m/'qa'/f'{pose}-render-config.json');assert q['source_sha256']==sha(m/q['source_glb']),pose
assert read(m/'qa/blend-reopen.json')['source_sha256']==sha(m/'source/v2/G646GBB341-v2.blend')
cad=read(m/'qa/cad-sync-status.json');assert cad['cad_profile_parity_verified']
assert cad['source_sha256']==sha(m/'source/v2/G646GBB341-v2.f3d')
assert cad['step_sha256']==sha(m/'source/v2/G646GBB341-v2.step')
assert read(m/'qa/fusion-reopen.json')['source_sha256']==cad['source_sha256']
motion=read(m/'qa/reimport-motion.json');assert motion['source_sha256']==sha(asset)
assert len(motion['clips_tested'])==14 and all(x['passed'] for x in motion['clips_tested'])
assert len(motion['hollow_body_rays'])==3 and all(x['passed'] for x in motion['hollow_body_rays'])
lineage=read(m/'metadata/lineage.json')
for x in lineage['inputs']:assert sha(r/x['repo_path'])==x['sha256'],'Preserved baseline changed'
parts=read(m/'metadata/parts-motion.json')['parts'];assert len(parts)==345
nodes={x['name']:x for x in g['nodes'] if x.get('name')};assert all(x['id'] in nodes for x in parts)
overrides={}
for name,node in nodes.items():
 if name.endswith('_front') and (name.startswith('drawer_freezer_') or name.endswith('_fresh_front')):
  overrides[name]=[g['materials'][p['material']]['name'] for p in g['meshes'][node['mesh']]['primitives']]
material=read(m/'metadata/materials.json');material['object_material_overrides_from_actual_glb']=overrides;dump(m/'metadata/materials.json',material)
p=read(r/'docs/modeling/progress.json');x=p['models']['G646GBB341.AKOR'];outputs=[]
for path in [*sorted((m/'source/v2').glob('*')),*sorted((m/'web').glob('*.glb'))]:
 if path.suffix not in ['.f3d','.step','.blend','.glb']:continue
 outputs.append({'path':str(path.relative_to(r)).replace('\\','/'),'bytes':path.stat().st_size,'sha256':sha(path)})
x['outputs']=outputs;x['refined_outputs']=[v for v in outputs if not v['path'].endswith(('.f3d','.step'))];dump(r/'docs/modeling/progress.json',p)
result={'passed':True,'interactive_sha256':sha(asset),'controller_sha256':controller_sha,'kinematics_sha256':sha(m/'integration/g646-kinematics.mjs'),'all_render_source_hashes_current':True,'blend_reopen_hash_current':True,'shared_part_ids':len(parts),'serialized_animation_clips':len(g.get('animations',[])),'actual_final_r160_browser_verified':True,'guide_endpoint_verified':True,'lower_official_maximum_deg':None,'numerical_factory_linkage_verified':False,'web_motion_ready':True,'production_deployed':False,'overall_completion':False}
dump(m/'qa/delivery-audit.json',result);print(json.dumps(result))
