"""Build a small web-only delivery from tracked assets; no cache or original ZIP."""
from pathlib import Path
import json,hashlib,zipfile
repo=Path(__file__).resolve().parents[2];m=repo/'models/lg/refrigerators/G646GBB341.AKOR'
files=[m/'web/G646GBB341-interactive.glb',m/'web/G646GBB341-closed.glb',m/'metadata/parts-motion.json',m/'metadata/hinge-motion.json',m/'metadata/materials.json',m/'references/installation/motion-research.json',*[m/'qa'/name for name in ['checklist.json','refinement-review.json','delivery-audit.json','cad-sync-status.json','controller-regression.json','host-r160-compatibility.json','viewer-door-regression.json','viewer-review.json','viewer-r160-observations.json','viewer-r160-closed.jpg','viewer-r160-open.jpg','viewer-r160-rotated.jpg','installation-motion.json','kinematic-clearance.json']]]+list((m/'integration').glob('*'))
files += [m/p for p in ['references/installation/followup-20261130.json','references/manual/support-list-20261130.json','qa/freezer-followup.json','qa/freezer-r160-review.json','qa/viewer-r160-freezer-followup.jpg']]
files=[p for p in files if p.is_file() and p.name!='package-manifest.json']
manifest={'sku':'G646GBB341.AKOR','official_upper_maximum_deg':110,'official_lower_maximum_deg':None,'web_motion_ready':True,'actual_r160_browser_verified':True,'numeric_factory_linkage_verified':False,'interior_design_accepted_by_user':True,'production_deployed':False,'files':[{'path':str(p.relative_to(m)).replace('\\','/'),'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'bytes':p.stat().st_size} for p in files]}
review=json.loads((m/'qa/checklist.json').read_text('utf-8'));manifest.update(review_scores=review['scores'],overall_complete=False,pending_gates=[key for key,value in review['hard_gates'].items() if not value])
manifest['delivery_accepted_by_user']=review.get('delivery_accepted_by_user',False)
(m/'integration/package-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n','utf-8')
out=repo.parent/'output/lg-fridge-refined-20261130';out.mkdir(parents=True,exist_ok=True)
target=out/'G646GBB341-web-handoff.zip'
with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for p in files:z.write(p,str(p.relative_to(m)))
 z.write(m/'integration/package-manifest.json','integration/package-manifest.json')
print(target, target.stat().st_size,'bytes; tracked assets remain canonical in Git/LFS')
