"""Archive independent exact-SKU review on the pre-edit frozen rubric."""
from pathlib import Path
import json,hashlib,subprocess
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/B053S14.AKOR';frozen_commit='5cde39347701ecc6b4d6224b78a6717b56c562ef'
def read(p):return json.loads(p.read_text('utf8'))
def dump(p,q):p.write_text(json.dumps(q,ensure_ascii=False,indent=2)+'\n','utf8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
spec=read(m/'metadata/parts-motion.json');assert spec['sku']=='B053S14.AKOR' and spec['door']['max_deg']==160 and spec['door']['photo_pose_deg']==150
for path,test in [('source/v2/B053S14-v2.blend','blend-reopen'),('source/v2/B053S14-v2.f3d','fusion-reopen')]:
 q=read(m/'qa'/f'{test}.json');assert q['passed'] and q['shared_parts_checked']==99 and q['source_sha256']==sha(m/path)
assert read(m/'qa/fusion-reopen.json')['step_sha256']==sha(m/'source/v2/B053S14-v2.step')
q=read(m/'qa/clearance-review.json');assert q['passed'] and q['source_sha256']==sha(m/'source/v2/B053S14-v2.blend') and len(q['samples'])==14
digest=sha(m/'web/B053S14-interactive.glb');q=read(m/'qa/motion-regression.json');assert q['passed'] and q['asset_sha256']==digest and q['mesh_count']==105 and q['controller_sha256']==sha(m/'integration/b053-controller.mjs') and q['software_cap_deg']==160
q=read(m/'qa/closed-file-check.json');assert q['passed'] and q['asset_sha256']==sha(m/'web/B053S14-closed.glb')
for kind in ['closed','open','detail']:
 q=read(m/'qa'/f'{kind}-render-config.json');assert q['source_sha256']==sha(m/q['source_glb']) and q['source_file_unchanged_during_render'];assert len(q['views'])==(3 if kind=='closed' else 2)
q=read(m/'qa/http-dependencies.json');assert q['passed_HTTP_dependencies']
for row in q['assets']:assert row['sha256']==sha(r/row['path'])
assert read(m/'qa/browser-blocker.json')['actual_full_browser_gate_passed'] is False
h=r.parent/'output/lg-fridge-continuation-20261130/LG-Refrigerator-Continuation-20261130'
for row in read(m/'metadata/lineage.json')['inputs']:assert sha(r/row['repo_path'])==sha(h/row['handoff_relative_path'])==row['sha256']
check=read(m/'qa/checklist.json');frozen=json.loads(subprocess.run(['git','show',frozen_commit+':models/lg/refrigerators/B053S14.AKOR/qa/checklist.json'],cwd=r,capture_output=True,check=True).stdout)
ident=lambda q:[(i['id'],i['state'],i['weight'],i['criterion'],i['source_photos']) for i in q['items']]
assert ident(check)==ident(frozen) and len(check['items'])==32
judgments={
'closed.1.1':(1,'Exact spec/shared dimension08/newer manual15 type1 vs actual GLB443x501x450.165mm; nominal errors below1mm. Core395+rear10 follows newer D/E scope.'),
'closed.1.2':(1,'Gallery02/03/04 vs own closed views: low compact continuous square panel and narrow perimeter.'),
'closed.1.3':(1,'Gallery03/04/top edge vs actual GLB: top-right localized grip cavity/lips, not original full-width black placeholder.'),
'closed.1.4':(1,'Gallery03/04/05 vs own side: case/top projection, lower returns and four short dark feet; hidden rear cover is a declared proxy.'),
'closed.2.1':(1,'Exact gallery06/07 and actual hierarchy: one full-height right main door; no false split or external drawers.'),
'closed.2.2':(1,'Actual closed/detail geometry: boolean-cut right pocket floor/front lip/end walls under hinge return.'),
'closed.2.3':(1,'Gallery03/04/05: top-right hinge cover, top cap and lower trim retained as separate original parts.'),
'closed.2.4':(1,'Gallery02/03/06: separate front panel, thin perimeter gasket and visible seams.'),
'closed.3.1':(.5,'Small editable LG lettering is present; exact factory emblem outlines/tiny typography remain simplified.'),
'closed.3.2':(.5,'Right pocket and hinge features follow visible placement; precise molded cover profile/radii remain photo estimates.'),
'closed.3.3':(1,'Own closed front/side and open views: independent seal/base edge, panel trim and feet remain readable.'),
'closed.3.4':(1,'All12 baseline parts retained and matched to editable CAD;99 shared final solids and stable IDs verified.'),
'closed.4.1':(.5,'Pure-silver metallic PBR compared to exact gallery02/03; lighting-dependent brushed sheen and albedo remain photo estimated.'),
'closed.4.2':(1,'Own views and material slots: darker case/trim separated from silver face, no photographic reflections pasted onto panel.'),
'closed.4.3':(1,'Dark feet/grip/seal versus white door liner and separate metal/plastic materials.'),
'closed.4.4':(1,'Actual exported closed GLB reimported for front/side/threequarter under comparison lights; product lighting is not baked.'),
'open.1.1':(1,'Exact spec Plastic and gallery06/07 vs actual open: one middle shelf and separate drip pan; lower space has no invented sliding drawer.'),
'open.1.2':(1,'Exact gallery06/manual9-13 vs own cooling detail: open top cooling area and shallow manual ice tray; no unsupported freezer flap/capacity claim.'),
'open.1.3':(1,'Gallery06/manual12: right white thermostat housing, round dial, ticks and weak/mid/strong/defrost labels.'),
'open.1.4':(1,'Gallery06 vs own open views: hollow stepped white liner, lower rear ribs/floor and shelf supports; actual GLB cavity rays pass.'),
'open.2.1':(.5,'Upper pocket and perforated egg insert present from gallery06/07; integrated smooth three-dimensional mouth/curvature remains simplified.'),
'open.2.2':(1,'Gallery06/07 vs own basket detail: large bottle basket has a real floor, raised front rail and side walls attached to door.'),
'open.2.3':(1,'Own open views: plain white inner door surround and hollow perimeter gasket; fixed shelf does not rotate with it.'),
'open.2.4':(.5,'Shelf/drip pan/ice walls/rims and basket side profiles present; fine molded ridge/rail contours remain simplified.'),
'open.3.1':(1,'Exact photo comparison corrected initial110-degree WIP to approximately150-degree pose;160 cap remains explicitly temporary. Actual r160 clamps/repeated endpoints verified.'),
'open.3.2':(1,'Actual parent/source checks: liner/upper pocket/egg insert/bottle basket follow main door; shelf/cooling/dial remain fixed.'),
'open.3.3':(1,'Actual r160 clips/controller:0/80/150/160 values, quarter-time samples and repeated bounded open/close/reset;14 selected clearance angles pass.'),
'open.3.4':(1,'Actual file regression: independent instances/material ownership, root placement and yaw0/90/180/270/360 preserved.'),
'open.4.1':(1,'Own actual open/detail views: white liner/plastics and grey-blue upper cooling surface use distinct materials.'),
'open.4.2':(1,'Plastic shelf, white ice/egg trays and dark dial markings separated; no glass-shelf or unsupported LED claim.'),
'open.4.3':(.5,'Small printing, fine ribs/radii and illustrative tray cells remain photo estimates; not measured manufacturer details.'),
'open.4.4':(.5,'Seven own actual GLB reimport renders, exact r160 file/controller and HTTP checks pass. Actual UI load/orbit/controls remain blocked by service_info bridge; no browser approval claimed.')}
for i in check['items']:i['fulfillment'],i['evidence']=judgments[i['id']]
scores={s:sum(i['weight']*i['fulfillment'] for i in check['items'] if i['state']==s) for s in ['closed','open']};assert min(scores.values())>=90
gates={k:True for k in check['hard_gates']};gates['actual_r160_viewer']=False;check.update(scores=scores,hard_gates=gates,status='Reference targets passed, actual browser gate blocked',rubric_criteria_weights_photos_unchanged_from=frozen_commit,method='Frozen32 fulfilled1/partial0.5/unreviewed0; not physical accuracy');dump(m/'qa/checklist.json',check)
unknown=['Official maximum door angle unconfirmed;160 software cap and150 approximate photo pose','Hidden fixed pivot, back-cover proxy and fine profile depths are reconstructed','Older/online E450 differs from newer Rev06 E405; closed nominal450 independently confirmed','Small radii, photo PBR/alpha, tiny printing and ice/egg tray grids not measured']
dump(m/'metadata/unconfirmed.json',dict(official_max_angle_deg=None,software_door_cap_deg=160,photo_pose_deg=150,factory_motion_verified=False,items=unknown))
outputs=[dict(path=p.relative_to(r).as_posix(),bytes=p.stat().st_size,sha256=sha(p)) for p in [*sorted((m/'source/v2').glob('*')),*sorted((m/'web').glob('*.glb'))] if p.suffix in ['.f3d','.step','.blend','.glb']];assert len(outputs)==6
images=['closed-front.png','closed-side.png','closed-threequarter.png','open-front.png','open-threequarter.png','cooling-detail.png','basket-detail.png'];proofs=[dict(path='qa/'+p,sha256=sha(m/'qa'/p)) for p in images];status='web_assets_ready_full_browser_review_blocked'
dump(m/'metadata/delivery-manifest.json',dict(sku='B053S14.AKOR',delivery_status=status,outputs=outputs,reference_scores=scores,physical_accuracy_percent=None,runtime_contract='integration/README-KO.md',controller='integration/b053-controller.mjs',motion_metadata='metadata/parts-motion.json',unconfirmed='metadata/unconfirmed.json',CAD_BLENDER_shared_parts=99,Blender_only_editable_texts=6,GLB_meshes=105,motion_clips=1,qa='qa/delivery-audit.json'))
dump(m/'qa/viewer-review.json',dict(passed=False,actual_full_browser_gate_passed=False,three_revision=160,actual_interactive_sha256=digest,programmatic_actual_GLB_r160_passed=True,HTTP_dependencies_passed=True,reference_scores=scores,visual_reference_targets_passed=True,actual_UI_observations='qa/browser-blocker.json',actual_GLB_render_proofs=proofs,production_deployed=False))
dump(m/'qa/delivery-audit.json',dict(passed=False,delivery_complete=False,source_modeling_complete=True,visual_review_complete=True,official_factory_data_complete=False,actual_r160_UI_verified=False,programmatic_r160_verified=True,current_source_hashes_verified=True,current_render_asset_hashes_verified=True,baseline_original_hashes_preserved=True,reference_scores=scores,physical_accuracy_percent=None,unconfirmed=unknown,actual_interactive_sha256=digest))
p=read(r/'docs/modeling/progress.json');p['models']['B053S14.AKOR'].update(status=status,complete=False,delivery_complete=False,source_modeling_complete=True,visual_review_complete=True,official_factory_data_complete=False,active_work=False,closed_score=scores['closed'],open_score=scores['open'],scores_are_reference_review_not_physical_accuracy=True,last_completed_stage='Visible geometry/material WIP finished;99 source solids/6 texts,7 actual GLB views and current-hash source/r160 checks archived',remaining=['Actual r160 UI bridge failed; final door/orbit/yaw/file-switch/console review pending',*unknown],next_resume='Review saved exact GLB in actual r160 when UI connection is available; next untouched model B053W14.AKOR.',outputs=outputs,delivery_manifest=(m/'metadata/delivery-manifest.json').relative_to(r).as_posix());dump(r/'docs/modeling/progress.json',p)
p['packaging_policy']=dict(individual_and_consolidated_ZIPs=True,refresh_after_each_model=True,aggregate_manifest='docs/modeling/aggregate-package.json',include_pending_UI_models_with_explicit_status=True,exclude_input_baseline_full_ZIP_cache_auto_backups=True);dump(r/'docs/modeling/progress.json',p)
queue=read(r/'docs/modeling/queue.json')
for x in queue['items']:
 if x['sku']=='B053S14.AKOR':x['status']=status
dump(r/'docs/modeling/queue.json',queue)
(r/'docs/modeling/NEXT.md').write_text(f'''# B053S14.AKOR — {status}

Source geometry/material WIP finished from original12 parts/53 history.99 shared
solids/6 BLEND texts/105 GLB meshes/1 clip. Closed{scores['closed']},open{scores['open']}
on unchanged32 criteria/weights/photos frozen in5cde393; not physical accuracy.
Exact443x501x450 nominal. Newer D395/E405 body/rear distinction; older E450
conflict preserved. Plastic shelf/drip pan,open cooling/ice area,right thermostat,
upper egg pocket and lower bottle basket; no lower drawer or freezer flap.
Original-source reopen/edit-revert/bounds0.05mm;14 selected clearance angles;
actual r160 zero-start clip/controller/intermediate/repeated clamp/root yaw pass.
Photo comparison corrected initial110deg WIP to150deg reconstruction pose;160deg
temporary cap remains manufacturer-unconfirmed. Do not copy a built-in linkage.
Seven own actual GLB renders archived. Actual browser controls/orbit/file switch
and console gate NOT completed: CUA service_info bridge unavailable. HTTP/Node
are not UI evidence. Current interactive SHA256:{digest}
Developer:models/lg/refrigerators/B053S14.AKOR/integration/README-KO.md.
Individual and consolidated6-model ZIPs outside Git; see package manifests and
docs/modeling/aggregate-package.json after packaging. No deployment performed.
Rebuild:revise_b053_blender.py and revise_b053_fusion.py; source/clearance,
viewer/verify-b053.mjs; render_b053.py closed/open/detail; actual UI; finalizer.
Do not rerun old WIP preparation over accepted final records. Prior model assets
and pending UI states preserved. Next untouched inventory:B053W14.AKOR.
After every following model refresh its individual ZIP and the consolidated ZIP.
''','utf8')
print(json.dumps(dict(sku='B053S14.AKOR',scores=scores,status=status,interactive_sha256=digest,actual_UI_verified=False)))
