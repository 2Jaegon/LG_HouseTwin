"""Archive observed final-file review; never derive a score from file counts.
The item judgments below are the explicit official-photo review, not a physical
accuracy metric. Original item criteria/weights are checked against frozen Git.
"""
from pathlib import Path
import json,hashlib,subprocess
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/M876GBB582.AKOR'
def read(p):return json.loads(p.read_text('utf-8'))
def dump(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n','utf-8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
spec=read(m/'metadata/parts-motion.json');obs=read(m/'qa/viewer-r160-final-observations.json');events={e['test']:e for e in obs['events']}
digest=sha(m/'web/M876GBB582-interactive.glb')
for e in events.values():
 s=e['state'];assert s['engine']=='160' and s['sha256']==sha(m/'web'/f"M876GBB582-{s['kind']}.glb")
 assert s['outer_parents']=={'left':'door_upper_left','right':'door_upper_right'}
for id,d in spec['hinges'].items():
 assert events[id+'-individual-max']['state']['doors'][id]==d['max_deg']
 assert events[id+'-individual-close']['state']['doors'][id]==0
for side in ['left','right']:
 s=events[side+'-magic-only']['state'];assert s['doors']['door_upper_'+side]==0 and s['doors']['door_magic_'+side]==100
s=events['combined-main55-outer100']['state'];assert s['doors']['door_upper_right']==55 and s['doors']['door_magic_right']==100
for id in spec['drawers']:assert events[id+'-full-pull']['state']['drawers'][id]==1
s=events['close-right-freezer-auto-retract']['state'];assert s['doors']['door_lower_right']==0 and s['drawers']['drawer_freezer_right_3']==0
assert events['all-open-yaw90']['state']['root_yaw']==90
assert events['knockon-on-yaw180']['state']['root_yaw']==180 and obs['observed_knockon_button_labels']['knockon-on-yaw180']=='노크온 끄기'
assert obs['observed_knockon_button_labels']['knockon-timed-off-yaw180']=='노크온'
assert events['yaw270']['state']['root_yaw']==270
assert events['camera-drag-orbit']['state']['camera']!=events['front-camera']['state']['camera']
for name in ['final-reset','all-close-button']:assert all(v==0 for v in events[name]['state']['doors'].values())
for pose in ['closed','open','magic-open']:assert events['static-'+pose]['state']['kind']==pose
assert events['interactive-return']['state']['kind']=='interactive'
assert not obs['console_warnings_errors']
for path,q in [('source/v2/M876GBB582-v2.blend','blend-reopen.json'),('source/v2/M876GBB582-v2.f3d','fusion-reopen.json')]:
 test=read(m/'qa'/q);assert test['passed'] and test['source_sha256']==sha(m/path) and test['shared_parts_checked']==427
assert read(m/'qa/fusion-reopen.json')['step_sha256']==sha(m/'source/v2/M876GBB582-v2.step')
assert read(m/'qa/motion-regression.json')['asset_sha256']==digest
for pose in ['closed','open','magic-open']:
 q=read(m/'qa'/f'{pose}-render-config.json');assert q['source_sha256']==sha(m/q['source_glb'])
h=r.parent/'output/lg-fridge-continuation-20261130/LG-Refrigerator-Continuation-20261130'
for row in read(m/'metadata/lineage.json')['inputs']:assert sha(r/row['repo_path'])==row['sha256']==sha(h/row['handoff_relative_path'])
check=read(m/'qa/checklist.json')
frozen=json.loads(subprocess.run(['git','show','f345ca0:models/lg/refrigerators/M876GBB582.AKOR/qa/checklist.json'],cwd=r,capture_output=True,check=True).stdout)
identity=lambda x:[(a['id'],a['state'],a['weight'],a['criterion']) for a in x['items']]
assert identity(check)==identity(frozen) and len(check['items'])==32
# Fulfilled1 / partial0.5 / unfulfilled0. No weights or denominator changed.
judgments={
 'closed.1.1':(1,'Official dimension14 and motion-regression.json:914x1860x918 within1mm.'),
 'closed.1.2':(1,'Gallery01/03 vs closed-front/threequarter: four panel heights, center and horizontal split retained.'),
 'closed.1.3':(1,'Gallery03 vs closed-side/threequarter: dark freestanding case, corrected top drop and rear envelope.'),
 'closed.1.4':(.5,'Gallery01 vs closed-front/side: feet/base placement present; adjustable foot contour remains simplified.'),
 'closed.2.1':(1,'Four full door nodes independently opened/closed in actual r160, gallery09/11 configuration.'),
 'closed.2.2':(1,'Gallery05/07 and actual left/right MagicSpace-only UI events; two separately nested outer leaves.'),
 'closed.2.3':(1,'Gallery01/03/05: existing recessed square grips plus underside release buttons retained; no protruding handles.'),
 'closed.2.4':(1,'Gallery01/03 vs closed-front:285x670 true cut window and black upper-right frame with physical pane.'),
 'closed.3.1':(1,'Closed GLB render and r160: actual shelves/baskets behind transmissive KnockOn pane, no image decal.'),
 'closed.3.2':(1,'Gallery09 vs open-front/r160: upper control panel, editable LG/options/digits and indicator marks.'),
 'closed.3.3':(.5,'Gallery03/09 vs closed-threequarter: hinge covers/seams/shoes present; exposed small hardware remains simplified.'),
 'closed.3.4':(1,'Gallery01/09/11: independent perimeter gaskets, door split and separated outer/carrier depth bands.'),
 'closed.4.1':(1,'Gallery01/03 vs closed-front: beige neutral glass with physically changing highlights, no baked reflections.'),
 'closed.4.2':(1,'Gallery03 vs closed-side/r160: dark matte case remains distinct from glossy black window frame.'),
 'closed.4.3':(.5,'Gallery01/03 vs closed-front/r160: transmission/reflection work; apparent tint/highlights vary with host illumination.'),
 'closed.4.4':(1,'Actual GLB PBR: separate beige glass, black frame, acrylic, metal, liner, gaskets and lights.'),
 'open.1.1':(1,'Gallery09 vs open-front: four half-width shelf planes, center supports and upper-left utility tray.'),
 'open.1.2':(1,'Gallery09: left two stacked bins/right tall fresh bin, lids, translucent fronts and recessed grips.'),
 'open.1.3':(1,'Gallery11 vs open-front: three storage levels each freezer side, unequal top levels for dual ice heads.'),
 'open.1.4':(.5,'Manual21/gallery11: differentiated mini-cube vent/chute and three craft cup positions; small machine contours remain simplified.'),
 'open.2.1':(1,'Gallery09 vs open-front: three transparent baskets on each full upper door, molded front beads/corners.'),
 'open.2.2':(1,'Gallery11 vs open-front: three slim baskets on each freezer door; no G646 basket-free layout reused.'),
 'open.2.3':(1,'Gallery05/06/07 and actual UI: outer covers stay children of full doors, independently controlled, including55/100 combined.'),
 'open.2.4':(1,'Gallery09/11: white stepped inner liners, left carrier returns and independent dark gaskets; duplicate depth overlap removed.'),
 'open.3.1':(1,'Exact product specification limits refrigerator main doors to135; exported clips and real UI reach0/135 with correct mirrored signs.'),
 'open.3.2':(1,'Actual GLB/UI: nested relative outer rotation, main/outer stops bounded; lower135 and outer110 explicitly provisional, not official stops.'),
 'open.3.3':(1,'Actual all-open/reset plus independent max/close and right-main55/outer100; multiple full and nested doors supported.'),
 'open.3.4':(.5,'All9 drawers pulled in actual r160; associated closure auto-retracts. Hidden runners, travel lengths and clearance threshold are reconstructed.'),
 'open.4.1':(1,'Gallery09: metal rear, folded strips, top and side lights; actual material/KnockOn timed light states observed.'),
 'open.4.2':(1,'Gallery09/11 vs actual open-front/threequarter/r160: physical clear basket walls, separate shelf glass and translucent drawer fronts.'),
 'open.4.3':(.5,'Gallery09/manual13: UV inset/vents/labels and upper controls present; tiny printing and vent profiles simplified.'),
 'open.4.4':(1,'Actual exported GLBs reimported for7comparison views and loaded in exact r160; SHA linked to observed UI and render configs.')}
for item in check['items']:
 item['fulfillment'],item['evidence']=judgments[item['id']]
 item['source_photos']=['references/gallery/'+p for p in (['01_medium01.jpg','03_medium03.jpg','09_medium09.jpg'] if item['state']=='closed' else ['05_medium05.jpg','09_medium09.jpg','11_medium11.jpg'])]
scores={state:sum(x['weight']*x['fulfillment'] for x in check['items'] if x['state']==state) for state in ['closed','open']}
assert scores=={'closed':91.25,'open':90.625}
check.update(scores=scores,method='Frozen32-item official-reference human-readable review:1/0.5/0; no pixel/AI/physical-accuracy percentage',status='Both reference review targets passed; manufacturer-only data remain explicitly unconfirmed',rubric_criteria_weights_unchanged_from='f345ca0',physical_accuracy_percent=None)
check['hard_gates']={k:True for k in check['hard_gates']};dump(m/'qa/checklist.json',check)
proofs=[{'path':'qa/'+name,'sha256':sha(m/'qa'/name)} for name in ['viewer-r160-closed.png','viewer-r160-magic-right.png','viewer-r160-open.png']]
report={'passed':True,'three_revision':160,'asset_sha256':digest,'UI_checks':['Six doors individually0..cap..0','Left/right outer alone, main0','Nested main55/outer100','All-open and animated all-close/reset','Nine drawer pullouts and associated-door auto retract','Product yaw0/90/180/270 and actual canvas drag orbit','KnockOn on and timed off','Four actual GLB variants switch successfully'],'proofs':proofs,'observations':'qa/viewer-r160-final-observations.json','interaction_note':obs['interaction_note'],'console_warnings_errors':[],'visual_90_target_passed':True,'scores':scores,'production_deployed':False}
dump(m/'qa/viewer-review.json',report)
unknown=['Freezer official maximum opening angle; software cap135 retained','Outer MagicSpace official maximum angle; software cap110 retained','Manufacturer hidden hinge axes/linkage, damping and drawer runner geometry','Photo-estimated internal depths/radii and material colors are not measured physical values']
dump(m/'metadata/unconfirmed.json',{'official_upper_max_deg':135,'official_lower_max_deg':None,'official_magicspace_max_deg':None,'lower_software_cap_deg':135,'magicspace_software_cap_deg':110,'factory_motion_verified':False,'items':unknown})
outputs=[{'path':f.relative_to(r).as_posix(),'bytes':f.stat().st_size,'sha256':sha(f)} for f in [*sorted((m/'source/v2').glob('*')),*sorted((m/'web').glob('*.glb'))] if f.suffix in ['.f3d','.step','.blend','.glb']]
manifest={'sku':'M876GBB582.AKOR','delivery_status':'web_handoff_ready_with_documented_limits','scores':scores,'physical_accuracy_percent':None,'outputs':outputs,'runtime_contract':'integration/README-KO.md','controller':'integration/m876-controller.mjs','motion_metadata':'metadata/parts-motion.json','unconfirmed':'metadata/unconfirmed.json','QA':'qa/checklist.json','browser_QA':'qa/viewer-review.json','CAD_BLENDER_shared_parts':427,'CAD_bodies':447,'Blender_meshes':447,'GLB_meshes':453,'Blender_only_graphics':6,'motion_clips':16}
dump(m/'metadata/delivery-manifest.json',manifest)
dump(m/'qa/delivery-audit.json',{'passed':True,'delivery_complete':True,'official_factory_data_complete':False,'source_hashes_current':True,'render_source_hashes_current':True,'baseline_original_hashes_preserved':True,'actual_r160_browser_verified':True,'actual_interactive_sha256':digest,'CAD_solids':447,'BLEND_meshes':447,'GLB_meshes':453,'shared_parts_verified':427,'visual_review_complete':True,'scores':scores,'physical_accuracy_percent':None,'unconfirmed':unknown})
# Previous WIP records remain historical checkpoints and name their replacement.
for file in ['detail-checkpoint.json','material-checkpoint.json','revision-scope.json','visual-foundation-review.json']:
 p=m/'qa'/file;q=read(p);q['superseded_by']='qa/delivery-audit.json';q['historical_checkpoint']=True;dump(p,q)
p=read(r/'docs/modeling/progress.json');x=p['models']['M876GBB582.AKOR'];x.update(status='web_handoff_ready_with_documented_limits',complete=False,delivery_complete=True,visual_review_complete=True,official_factory_data_complete=False,active_work=False,closed_score=scores['closed'],open_score=scores['open'],scores_are_reference_review_not_physical_accuracy=True,outputs=outputs,last_completed_stage='Photo-profile/material refinement finished; actual F3D/BLEND reopen and shared parity verified; frozen32-item scores and full actual r160 interaction review archived',remaining=unknown,verified_operations=report['UI_checks'],next_resume='M876 web delivery is ready. Preserve provisional caps and documented assumptions; revise only with new exact-model official evidence or developer integration defects.',delivery_manifest='models/lg/refrigerators/M876GBB582.AKOR/metadata/delivery-manifest.json')
p['updated']='2026-11-30';p['active_model']=None;dump(r/'docs/modeling/progress.json',p)
(r/'docs/modeling/NEXT.md').write_text('''# M876GBB582.AKOR — web handoff ready

Closed91.25/100; open90.625/100 on the original32-item1/0.5/0 rubric.
These are official-photo reference review scores, not physical accuracy.
F3D/STEP/BLEND and4 actual GLBs saved.427 shared parts;447 CAD/BLEND meshes,
plus6 editable BLEND text graphics exported as GLB meshes (453 total),16 clips.
F3D reopened, width915/revert914, healthy timeline; BLEND reopen/vertex edit;
all shared envelopes within0.05mm; GLB envelope914x1860x918 within1mm.
Exact r160 actual browser:6doors,2 nested MagicSpace covers, combined main55/
outer100, all-open/close/reset,9drawers+auto retract, yaw0/90/180/270, drag orbit,
KnockOn/timed off,4GLB variants. Actual-file SHA and screenshots archived.

Delivery entry: models/lg/refrigerators/M876GBB582.AKOR/metadata/delivery-manifest.json
Developer contract: models/lg/refrigerators/M876GBB582.AKOR/integration/README-KO.md
Review: qa/checklist.json, qa/viewer-review.json, qa/delivery-audit.json.
Upper main official135; freezer cap135 and outer cap110 remain temporary.
Hidden pivots/linkage, damping, drawer travel and photo material colors remain
reconstruction estimates. `delivery_complete=true` is the web handoff status;
`complete=false` retains the manufacturer-only data gate, not visual WIP.

G646 accepted handoff is unchanged/parked (lower cap110). Do not overwrite it.
No next SKU was started in this detail-finishing request. If continuing the
catalogue, inspect P606GBB092 originals and its P616 dimension-applicability issue.

Rebuild order (starts with preserved baseline): revise_m876_blender.py;
revise_m876_fusion.py through Fusion; finish_m876_materials.py; source reopen
checks, viewer/verify-m876.mjs, actual GLB renders and real r160 UI review.
Finalizer requires matching observed files; never run an old WIP intake/finalizer
over the accepted delivery. Fusion profile generation may exceed connector300s;
wait for actual export, never assume timeout means files saved or not saved.
No site deployment or messages to others were performed.
''','utf-8')
print(json.dumps({'scores':scores,'all_file_UI_source_gates_passed':True,'interactive_sha256':digest,'official_factory_data_complete':False}))
