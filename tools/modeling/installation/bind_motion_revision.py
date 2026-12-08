"""Bind actual versioned BLEND/GLBs to the existing contracts; preserve official gaps."""
from pathlib import Path
import json,hashlib
R=Path(__file__).resolve().parents[3];D=R/'docs/modeling/motion-self-collision-20261208/geometry-v3';OLD=R/'docs/modeling/installation-20261204';read=lambda p:json.loads(p.read_text('utf-8-sig'));sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,v):
 with p.open('w',encoding='utf8',newline='\n') as f:f.write(json.dumps(v,ensure_ascii=False,indent=2)+'\n')
plan=read(D/'revision-plan.json');reg=read(OLD/'registry.json')
for row in plan['models']:
 m=R/row['model_path'];proof=read(D/(row['sku']+'-blend.json'));c=next(c for c in reg['models'] if c['sku']==row['sku']);old=row['previous_registry'];mo=read(D/'before'/row['sku']/'parts-motion.json')
 assert sha(R/row['previous_source'])==row['previous_source_sha256'];assert sha(R/old['controller'])==row['previous_controller_sha256'];assert sha(m/old['asset'])==old['asset_sha256']
 for id,rev in row['hinges'].items():
  h=mo['hinges'][id];h['display_revision']=rev;h.setdefault('closed_position_glb_m',h.get('motion_path',{}).get('closed_position_glb_m'));assert h['closed_position_glb_m']
 mo['motion_usage'].update(revision=plan['revision'],purpose='photo-guided display reconstruction; not factory kinematics',installation_eligible=False,source_geometry_unchanged=True);write(m/'metadata/parts-motion.json',mo);write(m/'metadata/motion-v4.json',mo)
 wrapper=m/'integration/motion-v4-controller.mjs';text="// Six-model photo-guided display revision; original controller remains preserved.\nimport {"+old['factory']+" as createOriginal} from './"+Path(old['controller']).name+"';\nimport {createDisplayRevision} from '../../../../../tools/modeling/installation/reconstruct_g646_pose.mjs';\nexport function "+old['factory']+"(root,spec){return createDisplayRevision(root,spec,createOriginal);}\n";wrapper.write_text(text,'utf8')
 asset=next(x for x in proof['exports'] if '-inspection-v4.' in x['path']);c.update(asset=asset['path'],asset_sha256=asset['sha256'],controller=wrapper.relative_to(R).as_posix(),motion_revision=plan['revision'])
 contract=read(R/c['contract']);contract['asset_sha256']=c['asset_sha256'];contract['motion_geometry_revision']=plan['revision'];contract['physical_installation']='needs_verification';write(R/c['contract'],contract);c['contract_sha256']=sha(R/c['contract'])
 for f in ['metadata/site-requirements.json','metadata/clearance-coverage.json','metadata/motion-safety.json','metadata/motion-verification.json','metadata/inspection-shapes.json','metadata/inspection-values.json','metadata/installation-policy.json']:
  p=m/f;v=read(p)
  if v.get('asset_sha256')==old['asset_sha256']:v['asset_sha256']=c['asset_sha256']
  if 'contract_sha256' in v:v['contract_sha256']=c['contract_sha256']
  if f.endswith('motion-verification.json'):v.update(configured_full_extension='needs_verification',verification_complete=False,revision_pending_final_QA=True)
  write(p,v)
 inspection=read(m/'metadata/inspection-contract.json');inspection.update(asset=c['asset'],asset_sha256=c['asset_sha256'],controller_path=c['controller'],controller_sha256=sha(wrapper),motion_sha256=sha(m/'metadata/parts-motion.json'),controller_code_sha256_LF=hashlib.sha256(text.encode('utf8')).hexdigest(),motion_semantic_sha256=None,delivery_state='motion_v4_WIP_actual_source_and_GLBI_saved_QA_pending',physical_kinematics='needs_verification')
 inspection['editable_sources']['BLEND']=str(Path(proof['source']).relative_to(row['model_path'])).replace('\\','/');inspection['editable_source_sha256']={p:sha(m/p) for p in inspection['editable_sources'].values()};inspection['preservation'].update(geometry_material_animation_binary_unchanged=False,all_mesh_material_and_door_drawer_animations_preserved=False,closed_geometry_and_materials_preserved=True,door_animation_change=plan['revision'],previous_source_and_assets_preserved=True);write(m/'metadata/inspection-contract.json',inspection)
 manifest=read(m/'metadata/delivery-manifest.json');manifest.update(revision=plan['revision'],date='2026-12-08',latest_source_revision='v4-motion (CAD solids v3 retained)',interactive_asset=c['asset'],motion_revision=dict(plan='docs/modeling/motion-self-collision-20261208/geometry-v3/revision-plan.json',controller=c['controller'],source=proof['source'],closed_geometry_preserved=True,physical_kinematics='needs_verification',QA='WIP'))
 latest=[dict(path=p,bytes=(m/p).stat().st_size,sha256=sha(m/p)) for p in inspection['editable_sources'].values()]+proof['exports'];manifest['previous_final_files_preserved']=manifest['final_files'];manifest['final_files']=latest
 manifest['installation_layout']['contract']['sha256']=c['contract_sha256'];manifest['installation_layout']['site_requirements']['sha256']=sha(m/'metadata/site-requirements.json')
 for key,name in [('motion_safety','motion-safety.json'),('motion_verification','motion-verification.json'),('clearance_coverage','clearance-coverage.json')]:manifest[key]['sha256']=sha(m/'metadata'/name)
 write(m/'metadata/delivery-manifest.json',manifest)
 c['preserved_assets']=old['preserved_assets']+[dict(path=p['path'],sha256=p['sha256']) for p in latest if p['path'] not in {x['path'] for x in old['preserved_assets']}]
 print('BOUND_WIP_SOURCE_AND_GLB',row['sku'],c['asset_sha256'],flush=True)
reg['motion_last_updated']='2026-12-08';write(OLD/'registry.json',reg)
