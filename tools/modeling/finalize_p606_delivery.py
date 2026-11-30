"""Archive fixed-rubric judgments and verify actual-file delivery evidence.
--allow-browser-blocked preserves an incomplete browser gate, never claims it passed.
"""
from pathlib import Path
import json,hashlib,subprocess,sys,re
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/P606GBB092.CKOR'
def read(p):return json.loads(p.read_text('utf-8'))
def dump(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n','utf-8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
spec=read(m/'metadata/parts-motion.json');digest=sha(m/'web/P606GBB092-interactive.glb')
browser_complete=False;obs_path=m/'qa/viewer-r160-final-observations.json'
if obs_path.exists():
 obs=read(obs_path);events={e['test']:e for e in obs['events']}
 for e in events.values():
  s=e['state'];assert s['engine']=='160' and s['sha256']==sha(m/'web'/f"P606GBB092-{s['kind']}.glb")
  assert s['tray_parent']=='drawer_freezer'
 for id in spec['hinges']:
  assert events[id+'-max']['state']['doors'][id]==110 and events[id+'-closed']['state']['doors'][id]==0
 for id in ['drawer_convertible','drawer_freezer']:
  assert events[id+'-max']['state']['drawers'][id]==1 and events[id+'-closed']['state']['drawers'][id]==0
 for id,d in spec['drawers'].items():
  if d['scope']=='internal':assert events[id+'-pull']['state']['drawers'][id]==1
 assert events['left-mid55']['state']['hinge_local_positions']['door_upper_left']==[-.406,.858,.334]
 assert events['auto-retract-left']['state']['drawers']['drawer_upper_left_produce']==0
 assert events['tray-full']['state']['tray']==1 and events['tray-auto-retract']['state']['tray']==0
 assert events['folded-shelf']['state']['foldedShelf']==1 and events['unfolded-shelf']['state']['foldedShelf']==0
 for yaw in [90,180,270,360]:assert events['yaw'+str(yaw)]['state']['root_yaw']==yaw
 s=events['animated-close-yaw270']['state'];assert s['root_yaw']==270 and all(v==0 for v in [*s['doors'].values(),*s['drawers'].values()])
 assert events['camera-drag-orbit']['state']['camera']!=events['camera-before-orbit']['state']['camera']
 for kind in ['closed','doors-open','drawers-open','open']:assert events['static-'+kind]['state']['kind']==kind
 assert events['interactive-return']['state']['kind']=='interactive'
 assert all(v==0 for v in events['final-reset']['state']['doors'].values())
 assert not obs['console_warnings_errors'];browser_complete=True
elif '--allow-browser-blocked' in sys.argv:
 assert read(m/'qa/browser-blocker.json')['actual_full_browser_gate_passed'] is False
else:raise AssertionError('Final actual-browser observations are required')
for path,q in [('source/v2/P606GBB092-v2.blend','blend-reopen.json'),('source/v2/P606GBB092-v2.f3d','fusion-reopen.json')]:
 t=read(m/'qa'/q);assert t['passed'] and t['source_sha256']==sha(m/path) and t['shared_parts_checked']==256
assert read(m/'qa/fusion-reopen.json')['step_sha256']==sha(m/'source/v2/P606GBB092-v2.step')
t=read(m/'qa/clearance-review.json');assert t['passed'] and t['source_sha256']==sha(m/'source/v2/P606GBB092-v2.blend')
t=read(m/'qa/motion-regression.json');assert t['passed'] and t['asset_sha256']==digest and t['controller_sha256']==sha(m/'integration/p606-controller.mjs')
assert abs(t['upper110_open_width_m']-1.155)<.001 and t['animation_clips']==10
for kind in ['closed','doors-open','drawers-open','open']:
 t=read(m/'qa'/f'{kind}-render-config.json');assert t['source_sha256']==sha(m/t['source_glb'])
t=read(m/'qa/drawer-detail-render-config.json');assert t['source_sha256']==digest
h=r.parent/'output/lg-fridge-continuation-20261130/LG-Refrigerator-Continuation-20261130'
for row in read(m/'metadata/lineage.json')['inputs']:assert sha(r/row['repo_path'])==row['sha256']==sha(h/row['handoff_relative_path'])
check=read(m/'qa/checklist.json');frozen=json.loads(subprocess.run(['git','show','b48be38:models/lg/refrigerators/P606GBB092.CKOR/qa/checklist.json'],cwd=r,capture_output=True,check=True).stdout)
identity=lambda x:[(a['id'],a['state'],a['weight'],a['criterion']) for a in x['items']]
assert identity(check)==identity(frozen) and len(check['items'])==32
judgments={
'closed.1.1':(1,'Exact product spec and manual32; actual r160 GLB envelope914x1863x709.14 within1mm.'),
'closed.1.2':(1,'Gallery01/11 vs actual closed-front/threequarter: paired upper panels, shallow middle and deep lower panel proportions.'),
'closed.1.3':(1,'Gallery11 and manual32: dark case and rear handle envelope; actual GLB698.14 without handles.'),
'closed.1.4':(.5,'Gallery01 vs closed-front/side: foot/base placement and top returns present; foot adjustment contour remains simplified.'),
'closed.2.1':(1,'Gallery03/04/05: two hinged upper doors and two independent translating lower fronts; actual serialized clips/controller regression.'),
'closed.2.2':(1,'Gallery01/05 vs closed-front/threequarter: recessed full-width square grips, dark troughs and separate panel gaps.'),
'closed.2.3':(1,'Gallery01 vs closed-front: true dispenser aperture, rear well and side returns, not a flat surface patch.'),
'closed.2.4':(.5,'Gallery01 vs closed-front/threequarter: nozzle/paddle/tray/control present; fine nozzle and molded hardware profiles remain simplified.'),
'closed.3.1':(.5,'Gallery01 vs closed-front: screen/digits/options and indicator layout present; tiny factory printing is simplified.'),
'closed.3.2':(1,'Gallery03/11 vs closed-threequarter/side: top hinge covers and separate door edge returns.'),
'closed.3.3':(1,'Gallery03/06 vs doors-open views: independent dark gaskets and left folding mullion.'),
'closed.3.4':(1,'Gallery01/11 vs actual closed views: beige glass surfaces separated from black dispenser/frame/case.'),
'closed.4.1':(1,'Gallery01/11 vs closed views: neutral beige glossy glass with live physically rendered highlights.'),
'closed.4.2':(1,'Gallery11 vs closed-side/threequarter: dark case and matte handle returns differentiated from glass.'),
'closed.4.3':(1,'Actual GLB material assignments: separate glass/acrylic/metal/plastic/gasket/lighting surfaces, no flat photo panels.'),
'closed.4.4':(1,'Actual GLB reimport renders show angle-dependent reflections; no product lighting baked into textures.'),
'open.1.1':(1,'Gallery03/06 and manual27: two upper shelf levels with sliding/folding front section and central support.'),
'open.1.2':(1,'Gallery03/06 vs doors-open/open views: paired dark produce fronts above paired satin fresh bins, differentiated bodies.'),
'open.1.3':(1,'Gallery04 and manual28 vs convertible-detail: independent shallow middle basket, divider and upper rim.'),
'open.1.4':(1,'Gallery05/manual29 vs freezer-detail: deep lower basket, rear upper tray, asymmetric tray divider and raised paired front pockets.'),
'open.2.1':(1,'Gallery03/06: left door ice/dispenser housing and clear upper edge, no copied right-side basket stack.'),
'open.2.2':(1,'Gallery03/06 vs open views: three clear right-door baskets with rounded/tapered rims and divider.'),
'open.2.3':(1,'Gallery03/06: independent white liners, dark gaskets, left folding mullion and upper/lower cavity returns.'),
'open.2.4':(.5,'Gallery04/05 vs drawer details: basket liners/rims and coordinated tray hierarchy present; concealed runners/small hardware are simplified.'),
'open.3.1':(1,'Official product maximum110; actual serialized0-start clips and controller use mirrored0..110 absolute angles. Manual32 I1155 footprint matched; hidden law remains estimated.'),
'open.3.2':(1,'Gallery04/05 and actual r160 regression: middle/freezer front and basket translate independently, no rotation or360-degree motion.'),
'open.3.3':(1,'Exact r160 actual-file programmatic tests cover intermediate55, multiple instances, independent controls and preserved root placement.'),
'open.3.4':(.5,'External/internal drawer, tray compensation and extra pull validated; all runner lengths and relationships explicitly provisional rather than factory kinematics.'),
'open.4.1':(1,'Gallery03/06 vs open views: metal rear panel, UV filter, upper vents and center cooling support.'),
'open.4.2':(1,'Gallery03/04/05 vs actual GLB renders: clear shelves/basket walls distinct from smoked produce fronts and satin lower fresh fronts.'),
'open.4.3':(.5,'Gallery03/manual14: top LED/ice housing/dispenser control and UV printing present; small molded/printed details remain simplified.'),
'open.4.4':(1 if browser_complete else .5,'Eleven actual GLB comparison renders, hashes linked to source. '+('Full actual r160 browser controls, file variants and orbit recorded.' if browser_complete else 'Final interactive GLB loaded in actual r160 before browser connection failure; full UI interaction pass remains blocked, not claimed.'))}
for item in check['items']:item['fulfillment'],item['evidence']=judgments[item['id']]
scores={state:sum(a['weight']*a['fulfillment'] for a in check['items'] if a['state']==state) for state in ['closed','open']}
assert all(x>=90 for x in scores.values())
gates={k:True for k in check['hard_gates']};gates['actual_r160_viewer']=browser_complete
check.update(scores=scores,hard_gates=gates,status='Reference review passed; '+('all browser gates passed' if browser_complete else 'full browser gate blocked; delivery approval withheld'),rubric_criteria_weights_unchanged_from='b48be38',method='Frozen32-item official-reference review, fulfilled1/partial0.5/unfulfilled0; not a physical accuracy percentage',physical_accuracy_percent=None);dump(m/'qa/checklist.json',check)
unknown=['All drawer strokes360/398/240mm, extra tray170mm and208mm compensation are temporary estimates','Hidden Fit&Max hinge axes/path and mullion70/25 law are reconstructed, not factory linkage','Folding shelf195mm/8mm and90-degree drawer guard are provisional','Undimensioned internal radii/depths and material colors are photo estimates']
dump(m/'metadata/unconfirmed.json',{'official_upper_max_deg':110,'official_open_width_mm':1155,'official_drawer_strokes_mm':None,'software_caps_mm':{'convertible':360,'freezer':398,'internal':240,'tray_additional':170,'fold_slide':195},'factory_motion_verified':False,'items':unknown})
outputs=[{'path':f.relative_to(r).as_posix(),'bytes':f.stat().st_size,'sha256':sha(f)} for f in [*sorted((m/'source/v2').glob('*')),*sorted((m/'web').glob('*.glb'))] if f.suffix in ['.f3d','.step','.blend','.glb']]
status='web_handoff_ready_with_documented_limits' if browser_complete else 'web_assets_ready_full_browser_review_blocked'
rp=m/'README-KO.md';rt=rp.read_text('utf8');rt=re.sub(r'\n<!-- delivery-status -->.*?<!-- /delivery-status -->\n','\n',rt,flags=re.S)
rt+='\n<!-- delivery-status -->\n'+('최종 실제 r160 조작 검수를 통과한 웹 개발자 전달본입니다. 제조사 미확인값은 임시 제한으로 유지합니다.' if browser_complete else '형상·재질 보완과 원본/GLB 검증은 완료했습니다. 브라우저 제어 연결 오류로 실제 r160 전체 조작 검수는 미완료이며 최종 전달 승인을 보류합니다. qa/browser-blocker.json의 남은 검수를 연결 복구 후 진행해야 합니다.')+'\n<!-- /delivery-status -->\n';rp.write_text(rt,'utf8')
proof_names=['viewer-r160-closed.png','viewer-r160-open.png','viewer-r160-drawers.png'] if browser_complete else ['viewer-r160-closed.png']
proofs=[{'path':'qa/'+p,'sha256':sha(m/'qa'/p)} for p in proof_names]
report={'passed':browser_complete,'three_revision':160,'asset_sha256':digest,'programmatic_regression_passed':True,'actual_full_browser_gate_passed':browser_complete,'proofs':proofs,'observations':'qa/viewer-r160-final-observations.json' if browser_complete else 'qa/browser-blocker.json','scores':scores,'visual_reference_targets_passed':True,'final_delivery_approval':browser_complete,'production_deployed':False};dump(m/'qa/viewer-review.json',report)
dump(m/'metadata/delivery-manifest.json',{'sku':'P606GBB092.CKOR','delivery_status':status,'scores':scores,'physical_accuracy_percent':None,'outputs':outputs,'runtime_contract':'integration/README-KO.md','controller':'integration/p606-controller.mjs','motion_metadata':'metadata/parts-motion.json','unconfirmed':'metadata/unconfirmed.json','QA':'qa/checklist.json','browser_QA':'qa/viewer-review.json','CAD_BLENDER_shared_parts':256,'CAD_bodies':271,'Blender_meshes':271,'GLB_meshes':277,'Blender_only_graphics':6,'motion_clips':10})
dump(m/'qa/delivery-audit.json',{'passed':browser_complete,'delivery_complete':browser_complete,'official_factory_data_complete':False,'source_hashes_current':True,'render_source_hashes_current':True,'baseline_original_hashes_preserved':True,'actual_r160_browser_verified':browser_complete,'actual_interactive_sha256':digest,'visual_review_complete':True,'scores':scores,'physical_accuracy_percent':None,'unconfirmed':unknown,'browser_blocker':None if browser_complete else 'qa/browser-blocker.json'})
for name in ['closed-checkpoint.json','full-checkpoint.json','detail-checkpoint.json']:
 p=m/'qa'/name
 if p.exists():q=read(p);q.update(historical_checkpoint=True,superseded_by='qa/delivery-audit.json');dump(p,q)
p=read(r/'docs/modeling/progress.json');x=p['models']['P606GBB092.CKOR'];x.update(status=status,complete=False,delivery_complete=browser_complete,visual_review_complete=True,official_factory_data_complete=False,active_work=not browser_complete,closed_score=scores['closed'],open_score=scores['open'],scores_are_reference_review_not_physical_accuracy=True,outputs=outputs,last_completed_stage='All visible geometry/materials finished; actual source and GLB reference review complete',remaining=unknown if browser_complete else ['Full actual r160 UI verification blocked by computer-use service_info connection timeout',*unknown],next_resume='Preserve provisional limits; revise only for new official evidence or integration defects.' if browser_complete else 'Reopen final SHA in actual r160 and finish individual controls/rotation/file variants; source modeling and render review are complete.',delivery_manifest='models/lg/refrigerators/P606GBB092.CKOR/metadata/delivery-manifest.json');p['updated']='2026-11-30';p['active_model']=None if browser_complete else 'P606GBB092.CKOR';p['workflow_preference']='Finish WIP through final review and handoff in the same request; save every meaningful stage.';dump(r/'docs/modeling/progress.json',p)
(r/'docs/modeling/NEXT.md').write_text(f'''# P606GBB092.CKOR — {status}

Reference review closed{scores['closed']}/100, open{scores['open']}/100 on frozen32-item
rubric (not physical accuracy). Final browser gate passed: {browser_complete}.
Actual F3D/STEP/BLEND, five GLBs, SDK and eleven comparison renders saved.
256 shared profiles/parts,271 CAD-BLEND meshes plus6 editable graphics,10 GLB clips.
F3D and BLEND actual reopen/edit/revert, shared bounds0.05mm, selected visible
clearances and exact r160 programmatic actual-GLB tests passed with current hashes.

Exact P606 manual32 confirms914x1863x709,698 without rear handles. Upper110 official;
I1155 is opening width, not rail stroke. Actual upper110 width1154.915mm. Hidden
hinge path reconstructed.360/398/240/170/195mm movement limits remain temporary.

Delivery manifest: models/lg/refrigerators/P606GBB092.CKOR/metadata/delivery-manifest.json
Developer contract: integration/README-KO.md under that model. Audit: qa/delivery-audit.json.
Interactive SHA256: {digest}
{'Delivery complete; manufacturer-only data gate remains open.' if browser_complete else 'FULL BROWSER REVIEW INCOMPLETE. See qa/browser-blocker.json. Do not claim a passed UI gate.'}

Rebuild only if needed: revise_p606_blender.py; revise_p606_fusion.py through Fusion;
calibrate_p606_motion.py; source reopen/clearance; viewer/verify-p606.mjs; render
final views; actual r160 UI observations; finalize_p606_delivery.py; package script.
Never overwrite final assets during render/UI review. Old checkpoint scripts mark WIP.
G646/M876 accepted deliveries are parked; no next SKU started. No web deployment.
Future work preference: continue WIP through final handoff in the same request,
with meaningful stage commits/pushes, while preserving explicit external blockers.
''','utf-8')
print(json.dumps({'scores':scores,'browser_complete':browser_complete,'interactive_sha256':digest,'status':status}))
