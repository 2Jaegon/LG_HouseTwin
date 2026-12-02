"""Record the completed manual photo review against the pre-revision rubric.

Scores below are a human visual assessment of the actually viewed comparison
sheets, not calculated from file existence and not physical accuracy claims.
"""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).parent))
from selected_batch import R,QUEUE,read,write,sha

OPEN_INDEX=[5,5,6,5,5,5,5,5,5,5,6,12,12,8,11,13]
NOTES={
'G646GBB021':'4 hinged doors, full middle shelf, white back, two deep plus two shallow upper bins, six freezer bins; no unlisted Fresh Custom/fold/KnockOn',
'G646MEE021':'own source; beige metal finish and full shelf; same photo-visible021 layout, not031 features',
'D646MEE021':'two upper hinges and two lower main pullouts, nested tray; full middle glass, no fold',
'H876GBB111':'1860mm glass case, right outer MagicSpace, one-stage shelf and lower door baskets',
'Q405MEE131':'697mm stacked pair of right hinges, two upper produce bins and three freezer bins; plain lower door liner',
'S836MDS002':'two full-height hinges with four decorative exterior panels; left five/right four door baskets; graphite metal',
'T876MEE012':'1787mm case, four main doors, one-stage shelf, no outer MagicSpace',
'T876MQQ1H1':'white metal exact-model photos; preserved T876MEE1H1 baseline derivative disclosed; right outer MagicSpace',
'H876GBB011':'1860mm glass case, four main doors, one-stage shelf; no outer MagicSpace',
'Q405MEE133':'own original and exact133 photos; stacked right hinges and narrow shelves/bins',
'D646SLL041':'stainless exterior, two upper hinges, lower pullout fronts and nested tray; one-stage shelf',
'S834MEE111':'two full-height main hinges, separate upper-right outer MagicSpace; left five/right four baskets',
'M876GBB231':'double independent outer MagicSpace, four split glass shelves, one-stage shelf, low multicorner trays and side LEDs',
'S836MEE022':'two full-height main hinges, beige metal, four interior bins; no outer MagicSpace',
'M616GBB0M1':'698mm shallow case, four split glass shelves, plain lower door backs and no fold/MagicSpace',
'T873MEE111':'1787mm case, right outer MagicSpace, plain glass shelf instead of fold; six lower drawers'
}
steps=samples=0
for i,x in enumerate(QUEUE):
 sku=x['sku'];model=sku.split('.')[0];m=R/'models/lg/refrigerators'/sku;s=read(m/'metadata/parts-motion.json');frozen=read(m/'qa/frozen-criteria.json')
 assert frozen['frozen_before_revision'] and all(r['score'] is None for r in frozen['criteria'])
 f=read(m/'qa/fusion-reopen.json');b=read(m/'qa/blend-reopen.json');v=read(m/'qa/viewer-review.json');n=read(m/'qa/motion-regression.json');sweep=read(m/'qa/visual-sweep.json')
 source=list((m/'source/v2').glob('*'));assets=list((m/'web').glob('*.glb'))
 assert len(source)==3 and len(assets)==len(s['asset_kinds'])
 for q in [f,b,v,n,sweep]:assert q['passed']
 assert f['source_sha256']==sha(m/f'source/v2/{model}-v2.f3d') and f['step_sha256']==sha(m/f'source/v2/{model}-v2.step')
 assert b['source_sha256']==sha(m/f'source/v2/{model}-v2.blend')
 for q in [v,n,sweep]:assert q['asset_sha256']==sha(m/f'web/{model}-interactive.glb')
 assert v['actual_browser_UI_verified'] and v['final_sequence_console_errors']==[]
 for row in read(m/'metadata/lineage.json')['inputs']:assert sha(R/row['repo_path'])==row['sha256']
 render=[]
 for kind in ['closed','open']+(['magic-open'] if s['configuration']['magic_count'] else []):
  cfg=read(m/f'qa/{kind}-render-config.json');assert cfg['actual_reimport'] and cfg['source_sha256']==sha(m/cfg['source_glb'])
  render.extend(dict(path='qa/'+view+'.png',sha256=sha(m/'qa'/f'{view}.png'),source_glb=cfg['source_glb'],source_glb_sha256=cfg['source_sha256']) for view in cfg['views'])
 # Recorded after viewing four final 4-model comparison sheets and five MagicSpace views.
 deductions={'closed_4_1':(.5,'Photo tone differs under neutral render lighting; RGB is estimated, not colorimetrically measured.'),'closed_4_2':(.5,'Coat/metal response present, but studio highlight shape and brushed grain are simplified.'),'open_1_2':(.5,'Counts, hollow volumes and main front shapes match; small molded steps/ribs are simplified.'),'open_4_2':(.5,'Distinct glass/clear/smoky materials present; exact tint/optical response is estimated.'),'open_4_4':(.5,'Fine molding, tiny labels and control graphics are simplified.')}
 if model in ['S836MDS002','D646SLL041']:deductions['closed_4_1']=(0,'Graphite/stainless material category matches, but absolute studio-photo tone and reflection gradient are not reproduced by this neutral render.')
 rows=[]
 for row in frozen['criteria']:
  factor,note=deductions.get(row['id'],(1,'Reviewed against exact-model photographs and applicable configuration; '+NOTES[model] if row['id'].endswith('_1') else 'Visible arrangement/structure or bounded software operation verified; does not certify physical mechanism.'))
  rows.append(dict(row,score=factor,points=round(row['weight']*factor,4),review_note=note))
 scores={state:round(sum(row['points'] for row in rows if row['state']==state),4) for state in ['closed','open']}
 assert min(scores.values())>=90
 q=dict(sku=sku,date='2026-12-02',method='Manual visual review of exact gallery against final fresh-import GLB renders; fixed pre-revision32-item rubric, no changed denominator',frozen_criteria_sha256=sha(m/'qa/frozen-criteria.json'),scores=scores,physical_accuracy_percent=None,engineering_hinge_accuracy_scored=False,official_photo_paths=[s['configuration']['gallery'][1],s['configuration']['gallery'][OPEN_INDEX[i]]],configuration_review=NOTES[model],render_evidence=render,criteria=rows,limitations=['Lighting and photographed door pose differ; maximum-angle and intermediate physical path cannot be recovered from photographs.','Review covers requested web visualization quality, not manufacturer CAD or installation approval.','Fine molds, tiny graphics, brushed grain and exact optical tint remain simplified; recorded deductions apply.'])
 write(m/'qa/reference-review.json',q)
 cad=read(m/'qa/cad-revision.json');logs=[]
 for name in [f'{sku}-full.log',f'{sku}-full-reopen.log',f'{sku}-r160-file.log']:
  p=R/'tmp/priority-20261202'/name
  if p.exists():
   lines=p.read_text('utf8',errors='replace').splitlines();logs.append(dict(path=p.relative_to(R).as_posix(),sha256=sha(p),excerpts=[z for z in lines if any(t in z for t in ['SELECTED_SAVED','Saved as','"passed"','Blender 5.3','ERROR OpenImageIO'])][-6:]))
 audit=dict(sku=sku,Fusion=dict(actually_used=True,native_runner='tools/modeling/fusion/FridgeJobRunner/FridgeJobRunner.py',operations=['import preserved own baseline','retain original bodies/history, revise hollow solids and detail geometry','save F3D/STEP, reopen F3D, edit/revert dimension parameter, check timeline and bounds'],original_bodies=cad['retained_original_bodies'],original_history=cad['retained_original_history'],final_bodies=f['shared_parts_checked'],evidence=f),Blender=dict(actually_used=True,version='5.3.0',operations=['open preserved own BLEND baseline','retain original meshes, hollow/detail meshes','PBR materials, door/drawer parenting, independent bounded actions','save BLEND, export actual static and animated GLBs','reopen saved BLEND and vertex edit/revert','fresh GLB imports for renders and sampled geometry review'],evidence=b),Three=dict(actually_used=True,version='0.160.0',scope='GLTFLoader file checks and actual local browser runtime control/rotation/labels, installation pending gate; does not revise CAD or manufacture kinematics',file_evidence=n,browser_evidence=v),execution_logs=logs,thumbnail_warning='Blender log may report inability to write the external user thumbnail cache. Saved BLEND/GLB success was separately verified by hashes and reopen; no thumbnail cache is packaged.',source_files=[dict(path=p.relative_to(m).as_posix(),sha256=sha(p)) for p in source])
 write(m/'qa/current-tool-execution.json',audit)
 (m/'qa/TOOL-USAGE-AUDIT-KO.md').write_text(f'''# {sku} 실제 도구 사용 — 2026-12-02

Fusion을 실제로 실행해 보존 원본 {cad['retained_original_bodies']}바디·{cad['retained_original_history']}이력을 이어서 수정했다.
source/v2/{model}-v2.f3d와 .step을 저장했고, 저장된 F3D를 다시 열어 매개변수 편집/원복·이력 오류·공유 경계0.05mm를 확인했다.
실행은 기존 FridgeJobRunner의 native adsk 작업이며 설치 사실만으로 사용했다고 집계하지 않았다.
증거: cad-revision.json, fusion-reopen.json, current-tool-execution.json의 현재 파일 해시.

Blender5.3에서 source/baseline의 실제 BLEND를 열어 원래 메시를 유지하고 재질·속이 빈 내부·문/서랍 계층·{s['clip_count']}개 액션을 작성했다.
source/v2/{model}-v2.blend와 web/{model}-*.glb {len(assets)}종을 실제 저장·내보냈다.
저장 BLEND 재열기·정점 편집/원복은 blend-reopen.json, 실행 로그 경로/발췌/해시는 current-tool-execution.json에 있다.
외부 썸네일 캐시 쓰기 경고는 별도이며 원본 저장·재열기와 GLB 해시는 통과했다.

Three.js r160에서는 GLB 로딩·개별 문·수납·회전·임시 라벨·설치 확인필요 게이트를 구현하고 실제 로컬 화면에서 {v['steps']}단계를 조작했다.
viewer-review.json이 실제 화면 검수, motion-regression.json은 별도의 파일 검수다.
닫힘·열림 비교 PNG는 실제 GLB를 새로 가져와 만든 이미지이며 *-render-config.json에 출처 해시가 있다.

시각화 메시 이동은 {sweep['total_samples']}개 중간 표본에서 검토했다. 전 구간 연속 증명이나 실물 간섭 검증이 아니다.
공식으로 확인되지 않은 축·경로·문별 최대각·서랍 거리와 설치 간섭은 확인 필요로 남겼다.
운영 HouseTwin 화면 연결과 배포는 수행하지 않았다.
''','utf8')
 for p in source+assets:assert p.read_bytes()[:7]!=b'version'
 files=[dict(path=p.relative_to(m).as_posix(),bytes=p.stat().st_size,sha256=sha(p)) for p in source+assets]
 write(m/'metadata/delivery-manifest.json',dict(sku=sku,date='2026-12-02',final_files=files,scores=scores,physical_accuracy_percent=None,source_reopen_verified=True,actual_r160_UI_steps=v['steps'],sampled_motion_states=sweep['total_samples'],installation_sweep='needs_verification',official_upper_max_deg=s['configuration']['upper_official_max_deg'],all_other_unverified_ranges='explicit visualization estimates in parts-motion.json',integration=['integration/README-KO.md','integration/selected-controller.mjs','integration/selected-installation.mjs','integration/installation-policy.json'],derivative_of=read(m/'metadata/lineage.json').get('derived_from_model')))
 src=read(m/'references/sources.json');src['manual_review_status']='Targeted support-linked installation diagrams/text and selected interior/use sections reviewed; shared optional features filtered by exact gallery. Entire manual not claimed.';write(m/'references/sources.json',src)
 steps+=v['steps'];samples+=sweep['total_samples'];print('FINAL_REVIEW',sku,scores,flush=True)
