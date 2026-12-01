"""Archive observed reference review on a frozen rubric; never infer UI approval."""
from pathlib import Path
import json,hashlib,subprocess,sys,re
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/A202S.AKOR'
def read(p):return json.loads(p.read_text('utf8'))
def dump(p,q):p.write_text(json.dumps(q,ensure_ascii=False,indent=2)+'\n','utf8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
spec=read(m/'metadata/parts-motion.json');digest=sha(m/'web/A202S-interactive.glb');count=20+len(spec['parts']);assert count==275
browser=False;observations=m/'qa/viewer-r160-final-observations.json'
if observations.exists():
 obs=read(observations);ev={e['test']:e['state'] for e in obs['events']}
 for s in ev.values():assert s['engine']=='160' and s['sha256']==sha(m/'web'/f"A202S-{s['kind']}.glb")
 assert ev['door-max']['door_deg']==135 and ev['door-mid']['door_deg']==67.5 and ev['door-closed']['door_deg']==0
 for id in spec['drawers']:assert ev[id+'-pull']['drawers'][id]==1
 assert ev['auto-retract']['door_deg']==0 and all(x==0 for x in ev['auto-retract']['drawers'].values())
 assert ev['camera-before']['camera']!=ev['camera-drag']['camera']
 for yaw in [90,180,270,360]:assert ev['yaw'+str(yaw)]['root_yaw']==yaw
 for kind in ['closed','open','drawers-open']:assert ev['static-'+kind]['kind']==kind
 assert ev['interactive-return']['kind']=='interactive' and ev['final-reset']['door_deg']==0
 assert not obs['console_warnings_errors'];browser=True
else:
 assert '--allow-browser-blocked' in sys.argv and read(m/'qa/browser-blocker.json')['actual_full_browser_gate_passed'] is False
for source,test in [('source/v2/A202S-v2.blend','blend-reopen.json'),('source/v2/A202S-v2.f3d','fusion-reopen.json')]:
 q=read(m/'qa'/test);assert q['passed'] and q['source_sha256']==sha(m/source) and q['shared_parts_checked']==count
assert read(m/'qa/fusion-reopen.json')['step_sha256']==sha(m/'source/v2/A202S-v2.step')
q=read(m/'qa/clearance-review.json');assert q['passed'] and q['source_sha256']==sha(m/'source/v2/A202S-v2.blend')
q=read(m/'qa/motion-regression.json');assert q['passed'] and q['asset_sha256']==digest and q['controller_sha256']==sha(m/'integration/a202-controller.mjs') and q['mesh_count']==288
assert abs(q['open135_width_m']-1.025)<.001 and abs(q['swept_0_135_depth_m']-1.160)<.001
for kind in ['closed','open','drawers-open']:
 q=read(m/'qa'/f'{kind}-render-config.json');assert q['source_sha256']==sha(m/q['source_glb']) and q['source_file_unchanged_during_render']
q=read(m/'qa/drawer-detail-render-config.json');assert q['source_sha256']==digest
http=read(m/'qa/http-dependencies.json');assert http['passed_HTTP_dependencies']
for row in http['assets']:assert row['sha256']==sha(r/row['path'])
h=r.parent/'output/lg-fridge-continuation-20261130/LG-Refrigerator-Continuation-20261130'
for row in read(m/'metadata/lineage.json')['inputs']:assert sha(r/row['repo_path'])==row['sha256']==sha(h/row['handoff_relative_path'])
check=read(m/'qa/checklist.json');frozen=json.loads(subprocess.run(['git','show','a365119:models/lg/refrigerators/A202S.AKOR/qa/checklist.json'],cwd=r,capture_output=True,check=True).stdout)
identity=lambda q:[(x['id'],x['state'],x['weight'],x['criterion'],x['source_photos']) for x in q['items']]
assert identity(check)==identity(frozen) and len(check['items'])==32
judgments={
'closed.1.1':(1,'Exact product, dimension07 and manual15; actual file600x1383x629.17mm, E599.17mm within1mm.'),
'closed.1.2':(1,'Gallery01/02 vs actual closed views: full single panel, fixed narrow upper header and control/grip proportions.'),
'closed.1.3':(1,'Gallery01/02 and actual closed-front/threequarter: real top pocket recess, separate inner black wall and moving lower lip.'),
'closed.1.4':(.5,'Gallery01/02: side case/rear30mm and repositioned feet preserve envelope; small foot adjustment contour remains simplified.'),
'closed.2.1':(1,'Gallery03/05 and actual GLB: one right-hinged full door, no false split or external rotating drawer fronts.'),
'closed.2.2':(1,'Gallery01/02: recessed full-width top grip with upper returns and lower moving lip, not a flat black decal.'),
'closed.2.3':(1,'Gallery01/manual11 vs closed views: fixed black control strip, grey header and three button/display groups.'),
'closed.2.4':(1,'Gallery02/03: door perimeter, top/bottom caps and hinge shoes; source parts follow the main door where appropriate.'),
'closed.3.1':(1,'Manual11 and gallery01: defrost/fast-freeze/temperature labels with -22 display and separated controls.'),
'closed.3.2':(.5,'Gallery01: editable electrocool/LG and small control markings present; exact factory logo outlines/tiny typography remain simplified.'),
'closed.3.3':(1,'Gallery03/05 vs open/closed views: actual hollow perimeter seal, top lip and lower return retained.'),
'closed.3.4':(1,'Gallery01/02: smooth silver panel separated from darker grey case, black control and recessed grip.'),
'closed.4.1':(.5,'Gallery01/02 vs closed views: metallic PBR with changing highlights; apparent brushed sheen/gradient differs with lighting and is photo estimated.'),
'closed.4.2':(1,'Gallery02: separate matte case/handle/seal and corrected dark foot material.'),
'closed.4.3':(1,'Actual GLB: black control material and light marks remain separate from metal panel and plastics.'),
'closed.4.4':(1,'Actual reimported GLB views: no baked product reflections/textured studio lighting; dynamic PBR highlights and source geometry.'),
'open.1.1':(1,'Product spec, gallery03/05 and manual9 vs open views: six clear drawer tiers plus one opaque upper ice-storage tier.'),
'open.1.2':(1,'Gallery03/05: five regular tiers above visibly taller bottom drawer, separate gaps and supporting planes.'),
'open.1.3':(1,'Gallery03/manual12: independent opaque ice-storage bin and removable illustrative manual ice forms; exact hidden form count/grid remains unconfirmed.'),
'open.1.4':(1,'Actual GLB rays/renders: hollow case, white stepped liners, rear wall, shelf supports and drawer depth rather than a solid box.'),
'open.2.1':(.5,'Gallery03/05 vs open/detail views: rounded white surrounds, scooped clear outlines and rims present; integrated three-dimensional grip curvature and glossy front contour remain simplified.'),
'open.2.2':(1,'Actual drawer detail views and geometry: floors, backs and tapered side walls, shorter deep-bottom cavity; no closed placeholder cubes.'),
'open.2.3':(1,'Gallery03/05: plain white door without baskets, five separated relief bands and full perimeter gasket.'),
'open.2.4':(.5,'Gallery05/manual11-12: molded bumps and guide/tab geometry present; fine emboss count, latch shapes and service-removal hardware remain simplified.'),
'open.3.1':(1,'Actual r160 serialized clips/controller: correct positive right-hinge direction, absolute0..135 clamp and explicit temporary range/axis; no360 accumulation.'),
'open.3.2':(1,'Actual r160 regression: all seven tiers independently0..1..0 with bounded positive-Z pulls; eight clips start at zero.'),
'open.3.3':(1,'Actual GLB programmatic tests:67.5-degree intermediate, combined open/close, multiple instances and root yaw/placement preserved.'),
'open.3.4':(1,'Actual controller guards and auto-retraction fully verified; animated closure waits at100 until drawers retract. UI/metadata explicitly label275/245/220mm and guard as temporary; no factory travel law claimed.'),
'open.4.1':(1,'Gallery03/05 vs final GLB renders: alpha-blended clear blue-grey plastic is distinct from white liner/ice bin, with visible separate front rims.'),
'open.4.2':(1,'Gallery02/05: silver outside, white inside, dark seams/gaps and separate gasket material. No unsupported interior LED added.'),
'open.4.3':(.5,'Manual11-12: control labels/display and manual ice-form cells present; tiny front food symbols and unseen tray quantity/grid are illustrative.'),
'open.4.4':(1 if browser else .5,'Nine actual exported-GLB comparison renders and exact r160 actual-file regression. '+('Real browser door/drawers/orbit/file-switch observations archived.' if browser else 'HTTP/JavaScript checks passed; actual browser control bridge failed, so full interaction approval is withheld.'))}
for item in check['items']:item['fulfillment'],item['evidence']=judgments[item['id']]
scores={s:sum(i['weight']*i['fulfillment'] for i in check['items'] if i['state']==s) for s in ['closed','open']};assert all(s>=90 for s in scores.values())
gates={k:True for k in check['hard_gates']};gates['actual_r160_viewer']=browser;check.update(scores=scores,hard_gates=gates,status='Reference targets passed; '+('UI approved' if browser else 'actual-browser gate blocked, final approval withheld'),rubric_criteria_weights_photos_unchanged_from='a365119',method='Frozen32 items, fulfilled1/partial0.5/unfulfilled0; not a physical accuracy percentage');dump(m/'qa/checklist.json',check)
unknown=['Official maximum door opening angle: unconfirmed;135 software cap and125 photo pose retained','All runner strokes275/245/220mm and100-degree guard are temporary','Fixed hinge axis, case relief depth and liner return are reconstructed, not factory linkage/section','Small radii, internal depths, photo colors/opacity and hidden ice-form count/grid are not measured values']
dump(m/'metadata/unconfirmed.json',{'official_max_angle_deg':None,'software_door_cap_deg':135,'photo_pose_deg':125,'software_drawer_caps_mm':{'regular':275,'bottom':245,'ice':220},'minimum_door_for_pull_deg':100,'factory_motion_verified':False,'items':unknown})
outputs=[{'path':p.relative_to(r).as_posix(),'bytes':p.stat().st_size,'sha256':sha(p)} for p in [*sorted((m/'source/v2').glob('*')),*sorted((m/'web').glob('*.glb'))] if p.suffix in ['.f3d','.step','.blend','.glb']];assert len(outputs)==7
status='web_handoff_ready_with_documented_limits' if browser else 'web_assets_ready_full_browser_review_blocked'
images=['closed-front.png','closed-side.png','closed-threequarter.png','open-front.png','open-threequarter.png','drawers-open-front.png','drawers-open-threequarter.png','ice-detail.png','bottom-detail.png'];proofs=[{'path':'qa/'+p,'sha256':sha(m/'qa'/p)} for p in images]
report={'passed':browser,'actual_full_browser_gate_passed':browser,'three_revision':160,'actual_interactive_sha256':digest,'programmatic_actual_GLB_r160_passed':True,'HTTP_dependencies_passed':True,'reference_scores':scores,'visual_reference_targets_passed':True,'actual_UI_observations':'qa/viewer-r160-final-observations.json' if browser else 'qa/browser-blocker.json','actual_GLB_render_proofs':proofs,'production_deployed':False};dump(m/'qa/viewer-review.json',report)
dump(m/'metadata/delivery-manifest.json',{'sku':'A202S.AKOR','delivery_status':status,'outputs':outputs,'reference_scores':scores,'physical_accuracy_percent':None,'runtime_contract':'integration/README-KO.md','controller':'integration/a202-controller.mjs','motion_metadata':'metadata/parts-motion.json','unconfirmed':'metadata/unconfirmed.json','CAD_BLENDER_shared_parts':275,'Blender_only_editable_texts':13,'GLB_meshes':288,'motion_clips':8,'qa':'qa/delivery-audit.json'})
dump(m/'qa/delivery-audit.json',{'passed':browser,'delivery_complete':browser,'source_modeling_complete':True,'visual_review_complete':True,'official_factory_data_complete':False,'actual_r160_UI_verified':browser,'programmatic_r160_verified':True,'current_source_hashes_verified':True,'current_render_asset_hashes_verified':True,'baseline_original_hashes_preserved':True,'reference_scores':scores,'physical_accuracy_percent':None,'unconfirmed':unknown,'actual_interactive_sha256':digest})
for name in ['revision-scope.json','closed-checkpoint.json','closed-file-check.json','interior-checkpoint.json']:
 p=m/'qa'/name;q=read(p);q.update(historical_checkpoint=True,superseded_by='qa/delivery-audit.json');dump(p,q)
p=read(r/'docs/modeling/progress.json');x=p['models']['A202S.AKOR'];x.update(status=status,complete=False,delivery_complete=browser,source_modeling_complete=True,visual_review_complete=True,official_factory_data_complete=False,active_work=not browser,closed_score=scores['closed'],open_score=scores['open'],scores_are_reference_review_not_physical_accuracy=True,outputs=outputs,last_completed_stage='All visible geometry/material WIP finished; actual sources reopened, shared bounds/clearances and exact r160 programmatic tests passed; final GLB reference review archived',remaining=unknown if browser else ['Actual r160 browser UI review blocked by computer-use bridge connection failure',*unknown],next_resume='Preserve provisional limits; revise for new official evidence or integration defects.' if browser else 'Restore browser control and finish final door/seven-drawer/orbit/variant checks on the saved SHA; source modeling and visual review are complete.',delivery_manifest='models/lg/refrigerators/A202S.AKOR/metadata/delivery-manifest.json');p['models']['P606GBB092.CKOR']['active_work']=False;p['updated']='2026-12-01';p['active_model']=None if browser else 'A202S.AKOR';p['workflow_preference']='Finish WIP through final review/handoff in the same request; save meaningful stages and preserve external blockers.';dump(r/'docs/modeling/progress.json',p)
rp=m/'README-KO.md';s=re.sub(r'\n<!-- delivery-status -->.*?<!-- /delivery-status -->\n','\n',rp.read_text('utf8'),flags=re.S);s+='\n<!-- delivery-status -->\n'+('실제 r160 조작 검수를 통과한 전달본입니다. 제조사 미확인값은 임시 제한으로 유지합니다.' if browser else '형상·재질과 자료 재현 검수는 완료했습니다. 브라우저 제어 연결 오류로 실제 r160 전체 조작 검수는 미완료이며 최종 전달 승인을 보류합니다. qa/browser-blocker.json의 남은 검수를 연결 복구 후 진행해야 합니다.')+'\n<!-- /delivery-status -->\n';rp.write_text(s,'utf8')
(r/'docs/modeling/NEXT.md').write_text(f'''# A202S.AKOR — {status}

Reference scores: closed{scores['closed']}/100, open{scores['open']}/100 on frozen32
criteria/photos/weights from a365119. Not physical accuracy. Final UI gate: {browser}.
Source modeling and visible detail/material WIP finished. F3D/STEP/BLEND and four
actual GLBs saved.275 shared solids,13 editable BLEND texts,288 GLB meshes,8 clips.
F3D reopened/width601-revert600/healthy timeline; BLEND reopened/vertex edit reverted;
shared bounds0.05mm and selected visible door/drawer surface checks passed.
Actual r160 GLB programmatic:135 cap, independent7 pulls, quarter-time clip samples,
100-degree closing hold until drawers retract, multiple instances and root yaw.
Exact dimensions600x1383x629, without rear599; G file width1025.124 and swept
F depth1159.698 match public lengths within1mm; neither confirms a factory angle.
Door135/photo125 and275/245/220mm strokes remain temporary, as do hidden axes,
hinge-side case relief, tiny profiles, material colors/opacity and ice-form grid.

Interactive SHA256: {digest}
Model entry: models/lg/refrigerators/A202S.AKOR/metadata/delivery-manifest.json
Developer contract: integration/README-KO.md; audit: qa/delivery-audit.json under model.
{'Actual browser interaction review passed.' if browser else 'FULL ACTUAL BROWSER REVIEW BLOCKED. HTTP checks are not UI evidence. See qa/browser-blocker.json.'}
Nine actual GLB renders archived. Rebuild only when needed: revise_a202_blender.py;
revise_a202_fusion.py (current generator includes final relief geometry); source
reopen/clearance; viewer/verify-a202.mjs; annotate_a202_evidence.py; HTTP check;
final GLB renders and actual r160 UI review; finalizer; package script.
refine_a202_cad_clearance.py is the historical in-place continuation of the initial
full CAD build; the final generator already includes those geometric corrections.
Do not rerun old WIP checkpoint scripts over accepted states. No web deployment.
P606's prior UI blocker is preserved. G646/M876 accepted handoffs are parked.
Next untouched inventory candidate is A202W.AKOR; no variant was started here.
Continue WIP through handoff in the same request, with stage commits/pushes.
''','utf8');print(json.dumps({'reference_scores':scores,'browser_complete':browser,'interactive_sha256':digest,'status':status}))
