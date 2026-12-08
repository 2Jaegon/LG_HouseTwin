"""Freeze prior sources and specify a reversible, explicitly estimated display revision."""
from pathlib import Path
import json,hashlib,shutil
R=Path(__file__).resolve().parents[3];D=R/'docs/modeling/motion-self-collision-20261208/geometry-v3';read=lambda p:json.loads(p.read_text('utf-8-sig'));sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
SKUS=['G646MEE021.AKOR','G646GBB031.AKOR','G646GBB021.AKOR','D646GBB041.CKOR','D646MEE021.CKOR','D646SLL041.CKOR']
assert not (D/'revision-plan.json').exists(),'Preserve the existing revision plan and before-state; create a new revision for later changes.'
reg=read(R/'docs/modeling/installation-20261204/registry.json');probe=read(D/'candidate-probe.json');rows=[]
for sku in SKUS:
 c=next(x for x in reg['models'] if x['sku']==sku);m=R/c['model_path'];p=next(x for x in probe['models'] if x['sku']==sku);mo=read(m/'metadata/parts-motion.json');src=m/'source/v3'/(c['model']+'-v3.blend');before=D/'before'/sku;before.mkdir(parents=True,exist_ok=True)
 assert sha(m/c['asset'])==c['asset_sha256']
 for name in ['parts-motion.json','inspection-contract.json','delivery-manifest.json','motion-verification.json']:
  target=before/name
  if not target.exists():shutil.copyfile(m/'metadata'/name,target)
 sources=read(m/'references/sources.json');photos=[]
 for item in sources['gallery']:
  if Path(item['path']).name.startswith(('03_','04_','05_','06_')):
   assert sha(m/item['path'])==item['sha256'];photos.append(dict(item,repo_file=(m/item['path']).relative_to(R).as_posix()))
 revision={}
 for id,h in mo['hinges'].items():
  if h.get('parent'):continue
  revision[id]=dict(p['proposed_display_revision'][id],revision='photo-guided-20261208-v4',category='visualization_reconstruction',physical_path_verified=False,installation_eligible=False,anchor_definition='Virtual reference at the existing closed door frame outer seam; not a measured manufacturer hinge pin',endpoint_basis='Exact-model empty open gallery: door frame remains outside the drawer mouth. Remove unsupported monotonic inward drift at the open endpoint; preserve original mid-path display amplitudes.',intermediate_path_status='Smooth preview interpolation only; intermediate factory linkage not published',photo_sources=[x['repo_file'] for x in photos])
 row=dict(sku=sku,model=c['model'],model_path=c['model_path'],previous_registry=c,previous_source=src.relative_to(R).as_posix(),previous_source_sha256=sha(src),previous_motion_sha256=sha(m/'metadata/parts-motion.json'),previous_controller_sha256=sha(R/c['controller']),photos=photos,hinges=revision,source_geometry_change=False,drawer_dimensions_changed=False,angle_limits_changed=False,travel_limits_changed=False,official_freezer_maximum_confirmed=False,official_hinge_law_confirmed=False)
 rows.append(row)
plan=dict(revision='photo-guided-20261208-v4',scope='Six own-source G646/D646 display motions. Closed geometry, drawer sizes and all official/temporary limits preserved. This is not physical hinge certification.',models=rows,not_modified_G646GBB341_reason='Different guide-endpoint reconstruction; its remaining frame/basket conflicts require a separate evidence review, not copying this six-model preview law.',remaining_other_models='Different families are not given G646 motion. Existing contact guard and unknown physical status retained.')
(D/'revision-plan.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2)+'\n','utf8')
print('FROZEN',len(rows),'own BLEND sources, original CAD and GLBs retained')
