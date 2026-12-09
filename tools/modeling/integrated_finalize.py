"""Record actual source/file checks without claiming browser or field approval."""
from pathlib import Path
import json,sys,hashlib,subprocess
R=Path(__file__).resolve().parents[2];sys.path.insert(0,str(R/'tools/modeling'))
from integrated_parts import MODELS,write
D=R/'docs/modeling/integrated-panel-20261209'
read=lambda p:json.loads(p.read_text('utf8'));sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()

def main():
 runtime=read(D/'runtime-verification.json');assert runtime['passed'] and len(runtime['models'])==4
 fusion=[];reviews=[]
 for c in MODELS:
  model=c['model'];m=R/'models/lg'/c['category']/model;b=read(m/'qa/blend-source.json');f=read(m/'qa/fusion-source.json');g=read(m/'qa/runtime-r160.json');render=read(m/'qa/render-review.json');fusion.append(dict(proof=(m/'qa/fusion-source.json').relative_to(R).as_posix(),**f))
  assert b['actual_saved_and_reopened'] and f['STEP_reopened'] and f['STEP_reopened_body_count']==f['body_count']
  manifest=read(m/'metadata/delivery-manifest.json')
  for row in manifest['files']:assert sha(m/row['path'])==row['sha256'],row['path']
  for x in render['images']:assert sha(m/x['actual_source_glb'])==x['source_sha256'] and sha(m/x['path'])==x['sha256']
  assert not g['drawer_contact_limits'] and all(abs(v-1)<1e-8 for v in g['configured_full_open_fractions'].values())
  write(m/'metadata/motion-verification.json',dict(sku=model,asset_sha256=g.get('asset_sha256',manifest['installation_contract'].get('asset_sha256',read(m/'metadata/parts-motion.json')['asset_sha256'])),configured_full_extension='configured_visual_travel_reached',limited_drawers=[],native_full_pose_surface_crossings=None,actual_physical_path_verified=False,physical_installation='needs_verification',actual_browser_QA='pending',r160_file_test='qa/runtime-r160.json',note='File clips at five poses, visual drawer guard and clone/rotation checks passed. This is neither continuous physical swept-volume certification nor actual browser QA.'))
  review=dict(sku=model,reviewed_date='2026-12-09',method='Actual exported closed/open GLBs freshly imported into Blender Cycles, then visually compared with exact official B2B photographs.',closed=dict(body_dimensions_match_official=True,separate_customer_panel_example=True,reviewed=True),opened=dict(main_two_doors_and_shelf_or_container_layout_reviewed=True,materials_and_glass_reviewed=True,reviewed=True),physical_accuracy_percent=None,ninety_point_claim=False,limits=['Internal component dimensions, hinge path, cover/rail travel and fine printing reconstructed from photographs; not measured.','These renders are not a WebGL r160 screen test.','Do not equate code checks with appearance score or field approval.'],reference_family='RSK221JVP'if model.startswith('RSK')else'M272PR34',render_proof='qa/render-review.json',actual_browser_QA='pending');write(m/'qa/visual-review.json',review);reviews.append(review)
  manifest.update(delivery_status='sources_and_r160_file_checks_saved_browser_QA_pending',actual_Fusion_proof='qa/fusion-source.json',actual_Blender_proof='qa/blend-source.json',actual_r160_file_checks='qa/runtime-r160.json',actual_browser_QA='pending',visual_review='qa/visual-review.json',physical_appearance_accuracy_percent=None,physical_installation='needs_verification');write(m/'metadata/delivery-manifest.json',manifest)
 write(D/'fusion-execution.json',dict(models=fusion,actual_F3D_and_STEP_saved_reopened=True,other_workers_documents_excluded=True));write(D/'visual-review.json',dict(models=reviews,actual_browser_QA='pending',physical_installation='needs_verification'))
 test=json.loads(subprocess.check_output(['node','tools/modeling/installation/verify_cabinet_contact.mjs'],cwd=R,text=True));write(D/'cabinet-contact-regressions.json',test)
 progress=read(R/'docs/modeling/progress.json');progress['integrated_panel_20261209']=dict(models=[c['model']for c in MODELS],total_combined_delivery_models=51,existing_47_registry_preserved=True,status='sources_and_r160_file_checks_saved_browser_QA_pending',runtime_assertions=runtime['assertions'],cabinet_warning_checks=test['synthetic_checks'],current_M876_overlap_reproduced=True,actual_Fusion_and_Blender_saved_reopened=True,actual_r160_browser_QA='pending',physical_installation='needs_verification',production_deployed=False,next='Actual WebGL r160 individual controls/reset/rotation and cabinet-warning screen review; exact-model hinge law, thermal gaps, ventilation free area and M272 depth datum confirmation');write(R/'docs/modeling/progress.json',progress)
 nexttext='''# 가구도어 부착형4종 · 가구장 개폐 경고 — 2026-12-09

M272PR34BL/BR 및 RSK221JVPL/PR의 실제 F3D·STEP·BLEND·5개 GLB를 저장하고 파일을 다시 열어 확인했다. 기존47종 레지스트리와 바이너리는 보존했다. 별도 registry-51.json 및 ?catalog=integrated51로 선택한다. 새4종의 개별 방열 이격은 미확인으로 두고 공식 전용 개구부564×1800×570mm와 환기 샤프트를 별도로 연결했다.115도는 공식 도해 자세이며 최대각/경로 인증이 아니다.

M876 현재 파일에서 문과 장 옆판 겹침을 재현하고 현재 화면 자세의 삼각형-판 체적 접촉 경고를 추가했다. 정적 닫힘 치수는 완전 개폐 제작 치수가 아니다. 실제 설치는 확인 필요다. r160 파일 시험679개, 가구 접촉 합성 검사32개 통과는 실제 WebGL 화면 검수/현장 승인과 별개다. 실제 브라우저 검수는 pending이며 기존3종의 대기 기록도 유지한다.

다음: WebGL 가능한 허용 브라우저에서 새4종 및 기존3종 최신 GLB 개폐/회전/개별 제어와 겹침 경고를 확인한다. 정확 모델 전체 경첩 개폐 평면도/실물 상면 영상·최대 돌출, 환기 유효 면적·전용 설치 상세, M272의565/545mm 기준면 차이를 확보한다. 웹 개발 대상 https://lg-housetwin.pages.dev/#/new 에는 배포하지 않았다.
'''
 (D/'NEXT.md').write_text(nexttext,encoding='utf8',newline='\n');p=R/'docs/modeling/NEXT.md';old=p.read_text('utf8');marker='<!-- integrated-panel-20261209 -->';
 if marker not in old:p.write_text(marker+'\n'+nexttext+'\n<!-- previous-modeling-record -->\n'+old,encoding='utf8',newline='\n')
 print('FINALIZED_ACTUAL_FILE_PROOFS',len(MODELS))
if __name__=='__main__':main()