progress=read(R/'docs/modeling/progress.json')
for x in QUEUE:
 sku=x['sku'];m=R/'models/lg/refrigerators'/sku;q=read(m/'metadata/delivery-manifest.json');s=read(m/'metadata/parts-motion.json')
 progress['models'][sku].update(status='developer_handoff_complete_unverified_engineering_separated',complete=False,delivery_complete=True,active_work=False,closed_score=q['scores']['closed'],open_score=q['scores']['open'],physical_accuracy_percent=None,last_completed_stage='Editable F3D/STEP/BLEND reopen passed; actual GLBs, final exact-photo rubric and live r160 UI completed',remaining=[sku+' model-specific hinge plan or measured top-view video and body-side maximum projection','Unconfirmed independent door limits and measured drawer travel/removal clearance; visualization labels retained','Physical whole-sweep installation verification and production host integration are outside completed visualization handoff'],actual_r160_UI_steps=q['actual_r160_UI_steps'],packaging='Individual and aggregate ZIP manifests in qa/package-manifest.json and docs/modeling/aggregate-package.json')
progress['active_model']=None;progress['workflow_preference']='User requested all selected models through WIP, review and ZIP without per-model questions; selected visualization handoffs completed.'
write(R/'docs/modeling/progress.json',progress)
priority=read(R/'docs/modeling/priority-20261202.json')
for x in priority['items']:
 p=progress['models'][x['sku']];x.update(status=p['status'],delivery_complete=p.get('delivery_complete',False),closed_score=p['closed_score'],open_score=p['open_score'])
