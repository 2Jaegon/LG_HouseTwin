"""Close actionable web motion WIP while retaining the official-data gate."""
from pathlib import Path
import json,hashlib
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/G646GBB341.AKOR'
def read(p):return json.loads(p.read_text('utf-8'))
def dump(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n','utf-8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
ui=read(m/'qa/viewer-review.json');assert ui['final_r160_browser_screen_verified']
assert ui['current_asset_sha256']==sha(m/'web/G646GBB341-interactive.glb')
q=read(m/'qa/checklist.json');q['hard_gates'].update(independent_viewer=True,guide_path_envelope=True)
for item in q['items']:
 if item['id']=='open.upper_pose':item['evidence']='Official upper zero/110-degree endpoints retained. G646 guide envelope matched by virtual translation/rotation; numerical factory linkage and exact photo camera remain unverified.'
q.update(status='Accepted interior design; final r160 web motion verified; only manufacturer lower-angle/hinge-data gate remains',interior_design_accepted_by_user=True,scores_carried_forward_without_regrading=True,hard_gate_limits=['Upper 110 degrees is official; lower 110 is a software cap, independent official lower maximum remains unconfirmed.','G646 installation endpoint is matched by a derived virtual two-axis display path; numerical factory linkage geometry and intermediate angle law are not published.','Fine interior design is accepted at the prior level by user scope override; scores are historical reference checklist assessments, not physical accuracy.','Actual r160 browser UI, current asset hash, open/close and root/camera rotation are verified; no production deployment.'])
dump(m/'qa/checklist.json',q)
review=read(m/'qa/refinement-review.json')
review.update(review_scope='Historical interior visual review retained without rescoring; user accepts existing design',interior_design_accepted_by_user=True,current_motion_review='qa/viewer-review.json',current_asset_sha256=sha(m/'web/G646GBB341-interactive.glb'),reason='Only manufacturer independent freezer stop angle and numerical internal linkage evidence remain unresolved; actionable web motion and r160 UI work finished')
review['historical_assets_sha256']=review.pop('assets_sha256',review.get('historical_assets_sha256',{}));dump(m/'qa/refinement-review.json',review)
p=read(r/'docs/modeling/progress.json');x=p['models']['G646GBB341.AKOR']
x.update(status='web_motion_ready_with_official_data_limit',complete=False,web_motion_ready=True,interior_design_accepted_by_user=True,last_completed_stage='Final actual GLB opened/closed, four independent doors, product yaw and camera orbit verified in real r160 browser; current-source reimport and guide envelope checks passed',verified_operations=ui['UI_observed'],remaining=['Manufacturer confirmation: independent G646 freezer maximum opening angle','Manufacturer numerical linkage geometry/intermediate motion law, if engineering-level fidelity is required'],next_resume='No further interior design work. On new official freezer/hinge evidence, update lower official maximum and motion profile, rerun actual-file/r160 UI checks and push a new stage.')
x['web_handoff'].update(last_observed_browser_revision=160,browser_r160_final_screen='Verified actual final GLB hash and open/close/root/camera rotation; qa/viewer-review.json',production_deployed=False)
x['scope_override']['remaining_work']=x['remaining']
x['door_opening'].update(lower_official_max_deg=None,guide_endpoint_verified=True,numerical_factory_linkage_verified=False)
dump(r/'docs/modeling/progress.json',p)
(r/'docs/modeling/NEXT.md').write_text('''# G646GBB341.AKOR — web motion ready, official data limit retained

The user accepts existing interior design (prior 0cab1f2 level is sufficient).
Keep the newer refined source. No further interior micro-detail work is needed.

Finished: guide-constrained inward translation + rotation in BLEND, GLB and SDK;
four independent doors, ten drawers, coupled mullion, zero/110 clamps;
actual final GLB hash verified in a real Three.js r160 browser; animated
open/close, 55-degree individual controls, product yaw90/180/270, canvas orbit,
static GLB switching, drawer auto-retract, KnockOn and reset observed.
No console warning/error was observed. Current closed/open renders regenerated.

Evidence: models/lg/refrigerators/G646GBB341.AKOR/qa/viewer-review.json and
installation-motion.json; sources in references/installation/motion-research.json.

Remaining official-data gate: the G646 product only states upper maximum110;
the G646 top-plan110/135/442/66 diagram does not independently specify freezer
stop angle or internal lower-hinge geometry. Lower110 stays a software cap and
official_max_deg stays null. Virtual linkage dimensions are derived, not LG CAD.
Legacy M625 built-in108/22 is model-specific; do not generalize it to all
built-in/freestanding refrigerators or substitute it for this G646 Fit & Max.

Resume only when new official model-specific data is available. Update the
profile/limits, regenerate GLB and repeat motion/r160 checks before a new push.
CAD F3D/STEP remain validated editable closed geometry; animation is in BLEND/GLB.

Developer handoff: integration/README.md and package-manifest.json under the model.
Local ZIP: ../output/lg-fridge-refined-20261130/G646GBB341-web-handoff.zip.
Local viewer: python tools/modeling/serve_viewer.py --port 8767.
No production deployment or shared-room modification was performed.
''','utf-8')
print('Actionable web WIP closed; official lower/engineering data remain explicitly unresolved')
