"""Bind exported live Edge/r160 results, independently of real installation."""
from pathlib import Path
import json,hashlib,sys
R=Path(__file__).resolve().parents[2];sys.path.insert(0,str(R/'tools/modeling'))
from integrated_parts import write
D=R/'docs/modeling/integrated-panel-20261209';read=lambda p:json.loads(p.read_text('utf8'));sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 proof=D/'actual-browser/r160-batch-51-M876-overlap.json';v=read(proof);reg=read(D/'registry-51.json');rows={x['sku']:x for x in v['review']};assert v['revision']=='160' and len(rows)==51
 assert v['cabinet_contact_preview']['status']=='rendered_overlap' and not v['cabinet_contact_preview']['continuous_full_sweep_verified'];assert v['site_assessment']['field_approved']is False
 for c in reg['models']:
  q=rows[c['sku']];assert q['asset_sha256']==c['asset_sha256'] and q['contract_sha256']==c['contract_sha256'];assert q['runtime_controls_passed'] and q['unknowns_stay_pending'] and not q['field_approved'];assert q['physical_installation']=='needs_verification' and not q['motion_safety']['by_control']
 new=reg['models'][-4:]
 for c in new:
  q=rows[c['sku']];assert q['official_rear_mm']is None and q['no_automatic_placement_when_rear_unknown'];assert q['small_niche_preserves_rear_and_reports_protrusion']is None
  assert all(abs(n-1)<1e-8 for n in q['accepted_fractions'].values());m=R/c['model_path']
  for name in ['qa/runtime-r160.json','metadata/motion-verification.json','metadata/delivery-manifest.json']:
   p=m/name;b=read(p);b.update(actual_browser_QA='runtime_controls_passed',actual_browser_proof=proof.relative_to(R).as_posix(),actual_browser_proof_sha256=sha(proof),physical_installation='needs_verification')
   if name.endswith('delivery-manifest.json'):b['delivery_status']='web_developer_visualization_delivery_physical_installation_unverified'
   write(p,b)
  p=m/'qa/visual-review.json';b=read(p);b.update(actual_browser_runtime_passed=True,manual_r160_visual_review=('closed_and_individual_upper_open'if c['sku']=='M272PR34BL'else'closed_all_open_rotation_reset_closed'if c['sku']=='RSK221JVPR'else'batch_rendered_controls_only; Cycles reference comparison separate'));write(p,b)
 summary=dict(date='2026-12-09',browser='Microsoft Edge',three_revision='160',models=51,individual_controls=sum(q['individual_controls_tested']for q in rows.values()),all_model_runtime_controls_passed=True,configured_travel_limited_models=0,all_model_closed_reset_rotations_and_independent_clone_passed=True,actual_full_physical_sweep_verified=False,physical_installation='needs_verification',field_approved=False,appearance_accuracy_percent=None,manual_visual_cases={'M876GBB582.AKOR':'closed/open/90degree rotation/reset/closed; cabinet overlap warning appears when open and clears when closed; physical full-motion item pending','M272PR34BL':'closed body/spec/type plus individual upper door exactly115deg and temporary label','RSK221JVPR':'closed/all main doors+covers+containers open/90degree rotation/reset/closed; temporary labels'},proof=proof.relative_to(R).as_posix(),proof_sha256=sha(proof),viewer_sha256=sha(R/'tools/modeling/installation/viewer.mjs'),earlier_registry_type_failure_fixed=True,unknown_rear_does_not_claim_placement_or_protrusion=True,production_deployed=False)
 write(D/'live-browser-summary.json',summary)
 p=D/'handoff.json';b=read(p);b.update(actual_r160_browser_QA='runtime_passed_51_manual_visual_subset',actual_browser_runtime_models=51,actual_browser_report='live-browser-summary.json',all_51_actual_physical_paths_verified=False,new_site_checks=28);b.pop('current_actual_browser_review',None);write(p,b)
 p=D/'runtime-verification.json';b=read(p);b['actual_browser_QA']='separately_verified_runtime_51_see_live_browser_summary';[q.update(actual_browser_QA='runtime_controls_passed_see_actual_browser_proof')for q in b['models']];write(p,b)
 p=R/'docs/modeling/progress.json';b=read(p);b['integrated_panel_20261209'].update(status='web_developer_visualization_delivery_physical_installation_unverified',actual_r160_browser_QA='runtime_passed_51_manual_visual_subset',actual_browser_runtime_models=51,actual_browser_report='docs/modeling/integrated-panel-20261209/live-browser-summary.json',next='Exact-model hinge opening plan/top video, maximum protrusion, ventilation free area, M272 depth datum; whole physical installation remains pending');b['browser_runtime_followup_20261209']=dict(models=51,actual_r160_runtime_passed=True,source_and_asset_hashes_matched=True,manual_appearance_review_subset_only=True,earlier_three_latest_asset_runtime_passed=['G646GBB341.AKOR','M876GBB582.AKOR','P606GBB092.CKOR'],physical_installation='needs_verification',production_deployed=False);write(p,b)
 note='''# 현재 전달본: 51종 원본 + 실제 Edge/r160 동작 검사 — 2026-12-09

기존47종과 추가 가구도어 부착형4종의 실제 GLB를 Edge/r160에서 불러와 개별 제어·닫힘 복귀·독립 복제·0/90/180/270/360회전을 검사했다.51/51 동작 완료, 설정된 시각화 인출 제한0종이다. live-browser-summary.json과 뷰어에서 내려받은 actual-browser JSON이 증거다. 기존3종 현 v5도 이 자동 동작 검사에 포함됐다. 수동 외관 확인은 M876/M272좌경첩/RSK우경첩 사례이며, 전51종 실물 외관90점/연속 물리 경로/현장 승인이라는 뜻이 아니다.

M876 문-가구장 겹침 경고를 실제 화면에서 확인했다. 닫힘 정적 치수/방열 여유와 개폐 공간을 구분한다. 새 장도 개폐 경로를 포함해 제작해야 하며 기존 장은 실제 치수를 자동 확장하지 않는다. 새4종의115도는 공식 도해 자세를 따른 임시 제한이다. 최대각·경첩 경로·인출량·개별 방열값/환기 유효면적은 미확인으로 유지했다.

다음 근거: 정확 모델 전체 개폐 평면도 또는 실물 상면 영상 및 본체 기준 최대 돌출량, 전용 설치 상세와 연속 흡배기 유효 면적, M272 사양565/도해545mm 깊이 기준면 확인. 최신 ZIP은 integrated-panel-20261209/aggregate-package.json의 combined_51을 사용한다. 이전 ZIP은 보존했으며 운영 배포하지 않았다.
'''
 (D/'NEXT.md').write_text(note,encoding='utf8',newline='\n');p=R/'docs/modeling/NEXT.md';old=p.read_text('utf8');p.write_text('<!-- live-r160-51-20261209 -->\n'+note+'\n<!-- earlier-records-preserved -->\n'+old,encoding='utf8',newline='\n')
 print('ACTUAL_EDGE_R160_51_FINALIZED',summary['individual_controls'],flush=True)
if __name__=='__main__':main()
