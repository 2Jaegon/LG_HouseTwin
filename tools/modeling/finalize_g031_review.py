"""Record observed manual rubric and bind completed QA to exact current binaries."""
from pathlib import Path
import json,hashlib,subprocess
R=Path(__file__).resolve().parents[2];M=R/'models/lg/refrigerators/G646GBB031.AKOR'
def read(p):return json.loads(p.read_text('utf8'))
def write(p,q):p.write_text(json.dumps(q,ensure_ascii=False,indent=2)+'\n','utf8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
for name in ['fusion-reopen','blend-reopen','closed-file-check','motion-regression','asset-pose-check','installation-regression','viewer-review','visual-sweep']:
 assert read(M/'qa'/f'{name}.json')['passed'],name
spec=read(M/'metadata/parts-motion.json');assert spec['clip_count']==16 and len(spec['drawers'])==10
for name,ext in [('fusion-reopen','f3d'),('blend-reopen','blend')]:assert read(M/'qa'/f'{name}.json')['source_sha256']==sha(M/'source/v2'/f'G646GBB031-v2.{ext}')
assert read(M/'qa/fusion-reopen.json')['step_sha256']==sha(M/'source/v2/G646GBB031-v2.step')
for name in ['motion-regression','viewer-review','visual-sweep','top-motion-review']:
 assert read(M/'qa'/f'{name}.json')['asset_sha256']==sha(M/'web/G646GBB031-interactive.glb')
configs=list((M/'qa').glob('*-render-config.json'));assert len(configs)==5
for p in configs:
 q=read(p);assert sha(M/q['source_glb'])==q['source_sha256'];assert all((M/'qa'/f'{n}.png').exists() for n in q['views'])
for row in read(M/'metadata/lineage.json')['inputs']:
 assert sha(R/row['repo_path'])==row['sha256'];handoff=R.parent/'output/lg-fridge-continuation-20261130/LG-Refrigerator-Continuation-20261130'/row['handoff_relative_path'];assert sha(handoff)==row['sha256']
frozen=read(M/'qa/frozen-criteria.json');assert len(frozen['criteria'])==32 and all(x['score'] is None for x in frozen['criteria'])
partial={'closed_2_3':'Individual pocket grips reproduce the recess and follow each door; exact hidden molding not measured.',
 'closed_4_1':'Warm off-white/beige tone approximated from official photos; no calibrated color measurement.',
 'open_1_3':'Three bins per side and height hierarchy are present; exact molded fronts/wall profiles are approximations.',
 'open_4_1':'Metal Fresh material and UV/rack present; brushed grain and microscopic finish simplified.',
 'open_4_4':'Readable control/fresh labels and principal molding included; fine embossing/fastener details simplified.'}
review=[]
for x in frozen['criteria']:
 review.append(dict(x,score=.5 if x['id'] in partial else 1,assessment=partial.get(x['id'],'Observed criterion met in actual GLB views, file checks or actual r160 UI; not a physical measurement.')))
scores={state:sum(x['weight']*x['score'] for x in review if x['state']==state) for state in ['closed','open']}
assert scores==dict(closed=93.125,open=91.25)
write(M/'qa/reference-review.json',dict(sku=spec['sku'],reviewed='2026-12-02',frozen_criteria_sha256=sha(M/'qa/frozen-criteria.json'),denominators=dict(closed=100,open=100),scores=scores,physical_accuracy_percent=None,manual_visual_review=True,
 observed_views=['closed-front','closed-side','closed-threequarter','open-front','open-threequarter','freezer-detail','upper-detail','top-110','actual r160 front closed/open and independent32-step sequence'],criteria=review,
 remaining_engineering=read(M/'metadata/evidence-ledger.json')['engineering_gaps']))
logs=[]
for p in sorted((R/'tmp/priority-20261202').glob('g031-*.log')):
 t=p.read_text('utf8',errors='replace');lines=t.splitlines();keys=['G031_SAVED','Saved as','Finished glTF','passed','G031_ACTUAL','G031_SWEEP']
 logs.append(dict(path=p.relative_to(R).as_posix(),sha256=sha(p),bytes=p.stat().st_size,excerpts=[s for s in lines if any(k in s for k in keys)][-12:]))
write(M/'qa/current-tool-execution.json',dict(sku=spec['sku'],Fusion=dict(actual_native_application_execution=True,runner='tools/modeling/fusion/FridgeJobRunner/FridgeJobRunner.py',scripts=['inspect_priority_fusion.py','revise_g031_fusion.py','verify_g031_sources.py'],saved_source='source/v2/G646GBB031-v2.f3d',native_success_response=read(R/'tmp/cad-jobs/response.json'),revision_response=read(R/'tmp/priority-20261202/g031-full-fusion-response.json'),motion_in_Fusion=False),Blender=dict(actual_cli_execution=True,version='5.3.0',used_for=['source mesh continuation','materials','separate door/drawer hierarchy','16 actions','5 real GLB exports','saved blend reopen','actual GLB reimport/render and dense visual review']),ThreeJS=dict(version='0.160.0',actual_browser_UI=True,steps=32,production_installation_UI_tested=False),logs=logs))
files=[p for folder in ['source/v2','web'] for p in (M/folder).glob('*') if p.is_file()]
manifest=dict(sku=spec['sku'],delivery_status='reviewed_web_handoff_with_unverified_physical_motion',nominal_whd_mm=[914,1860,709],excluding_rear_handle_depth_mm=698,upper_official_max_deg=110,freezer_official_max_deg=None,freezer_temporary_software_max_deg=110,compound_motion_status='visualization_estimate',drawer_travel_status='visualization_estimate',door_and_drawer_installation_sweep='needs_verification',sources=[dict(path=p.relative_to(R).as_posix(),bytes=p.stat().st_size,sha256=sha(p)) for p in sorted(files)],parts='metadata/parts-motion.json',evidence='metadata/evidence-ledger.json',controller='integration/g031-controller.mjs',installation_gate='integration/g031-installation.mjs',reference_review_scores=scores,physical_accuracy_percent=None,actual_r160_UI_steps=32,production_deployed=False)
write(M/'metadata/delivery-manifest.json',manifest)
write(M/'metadata/installation-policy.json',dict(sku=spec['sku'],door_and_drawer_sweep='needs_verification',overall='needs_verification',physical_sweep_verified=False,visualization_must_not_approve_or_reject_installation=True,closed_body_separate=True,cabinet_positions=['behind','aligned','protruding'],separate_profiles=['manual_general','fit_max_single'],evidence='metadata/evidence-ledger.json',implementation='integration/g031-installation.mjs',required_measurements=read(M/'metadata/evidence-ledger.json')['engineering_gaps']))
p=R/'docs/modeling/progress.json';q=read(p);q['active_model']=spec['sku'];q['models'][spec['sku']].update(status='G031_web_handoff_complete_with_evidence_gated_physical_limits',complete=False,delivery_complete=True,active_work=False,closed_score=scores['closed'],open_score=scores['open'],physical_accuracy_percent=None,scores_are_reference_review_not_physical_accuracy=True,
 last_completed_stage='Saved/reopened/edit-reverted own Fusion/BLEND271 shared solids;275GLB meshes/fiveposes16clips; actual r16032steps, dense1176 display samples, fixed rubric closed93.125/open91.25',
 remaining=['Exact G646GBB031.AKOR upper/lower hinge trajectory and maximum side projection require model-specific drawing or measured top-view evidence','Independent freezer maximum opening angle and actual drawer travel/removal clearance unconfirmed; software110 and170/200/260mm remain temporary','Production HouseTwin installation integration is not present in this repository'],
 next_resume='Requested G031 modeling WIP finished. Resume only for a requested fix or exact-SKU engineering evidence; next model requires user direction.',door_and_drawer_sweep_status='needs_verification',
 web_handoff=dict(tested_three_revision=160,actual_browser_UI=True,UI_steps=32,local_installation_panel_verified=True,production_installation_tested=False,production_deployed=False,local_zip='output/lg-fridge-refined-20261202/G646GBB031-web-handoff.zip'))
write(p,q)
# Protect every other model's progress entry and source scope in this request.
prior=json.loads(subprocess.check_output(['git','show','f8c339b:docs/modeling/progress.json'],cwd=R).decode('utf8'))
assert all(q['models'][id]==x for id,x in prior['models'].items())
(R/'docs/modeling/NEXT.md').write_text('''# G646GBB031.AKOR 전달 정리 — 2026-12-02

현재 요청의 모델링 WIP·편집 원본·실제 r160 검수·개별 및 통합 ZIP까지 완료했다.
최종 상태와 해시는 모델 metadata/delivery-manifest.json, qa/viewer-review.json,
qa/reference-review.json, qa/package-manifest.json 및 docs/modeling/aggregate-package.json을 읽는다.

공식914×1860×709mm/후면 손잡이 제외698mm/상부110°를 구분했다.
냉동문110°, 축/복합 경로, 보존막70°, 선반210mm와 내부 서랍170/200/260mm는 시각화 임시값.
개폐 간섭은 옆장 뒤/같은선/앞 모두 확인 필요이며 운영 설치 화면 연결/배포는 하지 않았다.

필요 자료: G646GBB031.AKOR 상·하부 문 개폐 평면도 또는 실물 상면 영상,
본체 측면 기준 문/손잡이 최대 돌출량, 냉동문 공식 최대각, 서랍 실제 이동량·탈착 여유.
자료가 없으면 시각화 움직임을 설치 적합/불가로 승격하지 않는다.
이번 전달본은 여기서 재개 가능하며 다음 모델은 사용자 지시를 받고 진행한다.
다른 모델/공용 카탈로그와 기존 미추적 파일은 수정하지 않았다.
''','utf8')
print(json.dumps(dict(passed=True,scores=scores,render_configs=len(configs),source_files=len(files),other_model_progress_unchanged=True)))
