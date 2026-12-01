"""Independent W reference judgments on the pre-edit frozen rubric; no UI inference."""
from pathlib import Path
import json,hashlib,subprocess,re
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/A202W.AKOR';frozen_commit='9534f5bdfbaf5b4fdc67e0357fce00a29c26f59f'
def read(p):return json.loads(p.read_text('utf8'))
def dump(p,q):p.write_text(json.dumps(q,ensure_ascii=False,indent=2)+'\n','utf8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
spec=read(m/'metadata/parts-motion.json');assert spec['sku']=='A202W.AKOR'
for ext,test in [('.blend','blend-reopen'),('.f3d','fusion-reopen')]:
 q=read(m/'qa'/f'{test}.json');assert q['passed'] and q['shared_parts_checked']==275 and q['source_sha256']==sha(m/'source/v2'/f'A202W-v2{ext}')
assert read(m/'qa/fusion-reopen.json')['step_sha256']==sha(m/'source/v2/A202W-v2.step')
q=read(m/'qa/clearance-review.json');assert q['passed'] and q['source_sha256']==sha(m/'source/v2/A202W-v2.blend')
digest=sha(m/'web/A202W-interactive.glb');q=read(m/'qa/motion-regression.json');assert q['passed'] and q['three_revision']=='160' and q['asset_sha256']==digest and q['controller_sha256']==sha(m/'integration/a202-controller.mjs') and q['mesh_count']==288
assert abs(q['open135_width_m']-1.025)<.001 and abs(q['swept_0_135_depth_m']-1.160)<.001
for kind in ['closed','open','drawers-open']:
 q=read(m/'qa'/f'{kind}-render-config.json');assert q['source_sha256']==sha(m/q['source_glb']) and q['source_file_unchanged_during_render']
assert read(m/'qa/drawer-detail-render-config.json')['source_sha256']==digest
q=read(m/'qa/http-dependencies.json');assert q['passed_HTTP_dependencies']
for x in q['assets']:assert x['sha256']==sha(r/x['path'])
lineage=read(m/'metadata/lineage.json');h=r.parent/'output/lg-fridge-continuation-20261130/LG-Refrigerator-Continuation-20261130'
for row in lineage['inputs']:assert sha(r/row['repo_path'])==sha(h/row['handoff_relative_path'])==row['sha256']
for row in lineage['geometry_parent_assets']:assert sha(r/row['path'])==row['sha256'],'Parent source changed'
assert lineage['variant_derivation_authorized_by_evidence']
assert read(m/'qa/browser-blocker.json')['actual_full_browser_gate_passed'] is False
check=read(m/'qa/checklist.json');frozen=json.loads(subprocess.run(['git','show',frozen_commit+':models/lg/refrigerators/A202W.AKOR/qa/checklist.json'],cwd=r,capture_output=True,check=True).stdout)
identity=lambda q:[(i['id'],i['state'],i['weight'],i['criterion'],i['source_photos']) for i in q['items']]
assert identity(check)==identity(frozen) and len(check['items'])==32
judgments={
'closed.1.1':(1,'W spec/dimension07/manual15 vs actual GLB:600x1383x629.17mm; E599.17 within1mm.'),
'closed.1.2':(1,'W gallery01/02 vs own closed-front/threequarter: continuous panel and narrow fixed upper control/pocket header.'),
'closed.1.3':(1,'W01/02: recessed top grip and moving lower lip visible on actual exported geometry.'),
'closed.1.4':(.5,'W02 and own side view:600/629/599 envelope and rear30 preserved; adjustment-foot contour remains simplified.'),
'closed.2.1':(1,'W03/05 corroborate one right-hinged main door; correct unsplit outer panel and internal drawers.'),
'closed.2.2':(1,'W01/02 vs own closed views: actual pocket depth/black return/upper ends/lower moving lip.'),
'closed.2.3':(1,'W01/manual11: fixed black control strip, light header and separate display/button groups.'),
'closed.2.4':(1,'W02/03: separated perimeter, thin returns and hinge ends present; relevant parts parented to door.'),
'closed.3.1':(1,'W01/manual11 vs actual front: defrost/fast-freeze/temperature controls and -22 display.'),
'closed.3.2':(.5,'W01: editable LG/electrocool and tiny labels retained; exact factory logo curves/typography simplified.'),
'closed.3.3':(1,'W03/05 vs open/closed actual files: hollow gasket and top/bottom return structure.'),
'closed.3.4':(1,'W01/02 vs own white renders: nonmetallic white door and white case, distinct dark grip/control/gasket.'),
'closed.4.1':(.5,'W01/02 vs own threequarter: glossy white response achieved; coating roughness/color/gradient are lighting-dependent photo estimates.'),
'closed.4.2':(1,'W02 vs own side: white matte case, dark grip/gasket and dark feet remain separated.'),
'closed.4.3':(1,'W01/02: control black/marks, enamel panel and grip plastics use separate materials.'),
'closed.4.4':(1,'Own actual GLB reimported closed views: no studio reflections baked into product surfaces; dynamic lighting.'),
'open.1.1':(1,'W spec and03/05 vs own open-front:6 clear freezer drawers plus opaque top ice tier.'),
'open.1.2':(1,'W03/05 vs own open views:5 regular tiers and taller bottom drawer with separate supports/gaps.'),
'open.1.3':(1,'W03/manual12 vs own ice detail: separate opaque bin and illustrative manual ice forms; hidden quantity/grid unconfirmed.'),
'open.1.4':(1,'Own open views and GLB rays: hollow case/white stepped liner/back/floor/supports, no solid placeholder.'),
'open.2.1':(.5,'W03/05 vs own open/drawer detail: rounded white frames and scooped clear fronts; integrated 3D grip curvature remains simplified.'),
'open.2.2':(1,'Own actual drawer pulls/detail: separate floor/back/tapered sides/rims and shorter bottom depth.'),
'open.2.3':(1,'W03/05 vs own open: plain white door,5 relief bands and perimeter seal; no unsupported door baskets.'),
'open.2.4':(.5,'W05/manual11-12: raised texture, guides/tabs present; tiny latch/service hardware and emboss count remain simplified.'),
'open.3.1':(1,'W actual r160 parse/controller/clips: correct right hinge, bounded0..135, positive opening sign and temporary stop/axis labels.'),
'open.3.2':(1,'W actual r160 regression:7 independent bounded drawer pulls,8 clips with zero starts and quarter-time samples.'),
'open.3.3':(1,'W actual file checks: intermediate67.5deg, combined states, independent instances and retained root placement/yaw.'),
'open.3.4':(1,'W controller tests: guard and auto-retraction pass; animated door holds100 until drawers retract.275/245/220mm and guard explicitly temporary.'),
'open.4.1':(1,'W03/05 vs own open/pull renders: clear blue-grey fronts/rims differ from opaque white liner/ice bin. Alpha is rendering approximation.'),
'open.4.2':(1,'W02/05 vs own open: white exterior/liner, dark gaps/gasket and grey clear plastic. No invented interior LED.'),
'open.4.3':(.5,'W manual11/12 vs own details: controls/ice forms present; tiny food marks and unseen tray grid are illustrative.'),
'open.4.4':(.5,'Nine own actual exported-GLB reimport renders and r160 programmatic/HTTP checks pass. Actual browser load/control review blocked by URL-confidence policy; not approved.')}
for i in check['items']:i['fulfillment'],i['evidence']=judgments[i['id']]
scores={state:sum(i['weight']*i['fulfillment'] for i in check['items'] if i['state']==state) for state in ['closed','open']};assert min(scores.values())>=90
gates={k:True for k in check['hard_gates']};gates['actual_r160_viewer']=False
check.update(scores=scores,hard_gates=gates,status='Reference targets passed, actual browser gate blocked; final interaction approval withheld',rubric_criteria_weights_photos_unchanged_from=frozen_commit,method='Frozen32 items fulfilled1/partial0.5/unreviewed0; independent W observations, not physical accuracy')
dump(m/'qa/checklist.json',check)
unknown=['Official maximum door angle unconfirmed;135deg software cap and125deg photo pose','All drawer275/245/220mm strokes and100deg guard are provisional','Fixed pivot, hinge-side relief and liner return are reconstructed, not manufacturer linkage/sections','Small radii, material colors/gloss/alpha, hidden ice-form count/grid remain photo estimates']
dump(m/'metadata/unconfirmed.json',dict(official_max_angle_deg=None,software_door_cap_deg=135,photo_pose_deg=125,software_drawer_caps_mm={'regular':275,'bottom':245,'ice':220},minimum_door_for_pull_deg=100,factory_motion_verified=False,items=unknown))
outputs=[dict(path=p.relative_to(r).as_posix(),bytes=p.stat().st_size,sha256=sha(p)) for p in [*sorted((m/'source/v2').glob('*')),*sorted((m/'web').glob('*.glb'))] if p.suffix in ['.f3d','.step','.blend','.glb']];assert len(outputs)==7
images=['closed-front.png','closed-side.png','closed-threequarter.png','open-front.png','open-threequarter.png','drawers-open-front.png','drawers-open-threequarter.png','ice-detail.png','bottom-detail.png'];proofs=[dict(path='qa/'+name,sha256=sha(m/'qa'/name)) for name in images]
status='web_assets_ready_full_browser_review_blocked'
dump(m/'metadata/delivery-manifest.json',dict(sku='A202W.AKOR',delivery_status=status,outputs=outputs,reference_scores=scores,physical_accuracy_percent=None,runtime_contract='integration/README-KO.md',controller='integration/a202-controller.mjs',motion_metadata='metadata/parts-motion.json',unconfirmed='metadata/unconfirmed.json',CAD_BLENDER_shared_parts=275,Blender_only_editable_texts=13,GLB_meshes=288,motion_clips=8,geometry_variant_parent='A202S.AKOR@f5011d6',qa='qa/delivery-audit.json'))
dump(m/'qa/viewer-review.json',dict(passed=False,actual_full_browser_gate_passed=False,three_revision=160,actual_interactive_sha256=digest,programmatic_actual_GLB_r160_passed=True,HTTP_dependencies_passed=True,reference_scores=scores,visual_reference_targets_passed=True,actual_UI_observations='qa/browser-blocker.json',actual_GLB_render_proofs=proofs,production_deployed=False))
dump(m/'qa/delivery-audit.json',dict(passed=False,delivery_complete=False,source_modeling_complete=True,visual_review_complete=True,official_factory_data_complete=False,actual_r160_UI_verified=False,programmatic_r160_verified=True,current_source_hashes_verified=True,current_render_asset_hashes_verified=True,baseline_original_hashes_preserved=True,geometry_parent_hashes_preserved=True,explicit_common_geometry_variant=True,reference_scores=scores,physical_accuracy_percent=None,unconfirmed=unknown,actual_interactive_sha256=digest))
p=read(r/'docs/modeling/progress.json');p['models']['A202W.AKOR'].update(status=status,complete=False,delivery_complete=False,source_modeling_complete=True,visual_review_complete=True,official_factory_data_complete=False,active_work=False,closed_score=scores['closed'],open_score=scores['open'],scores_are_reference_review_not_physical_accuracy=True,last_completed_stage='White variant source/PBR WIP finished; own9 actual GLB reference views and source/r160 file checks archived',remaining=['Actual r160 UI blocked: browser bridge failed and Windows URL-confidence policy stopped navigation',*unknown],next_resume='Review saved W GLB in actual r160 after UI access is available; visible source/material work is complete. Next untouched model B053S14.AKOR.',outputs=outputs,delivery_manifest=(m/'metadata/delivery-manifest.json').relative_to(r).as_posix());dump(r/'docs/modeling/progress.json',p)
queue=read(r/'docs/modeling/queue.json')
for item in queue['items']:
 if item['sku'] in ['A202S.AKOR','A202W.AKOR']:item['status']=p['models'][item['sku']]['status']
dump(r/'docs/modeling/queue.json',queue)
(r/'docs/modeling/NEXT.md').write_text(f'''# A202W.AKOR — {status}

Own closed{scores['closed']}/100 and open{scores['open']}/100 reference review on
unchanged32 criteria/photos/weights frozen in9534f5b. Not physical accuracy.
Visible geometry/material WIP complete: explicit verified common b77/S derivation,
white enamel/case,275 shared solids/13 BLEND text/288 GLB meshes/8 motion clips.
Own F3D/BLEND reopened and edit-reverted; bounds0.05mm, selected clearances,
actual r160 serialized clips/controllers/guards/root placement/yaw all passed.
Nine actual GLB renders archived. HTTP dependencies match current payload hashes.
Actual full browser review NOT passed: CUA service_info failed; Windows helper
recovered inventory but URL-confidence policy stopped browser navigation. No more
UI inputs were sent. Pending exact-SHA load,7 individual pulls,open/close,orbit/yaw,
four file switches and console. HTTP/Node are not UI evidence.
Door135/photo125 and all275/245/220mm strokes/100-degree guard remain temporary.
Official600x1383x629,E599,F1160/G1025 lengths do not confirm hinge axis/max angle.
Current interactive SHA256:{digest}
Delivery entry:models/lg/refrigerators/A202W.AKOR/metadata/delivery-manifest.json
Developer contract:integration/README-KO.md. Portable package generated outsideGit.
Rebuild W:derive_a202w_blender.py / derive_a202w_fusion.py; shared QA utilities
can be rebound with a202w_shared.py. Never rerun old checkpoints over final status.
Previous accepted model assets and pending UI records preserved. No deployment.
Next untouched inventory candidate:B053S14.AKOR. Finish WIP in same request.
''','utf8')
txt=(m/'README-KO.md').read_text('utf8');txt=re.sub(r'<!-- delivery-status -->.*?<!-- /delivery-status -->','<!-- delivery-status -->\n화이트 형상·재질과 자료 재현 검수는 완료했습니다. 닫힘91.25/열림90.0입니다.\n실제 브라우저 조작은 URL 확인 정책으로 중단되어 미완료이며 최종 상호작용 승인은\n보류합니다. qa/browser-blocker.json의 개별 문·서랍·회전·파일 전환을 확인해야 합니다.\n<!-- /delivery-status -->',txt,flags=re.S);(m/'README-KO.md').write_text(txt,'utf8')
print(json.dumps(dict(sku='A202W.AKOR',scores=scores,status=status,interactive_sha256=digest,actual_UI_verified=False)))
