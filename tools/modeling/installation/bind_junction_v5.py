"""Activate only the three reviewed junction revisions; keep all old binaries."""
from pathlib import Path
import json,hashlib
R=Path(__file__).resolve().parents[3];D=R/'docs/modeling/motion-self-collision-20261208/junction-v5-20261209';OLD=R/'docs/modeling/installation-20261204'
read=lambda p:json.loads(p.read_text('utf-8-sig'));sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
plan=read(D/'revision-plan.json');reg=read(OLD/'registry.json')
for row in plan['models']:
 old=row['registry'];c=next(x for x in reg['models']if x['sku']==old['sku']);m=R/c['model_path'];proof=read(D/(c['sku']+'-blend.json'));assert sha(R/row['source'])==row['source_sha256'];assert sha(m/old['asset'])==old['asset_sha256']
 mo=read(D/'before'/c['sku']/'parts-motion.json');before_angles={id:(h['max_deg'],h.get('official_max_deg'))for id,h in mo['hinges'].items()};drawers=json.loads(json.dumps(mo['drawers']))
 for id,v in row.get('reference_pose_updates',{}).items():mo['hinges'][id]['reference_pose'].update(v)
 for h in mo['hinges'].values():
  if h.get('reference_pose'):h['reference_pose']['junction_revision']=plan['revision'];h['reference_pose']['physical_path_verified']=False;h['reference_pose']['installation_eligible']=False
 bounds={p['name']:p['after_glb_bounds_mm']for p in proof['changed_meshes']}
 for part in mo.get('parts',[]):
  if part.get('id')in bounds:
   b=bounds[part['id']];part.update(lo=[b[0],-b[5],b[1]],hi=[b[3],-b[2],b[4]],junction_geometry_status='visualization estimate from existing source aperture; not manufacturer dimensions')
 mo['graphics_revision']=dict(revision=plan['revision'],previous=mo.get('graphics_revision'),modified_meshes=list(bounds),factory_internal_dimensions_verified=False)
 mo['junction_revision']=dict(revision=plan['revision'],plan=(D/'revision-plan.json').relative_to(R).as_posix(),source_proof=(D/(c['sku']+'-blend.json')).relative_to(R).as_posix(),reparent=row.get('reparent',{}),physical_installation='needs_verification')
 mo.setdefault('motion_usage',{}).update(revision=plan['revision'],source_geometry_unchanged=False,purpose='photo-guided junction visualization; not factory hinge or installation evidence',installation_eligible=False)
 assert mo['drawers']==drawers and before_angles=={id:(h['max_deg'],h.get('official_max_deg'))for id,h in mo['hinges'].items()};write(m/'metadata/parts-motion.json',mo);write(m/'metadata/motion-v5.json',mo)
 asset=next(x for x in proof['exports']if '-inspection-'in x['path']);c.update(asset=asset['path'],asset_sha256=asset['sha256'],motion_revision=plan['revision']);contract=read(R/c['contract']);contract.update(asset_sha256=c['asset_sha256'],motion_geometry_revision=plan['revision'],physical_installation='needs_verification');write(R/c['contract'],contract);c['contract_sha256']=sha(R/c['contract'])
 for name in ['site-requirements.json','clearance-coverage.json','motion-safety.json','motion-verification.json','inspection-values.json','installation-policy.json']:
  p=m/'metadata'/name;v=read(p)
  for key in ['asset_sha256','source_sha256']:
   if key in v:v[key]=c['asset_sha256']
  if 'contract_sha256'in v:v['contract_sha256']=c['contract_sha256']
  v['junction_revision']=plan['revision']
  if name=='installation-policy.json':v.update(use_visualization_for_verdict=False,door_and_drawer_sweep='needs_verification')
  if name=='inspection-values.json':v['junction_geometry_category']='visualization_estimate; no new factory value or measurement'
  write(p,v)
 inspection=read(m/'metadata/inspection-contract.json');inspection.update(revision=plan['revision'],asset=c['asset'],asset_sha256=c['asset_sha256'],controller_sha256=sha(R/c['controller']),motion_path='metadata/parts-motion.json',motion_sha256=sha(m/'metadata/parts-motion.json'),motion_semantic_sha256=None,delivery_state='WIP_v5_actual_source_saved_runtime_QA_pending',physical_kinematics='needs_verification',physical_installation_approval_supported=False)
 inspection['editable_sources']['BLEND']=(R/proof['source']).relative_to(m).as_posix();inspection['editable_source_sha256']={p:sha(m/p)for p in inspection['editable_sources'].values()};inspection['preservation'].update(geometry_material_animation_binary_unchanged=False,closed_geometry_and_materials_preserved=False,closed_nominal_envelope_preserved=True,all_objects_and_materials_preserved=True,previous_source_and_assets_preserved=True,junction_revision=plan['revision'])
 write(m/'metadata/inspection-contract.json',inspection)
 mf=read(m/'metadata/delivery-manifest.json');mf['previous_final_files_preserved']=list({p['path']:p for p in mf.get('previous_final_files_preserved',[])+mf['final_files']}.values());latest=[dict(path=p,sha256=sha(m/p),bytes=(m/p).stat().st_size)for p in inspection['editable_sources'].values()]+proof['exports'];mf.update(revision=plan['revision'],date='2026-12-09',latest_source_revision='v5 junction BLEND; historical v3 CAD fixed envelope retained',interactive_asset=c['asset'],final_files=latest,motion_revision=dict(plan=(D/'revision-plan.json').relative_to(R).as_posix(),controller=c['controller'],source=proof['source'],closed_geometry_preserved=False,closed_nominal_envelope_preserved=True,physical_kinematics='needs_verification',QA='WIP'))
 mf['installation_layout']['contract']['sha256']=c['contract_sha256'];mf['installation_layout']['site_requirements']['sha256']=sha(m/'metadata/site-requirements.json')
 for key,name in [('motion_safety','motion-safety.json'),('motion_verification','motion-verification.json'),('clearance_coverage','clearance-coverage.json')]:mf[key]['sha256']=sha(m/'metadata'/name)
 write(m/'metadata/delivery-manifest.json',mf);c['preserved_assets']=list({p['path']:p for p in c['preserved_assets']+[dict(path=p['path'],sha256=p['sha256'])for p in latest]}.values());print('V5_BOUND',c['sku'],c['asset_sha256'],flush=True)
reg['motion_last_updated']='2026-12-09';write(OLD/'registry.json',reg)
