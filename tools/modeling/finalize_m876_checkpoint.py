"""Archive actual UI/GLB/source checks without declaring a finished visual replica."""
from pathlib import Path
import json,hashlib
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/M876GBB582.AKOR'
def read(p):return json.loads(p.read_text('utf-8'))
def dump(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n','utf-8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
observations=read(m/'qa/viewer-r160-observations.json');events={x['test']:x for x in observations['events']};digest=sha(m/'web/M876GBB582-interactive.glb')
for event in events.values():
 s=event['state'];assert s['engine']=='160';assert s['sha256']==sha(m/'web'/f"M876GBB582-{s['kind']}.glb")
 assert s['outer_parents']=={'left':'door_upper_left','right':'door_upper_right'}
assert events['right-magic-only']['state']['doors']['door_magic_right']==100
assert events['right-magic-only']['state']['doors']['door_upper_right']==0
assert events['left-magic-only']['state']['doors']['door_magic_left']==100
assert events['combined-main55-outer100']['state']['doors']['door_upper_right']==55
assert events['combined-main55-outer100']['state']['doors']['door_magic_right']==100
assert events['all-open-yaw90']['state']['root_yaw']==90
assert events['drawer-full-yaw90']['state']['drawers']['drawer_upper_left_lower']==1
assert events['close-left-auto-retract']['state']['drawers']['drawer_upper_left_lower']==0
assert events['close-left-auto-retract']['state']['doors']['door_upper_left']==0
assert events['magic110-clamp']['state']['doors']['door_magic_right']==110
assert events['knockon-timed-off-yaw180']['button']=='노크온'
assert all(v==0 for v in events['final-reset']['state']['doors'].values())
assert events['camera-orbit']['state']['camera']!=events['closed']['state']['camera']
assert not observations['console_warnings_errors']
for pose in ['closed','open','magic-open']:
 q=read(m/'qa'/f'{pose}-render-config.json');assert q['source_sha256']==sha(m/q['source_glb'])
for path,file in [('source/v2/M876GBB582-v2.blend','blend-reopen.json'),('source/v2/M876GBB582-v2.f3d','fusion-reopen.json')]:assert read(m/'qa'/file)['source_sha256']==sha(m/path)
assert read(m/'qa/fusion-reopen.json')['step_sha256']==sha(m/'source/v2/M876GBB582-v2.step')
h=r.parent/'output/lg-fridge-continuation-20261130/LG-Refrigerator-Continuation-20261130'
for row in read(m/'metadata/lineage.json')['inputs']:assert sha(r/row['repo_path'])==row['sha256']==sha(h/row['handoff_relative_path'])
proofs=[{'path':'qa/'+name,'sha256':sha(m/'qa'/name)} for name in ['viewer-r160-closed.jpg','viewer-r160-magic-right.jpg','viewer-r160-open.jpg']]
report={'passed':True,'three_revision':160,'asset_sha256':digest,'UI_checks':['Left/right outer MagicSpace open with corresponding main door closed','Combined right main55/outer100 preserves nested hierarchy','All full doors and outer covers reset independently','Reference open pose upper135/lower110/outer0','Product yaw90/180, camera orbit and reset','Drawer full pullout and associated-door auto retraction','Outer cap110 and zero bounded inputs','KnockOn on/timed off observed','Static magic-open and interactive switching'],'proofs':proofs,'observations':'qa/viewer-r160-observations.json','interaction_note':observations['interaction_note'],'console_warnings_errors':[],'overall_complete':False,'visual_90_target_passed':False,'production_deployed':False}
dump(m/'qa/viewer-review.json',report)
dump(m/'qa/delivery-audit.json',{'passed':True,'source_hashes_current':True,'render_source_hashes_current':True,'baseline_original_hashes_preserved':True,'actual_r160_browser_verified':True,'actual_interactive_sha256':digest,'CAD_solids_and_GLB_meshes':292,'shared_parts_verified':272,'visual_review_complete':False,'overall_complete':False})
dump(m/'qa/visual-foundation-review.json',{'stage':'WIP foundation visual inspection','reviewed_actual_GLB_views':['closed-front','closed-side','closed-threequarter','open-front','open-threequarter','magic-open-front','magic-open-threequarter'],'matched_foundation':['Nominal envelope and main split','Left beige/right black framed window','Six distinct door nodes and correct nested outer covers','Four half-width upper shelf planes','Left stacked/right tall upper storage','Three freezer tiers and3baskets per freezer door'],'remaining_visible_differences':['Basket and drawer walls are still rectangular slab profiles; lips/curves need model-specific refinement','Multiple carrier/cover/gasket edges appear too layered in the open view','Control/UV labels and ice housings are simplified','Metal/back light balance and glass opacity differ from official pictures','Door pivot positions are reconstructed; physical sweep is unverified'],'closed_score':None,'open_score':None,'physical_accuracy_percent':None,'next_step':'Refine the listed profiles/materials, then fill all32 fixed rubric entries; no90-point claim at this stage'})
p=read(r/'docs/modeling/progress.json');x=p['models']['M876GBB582.AKOR'];x.update(status='actual_r160_foundation_verified_WIP',last_completed_stage='Existing source revised and saved; CAD/BLEND/actual GLB parity and real r160 nested-door/rotation/drawer/KnockOn checks verified',browser_review='models/lg/refrigerators/M876GBB582.AKOR/qa/viewer-review.json',browser_revision=160,remaining=['Refine M876 basket/drawer lips and cross-sections against gallery09/11','Reduce layered carrier/gasket edge artifacts and refine ice/control details','Calibrate glass, back metal and lighting against official reference','Keep lower/outer official stop angles and hidden pivots unconfirmed until model-specific evidence','Fill fixed32-item closed/open rubric after refinement;90 each not yet verified'],next_resume='Continue M876 photo-profile/material refinement from current saved v2 sources. Preserve six-node nested structure and nine drawers, CAD/BLEND parity and official/temporary angle distinctions. G646 is accepted and parked.')
dump(r/'docs/modeling/progress.json',p)
check=read(m/'qa/checklist.json');check['hard_gates']={'exact_sku':True,'dimensions_1mm':True,'editable_source_reopen':True,'shared_CAD_Blend_GLb_bounds':True,'nested_motion_actual_file':True,'actual_r160_viewer':True,'closed_visual90':False,'open_visual90':False};check['status']='WIP: source/motion foundation verified; profile/material refinement and fixed visual scoring remain';dump(m/'qa/checklist.json',check)
(r/'docs/modeling/NEXT.md').write_text('''# Active: M876GBB582.AKOR — actual r160 foundation verified WIP

G646 accepted web handoff is parked. Keep its lower official_max=null and
software0..110; do not resume G646 micro-detail work or claim factory hinge proof.

M876: original b125 F3D/STEP/BLEND/GLB preserved; current v2 sources and4GLBs
contain272 shared parts /292solids-meshes,6door nodes,9drawers,16clips.
CAD archive and BLEND reopened, width/vertex edit-revert checked without
overwriting source. All shared closed bounds agree within0.05mm.
Actual r160 browser checked main-vs-outer MagicSpace, combined parent/child
motion, full opening/reset, yaw90/180 and camera orbit, drawer auto retract,
KnockOn/timed off, static magic-open/interactive switch. No console errors seen.
Evidence: qa/viewer-review.json and qa/viewer-r160-observations.json.

Next actual work: refine basket/drawer lips and profiles vs gallery09/11;
reduce layered carrier/gasket lines in open view; detail twin ice/control shapes;
calibrate glass, metal back and lighting. See qa/visual-foundation-review.json.
Then score all32 frozen rubric items. Neither closed/open90 has been claimed.
Keep upper official135 distinct from lower software135 and outer software110.
M876 freestanding fixed pivots are reconstructed; never copy G646 Fit&Max path.

Current viewer: http://127.0.0.1:8767/tools/modeling/viewer/m876.html
Run: node tools/modeling/viewer/verify-m876.mjs
Rebuild: tools/modeling/revise_m876_blender.py and revise_m876_fusion.py
Rebuild scripts start from preserved baseline and overwrite this task's v2 outputs;
encode any new revision in the shared specification/scripts before rebuilding.
No website deployment or messages to other people were performed.
''','utf-8')
print('M876 actual r160/source QA archived; visual refinement remains WIP')
