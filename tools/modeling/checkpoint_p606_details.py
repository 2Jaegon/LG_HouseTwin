"""Save the verified final-shape stage without claiming final browser approval."""
from pathlib import Path
import json,hashlib
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/P606GBB092.CKOR'
def read(p):return json.loads(p.read_text('utf-8'))
def dump(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n','utf-8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
for path,q in [('source/v2/P606GBB092-v2.blend','blend-reopen.json'),('source/v2/P606GBB092-v2.f3d','fusion-reopen.json')]:
 test=read(m/'qa'/q);assert test['passed'] and test['source_sha256']==sha(m/path) and test['shared_parts_checked']==256
assert read(m/'qa/fusion-reopen.json')['step_sha256']==sha(m/'source/v2/P606GBB092-v2.step')
clear=read(m/'qa/clearance-review.json');assert clear['passed'] and clear['source_sha256']==sha(m/'source/v2/P606GBB092-v2.blend')
reg=read(m/'qa/motion-regression.json');assert reg['passed'] and reg['asset_sha256']==sha(m/'web/P606GBB092-interactive.glb')
assert reg['controller_sha256']==sha(m/'integration/p606-controller.mjs')
q={'stage':'Final visible geometry/materials and bounded motion saved; final visual/browser review pending','passed_source_and_automated_motion_checks':True,'interactive_sha256':reg['asset_sha256'],'manual32_I1155_applied_open_width_mm':reg['upper110_open_width_m']*1000,'official_upper_max_deg':110,'all_drawer_strokes_temporary':True,'changes':['Raised front QuickBasket pockets to match gallery05','Reduced upper tray front depth to avoid front-pocket overlap','Rounded/tapered shared editable CAD profiles and differentiated clear, smoked and satin materials','Upper hinge translation calibrated against manual32 I1155 open-width; hidden path remains reconstructed'],'remaining':['Finish final GLB render review','Complete actual r160 browser interaction observations','Final rubric and web handoff package'],'physical_accuracy_percent':None}
dump(m/'qa/detail-checkpoint.json',q)
p=read(r/'docs/modeling/progress.json');x=p['models']['P606GBB092.CKOR'];x.update(status='final_shapes_saved_final_review_in_progress',last_completed_stage=q['stage'],remaining=q['remaining'],next_resume='Continue final review/package in the same request. Do not stop at this checkpoint.');p['workflow_preference']='Continue WIP through final review and developer handoff in the same request; commit and push each meaningful stage.';dump(r/'docs/modeling/progress.json',p)
(r/'docs/modeling/NEXT.md').write_text('''# P606GBB092.CKOR — final shapes saved, review in progress

Actual F3D/STEP/BLEND and five GLBs saved.256 shared parts,271 CAD/BLEND meshes,
six additional editable text graphics (277 GLB meshes),10 zero-start GLB clips.
F3D/BLEND reopened and edits reverted in memory; selected visible clearance checks
and exact r160 programmatic GLB/controller regression passed.

Exact P606 manual32 confirms914x1863x709 (698 without rear handles). Upper110 is
official. Actual upper110 GLB opening width1154.915mm matches manual I1155 within1mm.
Hidden hinge path is reconstructed. Convertible360/freezer398/internal240/tray170/
fold195 are temporary limits, not official runner strokes.

Continue final actual GLB render review and real r160 UI observations now, followed
by original32-item rubric, developer package and final commit/push. No final visual
or browser approval is claimed at this intermediate checkpoint.
Browser control connection timed out during final review; retry after ongoing
render jobs and preserve any actual-file observations. Do not replace browser QA
with programmatic regression or claim a successful UI review without evidence.

Future preference: finish WIP through final review/handoff in the same user request;
keep intermediate stage commits/pushes. G646/M876 accepted handoffs are parked.
''','utf-8')
print(json.dumps(q))