priority['all_selected_visualization_handoffs_complete']=all(x.get('delivery_complete') for x in priority['items']);write(R/'docs/modeling/priority-20261202.json',priority)
assert steps==430 and samples==5768
(R/'docs/modeling/NEXT.md').write_text('''# 전체 지정 모델 전달 상태 — 2026-12-02

지정19개와 기존 G646GBB341 전달본의 시각화 작업을 마쳤다. 이번 요청에서 남은16개의 WIP를 이어서 완료했다.
다음 모델 지시를 기다리는 제작 WIP는 없다. 기존11개 전달본을 포함한 통합 ZIP은27개 모델이다.
편집 원본 F3D/STEP/BLEND, 실제 GLB, 근거·검수·개별 제어 자료를 모델별로 저장했다.
이번16개는 실제 r160 화면430단계, 중간 메시 이동5768표본, 원본 재열기를 확인했다.
사진 재현 점수와 실물 정확도를 구분한다. T876MEE1H1의 과거 승인 범위는 미평가 점수 그대로 보존했다.

개별 ZIP: output/lg-fridge-refined-20261202/<모델>-web-handoff.zip
통합 ZIP: output/lg-fridge-refined-20261202/LG-fridges-all-handoff-20261202.zip
실제 로컬 경로는 저장소 상위 프로젝트 폴더 기준이다. ZIP은 중복 대용량 파일이므로 Git에는 넣지 않고 SHA256 매니페스트를 남긴다.

T876MQQ1H1은 자체 기존 원본이 없어 T876MEE1H1의 보존 원본에서 파생했으며 exact-model 사진·규격·구성의 일치와 색상 차이를 lineage.json에 명시했다.
제조사 CAD 동일성·공용 설명서의 다른 모델 개폐치수·기구 경로를 전용하지 않았다.

다음 재개는 제작 대기가 아니라 실물 근거 확보 후의 검증이다. 모델별 문 개폐 평면도 또는 실물 상면 영상,
본체 측면 기준 문/손잡이 최대 돌출량, 공식 미확인 문별 최대각과 서랍 실측 이동량/탈착 여유가 필요하다.
이 자료 전에는 임시 애니메이션과 상관없이 옆장 개폐 간섭을 확인 필요로 반환한다.
일반 이격은 개별 공식 근거·조건과 별도 표시한다. 운영 서비스 연결·배포는 하지 않았다.
''','utf8')
print('FINAL_ALL',len(QUEUE),steps,samples)
