"""Bind the fourteen actual source revisions without certifying physical installation."""
from pathlib import Path
import json, hashlib, argparse
R=Path(__file__).resolve().parents[3]
M=R/'docs/modeling/motion-self-collision-20261208'; D=M/'geometry-v4'; OLD=R/'docs/modeling/installation-20261204'
read=lambda p:json.loads(p.read_text('utf-8-sig'))
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,v):
 with p.open('w',encoding='utf8',newline='\n') as f: f.write(json.dumps(v,ensure_ascii=False,indent=2)+'\n')
def prefix(p,start,end,note):
 s=p.read_text('utf-8-sig') if p.exists() else ''
 if start in s:s=s.split(end,1)[-1].lstrip()
 p.write_text(start+'\n'+note+'\n'+end+'\n'+s,encoding='utf8')
def main(final=False):
 plan=read(D/'revision-plan.json'); reg=read(OLD/'registry.json'); report=read(D/'verification.json')
 checked=read(D/'source-runtime-regressions.json'); blend=read(D/'blend-reopen.json'); body=read(D/'sampled-door-body.json')
 assert len(plan['models'])==14 and checked['passed'] and blend['passed'];assert len(body['models'])==14
 assert len(checked['models'])==len(blend['models'])==14
 blocked=[x['sku']for x in report['models']if x['configured_full_extension']=='blocked_by_rendered_contact']
 assert len(report['models'])==47 and not blocked and report['physical_kinematics_verified_models']==0
 report.update(closed_mesh_geometry_preserved=False,closed_nominal_envelopes_preserved=True,source_graphics_modified_models=['P606GBB092.CKOR']);write(D/'verification.json',report)
 cumulative=[c['sku']for c in reg['models']if c.get('motion_revision')];new={p['sku']for p in plan['models']};assert len(cumulative)==20
 if final:
  live=read(D/'r160-live-review.json');assert live['revision']=='160' and len(live['review'])==47 and live['review_summary']['configured_full_extension_blocked']==0
  for c in reg['models']:
   q=next(x for x in live['review']if x['sku']==c['sku']);assert q['asset_sha256']==c['asset_sha256'] and q['contract_sha256']==c['contract_sha256'] and q['physical_installation']=='needs_verification'
 changes=[]
 for c in reg['models']:
  m=R/c['model_path']; mf=read(m/'metadata/delivery-manifest.json');v=read(m/'metadata/motion-verification.json');assert v['asset_sha256']==c['asset_sha256']
  mf['motion_verification']=dict(path='metadata/motion-verification.json',sha256=sha(m/'metadata/motion-verification.json'),configured_full_extension=v['configured_full_extension'],physical_kinematics='needs_verification',verification_complete=False)
  if c['sku'] in cumulative:
   current='geometry-v4' if c['sku']in new else 'geometry-v3'
   mf['motion_revision']['QA']='source reopened, exported clips/runtime matched; actual r160 checked' if final else 'source reopened, clips/runtime matched; browser review pending'
   mf['installation_layout']['source_and_GLB_geometry_unchanged']=False
   mf['installation_layout']['closed_mesh_geometry_preserved']=c['sku']!='P606GBB092.CKOR';mf['installation_layout']['closed_nominal_envelope_preserved']=True
   mo=read(m/'metadata/parts-motion.json')
   for id,h in mo.get('hinges',{}).items():
    lim=h.get('reference_pose',{}).get('limits',{})
    if lim.get('previous_software_max_deg',h['max_deg'])!=h['max_deg']:
     assert h.get('official_max_deg') is None
     changes.append(dict(sku=c['sku'],control=id,previous_temporary_deg=lim['previous_software_max_deg'],temporary_photo_pose_deg=h['max_deg'],official_maximum_deg=None))
   note='# 현재 문·서랍 동작 전달본 v4\n\n'+c['asset']+' + integration/motion-v4-controller.mjs + metadata/parts-motion.json을 함께 사용한다. 편집 원본은 '+Path(mf['motion_revision']['source']).relative_to(c['model_path']).as_posix()+'이며 닫힌 CAD 고정 형상은 source/v3 F3D/STEP를 보존했다. 외형 규격·재질·서랍 치수·인출량은 유지하고 문 위치/회전 클립을 보완했다. 공식 사진·연결 영상에 따른 시각화 재구성이며 실제 축·복합 경첩 법칙·미확인 최대각·레일 인출량과 설치 적합은 확인 필요다. 임시 표시각은 제조사 최대각이 아니다. 상세 근거와 검수: docs/modeling/motion-self-collision-20261208/'+current+'/DEVELOPER-HANDOFF.md. 전체 최신 요약은 geometry-v4를 따른다.\n'

   if c['sku']=='P606GBB092.CKOR':note+='\nP606 최신 편집 원본은 source/v4r2/P606GBB092-v4r2.blend다. 기존 v4도 보존했다. 상부2곳·냉동칸2곳 측벽 라이너에 표시용 내측1mm 차이를 줘 본체와 겹친 면의 줄무늬를 제거했다. 뒤판은 기존 위치를 유지했다. 실측 치수가 아니며 제품 외형·문/서랍 크기·동작은 바꾸지 않았다.\n'
   p=m/'README.md';s=p.read_text('utf-8-sig').replace('GLB·Fusion·Blender 원본과 문 동작은 그대로 보존했다.','이전 GLB·CAD·BLEND는 보존했으며 현재 문 동작은 v4 보완을 따른다.');marker='\n## 문 동작 v4 — 2026-12-08\n';p.write_text(s.split(marker)[0]+marker+'\n'+note,encoding='utf8')
   for name in ['README-KO.md','integration/INSPECTION-KO.md']:
    if (m/name).exists():prefix(m/name,'<!-- current-motion-v4 -->','<!-- previous-motion-delivery -->',note)

  if c['sku']=='P606GBB092.CKOR':
   sp=m/'metadata/motion-safety.json';safe=read(sp);safe.update(geometry_and_original_native_controllers_preserved=False,previous_versions_preserved=True,active_graphics_change='four side liners separated1mm inward for rendering; nominal envelope and motion unchanged');write(sp,safe);mf['motion_safety']['sha256']=sha(sp)
  write(m/'metadata/delivery-manifest.json',mf)
 modules=['viewer.mjs','rig-adapter.mjs','self-collision.mjs','motion-verification.mjs','reconstruct_g646_pose.mjs','reference-pose.mjs']
 q=read(M/'handoff.json');q.update(status='all_configured_preview_travel_reached_physical_unverified',verification_complete=False,configured_full_extension_blocked_models=[],physical_kinematics_verified_models=0,verification_report='docs/modeling/motion-self-collision-20261208/geometry-v4/verification.json',newly_revised_models=sorted(new),source_motion_modified_models=cumulative,previous_original_CAD_BLEND_GLBs_preserved=True,canonical_GLBS_replaced_by_versioned_v4_assets=20,actual_r160_runtime_checked_models=47 if final else None,runtime_module_sha256={f:sha(R/'tools/modeling/installation'/f)for f in modules},asset_geometry_preserved=False,closed_mesh_geometry_preserved=False,closed_nominal_envelope_preserved=True,P606_graphics_only_liner_offset=True,GLB_clips_unmodified=False)
 q['additional_body_contact_models']=[x['sku']for x in body['models']if x['surface_crossings']];q['scope']='20 cumulative photo-guided door source/GLB revisions. Fixed-door continuous linear drawer contact check; one-degree external-body samples for new14. Not continuous rotational certification or real hinge/rail/installation approval.';write(M/'handoff.json',q)
 v=dict(revision='remaining14-photo-guided-20261208-v4',verification_run_complete=final,verification_complete=False,newly_revised_models=sorted(new),source_motion_modified_models=cumulative,closed_mesh_geometry_preserved=False,closed_nominal_envelope_preserved=True,source_graphics_modified_models=['P606GBB092.CKOR'],graphics_change_scope='P606 four internal side liners moved1mm inward to separate coplanar Body surfaces; rear panel restored; not a measured dimension; other closed meshes unchanged',canonical_GLBs_modified=True,all_previous_source_and_GLBs_preserved=True,runtime_checked_models=47 if final else None,configured_full_extension_blocked_models=[],physical_kinematics_verified_models=0,official_angle_limits_preserved=True,drawer_dimensions_and_travel_preserved=True,temporary_preview_caps_changed=changes,G646GBB341_freezer_temporary_limit_deg=110,additional_body_contact_review=dict(models=[x['sku']for x in body['models']if x['surface_crossings']],passed=body['passed'],scope=body.get('scope','One-degree external-body samples, retaining unverified liner/frame/mullion contacts; not continuous rotational certification'),physical_installation='needs_verification'),production_deployed=False,next_required_evidence=['Exact-SKU main/freezer/MagicSpace door opening plan or fixed-camera real top-view video through full motion, including body-side datum and maximum protrusion','Exact-SKU drawer outer geometry, rail travel and applicable bin/removal procedure','Factory hinge axes/linkage and model-specific intermediate paths; scene geometry and adjacent furniture must be surveyed separately'])
 write(D/'handoff.json',v)
 old=read(OLD/'handoff.json');old['current_revision_tool_use']={'Fusion':'Not used or edited during this fourteen-model revision. Existing v3 closed CAD F3D/STEP preserved and hash checked.','Blender':'Actually opened each of fourteen own v3 BLEND sources, rebaked door location/rotation actions, saved v4 BLEND and exported closed/open/animated inspection GLBs; then reopened all14 BLENDs and GLBs and compared closed mesh bounds. Vertex edit/revert without save confirms editable sources. Evidence: geometry-v4/*-blend.json and blend-reopen.json.','Three.js':'Actual exported clips versus active runtime at 61 samples per revised door; MagicSpace parent and P606 auxiliary tray tests. Actual r160 47-model UI controls/placement/rotation review is separate from real hinge and installation verification.'};old['motion_revision']='docs/modeling/motion-self-collision-20261208/geometry-v4/handoff.json';write(OLD/'handoff.json',old)
 progress=read(R/'docs/modeling/progress.json');progress['remaining14_motion_revision']=dict(status='source_runtime_browser_complete' if final else 'source_runtime_complete_browser_pending',models=sorted(new),source='docs/modeling/motion-self-collision-20261208/geometry-v4/handoff.json',physical_installation='needs_verification',remaining_implementation_WIP=[] if final else ['actual r160 review and ZIP'])
 progress['installation_layout'].update(geometry_preserved=False,closed_nominal_envelopes_preserved=True,graphics_change_scope='P606 four side-liner display offsets only');progress['motion_geometry_verification']=v;progress['motion_self_collision'].update(status=q['status'],raw_affected_models=0,guarded_affected_models=0,report='docs/modeling/motion-self-collision-20261208/handoff.json');write(R/'docs/modeling/progress.json',progress)
 note='# 남은14종 원본·동작 보완 — 2026-12-08\n\n14종의 기존 BLEND에서 문 동작을 보완해 새 source/v4 BLEND와 closed/open/inspection-v4 GLB를 저장했다. P606 최신본은 source/v4r2와 *-v4r2.glb이며 라이너 표시 차이만 추가했다. 이전6종과 합쳐20종이 새 원본 동작을 사용한다. 47종 모두 현재 설정한 시각화 인출에 도달하며 접촉 보호에 제한된 모델은0종이다. 이는 공식 전 인출량/실물 경로 검증이 아니다. 실제 설치 판정은47종 모두 확인 필요. 공식 최대각·추정 경로·임시값을 구분했다. G646GBB341 냉동문110도 임시 제한은 유지했다. 개발자 전달: docs/modeling/motion-self-collision-20261208/geometry-v4/DEVELOPER-HANDOFF.md. 통합 ZIP은 aggregate-package.json 기준. 운영 배포 없음.\n'
 (D/'NEXT.md').write_text(note,encoding='utf8');(M/'NEXT.md').write_text(note,encoding='utf8');prefix(R/'docs/modeling/NEXT.md','<!-- remaining14-source-v4 -->','<!-- previous-remaining14-next -->',note)
 hand='''# 14종 원본 동작 보완 및 47종 전달 — 2026-12-08

이번14종: G646GBB341, H876GBB011, H876GBB111, M616GBB0M1, M876GBB231, M876GBB582, P606GBB092, S834MEE111, S836MDS002, S836MEE022, T873MEE111, T876MEE012, T876MEE1H1, T876MQQ1H1. 기존6종과 합쳐20종의 새 v4 동작이 활성화돼 있다. 다른27종의 원본 개폐 경로는 변경하지 않았다.

각자의 기존 source/v3 BLEND를 Blender 5.3에서 실제로 열어 문 위치·회전 애니메이션만 보완했다. source/v4 BLEND와 web/*-closed-v4.glb, *-open-v4.glb, *-inspection-v4.glb를 저장하고 다시 열었다. 닫힌 메시 정점·재질·서랍 외곽 크기와 기존 인출량은 보존했다. P606만 실제 r160에서 본체와 측벽 라이너의 같은 면이 겹쳐 줄무늬가 생겨 상부/냉동칸 측벽4곳을 내측1mm 분리한 v4r2 BLEND/GLB를 추가했다. 초기 뒤판 분리 시도는 해소되지 않아 원복했으며 진단 기록은 P606-render-attempt-v4r1.json에 남겼다. 이는 실측 두께/위치가 아닌 렌더 표시 차이다. 기존v4도 보존하고 제품 외형 규격과 모든 문/서랍 동작은 유지했다. Fusion을 이번 수정에 사용하지 않았고 닫힌 고정 CAD는 v3를 유지했다. 원본/내보내기 경로·SHA·실행 증거는 모델별 *-blend.json, blend-reopen.json, source-runtime-regressions.json에 있다. 기존 source/v3·이전 GLB·원래 네이티브 제어기는 삭제하지 않았다.

## 공식 근거와 임시값

14종의 정확 모델 공식 갤러리를 각각 비교했고 공식 제품 페이지에 연결된8개 영상을 검토했다. 영상은 공용 수납·매직스페이스·자동닫힘 데모를 포함하며 특정 모델의 수치 경첩 법칙으로 승격하지 않는다. 정확 URL·파일 해시는 revision-plan.json, official-product-media-links.json, official-motion-review.json 및 REFERENCE-REVIEW.md에 있다.

확인된 냉장문 공식 상한은 유지했다. G646GBB341 냉동문110도는 사용자 지정 임시 제한을 유지했다. 일부 일반4도어 냉동문은 표시용110도에서 사진 재현 자세135도로, S계열 양문형은120도에서 표시용140도로 바꿨다. 이는 반올림한 시각화 추정이며 공식 최대각·실측각이 아니다. 모델/문별 변경 전후는 handoff.json 및 parts-motion.json의 reference_pose.limits에 있다. 매직스페이스 미확인 최대각과 서랍 이동량도 임시 표시를 유지한다. P606의 규격은 정확 모델914×1863×709mm이며 연결된 P616 공용 이미지의 높이/인출량은 복사하지 않았다.

각자의 닫힌 문 바깥 뒤 이음선을 가상 기준으로 사용한 부드러운 표시 경로다. G646은 자신의 기존 복합 이동 진폭과 전방 끝 위치를 유지했고 P606은 자신의 문 형상 깊이를 표시용 전방 분리에 사용했다. 다른 일반형에 G646 계수·제로클리어런스 설치 조건을 복사하지 않았다. 기준점·보간식은 제조사 축·링크 길이·실제 중간 경로가 아니다. 가구 간섭/설치 적합 판정에 사용하면 안 된다.

## 검수 범위

14개 실제 BLEND/GLB 재열기와 닫힘 메시 경계 대조를 통과했다. 내보낸 클립과 활성 웹 제어 위치·회전을 각 문61개 시점에서 대조했다. 360도·음수 요청이 표시 상한과0도로 제한되는지도 검사했다. 작은 파일 수치 오차는 실물 정확도 점수가 아니다. 매직스페이스 상대 계층·P606 보조 트레이 추가 표시 이동/리셋도 검사했다.

47종의 현재 설정 인출은 문이 최대로 열린 상태에서 연속 선형 삼각형 접촉 검사에 제한되지 않았다. 서랍을 줄여 통과시키지 않았다. 공식 최대 레일 인출량은 미확인이다. 문 각도를 바꿀 때 먼저 서랍을 닫는 공통 보호를 유지한다. sampled-door-body.json은1도 간격 외부 본체 표본 검사다. 유연한 패킹 접촉은 별도 기록했고, G646GBB341의 라이너·M876GBB582의 문틀/라이너·P606의 닫힌 멀리언과 본체 접합부 표면 교차가 남아 있다. 이는 기존 닫힘 원본에도 있는 단순화 접합 형상이 포함된 추가 검출로, 이 검사를 전체 통과했다고 표시하지 않는다. 공식 단면/실측 없이 접합 형상을 임의로 잘라 맞추지 않았으며 실제 경로/설치 판단에는 사용하지 않는다. 이 검사는 회전 전체의 연속 충돌 인증이나 라이너·모든 문 조합의 무간섭 증명이 아니다. 실제 r160의47종 개별 제어·닫힘·열림·회전·독립 복제·배치 검수는 r160-live-review.json, 수동 대표 장면은 r160-manual-review.json/이미지다. 화면 검수와 현장 승인을 분리한다.

## 개발자 연결과 남은 검증

registry.json의 active asset/controller, 모델별 parts-motion.json, 공통 rig-adapter.mjs와 reference-pose.mjs를 한 묶음으로 사용한다. 일부 기존6종은 reconstruct_g646_pose.mjs를 사용한다. GLB 클립 재생과 제어기를 동시에 실행하지 않는다. 웹 뷰어에서만 수정한 동작이 아니라 새 BLEND/GLB에도 같은 문 애니메이션을 기록했다. 구 GLB와 새 제어기를 섞지 않는다.

공식 스펙·실측·유사 모델 참고·시각화 추정을 구분한다. 실측 경첩/레일 근거는 확보하지 못했다. 실제 설치의 옆장 개폐 간섭은 뒤/같은 선/앞 위치 모두 확인 필요다. 닫힌 본체 배치의 공식 이격 규칙은 별도 계약을 따르며, 임시 애니메이션 때문에 적합/불가로 확정하지 않는다. 필요한 후속 자료는 정확 SKU 상부/냉동문·매직스페이스 개폐 평면도 또는 실물 고정 상면 영상, 본체 측면 기준 최대 돌출량, 서랍 외곽 치수와 레일 전 인출량 및 분리 절차다. 운영 배포·실제 설치 승인·외관90점 재채점은 수행하지 않았다.
'''
 (D/'DEVELOPER-HANDOFF.md').write_text(hand,encoding='utf8');prefix(M/'DEVELOPER-HANDOFF.md','<!-- motion-v4-current -->','<!-- previous-motion-v4 -->',note)
 print('REMAINING14_FINAL',final,'new',14,'cumulative',20,'configured_blocked',len(blocked),'physical_verified',0)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--final',action='store_true');main(p.parse_args().final)
