"""Bind actual versioned BLEND/GLBs to the existing contracts; preserve official gaps."""
from pathlib import Path
import json,hashlib,os
R=Path(__file__).resolve().parents[3];folder=os.environ.get('MOTION_PLAN_DIR','geometry-v3');assert folder in ['geometry-v3','geometry-v4'];D=R/'docs/modeling/motion-self-collision-20261208'/folder;OLD=R/'docs/modeling/installation-20261204';read=lambda p:json.loads(p.read_text('utf-8-sig'));sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,v):
 with p.open('w',encoding='utf8',newline='\n') as f:f.write(json.dumps(v,ensure_ascii=False,indent=2)+'\n')
plan=read(D/'revision-plan.json');reg=read(OLD/'registry.json')
for row in plan['models']:
 m=R/row['model_path'];proof=read(D/(row['sku']+'-blend.json'));c=next(c for c in reg['models'] if c['sku']==row['sku']);prior_preserved=list(c['preserved_assets']);old=row['previous_registry'];mo=read(D/'before'/row['sku']/'parts-motion.json')
 assert sha(R/row['previous_source'])==row['previous_source_sha256'];assert sha(R/old['controller'])==row['previous_controller_sha256'];assert sha(m/old['asset'])==old['asset_sha256']
 for id,rev in row['hinges'].items():
  h=mo['hinges'][id];h['reference_pose' if folder=='geometry-v4' else 'display_revision']=rev;h.setdefault('closed_position_glb_m',h.get('motion_path',{}).get('closed_position_glb_m'));assert h['closed_position_glb_m']
  if folder=='geometry-v4':
   previous=h['max_deg'];h['max_deg']=rev['limits']['software_max_deg'];h['pose_deg']=rev['limits']['photo_pose_estimate_deg'];h['photo_pose_deg']=h['pose_deg'];h['previous_temporary_max_deg']=previous if h.get('official_max_deg') is None else None;h['range_status']='official limit preserved; reference path estimated' if h.get('official_max_deg') is not None else f"visualization temporary {h['max_deg']} degrees; official maximum unconfirmed";h.setdefault('evidence',{}).update(path_verified=False,installation_eligible=False,pivot_category='visualization_estimate')
 
 if proof.get('render_fix'):mo['graphics_revision']=proof['render_fix']
 mo.setdefault('motion_usage',{}).update(revision=plan['revision'],purpose='photo-guided display reconstruction; not factory kinematics',installation_eligible=False,source_geometry_unchanged=not bool(proof.get('render_fix')),active_path='hinge.reference_pose; prior formula retained only for preserved original controller' if folder=='geometry-v4' else 'hinge.display_revision');write(m/'metadata/parts-motion.json',mo);write(m/'metadata/motion-v4.json',mo)
 helper='createReferencePoseController' if folder=='geometry-v4' else 'createDisplayRevision';module='reference-pose.mjs' if folder=='geometry-v4' else 'reconstruct_g646_pose.mjs'
 wrapper=m/'integration/motion-v4-controller.mjs';text="// Per-SKU photo-guided display revision; original controller remains preserved.\nimport {"+old['factory']+" as createOriginal} from './"+Path(old['controller']).name+"';\nimport {"+helper+"} from '../../../../../tools/modeling/installation/"+module+"';\nexport function "+old['factory']+"(root,spec){return "+helper+"(root,spec,createOriginal);}\n";wrapper.write_text(text,encoding='utf8',newline=chr(10))
 asset=next(x for x in proof['exports'] if '-inspection-v4' in x['path']);c.update(asset=asset['path'],asset_sha256=asset['sha256'],controller=wrapper.relative_to(R).as_posix(),motion_revision=plan['revision'])
 contract=read(R/c['contract']);contract['asset_sha256']=c['asset_sha256'];contract['motion_geometry_revision']=plan['revision'];contract['physical_installation']='needs_verification';write(R/c['contract'],contract);c['contract_sha256']=sha(R/c['contract'])
 for f in ['metadata/site-requirements.json','metadata/clearance-coverage.json','metadata/motion-safety.json','metadata/motion-verification.json','metadata/inspection-shapes.json','metadata/inspection-values.json','metadata/installation-policy.json']:
  p=m/f;v=read(p)
  if 'asset_sha256' in v:v['asset_sha256']=c['asset_sha256']
  if 'contract_sha256' in v:v['contract_sha256']=c['contract_sha256']
  if f.endswith('motion-verification.json'):v.update(configured_full_extension='needs_verification',verification_complete=False,revision_pending_final_QA=True)
  write(p,v)
 inspection=read(m/'metadata/inspection-contract.json');inspection.update(asset=c['asset'],asset_sha256=c['asset_sha256'],controller_path=c['controller'],controller_sha256=sha(wrapper),motion_sha256=sha(m/'metadata/parts-motion.json'),controller_code_sha256_LF=hashlib.sha256(text.encode('utf8')).hexdigest(),motion_semantic_sha256=None,delivery_state='motion_v4_WIP_actual_source_and_GLBI_saved_QA_pending',physical_kinematics='needs_verification')
 inspection['editable_sources']['BLEND']=str(Path(proof['source']).relative_to(row['model_path'])).replace('\\','/');inspection['editable_source_sha256']={p:sha(m/p) for p in inspection['editable_sources'].values()};inspection['preservation'].update(geometry_material_animation_binary_unchanged=False,all_mesh_material_and_door_drawer_animations_preserved=False,closed_geometry_and_materials_preserved=not bool(proof.get('render_fix')),closed_nominal_envelope_preserved=True,graphics_revision=proof.get('render_fix'),door_animation_change=plan['revision'],previous_source_and_assets_preserved=True)
 for id,h in mo['hinges'].items():
  if id in inspection.get('door_limits',{}):inspection['door_limits'][id].update(official_max_deg=h.get('official_max_deg'),software_max_deg=h['max_deg'],photo_pose_deg=h.get('pose_deg',h['max_deg']),physical_path_verified=False,axis_category='reconstructed_visualization')
 write(m/'metadata/inspection-contract.json',inspection)
 manifest=read(m/'metadata/delivery-manifest.json');manifest.update(revision=plan['revision'],date='2026-12-08',latest_source_revision='v4-motion (CAD solids v3 retained)',interactive_asset=c['asset'],motion_revision=dict(plan=(D/'revision-plan.json').relative_to(R).as_posix(),controller=c['controller'],source=proof['source'],closed_geometry_preserved=not bool(proof.get('render_fix')),closed_nominal_envelope_preserved=True,graphics_revision=proof.get('render_fix'),physical_kinematics='needs_verification',QA='WIP'))
 latest=[dict(path=p,bytes=(m/p).stat().st_size,sha256=sha(m/p)) for p in inspection['editable_sources'].values()]+proof['exports'];manifest['previous_final_files_preserved']=list({p['path']:p for p in manifest.get('previous_final_files_preserved',[])+manifest['final_files']}.values());manifest['final_files']=latest
 manifest['installation_layout']['contract']['sha256']=c['contract_sha256'];manifest['installation_layout']['site_requirements']['sha256']=sha(m/'metadata/site-requirements.json')
 for key,name in [('motion_safety','motion-safety.json'),('motion_verification','motion-verification.json'),('clearance_coverage','clearance-coverage.json')]:manifest[key]['sha256']=sha(m/'metadata'/name)
 write(m/'metadata/delivery-manifest.json',manifest)
 c['preserved_assets']=list({p['path']:p for p in prior_preserved+old['preserved_assets']+[dict(path=p['path'],sha256=p['sha256']) for p in latest]}.values())
 print('BOUND_WIP_SOURCE_AND_GLB',row['sku'],c['asset_sha256'],flush=True)
reg['motion_last_updated']='2026-12-08';write(OLD/'registry.json',reg)
